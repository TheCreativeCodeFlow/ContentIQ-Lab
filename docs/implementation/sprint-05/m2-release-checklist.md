# M2 MVP Release Gate Checklist (`v0.5.0`)

Verification of the **5-Capability ContentIQ Lab MVP** defined in `docs/01-PRD.md §4` & `docs/12-Roadmap-and-Testing.md`:

| MVP Capability | Requirements | Implementation Verification | Evidence | Gate Status |
|---|---|---|---|---|
| **1. Local Non-Destructive Video QC & Time Tracking** | `FR-001`..`FR-007`, `NFR-003`, `NFR-004`, `NFR-007`, `NFR-010` | `.mp4`/`.mov` SHA-256 read-only ingest, byte-range streaming, single-pass FFmpeg analysers (`silencedetect`, `blackdetect`, `ebur128`, `scdet`), interactive seek timeline, 7-category time tracker | `EVD-004`/`005`/`006` (S1–S2), `47/47 pytest` | **PASSED** |
| **2. Offline Multilingual Transcription & Opening Hook Diagnostics** | `FR-008`, `FR-009`, `FR-010`, `NFR-005`, `NFR-012` | `whisper.cpp v1.7.6` (Metal GPU, MIT `tiny`/`base`/`small`), raw-ASR preservation & optimistic revisions, TXT/SRT/VTT exports, EN/HI/Hinglish speech analytics, `HK-10` Devanagari boundary fix, 3s/5s/10s explainable hooks | `EVD-004`/`005` (S3), `EVD-001` (S5) | **PASSED** |
| **3. Platform-Separated Publications, Dry-Run CSV & Single KPI Engine** | `FR-011`, `FR-012`, `FR-013`, `FR-014`, `NFR-007` | Immutable snapshot revisions (`A->B->A` restore support via partial unique index `0005`), checksum-bound CSV dry-run/commit + preview cleanup, YT vs IG regime & gain-overlap separation, cross-post effort dedup | `EVD-003`/`004` (S4), `EVD-001`/`002` (S5) | **PASSED** |
| **4. Same-Age Cohort Comparator (`>=3` Independent Groups) & Scale Performance** | `FR-015`, `NFR-006`, `NFR-008`, `NFR-011` | `/compare` workspace & `cohort_service.py`: platform/regime/age isolation, `content_group_id` dedup, R-7 IQR + pooled rate, complete exclusion ledger, `82.97ms`/`109.91ms` p95 at `1,000` pubs | `EVD-004`/`005`/`006` (S5) | **PASSED** |
| **5. Rule Recommendations, Locked Experiments, 6h Planner & Portable Reports** | `FR-016`..`FR-020`, `NFR-001`, `NFR-002`, `NFR-009` | `/experiments`, `/planner`, `/reports`: decision gating, cold-start manual hypotheses, pre-launch plan lock, adherence vs acceptance, confounder & staleness detection, 360m budget + non-blocking overrun + carry-over, sanitized Markdown/JSON exports | `EVD-005`/`006` (S5), `test_sprint5_*` | **PASSED** |

**M2 Milestone Verdict:** **READY FOR `v0.5.0` RELEASE** (all mandatory M1–M2 functional & non-functional acceptance criteria verified; M3 & M4 remain properly gated behind `ENABLE_LIVE_API_SYNC=false` and `ENABLE_FORECASTING=false`).
