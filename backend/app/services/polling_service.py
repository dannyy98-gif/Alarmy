"""Per-user CGM polling loop. Runs server-side, independent of the user's
phone state - the phone only needs to receive the resulting critical alert,
not do any of the monitoring itself (see plan's core reliability principle).
"""
import logging
from datetime import datetime, timezone

from app.integrations.dexcom_share import GlucoseSource
from app.services.alarm_engine import GlucoseReading, evaluate
from app.services.escalation_orchestrator import EscalationOrchestrator

logger = logging.getLogger("polling")


class UserMonitor:
    """One instance per actively-monitored user."""

    def __init__(
        self,
        user_id: str,
        cgm_client: GlucoseSource,
        orchestrator: EscalationOrchestrator,
        dispatch_tier_enabled: bool,
    ):
        self.user_id = user_id
        self._client = cgm_client
        self._orchestrator = orchestrator
        self._dispatch_tier_enabled = dispatch_tier_enabled

    async def poll_once(self):
        now = datetime.now(timezone.utc)
        normalized = await self._client.latest_reading()
        reading = (
            GlucoseReading(
                value_mg_dl=normalized["value_mg_dl"],
                trend_rate_mg_dl_per_min=normalized["trend_rate_mg_dl_per_min"],
                reading_time=normalized["reading_time"],
            )
            if normalized is not None
            else None
        )

        trigger = evaluate(reading, now)
        if trigger is not None:
            await self._orchestrator.trigger(self.user_id, trigger, self._dispatch_tier_enabled, now)
        return reading, trigger
