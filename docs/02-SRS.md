# ContentIQ Lab — Software Requirements Specification (SRS)

**Document Version:** 1.0.0  
**Date:** 2026-12-15  
**Status:** Draft for Review (Pre-Implementation)  
**Purpose:** Specify actors, system boundaries, external interfaces, business rules, state transitions, operational constraints, failure recovery, local access model, and acceptance scenarios.  
**Dependencies:** [01-PRD.md](./01-PRD.md), [claims.csv](./evidence/claims.csv), [sources.csv](./evidence/sources.csv)  

---

## 1. System Purpose & Actors

ContentIQ Lab is a local-first web application (browser frontend + local Python API/worker + local PostgreSQL database + local filesystem media store) operating on a single creator's macOS workstation (`MacBook Air`) `[CLM-001]`, `[CLM-035]`.

### Actors
1. **Primary Creator (`Creator`):** Independent creator operating ContentIQ Lab locally on `127.0.0.1` to ingest video exports, review technical/hook diagnostics, edit transcripts, log production hours, import metrics, evaluate comparisons/experiments, and plan weekly work `[CLM-001]`, `[CLM-036]`.
2. **Background Analysis Worker (`MediaWorker`):** Local worker process executing FFmpeg, OpenCV, Librosa, Whisper, and (in M3+) embedding/Ollama jobs asynchronously without blocking the UI `[CLM-035]`.
3. **External File / Export Sources (`LocalMediaFS`, `CSVExportFiles`):** DaVinci Resolve `.mp4`/`.mov` exports (`CLM-032`) and CSV exports from YouTube Studio / Meta Business Suite (`CLM-019`).
4. **Deferred External APIs (`M4_PlatformAPIs`, out of MVP scope):** Instagram Graph API (`SRC-002`) and YouTube Analytics/Data API (`SRC-003`, `SRC-004`), strictly disabled until M4 prerequisites and user consent are met `[CLM-004]`, `[CLM-011]`.

---

## 2. System Boundaries & Local Single-User Access Model

### 2.1 Trust & Network Boundary (`CLM-036`)
- **M1–M3 Binding:** Backend API (`FastAPI`) and frontend (`Next.js`) bind exclusively to loopback (`127.0.0.1`), with no public internet ingress, no telemetry, and no outbound media transmission `[CLM-001]`, `[CLM-036]`.
- **Single-User Local Profile:** One `creator_profiles` record holds goal settings (e.g., `goal = "follower_growth" | "retention_depth" | "share_reach"`), weekly time budget (`weekly_budget_hours`), and language preferences (`en`, `hi`, `hinglish`).
- **Conditions Mandating Authentication (`ADR-002`, `CLM-036`):** Full user authentication (password/passkey + session/JWT + RBAC) **MUST** be introduced before ANY of the following occur:
  1. Binding HTTP/API listeners to `0.0.0.0` or any LAN/WAN interface;
  2. Supporting more than one creator profile/workspace on shared hardware;
  3. Storing live OAuth refresh tokens (M4) without OS Keychain encryption;
  4. Deploying to any remote VPS or cloud container.
- **Local CSRF & Destructive Guard:** Even on `127.0.0.1`, mutating endpoints check `Origin`/`Host` against `localhost`/`127.0.0.1`, and permanent cascade deletion requires explicit typed confirmation (`DELETE <project_slug>`).

---

## 3. External Interfaces & Input/Output Specifications

### 3.1 Video Export Inputs (`CLM-032`)
- **Accepted Containers & Codecs:** `.mp4` and `.mov` (H.264, H.265/HEVC, Apple ProRes) exported from DaVinci Resolve or equivalent NLEs `[CLM-032]`.
- **Preservation Guarantee (`CLM-003`):** Original source file path or ingested immutable copy is verified via `SHA-256` hash (`file_sha256`), opened read-only during FFmpeg/OpenCV/Whisper passes, and never overwritten or re-encoded in place. Derived audio (`16kHz mono WAV` for Whisper) and thumbnail keyframes are stored in an isolated `derived/` cache directory and purged cleanly on deletion.

### 3.2 Analytics CSV & Manual Inputs (`CLM-013`, `CLM-019`)
- **Supported Import Modes (M2):**
  1. **Manual Snapshot Form:** Structured entry per publication + snapshot age (`post_age_hours`).
  2. **ContentIQ Canonical CSV:** Platform-neutral strict template (`examples/valid-import.csv`).
  3. **Platform Export Adapters (Best-Effort Mapped):** YouTube Studio `Table data.csv` (`SRC-006`) and Meta Business Suite `Content` CSV (`SRC-006`), mapped into a preview stage where the user inspects unmapped/ambiguous columns before committing.

### 3.3 Outputs
- Timestamped JSON/UI observation timeline (`pause`, `loudness_warning`, `black_frame`, `scene_cut`).
- Editable timestamped transcript segments (`start_ms`, `end_ms`, `text`, `detected_script`, `user_edited`).
- Hook window analysis (`0–3000ms` / configurable opening) + grounded alternative hook suggestions.
- Goal-weighted ECharts analytics views, cohort comparison tables with inclusion/exclusion ledger, hypothesis outcome cards, weekly plan schedules, and portable Markdown/JSON/CSV reports.

---

## 4. Core Business Rules

1. **BR-01 (Source vs. Edit vs. Publication Separation):** A `ContentProject` represents a creative concept; an `EditVersion` represents a specific exported video file (`v1`, `v2`, ...) with its own SHA-256 hash and `production_hours` log; a `Publication` represents posting one `EditVersion` to one platform (`instagram_reels` or `youtube_shorts`). Cross-posting one `EditVersion` to both IG and YT creates **two** `Publication` rows pointing to **one** `EditVersion` so `production_hours` is **never** double-counted (`CLM-007`).
2. **BR-02 (Original File Integrity):** Before every analysis job, worker verifies `SHA-256` matches `edit_versions.source_sha256` (or flags `source_file_modified_externally` without silently corrupting prior observations) (`CLM-003`).
3. **BR-03 (Platform Metric Isolation):** Instagram `saved`, `reach`, `reels_skip_rate`, and `ig_reels_avg_watch_time` are stored separately from YouTube `engaged_views`, `stayed_to_watch_pct`, and `subscribers_gained`. Cross-platform totals never sum incompatible definitions silently (`CLM-016`, `CLM-018`).
4. **BR-04 (YouTube Shorts Regime Tagging):** Every YouTube Shorts snapshot records `metric_regime` (`"post_2025_03_31_unbounded_views"` vs `"pre_2025_03_31_engaged_equivalent"`) and keeps `views` distinct from `engaged_views` (`CLM-016`).
5. **BR-05 (Zero & Missing Value Safety):** Zero denominators (`views == 0`, `production_hours == 0`) yield `null` with explicit status `"denominator_zero"`. Missing fields (`null`) stay `null`—never coerced to `0` (`CLM-007`).
6. **BR-06 (Looping Watch Percentage):** `avg_percentage_watched` may exceed `100.0%` on Shorts/Reels due to replays and must never be clamped to `100.0%` (`CLM-017`).
7. **BR-07 (Snapshot Idempotency & Late Updates):** A metric snapshot is uniquely keyed by `(publication_id, age_bucket_hours, source_hash_or_capture_ts)`. Re-importing the exact same CSV row is idempotent (no duplicate row). Importing a newer update for the same age bucket (e.g., after Meta's 48h lag settles `CLM-012`) marks the prior snapshot `superseded_by_id` and sets `is_active = false` on the old row so aggregates only read active snapshots.
8. **BR-08 (Same-Age Cohort Fairness):** Cohort comparison matches target `platform`, `age_bucket_hours` (tolerance window e.g. `48h +/- 6h`), `topic_tag`, and `duration_band`. Every candidate post in the library is assigned either `included` or `excluded` with an explicit machine-generated reason (`wrong_platform`, `missing_age_snapshot`, `duration_mismatch`, `different_topic`, `self_post`).
9. **BR-09 (Honest Experiment Verdicts):** Every hypothesis test outputs `supported`, `refuted`, or `inconclusive` (default when `sample_size < min_n`, confidence interval spans zero, or major confounders such as topic/duration drift occurred) (`CLM-037`).
10. **BR-10 (Abstention & Grounded Numerics):** In M3+, AI explanations must compute all numbers via SQL/Python queries and embed record IDs; LLM generation never invents metrics or fabricates citations (`CLM-004`).

---

## 5. State Transitions

### 5.1 Background Job State Machine (`analysis_jobs`)
`queued` -> `running` -> (`succeeded` | `failed_retryable` | `failed_terminal` | `cancelled`)  
- `failed_retryable` transitions back to `queued` (max 3 attempts with backoff) on transient OS/subprocess errors.
- `cancelled` triggers `SIGTERM` -> `SIGKILL` to subprocess group and cleans partial derived temp files, leaving original video untouched.

### 5.2 Recommendation & Experiment Lifecycle (`recommendations` / `experiments`)
- **Recommendation:** `proposed` -> (`accepted` | `modified` | `rejected` | `deferred`)
- **Experiment:** `planned` -> `edit_recorded` (linked to revised `EditVersion` + logged `actual_changes`) -> `awaiting_snapshot` (awaiting target `age_bucket_hours`, e.g., `48h` or `7d`) -> `evaluated` (`supported` | `refuted` | `inconclusive`) -> `archived`.

---

## 6. Failure Recovery & Operational Constraints

- **Crash Recovery:** On API/worker startup, any `analysis_jobs` stuck in `running` from an unclean shutdown (PID dead or heartbeat stale > 120s) are transitioned to `failed_retryable` (or `cancelled`) and their temp directory cleaned.
- **Resource Envelope:** On macOS laptops (assumed 8–16 GB unified memory until verified `CLM-033`), heavy stages (Whisper transcription, Ollama inference) run **sequentially** via a single-concurrency media queue (`max_concurrent_ml_jobs = 1`) so RAM is not exhausted by concurrent model loads `[CLM-024]`, `[CLM-029]`.
- **Missing External Binaries:** If `ffmpeg` or `whisper.cpp` is missing on startup, `/api/v1/health` reports `degraded` with actionable install commands; non-media features (CSV import, analytics, planner) remain fully operational.

---

## 7. Key Acceptance Scenarios (Summary)

1. **AS-01 (M1 Non-Destructive Analysis + Time Log):** Creator imports a 30s `.mov` from DaVinci Resolve, logs `2.0` production hours, runs technical analysis -> original file SHA-256 unchanged; timestamped pauses/loudness/cuts appear; clicking a pause jumps video playback to that exact millisecond.
2. **AS-02 (M2 Multilingual Transcript + Hook Fix):** Creator selects `hinglish`, edits two misrecognized Hinglish terms in the transcript, saves, and gets opening 0–3s hook classification + 2 alternative hooks referencing actual transcript lines.
3. **AS-03 (M2 Duplicate CSV Guard):** Creator uploads `valid-import.csv` twice -> second upload detects duplicate rows, inserts `0` duplicates, and displays an idempotent summary.
4. **AS-04 (M2 Experiment Lifecycle with Inconclusive Outcome):** Creator accepts a hook recommendation, logs what was actually changed in `v2`, imports 48h snapshots for IG & YT (`N=2` publications vs `N=3` baseline) -> system compares same-age metrics, displays uncertainty & small-N warning, and allows marking `inconclusive`.
5. **AS-05 (M1–M2 Cascade Delete):** Creator confirms deletion of a project -> all `edit_versions`, `technical_observations`, `transcripts`, `publications`, `metric_snapshots`, `experiments`, and `derived/` cache files are removed while original DaVinci export outside managed storage (if linked by path) is untouched unless explicitly requested.

---

## 8. Limitations & Unresolved Decisions

- **Target MacBook Air Memory (`CLM-033`):** Exact model selection (`whisper small` vs `large-v3-turbo`) awaits local RAM/CPU measurement.
- **External Path Reference vs. Managed Copy:** Decide whether M1 copies imported `.mp4`/`.mov` into `data/media/` or references original DaVinci path read-only (default recommendation in `decisions.md`: optional reference or copy-on-ingest with explicit disk-space indicator).
