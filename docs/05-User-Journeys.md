# ContentIQ Lab — User Journeys & Edge-Case Flows

**Document Version:** 1.0.0  
**Date:** 2026-12-15  
**Status:** Draft for Review (Pre-Implementation)  
**Purpose:** Detail step-by-step creator journeys across all five MVP capabilities, weekly planning, cancellation, duplicate imports, partial data, retries, and deletion.  
**Dependencies:** [01-PRD.md](./01-PRD.md), [02-SRS.md](./02-SRS.md), [04-Modules.md](./04-Modules.md)  

---

## 1. End-to-End MVP Loop Overview

```mermaid
flowchart LR
    U["Creator Profile & 6h Weekly Budget (M1)"] --> P["Create Project & Log Edit Time (M1)"]
    P --> V["Ingest DaVinci Export (.mp4/.mov) (M1)"]
    V --> T["FFmpeg Technical QC & Timeline Seek (M1)"]
    T --> S["Local Whisper Transcript + Edit (M2)"]
    S --> H["Opening 3s Hook Check & Suggestions (M2)"]
    H --> R["Record Decision & Export v2 in DaVinci (M2)"]
    R --> M["Publish & Import Manual/CSV Snapshots (M2)"]
    M --> C["Same-Age Cohort Comparison + Effort (M2)"]
    C --> E["Evaluate Hypothesis: Supported / Refuted / Inconclusive (M2)"]
    E --> W["Update Weekly Plan Within 6h Cap (M2)"]
```

---

## 2. Journey 1 — First Use & Creator Setup (M1)

1. Creator opens `http://127.0.0.1:3000` locally (`NFR-002`).
2. App checks `/api/v1/health`: confirms PostgreSQL + FFmpeg status (`whisper.cpp` status noted if M2 enabled).
3. Onboarding Wizard collects:
   - Primary Goal: e.g., `follower_growth` (secondary: `retention_depth`)
   - Weekly Production Time Budget: e.g., `6.0` hours/week (`CLM-001`)
   - Primary Languages: `English`, `Hinglish` (`CLM-005`)
   - Target Platforms: `Instagram Reels`, `YouTube Shorts`
4. Creator optionally loads **Isolated Demo Workspace** (`examples/worked-example/`) to inspect sample analytics without polluting personal records (`BRIEF-01`).

---

## 3. Journey 2 — Local Video Review, Time Tracking & Cancellation/Retry (M1)

1. Creator exports `ai-rag-demo-v1.mov` (`1080x1920`, `30s`) from DaVinci Resolve (`CLM-032`).
2. In ContentIQ Lab, creator creates project **"Local RAG CLI Demo"** (`topic_tag: "ai_project_demo"`), creates Edit `v1`, and logs `1.5` hours (`scripting: 0.5h`, `recording_editing: 1.0h`).
3. Creator selects `ai-rag-demo-v1.mov` (original file preserved read-only; `file_sha256` computed and locked `FR-004`).
4. Creator clicks **Run Technical Analysis**:
   - **Normal Path:** Job transitions `queued` -> `running` -> `succeeded`. Timeline displays:
     - `00:00.0–00:00.8`: `pause` (`-48 dBFS`, High severity — dead air at start)
     - `00:00.0–00:30.0`: `loudness_integrated` (`-18.4 LUFS`, Warning: slightly quiet vs `-14 LUFS` mobile target)
     - `00:14.2–00:14.5`: `black_frame` (`0.3s` accidental gap in DaVinci timeline)
     - `00:03.1`, `00:11.0`, `00:19.4`: `scene_cut` markers.
   - Creator clicks the `00:14.2` `black_frame` chip -> HTML5 `<video>` jumps to `14.2s` immediately (`FR-006`).
5. **Edge Flows (Cancellation & Retry):**

```mermaid
flowchart TD
    Q["Job Queued"] --> R["Job Running (FFmpeg / Whisper)"]
    R -->|"Creator clicks Cancel"| C1["Send SIGTERM to Subprocess"]
    C1 --> C2["Clean Derived Temp Dir (Keep Original File)"]
    C2 --> C3["State: cancelled (Can Re-run Later)"]
    R -->|"Subprocess Crash / Timeout"| F1["State: failed_retryable (Attempt 1/3)"]
    F1 -->|"Creator clicks Retry or Auto-Backoff"| Q
    F1 -->|"Max Retries Exhausted / Missing Codec"| F2["State: failed_terminal + Actionable Error"]
```

---

## 4. Journey 3 — Multilingual Script Correction & Hook Review (M2)

1. Creator triggers **Transcribe & Analyze Hook** on `v1`, choosing language `hinglish` (`FR-008`).
2. `whisper.cpp` runs locally offline (`NFR-001`) on extracted 16kHz mono WAV.
3. Transcript editor displays segments (`0.0–3.2s`, `3.2–9.5s`, ...). One technical term `"RAG pipeline"` was transcribed as `"rag pipe line"` and a Hindi phrase was romanized inconsistently.
4. Creator edits `edited_text` inline (`FR-009`); `raw_asr_text` remains preserved for ASR error tracking, and `is_human_verified = true` is saved.
5. Hook Analyzer inspects `0.0–3.0s` (`"Aaj dekhte hain local rag pipeline..."` preceded by `0.8s` silence):
   - Label: `delayed_intro` (`0.8s` initial dead air + setup phrasing).
   - Grounded Suggestions (`FR-010`):
     - *Suggestion A (Demo-First Visual + Claim):* Cut `0.0–0.8s` silence; start at `0.0s` showing terminal output with *"Ye local RAG CLI 0 rupees mein aapke PDFs search karta hai."* (Reason: removes 0.8s dead air + states concrete utility in first 2s).
     - *Suggestion B (Problem Hook):* *"ChatGPT pe private college notes upload karna risky hai—ye local tool try karo."*

---

## 5. Journey 4 — Publishing & Importing Results (Duplicate & Partial Data Handling) (M2)

1. Creator fixes the issues in DaVinci Resolve (creating `v2`, logging `+0.5h`, total `2.0h` for `v2` or tracked separately per edit), publishes `v2` to **Instagram Reels** and **YouTube Shorts** (`FR-011`).
2. At `post_age = 48h`, creator exports CSVs or fills the Manual Snapshot form (`FR-012`).

```mermaid
flowchart TD
    U["Upload CSV or Submit Manual Snapshot"] --> V{"Validate Schema & Values"}
    V -->|"Negative Views / Bad Date / Unknown Header"| E["Reject Invalid Rows With Field Errors (0 Bad Rows Inserted)"]
    V -->|"Valid Row"| D{"Check Existing Snapshot Key (pub_id + age_bucket)"}
    D -->|"Exact Same Payload/Hash"| S["Skip as Idempotent Duplicate (0 Inserted)"]
    D -->|"Newer Capture for Same Age Bucket (Late 48h Update)"| U2["Insert New Snapshot + Mark Prior Snapshot is_active=false"]
    D -->|"First Snapshot for Age Bucket"| I["Insert New Active Snapshot (Preserve null for Missing Fields)"]
```

- **Partial Data Case:** If the creator imports from YouTube Data API / incomplete export where `shares` is missing (`null`), ContentIQ Lab stores `shares = NULL` (`FR-012`), displays `Share Rate: N/A (missing shares)`, and never treats `null` as `0` (`BR-05`).

---

## 6. Journey 5 — Same-Age Cohort Comparison (M2)

1. Creator opens `v2` YouTube Short at `48h` (`1,000` views, `60` likes, `10` comments, `5` shares, `12` subscribers gained, `18s` avg watch duration, `2.0h` production effort `CLM-007`).
2. Comparator queries archive for `platform = youtube_shorts`, `age_bucket = 48h (+/-12h)`, `topic_tag = ai_project_demo`, `duration_band = 20–45s`.
3. UI displays two tabs:
   - **Included Cohort (`N = 4` posts):** Shows median `avg_percentage_watched = 47.0%` (IQR `41%–53%`), median `followers_per_production_hour = 3.5`, vs `v2` (`60.0%`, `6.0 followers/hr`).
   - **Excluded Posts Ledger (`N = 9` posts):** Every excluded item explains why (e.g., `Post #3: wrong_platform (instagram_reels)`, `Post #7: duration_mismatch (72s vs 20-45s band)`, `Post #11: missing_age_snapshot (only 7d logged)`).
   - **Confounder Banner:** Notes posting day/time differences and reminds creator that observational comparisons are associative, not causal proof (`CLM-037`).

---

## 7. Journey 6 — Tracking a Recommendation to Verdict (M2)

1. Before editing `v2`, creator accepted Recommendation `REC-01` (*"Trim opening 0.8s pause and lead with working terminal demo"*), recording `decision = accepted` and creating Experiment `EXP-01` with hypothesis: *"Trimming initial silence & front-loading demo will raise 48h avg_percentage_watched >= +8pp without adding >0.5h edit time."*
2. Creator logs `actual_changes_made`: *"Cut 0.8s intro pause, moved terminal screen to t=0.0s, boosted voice to -14.2 LUFS."*
3. After `v2` accumulates 48h snapshots on IG Reels and YT Shorts, `EXP-01` compares `v2` vs `v1` (and trailing baseline):
   - System displays sample size (`N = 1` revised edit across 2 platforms), metric deltas, uncertainty band, and warns that `N = 1` is vulnerable to topic/feed variance.
   - Creator can record **`inconclusive`** (recommended until repeated on a 2nd/3rd video) or **`supported`** / **`refuted`** once threshold evidence is met (`FR-017`).

---

## 8. Journey 7 — Weekly Planning Within Time Cap & Full Deletion (M1–M2)

1. **Weekly Planner (`FR-018`):** On Sunday night, creator plans next week against `6.0h` cap (`CLM-001`):
   - Task 1: Repeat opening-demo experiment on "Gate CS Cheat Sheet" (`2.5h`)
   - Task 2: Script & film "Python Profiling Short" (`2.5h`)
   - Task 3: 48h metric import & experiment review (`0.5h`) -> Total `5.5h / 6.0h` (Green). Adding another `1.5h` edit triggers amber warning (`7.0h / 6.0h — exceeds GATE/Placement study budget by 1.0h`).
2. **Deletion (`FR-020`):** Creator opens **Settings / Project Danger Zone** -> clicks **Delete Project** -> modal previews exact row counts (`2 edits, 48 observations, 2 transcripts, 4 publications, 6 snapshots, 1 experiment, 42 MB derived cache`) -> creator types `DELETE local-rag-cli-demo` -> all DB records and derived files are purged atomically (`TST-PRIV-002`).
