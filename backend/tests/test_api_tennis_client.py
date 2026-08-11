from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from app import api_tennis_client as client


@pytest.mark.asyncio
async def test_get_standings_uses_cache_and_key(monkeypatch) -> None:
    monkeypatch.setenv("TENNIS_API_KEY", "secret")
    from app.config import clear_settings_cache

    clear_settings_cache()
    client.clear_cache()

    response = MagicMock()
    response.raise_for_status = MagicMock()
    response.json.return_value = {
        "success": 1,
        "result": [{"place": "1", "player": "A", "player_key": "1", "points": "10"}],
    }
    http = AsyncMock()
    http.is_closed = False
    http.get = AsyncMock(return_value=response)

    monkeypatch.setattr(client, "_client", http)

    first = await client.get_standings("ATP")
    second = await client.get_standings("ATP")

    assert first[0]["player"] == "A"
    assert second == first
    assert http.get.await_count == 1
    called_params = http.get.await_args.kwargs["params"]
    assert called_params["APIkey"] == "secret"
    assert called_params["method"] == "get_standings"
    assert called_params["event_type"] == "ATP"

    client.clear_cache()
    clear_settings_cache()


@pytest.mark.asyncio
async def test_missing_key_raises(monkeypatch) -> None:
    monkeypatch.delenv("TENNIS_API_KEY", raising=False)
    from app.config import clear_settings_cache

    clear_settings_cache()
    client.clear_cache()
    with pytest.raises(client.ApiTennisError):
        await client.get_standings("ATP")
