# Sprint 1 — Hardware & Environment Report (`TSK-001`)

**Document Version:** 1.0.0  
**Date:** 2026-12-15  
**Evidence Reference:** [EVD-001-hardware-env.txt](../../evidence/checks/sprint-01/EVD-001-hardware-env.txt)  

## 1. Verified Target Workstation Hardware & OS

- **Processor & Architecture:** `Apple M5` (`arm64`)
- **Unified Memory:** `17,179,869,184` bytes (`16 GiB`)
- **Disk Capacity (`/`):** `460 Gi` total, `13 Gi` used (`7%`), `186 Gi` available
- **macOS Version:** `27.2.1` (`BuildVersion: 26B131`)

## 2. Verified Software & Tooling State

| Tool | Initial State | Resolution / Notes |
|---|---|---|
| **Python** | `Python 3.14.6` (`/Library/Frameworks/Python.framework/Versions/3.14/bin/python3`) | Isolated `apps/api/.venv` created with pinned lockfile. |
| **Node.js / npm** | `v24.16.0` / `11.13.0` | Isolated `node_modules` in `apps/web/` and `tests/`. |
| **PostgreSQL** | `psql (PostgreSQL) 16.14` (Homebrew), not running on `5432` | Initialized isolated cluster at `./data/postgres/pgdata` on `127.0.0.1:5434` (`infrastructure/postgres/start_local_pg.sh`). |
| **FFmpeg / FFprobe** | Missing from default PATH; `brew` failed SSL check against sandbox proxy | Installed `static-ffmpeg==3.0` (`FFmpeg 7.0`, `FFprobe 7.0` `darwin_arm64`) inside `apps/api/.venv` with zero global system modifications. |
| **Git / Docker** | `git 2.54.0`, `Docker 29.7.1` | Repo clean; existing unrelated Docker containers left untouched. |
| **Missing Optional CLIs** | `uv`, `pnpm`, `yamllint`, `openapi-generator-cli` absent | Handled via Python `venv`, `npm`, `pyyaml`, and `ruff`/`mypy`. |

## 3. Port Conflict Discovery & Allocation

Running `lsof -nP -iTCP -sTCP:LISTEN` revealed existing unrelated services on `3000`, `3010`, `4000`, `5433`, and `8080`. To avoid interfering with any host process, ContentIQ Lab uses dedicated loopback ports:
- **Frontend (`Next.js`):** `127.0.0.1:3001`
- **Backend (`FastAPI`):** `127.0.0.1:8000`
- **Database (`PostgreSQL 16`):** `127.0.0.1:5434`
