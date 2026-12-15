# ContentIQ Lab — Module Architecture, Data Ownership & Cold-Start Specification

**Document Version:** 1.0.0  
**Date:** 2026-12-15  
**Status:** Draft for Review (Pre-Implementation)  
**Purpose:** Map every ContentIQ Lab functional module to inputs, outputs, dependencies, table ownership, failure modes, release milestone, cold-start behavior, and minimum evidence thresholds.  
**Dependencies:** [02-SRS.md](./02-SRS.md), [03-Requirements.md](./03-Requirements.md), [07-Database.md](./07-Database.md), [claims.csv](./evidence/claims.csv)  

---

## 1. Module Inventory & Release Mapping

Every area requested in `BRIEF-01` (`CLM-001`–`CLM-005`) is mapped to a discrete module (`MOD-01`..`MOD-12`) with strict single-owner database write authority to avoid cross-module data corruption.

| Module ID | Module Name | Covered UI / Capabilities | Release | Primary Data Tables Owned | Dependencies |
|---|---|---|---|---|---|
| **MOD-01** | **Profile, Goals & Settings** | Creator profile, goal weights, weekly budget, model/storage settings, full deletion | M1 | `creator_profiles`, `app_settings` | Local OS filesystem |
| **MOD-02** | **Content Library & Time Tracker** | Projects, edit versions (`v1`/`v2`), SHA-256 media registration, **production hour logs** (`CLM-004`) | M1 | `content_projects`, `edit_versions`, `time_logs` | MOD-01, Local Media FS |
| **MOD-03** | **Video Technical Analyzer** | Capability 1: FFmpeg (`silencedetect`, `blackdetect`, `ebur128`, `scdet`) + OpenCV/Librosa telemetry (`CLM-021`) | M1 | `analysis_jobs`, `technical_observations` | MOD-02, FFmpeg, OpenCV, Librosa |
| **MOD-04** | **Speech & Script Engine** | Capability 2a: Local Whisper (`EN`/`HI`/`Hinglish`), human transcript editor (`CLM-005`, `CLM-025`) | M2 | `transcripts`, `transcript_segments` | MOD-02, MOD-03 (audio extraction), `whisper.cpp` |
| **MOD-05** | **Hook Analyzer & Suggester** | Capability 2b: Opening window (0–3s) extraction, pattern classification, grounded alternative hooks (`CLM-027`) | M2 | `hook_analyses`, `hook_suggestions` | MOD-03, MOD-04, MOD-06 (optional historical baseline) |
| **MOD-06** | **Publications & Metric Ingestion** | Capability 3a: Platform publication registry, manual snapshot form, CSV adapters + validation + dedup (`CLM-013`, `CLM-019`) | M2 | `publications`, `import_batches`, `metric_snapshots` | MOD-02 |
| **MOD-07** | **Performance Analytics & Dashboard** | Capability 3b: Goal-specific deterministic KPIs (`CLM-007`), ECharts timelines, platform-separated views | M2 (shell M1) | Read-only SQL views / derived KPI cache | MOD-01, MOD-02, MOD-06 |
| **MOD-08** | **Same-Age Cohort Comparator** | Capability 4: Age/topic/duration/effort matching, inclusion/exclusion ledger, confounder alerts (`CLM-037`) | M2 | `comparison_runs` (audit snapshot) | MOD-02, MOD-06, MOD-07 |
| **MOD-09** | **Recommendation & Experiment Lab** | Capability 5: Single-change recommendation, decision log, edit link, outcome evaluation (`inconclusive` enabled) (`CLM-002`, `CLM-037`) | M2 | `recommendations`, `experiments`, `experiment_outcomes` | MOD-03, MOD-05, MOD-07, MOD-08 |
| **MOD-10** | **Weekly Planner & Reports** | Weekly 6h budget planner, task queue, standalone Markdown/JSON/CSV reports | M2 | `weekly_plans`, `planned_tasks` | MOD-01, MOD-02, MOD-07, MOD-09 |
| **MOD-11** | **Audience Feedback & Grounded Assistant** | Comment classifier (`abstain` supported), `pgvector` semantic search, Ollama SQL-grounded Q&A (`CLM-029`) | M3 | `audience_comments`, `embeddings`, `assistant_queries` | MOD-04, MOD-06, MOD-09, `pgvector`, Ollama |
| **MOD-12** | **Live API Connectors & Gated Forecasting** | Optional IG Graph + YT Analytics OAuth sync (`CLM-011`, `CLM-015`), leakage-free sklearn/XGBoost forecaster (`CLM-028`) | M4 | `oauth_connections`, `forecast_models`, `forecast_runs` | MOD-06, MOD-07, scikit-learn, XGBoost |

---

## 2. Detailed Module Contracts (Inputs, Outputs & Failure Modes)

### MOD-01: Profile, Goals & Settings (M1)
- **Inputs:** Goal selection (`follower_growth`, `retention_depth`, `share_reach`), `weekly_budget_hours`, preferred languages, derived cache paths.
- **Outputs:** Active profile configuration, disk usage summary, cascade-delete execution status.
- **Failure Modes:** Invalid budget (`<= 0`) rejected (`422`); trying to delete while an `analysis_jobs` row is `running` prompts job cancellation first.

### MOD-02: Content Library & Time Tracker (M1)
- **Inputs:** Video file path or uploaded `.mp4`/`.mov`, project metadata (`title`, `topic_tag`, `language`), time log entries (`activity_type`, `duration_minutes`).
- **Outputs:** `ContentProject`, `EditVersion` (`file_sha256`, duration, resolution, fps), aggregated `production_hours` per edit.
- **Failure Modes:** Corrupted/unreadable container (`ffprobe` failure -> `422 UNSUPPORTED_MEDIA`); duplicate SHA-256 ingestion warns creator before creating duplicate edit; missing source path on disk marks `media_status = "missing_on_disk"` without deleting analytics history.

### MOD-03: Video Technical Analyzer (M1)
- **Inputs:** Read-only path to `EditVersion` media, verified `file_sha256`, tunable threshold profile (`silence_db = -40`, `silence_min_ms = 400`, `black_pix_th = 0.10`, `scene_thresh = 0.30`).
- **Outputs:** Structured `technical_observations` (`pause`, `loudness_integrated`, `loudness_dip`, `true_peak_clipping`, `black_frame`, `scene_cut`) + extracted `16kHz mono WAV` cache + waveform summary JSON.
- **Failure Modes:** `ffmpeg` binary missing -> job fails `failed_terminal` with setup guide; process OOM or timeout -> `failed_retryable`; cancellation -> `SIGTERM` + clean temp dir.

### MOD-04: Speech & Script Engine (M2)
- **Inputs:** Extracted 16kHz mono WAV, selected language mode (`en`, `hi`, `hinglish`, `auto`), Whisper model tier (`small` / `large-v3-turbo` quantized).
- **Outputs:** `transcripts` + `transcript_segments` (`start_ms`, `end_ms`, `raw_asr_text`, `edited_text`, `detected_script`, `confidence`).
- **Failure Modes:** Music-only/no-speech video returns 0 segments cleanly (`status = "no_speech_detected"`); Hinglish Devanagari/Roman mixing (`CLM-025`) is flagged `"needs_review"` so creator corrects errors before hook analysis.

### MOD-05: Hook Analyzer & Suggester (M2)
- **Inputs:** First `0–3000ms` (or first complete clause up to `5000ms`) of verified transcript + MOD-03 observations (`initial_silence_ms`, `opening_cuts_count`, `opening_lufs`).
- **Outputs:** Hook classification (`direct_demo`, `bold_claim`, `question`, `problem_agitation`, `delayed_intro`), technical flags (e.g., `"0.9s dead air before first word"`), and 2–3 deterministic/template-or-local-LLM alternative hooks referencing actual script lines.
- **Failure Modes:** Missing transcript falls back to technical-only hook check (`opening_silence`, `first_cut_ms`) with explicit `"transcript_missing"` banner.

### MOD-06: Publications & Metric Ingestion (M2)
- **Inputs:** Manual snapshot payload or CSV file (`canonical`, `youtube_studio_table`, `meta_business_suite`).
- **Outputs:** Validated `publications` + `metric_snapshots`, `import_batches` audit summary (`inserted`, `superseded`, `duplicates_skipped`, `rejected_rows`).
- **Failure Modes:** Header mismatch enters interactive column-mapping preview (`422` if required keys unmapped); negative counts or future `captured_at` rejected per-row without partial silent corruption.

### MOD-07: Performance Analytics & Dashboard (M1 Skeleton -> M2 Full)
- **Inputs:** Active `metric_snapshots` (`is_active = true`), `edit_versions.production_hours`, creator's active goal (`MOD-01`).
- **Outputs:** Platform-separated KPIs (`engagement_rate_by_views`, `follower_conversion_rate`, `avg_percentage_watched`, `share_rate`, `followers_per_production_hour`), goal alignment summary, ECharts time-series data.
- **Failure Modes:** Zero denominators return `null` + `"denominator_zero"`; mixed pre/post-March 31, 2025 YouTube Shorts views trigger regime warning banner (`CLM-016`).

### MOD-08: Same-Age Cohort Comparator (M2)
- **Inputs:** Target `publication_id`, `age_bucket_hours` (e.g. `48`), matching rules (`platform`, `topic_tag`, `duration_band`, tolerance `+/- 12h`).
- **Outputs:** Cohort medians & IQR, target percentile/delta, effort delta (`production_hours`), and a complete **Inclusion/Exclusion Ledger** listing every non-target post and exact reason code.
- **Failure Modes:** `included_count < 3` displays `"insufficient_cohort"` state (never fabricates statistical significance) and allows user to inspect relaxed-filter preview labeled `"relaxed_comparison_confounded"`.

### MOD-09: Recommendation & Experiment Lab (M2)
- **Inputs:** MOD-03/05 technical/hook defects, MOD-08 cohort comparison, creator's acceptance/modification/rejection, follow-up `EditVersion` (`v2`) + fixed-age snapshots.
- **Outputs:** One focused recommendation (`action`, `evidence_links`, `expected_mechanism`), recorded `Experiment`, paired before/after metrics, uncertainty range, confounder flags, and verdict (`supported` | `refuted` | `inconclusive`).
- **Failure Modes:** Missing follow-up snapshot leaves experiment in `awaiting_snapshot`; confounding shift (different topic or +100% length change) forces explicit confounder banner and defaults verdict suggestion to `inconclusive`.

### MOD-10: Weekly Planner & Reports (M2)
- **Inputs:** `weekly_budget_hours` (e.g. `6.0h`), active `Experiment` priorities, estimated task durations.
- **Outputs:** Weekly schedule with budget meter (`planned_hours / budget_hours`), overrun alert, and standalone Markdown/JSON/CSV report export.
- **Failure Modes:** Overrun is advisory (warns clearly in red/amber without silently dropping tasks).

### MOD-11: Audience Feedback & Grounded Assistant (M3)
- **Inputs:** Imported/manual comment text, natural-language creator question.
- **Outputs:** Comment labels (`question`, `objection`, `praise`, `request`, `abstain_low_confidence`), `pgvector` retrieved record snippets, Ollama narrative citing SQL query outputs + clickable record IDs.
- **Failure Modes:** Ollama stopped/unavailable -> deterministic SQL summaries & `pgvector` snippets still render cleanly; numeric verification mismatch -> assistant response blocked and replaced with raw deterministic table.

### MOD-12: Live API Connectors & Gated Forecasting (M4)
- **Inputs:** OAuth tokens (YT Analytics API / IG Graph API), historical dataset (provisional minimum gate `>= 30` distinct `content_group_id` items `[PROPOSED HEURISTIC]`, subject to M4 empirical variance review).
- **Outputs:** Synced snapshots, walk-forward CV report (baseline Ridge/median vs XGBoost), gated interval forecast (only if gate passes).
- **Failure Modes:** Personal IG account (`CLM-011`) -> clear prerequisite checklist; forecasting gate failed -> module stays disabled (`FORECASTING_GATED_OFF`) with exact CV MAE comparison vs baseline.

---

## 3. Cold-Start Behavior & Minimum Evidence Matrix

A creator starting on Day 1 has **zero historical posts** (`CLM-033`). ContentIQ Lab must still deliver immediate value in M1–M2 without faking insights.

| Insight / Feature | Minimum Evidence Required | Cold-Start Behavior (`Below Minimum`) | What the User Sees in the UI |
|---|---|---|---|
| **Technical Video QC (`MOD-03`)** | 1 local video file (`>= 1s` duration) | **Works immediately on Day 1** (zero history needed). | Full timestamped pauses, loudness (LUFS), black frames, and scene cuts. |
| **Transcript & Hook Review (`MOD-04`, `MOD-05`)** | 1 video with speech | **Works immediately on Day 1** using structural/acoustic hook heuristics. | Editable transcript + opening 3s check + heuristic rationale (`"no historical benchmark yet"`). |
| **Goal Dashboard (`MOD-07`)** | `>= 1` publication + `>= 1` active snapshot | Shows single-post card; hides multi-post trendlines. | Empty-state prompt to import first snapshot or load isolated Demo Sandbox (`examples/`). |
| **Same-Age Cohort Comparison (`MOD-08`)** | `>= 3` comparable posts on same platform & age bucket (`[PROPOSED TARGET]`) | Refuses cohort average claims; shows `N = 0, 1, or 2` explicitly. | `"Insufficient cohort (found 1/3 minimum comparable posts at 48h)."` + Exclusion Ledger showing why others did not match. |
| **Experiment Verdict (`MOD-09`)** | 1 baseline + 1 revised follow-up at matched age (and `>= 2` pairs for repeat rule confidence) | Allows recording hypothesis immediately; evaluates delta transparently as `inconclusive` when `N=1` pair. | `"Early single-pair observation (+1.2% retention, N=1). Marked INCONCLUSIVE until repeated or outside historical noise."` |
| **Comment Sentiment/Intent (`MOD-11`, M3)** | `>= 5` comments on a post (`[PROPOSED TARGET]`) | Classifies single comments individually; suppresses percentage summary charts. | Individual tagged comments + `"Abstained"` count where confidence < threshold. |
| **Forecasting (`MOD-12`, M4)** | Provisional `>= 30` independent `content_group_id` records (`[PROPOSED HEURISTIC]`) + beat baseline MAE on chronological CV (`CLM-028`) | **Feature disabled (`OFF`).** | Settings/Forecasting card: `"Forecasting disabled (12/30 provisional content groups; validation gate not yet passed)."` |
