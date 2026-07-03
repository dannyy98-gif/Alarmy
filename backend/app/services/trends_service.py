"""Glucose trend metrics using the standard clinical framing (Time-in-Range /
Time-Below-Range / Time-Above-Range, per the AGP/ATTD consensus used by
endocrinologists) plus a product-specific overnight-hypo view tied directly
to the app's core promise. Deliberately secondary to the alarm system - see
plan's UX section - but should be credible to a user's doctor.
"""
from dataclasses import dataclass
from datetime import datetime, time
from typing import Iterable

LOW_THRESHOLD_MG_DL = 70
HIGH_THRESHOLD_MG_DL = 180

# The overnight window the app cares most about - matches the core use case
# of catching hypoglycemia while the user is asleep.
OVERNIGHT_START = time(22, 0)
OVERNIGHT_END = time(6, 0)


@dataclass
class GlucoseSample:
    value_mg_dl: int
    timestamp: datetime


@dataclass
class TrendSummary:
    time_in_range_pct: float
    time_below_range_pct: float
    time_above_range_pct: float
    overnight_low_count: int
    sample_count: int


def _is_overnight(ts: datetime) -> bool:
    t = ts.time()
    return t >= OVERNIGHT_START or t < OVERNIGHT_END


def summarize(samples: Iterable[GlucoseSample]) -> TrendSummary:
    samples = list(samples)
    total = len(samples)
    if total == 0:
        return TrendSummary(0.0, 0.0, 0.0, 0, 0)

    below = sum(1 for s in samples if s.value_mg_dl < LOW_THRESHOLD_MG_DL)
    above = sum(1 for s in samples if s.value_mg_dl > HIGH_THRESHOLD_MG_DL)
    in_range = total - below - above
    overnight_lows = sum(
        1 for s in samples if s.value_mg_dl < LOW_THRESHOLD_MG_DL and _is_overnight(s.timestamp)
    )

    return TrendSummary(
        time_in_range_pct=round(in_range / total * 100, 1),
        time_below_range_pct=round(below / total * 100, 1),
        time_above_range_pct=round(above / total * 100, 1),
        overnight_low_count=overnight_lows,
        sample_count=total,
    )
