# Overnight Hypoglycemia Alarm App — Product & Technical Plan

## Context

This is a greenfield build (repo is currently empty). The product: an iOS-first app whose core promise is to reliably wake a sleeping user during an overnight hypoglycemic (low blood glucose) event, using existing Dexcom/Libre CGM data — not custom hardware. Secondary features are glucose trend metrics and family/caregiver monitoring. Monetization: family escalation is free at signup; a paid tier adds real emergency-dispatch escalation after prolonged unresponsiveness.

The stated competitor, Sugarpill, reportedly suffers from app-to-hardware Bluetooth connectivity failures. The user's explicit top priority is **consistency/reliability** — the alarm must be trusted to fire, every night, without fail — with glucose metrics and even the UI polish treated as secondary to that guarantee. Every architectural choice below is made in service of that one requirement, using redundant, independently-failing channels rather than a single dependency (the mistake the competitor appears to have made).

Confirmed decisions from the user: **iOS first** (native), CGM data via **Dexcom Share/Follow + LibreLinkUp** (no hardware), **family escalation free at signup**, **real emergency dispatch as the paid tier**.

I ran a research pass to verify the load-bearing technical/regulatory facts before committing to this architecture (Apple Critical Alerts entitlement process, Dexcom/Libre third-party API reality, Noonlight/RapidSOS integration model, FDA MDDS stance) — findings are folded into the risk sections below.

---

## Core Reliability Architecture (the product's central differentiator)

**Design principle: the phone is a "dumb" receiver, not the thing doing the monitoring.** Relying on iOS background app refresh to poll a CGM from the user's phone while they sleep is exactly the kind of single-point-of-failure that causes the connectivity problems the user wants to avoid. Instead:

1. **Backend does all monitoring, 24/7**, independent of the user's phone state (asleep, dead battery, app force-quit, airplane mode overnight — none of it matters). It polls Dexcom/Libre on their reading cadence (~5 min) for every active user.
2. **Stale data is itself an alarm condition.** If no reading arrives within the expected window, that triggers the same escalation ladder as a real low — this directly targets the "connectivity issue" failure mode competitors have, by treating "we lost the signal" as something to alert on rather than silently failing.
3. **Escalation ladder with independently-failing channels**, each with its own ack timer:
   - **T+0**: Critical Alert push notification (bypasses mute switch, Do Not Disturb, and Focus modes — confirmed this is the only iOS mechanism that bypasses the physical mute switch; requires Apple's `usernotifications.critical-alerts` entitlement, granted for health/safety apps via manual review, Dexcom's own app uses it for this exact purpose). Full-screen in-app alarm UI with a single large "I'm OK" acknowledge button.
   - **T+60–90s if unacknowledged**: automated phone call (Twilio Voice) to the user's own number. A ringing phone call uses the cellular ringer path entirely outside the app/APNs — it survives even if push delivery, permissions, or the app itself is broken.
   - **T+several min if still unacknowledged**: notify family/caregiver contacts (push + SMS + call) — this is the free tier's ceiling.
   - **T+final threshold, paid tier only**: trigger real emergency dispatch via Noonlight's Dispatch API (confirmed live, self-serve-friendly, no PSAP pre-registration required) with location, glucose trend, and medical profile.
4. **Predictive alerting**, not just threshold-crossing: project rate-of-change forward to warn before the low actually happens, giving real lead time overnight (mirrors Dexcom's own "Urgent Low Soon" concept).
5. **Alarm-delivery telemetry as a first-class internal product**: track push delivery latency, ack times, and escalation-trigger rates from day one. Since "consistency" is the entire value proposition, treat the alarm path with the same rigor an SRE team gives production uptime — this is not a nice-to-have, it's the thing being sold.

## Platform & Stack

- **Mobile: native Swift/SwiftUI**, not React Native/Flutter. The entire value proposition depends on OS-level primitives (Critical Alerts entitlement, full-screen alarm UI, APNs handling) that a cross-platform abstraction layer only adds risk on top of, for zero benefit at MVP (single-platform launch).
- **Backend**: any stack capable of reliable scheduled polling + push dispatch is fine (Node/TypeScript or Python are reasonable defaults) — the language matters far less than the process discipline (idempotent polling jobs, alerting on job failures, this is the safety-critical path). Host on HIPAA-eligible infrastructure (e.g., AWS with BAA-covered services) even if not a formal covered entity — this is sensitive health data shared with family, and trust is the product.
- **Third-party services requiring BAAs**: Twilio (SMS/Voice) and Noonlight both offer BAAs — get these signed before handling real user data, not after.

## CGM Integration Strategy & Risk (biggest external dependency risk)

Research confirmed this is a real, current risk, not a hypothetical:

- **Dexcom official Developer API** (api.dexcom.com): OAuth2, but data cadence tops out at the same 5-minute sensor interval either way — the real gate is that **production access at real-user scale requires Dexcom's Partnership Interest Questionnaire and a signed Data Licensing Agreement**, with partner review taking weeks to months. **Start this process in Phase 0, immediately** — it's the longest lead-time item in the whole plan and gates the ability to ship to real users at all through the sanctioned path.
- **Dexcom Share (unofficial, username/password)**: what Nightscout and (formerly) Sugarmate use. Still functions today but Dexcom can and does break it without notice — Sugarmate lost access entirely at one point. Treat as an MVP bridge, not the long-term foundation.
- **LibreLinkUp (Abbott)**: **no official third-party API exists at all.** Every integration is a reverse-engineered client mimicking the LibreLinkUp app's login flow, and there's no iOS-side BLE decryption project even in the unofficial space. This is meaningfully higher risk than Dexcom. Recommend **deprioritizing Libre to Phase 2**, launching MVP on Dexcom only, and revisiting Libre once the Dexcom partnership is proven out and there's revenue to justify the extra fragility.

## Family Sharing

Same app, role-based views (Patient vs. Caregiver) rather than a separate app — reduces engineering scope and matches how Dexcom Follow/LibreLinkUp already work, so it's a familiar mental model. Caregiver view: current glucose, trend arrow, alarm/monitoring status, escalation history. No need for caregivers to see full historical trend depth at MVP.

## Glucose Metrics (secondary, but should be credible)

Use standard clinical framing so it has instant credibility with users' doctors — Time-in-Range, Time-Below-Range (hypo burden), Time-Above-Range (the AGP/ATTD consensus metrics endocrinologists already use), plus a product-specific view that ties directly to the core promise: **overnight-specific hypo frequency** and a "nights without a low" streak. Keep this on a secondary Trends tab — the Home screen stays dominated by current glucose + alarm/monitoring status, per the user's explicit priority ordering.

## UX for Older Users

- Home screen: one big current-glucose number, trend arrow, and a plain-language monitoring status ("Armed for tonight" / "Monitoring"). One-tap acknowledge button, large touch target.
- High contrast, large type, Dynamic Type support, VoiceOver support, no color-only indicators (pair red/green with icon + text for colorblind users).
- Onboarding includes a **mandatory test alarm** — walks the user (or a family member helping set up) through actually triggering a test alert end-to-end before bed the first night, so trust in the reliability claim is established before it's needed for real.

## Compliance Workstream (parallel to engineering, not after)

- **FDA**: passive-display CGM companion apps generally fall under the Class I, largely 510(k)-exempt Medical Device Data Systems (MDDS) category — but this app generates its **own alarm/threshold and predictive logic**, which pushes it toward the edge of that exemption. This has not been publicly tested for this exact category. Get a regulatory consult early; do not guess.
- **Payments**: Apple generally requires IAP for digital in-app features, but real-world emergency dispatch service is arguably a physical/real-world service (like ride-hailing) and may be payable via Stripe outside IAP — confirm with App Store guidelines/legal before building billing, since this affects both architecture and margins.
- Dexcom/Abbott ToS dependency is itself a compliance/business risk, not just technical — track it as such.

## Monetization (per user's decision)

- **Free at signup**: CGM connection, live glucose + trend arrow, overnight alarm with full escalation ladder up through family/caregiver notification, basic trend metrics.
- **Paid subscription**: adds Noonlight/RapidSOS real emergency-dispatch escalation as the final ladder rung. Price against medical-alert-system comparables (e.g., Life Alert/Noonlight-style $20–40/mo range) — a specific number is a business decision to make with real Noonlight pricing terms in hand, not something to fix now.

## Phased Roadmap

**Phase 0 — De-risking (start immediately, runs in parallel with all engineering)**
- Submit Dexcom Partnership Interest Questionnaire (longest lead time item)
- Submit Apple Critical Alerts entitlement request
- Regulatory consult (FDA classification, Dexcom/Abbott ToS review, EMS-dispatch liability)
- Evaluate Noonlight vs RapidSOS commercial terms; sign BAAs (Noonlight, Twilio)
- Stand up HIPAA-aligned backend baseline

**Phase 1 — MVP (Dexcom only)**
- Account creation + Dexcom Share linking
- Backend polling, stale-data detection, threshold-based low alarm (no prediction yet)
- iOS app: Home screen, Critical Alert push, full-screen alarm UI, acknowledge/snooze
- Escalation ladder v1: push → repeat → Twilio phone call → family push/SMS/call (free tier ceiling)
- Family invite + caregiver read-only view
- Basic trends: time-in-range, overnight hypo frequency
- Mandatory test-alarm onboarding flow

**Phase 2 — V1 hardening**
- LibreLinkUp integration (second CGM source, higher-risk path)
- Predictive low alerting (rate-of-change lead time)
- Paid tier: Noonlight/RapidSOS dispatch integration + billing
- Expanded family features (multiple caregivers, per-caregiver preferences)
- Alarm-delivery telemetry/ops dashboard
- In-person usability testing with older-adult target demographic

**Phase 3 — Post-launch**
- Apple Watch companion (haptic wrist alarm — genuinely strong candidate to pull earlier than this if engineering capacity allows, since a buzzing watch is one of the most reliable physical wake mechanisms available and doesn't depend on phone audibility)
- Android app (separate native alarm engine required — the OS-level mechanisms this app depends on aren't shared, so this is a real second build, not a recompile; shared backend)
- Exportable AGP-style clinical report for doctor visits

## Open Items to Resolve Before/During Build (flagging, not deciding for you)

- Backend language/team: no existing team context to plan against — pick based on who's building it.
- Final Noonlight vs. RapidSOS choice depends on commercial terms neither of us has in hand yet.
- Exact subscription pricing depends on Noonlight/RapidSOS per-dispatch or platform fees.
