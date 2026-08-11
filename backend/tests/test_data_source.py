from __future__ import annotations

import httpx
import pytest

from app import data_source
from app.schemas import PlayerRankingsResponse
from tests.test_api_tennis_sync import _mock_transport


def test_default_source_is_static_snapshot(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("API_TENNIS_KEY", raising=False)
    monkeypatch.setenv("TENNIS_DATA_SOURCE", "snapshot")
    payload = data_source.get_atp_rankings()
    PlayerRankingsResponse.model_validate(payload)
    assert payload["standings"][0]["full_name"] == "Jannik Sinner"
    assert payload["standings"][0]["player_id"] == 1  # synthetic snapshot ids


def test_live_source_uses_sync_layer(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TENNIS_DATA_SOURCE", "live")
    monkeypatch.setenv("API_TENNIS_KEY", "test-key")
    monkeypatch.setenv("API_TENNIS_FIXTURE_DATE_START", "2026-06-29")
    monkeypatch.setenv("API_TENNIS_FIXTURE_DATE_STOP", "2026-07-14")
    data_source.clear_live_cache()

    transport = httpx.MockTransport(_mock_transport)

    class FakeClient:
        def __init__(self, *args, **kwargs):
            from app.api_tennis_client import ApiTennisClient

            self._inner = ApiTennisClient(api_key="test-key", transport=transport)

        def __enter__(self):
            return self._inner

        def __exit__(self, *args):
            self._inner.close()

    monkeypatch.setattr(data_source, "ApiTennisClient", FakeClient)
    payload = data_source.get_atp_rankings()
    PlayerRankingsResponse.model_validate(payload)
    assert payload["standings"][0]["player_id"] == 1900
