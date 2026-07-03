"""Decides whether the current glucose state warrants firing the escalation
ladder. Kept as pure functions (no I/O, no async) so the safety-critical
decision logic is trivially unit-testable in isolation from polling/network
concerns.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from app.models.escalation import TriggerReason

# Standard clinical hypoglycemia threshold (ATTD/AGP consensus).
LOW_THRESHOLD_MG_DL = 70

# How far ahead to look for a predicted low, giving lead time overnight
# instead of only reacting after the threshold is already crossed.
PREDICTED_LOW_LEAD_MINUTES = 20

# Dexcom readings arrive on a ~5 minute cadence; missing ~3 in a row means
# something is wrong with the data pipeline itself, which is treated as its
# own alarm condition rather than a silent failure.
STALE_DATA_WINDOW = timedelta(minutes=15)


@dataclass
class GlucoseReading:
    value_mg_dl: int
    trend_rate_mg_dl_per_min: float
    reading_time: datetime


def evaluate(reading: GlucoseReading | None, now: datetime) -> TriggerReason | None:
    """Returns the reason to escalate, or None if nothing warrants it."""
    if reading is None or now - reading.reading_time >= STALE_DATA_WINDOW:
        return TriggerReason.STALE_DATA

    if reading.value_mg_dl <= LOW_THRESHOLD_MG_DL:
        return TriggerReason.LOW_GLUCOSE

    if reading.trend_rate_mg_dl_per_min < 0:
        minutes_to_low = (reading.value_mg_dl - LOW_THRESHOLD_MG_DL) / -reading.trend_rate_mg_dl_per_min
        if minutes_to_low <= PREDICTED_LOW_LEAD_MINUTES:
            return TriggerReason.PREDICTED_LOW

    return None
