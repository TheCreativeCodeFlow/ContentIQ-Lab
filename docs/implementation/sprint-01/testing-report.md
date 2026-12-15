# Sprint 1 — Testing & Quality Assurance Report

**Document Version:** 1.0.0  
**Date:** 2026-12-15  
**Scope:** Executed backend, frontend, migration, contract, media integrity, privacy, E2E, and accessibility verification.  

## 1. Automated Suite Summary

| Suite | Command | Result | Evidence |
|---|---|---|---|
| **Backend Pytest** | `.venv/bin/pytest -v` | **12 passed, 0 failed** (unit, migration, contract parity, MP4/MOV ingest, duplicate/corrupt/empty/extension reject, `TST-PRIV-001`, `TST-PRIV-004`) | [EVD-004](../../evidence/checks/sprint-01/EVD-004-pytest-ruff-mypy.txt) |
| **Alembic Migration Cycle** | `.venv/bin/pytest -v tests/test_migrations.py` | **1 passed** (`downgrade base` -> `upgrade head` -> `downgrade base` -> `upgrade head` on `contentiq_lab_test`) | [EVD-003](../../evidence/checks/sprint-01/EVD-003-alembic-migrations.txt) |
| **Backend Lint & Static Types** | `.venv/bin/ruff check` & `.venv/bin/mypy app` | **0 lint errors, 0 mypy errors across 28 files** | [EVD-004](../../evidence/checks/sprint-01/EVD-004-pytest-ruff-mypy.txt) |
| **Frontend Lint, Types, Vitest & Build** | `npm run lint && npm run typecheck && npm run test && npm run build` | **0 ESLint/TS errors; 2/2 Vitest passed; 9/9 Next.js routes built** | [EVD-005](../../evidence/checks/sprint-01/EVD-005-web-build-vitest.txt) |
| **Playwright 13-Step E2E + Axe Accessibility** | `NO_PROXY=127.0.0.1,localhost npx playwright test` | **1 passed** (full 13-step creator workflow, API restart persistence, 0 Axe violations across Overview/Project/Settings, 7 screenshots, SHA-256 & `mtime` preserved) | [EVD-006](../../evidence/checks/sprint-01/EVD-006-playwright-e2e-a11y.txt) |
| **Documentation & OpenAPI Consistency** | `python3 docs/scripts/validate_docs.py` | **0 failures** | [doc_validation_report.txt](../../evidence/checks/doc_validation_report.txt) |

## 2. Test Failures Encountered & Fixed During Sprint 1

1. **Test Failure #1 (`Badge` missing `data-testid` prop forwarding):** Initial Playwright run failed at Step 7 (`getByTestId('edit-total-hours')` not found) because `Badge` in `apps/web/src/components/ui/card.tsx` omitted `...props` spread. Fixed by extending `React.HTMLAttributes<HTMLSpanElement>` and forwarding `...props`.
2. **Test Failure #2 (Playwright client-route race):** Initial E2E run captured `projectUrl` before Next.js finished navigating from `/library` to `/projects/[id]`. Fixed test assertion by awaiting `expect(page).toHaveURL(/\/projects\/[0-9a-f-]+$/)` before reading `page.url()`.
3. **Test Failure #3 (Sandbox proxy intercepting `127.0.0.1` in `curl` / `fetch`):** Environment `HTTP_PROXY` caused `curl` health polling and Playwright Node `fetch` to hit proxy instead of loopback. Fixed by using `--noproxy '*'` in `scripts/start_dev.sh` and `NO_PROXY=127.0.0.1,localhost` + `--proxy-bypass-list=127.0.0.1,localhost` in Playwright config.
4. **Test Failure #4 (Stale `api.pid` during restart step):** Fixed Playwright API restart logic to locate active port `8000` listener via `lsof -tiTCP:8000 -sTCP:LISTEN` before sending `SIGTERM`.
