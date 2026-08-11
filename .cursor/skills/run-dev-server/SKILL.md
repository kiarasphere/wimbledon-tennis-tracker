---
name: run-dev-server
description: Starts the Tennis Tracker frontend and backend for local live development. Use when the user asks to run, start, or launch the dev server, local development environment, or preview the app locally.
---

# Run Tennis Tracker Dev Server

**Local live mode** needs both services: FastAPI BFF (`:8000`) + Vite frontend (`:5173`). The UI calls `http://localhost:8000` by default.

Offline alternative: `VITE_USE_SNAPSHOT=true` serves `frontend/src/data/snapshot.json` without a backend.

## Quick reference

| Service  | Directory   | Command                                               | URL                   | Required for live? |
|----------|-------------|-------------------------------------------------------|-----------------------|--------------------|
| Backend  | `backend/`  | `.venv/bin/uvicorn app.main:app --reload --port 8000` | http://localhost:8000 | Yes                |
| Frontend | `frontend/` | `npm run dev`                                         | http://localhost:5173 | Yes                |

**Python rule:** Always use `backend/.venv`. Never run `pip install` or `uvicorn` with the system Python.

**API key:** Live data needs `TENNIS_API_KEY` (from https://api-tennis.com/admin.php). Without it the BFF still runs but serves the snapshot and `/api/health` reports `data_source: "snapshot"`.

## Workflow

```
Task Progress:
- [ ] Step 1: Check if servers are already running
- [ ] Step 2: Install dependencies if missing
- [ ] Step 3: Start backend (with TENNIS_API_KEY when available)
- [ ] Step 4: Start frontend
- [ ] Step 5: Verify both are healthy
```

### Step 1: Check existing servers

List the terminals folder before starting anything. If a server is already running, do not start a duplicate.

- Backend healthy: `curl -s http://localhost:8000/api/health` returns JSON with `"status":"ok"`
- Frontend healthy: `curl -s -o /dev/null -w "%{http_code}" http://localhost:5173` returns 200

### Step 2: Install dependencies (first run only)

```bash
cd backend
python3 -m venv .venv          # only if .venv missing
.venv/bin/pip install -r requirements.txt

cd ../frontend
npm install                    # skip if node_modules present
```

### Step 3: Start backend

```bash
cd backend
export TENNIS_API_KEY=...      # or use backend/.env
.venv/bin/uvicorn app.main:app --reload --port 8000
```

Run in the background (`block_until_ms: 0`).

### Step 4: Start frontend

```bash
cd frontend && npm run dev
```

Wait for Vite to report the local URL (typically `http://localhost:5173`).

### Step 5: Verify

```bash
curl -s http://localhost:8000/api/health
curl -s -o /dev/null -w "%{http_code}" http://localhost:5173
```

Prefer `"data_source":"live"` when a key is configured.

### Step 6: Open in your browser

Open the app in **your own browser** (your machine), not on a remote/cloud VM:

```bash
# macOS
open http://localhost:5173
# Linux
xdg-open http://localhost:5173
# Windows
start http://localhost:5173
```

Tell the user:
- App URL: http://localhost:5173
- API: http://localhost:8000
- Pages: `/atp`, `/wta`, `/countries`, `/results`, `/players/:playerId`, `/final`

## Snapshot-only (no backend)

```bash
cd frontend
VITE_USE_SNAPSHOT=true npm run dev
```

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| Port 5173 in use | Vite picks the next free port — report the actual URL from terminal output |
| CORS / failed fetch to :8000 | Ensure backend is running; frontend defaults to `VITE_API_BASE_URL=http://localhost:8000` |
| `data_source: snapshot` unexpectedly | Set `TENNIS_API_KEY` in the backend environment |
| Rate-limit / empty live data | Gateway enforces 3/s and 30/min with TTL cache — wait and retry |
| `npm: command not found` | Node.js is not installed |

## Rules

- For live mode, start **both** backend and frontend.
- Always run long-lived servers in the **background**, never block the chat on them.
- Do not run `npm run build` for local development; use `npm run dev`.
- Never put `TENNIS_API_KEY` in frontend/`VITE_*` env vars.
