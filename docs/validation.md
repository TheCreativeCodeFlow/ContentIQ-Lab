# ContentIQ Lab — Validation Report & Verification Log

**Document Version:** 1.1.0  
**Date:** 2026-12-15  
**Status:** Sprint 1 Verified (Documentation + Implementation + E2E + Accessibility)  
**Purpose:** Record exact reproducible validation commands, tool versions, raw outputs, failed checks found and fixed, and remaining gaps for Sprint 2+.  
**Dependencies:** [scripts/validate_docs.py](./scripts/validate_docs.py), [doc_validation_report.txt](./evidence/checks/doc_validation_report.txt), [testing-report.md](./implementation/sprint-01/testing-report.md)  

---

## 1. Tool Versions Verified (`2026-12-15`)

- `python3`: `Python 3.14.6` (isolated `apps/api/.venv`)
- `node` / `npm`: `v24.16.0` / `11.13.0`
- `postgresql@16`: `16.14` (isolated cluster `127.0.0.1:5434`)
- `ffmpeg` / `ffprobe`: `7.0` (`arm64`, bundled inside `apps/api/.venv` via `static-ffmpeg==3.0`)

---

## 2. Executed Checks Summary

| Check | Command | Result | Evidence |
|---|---|---|---|
| **Docs, Links, Citations, Parity, OpenAPI & Math** | `python3 docs/scripts/validate_docs.py` | **PASS (0 failures)** | [doc_validation_report.txt](./evidence/checks/doc_validation_report.txt) |
| **Hardware & Port Diagnostics (`TSK-001`)** | System & port inspection | **PASS** (Apple M5, 16 GiB, ports `3001`/`8000`/`5434` allocated) | [EVD-001](./evidence/checks/sprint-01/EVD-001-hardware-env.txt) |
| **Alembic Upgrade/Rollback** | `.venv/bin/pytest -v tests/test_migrations.py` | **PASS (1/1)** | [EVD-003](./evidence/checks/sprint-01/EVD-003-alembic-migrations.txt) |
| **Pytest + Ruff + Mypy** | `.venv/bin/pytest -v && .venv/bin/ruff check app alembic tests && .venv/bin/mypy app` | **PASS (12/12 tests, 0 lint/type errors)** | [EVD-004](./evidence/checks/sprint-01/EVD-004-pytest-ruff-mypy.txt) |
| **Web Lint, Types, Vitest & Build** | `npm run lint && npm run typecheck && npm run test && npm run build` | **PASS (2/2 Vitest, 9/9 routes built)** | [EVD-005](./evidence/checks/sprint-01/EVD-005-web-build-vitest.txt) |
| **Playwright 13-Step E2E & Axe A11y** | `NO_PROXY=127.0.0.1,localhost npx playwright test` | **PASS (1/1 journey, 0 Axe violations, 7 screenshots)** | [EVD-006](./evidence/checks/sprint-01/EVD-006-playwright-e2e-a11y.txt) |
| **Live Loopback Verification** | `curl --noproxy '*' http://127.0.0.1:8000/api/v1/health` & `http://127.0.0.1:3001/` | **PASS (200 OK)** | [EVD-007](./evidence/checks/sprint-01/EVD-007-live-api-responses.txt) |

---

## 3. Failures Found & Fixed

- **Pre-Implementation Doc Checks:** Fixed 1 missing `./validation.md` link and 21 unquoted CSV fields; corrected Redis 8 `AGPLv3` tri-license, Instagram Login FB-Page rules, provisional 30-project ML threshold wording, and Sprint 1 API/DB schema consistency.
- **Sprint 1 Implementation & E2E Checks:** Fixed `Badge` missing `...props` forwarding (`data-testid="edit-total-hours"`), fixed Playwright client-navigation race on `/library` -> `/projects/[id]`, added `--noproxy '*'` / `NO_PROXY=127.0.0.1,localhost` for loopback checks behind sandbox HTTP proxy, and resolved stale `api.pid` handling on server restart.

---

## 4. Remaining Gaps (Queued for Sprint 2+)

1. Background FFmpeg technical analysis worker (`TSK-006`: `silencedetect`, `blackdetect`, `ebur128`, `scdet`) — schema provisioned, execution in Sprint 2.
2. M2–M4 modules (`Whisper`, `Hook suggestions`, `CSV import`, `Cohort`, `Experiments`, `Ollama`, `Forecasting`) — intentionally disabled/deferred.
3. Real creator DaVinci Resolve exports and live YouTube Studio / Meta Business Suite CSVs — still to be inspected in M2.
