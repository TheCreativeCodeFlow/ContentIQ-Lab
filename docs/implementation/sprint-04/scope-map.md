# Sprint 4 Scope, Task & Requirement Mapping (`v0.4.0`)

**Roadmap Source:** [`docs/12-Roadmap-and-Testing.md`](../../12-Roadmap-and-Testing.md)  
**Requirements Source:** [`docs/03-Requirements.md`](../../03-Requirements.md)

| Task ID | Scope Included in Sprint 4 (`v0.4.0`) | Mapped Requirements | Target Status at Sprint 4 Exit |
|---|---|---|---|
| **Baseline / Prep** | Sprint 3 `EVD-004`/`EVD-005` reconciliation, primary platform export doc verification | Governance, Sprint 3 Audit | Completed |
| **TSK-011** | Publication CRUD & edit linking (separate IG/YT identities, timezone, format, source, archive/correct, manual identity when external ID absent), immutable `metric_snapshots` history + deduplication + late-update superseding (`is_active`), dry-run CSV preview (`validation_token` bound to exact CSV hash + mapping + expiry), transactional idempotent commit | `FR-011`, `FR-012`, `FR-013`, `NFR-007` | Implemented & Verified |
| **TSK-012** | Unified tested Python KPI calculation engine (EN/IG separation, views vs engaged views, explicit follower attribution, real `0` vs `null` reasons, loops `>100%`, common age bucket + tolerance exclusions, aggregate compatible totals), interactive analytics dashboard UI (platform/date/age filters, KPI cards with formulas & denominators, Recharts/SVG + accessible post table, drill-down to edit/source) | `FR-014`, `NFR-006`, `NFR-008`, `NFR-011` | Implemented & Verified |
| **TSK-013..018** | Same-age cohort comparator (`FR-015`), Recommendation/Experiments (`FR-016`–`FR-017`), Weekly planner & reports (`FR-018`–`FR-019`), Comment classifier / Ollama (`FR-021`–`FR-022`), OAuth / Forecasting (`FR-023`–`FR-024`) | `FR-015`–`FR-019`, `FR-021`–`FR-024` | Deferred cleanly to Sprint 5+; schema/data preserved |

*(Note: `FR-020` cascade delete coverage will be extended across new `publications`, `import_batches`, and `metric_snapshots` tables so deletion completeness remains 100%.)*
