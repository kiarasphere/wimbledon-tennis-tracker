from __future__ import annotations

import httpx
import pytest

from app.api_tennis_client import ApiTennisClient
from app.api_tennis_sync import (
    TennisSnapshotSync,
    _is_final_round,
    _normalize_round,
    aggregate_country_standings,
    build_season_context,
    discover_wimbledon_tournament,
    map_final_match,
    map_player_season,
    map_player_standing,
    map_tournament_results,
    name_acronym,
)
from app.schemas import (
    CountryStanding,
    FinalMatch,
    PlayerSeasonResponse,
    PlayerStanding,
    TournamentResult,
)


ATP_STANDINGS = [
    {
        "place": "1",
        "player": "Jannik Sinner",
        "player_key": "1900",
        "country": "Italy",
        "points": "13450",
        "movement": "0",
    },
    {
        "place": "2",
        "player": "Alexander Zverev",
        "player_key": "1901",
        "country": "Germany",
        "points": "8480",
        "movement": "+1",
    },
    {
        "place": "3",
        "player": "Carlos Alcaraz",
        "player_key": "1902",
        "country": "Spain",
        "points": "8160",
        "movement": "-1",
    },
]

WTA_STANDINGS = [
    {
        "place": "1",
        "player": "Aryna Sabalenka",
        "player_key": "2100",
        "country": "Belarus",
        "points": "8550",
        "movement": "0",
    }
]

TOURNAMENTS = [
    {
        "tournament_key": "9999",
        "tournament_name": "Wimbledon Doubles",
        "tournament_name_official": "The Championships Doubles",
        "event_type_type": "Atp Doubles",
        "tournament_season": "2026",
        "tournament_start": "2026-06-29",
        "tournament_end": "2026-07-12",
        "tournament_location": "London",
        "tournament_country": "United Kingdom",
        "tournament_surface": "Grass",
    },
    {
        "tournament_key": "2053",
        "tournament_name": "Wimbledon",
        "tournament_name_official": "The Championships, Wimbledon",
        "event_type_type": "Atp Singles",
        "tournament_season": "2026",
        "tournament_start": "2026-06-29",
        "tournament_end": "2026-07-12",
        "tournament_location": "London",
        "tournament_country": "United Kingdom",
        "tournament_surface": "Grass",
    },
]

FINAL_FIXTURE = {
    "event_key": "5001",
    "event_date": "2026-07-12",
    "event_first_player": "Jannik Sinner",
    "first_player_key": "1900",
    "event_second_player": "Alexander Zverev",
    "second_player_key": "1901",
    "event_final_result": "6 - 7, 7 - 6, 6 - 3, 6 - 4",
    "event_winner": "First Player",
    "event_status": "Finished",
    "tournament_round": "Final",
    "tournament_key": "2053",
    "first_player_logo": "https://example.com/sinner.png",
    "second_player_logo": "https://example.com/zverev.png",
    "event_stadium": "Centre Court",
    "event_duration_minutes": "226",
    "scores": [
        {"score_first": "6", "score_second": "7(7)"},
        {"score_first": "7(7)", "score_second": "6"},
        {"score_first": "6", "score_second": "3"},
        {"score_first": "6", "score_second": "4"},
    ],
    "statistics": [
        {
            "stat_name": "Aces",
            "first_player": "14",
            "second_player": "13",
        },
        {
            "stat_name": "Double Faults",
            "first_player": "2",
            "second_player": "4",
        },
        {
            "stat_name": "1st Serve %",
            "first_player": "68%",
            "second_player": "72%",
        },
        {
            "stat_name": "Break Points Saved",
            "first_player": "1/1",
            "second_player": "2/5",
        },
    ],
}

SEMI_FIXTURE = {
    "event_key": "5000",
    "event_date": "2026-07-10",
    "event_first_player": "Jannik Sinner",
    "first_player_key": "1900",
    "event_second_player": "Novak Djokovic",
    "second_player_key": "1907",
    "event_final_result": "6 - 4, 6 - 4, 6 - 4",
    "event_winner": "First Player",
    "event_status": "Finished",
    "tournament_round": "Semifinal",
    "tournament_key": "2053",
}


def test_name_acronym_uses_last_token() -> None:
    assert name_acronym("Jannik Sinner") == "SIN"
    assert name_acronym("Felix Auger-Aliassime") == "AUG"


def test_map_player_standing_uses_provider_ids_and_iso3() -> None:
    mapped = map_player_standing(ATP_STANDINGS[1])
    PlayerStanding.model_validate(mapped)
    assert mapped["player_id"] == 1901
    assert mapped["country"] == "GER"
    assert mapped["country_colour"] == "FFCE00"
    # movement +1 → climbed from position 3
    assert mapped["position"] == 2
    assert mapped["position_start"] == 3
    # points history unavailable → equal current (documented)
    assert mapped["points_start"] == mapped["points"]


def test_aggregate_country_standings() -> None:
    standings = [map_player_standing(r) for r in ATP_STANDINGS]
    countries = aggregate_country_standings(standings)
    for row in countries:
        CountryStanding.model_validate(row)
    assert countries[0]["country"] == "ITA"
    assert countries[0]["player_count"] == 1


def test_discover_wimbledon_prefers_atp_singles() -> None:
    found = discover_wimbledon_tournament(TOURNAMENTS, prefer="atp")
    assert found is not None
    assert found["tournament_key"] == "2053"


def test_normalize_round_accepts_prefixed_live_labels() -> None:
    assert _normalize_round("final") == "Final"
    assert _normalize_round("Finals") == "Final"
    assert _normalize_round("ATP Wimbledon - Final") == "Final"
    assert _normalize_round("ATP Wimbledon - Semifinal") == "Semifinal"
    assert _normalize_round("WTA Wimbledon Final") == "Final"
    assert _is_final_round("ATP Wimbledon - Final")
    assert not _is_final_round("ATP Wimbledon - Semifinal")


def test_map_tournament_results_and_final_match() -> None:
    standings = {s["player_id"]: s for s in (map_player_standing(r) for r in ATP_STANDINGS)}
    fixtures = [SEMI_FIXTURE, FINAL_FIXTURE]
    results = map_tournament_results(fixtures, standings_by_id=standings)
    for row in results:
        TournamentResult.model_validate(row)
    assert results[0]["round_reached"] == "Champion"
    assert results[0]["player_id"] == 1900

    context = build_season_context(TOURNAMENTS[1])
    match = map_final_match(fixtures, context=context, standings_by_id=standings)
    assert match is not None
    FinalMatch.model_validate(match)
    assert match["winner"]["full_name"] == "Jannik Sinner"
    assert match["stats"]["winner"]["aces"] == 14
    assert match["stats"]["runner_up"]["break_points_saved"] == "2/5"
    assert match["highlights"] == []


def test_map_final_match_accepts_prefixed_tournament_round() -> None:
    """Live api-tennis fixtures use labels like 'ATP Wimbledon - Final'."""
    standings = {s["player_id"]: s for s in (map_player_standing(r) for r in ATP_STANDINGS)}
    prefixed_final = {**FINAL_FIXTURE, "tournament_round": "ATP Wimbledon - Final"}
    prefixed_semi = {**SEMI_FIXTURE, "tournament_round": "ATP Wimbledon - Semifinal"}
    fixtures = [prefixed_semi, prefixed_final]

    results = map_tournament_results(fixtures, standings_by_id=standings)
    assert results[0]["round_reached"] == "Champion"
    assert results[0]["player_id"] == 1900
    djokovic = next(r for r in results if r["player_id"] == 1907)
    assert djokovic["round_reached"] == "Semifinal"

    context = build_season_context(TOURNAMENTS[1])
    match = map_final_match(fixtures, context=context, standings_by_id=standings)
    assert match is not None
    FinalMatch.model_validate(match)
    assert match["winner"]["player_id"] == 1900
    assert match["runner_up"]["player_id"] == 1901


def test_map_player_season_partial_stats() -> None:
    standing = map_player_standing(ATP_STANDINGS[0])
    context = build_season_context(TOURNAMENTS[1])
    season = map_player_season(
        {
            "player_key": "1900",
            "player_name": "Jannik Sinner",
            "player_country": "Italy",
            "player_logo": "https://example.com/sinner.png",
            "stats": [{"season": "2026", "titles": 3, "matches_won": 42, "matches_lost": 5}],
        },
        standing=standing,
        context=context,
        fixtures=[FINAL_FIXTURE],
    )
    PlayerSeasonResponse.model_validate({"context": context, **season})
    assert season["summary"]["titles"] == 3
    assert season["summary"]["win_pct"] == 89.4


def _mock_transport(request: httpx.Request) -> httpx.Response:
    method = request.url.params.get("method")
    if method == "get_standings":
        event_type = request.url.params.get("event_type")
        result = ATP_STANDINGS if event_type == "ATP" else WTA_STANDINGS
        return httpx.Response(200, json={"success": 1, "result": result})
    if method == "get_tournaments":
        return httpx.Response(200, json={"success": 1, "result": TOURNAMENTS})
    if method == "get_fixtures":
        return httpx.Response(200, json={"success": 1, "result": [SEMI_FIXTURE, FINAL_FIXTURE]})
    if method == "get_players":
        key = request.url.params.get("player_key")
        return httpx.Response(
            200,
            json={
                "success": 1,
                "result": [
                    {
                        "player_key": key,
                        "player_name": "Jannik Sinner" if key == "1900" else "Player",
                        "player_country": "Italy",
                        "stats": [{"season": "2026", "titles": 1, "matches_won": 10, "matches_lost": 2}],
                    }
                ],
            },
        )
    return httpx.Response(200, json={"success": 0, "error": method})


def test_build_snapshot_contract_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("API_TENNIS_FIXTURE_DATE_START", "2026-06-29")
    monkeypatch.setenv("API_TENNIS_FIXTURE_DATE_STOP", "2026-07-14")
    transport = httpx.MockTransport(_mock_transport)
    with ApiTennisClient(api_key="test-key", transport=transport) as client:
        payload = TennisSnapshotSync(client).build_snapshot(max_player_profiles=2)

    assert set(payload) >= {
        "atpRankings",
        "wtaRankings",
        "countryRankings",
        "latestResults",
        "finalMatch",
        "playerSeasons",
        "atpPlayerProfiles",
        "context",
    }
    assert payload["atpRankings"]["standings"][0]["player_id"] == 1900
    assert "1900" in payload["playerSeasons"]
    assert payload["finalMatch"]["match"]["winner"]["player_id"] == 1900
