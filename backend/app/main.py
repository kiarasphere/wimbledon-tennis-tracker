from __future__ import annotations

import logging
from typing import Any, Awaitable, Callable

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app import live_data, tennis_data
from app.api_tennis_client import ApiTennisError, close_client
from app.config import get_settings, live_enabled
from app.live_data import ApiEmptyError
from app.schemas import (
    CountryRankingsResponse,
    FinalMatchResponse,
    HealthResponse,
    PlayerRankingsResponse,
    PlayerSeasonResponse,
    TournamentResultsResponse,
)
from app.tennis_data import PlayerNotFoundError

logger = logging.getLogger(__name__)

PLAYER_NOT_FOUND = "Player not found"

app = FastAPI(title="Tennis Tracker API", version="1.0.0")

_base_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]
_settings = get_settings()
_allow_origins = list(dict.fromkeys([*_base_origins, *_settings["cors_extra_origins"]]))

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allow_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("shutdown")
async def _shutdown() -> None:
    await close_client()


def _data_source() -> str:
    return "live" if live_enabled() else "snapshot"


async def _with_live_fallback(
    live_fn: Callable[[], Awaitable[dict[str, Any]]],
    snapshot_fn: Callable[[], dict[str, Any]],
    *,
    label: str,
) -> dict[str, Any]:
    """Prefer live API when TENNIS_API_KEY is set; fall back to snapshot on failure."""
    if not live_enabled():
        return snapshot_fn()
    try:
        return await live_fn()
    except PlayerNotFoundError:
        raise
    except (ApiTennisError, ApiEmptyError, Exception) as exc:
        logger.warning("Live %s failed (%s); using snapshot fallback", label, exc)
        return snapshot_fn()


@app.get("/api/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok", data_source=_data_source())


@app.get("/api/rankings/atp", response_model=PlayerRankingsResponse)
async def atp_rankings() -> PlayerRankingsResponse:
    payload = await _with_live_fallback(
        live_data.get_atp_rankings,
        tennis_data.get_atp_rankings,
        label="ATP rankings",
    )
    return PlayerRankingsResponse.model_validate(payload)


@app.get("/api/rankings/wta", response_model=PlayerRankingsResponse)
async def wta_rankings() -> PlayerRankingsResponse:
    payload = await _with_live_fallback(
        live_data.get_wta_rankings,
        tennis_data.get_wta_rankings,
        label="WTA rankings",
    )
    return PlayerRankingsResponse.model_validate(payload)


@app.get("/api/rankings/countries", response_model=CountryRankingsResponse)
async def country_rankings() -> CountryRankingsResponse:
    payload = await _with_live_fallback(
        live_data.get_country_rankings,
        tennis_data.get_country_rankings,
        label="country rankings",
    )
    return CountryRankingsResponse.model_validate(payload)


@app.get("/api/results/latest", response_model=TournamentResultsResponse)
async def latest_results() -> TournamentResultsResponse:
    payload = await _with_live_fallback(
        live_data.get_latest_results,
        tennis_data.get_latest_results,
        label="latest results",
    )
    return TournamentResultsResponse.model_validate(payload)


@app.get("/api/players/{player_id}/season", response_model=PlayerSeasonResponse)
async def player_season_stats(player_id: int) -> PlayerSeasonResponse:
    if live_enabled():
        try:
            payload = await live_data.get_player_season(player_id)
            return PlayerSeasonResponse.model_validate(payload)
        except PlayerNotFoundError:
            pass
        except (ApiTennisError, Exception) as exc:
            logger.warning("Live player season failed (%s); trying snapshot", exc)

    try:
        return PlayerSeasonResponse.model_validate(tennis_data.get_player_season(player_id))
    except PlayerNotFoundError as exc:
        raise HTTPException(status_code=404, detail=PLAYER_NOT_FOUND) from exc


@app.get("/api/match/final", response_model=FinalMatchResponse)
async def final_match() -> FinalMatchResponse:
    payload = await _with_live_fallback(
        live_data.get_final_match,
        tennis_data.get_final_match,
        label="final match",
    )
    return FinalMatchResponse.model_validate(payload)
