# Sprint 1 — Dependency Register

**Document Version:** 1.0.0  
**Date:** 2026-12-15  
**Scope:** Strictly Sprint 1 dependencies. No Redis, Celery, Ollama, Whisper, pgvector, scikit-learn, or XGBoost installed.  

## 1. Backend Dependencies (`apps/api/requirements.lock.txt`)

| Package | Installed Version | License | Purpose |
|---|---|---|---|
| `fastapi` | `0.168.1` | MIT | Local REST API & OpenAPI schema |
| `uvicorn` | `0.57.0` | BSD-3 | ASGI loopback server (`127.0.0.1:8000`) |
| `pydantic` / `pydantic-settings` | `2.14.4` / `2.16.4` | MIT | Request/response validation & env config |
| `sqlalchemy` | `2.0.59` | MIT | ORM & transactional PostgreSQL layer |
| `psycopg` / `psycopg-binary` | `3.3.10` | LGPL-3.0 | PostgreSQL 16 driver |
| `alembic` | `1.20.1` | MIT | Database schema migrations |
| `python-multipart` | `0.0.34` | Apache 2.0 | Multipart `.mp4`/`.mov` upload parsing |
| `static-ffmpeg` | `3.0` (bundles `FFmpeg 7.0` / `FFprobe 7.0`) | GPL/LGPL binary invoked via subprocess (`ADR-007`) | Isolated container & stream inspection |
| `pytest` / `httpx` | `8.4.2` / `0.29.0` | MIT / BSD-3 | Backend test runner & `TestClient` |
| `ruff` / `mypy` | `0.17.7` / `1.20.2` | MIT | Linting, formatting, static typing |

## 2. Frontend & E2E Dependencies (`apps/web/package-lock.json`, `tests/package-lock.json`)

| Package | Version | License | Purpose |
|---|---|---|---|
| `next` / `eslint-config-next` | `15.5.29` | MIT | App Router UI (`127.0.0.1:3001`) |
| `react` / `react-dom` | `19.3.1` (resolved `^19.1.0`) | MIT | UI runtime |
| `tailwindcss` / `@tailwindcss/postcss` | `^4.1.0` | MIT | Utility CSS & dark theme styling |
| `lucide-react` / `class-variance-authority` / `clsx` / `tailwind-merge` | `^0.488.0` / `^0.7.1` / `^2.1.1` / `^3.2.0` | ISC / Apache 2.0 / MIT | Accessible icons & shadcn-style primitives |
| `vitest` / `@testing-library/react` | `3.2.7` / `^16.3.0` | MIT | Frontend unit/component testing |
| `@playwright/test` / `@axe-core/playwright` | `^1.66.0` / `^4.14.1` | Apache 2.0 / MPL-2.0 | Real Chromium E2E & WCAG accessibility audit |
