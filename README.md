# Tennis Tracker

A tennis rankings and results app with **hardcoded data as of 15 July 2026**. It shows ATP and WTA rankings, country standings, the latest tournament results, player season profiles, and final match statistics. The current data snapshot covers Wimbledon 2026, but the app is tournament-agnostic — pages render whatever tournament the data provides.

**Frontend-only:** the UI loads data from `frontend/src/data/snapshot.json`. No backend is required to run or deploy the app (including on Vercel).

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

To refresh the frontend snapshot from the optional backend source:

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

## Optional backend

The FastAPI app in `backend/` still exposes the same snapshot over HTTP for local API experiments. It is not required for the UI.

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --reload --port 8000
```

## Datadog instrumentation (backend)

The optional FastAPI backend is instrumented with [`ddtrace`](https://ddtrace.readthedocs.io/) for APM and structured JSON logs under **`service:tennis-tracker`**. Telemetry is intended for Datadog site **US5** (`us5.datadoghq.com`).

**Frontend RUM is not included** — the Vite/React UI is a static snapshot client with no Datadog RUM SDK today; adding RUM would be a separate frontend change (application ID, client token, and bootstrapping in `main.tsx`).

### Required / recommended env vars

Copy `backend/.env.example` and export values before starting the API (never commit real keys):

| Variable | Purpose | Example |
|---|---|---|
| `DD_SERVICE` | Unified service name (**must** be `tennis-tracker`) | `tennis-tracker` |
| `DD_ENV` | Environment tag (`$env` on the dashboard) | `dev` / `staging` / `prod` |
| `DD_VERSION` | Version tag | `1.0.0` |
| `DD_SITE` | Datadog site | `us5.datadoghq.com` |
| `DD_TRACE_ENABLED` | Enable APM patching (default `true`) | `true` |
| `DD_LOGS_INJECTION` | Correlate logs with traces | `true` |
| `DD_API_KEY` | Agent install / intake (**secret**) | from Datadog org settings |
| `DD_APP_KEY` | Optional API/app automations (**secret**) | from Datadog org settings |
| `DD_AGENT_HOST` | Agent host if not localhost | `127.0.0.1` |
| `LOG_LEVEL` | Python log level | `INFO` |

### Run locally with a Datadog Agent

1. Install the [Datadog Agent](https://docs.datadoghq.com/agent/) with your API key and **`DD_SITE=us5.datadoghq.com`**.
2. Enable APM (`apm_config.enabled: true`) and collect container/process stdout logs (JSON lines include `service`, `env`, `status`).
3. Start the API:

```bash
cd backend
export DD_SERVICE=tennis-tracker
export DD_ENV=dev
export DD_VERSION=1.0.0
export DD_SITE=us5.datadoghq.com
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
```

4. Generate traffic (hits + an error log):

```bash
curl -s http://127.0.0.1:8000/api/health
curl -s http://127.0.0.1:8000/api/rankings/atp
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8000/api/players/9999/season
```

### Verify in Datadog US5

- APM service: [US5 APM](https://us5.datadoghq.com/apm/services) → `tennis-tracker`
- Metrics (filter `service:tennis-tracker`, `env:*`):
  - `trace.http.request.hits`
  - `trace.http.request.errors`
  - `p95` / `p99` of `trace.http.request`
- Logs: `service:tennis-tracker status:error`
- Post-deploy dashboard: [Tennis Tracker — Post-deploy health](https://us5.datadoghq.com/dashboard/ab6-wh5-b5t/tennis-tracker-post-deploy-health)

Span operation names are configured as `http.request` (not the FastAPI default) so those metric names match the dashboard.
