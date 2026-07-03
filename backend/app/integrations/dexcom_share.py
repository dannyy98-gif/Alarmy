"""Dexcom Share client - the same unofficial username/password bridge used
by Dexcom's own Follow app, Nightscout, and (formerly) Sugarmate.

Per the plan, this is an MVP-only bridge: Dexcom can disable it without
notice (Sugarmate lost access this way). The official Developer API
partnership (Phase 0) is the target for the durable, long-term integration -
this client exists to unblock Phase 1 development before that partnership
closes.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Protocol

import httpx

BASE_URL_US = "https://share2.dexcom.com/ShareWebServices/Services"
BASE_URL_OUS = "https://shareous1.dexcom.com/ShareWebServices/Services"

# Fixed application ID used by Dexcom's own Share consumer app; required by
# the API and documented across open-source Dexcom Share clients.
APPLICATION_ID = "d89443d2-327c-4a6f-89e5-496bbb0317db"

# Dexcom Share only reports a trend arrow, not a numeric rate of change.
# These approximate mg/dL-per-minute values are the convention used by
# Nightscout/xDrip for turning that arrow into a rate the alarm engine's
# predictive-low check can use.
TREND_RATE_MAP: dict[str, float] = {
    "DoubleUp": 3.5,
    "SingleUp": 3.0,
    "FortyFiveUp": 2.0,
    "Flat": 0.0,
    "FortyFiveDown": -2.0,
    "SingleDown": -3.0,
    "DoubleDown": -3.5,
    "NotComputable": 0.0,
    "RateOutOfRange": 0.0,
}

_DATE_RE = re.compile(r"/Date\((\d+)([+-]\d{4})?\)/")


class NormalizedReading(dict):
    """Shape consumed by alarm_engine.GlucoseReading construction:
    {"value_mg_dl": int, "trend_rate_mg_dl_per_min": float, "reading_time": datetime}"""


class GlucoseSource(Protocol):
    async def latest_reading(self) -> NormalizedReading | None: ...


def _parse_wt(wt: str) -> datetime:
    match = _DATE_RE.match(wt)
    if not match:
        raise ValueError(f"Unrecognized Dexcom timestamp format: {wt!r}")
    epoch_ms = int(match.group(1))
    return datetime.fromtimestamp(epoch_ms / 1000, tz=timezone.utc)


def _normalize(raw: dict) -> NormalizedReading:
    return NormalizedReading(
        value_mg_dl=raw["Value"],
        trend_rate_mg_dl_per_min=TREND_RATE_MAP.get(raw.get("Trend", "NotComputable"), 0.0),
        reading_time=_parse_wt(raw["WT"]),
    )


class DexcomShareClient:
    def __init__(self, account_name: str, password: str, base_url: str = BASE_URL_US):
        self._account_name = account_name
        self._password = password
        self._base_url = base_url
        self._session_id: str | None = None

    async def _authenticate(self, client: httpx.AsyncClient) -> str:
        resp = await client.post(
            f"{self._base_url}/General/AuthenticatePublisherAccount",
            json={
                "accountName": self._account_name,
                "password": self._password,
                "applicationId": APPLICATION_ID,
            },
        )
        resp.raise_for_status()
        account_id = resp.json()

        resp = await client.post(
            f"{self._base_url}/General/LoginPublisherAccountById",
            json={
                "accountId": account_id,
                "password": self._password,
                "applicationId": APPLICATION_ID,
            },
        )
        resp.raise_for_status()
        return resp.json()

    async def latest_reading(self) -> NormalizedReading | None:
        async with httpx.AsyncClient(timeout=10) as client:
            if self._session_id is None:
                self._session_id = await self._authenticate(client)

            values = await self._fetch_latest(client)
            if values is None:
                # Session expired server-side - re-authenticate once and retry.
                self._session_id = await self._authenticate(client)
                values = await self._fetch_latest(client)

            return _normalize(values[0]) if values else None

    async def _fetch_latest(self, client: httpx.AsyncClient) -> list[dict] | None:
        resp = await client.post(
            f"{self._base_url}/Publisher/ReadPublisherLatestGlucoseValues",
            params={"sessionId": self._session_id, "minutes": 10, "maxCount": 1},
        )
        if resp.status_code == 500:
            return None
        resp.raise_for_status()
        return resp.json()


class FakeDexcomClient:
    """Synthetic client for local dev/testing without real Dexcom
    credentials. Feed it raw Dexcom-shaped dicts (Value/Trend/WT) or
    already-normalized dicts - both are accepted."""

    def __init__(self, readings: list[dict]):
        self._readings = readings
        self._i = 0

    async def latest_reading(self) -> NormalizedReading | None:
        if not self._readings:
            return None
        raw = self._readings[min(self._i, len(self._readings) - 1)]
        self._i += 1
        if "value_mg_dl" in raw:
            return NormalizedReading(raw)
        return _normalize(raw)
