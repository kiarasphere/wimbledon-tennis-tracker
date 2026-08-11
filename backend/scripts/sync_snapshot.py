#!/usr/bin/env python3
"""Regenerate frontend/src/data/snapshot.json from api-tennis.com.

Requires API_TENNIS_KEY (see repo-root .env.example). Does not change default
runtime behavior — the UI keeps using the committed snapshot until you run this
script and redeploy/commit the updated JSON.

Usage (from repo root or backend/):

    export API_TENNIS_KEY=your_key
    backend/.venv/bin/python backend/scripts/sync_snapshot.py

Optional:

    API_TENNIS_FIXTURE_DATE_START=2026-06-29
    API_TENNIS_FIXTURE_DATE_STOP=2026-07-14
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.api_tennis_client import ApiTennisClient, ApiTennisError  # noqa: E402
from app.api_tennis_sync import TennisSnapshotSync  # noqa: E402
from app.env import load_dotenv  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        type=Path,
        default=REPO_ROOT / "frontend" / "src" / "data" / "snapshot.json",
        help="Output snapshot path (default: frontend/src/data/snapshot.json)",
    )
    parser.add_argument(
        "--max-player-profiles",
        type=int,
        default=4,
        help="Cap get_players calls to limit free-trial quota burn (default: 4)",
    )
    args = parser.parse_args()

    load_dotenv(REPO_ROOT / ".env")

    try:
        with ApiTennisClient() as client:
            payload = TennisSnapshotSync(client).build_snapshot(
                max_player_profiles=args.max_player_profiles
            )
            budget = client.last_budget
    except ApiTennisError as exc:
        print(f"sync failed: {exc}", file=sys.stderr)
        return 1

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2) + "\n")
    print(f"Wrote {args.out}")
    if budget is not None:
        print(
            "rate-limit remaining: "
            f"{budget.remaining_per_second}/s, {budget.remaining_per_minute}/min"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
