# AGENTS.md

## Cursor Cloud specific instructions

Tennis Tracker is a Vite/React app (`frontend/`, port 5173) with an optional FastAPI backend (`backend/`, port 8000). **Default is static snapshot** (`frontend/src/data/snapshot.json`) — no API server required. For a live Vercel path, point `VITE_API_BASE_URL` at a FastAPI host with `TENNIS_DATA_SOURCE=live`. Standard install/run/lint commands live in `README.md`, `frontend/package.json`, and `.cursor/skills/run-dev-server/SKILL.md` — use those; the notes below only cover non-obvious caveats.

### Running
- Frontend (snapshot default): `npm run dev` in `frontend/` (do not use `npm run build` for local dev). No backend needed when `VITE_API_BASE_URL` is unset.
- Optional / live backend: always use `backend/.venv` for Python (create with `python3 -m venv backend/.venv`; run with `backend/.venv/bin/uvicorn app.main:app --reload --port 8000`). Never use system `python`/`pip`. Set `CORS_ORIGINS` for the Vercel frontend origin.
- Vercel: root `vercel.json` builds `frontend/` as a static SPA; set `VITE_API_BASE_URL` in the Vercel project env for the live API path.

### Data source (important)
- **Default: static snapshot.** The UI reads `frontend/src/data/snapshot.json` when `VITE_API_BASE_URL` is unset (15 July 2026 post-Wimbledon rankings and results). No network egress is required for that path.
- **Live path:** `VITE_API_BASE_URL` → FastAPI routes; backend `TENNIS_DATA_SOURCE=live` + `API_TENNIS_KEY` uses the api-tennis.com sync layer. Never commit real keys (see `.env.example` / `frontend/.env.example`).
- Snapshot regen script: `backend/scripts/sync_snapshot.py` (optional alternative to runtime live mode).

### Lint / test / build
- Frontend lint: `npm run lint` (oxlint) in `frontend/`. Production build check: `npm run build` (`tsc -b && vite build`).
- **Backend tests:** install with `backend/.venv/bin/pip install -r backend/requirements-dev.txt`, then run `backend/.venv/bin/pytest` from `backend/`. Suites live in `backend/tests/` (`test_main.py`, `conftest.py`).
- **Frontend tests:** `npm test` (`vitest run`) or `npm run test:watch` in `frontend/`. Colocated `*.test.ts` / `*.test.tsx` files cover pages, components, `api.ts`, and `App`.
