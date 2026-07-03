# Backend — Overnight Hypoglycemia Alarm

Implements the reliability-critical path from the plan (`../docs/PLAN.md`):
server-side CGM polling → alarm engine (threshold, predictive, stale-data) →
escalation ladder (push → call → family → paid dispatch).

## What's here

- `app/services/alarm_engine.py` — pure decision logic: low glucose, predicted
  low (rate-of-change lead time), and stale-data detection (treats "no data"
  as its own alarm condition).
- `app/services/escalation_ladder.py` — pure state machine for the escalation
  ladder. No asyncio/timers/I/O, so rung-advancement logic is directly
  unit-tested without sleeping.
- `app/services/escalation_orchestrator.py` — wraps the ladder with real
  timers and notification dispatch.
- `app/integrations/notifiers.py` — one class per escalation rung
  (Console/APNs/Twilio/Noonlight). APNs, Twilio, and Noonlight raise
  `NotImplementedError` until Phase 0's entitlement/credentials/partnership
  work lands — see plan.
- `app/integrations/dexcom_share.py` — Dexcom Share client (the unofficial
  MVP bridge from the plan) plus `FakeDexcomClient` for local dev/testing
  without real credentials.
- `app/services/trends_service.py` — Time-in-Range/Below/Above-Range plus
  overnight-specific hypo counts.
- `app/main.py` — FastAPI wiring (in-memory state; swap for a real DB once
  the Dexcom partnership shapes the real account model).

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in real credentials as Phase 0 lands
```

## Run tests

```bash
source .venv/bin/activate
python -m pytest tests/ -v
```

## Run the API locally

```bash
source .venv/bin/activate
uvicorn app.main:app --reload
```

Try it:

```bash
curl http://127.0.0.1:8000/alarms/demo-user/status
curl -X POST http://127.0.0.1:8000/alarms/demo-user/acknowledge
curl http://127.0.0.1:8000/users/demo-user/trends
```

## Known gaps (intentional, tracked in the plan)

- No persistence layer yet — in-memory only.
- APNs/Twilio/Noonlight notifiers are stubs pending Phase 0 credentials.
- No auth/multi-tenant user model yet.
- No scheduler wiring `polling_service.UserMonitor` up per-user on an
  interval — `poll_once()` is ready to be called by one once real Dexcom
  credentials exist.
