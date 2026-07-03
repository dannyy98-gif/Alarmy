# Overnight Hypoglycemia Alarm App

An iOS-first app whose core promise is to reliably wake a sleeping user
during an overnight hypoglycemic (low blood glucose) event, using existing
Dexcom/Libre CGM data. Secondary features: glucose trend metrics and
family/caregiver monitoring. Free family escalation at signup; paid tier
adds real emergency-dispatch escalation.

- **Full product/technical plan**: [`docs/PLAN.md`](docs/PLAN.md)
- **Backend** (Python/FastAPI — polling, alarm engine, escalation ladder): [`backend/`](backend/)
- **iOS app**: [`ios/`](ios/) — scaffolding on hold until full Xcode.app is installed locally
