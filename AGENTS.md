# AGENTS.md

## Cursor Cloud specific instructions

Tennis Tracker is a Vite/React frontend (`frontend/`, port 5173) plus an optional FastAPI BFF (`backend/`, port 8000) for **live** API-Tennis data. Standard install/run/lint commands live in `README.md`, `frontend/package.json`, and `.cursor/skills/run-dev-server/SKILL.md`.

### Running (local live mode)
- **Backend + frontend:** set `TENNIS_API_KEY`, run uvicorn on `:8000`, then `npm run dev` in `frontend/` (defaults to `VITE_API_BASE_URL=http://localhost:8000`).
- Always use `backend/.venv` for Python (create with `python3 -m venv backend/.venv`; run with `backend/.venv/bin/uvicorn app.main:app --reload --port 8000`). Never use system `python`/`pip`.
- Offline UI: `VITE_USE_SNAPSHOT=true npm run dev` in `frontend/` (no backend).
- Vercel: root `vercel.json` builds `frontend/` as a static SPA (snapshot mode unless a hosted BFF URL is configured). Hosting the Python API is a follow-up.

### Data source (important)
- **Live (preferred locally):** backend `app/api_tennis_client.py` + `app/live_data.py` call [API-Tennis](https://api-tennis.com/documentation) with `TENNIS_API_KEY` (query param `APIkey`). Rate limit: **3 req/s, 30 req/min**, single gateway, TTL cache. Key must never go in Vite/browser env.
- **Fallback:** if the key is missing or upstream fails, routes serve `tennis_data.py` / `frontend/src/data/snapshot.json` (15 July 2026 post-Wimbledon). `/api/health` includes `data_source: "live"|"snapshot"`.
- Keep OpenAPI shapes in `backend/app/schemas.py` / `frontend/src/contracts/openapi.json` stable; regenerate with `backend/scripts/export_openapi_contract.py` after schema edits.

### Lint / test / build
- Frontend lint: `npm run lint` (oxlint) in `frontend/`. Production build check: `npm run build` (`tsc -b && vite build`).
- **Backend tests:** install with `backend/.venv/bin/pip install -r backend/requirements-dev.txt`, then run `backend/.venv/bin/pytest` from `backend/`. Suites live in `backend/tests/` (`test_main.py`, `test_live_data.py`, `test_api_tennis_client.py`, `conftest.py`). Mock httpx / live modules — do not hit the real API.
- **Frontend tests:** `npm test` (`vitest run`) or `npm run test:watch` in `frontend/`. Colocated `*.test.ts` / `*.test.tsx` files cover pages, components, `api.ts`, and `App`.
