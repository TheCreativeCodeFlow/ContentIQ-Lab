# ContentIQ Lab

**Local-First Creator Analytics & Pre-Publish Video Workbench (Phase 2 — `v0.4.0`)**

ContentIQ Lab is a private, local-first workbench built for independent short-form video creators (Instagram Reels & YouTube Shorts) editing in DaVinci Resolve on macOS. Sprint 1–4 delivers the **M1 Technical Core**, **offline multilingual speech recognition (`whisper.cpp` on Metal GPU), immutable transcript revisions & subtitle export, opening hook diagnostics**, plus **platform-separated publication tracking, immutable fixed-age metric snapshots, dry-run CSV import, and the interactive `/analytics` Performance & Imports dashboard**.

> **Current Stage:** Phase 2 — Sprint 4 (`TSK-001` through `TSK-012`, `v0.4.0`) implemented and verified. Remaining M2–M4 modules (Cohorts `FR-015`, Experiments `FR-016`/`FR-017`, Weekly Planner/Reports `FR-018`/`FR-019`, Ollama Assistant, OAuth & Gated Forecasting) remain deferred to Sprint 5+.

---

## Architecture & Repository Layout

```text
ContentIQ-Lab/
├── apps/
│   ├── api/                 # FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, pytest
│   └── web/                 # Next.js 15, TypeScript, Tailwind CSS v4, Vitest
├── packages/shared/         # Shared enums and contract references
├── infrastructure/postgres/ # Isolated local PostgreSQL 16 start/stop scripts
├── scripts/                 # Unified local startup/shutdown helpers
├── tests/                   # Playwright E2E + @axe-core/playwright accessibility tests
├── docs/                    # Architecture, PRD/SRS, OpenAPI 3.1, Sprint 1 reports & evidence
├── .env.example             # Loopback-only local environment template
└── .gitignore               # Excludes media, local DBs, venvs, node_modules, secrets
```

---

## Prerequisites (Verified Target: Apple Silicon macOS)

- **PostgreSQL 16** (`postgresql@16` via Homebrew)
- **Python 3.12+** (tested on `Python 3.14.6`)
- **Node.js 22+** & `npm` (tested on `Node v24.16.0` / `npm 11.13.0`)
- **FFmpeg & FFprobe:** Installed locally inside `apps/api/.venv` via `static-ffmpeg` (no global system install required), or configurable via `FFMPEG_BIN` / `FFPROBE_BIN` in `.env`.
- **Whisper Speech Engine (`TSK-009`):** Offline `whisper.cpp v1.7.6` built natively with Xcode Metal GPU acceleration into gitignored `data/tools/whisper.cpp` and multilingual MIT GGML weights in `data/models/whisper/` (`tiny`, `base`, `small`).

---

## Installation & Configuration

1. **Configure Environment:**
   ```bash
   cp .env.example .env
   ```
   Default loopback ports (`127.0.0.1` only):
   - **PostgreSQL (isolated cluster):** `127.0.0.1:5434`
   - **FastAPI Backend:** `127.0.0.1:8000`
   - **Next.js Frontend:** `127.0.0.1:3001` *(selected because host port `3000` may be occupied)*

2. **Backend Setup:**
   ```bash
   python3 -m venv apps/api/.venv
   apps/api/.venv/bin/pip install -r apps/api/requirements.lock.txt
   ```

3. **Offline Speech Engine Setup (`TSK-009`):**
   ```bash
   apps/api/.venv/bin/python scripts/install_whisper_cpp.py
   apps/api/.venv/bin/python scripts/download_whisper_models.py
   ```

4. **Frontend & E2E Setup:**
   ```bash
   cd apps/web && npm ci && npm run build
   cd ../../tests && npm ci && npx playwright install chromium
   ```

---

## Startup & Shutdown

- **Start Isolated DB, Run Migrations, Start API, Background Worker & Web:**
  ```bash
  ./scripts/start_dev.sh
  ```
- **Run Single Background Worker Manually (optional for debugging):**
  ```bash
  cd apps/api && .venv/bin/python -m app.worker
  ```
- **Benchmarks & Accuracy Evaluations (`TSK-008`, `TSK-009`, `TSK-010`):**
  ```bash
  apps/api/.venv/bin/python scripts/generate_and_verify_fixtures.py
  apps/api/.venv/bin/python scripts/benchmark_analysis.py
  apps/api/.venv/bin/python scripts/benchmark_whisper_models.py
  apps/api/.venv/bin/python scripts/evaluate_sprint3_accuracy.py
  ```
- **Local URLs:**
  - Frontend UI: `http://127.0.0.1:3001` (`Performance & Imports`: `/analytics`)
  - Backend API: `http://127.0.0.1:8000/api/v1`
  - Interactive Swagger Docs: `http://127.0.0.1:8000/docs`
  - Health Endpoint: `http://127.0.0.1:8000/api/v1/health`

- **Stop All Local Services Cleanly:**
  ```bash
  ./scripts/stop_dev.sh
  ```

---

## Database Migrations

```bash
# Apply migrations to primary local DB
cd apps/api && .venv/bin/alembic upgrade head

# Rollback one revision
cd apps/api && .venv/bin/alembic downgrade -1

# Test full upgrade/downgrade cycle on disposable test DB
cd apps/api && ALEMBIC_DATABASE_URL="postgresql+psycopg://contentiq@127.0.0.1:5434/contentiq_lab_test" .venv/bin/alembic upgrade head
```

---

## Running Tests & Quality Checks

```bash
# Backend unit, integration, migration, contract, media & privacy suites + lint + typecheck
cd apps/api && .venv/bin/pytest -v && .venv/bin/ruff check app alembic tests && .venv/bin/mypy app

# Frontend lint, typecheck, Vitest component tests, and production build
cd apps/web && npm run lint && npm run typecheck && npm run test && npm run build

# End-to-End Playwright + Axe accessibility suite (requires services started via ./scripts/start_dev.sh)
cd tests && NO_PROXY=127.0.0.1,localhost npx playwright test

# Documentation & OpenAPI consistency check
python3 docs/scripts/validate_docs.py
```

---

## Troubleshooting

- **Port Already in Use:** Check `lsof -nP -iTCP -sTCP:LISTEN` and adjust `WEB_PORT`, `API_PORT`, or `POSTGRES_PORT` (and `ALLOWED_ORIGINS` / `NEXT_PUBLIC_API_BASE_URL`) in `.env`.
- **`403 ORIGIN_FORBIDDEN`:** Mutating requests from a browser must match `ALLOWED_ORIGINS` (`http://127.0.0.1:3001`, `http://localhost:3001`).
- **Missing `ffprobe`:** Ensure `apps/api/.venv` is installed (`static-ffmpeg`) or set `FFMPEG_BIN` / `FFPROBE_BIN` in `.env`.
