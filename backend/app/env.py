"""Load environment variables from process env and an optional repo-root `.env`."""

from __future__ import annotations

import os
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_ENV_PATH = _REPO_ROOT / ".env"
_LOADED = False


def load_dotenv(path: Path | None = None) -> None:
    """Parse a simple KEY=VALUE .env file into os.environ (does not override)."""
    global _LOADED
    env_path = path or _DEFAULT_ENV_PATH
    if not env_path.is_file():
        _LOADED = True
        return

    for raw_line in env_path.read_text().splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip("'").strip('"')
        if key and key not in os.environ:
            os.environ[key] = value
    _LOADED = True


def get_env(name: str, default: str | None = None) -> str | None:
    if not _LOADED:
        load_dotenv()
    return os.environ.get(name, default)


def tennis_data_source() -> str:
    """Return 'snapshot' (default) or 'live'."""
    value = (get_env("TENNIS_DATA_SOURCE", "snapshot") or "snapshot").strip().lower()
    return value if value in {"snapshot", "live"} else "snapshot"
