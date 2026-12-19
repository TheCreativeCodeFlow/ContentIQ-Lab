# Sprint 2 Testing Report & Execution Summary

**Execution Date:** 2026-12-19  
**Outcome:** All automated test suites, linters, type checks, production builds, E2E journeys, and accessibility scans passed with **0 failures, 0 skipped tests**.

---

## 1. Test Execution Summary

| Suite / Stage | Command Summary | Collected | Passed | Failed | Skipped | Duration | Evidence |
|---|---|---|---|---|---|---|---|
| **Backend Pytest (Complete)** | `apps/api/.venv/bin/pytest -vv` | 25 | **25** | 0 | 0 | 9.42s | [EVD-002](../../evidence/checks/sprint-02/EVD-002-backend-pytest-ruff-mypy.txt) |
| **Backend Linter (`ruff`)** | `.venv/bin/ruff check app tests` | — | **Pass** | 0 | 0 | <1s | [EVD-002](../../evidence/checks/sprint-02/EVD-002-backend-pytest-ruff-mypy.txt) |
| **Backend Types (`mypy`)** | `.venv/bin/mypy app` (42 files) | 42 | **42** | 0 | 0 | <2s | [EVD-002](../../evidence/checks/sprint-02/EVD-002-backend-pytest-ruff-mypy.txt) |
| **Frontend Lint, Typecheck, Vitest & Build** | `npm run lint && typecheck && test && build` | 3 unit | **3 + build** | 0 | 0 | ~5s | [EVD-003](../../evidence/checks/sprint-02/EVD-003-frontend-lint-typecheck-test-build.txt) |
| **Synthetic Accuracy Suite** | `scripts/generate_and_verify_fixtures.py` | 14 | **14** | 0 | 0 | ~7s | [EVD-004](../../evidence/checks/sprint-02/EVD-004-synthetic-accuracy.json) |
| **Playwright E2E + Axe A11y** | `NO_PROXY=127.0.0.1,localhost npx playwright test` | 2 journeys | **2 (0 Axe)** | 0 | 0 | 10.6s | [EVD-006](../../evidence/checks/sprint-02/EVD-006-playwright-e2e-and-a11y.txt) |
| **Docs & Math Validation** | `python3 docs/scripts/validate_docs.py` | 38 docs | **38** | 0 | 0 | <1s | Pre-release check |

## 2. Notable Failures Found & Resolved During Execution

1. **Row-Lock Self-Deadlock (`test_worker_and_analysis.py`):** Resolved `recover_stale_jobs()` locking non-stale `running` rows and `claim_next_job()` exiting with open transactions (`3f5197f`).
2. **`Decimal` JSONB Serialization & `VARCHAR(64)` Truncation:** Converted `fps` to `float` (`probe.py`) and compacted `ffmpeg-7.0` detector version tokens (`pipeline.py`).
3. **macOS `killpg` Zombie `PermissionError` (`runner.py`):** Handled macOS `PermissionError` when reaping process groups exiting simultaneously on cancellation (`SIGKILL`/cancel test).
4. **Playwright Timeline Z-Order & Reload Selection:** Prioritized `z-10` on narrow `scene_cut` point markers over wide interval tracks (`InteractiveTimeline.tsx`) and preserved `aria-label="Play / Pause"` (`MediaWorkspace.tsx`).
