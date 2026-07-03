"""Pure escalation-ladder state machine. Deliberately has no asyncio, no
timers, and no I/O — `tick()` and `acknowledge()` are plain functions of
(state, now), which makes the safety-critical rung-advancement logic
trivially testable without sleeping in tests. `EscalationOrchestrator`
(escalation_orchestrator.py) wraps this with real timers and notification
dispatch.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from app.models.escalation import EscalationStage, EscalationState, TriggerReason

# How long to wait for an acknowledgement at each rung before advancing to
# the next one. Each rung is an independently-failing channel (push, phone
# call, family contact, dispatch) so a failure in one doesn't strand the user.
STAGE_TIMEOUTS: dict[EscalationStage, timedelta] = {
    EscalationStage.PUSH_SENT: timedelta(seconds=75),
    EscalationStage.CALLING: timedelta(minutes=3),
    EscalationStage.FAMILY_NOTIFIED: timedelta(minutes=5),
}

# Progression order. DISPATCH_TRIGGERED is paid-tier only (see next_stage).
STAGE_ORDER: list[EscalationStage] = [
    EscalationStage.PUSH_SENT,
    EscalationStage.CALLING,
    EscalationStage.FAMILY_NOTIFIED,
    EscalationStage.DISPATCH_TRIGGERED,
]


def start(user_id: str, reason: TriggerReason, now: datetime, dispatch_tier_enabled: bool) -> EscalationState:
    state = EscalationState(
        user_id=user_id,
        reason=reason,
        dispatch_tier_enabled=dispatch_tier_enabled,
        stage=EscalationStage.PUSH_SENT,
        triggered_at=now,
        stage_entered_at=now,
    )
    state.history.append((now, state.stage))
    return state


def next_stage(current: EscalationStage, dispatch_tier_enabled: bool) -> EscalationStage | None:
    """The next rung after `current`, or None if the ladder has reached its
    ceiling (free tier stops at FAMILY_NOTIFIED; paid tier continues to
    DISPATCH_TRIGGERED)."""
    idx = STAGE_ORDER.index(current)
    for candidate in STAGE_ORDER[idx + 1:]:
        if candidate == EscalationStage.DISPATCH_TRIGGERED and not dispatch_tier_enabled:
            continue
        return candidate
    return None


def acknowledge(state: EscalationState, now: datetime) -> EscalationState:
    """User (or a caregiver, in future) confirmed they're OK - short-circuit
    the ladder regardless of which rung it's currently on."""
    if state.stage != EscalationStage.RESOLVED:
        state.acknowledged = True
        state.stage = EscalationStage.RESOLVED
        state.stage_entered_at = now
        state.history.append((now, state.stage))
    return state


def tick(state: EscalationState, now: datetime) -> EscalationState:
    """Advance the ladder if the current stage's ack timeout has elapsed.
    No-op once resolved, and no-op at the final reachable rung (nothing
    further to escalate to)."""
    if state.stage in (EscalationStage.RESOLVED, EscalationStage.IDLE):
        return state

    timeout = STAGE_TIMEOUTS.get(state.stage)
    if timeout is None or now - state.stage_entered_at < timeout:
        return state

    nxt = next_stage(state.stage, state.dispatch_tier_enabled)
    if nxt is None:
        return state  # at the ceiling for this user's tier - stay put

    state.stage = nxt
    state.stage_entered_at = now
    state.history.append((now, state.stage))
    return state
