---
name: run-app
description: Run the Tennis Tracker app locally on your own machine and open it in your own browser — Vite/React frontend (port 5173) plus FastAPI live BFF (port 8000), plus how to run tests and lint. Use when the user asks how to run, start, launch, or serve the app locally, open it in their browser, or run its tests/lint.
---

# Run Tennis Tracker on Your Own Machine

Run the app on **your local machine** and open it in **your own browser**, not on a remote/cloud VM. If the servers run on a VM, `http://localhost:5173` in your local browser points at *your* machine (where nothing is listening) and fails with `ERR_CONNECTION_REFUSED`.

**Live mode (default):** backend BFF + frontend. Get a key from https://api-tennis.com/admin.php.

| Service  | Directory   | Command                                               | URL (your machine)    |
|----------|-------------|-------------------------------------------------------|-----------------------|
| Backend  | `backend/`  | `.venv/bin/uvicorn app.main:app --reload --port 8000` | http://localhost:8000 |
| Frontend | `frontend/` | `npm run dev`                                         | http://localhost:5173 |

Prereqs: Node 18+ (repo runs on Node 22), Python 3.11+.

## 0. Get the code (once)

```bash
git clone https://github.com/kiarasphere/wimbledon-tennis-tracker.git
cd wimbledon-tennis-tracker
git checkout main
```

## 1. Backend (live BFF)

```bash
cd "$(git rev-parse --show-toplevel)/backend"
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
# edit .env and set TENNIS_API_KEY=...
.venv/bin/uvicorn app.main:app --reload --port 8000
```

Check: `curl -s http://localhost:8000/api/health` → `"data_source":"live"` when the key is set.

## 2. Frontend

In a second terminal:

```bash
cd "$(git rev-parse --show-toplevel)/frontend"
cp .env.example .env   # optional; defaults to http://localhost:8000
npm install
npm run dev
```

Use `npm run dev` for local development — do **not** use `npm run build` to serve locally.

## 3. Open it in your browser

Open http://localhost:5173 in your own browser:

```bash
# macOS
open http://localhost:5173
# Linux
xdg-open http://localhost:5173
# Windows
start http://localhost:5173
```

Routes: `/atp`, `/wta`, `/countries`, `/results`, `/players/:playerId`, `/final` (`/` redirects to `/atp`).

## Snapshot-only (no API key / offline)

```bash
cd frontend
VITE_USE_SNAPSHOT=true npm run dev
```

## Verify

```bash
curl -s http://localhost:8000/api/health
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:5173   # → 200
```

## Tests and lint

**Frontend** (from `frontend/`):

```bash
npm test          # vitest run
npm run test:watch
npm run lint       # oxlint
npm run build      # production build / type-check (tsc -b && vite build)
```

**Backend** (from `backend/`):

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest
```

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| `ERR_CONNECTION_REFUSED` on `http://localhost:5173` | The dev server isn't running on *this* machine. Run the frontend locally (step 2). |
| Frontend errors fetching data | Start the backend on `:8000` or use `VITE_USE_SNAPSHOT=true` |
| Port 5173 in use | Vite picks the next free port — use the URL it prints |
| Snapshot data instead of live | Ensure `TENNIS_API_KEY` is set for the backend process |

## Rules

- Run the app **on your own machine** and open it in **your own browser** — not on a remote/cloud VM.
- Live mode needs **backend + frontend**.
- Never expose `TENNIS_API_KEY` to the browser / `VITE_*` vars.
- Use `npm run dev` (not `npm run build`) for local development.
