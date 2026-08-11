"""Choose static snapshot vs live api-tennis sync for FastAPI routes.

Default is always the hardcoded snapshot (`TENNIS_DATA_SOURCE=snapshot`).
Set `TENNIS_DATA_SOURCE=live` and `API_TENNIS_KEY` to serve freshly synced data.
The Vercel frontend continues to read `frontend/src/data/snapshot.json` unless
that file is regenerated via `backend/scripts/sync_snapshot.py`.
"""

from __future__ import annotations

import threading
from typing import Any

from app import tennis_data
from app.api_tennis_client import ApiTennisClient, ApiTennisError
from app.api_tennis_sync import TennisSnapshotSync
from app.env import tennis_data_source

_live_lock = threading.Lock()
_live_snapshot: dict[str, Any] | None = None

# Same exception class as tennis_data so snapshot and live paths share handlers.
PlayerNotFoundError = tennis_data.PlayerNotFoundError


def clear_live_cache() -> None:
    global _live_snapshot
    with _live_lock:
        _live_snapshot = None


def _load_live_snapshot() -> dict[str, Any]:
    global _live_snapshot
    with _live_lock:
        if _live_snapshot is not None:
            return _live_snapshot
        with ApiTennisClient() as client:
            _live_snapshot = TennisSnapshotSync(client).build_snapshot()
            return _live_snapshot


def get_atp_rankings() -> dict[str, Any]:
    if tennis_data_source() != "live":
        return tennis_data.get_atp_rankings()
    return _load_live_snapshot()["atpRankings"]


def get_wta_rankings() -> dict[str, Any]:
    if tennis_data_source() != "live":
        return tennis_data.get_wta_rankings()
    return _load_live_snapshot()["wtaRankings"]


def get_country_rankings() -> dict[str, Any]:
    if tennis_data_source() != "live":
        return tennis_data.get_country_rankings()
    return _load_live_snapshot()["countryRankings"]


def get_latest_results() -> dict[str, Any]:
    if tennis_data_source() != "live":
        return tennis_data.get_latest_results()
    return _load_live_snapshot()["latestResults"]


def get_final_match() -> dict[str, Any]:
    if tennis_data_source() != "live":
        return tennis_data.get_final_match()
    return _load_live_snapshot()["finalMatch"]


def get_player_season(player_id: int) -> dict[str, Any]:
    if tennis_data_source() != "live":
        return tennis_data.get_player_season(player_id)

    snapshot = _load_live_snapshot()
    season = snapshot["playerSeasons"].get(str(player_id))
    if season is not None:
        return season

    profile = snapshot["atpPlayerProfiles"].get(str(player_id))
    if profile is None:
        # Fall back to standings rows (ATP then WTA).
        for key in ("atpRankings", "wtaRankings"):
            for standing in snapshot[key]["standings"]:
                if standing["player_id"] == player_id:
                    profile = {
                        "player_id": standing["player_id"],
                        "full_name": standing["full_name"],
                        "name_acronym": standing["name_acronym"],
                        "country": standing["country"],
                        "country_colour": standing["country_colour"],
                        "photo_url": standing["photo_url"],
                    }
                    break
            if profile is not None:
                break

    if profile is None:
        raise PlayerNotFoundError(f"Player {player_id} not found")

    return {
        "context": snapshot["context"],
        "player": profile,
        "summary": {
            "titles": 0,
            "grand_slams": 0,
            "best_result": None,
            "best_result_tournament": None,
            "matches_won": 0,
            "matches_lost": 0,
            "win_pct": 0.0,
        },
        "trajectory": [],
    }


def ensure_live_configured() -> None:
    """Raise a clear error if live mode is selected without a key."""
    if tennis_data_source() == "live":
        try:
            _load_live_snapshot()
        except ApiTennisError:
            raise
