# Sprint 3 & `v0.3.0` Release Checklist

| Gate Item | Requirement / Check | Outcome | Evidence |
|---|---|---|---|
| `whisper.cpp` Native Metal Build | Compiled `arm64` + Metal backend cleanly | **PASS** | [`EVD-002-whisper-install.json`](../../evidence/checks/sprint-03/EVD-002-whisper-install.json) |
| Model Provenance & Checksums | `tiny`, `base`, `small` MIT weights SHA-1 verified & gitignored | **PASS** | [`EVD-003-model-provenance.json`](../../evidence/checks/sprint-03/EVD-003-model-provenance.json) |
| M5 Benchmarks (`NFR-005`) | `small` RTF `0.0456` (`1.272s` / `27.91s`), `729.98 MiB` RSS | **PASS** | [`EVD-004-whisper-benchmarks.json`](../../evidence/checks/sprint-03/EVD-004-whisper-benchmarks.json) |
| Alembic `0003` Migration | `upgrade head` -> `downgrade 20261217_0002` -> `upgrade head` on test DB | **PASS** | [`EVD-007-regression-and-release-checks.txt`](../../evidence/checks/sprint-03/EVD-007-regression-and-release-checks.txt) |
| WER/CER & Hook Rules Eval | 5 ASR clips (`EVD-005`) + 10 hook rules (`10/10` recall) | **PASS** | [`EVD-005-accuracy-and-hook-evaluation.json`](../../evidence/checks/sprint-03/EVD-005-accuracy-and-hook-evaluation.json) |
| Backend Regression + OpenAPI | `33/33 pytest`, `0 ruff`, `0 mypy`, full `docs/openapi.yaml` parity | **PASS** | [`EVD-007-regression-and-release-checks.txt`](../../evidence/checks/sprint-03/EVD-007-regression-and-release-checks.txt) |
| Frontend Build + Vitest + A11y | `5/5 vitest`, `0 lint`, `0 tsc`, `3/3` Playwright (`0` Axe violations) | **PASS** | [`EVD-006-playwright-e2e-and-a11y.json`](../../evidence/checks/sprint-03/EVD-006-playwright-e2e-and-a11y.json) |
| Media Integrity & Privacy | Zero outbound speech API calls; bit-identical pre/post SHA-256 | **PASS** | [`privacy-review.md`](./privacy-review.md) |
| Remaining M2–M4 Modules | Explicitly out of scope for `v0.3.0`; deferred cleanly to Sprint 4+ | **SCOPED OUT** | [`known-issues.md`](./known-issues.md) |

**Release Recommendation:** Ready for integration (`develop` -> `main`) and annotated release tag **`v0.3.0`**.
