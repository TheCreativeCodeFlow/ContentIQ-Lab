# Sprint 4 Implementation Index (`v0.4.0`: Publications, CSV Importer & Analytics)

**Phase:** 2 — AI & Analytics Intelligence  
**Sprint:** 4 (`TSK-011`, `TSK-012`)  
**Release Tag:** `v0.4.0`  
**Previous Release:** `v0.3.0` (`e04a2cd5f41c6387b17c78be34095b6d36f8fcef`)  

## Sprint 4 Deliverables

| Document | Focus |
|---|---|
| [scope-map.md](./scope-map.md) | Reconciled Sprint 4 scope (`TSK-011`/`TSK-012`) vs deferred Sprint 5+ (`TSK-013`..`TSK-015`) |
| [sprint3-reconciliation.md](./sprint3-reconciliation.md) | Sprint 3 WER/Hook evaluation reconciliation and `HK-10` Devanagari boundary fix |
| [implementation-report.md](./implementation-report.md) | Complete engineering summary of Sprint 4 architecture, components, and verification |
| [migration-rollback-guide.md](./migration-rollback-guide.md) | Alembic `20261219_0004` upgrade, downgrade, constraints, and `NFR-007` guarantees |
| [api-changes.md](./api-changes.md) | Implemented `/api/v1/publications`, `/imports/*`, and `/analytics/summary` REST contracts |
| [import-mapping-guide.md](./import-mapping-guide.md) | Canonical CSV template, checksum-bound dry-run preview, formula-injection guards & mapping |
| [kpi-dictionary.md](./kpi-dictionary.md) | Single-source KPI formulas, null-preservation rules, replay loops (`>100%`), & effort deduplication |
| [ux-journey.md](./ux-journey.md) | `PublicationsPanel` & `/analytics` dashboard walkthrough, accessibility & screenshots |
| [testing-report.md](./testing-report.md) | Full Sprint 1–4 `pytest`, `vitest`, Playwright E2E, `@axe-core/playwright`, and latency checks |
| [privacy-review.md](./privacy-review.md) | Loopback bind, local CSV parsing, spreadsheet formula blocking, & zero telemetry verification |
| [known-issues.md](./known-issues.md) | Open caveats (unverified native YT/Meta exports, 1,000-row NFR-006 scale, Devanagari regex) |
| [release-checklist.md](./release-checklist.md) | Sprint 4 `v0.4.0` release verification gate & honest M2 deferral boundary |
| [execution-checkpoint.md](./execution-checkpoint.md) | Execution recovery & checkpoint ledger |
