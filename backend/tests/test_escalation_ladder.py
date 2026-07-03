from datetime import datetime, timedelta, timezone

from app.models.escalation import EscalationStage, TriggerReason
from app.services import escalation_ladder as ladder

T0 = datetime(2026, 1, 1, 3, 0, tzinfo=timezone.utc)


def test_start_enters_push_sent():
    state = ladder.start("user-1", TriggerReason.LOW_GLUCOSE, T0, dispatch_tier_enabled=False)
    assert state.stage == EscalationStage.PUSH_SENT
    assert state.history == [(T0, EscalationStage.PUSH_SENT)]


def test_tick_before_timeout_does_not_advance():
    state = ladder.start("user-1", TriggerReason.LOW_GLUCOSE, T0, dispatch_tier_enabled=False)
    ladder.tick(state, T0 + timedelta(seconds=10))
    assert state.stage == EscalationStage.PUSH_SENT


def test_tick_after_timeout_advances_to_calling():
    state = ladder.start("user-1", TriggerReason.LOW_GLUCOSE, T0, dispatch_tier_enabled=False)
    ladder.tick(state, T0 + timedelta(seconds=76))
    assert state.stage == EscalationStage.CALLING


def test_free_tier_ceiling_stops_at_family_notified():
    state = ladder.start("user-1", TriggerReason.LOW_GLUCOSE, T0, dispatch_tier_enabled=False)
    now = T0
    for _ in range(10):
        now += timedelta(minutes=10)
        ladder.tick(state, now)
    assert state.stage == EscalationStage.FAMILY_NOTIFIED


def test_paid_tier_continues_to_dispatch_triggered():
    state = ladder.start("user-1", TriggerReason.LOW_GLUCOSE, T0, dispatch_tier_enabled=True)
    now = T0
    for _ in range(10):
        now += timedelta(minutes=10)
        ladder.tick(state, now)
    assert state.stage == EscalationStage.DISPATCH_TRIGGERED


def test_acknowledge_resolves_from_any_stage():
    state = ladder.start("user-1", TriggerReason.LOW_GLUCOSE, T0, dispatch_tier_enabled=False)
    ladder.tick(state, T0 + timedelta(minutes=2))
    assert state.stage == EscalationStage.CALLING

    ladder.acknowledge(state, T0 + timedelta(minutes=2, seconds=30))
    assert state.stage == EscalationStage.RESOLVED
    assert state.acknowledged is True


def test_tick_after_resolved_is_a_noop():
    state = ladder.start("user-1", TriggerReason.LOW_GLUCOSE, T0, dispatch_tier_enabled=False)
    ladder.acknowledge(state, T0 + timedelta(seconds=5))
    ladder.tick(state, T0 + timedelta(hours=1))
    assert state.stage == EscalationStage.RESOLVED
