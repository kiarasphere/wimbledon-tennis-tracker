"""Single rate-limited gateway client for API-Tennis.

Enforces 3 requests/second and 30 requests/minute with a short in-memory TTL cache.
All upstream calls must go through this module — never call the provider directly elsewhere.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections import deque
from typing import Any
from urllib.parse import urljoin

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)

MAX_PER_SECOND = 3
MAX_PER_MINUTE = 30
REQUEST_TIMEOUT_SECONDS = 20.0

EVENT_TYPE_ATP_SINGLES = "265"
EVENT_TYPE_WTA_SINGLES = "266"


class RateLimitExceeded(RuntimeError):
    """Raised when a call would exceed the configured API budget."""


class ApiTennisError(RuntimeError):
    """Raised when the upstream API returns an error or unexpected payload."""


class _RateLimiter:
    """Sliding-window limiter for both per-second and per-minute budgets."""

    def __init__(self, per_second: int = MAX_PER_SECOND, per_minute: int = MAX_PER_MINUTE) -> None:
        self.per_second = per_second
        self.per_minute = per_minute
        self._timestamps: deque[float] = deque()
        self._lock = asyncio.Lock()

    def _prune(self, now: float) -> None:
        while self._timestamps and now - self._timestamps[0] >= 60.0:
            self._timestamps.popleft()

    def remaining(self) -> dict[str, int]:
        now = time.monotonic()
        self._prune(now)
        in_last_second = sum(1 for ts in self._timestamps if now - ts < 1.0)
        return {
            "per_second": max(0, self.per_second - in_last_second),
            "per_minute": max(0, self.per_minute - len(self._timestamps)),
        }

    async def acquire(self) -> None:
        async with self._lock:
            while True:
                now = time.monotonic()
                self._prune(now)
                in_last_second = sum(1 for ts in self._timestamps if now - ts < 1.0)
                if in_last_second < self.per_second and len(self._timestamps) < self.per_minute:
                    self._timestamps.append(now)
                    return

                if len(self._timestamps) >= self.per_minute:
                    wait_for = 60.0 - (now - self._timestamps[0]) + 0.01
                else:
                    oldest_in_second = next(ts for ts in self._timestamps if now - ts < 1.0)
                    wait_for = 1.0 - (now - oldest_in_second) + 0.01
                await asyncio.sleep(max(wait_for, 0.01))


class _TtlCache:
    def __init__(self) -> None:
        self._store: dict[str, tuple[float, Any]] = {}

    def get(self, key: str) -> Any | None:
        item = self._store.get(key)
        if item is None:
            return None
        expires_at, value = item
        if time.monotonic() >= expires_at:
            del self._store[key]
            return None
        return value

    def set(self, key: str, value: Any, ttl_seconds: float) -> None:
        self._store[key] = (time.monotonic() + ttl_seconds, value)

    def clear(self) -> None:
        self._store.clear()


_limiter = _RateLimiter()
_cache = _TtlCache()
_client: httpx.AsyncClient | None = None


def _cache_key(method: str, params: dict[str, str]) -> str:
    items = "&".join(f"{k}={v}" for k, v in sorted(params.items()) if k != "APIkey")
    return f"{method}?{items}"


async def _get_client() -> httpx.AsyncClient:
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS)
    return _client


async def close_client() -> None:
    global _client
    if _client is not None and not _client.is_closed:
        await _client.aclose()
    _client = None


def clear_cache() -> None:
    _cache.clear()


def budget_state() -> dict[str, int]:
    return _limiter.remaining()


async def _request(method: str, params: dict[str, Any] | None = None, *, ttl_seconds: float) -> Any:
    settings = get_settings()
    api_key = settings["tennis_api_key"]
    if not api_key:
        raise ApiTennisError("TENNIS_API_KEY is not configured")

    query = {k: str(v) for k, v in (params or {}).items() if v is not None}
    query["method"] = method
    query["APIkey"] = api_key

    key = _cache_key(method, query)
    cached = _cache.get(key)
    if cached is not None:
        return cached

    await _limiter.acquire()
    # Re-check cache after waiting for a rate-limit slot.
    cached = _cache.get(key)
    if cached is not None:
        return cached

    base = settings["tennis_api_base"]
    if not base.endswith("/"):
        base = f"{base}/"
    url = urljoin(base, "")
    client = await _get_client()
    try:
        response = await client.get(url, params=query)
        response.raise_for_status()
        payload = response.json()
    except httpx.HTTPError as exc:
        raise ApiTennisError(f"Upstream request failed for {method}: {exc}") from exc
    except ValueError as exc:
        raise ApiTennisError(f"Invalid JSON from upstream for {method}") from exc

    if not isinstance(payload, dict) or payload.get("success") not in (1, "1", True):
        raise ApiTennisError(f"API-Tennis error for {method}: {payload!r}")

    result = payload.get("result")
    if result is None:
        raise ApiTennisError(f"API-Tennis returned empty result for {method}")

    _cache.set(key, result, ttl_seconds)
    return result


async def get_standings(event_type: str) -> list[dict[str, Any]]:
    settings = get_settings()
    result = await _request(
        "get_standings",
        {"event_type": event_type.upper()},
        ttl_seconds=settings["rankings_ttl_seconds"],
    )
    if not isinstance(result, list):
        raise ApiTennisError("Unexpected standings payload")
    return result


async def get_fixtures(
    *,
    date_start: str,
    date_stop: str,
    event_type_key: str | None = None,
    tournament_key: str | None = None,
    player_key: str | int | None = None,
) -> list[dict[str, Any]]:
    settings = get_settings()
    params: dict[str, Any] = {
        "date_start": date_start,
        "date_stop": date_stop,
    }
    if event_type_key:
        params["event_type_key"] = event_type_key
    if tournament_key:
        params["tournament_key"] = tournament_key
    if player_key is not None:
        params["player_key"] = player_key
    result = await _request(
        "get_fixtures",
        params,
        ttl_seconds=settings["fixtures_ttl_seconds"],
    )
    if not isinstance(result, list):
        # Some empty responses return empty string/dict
        return []
    return result


async def get_players(player_key: str | int) -> list[dict[str, Any]]:
    settings = get_settings()
    result = await _request(
        "get_players",
        {"player_key": player_key},
        ttl_seconds=settings["players_ttl_seconds"],
    )
    if not isinstance(result, list):
        return []
    return result
