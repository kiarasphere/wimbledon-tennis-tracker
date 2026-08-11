"""Environment configuration for the Tennis Tracker BFF."""

from __future__ import annotations

import os
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()

DEFAULT_API_BASE = "https://api.api-tennis.com/tennis/"
DEFAULT_RANKINGS_TTL_SECONDS = 600
DEFAULT_FIXTURES_TTL_SECONDS = 90
DEFAULT_PLAYERS_TTL_SECONDS = 600


@lru_cache(maxsize=1)
def get_settings() -> dict:
    extra_origins = [
        origin.strip()
        for origin in os.getenv("CORS_ALLOW_ORIGINS", "").split(",")
        if origin.strip()
    ]
    return {
        "tennis_api_key": os.getenv("TENNIS_API_KEY", "").strip(),
        "tennis_api_base": os.getenv("TENNIS_API_BASE", DEFAULT_API_BASE).strip()
        or DEFAULT_API_BASE,
        "rankings_ttl_seconds": int(
            os.getenv("TENNIS_RANKINGS_TTL_SECONDS", str(DEFAULT_RANKINGS_TTL_SECONDS))
        ),
        "fixtures_ttl_seconds": int(
            os.getenv("TENNIS_FIXTURES_TTL_SECONDS", str(DEFAULT_FIXTURES_TTL_SECONDS))
        ),
        "players_ttl_seconds": int(
            os.getenv("TENNIS_PLAYERS_TTL_SECONDS", str(DEFAULT_PLAYERS_TTL_SECONDS))
        ),
        "cors_extra_origins": extra_origins,
    }


def live_enabled() -> bool:
    return bool(get_settings()["tennis_api_key"])


def clear_settings_cache() -> None:
    get_settings.cache_clear()
