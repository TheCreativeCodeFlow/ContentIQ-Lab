# ContentIQ Lab — Worked End-to-End Example (Synthetic)

**Document Version:** 1.0.0  
**Date:** 2026-12-15  
**Status:** Synthetic Walkthrough (`is_demo = true`)  
**Notice:** **All metrics, video clips, timestamps, and outcomes below are SYNTHETIC examples** designed to illustrate ContentIQ Lab's calculations, safeguards, and decision loop (`BRIEF-01`, `CLM-007`). They must never be cited as empirical evidence of user demand or model accuracy.  

---

## Scenario & Weekly Constraint

- **Creator:** Final-year B.Tech CSE student preparing for GATE + placements (`CLM-001`).
- **Goal:** `follower_growth` (secondary: `retention_depth`).
- **Weekly Time Budget:** **6.0 hours/week** (`360 minutes`).
- **Project:** `Local RAG CLI Demo` (`slug: local-rag-cli-demo`, `topic_tag: ai_project_demo`, `primary_language: hinglish`).

---

## Step 1 — Export `v1` from DaVinci Resolve & Technical Review (M1)

1. Creator exports `rag-demo-v1.mov` (`30.8s`, `1080x1920`, `H.264`) and logs `1.5h` (`90 min`: 30m script + 60m edit).
2. ContentIQ Lab verifies `media_storage_mode = reference_readonly`, computes `file_sha256`, and runs FFmpeg (`FR-005`):
   - `00:00.0–00:00.8` (`pause`, High): `-49 dBFS` dead air before speaking starts.
   - `00:14.2–00:14.5` (`black_frame`, High): accidental `300ms` timeline gap.
   - `00:00.0–00:30.8` (`loudness_integrated`, Warning): `-19.1 LUFS` (below `-14 LUFS` target).

---

## Step 2 — Hinglish Script Correction & Hook Diagnosis (M2)

1. Local `whisper.cpp` (`language_mode: hinglish`) transcribes opening `0.8–4.0s`:
   - `raw_asr_text`: *"Aaj hum dekhenge ek local rag pipe line kaise banate hain..."*
2. Creator edits `edited_text` to *"Aaj hum dekhenge ek local RAG pipeline kaise banate hain..."* (`is_human_verified = true`; `raw_asr_text` preserved).
3. **Hook Analyzer (`MOD-05`):** Labels opening `delayed_intro` (`0.8s` dead air + generic setup) and suggests:
   - **Suggestion 1:** *"Ye local RAG CLI 0 rupees mein aapke PDFs search karta hai — 30 seconds mein dekho."* (Cuts `0.8s` pause; leads with live terminal query at `0.0s`).

---

## Step 3 — Recommendation, Decision & Revised `v2` Export (M2)

1. System generates Recommendation `REC-01` (*"Trim 0.8s opening pause, fix 14.2s black frame, normalize audio to ~-14 LUFS, and lead with working terminal demo"*).
2. Creator clicks **Accept**, creating `EXP-01` (`target_metric: avg_percentage_watched`, `target_age_bucket_hours: 48`).
3. Creator re-edits in DaVinci Resolve (`+0.5h` = **2.0h total** on `edit_v2_001`, `30s` duration), fixes the black frame and loudness (`-14.2 LUFS`), records `actual_changes_made`, and publishes `edit_v2_001` to **two platforms**:
   - `pub_yt_v2` (`youtube_shorts`, `metric_regime: yt_post_2025_03_31`)
   - `pub_ig_v2` (`instagram_reels`, `metric_regime: ig_unified_views_2025_04`)

---

## Step 4 — Fixed-Age `48h` Snapshots & KPI Verification (`CLM-007`)

At `48h` post-publish, creator imports `examples/valid-import.csv`. Focusing on the `pub_yt_v2` row (`30s`, `1,000` views, `60` likes, `10` comments, `5` shares, `12` attributed subscribers gained, `18.0s` avg watch duration, `2.0h` production effort):

| KPI | Formula | Calculation | Result |
|---|---|---|---|
| `engagement_rate_by_views` | `(likes + comments + shares) / views` | `(60 + 10 + 5) / 1000` | **7.5%** (`0.075`) |
| `follower_conversion_rate` | `attributed_followers_gained / views` | `12 / 1000` | **1.2%** (`0.012`) |
| `avg_percentage_watched` | `(avg_watch_duration_sec / 30) * 100` | `(18.0 / 30.0) * 100` | **60.0%** |
| `share_rate` | `shares / views` | `5 / 1000` | **0.5%** (`0.005`) |
| `followers_per_production_hour` | `attributed_followers_gained / 2.0` | `12 / 2.0` | **6.0 followers/hr** |

- **Effort Deduplication Check:** Even though `edit_v2_001` was published to both YouTube Shorts (`pub_yt_v2`: 12 followers) and Instagram Reels (`pub_ig_v2`: 16 followers), unique production time remains **2.0 hours** (NOT 4.0 hours), yielding `28 / 2.0 = 14.0` combined attributed followers per unique production hour.
- **Duplicate & Late-Update Safety:** Re-importing `valid-import.csv` skips both rows (`0` added). If Instagram `48h` stats settle higher at `54h` due to Meta's lag (`CLM-012`), the new snapshot supersedes `pub_ig_v2`'s previous `48h` row (`is_active = false` on old row).

---

## Step 5 — Follow-Up Evaluation & How Evidence Changes Next Week's 6h Plan

1. **Same-Age Cohort (`48h +/-12h`):** `pub_yt_v2` (`60.0%` watch, `6.0 followers/hr`) outperforms the creator's 4 matched YouTube AI-demo posts (median `47.0%`, IQR `41%–53%`).
2. **Experiment Verdict (`EXP-01`):** Because `N = 1` revised project (`v2`), ContentIQ Lab displays uncertainty and marks the initial verdict **`INCONCLUSIVE`** (*"Promising +13.0pp retention shift on N=1 project, but confounded by Sunday evening posting and audio loudness fix; repeat once more to confirm"*).
3. **Next Week's 6-Hour Plan (`MOD-10`):** Instead of spending 5 hours building a heavy multi-tool animation, the creator allocates their **6.0h weekly budget** based on evidence:
   - `2.5h`: Repeat the **0.0s terminal-demo hook** on next topic (*"Python Profiling Short"*) to test whether the `EXP-01` uplift replicates (`N=2`).
   - `2.5h`: Produce 1 GATE/Placement quick-tip Short (high historical `shares` per hour).
   - `1.0h`: 48h CSV import, transcript review, and experiment adjudication -> **Total: `6.0h / 6.0h`**.
