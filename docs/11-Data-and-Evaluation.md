# ContentIQ Lab — Data Governance, Platform Metric Matrix & Evaluation Plan

**Document Version:** 1.0.0  
**Date:** 2026-12-15  
**Status:** Draft for Review (Pre-Implementation)  
**Purpose:** Define data provenance, validation, consent/deletion, the platform metric availability matrix, deterministic KPI formulas with edge-case rules, and reproducible evaluation procedures for all five MVP capabilities.  
**Dependencies:** [07-Database.md](./07-Database.md), [08-API.md](./08-API.md), [sources.csv](./evidence/sources.csv), [claims.csv](./evidence/claims.csv)  

---

## 1. Data Provenance, Consent & Deletion

- **Provenance Tracking:** Every `metric_snapshots` row records `import_batch_id`, `source_format` (`manual`, `canonical_csv`, `youtube_studio_csv`, `meta_business_csv`, `api_sync`), `captured_at`, and `row_payload_hash`. Every `edit_versions` row records `file_sha256` and `media_storage_mode`.
- **Consent & Offline Boundary:** No media or analytics data leaves the local MacBook Air in M1–M3 (`NFR-001`). M4 OAuth sync requires explicit per-platform opt-in and OS Keychain storage.
- **Deletion (`FR-020`):** Cascade project deletion removes DB records and `data/derived/{edit_id}/` files atomically; dry-run preview shows exact counts before execution.

---

## 2. Platform Metric Dictionary & Availability Matrix (`2026-12-15`)

All external availability facts below trace to official Meta (`SRC-002`, `SRC-006`) and Google (`SRC-003`–`SRC-006`) documentation checked on `2026-12-15`.

| Canonical Concept | Instagram Reels Exact Field / Availability | YouTube Shorts Exact Field / Availability | Denominator & Units | Prerequisites & Permissions | Supported Ingestion Routes (MVP vs M4) | Evidence & Caveats |
|---|---|---|---|---|---|---|
| **Views / Plays** | `views` (replaced `plays`/`impressions` Apr 21, 2025 `CLM-008`) | `views` (since Mar 31, 2025: every playback start/replay `CLM-016`) | Count (integer `>= 0`) | IG API: Pro account + `instagram_business_manage_insights` (IG Login, no FB Page) OR FB Page + `instagram_manage_insights` (FB Login) (`CLM-011`); YT API: `yt-analytics.readonly` (`CLM-015`) | MVP: Manual, CSV (`CLM-013`, `CLM-019`); M4: Graph/Analytics API | `[CLM-008]`, `[CLM-016]`; YT pre/post Mar 2025 `views` cannot be mixed blindly (`metric_regime` required). |
| **Meaningful / Engaged Views** | Not separately split as `engagedViews` (see `views` + `reels_skip_rate`) | `engagedViews` (Analytics API & Studio Advanced Mode `CLM-016`) | Count (integer `>= 0`) | YT Analytics API OAuth or Studio Export (`SRC-003`, `SRC-005`) | MVP: Manual, YT Studio CSV; M4: Analytics API | `[CLM-016]` (`VERIFIED`); `engagedViews` preserves pre-Mar-2025 Shorts counting. |
| **Likes / Comments** | `likes`, `comments` | `likes`, `comments` (`Analytics API`); `likeCount`, `commentCount` (`Data API v3`) | Count (integer `>= 0`) | Public counts on YT Data API; Pro/OAuth for IG/YT Analytics | MVP: Manual, CSV; M4: API | `[CLM-009]`, `[CLM-015]`, `[CLM-020]`. |
| **Shares** | `shares` (IG Media Insights) | `shares` (**YT Analytics API ONLY**; absent in Data API v3 `CLM-020`) | Count (integer `>= 0`, nullable) | YT requires OAuth `yt-analytics.readonly` (`SRC-003`) | MVP: Manual, CSV (preserve `null` if absent); M4: Analytics API | `[CLM-009]`, `[CLM-020]` (`VERIFIED`). |
| **Saves / Bookmarks** | `saved` (IG Media Insights `CLM-009`) | **Not applicable / unavailable** | Count (integer `>= 0`, nullable) | IG Pro account (`SRC-002`) | MVP: Manual, Meta CSV; M4: IG API | `[CLM-009]`; stored strictly in `ig_saved`, never blended into YT engagement. |
| **Avg Watch Duration** | `ig_reels_avg_watch_time` (API payload scaling unverified `ms` vs `s` `CLM-009`) | `averageViewDuration` (seconds, excludes loops `CLM-017`) | Seconds (`>= 0`, nullable) | IG Pro account / YT Analytics OAuth | MVP: Manual, CSV; M4: API | `[CLM-009]` (`PARTIALLY_VERIFIED` unit scale), `[CLM-017]`. |
| **Avg % Watched** | Derived: `avg_watch_sec / duration_sec * 100` (not direct Graph API field) | `averageViewPercentage` (can exceed `100%` on loops `CLM-017`) | Percentage (`0..200+`, nullable) | Derived locally from `edit_versions.duration_ms` or YT CSV/API | MVP: Derived or YT CSV; M4: Analytics API | `[CLM-017]` (`VERIFIED`). Never clamp `> 100%`. |
| **3s Opening Retention / Skip** | `reels_skip_rate` (estimated % skipped in first 3s; omitted below threshold `CLM-009`) | Studio UI *"Viewed vs. swiped away"* (**NOT in `reports.query` API** `CLM-018`) | IG: `[0,1]` skip ratio; YT: `[0,100]` stayed % | IG API: threshold-gated; YT: Studio UI / CSV only | MVP: Manual (`stayed_to_watch_pct`), Meta CSV/API (`reels_skip_rate`) | `[CLM-009]`, `[CLM-018]` (`VERIFIED` API gap). |
| **Attributed Followers / Subs Gained** | `follows` (per Reel in IG Insights UI & Graph API `CLM-009`, `CLM-013`) | `subscribersGained` (**YT Analytics API / Studio only** `CLM-020`) | Count (integer `>= 0`, nullable) | Must distinguish **post-attributed** gains from **account-level** net daily deltas (`CLM-013`) | MVP: Manual, CSV; M4: Analytics/Graph API | `[CLM-013]` (`PARTIALLY_VERIFIED` Meta CSV column variance), `[CLM-020]`. |

---

## 3. Canonical KPI Formulas, Units & Edge-Case Rules (`CLM-007`)

Let $D = \text{duration\_ms} / 1000.0$ (seconds) and $H = \text{logged\_production\_minutes} / 60.0$ (hours on `EditVersion`).

1. **Engagement Rate by Views (`engagement_rate_by_views`):**
   $$\text{ER}_{\text{views}} = \frac{\text{likes} + \text{comments} + \text{shares}}{\text{views}}$$
   - *Rule:* If `views == 0` or `views is null`, return `null` (`"denominator_zero"` / `"missing_views"`). If `shares is null`, return `null` (`"missing_component:shares"`) so incomplete platform rows are never silently equated to complete rows; optionally expose `core_likes_comments_rate = (likes + comments) / views` separately.
   - *IG Saves Separation:* Keep `ig_engagement_with_saves_rate = (likes + comments + shares + ig_saved) / views` in an IG-only field (`BR-03`).
2. **Follower Conversion Rate (`follower_conversion_rate`):**
   $$\text{FCR} = \frac{\text{attributed\_followers\_gained}}{\text{views}}$$
   - *Rule:* Strictly uses **post-attributed** followers/subscribers (`follows` / `subscribersGained`), never account-level daily net change (`CLM-013`). Null if `views == 0` or `attributed_followers_gained is null`.
3. **Average Percentage Watched (`avg_percentage_watched`):**
   $$\text{APW} = \left(\frac{\text{avg\_watch\_duration\_sec}}{D}\right) \times 100$$
   - *Rule:* Unclamped above `100.0%` (`CLM-017`). If `APW > 100.0`, set `includes_replays_likely = true`. Null if $D \le 0$ or `avg_watch_duration_sec is null`.
4. **Share Rate (`share_rate`):**
   $$\text{SR} = \frac{\text{shares}}{\text{views}}$$
   - *Rule:* Null if `views == 0` or `shares is null`.
5. **Followers per Production Hour (`followers_per_production_hour`):**
   $$\text{FPH} = \frac{\text{attributed\_followers\_gained}}{H}$$
   - *Rule:* Uses `EditVersion` production hours (`H`), NOT summed across cross-posts (`BR-01`). Null if $H == 0$ (`"denominator_zero"`).

### Worked Example Arithmetic Verification (`BRIEF-01`, `CLM-007`)
Given synthetic 30s post (`duration = 30s`, `views = 1000`, `likes = 60`, `comments = 10`, `shares = 5`, `attributed_followers_gained = 12`, `avg_watch_duration_sec = 18s`, `production_hours = 2.0h`):
- $\text{ER}_{\text{views}} = (60 + 10 + 5) / 1000 = 75 / 1000 = 0.075 \ (7.5\%)$ — **Verified**
- $\text{FCR} = 12 / 1000 = 0.012 \ (1.2\%)$ — **Verified**
- $\text{APW} = (18 / 30) \times 100 = 60.0\%$ — **Verified**
- $\text{SR} = 5 / 1000 = 0.005 \ (0.5\%)$ — **Verified**
- $\text{FPH} = 12 / 2.0 = 6.0\text{ followers/hour}$ — **Verified**

### Mandatory Edge-Case Matrix (Verified in `examples/expected-calculations.json`)
| Edge Case | Input Condition | Expected Output |
|---|---|---|
| **Zero Views** | `views = 0` | `engagement_rate_by_views = null`, `follower_conversion_rate = null`, `share_rate = null`, `null_reasons = "denominator_zero"` |
| **Missing Shares** | `shares = null` | `share_rate = null`, `engagement_rate_by_views = null`, `null_reasons = "missing_component:shares"` |
| **Zero Production Hours** | `production_hours = 0` | `followers_per_production_hour = null`, `null_reasons = "denominator_zero"` |
| **Repeat / Loop Views** | `avg_watch_duration_sec = 36`, `duration = 30` | `avg_percentage_watched = 120.0`, `includes_replays_likely = true` (unclamped) |
| **Duplicate Snapshot** | Exact re-upload of `valid-import.csv` | `rows_inserted = 0`, `rows_skipped_dup = N` |
| **Late Update (48h lag)** | New snapshot for same `(pub_id, 48h)` with updated counts | Old snapshot `is_active = false`, new snapshot `is_active = true`, aggregate uses only new row |
| **Cross-Post Effort** | 1 Edit (`2.0h`) -> 1 IG Reel + 1 YT Short | Total production effort = `2.0h` (plus optional packaging mins), NOT `4.0h` |

---

## 4. Reproducible Evaluation Procedures for Every MVP Capability

1. **Capability 1 (Video Technical QC):** Run FFmpeg pipeline on a synthetic 30s `.mov` fixture containing known injected events (1.0s silence at `0.0s`, `0.3s` black frame at `14.2s`, 2 hard scene cuts at `5.0s` and `20.0s`, known `-18 LUFS` audio gain). Assert detected timestamps match ground truth within `+/- 150ms` and `file_sha256` before/after is unchanged (`TST-INT-003`, `TST-PRIV-001`).
2. **Capability 2 (Transcription & Hooks):** Evaluate `whisper.cpp` on 10 labeled creator clips (EN/HI/Hinglish) measuring WER/CER pre- vs post-human-edit (`TST-ML-001`); verify opening 3s hook analyzer cites >= 1 true telemetry observation and produces >= 2 valid alternatives (`TST-ML-002`).
3. **Capability 3 (Import & Analytics):** Run parser against `examples/valid-import.csv`, `examples/invalid-import.csv`, and duplicate re-imports; assert `expected-calculations.json` matches to `1e-6` precision across all edge cases (`TST-UNIT-002`, `TST-UNIT-003`, `TST-INT-007`).
4. **Capability 4 (Same-Age Cohort Comparator):** Run comparator on synthetic 10-post fixture spanning mixed platforms, topics, durations, and ages (`24h`/`48h`/`7d`); assert every post appears in either `included_posts` or `excluded_posts` with deterministic reason codes (`TST-INT-008`).
5. **Capability 5 (Recommendation -> Experiment Loop):** Execute `examples/worked-example.md` end-to-end via API test: accept recommendation -> record `v2` edits -> ingest 48h IG & YT snapshots -> verify outcome returns numeric deltas, uncertainty note, confounder list, and allows `inconclusive` verdict (`TST-UNIT-004`, `TST-E2E-002`).
