"""Minimal FastAPI wiring for Phase 1. Persistence is in-memory here as a
placeholder - swapping in a real database is a Phase 1 follow-up once the
Dexcom partnership (Phase 0) determines the real per-user account model.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException

from app.integrations.notifiers import ConsoleNotifier
from app.models.escalation import EscalationStage
from app.services.escalation_orchestrator import EscalationOrchestrator
from app.services.trends_service import GlucoseSample, summarize

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="Overnight Hypoglycemia Alarm API")

# All rungs point at ConsoleNotifier until real APNs/Twilio/Noonlight
# credentials land (Phase 0/1) - see app/integrations/notifiers.py.
_console = ConsoleNotifier()
orchestrator = EscalationOrchestrator(
    notifiers={
        EscalationStage.PUSH_SENT: _console,
        EscalationStage.CALLING: _console,
        EscalationStage.FAMILY_NOTIFIED: _console,
        EscalationStage.DISPATCH_TRIGGERED: _console,
    }
)

# Placeholder in-memory sample store, keyed by user_id.
_samples: dict[str, list[GlucoseSample]] = {}


@app.on_event("startup")
async def start_escalation_loop() -> None:
    import asyncio

    asyncio.create_task(orchestrator.run_forever())


@app.post("/alarms/{user_id}/acknowledge")
def acknowledge_alarm(user_id: str):
    state = orchestrator.acknowledge(user_id, datetime.now(timezone.utc))
    if state is None:
        raise HTTPException(status_code=404, detail="No active escalation for this user")
    return {"user_id": user_id, "stage": state.stage}


@app.get("/alarms/{user_id}/status")
def alarm_status(user_id: str):
    state = orchestrator.get_state(user_id)
    if state is None:
        return {"user_id": user_id, "stage": EscalationStage.IDLE}
    return {"user_id": user_id, "stage": state.stage, "reason": state.reason}


@app.get("/users/{user_id}/trends")
def trends(user_id: str):
    summary = summarize(_samples.get(user_id, []))
    return summary
