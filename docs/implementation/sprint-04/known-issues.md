# Sprint 4 Known Issues & Honest Limitations

1. **Unverified Native YouTube Studio & Meta Business Suite CSV Exports (`youtube_studio_csv`, `meta_business_csv`):**
   - No live creator account CSV exports were supplied in the workspace. Preset header aliases follow public Google/Meta Help documentation (`SRC-006`) and explicitly return `native_template_verified: false` with UI warning banners so creators use Column Mapping Overrides or the verified neutral canonical template.
2. **NFR-006 Latency Benchmark Executed at Small Scale Only (`EVD-007`):**
   - `GET /api/v1/analytics/summary` measured `1.59 ms` p95 on an empty/small workspace; full 1,000-publication synthetic scale benchmarking remains unexecuted alongside `FR-015` cohorts in Sprint 5.
3. **Sprint 3 Devanagari Word-Boundary Regex Bug (`HK-10`, carried cleanly from `EVD-001`):**
   - Python `\bकल\b` matches sub-string boundaries next to combining vowel marks (e.g., `"लोकल"`). Documented openly in [sprint3-reconciliation.md](./sprint3-reconciliation.md); scheduled for Unicode grapheme-aware tokenizer cleanup before Sprint 5 hook rule changes.
4. **Deferred M2/M3/M4 Scope:**
   - Cohort comparator (`FR-015`, `TSK-013`), closed-loop recommendations/experiments (`FR-016`/`FR-017`, `TSK-014`), weekly planner & reports (`FR-018`/`FR-019`, `TSK-015`), local Ollama assistant (`FR-021`/`FR-022`), live OAuth connectors (`FR-023`), and forecasting (`FR-024`) remain intentionally disabled/deferred.
