from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from app import live_data
from app.schemas import (
    CountryRankingsResponse,
    FinalMatchResponse,
    PlayerRankingsResponse,
    PlayerSeasonResponse,
    TournamentResultsResponse,
)


STANDINGS = [
    {
        "place": "1",
        "player": "Jannik Sinner",
        "player_key": "2072",
        "league": "ATP",
        "movement": "same",
        "country": "Italy",
        "points": "13450",
    },
    {
        "place": "2",
        "player": "Carlos Alcaraz",
        "player_key": "2073",
        "league": "ATP",
        "movement": "up",
        "country": "Spain",
        "points": "9000",
    },
    {
        "place": "3",
        "player": "Alexander Zverev",
        "player_key": "1980",
        "league": "ATP",
        "movement": "down",
        "country": "Germany",
        "points": "8000",
    },
]

FIXTURES = [
    {
        "event_key": "1",
        "event_date": "2026-08-10",
        "event_first_player": "J. Sinner",
        "first_player_key": "2072",
        "event_second_player": "A. Zverev",
        "second_player_key": "1980",
        "event_final_result": "2 - 0",
        "event_winner": "First Player",
        "event_status": "Finished",
        "event_type_type": "Atp Singles",
        "tournament_name": "ATP 500 Washington",
        "tournament_key": "9001",
        "tournament_round": "Final",
        "tournament_season": "2026",
        "event_qualification": "False",
        "event_first_player_logo": None,
        "event_second_player_logo": None,
        "scores": [
            {"score_first": "6", "score_second": "3", "score_set": "1"},
            {"score_first": "7", "score_second": "6", "score_set": "2"},
        ],
        "statistics": [
            {
                "player_key": "2072",
                "stat_name": "Aces",
                "stat_value": "8",
            },
            {
                "player_key": "2072",
                "stat_name": "Double Faults",
                "stat_value": "1",
            },
            {
                "player_key": "2072",
                "stat_name": "1st serve",
                "stat_value": "68%",
            },
            {
                "player_key": "2072",
                "stat_name": "Break points saved",
                "stat_value": "2/3",
                "stat_won": 2,
                "stat_total": 3,
            },
            {
                "player_key": "1980",
                "stat_name": "Aces",
                "stat_value": "5",
            },
        ],
    },
    {
        "event_key": "2",
        "event_date": "2026-08-09",
        "event_first_player": "J. Sinner",
        "first_player_key": "2072",
        "event_second_player": "B. Shelton",
        "second_player_key": "3001",
        "event_final_result": "2 - 0",
        "event_winner": "First Player",
        "event_status": "Finished",
        "event_type_type": "Atp Singles",
        "tournament_name": "ATP 500 Washington",
        "tournament_key": "9001",
        "tournament_round": "Semi-final",
        "tournament_season": "2026",
        "event_qualification": "False",
        "scores": [
            {"score_first": "6", "score_second": "4", "score_set": "1"},
            {"score_first": "6", "score_second": "2", "score_set": "2"},
        ],
        "statistics": [],
    },
    {
        "event_key": "3",
        "event_date": "2026-08-08",
        "event_first_player": "A. Challenger",
        "first_player_key": "1",
        "event_second_player": "B. Challenger",
        "second_player_key": "2",
        "event_final_result": "2 - 0",
        "event_winner": "First Player",
        "event_status": "Finished",
        "event_type_type": "Challenger Men Singles",
        "tournament_name": "Some Challenger",
        "tournament_key": "111",
        "tournament_round": "Final",
        "tournament_season": "2026",
        "event_qualification": "False",
        "scores": [],
        "statistics": [],
    },
]


@pytest.mark.asyncio
async def test_map_atp_rankings(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.live_data.client.get_standings",
        AsyncMock(return_value=STANDINGS),
    )
    payload = await live_data.get_atp_rankings()
    PlayerRankingsResponse.model_validate(payload)
    assert payload["standings"][0]["player_id"] == 2072
    assert payload["standings"][0]["country"] == "ITA"
    assert payload["standings"][1]["position_start"] == 3  # moved up
    assert payload["standings"][2]["position_start"] == 2  # moved down


@pytest.mark.asyncio
async def test_map_country_rankings(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.live_data.client.get_standings",
        AsyncMock(return_value=STANDINGS),
    )
    payload = await live_data.get_country_rankings()
    CountryRankingsResponse.model_validate(payload)
    assert payload["standings"][0]["country"] == "ITA"
    assert payload["standings"][0]["points"] == 13450


@pytest.mark.asyncio
async def test_latest_results_prefers_atp_over_challenger(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.live_data.client.get_fixtures",
        AsyncMock(return_value=FIXTURES),
    )
    payload = await live_data.get_latest_results()
    TournamentResultsResponse.model_validate(payload)
    assert "Washington" in (payload["context"]["tournament_name"] or "")
    assert payload["results"][0]["round_reached"] == "Champion"
    assert payload["results"][0]["full_name"] == "J. Sinner"


@pytest.mark.asyncio
async def test_final_match_maps_stats(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.live_data.client.get_fixtures",
        AsyncMock(return_value=FIXTURES),
    )
    payload = await live_data.get_final_match()
    FinalMatchResponse.model_validate(payload)
    assert payload["match"]["winner"]["player_id"] == 2072
    assert payload["match"]["stats"]["winner"]["aces"] == 8
    assert payload["match"]["sets"][0]["winner_games"] == 6


@pytest.mark.asyncio
async def test_player_season(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.live_data.client.get_players",
        AsyncMock(
            return_value=[
                {
                    "player_key": "2072",
                    "player_name": "J. Sinner",
                    "player_country": "Italy",
                    "player_logo": "https://example.com/sinner.jpg",
                    "stats": [
                        {
                            "season": "2026",
                            "type": "singles",
                            "rank": "1",
                            "titles": "3",
                            "matches_won": "40",
                            "matches_lost": "5",
                        }
                    ],
                }
            ]
        ),
    )
    monkeypatch.setattr(
        "app.live_data.client.get_fixtures",
        AsyncMock(return_value=FIXTURES),
    )
    payload = await live_data.get_player_season(2072)
    PlayerSeasonResponse.model_validate(payload)
    assert payload["summary"]["titles"] == 3
    assert payload["player"]["country"] == "ITA"
    assert len(payload["trajectory"]) >= 1
