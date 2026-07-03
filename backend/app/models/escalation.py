from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class EscalationStage(str, Enum):
    IDLE = "idle"
    PUSH_SENT = "push_sent"
    CALLING = "calling"
    FAMILY_NOTIFIED = "family_notified"
    DISPATCH_TRIGGERED = "dispatch_triggered"
    RESOLVED = "resolved"


class TriggerReason(str, Enum):
    LOW_GLUCOSE = "low_glucose"
    PREDICTED_LOW = "predicted_low"
    STALE_DATA = "stale_data"


@dataclass
class EscalationState:
    user_id: str
    reason: TriggerReason
    dispatch_tier_enabled: bool
    stage: EscalationStage = EscalationStage.IDLE
    triggered_at: datetime | None = None
    stage_entered_at: datetime | None = None
    acknowledged: bool = False
    history: list[tuple[datetime, EscalationStage]] = field(default_factory=list)
