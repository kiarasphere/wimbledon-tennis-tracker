# Tennis Tracker

A tennis rankings and results app. **Locally**, it fetches **live** ATP/WTA data through a FastAPI BFF backed by [API-Tennis](https://api-tennis.com/documentation). The UI keeps the same response contracts as before. A hardcoded post-Wimbledon snapshot (`frontend/src/data/snapshot.json`, 15 July 2026) remains as an offline / production-static fallback.

## Stack

- **Frontend:** React, TypeScript, Vite, React Router
- **Backend (local live mode):** Python, FastAPI — rate-limited BFF for API-Tennis
- **Provider:** [API-Tennis](https://api-tennis.com/documentation) (`https://api.api-tennis.com/tennis/`)

## Project structure

```text
tennis-tracker/
├── vercel.json                 # Vercel build (frontend only — snapshot mode)
├── backend/                    # live BFF + snapshot fallback
│   ├── .env.example
│   └── app/
│       ├── api_tennis_client.py
│       ├── live_data.py
│       └── tennis_data.py      # snapshot fallback
└── frontend/
    ├── .env.example
    ├── src/
    │   ├── data/snapshot.json  # offline / Vercel fallback
    │   └── api.ts              # HTTP → BFF in dev; snapshot in prod unless configured
    └── vite.config.ts
```

## Local live mode (recommended)

1. Get an API key from [api-tennis.com/admin.php](https://api-tennis.com/admin.php).
2. Start the backend with the key:

```bash
cd backend
python3 -m venv .venv          # once
.venv/bin/pip install -r requirements.txt
cp .env.example .env           # then set TENNIS_API_KEY=...
# or: export TENNIS_API_KEY=...
.venv/bin/uvicorn app.main:app --reload --port 8000
```

3. Start the frontend (defaults to `http://localhost:8000`):

```bash
cd frontend
cp .env.example .env           # optional; defaults already point at :8000
npm install
npm run dev
```

App: `http://localhost:5173`. Health check: `http://localhost:8000/api/health` → `{"status":"ok","data_source":"live"}`.

### Data source behavior

| Condition | Backend `data_source` | Frontend |
|-----------|----------------------|----------|
| `TENNIS_API_KEY` set | `live` (falls back to snapshot per-route if upstream fails) | Dev: HTTP to BFF |
| Key missing | `snapshot` | Dev: still calls BFF (which serves snapshot) |
| `VITE_USE_SNAPSHOT=true` | n/a | Bundled `snapshot.json` only |
| Vercel / `PROD` without `VITE_API_BASE_URL` | n/a | Bundled snapshot (no Python host in this repo yet) |

**Hosted live backend is a follow-up** — Vercel remains frontend-only static for now.

### Rate limits

All API-Tennis traffic goes through one backend gateway (`backend/app/api_tennis_client.py`):

- **3 requests/second**, **30 requests/minute**
- Short in-memory TTL cache (rankings ~10 min, fixtures ~90s, players ~10 min; overridable via env)
- Never call API-Tennis from the browser; never put `TENNIS_API_KEY` in Vite env

### Backend env (`backend/.env.example`)

- `TENNIS_API_KEY` — required for live
- `TENNIS_API_BASE` — default `https://api.api-tennis.com/tennis/`
- `TENNIS_RANKINGS_TTL_SECONDS` / `TENNIS_FIXTURES_TTL_SECONDS` / `TENNIS_PLAYERS_TTL_SECONDS`
- `CORS_ALLOW_ORIGINS` — optional comma-separated extras (`localhost:5173` always allowed)

### Frontend env (`frontend/.env.example`)

- `VITE_API_BASE_URL=http://localhost:8000`
- `VITE_USE_SNAPSHOT=true` — force offline snapshot

## Offline / snapshot-only frontend

```bash
cd frontend
VITE_USE_SNAPSHOT=true npm run dev
```

No backend required. Useful for static demos.

### Deploy to Vercel

From the repo root (uses root `vercel.json`):

```bash
npx vercel
```

Production builds use the bundled snapshot unless you set `VITE_API_BASE_URL` to a hosted BFF.

## Pages

- `/atp` — ATP singles rankings
- `/wta` — WTA singles rankings
- `/countries` — Country rankings by combined ATP points
- `/results` — latest relevant ATP singles tournament results
- `/players/:playerId` — Player season profile with recent trajectory
- `/final` — latest final scoreboard, set scores, match stats

## Tests

**Frontend** (`frontend/`):

```bash
npm test
npm run lint
npm run build
```

**Backend** (`backend/`):

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest
```

Live upstream calls are mocked in tests. Without `TENNIS_API_KEY`, routes serve the snapshot and `/api/health` reports `data_source: "snapshot"`.

## Regenerating the frontend snapshot (fallback data)

Canonical edit source for the offline snapshot is still `backend/app/tennis_data.py`:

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

After changing Pydantic schemas, refresh the OpenAPI fixtures:

```bash
backend/.venv/bin/python backend/scripts/export_openapi_contract.py
```
