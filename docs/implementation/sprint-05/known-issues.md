# Sprint 5 Known Issues & Deferred Boundaries

1. **Real-World Creator Benchmark Data Still Absent (`CLM-038`):** All Sprint 2–5 accuracy and scale numbers (`EVD-001`–`EVD-006`) come from synthetic FFmpeg fixtures, macOS TTS audio, and the deterministic 1,000-publication synthetic seed. Real creator DaVinci Resolve exports and real YouTube Studio / Meta Business Suite locale CSVs remain unverified (`native_template_verified: false`) until personal creator onboarding (`NFR-001`/public repo boundary).
2. **Sprint 4 Register Historical Gap:** Verified in `audit-and-mapping.md`, Sprint 4 commits (`TSK-011`, `TSK-012`) exist in `git log` (`v0.4.0` at `44ba280`), though `docs/version-control/git-workflow.md` had not been updated with Sprint 2–4 rows at the start of Sprint 5. Synchronized cleanly in Sprint 5 without rewriting Git history.
3. **M3 & M4 Scope Intentionally Deferred:**
   - **M3 (`FR-021`, `FR-022`):** Grounded RAG Assistant (`/assistant`, `pgvector`, Ollama sequential orchestration, comment sentiment clustering) — deferred to Sprint 6+.
   - **M4 (`FR-023`, `FR-024`):** Live Instagram/YouTube OAuth (`ENABLE_LIVE_API_SYNC=false`) and Predictive ML Forecasting (`ENABLE_FORECASTING=false`, gated behind `>= 30` independent content groups & leakage-free temporal evaluation) — deferred past M3.
