from datetime import datetime, timezone

from app.services.trends_service import GlucoseSample, summarize


def _sample(value: int, hour: int) -> GlucoseSample:
    return GlucoseSample(value_mg_dl=value, timestamp=datetime(2026, 1, 1, hour, 0, tzinfo=timezone.utc))


def test_empty_samples_returns_zeroed_summary():
    summary = summarize([])
    assert summary.sample_count == 0
    assert summary.time_in_range_pct == 0.0


def test_all_in_range():
    samples = [_sample(100, h) for h in range(4)]
    summary = summarize(samples)
    assert summary.time_in_range_pct == 100.0
    assert summary.time_below_range_pct == 0.0
    assert summary.time_above_range_pct == 0.0


def test_mixed_range_percentages():
    samples = [_sample(50, 12), _sample(100, 12), _sample(100, 12), _sample(200, 12)]
    summary = summarize(samples)
    assert summary.time_below_range_pct == 25.0
    assert summary.time_above_range_pct == 25.0
    assert summary.time_in_range_pct == 50.0


def test_overnight_low_count_only_counts_overnight_window():
    samples = [
        _sample(50, 23),  # overnight low
        _sample(50, 2),   # overnight low
        _sample(50, 14),  # daytime low - not counted
        _sample(120, 3),  # overnight, in range - not a low
    ]
    summary = summarize(samples)
    assert summary.overnight_low_count == 2
