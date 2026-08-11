from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from app.schemas import (
    CountryRankingsResponse,
    FinalMatchResponse,
    PlayerRankingsResponse,
    PlayerSeasonResponse,
    TournamentResultsResponse,
)


def test_health_returns_snapshot_without_key(client) -> None:
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "data_source": "snapshot"}


def test_health_returns_live_with_key(client, live_key) -> None:
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "data_source": "live"}


def test_atp_rankings_returns_200(client) -> None:
    res = client.get("/api/rankings/atp")

    assert res.status_code == 200
    payload = res.json()
    assert "context" in payload
    assert "standings" in payload
    assert len(payload["standings"]) >= 10
    PlayerRankingsResponse.model_validate(payload)


def test_wta_rankings_returns_200(client) -> None:
    res = client.get("/api/rankings/wta")

    assert res.status_code == 200
    payload = res.json()
    assert len(payload["standings"]) >= 10
    PlayerRankingsResponse.model_validate(payload)


def test_country_rankings_returns_200(client) -> None:
    res = client.get("/api/rankings/countries")

    assert res.status_code == 200
    payload = res.json()
    assert len(payload["standings"]) >= 5
    CountryRankingsResponse.model_validate(payload)


def test_latest_results_returns_200(client) -> None:
    res = client.get("/api/results/latest")

    assert res.status_code == 200
    payload = res.json()
    assert payload["results"][0]["full_name"] == "Jannik Sinner"
    TournamentResultsResponse.model_validate(payload)


def test_player_season_returns_200(client) -> None:
    res = client.get("/api/players/1/season")

    assert res.status_code == 200
    payload = res.json()
    assert payload["player"]["full_name"] == "Jannik Sinner"
    PlayerSeasonResponse.model_validate(payload)


def test_player_season_returns_404_for_unknown(client) -> None:
    res = client.get("/api/players/9999/season")

    assert res.status_code == 404
    assert res.json()["detail"] == "Player not found"


def test_final_match_returns_200(client) -> None:
    res = client.get("/api/match/final")

    assert res.status_code == 200
    payload = res.json()
    assert payload["match"]["winner"]["full_name"] == "Jannik Sinner"
    FinalMatchResponse.model_validate(payload)


def test_atp_rankings_uses_live_when_key_set(client, live_key, monkeypatch) -> None:
    live_payload = {
        "context": {
            "year": 2026,
            "tournament_id": 20260811,
            "tournament_name": "ATP Rankings",
            "tournament_official_name": "ATP Singles Rankings",
            "country_name": None,
            "location": None,
            "surface": None,
            "event_name": "ATP Live Rankings",
            "date_start": "2026-08-11",
        },
        "standings": [
            {
                "position": 1,
                "position_start": 1,
                "player_id": 2072,
                "full_name": "Live Player",
                "name_acronym": "LIV",
                "country": "ITA",
                "country_colour": "009246",
                "photo_url": None,
                "points": 10000,
                "points_start": 10000,
            }
        ],
    }
    monkeypatch.setattr(
        "app.main.live_data.get_atp_rankings",
        AsyncMock(return_value=live_payload),
    )

    res = client.get("/api/rankings/atp")
    assert res.status_code == 200
    assert res.json()["standings"][0]["full_name"] == "Live Player"


def test_atp_rankings_falls_back_when_live_fails(client, live_key, monkeypatch) -> None:
    monkeypatch.setattr(
        "app.main.live_data.get_atp_rankings",
        AsyncMock(side_effect=RuntimeError("upstream down")),
    )

    res = client.get("/api/rankings/atp")
    assert res.status_code == 200
    payload = res.json()
    assert payload["standings"][0]["full_name"] == "Jannik Sinner"
    PlayerRankingsResponse.model_validate(payload)


@pytest.mark.asyncio
async def test_player_season_live_404_falls_back_then_404(client, live_key, monkeypatch) -> None:
    from app.tennis_data import PlayerNotFoundError

    monkeypatch.setattr(
        "app.main.live_data.get_player_season",
        AsyncMock(side_effect=PlayerNotFoundError("missing")),
    )
    res = client.get("/api/players/9999/season")
    assert res.status_code == 404
