# Tennis Tracker

A tennis rankings and results app with **season data as of 15 July 2026**. It shows ATP and WTA rankings, country standings, the latest tournament results, player season profiles, and final match statistics. The current data snapshot covers Wimbledon 2026, but the app is tournament-agnostic — pages render whatever tournament the data provides.

**Safe default:** with no `VITE_API_BASE_URL`, the UI loads `frontend/src/data/snapshot.json` (no backend required — including static Vercel demos).

**Live path for Vercel:** set the frontend `VITE_API_BASE_URL` to a FastAPI host that runs with `TENNIS_DATA_SOURCE=live` and `API_TENNIS_KEY`. The UI then calls `/api/rankings/*`, `/api/results/latest`, `/api/players/{id}/season`, `/api/match/final`, and `/api/health`. Live refresh from [api-tennis.com](https://api-tennis.com/documentation) also remains available via the snapshot sync script.

## Stack

- **Frontend:** React, TypeScript, Vite, React Router
- **Backend (optional):** Python, FastAPI — kept for local API/contract work; not used by the deployed UI

## Project structure

```text
tennis-tracker/
├── vercel.json                 # Vercel build (frontend only)
├── backend/                    # optional FastAPI source of the snapshot
└── frontend/
    ├── src/
    │   ├── data/snapshot.json  # hardcoded season data
    │   └── api.ts              # local data accessors (no network)
    └── vite.config.ts
```

## Frontend setup

```bash
cd frontend
npm install
npm run dev
```

The app runs at `http://localhost:5173`. No API server is needed.

### Frontend tests

```bash
cd frontend
npm test
npm run test:watch
```

### Deploy to Vercel

From the repo root (uses root `vercel.json`):

```bash
npx vercel
```

Or set the Vercel project **Root Directory** to `frontend` and deploy that folder.

## Pages

- `/atp` — ATP singles rankings with country flags and ranking point changes
- `/wta` — WTA singles rankings
- `/countries` — Country rankings by combined ATP points
- `/results` — latest tournament results (currently Wimbledon 2026 men's singles draw finishers)
- `/players/:playerId` — Player season profile with tournament trajectory
- `/final` — latest final scoreboard, set scores, match stats, and key moments

## Data snapshot

All data reflects the tennis landscape as of **15 July 2026**, immediately after Wimbledon:

- **ATP #1:** Jannik Sinner (13,450 pts) — defended Wimbledon title
- **ATP #2:** Alexander Zverev (8,480 pts) — Wimbledon runner-up
- **WTA #1:** Aryna Sabalenka (8,550 pts)
- **Wimbledon women's champion:** Linda Noskova def. Karolina Muchova 6-2, 5-7, 6-3
- **Wimbledon men's final:** Sinner def. Zverev 6-7(7), 7-6(2), 6-3, 6-4

### Refresh from the static backend source

To rebuild `snapshot.json` from the hardcoded Python module (no API key):

```bash
cd backend
.venv/bin/python - <<'PY'
import json
from pathlib import Path
from app import tennis_data

out = Path('../frontend/src/data/snapshot.json')
payload = {
    'atpRankings': tennis_data.get_atp_rankings(),
    'wtaRankings': tennis_data.get_wta_rankings(),
    'countryRankings': tennis_data.get_country_rankings(),
    'latestResults': tennis_data.get_latest_results(),
    'finalMatch': tennis_data.get_final_match(),
    'playerSeasons': {
        str(pid): {'context': tennis_data.CONTEXT, **season}
        for pid, season in tennis_data.PLAYER_SEASONS.items()
    },
    'atpPlayerProfiles': {
        str(s['player_id']): {
            'player_id': s['player_id'],
            'full_name': s['full_name'],
            'name_acronym': s['name_acronym'],
            'country': s['country'],
            'country_colour': s['country_colour'],
            'photo_url': s['photo_url'],
        }
        for s in tennis_data.ATP_RANKINGS
    },
    'context': tennis_data.CONTEXT,
}
out.write_text(json.dumps(payload, indent=2) + '\n')
print('Wrote', out)
PY
```

### Refresh from api-tennis.com (live sync)

1. Copy `.env.example` to `.env` at the repo root and set your key:

```bash
cp .env.example .env
# edit .env — set API_TENNIS_KEY=... (never commit the real key)
```

2. Run the sync script (rate-limited to 3 req/s and 30 req/min; caches responses):

```bash
cd backend
.venv/bin/python scripts/sync_snapshot.py
```

This overwrites `frontend/src/data/snapshot.json` with mapped live data while preserving the existing response contract. Redeploy the frontend (or commit the updated snapshot) for Vercel to pick it up.

Optional date window overrides: `API_TENNIS_FIXTURE_DATE_START` / `API_TENNIS_FIXTURE_DATE_STOP`.

**History fields:** `position_start` is derived from provider `movement` when present; `points_start` is set equal to current `points` when prior points history is unavailable (fields remain present for the contract).

## Live FastAPI path (Vercel + API host)

### Backend env

Copy `.env.example` → `.env` on the API host (never commit real keys):

| Variable | Purpose |
|---|---|
| `API_TENNIS_KEY` | api-tennis.com key (required for live) |
| `TENNIS_DATA_SOURCE=live` | Serve routes from the sync layer |
| `API_TENNIS_BASE_URL` | Optional; defaults to `https://api.api-tennis.com/tennis/` |
| `CORS_ORIGINS` | Comma-separated frontend origins (include your Vercel URL) |

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
export API_TENNIS_KEY=your_key          # do not commit
export TENNIS_DATA_SOURCE=live
export CORS_ORIGINS=https://your-app.vercel.app,http://localhost:5173
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
```

By default (`TENNIS_DATA_SOURCE=snapshot` or unset) routes serve the hardcoded module — no key needed.

### Frontend env

Copy `frontend/.env.example` → `frontend/.env` (or set the var in the Vercel project):

```bash
# frontend/.env — leave empty for snapshot-only demos
VITE_API_BASE_URL=https://your-api-host
```

When `VITE_API_BASE_URL` is unset/empty, the UI keeps using local `snapshot.json`. When set, `frontend/src/api.ts` fetches from that FastAPI origin (in-memory cache; single gateway — pages never call `fetch` directly).
