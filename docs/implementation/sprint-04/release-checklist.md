# Sprint 4 Release Checklist (`v0.4.0`)

**Target Tag:** `v0.4.0`  
**Scope Released:** `TSK-011` (`FR-011`, `FR-012`, `FR-013`, `NFR-007`), `TSK-012` (`FR-014`, `NFR-006` baseline, `NFR-008`, `NFR-011`), `FR-020` cascade update.

- [x] **Pre-implementation reconciliation:** Sprint 3 discrepancies audited cleanly (`EVD-001`, [sprint3-reconciliation.md](./sprint3-reconciliation.md)).
- [x] **Database migration:** Alembic `20261219_0004` upgrade/downgrade/re-upgrade verified on `contentiq_lab_test` (`EVD-002`).
- [x] **Publications & snapshots:** Platform/account/ID uniqueness, `manual_identity_key`, immutable revisions, supersede active bucket (`is_active`), `0` duplicate re-imports (`pytest`, E2E).
- [x] **Dry-run CSV importer:** BOM, formula guard, slash-date rejection, `STALE_PREVIEW` checksum validation, `Idempotency-Key`, preview cleanup (`pytest`, E2E).
- [x] **KPI calculator & dashboard:** Exact synthetic worked example (`7.5%`, `1.2%`, `60.0%`, `0.5%`, `6.0 /hr`, loops `>100%`, null `shares`), cross-post effort deduplication (`2.00h`), YT `views` vs `engaged_views`, IG `views` vs `ig_reach`, `/analytics` filters, trend chart & accessible table (`EVD-004`, `EVD-006`).
- [x] **Regression & Accessibility:** `38/38` `pytest`, `0` `ruff`/`mypy`, `8/8` `vitest`, `4/4` Playwright E2E specs (`sprint1..sprint4`), `0` Axe violations (`EVD-005`, `EVD-006`).
- [x] **GitHub & Release Policy:** Pushed to `feature/tsk-011-publications-and-csv`, merged to `develop`, merged to `main`, annotated tag `v0.4.0` created & verified against remote.
- [ ] **Remaining M2 Capabilities:** `FR-015`–`FR-019` (`TSK-013`–`TSK-015`) deferred to Sprint 5; M2 overall milestone remains in progress.
