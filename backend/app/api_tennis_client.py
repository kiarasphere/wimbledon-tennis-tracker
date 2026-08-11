"""Single gateway client for api-tennis.com with rate limiting and caching."""

from __future__ import annotations

import hashlib
import json
import threading
import time
from typing import Any, Callable

import httpx

from app.env import get_env
from app.rate_limit import RateLimitBudget, SlidingWindowRateLimiter

DEFAULT_BASE_URL = "https://api.api-tennis.com/tennis/"
DEFAULT_CACHE_TTL_SECONDS = 300.0


class ApiTennisError(RuntimeError):
    """Upstream api-tennis.com failure or misconfiguration."""


class ApiTennisClient:
    """All external tennis API calls must go through this client."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout: float = 30.0,
        cache_ttl_seconds: float = DEFAULT_CACHE_TTL_SECONDS,
        limiter: SlidingWindowRateLimiter | None = None,
        transport: httpx.BaseTransport | None = None,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.api_key = api_key if api_key is not None else get_env("API_TENNIS_KEY")
        self.base_url = (
            base_url
            if base_url is not None
            else (get_env("API_TENNIS_BASE_URL") or DEFAULT_BASE_URL)
        ).rstrip("/") + "/"
        self.timeout = timeout
        self.cache_ttl_seconds = cache_ttl_seconds
        self.limiter = limiter or SlidingWindowRateLimiter(max_per_second=3, max_per_minute=30)
        self._clock = clock or time.monotonic
        self._cache: dict[str, tuple[float, Any]] = {}
        self._cache_lock = threading.Lock()
        self._last_budget: RateLimitBudget | None = None
        self._client = httpx.Client(base_url=self.base_url, timeout=timeout, transport=transport)

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> ApiTennisClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    @property
    def last_budget(self) -> RateLimitBudget | None:
        return self._last_budget

    def clear_cache(self) -> None:
        with self._cache_lock:
            self._cache.clear()

    def _cache_key(self, method: str, params: dict[str, Any]) -> str:
        payload = json.dumps({"method": method, "params": params}, sort_keys=True, default=str)
        return hashlib.sha256(payload.encode()).hexdigest()

    def get(self, method: str, **params: Any) -> Any:
        """Call an api-tennis method. Returns the `result` field (list/dict)."""
        if not self.api_key:
            raise ApiTennisError(
                "API_TENNIS_KEY is not set. Copy .env.example to .env and set the key, "
                "or export API_TENNIS_KEY before running the sync."
            )

        query = {k: v for k, v in params.items() if v is not None}
        cache_key = self._cache_key(method, query)
        now = self._clock()
        with self._cache_lock:
            cached = self._cache.get(cache_key)
            if cached and cached[0] > now:
                return cached[1]

        self._last_budget = self.limiter.acquire()
        response = self._client.get(
            "",
            params={"method": method, "APIkey": self.api_key, **query},
        )
        try:
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise ApiTennisError(f"api-tennis HTTP error for {method}: {exc}") from exc

        try:
            body = response.json()
        except ValueError as exc:
            raise ApiTennisError(f"api-tennis returned non-JSON for {method}") from exc

        success = body.get("success")
        if success not in (1, "1", True):
            raise ApiTennisError(
                f"api-tennis method {method} failed: {body.get('error') or body}"
            )

        result = body.get("result")
        with self._cache_lock:
            self._cache[cache_key] = (self._clock() + self.cache_ttl_seconds, result)
        return result

    def get_standings(self, event_type: str) -> list[dict[str, Any]]:
        result = self.get("get_standings", event_type=event_type)
        return list(result or [])

    def get_events(self) -> list[dict[str, Any]]:
        result = self.get("get_events")
        return list(result or [])

    def get_tournaments(self) -> list[dict[str, Any]]:
        result = self.get("get_tournaments")
        return list(result or [])

    def get_fixtures(
        self,
        *,
        date_start: str,
        date_stop: str,
        tournament_key: str | int | None = None,
    ) -> list[dict[str, Any]]:
        result = self.get(
            "get_fixtures",
            date_start=date_start,
            date_stop=date_stop,
            tournament_key=tournament_key,
        )
        return list(result or [])

    def get_players(self, player_key: str | int) -> list[dict[str, Any]]:
        result = self.get("get_players", player_key=player_key)
        return list(result or [])
