from __future__ import annotations

import json

import httpx
import pytest

from app.api_tennis_client import ApiTennisClient, ApiTennisError
from app.rate_limit import SlidingWindowRateLimiter


def _handler(request: httpx.Request) -> httpx.Response:
    params = dict(request.url.params)
    assert params.get("APIkey") == "test-key"
    method = params.get("method")
    if method == "get_standings":
        return httpx.Response(
            200,
            json={
                "success": 1,
                "result": [
                    {
                        "place": "1",
                        "player": "Jannik Sinner",
                        "player_key": "1900",
                        "country": "Italy",
                        "points": "13450",
                        "movement": "0",
                    }
                ],
            },
        )
    if method == "get_players":
        return httpx.Response(
            200,
            json={"success": 1, "result": [{"player_key": params.get("player_key")}]},
        )
    return httpx.Response(200, json={"success": 0, "error": "unknown method"})


def test_client_returns_result_and_caches(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("API_TENNIS_KEY", raising=False)
    transport = httpx.MockTransport(_handler)
    limiter = SlidingWindowRateLimiter(max_per_second=3, max_per_minute=30)
    with ApiTennisClient(api_key="test-key", transport=transport, limiter=limiter) as client:
        first = client.get_standings("ATP")
        second = client.get_standings("ATP")
        assert first[0]["player"] == "Jannik Sinner"
        assert second == first
        # Cache hit should not consume another limiter slot beyond the first call.
        assert limiter.budget().remaining_per_second == 2


def test_client_requires_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("API_TENNIS_KEY", raising=False)
    transport = httpx.MockTransport(_handler)
    with ApiTennisClient(api_key="", transport=transport) as client:
        with pytest.raises(ApiTennisError, match="API_TENNIS_KEY"):
            client.get_standings("ATP")


def test_client_surfaces_upstream_failure() -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"success": 0, "error": "Invalid API key"})

    transport = httpx.MockTransport(fail)
    with ApiTennisClient(api_key="bad", transport=transport) as client:
        with pytest.raises(ApiTennisError, match="Invalid API key"):
            client.get("get_standings", event_type="ATP")


def test_client_passes_query_params() -> None:
    seen: dict[str, str] = {}

    def capture(request: httpx.Request) -> httpx.Response:
        seen.update(dict(request.url.params))
        return httpx.Response(200, content=json.dumps({"success": 1, "result": []}))

    transport = httpx.MockTransport(capture)
    with ApiTennisClient(api_key="test-key", transport=transport) as client:
        client.get_fixtures(date_start="2026-06-29", date_stop="2026-07-14", tournament_key=2053)
    assert seen["method"] == "get_fixtures"
    assert seen["tournament_key"] == "2053"
    assert seen["date_start"] == "2026-06-29"
