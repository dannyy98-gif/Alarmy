"""Notification channel interfaces for each escalation rung. Each channel is
an independent failure domain by design (see plan: 'redundant,
independently-failing channels rather than a single dependency') - APNs
being down, for instance, must not prevent the Twilio call rung from firing.

Real provider integrations (APNs, Twilio, Noonlight) are stubbed pending the
Phase 0 credentials/entitlements/partnership work in the plan. ConsoleNotifier
is the local-dev/test stand-in used until those land.
"""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod

logger = logging.getLogger("notifiers")


class Notifier(ABC):
    @abstractmethod
    async def send(self, user_id: str, message: str) -> None: ...


class ConsoleNotifier(Notifier):
    """Local-dev/test stand-in - logs instead of calling a real provider."""

    async def send(self, user_id: str, message: str) -> None:
        logger.info("NOTIFY user=%s: %s", user_id, message)


class ApnsCriticalAlertNotifier(Notifier):
    """Sends an iOS Critical Alert push via APNs - the only iOS mechanism
    that bypasses the physical mute switch, DND, and Focus modes. Requires
    the com.apple.developer.usernotifications.critical-alerts entitlement
    (Phase 0 Apple request) plus device tokens and an APNs auth key."""

    def __init__(self, auth_key_path: str | None, key_id: str | None, team_id: str | None):
        self._configured = bool(auth_key_path and key_id and team_id)

    async def send(self, user_id: str, message: str) -> None:
        if not self._configured:
            raise RuntimeError("APNs not configured - set APNS_* env vars")
        raise NotImplementedError("APNs HTTP/2 call pending Phase 1 device-token registration")


class TwilioCallNotifier(Notifier):
    """Places an automated voice call - the rung that survives even if push
    delivery, notification permissions, or the app itself is broken, since it
    rings through the normal cellular path outside the app entirely."""

    def __init__(self, account_sid: str | None, auth_token: str | None, from_number: str | None):
        self._configured = bool(account_sid and auth_token and from_number)

    async def send(self, user_id: str, message: str) -> None:
        if not self._configured:
            raise RuntimeError("Twilio not configured - set TWILIO_* env vars")
        raise NotImplementedError("Twilio Voice call pending Phase 1 phone-number collection")


class NoonlightDispatchNotifier(Notifier):
    """Paid-tier only: triggers real emergency dispatch via Noonlight's
    Dispatch API. The escalation ladder must never route here for a user
    without dispatch_tier_enabled=True - see escalation_ladder.next_stage."""

    def __init__(self, api_token: str | None):
        self._configured = bool(api_token)

    async def send(self, user_id: str, message: str) -> None:
        if not self._configured:
            raise RuntimeError("Noonlight not configured - set NOONLIGHT_API_TOKEN")
        raise NotImplementedError("Noonlight Dispatch API call pending Phase 0 partnership agreement")
