# Sprint 5 Testing & Verification Matrix

**Evidence Summary:** [EVD-005-full-regression-and-a11y.txt](../../evidence/checks/sprint-05/EVD-005-full-regression-and-a11y.txt), [EVD-006-e2e-summary.json](../../evidence/checks/sprint-05/EVD-006-e2e-summary.json)

| Layer | Suite / Command | Scope Covered | Result | Status |
|---|---|---|---|---|
| **Backend Lint** | `apps/api/.venv/bin/ruff check` | Sprint 5 schemas, services, routes, migration `0005`, tests | `0` warnings / `0` errors | **PASS** |
| **Backend Typecheck** | `apps/api/.venv/bin/mypy app` | All `70` Python source files (`apps/api/app`) | `0` issues (`Success`) | **PASS** |
| **Alembic Cycle** | `test_migrations.py` + `0005` CLI verify | `upgrade head -> downgrade 0004 -> upgrade head` on `contentiq_lab_test` | Verified clean (`EVD-002`) | **PASS** |
| **Backend Unit & API Suite** | `.venv/bin/python -X faulthandler -m pytest -vv tests/` | All Sprint 1–5 backend, worker, Whisper, hooks, CSV, cohorts, experiments, planner, reports, privacy (`TST-PRIV-001`..`004`), OpenAPI parity | `47 passed`, `0` failed, `0` skipped (`19.24s`) | **PASS** |
| **Frontend Lint & Types** | `npm run lint && npm run typecheck` | All Next.js 15 app routes & TypeScript libs (`apps/web`) | `0` errors, `0` warnings | **PASS** |
| **Frontend Component Tests** | `npm test -- --run` (`vitest`) | `ui.test.tsx`, `sprint3`, `sprint4`, `sprint5_m2_ui.test.tsx` | `13 passed (4 files)` | **PASS** |
| **Frontend Production Build** | `npm run build` (`next build`) | All `14/14` routes compiled | Exit `0` | **PASS** |
| **Scale Benchmark** | `scripts/benchmark_sprint5_1000_pubs.py` | `1,000` deterministic publications (`seed=20261219`) | `82.97ms` & `109.91ms` p95 (`<= 300ms`) | **PASS** |
| **Playwright E2E & Axe** | `./node_modules/.bin/playwright test` (`tests/`) | `sprint1`..`sprint5_journey.spec.ts` across all user journeys + WCAG Axe scans | `5 passed (27.6s)`, `0` Axe violations | **PASS** |
| **Documentation Integrity** | `python3 docs/scripts/validate_docs.py` | Links, citations, CSVs, traceability, OpenAPI 3.1, Mermaid balance | `0` failures | **PASS** |
