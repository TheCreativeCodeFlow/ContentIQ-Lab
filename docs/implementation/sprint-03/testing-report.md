# Sprint 3 Testing Report (`TSK-009`, `TSK-010`)

**Evidence:** [`EVD-007-regression-and-release-checks.txt`](../../evidence/checks/sprint-03/EVD-007-regression-and-release-checks.txt), [`EVD-006-playwright-e2e-and-a11y.json`](../../evidence/checks/sprint-03/EVD-006-playwright-e2e-and-a11y.json)

---

## 1. Automated Suite Summary (Post-Final-Edit)

| Suite | Command | Result | Key Coverage |
|---|---|---|---|
| **Backend Tests** | `(cd apps/api && .venv/bin/python -X faulthandler -m pytest -vv)` | **33 / 33 Passed** | Migrations, OpenAPI parity, Sprint 1–2 regressions, audio edge cases, real Metal `whisper.cpp` inference, cancel & stale recovery, segment edit conflicts, TXT/SRT/VTT exports, speech analytics, hook rules |
| **Backend Lint & Types** | `.venv/bin/ruff check app tests && .venv/bin/mypy app` | **0 Lint / 0 Mypy Errors (55 files)** | Strict static typing and formatting compliance |
| **Frontend Lint & Types** | `(cd apps/web && npm run lint && npm run typecheck)` | **0 ESLint / 0 TS Errors** | Clean App Router & React types |
| **Frontend Unit Tests** | `(cd apps/web && npm test -- --run)` | **5 / 5 Passed (2 files)** | Timeline, transcript editor, Devanagari/Latin text, dirty guard, Hook Diagnostics panel |
| **Production Build** | `(cd apps/web && npm run build)` | **Passed (9 / 9 routes)** | Clean `.next` production bundle |
| **Playwright E2E + Axe** | `(cd tests && NO_PROXY=127.0.0.1,localhost ./node_modules/.bin/playwright test --workers=1)` | **3 / 3 Passed (19.5s), 0 Axe Violations** | Sprint 1 (3.9s), Sprint 2 (4.9s), Sprint 3 18-step flow (6.2s), restart persistence, mid-run cancel, original media SHA-256 unchanged |
