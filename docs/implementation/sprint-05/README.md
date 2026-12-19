# Sprint 5 Implementation Package — M2 MVP Completion (`v0.5.0`)

**Phase:** 2 — AI Content Intelligence & Creator Decision Loop  
**Sprint:** 5 (`TSK-013`, `TSK-014`, `TSK-015` — M2 MVP Completion)  
**Target Release:** `v0.5.0`  

## Document Index

1. [implementation-report.md](./implementation-report.md) — Executive summary, delivered capabilities, Sprint 4 follow-up closures, and MVP verification
2. [audit-and-mapping.md](./audit-and-mapping.md) — Pre-implementation Sprint 4 baseline audit and GitHub receipt verification gap disclosure
3. [execution-checkpoint.md](./execution-checkpoint.md) — Persistent step-by-step Sprint 5 execution checkpoint ledger
4. [api-changes.md](./api-changes.md) — Sprint 5 REST API endpoints, request/response contracts, and OpenAPI parity summary
5. [schema-and-recovery.md](./schema-and-recovery.md) — Alembic `20261219_0005` schema, partial unique index, and snapshot `A -> B -> A` recovery behavior
6. [comparison-methodology.md](./comparison-methodology.md) — Same-age cohort math (`quantile(R-7)`, `IQR`, pooled rate, content-group dedup, exclusion ledger)
7. [experiment-protocol.md](./experiment-protocol.md) — Rule-based recommendations, decision gating, plan locking, adherence vs acceptance, and staleness tracking
8. [planner-rules.md](./planner-rules.md) — Weekly 6-hour (`360m`) capacity calculation, shared-edit dedup, zero-cap weeks, and carry-over rules
9. [report-schemas.md](./report-schemas.md) — Portable JSON (`sprint5-report-v1`) and escaped Markdown project/weekly exports
10. [benchmark-report.md](./benchmark-report.md) — 1,000-publication deterministic scale benchmark (`EVD-004`) against `NFR-006` (`<= 300ms p95`)
11. [test-matrix.md](./test-matrix.md) — Complete Sprint 1–5 regression matrix (`47/47 pytest`, `13/13 vitest`, `5/5 Playwright`, `0` Axe violations)
12. [privacy-review.md](./privacy-review.md) — Local-only privacy, path stripping in exports, HTML/Markdown XSS mitigation, and zero outbound sockets
13. [known-issues.md](./known-issues.md) — Remaining non-blocking limitations and deferred M3/M4 boundaries
14. [m2-release-checklist.md](./m2-release-checklist.md) — Formal M2 MVP release-gate verification across all 5 core capabilities
