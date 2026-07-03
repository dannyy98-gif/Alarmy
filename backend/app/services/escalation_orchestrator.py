"""Wires the pure escalation_ladder state machine to real notification
channels and a periodic tick loop. Kept separate from the ladder logic so
the state machine itself stays unit-testable without asyncio timers.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

from app.integrations.notifiers import Notifier
from app.models.escalation import EscalationStage, EscalationState, TriggerReason
from app.services import escalation_ladder as ladder

logger = logging.getLogger("escalation")

STAGE_MESSAGES: dict[EscalationStage, str] = {
    EscalationStage.PUSH_SENT: "Critical alert push sent to user's device.",
    EscalationStage.CALLING: "Escalating: placing automated phone call to user.",
    EscalationStage.FAMILY_NOTIFIED: "Escalating: notifying family/caregiver contacts.",
    EscalationStage.DISPATCH_TRIGGERED: "Escalating: triggering emergency dispatch (paid tier).",
}


class EscalationOrchestrator:
    def __init__(self, notifiers: dict[EscalationStage, Notifier], tick_interval_seconds: float = 5.0):
        self._notifiers = notifiers
        self._tick_interval = tick_interval_seconds
        self._states: dict[str, EscalationState] = {}

    def get_state(self, user_id: str) -> EscalationState | None:
        return self._states.get(user_id)

    async def trigger(
        self, user_id: str, reason: TriggerReason, dispatch_tier_enabled: bool, now: datetime
    ) -> EscalationState:
        existing = self._states.get(user_id)
        if existing is not None and existing.stage != EscalationStage.RESOLVED:
            return existing  # already escalating - don't restart the ladder mid-flight

        state = ladder.start(user_id, reason, now, dispatch_tier_enabled)
        self._states[user_id] = state
        await self._notify(state)
        return state

    def acknowledge(self, user_id: str, now: datetime) -> EscalationState | None:
        state = self._states.get(user_id)
        if state is None:
            return None
        return ladder.acknowledge(state, now)

    async def _notify(self, state: EscalationState) -> None:
        notifier = self._notifiers.get(state.stage)
        if notifier is None:
            logger.warning("no notifier registered for stage %s", state.stage)
            return
        try:
            await notifier.send(state.user_id, STAGE_MESSAGES[state.stage])
        except Exception:
            # A single channel failing must not stop the ladder from
            # continuing to the next independent channel on the next tick -
            # that's the whole point of having several.
            logger.exception("notifier failed for stage %s, user=%s", state.stage, state.user_id)

    async def run_forever(self) -> None:
        while True:
            now = datetime.now(timezone.utc)
            for user_id, state in list(self._states.items()):
                prev_stage = state.stage
                ladder.tick(state, now)
                if state.stage != prev_stage:
                    logger.info("user=%s escalation %s -> %s", user_id, prev_stage, state.stage)
                    await self._notify(state)
            await asyncio.sleep(self._tick_interval)
