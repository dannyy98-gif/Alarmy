from datetime import datetime, timedelta, timezone

from app.models.escalation import TriggerReason
from app.services.alarm_engine import GlucoseReading, evaluate

NOW = datetime(2026, 1, 1, 3, 0, tzinfo=timezone.utc)


def test_no_trigger_when_stable_in_range():
    reading = GlucoseReading(value_mg_dl=110, trend_rate_mg_dl_per_min=0.0, reading_time=NOW)
    assert evaluate(reading, NOW) is None


def test_triggers_low_glucose_at_or_below_threshold():
    reading = GlucoseReading(value_mg_dl=70, trend_rate_mg_dl_per_min=0.0, reading_time=NOW)
    assert evaluate(reading, NOW) == TriggerReason.LOW_GLUCOSE

    reading = GlucoseReading(value_mg_dl=55, trend_rate_mg_dl_per_min=-1.0, reading_time=NOW)
    assert evaluate(reading, NOW) == TriggerReason.LOW_GLUCOSE


def test_triggers_predicted_low_when_falling_fast_enough():
    # 100 mg/dL falling at 2/min crosses 70 in 15 minutes - inside the lead window.
    reading = GlucoseReading(value_mg_dl=100, trend_rate_mg_dl_per_min=-2.0, reading_time=NOW)
    assert evaluate(reading, NOW) == TriggerReason.PREDICTED_LOW


def test_no_predicted_low_when_falling_too_slowly():
    # 150 mg/dL falling at 1/min crosses 70 in 80 minutes - well outside the lead window.
    reading = GlucoseReading(value_mg_dl=150, trend_rate_mg_dl_per_min=-1.0, reading_time=NOW)
    assert evaluate(reading, NOW) is None


def test_triggers_stale_data_when_no_reading():
    assert evaluate(None, NOW) == TriggerReason.STALE_DATA


def test_triggers_stale_data_when_reading_too_old():
    old_reading = GlucoseReading(value_mg_dl=110, trend_rate_mg_dl_per_min=0.0, reading_time=NOW - timedelta(minutes=20))
    assert evaluate(old_reading, NOW) == TriggerReason.STALE_DATA


def test_fresh_reading_just_inside_window_is_not_stale():
    fresh = GlucoseReading(value_mg_dl=110, trend_rate_mg_dl_per_min=0.0, reading_time=NOW - timedelta(minutes=14))
    assert evaluate(fresh, NOW) is None
