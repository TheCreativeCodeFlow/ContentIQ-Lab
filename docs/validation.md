# ContentIQ Lab — Validation Report & Verification Log

**Document Version:** 1.3.0  
**Date:** 2026-12-19  
**Status:** Sprint 3 Verified (`v0.3.0`: Local Whisper ASR, Speech Analytics & Opening Hook Diagnostics)  
**Purpose:** Record exact reproducible validation commands, tool versions, raw outputs, failed checks found and fixed, and remaining gaps for Sprint 4+.  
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
| **Sprint 2 Pytest + Ruff + Mypy (`TSK-006`..`008`)** | `.venv/bin/pytest -vv && .venv/bin/ruff check app tests && .venv/bin/mypy app` | **PASS (25/25 tests, 0 lint, 0 mypy across 42 files)** | [EVD-002 (S2)](./evidence/checks/sprint-02/EVD-002-backend-pytest-ruff-mypy.txt) |
| **Whisper Metal Build & Model Checksums** | `scripts/install_whisper_cpp.py && scripts/download_whisper_models.py` | **PASS (`whisper.cpp v1.7.6` arm64 Metal; MIT `tiny`/`base`/`small` verified)** | [EVD-002 (S3)](./evidence/checks/sprint-03/EVD-002-whisper-install.json), [EVD-003 (S3)](./evidence/checks/sprint-03/EVD-003-model-provenance.json) |
| **Whisper M5 Benchmarks & WER/Hook Evals** | `benchmark_whisper_models.py && evaluate_sprint3_accuracy.py` | **PASS (`small`: `1.272s` / `27.91s`, `729.98 MiB` RSS; 10/10 hook recall)** | [EVD-004 (S3)](./evidence/checks/sprint-03/EVD-004-whisper-benchmarks.json), [EVD-005 (S3)](./evidence/checks/sprint-03/EVD-005-accuracy-and-hook-evaluation.json) |
| **Sprint 3 Full Backend, Web & E2E Regression** | `33 pytest + ruff + mypy`, `5 vitest + lint + tsc + build`, `3 Playwright + Axe` | **PASS (`33/33` backend, `5/5` frontend, `3/3` E2E, `0` Axe violations)** | [EVD-007 (S3)](./evidence/checks/sprint-03/EVD-007-regression-and-release-checks.txt), [EVD-006 (S3)](./evidence/checks/sprint-03/EVD-006-playwright-e2e-and-a11y.json) |
| **Sprint 2 Web Lint, Types, Vitest & Build** | `npm run lint && typecheck && test && build` | **PASS (3/3 Vitest, 9/9 routes built)** | [EVD-003 (S2)](./evidence/checks/sprint-02/EVD-003-frontend-lint-typecheck-test-build.txt) |
| **14-Fixture Accuracy Suite** | `apps/api/.venv/bin/python scripts/generate_and_verify_fixtures.py` | **PASS (`14/14` fixtures within tolerances)** | [EVD-004 (S2)](./evidence/checks/sprint-02/EVD-004-synthetic-accuracy.json) |
| **Apple M5 Hardware Benchmarks** | `apps/api/.venv/bin/python scripts/benchmark_analysis.py` | **PASS (`0.891s` 60s 1080p, `0.21s` cancel, `0.21ms` queue claim)** | [EVD-005 (S2)](./evidence/checks/sprint-02/EVD-005-performance-benchmarks.json) |
| **Sprint 1+2 Playwright E2E + Axe A11y** | `NO_PROXY=127.0.0.1,localhost npx playwright test` | **PASS (`2/2` journeys, 0 Axe violations, 5 Sprint 2 screenshots)** | [EVD-006 (S2)](./evidence/checks/sprint-02/EVD-006-playwright-e2e-and-a11y.txt) |
| **Sprint 4 Alembic Migration (`0004`)** | `.venv/bin/alembic upgrade head && downgrade 20261219_0003 && upgrade head` | **PASS (`20261219_0004` upgrade/downgrade clean on `contentiq_lab_test`)** | [EVD-002 (S4)](./evidence/checks/sprint-04/EVD-002-alembic-sprint4-migrations.txt) |
| **Sprint 4 Canonical KPI Fixture Parity** | `compute_post_kpis` vs `docs/examples/expected-calculations.json` | **PASS (`5/5` cases + cross-post `2.00h` dedup matched)** | [EVD-004 (S4)](./evidence/checks/sprint-04/EVD-004-kpi-and-csv-verification.json) |
| **Sprint 4 Full Backend, Web & E2E Regression (`v0.4.0`)** | `38 pytest + ruff + mypy`, `8 vitest + lint + tsc + build`, `4 Playwright + Axe`, `NFR-006` baseline | **PASS (`38/38` backend, `8/8` frontend, `4/4` E2E, `0` Axe violations, `1.59ms` p95 empty/small)** | [EVD-005 (S4)](./evidence/checks/sprint-04/EVD-005-full-regression-and-a11y.txt), [EVD-006 (S4)](./evidence/checks/sprint-04/EVD-006-e2e-summary.json), [EVD-007 (S4)](./evidence/checks/sprint-04/EVD-007-analytics-latency.json) |

---

## 3. Failures Found & Fixed

- **Pre-Implementation Doc Checks:** Fixed 1 missing `./validation.md` link and 21 unquoted CSV fields; corrected Redis 8 `AGPLv3` tri-license, Instagram Login FB-Page rules, provisional 30-project ML threshold wording, and Sprint 1 API/DB schema consistency.
- **Sprint 1 Implementation & E2E Checks:** Fixed `Badge` missing `...props` forwarding (`data-testid="edit-total-hours"`), fixed Playwright client-navigation race on `/library` -> `/projects/[id]`, added `--noproxy '*'` / `NO_PROXY=127.0.0.1,localhost` for loopback checks behind sandbox HTTP proxy, and resolved stale `api.pid` handling on server restart.

- **Sprint 2 Recovery & Defect Fixes:** Diagnosed and fixed `FOR UPDATE` row-lock self-deadlock in `recover_stale_jobs()` / `claim_next_job()`, `Decimal` JSONB error on `fps`, `VARCHAR(64)` truncation on `detector_version`, macOS `killpg` zombie `PermissionError` in `runner.py`, z-order overlap on timeline point markers (`InteractiveTimeline.tsx`), and clearing ingested file path input (`MediaWorkspace.tsx`).

---

## 4. Remaining Gaps (Queued for Sprint 4+)

1. Remaining M2–M4 modules (`CSV imports`, `Publications`, `Cohort comparator`, `Experiments`, `Weekly Planner`, `Ollama/RAG`, `OAuth`, `Forecasting`) — intentionally deferred to Sprint 4+.
2. Real-world creator speech recordings in Hinglish/Hindi (natural mic acoustics beyond macOS TTS fixtures) — queued alongside CSV + cohort validation in Sprint 4.
