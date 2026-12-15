# ContentIQ Lab — Literature & Competitive Research Review

**Document Version:** 1.0.0  
**Date:** 2026-12-15  
**Status:** Verified Literature Review (External Hardware/Account Checks Pending)  
**Purpose:** Synthesize primary platform documentation, peer-reviewed academic research, and commercial product comparisons supporting ContentIQ Lab's architecture, metric model, AI/ML boundaries, and positioning.  
**Dependencies:** [sources.csv](./sources.csv), [claims.csv](./claims.csv)  

---

## 1. Search Protocol & Methodology

- **Search Date:** 2026-12-15
- **Sources Queried:** Primary developer portals (`developers.facebook.com`, `developers.google.com`, `support.google.com`), official tool documentation (`ffmpeg.org`, `fastapi.tiangolo.com`, `github.com/pgvector/pgvector`, `echarts.apache.org`, `librosa.org`, `github.com/ollama/ollama`, `redis.io`), peer-reviewed scholarly venues (ICML/PMLR, Interspeech, IEEE ICASSP, ACL/LREC, ACM CHI, ACM CSCW, ACM TKDD, Information Sciences), and first-party commercial SaaS pages (`vidiq.com`, `tubebuddy.com`, `opus.pro`, `descript.com`, `metricool.com`).
- **Search Terms Logged:**
  1. `Instagram Graph API IG Media insights Reels metrics ig_reels_avg_watch_time views shares`
  2. `Instagram Insights API deprecation plays impressions views 2025 ig_reels_avg_watch_time instagram_manage_insights`
  3. `Instagram Reels Insights "follows" per reel Meta Business Suite CSV vs Instagram app Insights vs Graph API`
  4. `YouTube Analytics API metrics averageViewDuration averageViewPercentage subscribersGained Shorts`
  5. `YouTube Data API v3 videos.list statistics vs YouTube Analytics API shares subscribersGained averageViewDuration`
  6. `YouTube Studio Shorts analytics "Viewed vs. swiped away" "Engaged views" API availability`
  7. `"Robust Speech Recognition via Large-Scale Weak Supervision" Radford ICML 2023 DOI OR arXiv`
  8. `Hindi English code-switching Hinglish Whisper ASR evaluation peer reviewed paper DOI arXiv`
  9. `"IndicWhisper" OR "Vistaar" Bhogale AI4Bharat Interspeech 2023 DOI OR arXiv`
  10. `"short-form video" engagement OR "audience retention" OR "creator" CHI OR CSCW OR ICWSM DOI`
  11. `"Understanding How Personal Activities Are Shared in Short-form Videos" Wang CSCW DOI OR arXiv`
  12. `"Leakage in data mining" Kaufman OR "time series" cross validation leakage Bergmeir Benitez 2012 DOI`
  13. `site:vidiq.com OR site:tubebuddy.com OR site:opus.pro OR site:descript.com` & `site:metricool.com`
- **Inclusion Criteria:** Primary API/tool documentation, peer-reviewed conference/journal publications with verifiable DOIs/PMLR/arXiv links, and first-party commercial feature/pricing pages.
- **Limitations:** Web queries returned grounded summaries of official pages and abstracts rather than raw live API JSON responses from a user-owned Meta/Google account. Commercial pricing/feature pages reflect public claims as of 2026-12-15 and were not tested via paid subscriptions.

---

## 2. Platform API & Analytics Reality (Instagram Reels vs. YouTube Shorts)

### 2.1 Instagram Reels (`SRC-002`, `SRC-006`)
- **2025 Metric Unification (`CLM-008`):** Effective April 21, 2025, Meta deprecated `impressions`, `plays`, `clips_replays_count`, and `ig_reels_aggregated_all_plays_count` in favor of a unified `views` metric.
- **Reels-Specific Metrics (`CLM-009`, `CLM-010`):** Available media insights include `views`, `reach`, `likes`, `comments`, `shares`, `saved`, `follows`, `ig_reels_avg_watch_time`, `ig_reels_video_view_total_time`, and `reels_skip_rate` (first 3 seconds skip rate, estimated and omitted below threshold). `profile_visits` is documented for Feed/Stories, not reliably populated on Reels insights.
- **Prerequisites & Latency (`CLM-011`, `CLM-012`, `CLM-014`):** Graph API requires an Instagram Professional account (Creator or Business); personal accounts are unsupported. Meta supports two official auth paths: **Instagram API with Instagram Login** (`graph.instagram.com`, scopes `instagram_business_basic` / `instagram_business_manage_insights`, **no Facebook Page required**) and **Instagram API with Facebook Login** (`graph.facebook.com`, requires a linked Facebook Page and `instagram_manage_insights`). Data can lag up to 48 hours; account-level breakdowns require minimum follower thresholds (~100 followers).
- **CSV / UI Gap (`CLM-013`):** Native Instagram mobile app shows per-Reel *Follows*, whereas Meta Business Suite CSV exports vary by report template and locale and can be misread if account-level follower change is confused with Reel-attributed follows.

### 2.2 YouTube Shorts (`SRC-003`, `SRC-004`, `SRC-005`, `SRC-006`)
- **March 31, 2025 View Regime Change (`CLM-016`):** YouTube changed Shorts `views` to count every playback start/replay with no minimum watch-time threshold, while retaining the prior meaningful-view definition under `engagedViews`. **Implication for ContentIQ Lab:** Mixing pre- and post-March-2025 `views` without tracking `engagedViews` introduces an artificial step-change confounder!
- **Looping & Retention (`CLM-017`):** `averageViewDuration` and `averageViewPercentage` exclude looping clips traffic in standard API definitions, yet loop/rewatch behavior can push `averageViewPercentage` above 100%.
- **API Gaps (`CLM-018`, `CLM-020`):** YouTube Data API v3 (`videos.list?part=statistics`) only exposes `viewCount`, `likeCount`, and `commentCount`—it **lacks** `shares`, `averageViewDuration`, `averageViewPercentage`, and `subscribersGained`. Even the YouTube Analytics API (`reports.query`) does **not** support Shorts feed *"Viewed vs. swiped away"* (*Stayed to watch %*) or *"Shown in feed"*, which remain restricted to YouTube Studio UI / exports.

---

## 3. Academic Literature Synthesis

### 3.1 Multilingual & Hinglish Speech Recognition (`CLM-023`, `CLM-025`, `CLM-026`)
1. **Radford et al. (2023, ICML / PMLR v202, `SRC-008`):** *Robust Speech Recognition via Large-Scale Weak Supervision* (`arXiv:2212.04356`, peer-reviewed ICML 2023). Trained on 680k hours; strong zero-shot English/multilingual robustness, MIT license (`SRC-009`).
2. **Bhogale et al. (2023, Interspeech 2023, `SRC-010`):** *Vistaar / IndicWhisper* (`DOI:10.21437/Interspeech.2023-2589`, peer-reviewed). Fine-tuned Whisper models improve Indian language WER significantly over base Whisper, though primarily benchmarked on monolingual Indic datasets.
3. **Contrary / Gap Evidence — Code-Switching Degradation (`CLM-025`):**
   - **Biswas et al. (2025, Interspeech 2025, `SRC-011`):** *Adapting Whisper for low-resource Hindi-English Code-Mix speech...* (`DOI:10.21437/Interspeech.2025-447`, peer-reviewed) demonstrates that out-of-the-box Whisper struggles on low-resource Hindi-English code-mixed speech without language prompting or adaptation.
   - **Zhao et al. (2025, IEEE ICASSP 2025, `SRC-013`):** *Adapting Whisper for Code-Switching...* (`DOI:10.1109/ICASSP49660.2025.10889634`, peer-reviewed) documents intra-sentence code-switching interference in Whisper's encoder and decoder language tokens.
   - **Agro et al. (2025, LREC/ACL, `SRC-012`):** Systematic review confirming E2E ASR degradation on code-switched speech and inconsistent script normalization (Devanagari vs. Romanized Hinglish).
   - **Design Consequence:** ContentIQ Lab **must** treat Whisper transcripts as editable drafts (`human-in-the-loop` script & Hinglish correction) before hook analysis or retrieval indexing.

### 3.2 Short-Form Video Structure, Creator Analytics & Cognitive Context (`CLM-027`)
1. **Wang, Zhu & Epstein (2025, PACM-HCI / CSCW, `SRC-014`):** *Understanding How Personal Activities Are Shared in Short-form Videos* (`DOI:10.1145/3757435`, peer-reviewed). Shows creators structure short-form videos into deliberate narrative phases (before/during/after) to sustain attention.
2. **Chiossi et al. (2023, ACM CHI '23, `SRC-015`):** *Short-Form Videos Degrade Our Capacity to Retain Intentions* (`DOI:10.1145/3544548.3580778`, peer-reviewed). Demonstrates rapid context switching in swipe feeds degrades prospective memory—contextualizing why early 0–3s visual/verbal hooks determine swipe-away rates, while also warning against assuming single-metric virality shortcuts.
3. **Contrary / Methodological Caution:** Observational short-form data has heavy algorithmic rank skew and confounding; a pattern observed in top posts is not guaranteed to cause uplift on a creator's next upload (`CLM-037`).

### 3.3 Data Leakage & Time-Series Evaluation (`CLM-028`)
1. **Kaufman et al. (2012, ACM TKDD, `SRC-016`):** *Leakage in Data Mining* (`DOI:10.1145/2382577.2382579`, peer-reviewed). Establishes formal rules against using post-outcome or future-leaking features during training/splitting.
2. **Bergmeir & Benítez (2012, Information Sciences, `SRC-017`):** *On the use of cross-validation for time series predictor evaluation* (`DOI:10.1016/j.ins.2011.12.028`, peer-reviewed). Establishes why random k-fold CV leaks temporal autocorrelation, motivating chronological + `content_group_id` blocked splits in ContentIQ Lab before any forecasting model is enabled.

---

## 4. Commercial Tool Landscape & Positioning (`CLM-031`)

| Tool | Primary Focus | Local / Offline Video QC | Cross-Platform (IG + YT) | Time / Effort ROI | Causal Experiment Loop | Privacy & Cost | Source |
|---|---|---|---|---|---|---|---|
| **YouTube Studio** | Native YT analytics | No | YT only | No | No | Cloud (Google), Free | `SRC-005`, `SRC-006` |
| **Instagram Insights / Meta Business Suite** | Native IG/FB analytics | No | IG/FB only | No | No | Cloud (Meta), Free | `SRC-002`, `SRC-006` |
| **vidIQ** | YT SEO, AI ideas, Shorts metrics | No | Primarily YT | No | Title/keyword focus, not edit experiments | Cloud OAuth, Freemium SaaS | `SRC-024` |
| **TubeBuddy** | YT SEO, thumbnail A/B testing | No | YT only | No | Thumbnail/title A/B on YT | Cloud OAuth, Freemium SaaS | `SRC-025` |
| **OpusClip** | Cloud AI clipping & "Virality Score" | Cloud upload required | Multi-platform export | No | No; opaque pre-publish score | Cloud SaaS (~$29/mo Pro) | `SRC-026` |
| **Descript** | Text-based media editing | Cloud-hybrid editor | Export agnostic | Editing time only | No analytics experiment loop | Cloud SaaS subscription | `SRC-027` |
| **Metricool** | Cross-platform scheduling & metrics | No | Yes (IG, YT, TikTok) | No | No | Cloud OAuth; Free tier 30-day history | `SRC-028` |
| **ContentIQ Lab (Proposed)** | Local pre-publish QC + hypothesis experiment lab | **Yes (FFmpeg + Whisper local)** | **Yes (IG Reels + YT Shorts)** | **Yes (hours logged per edit)** | **Yes (recommendation -> edit -> fixed-age test)** | **Local-first, zero SaaS fee** | `SRC-001` |

**Novelty Caveat:** ContentIQ Lab does **not** claim novel ML algorithms or guaranteed predictive virality. Its differentiation is an **integrated local-first workflow** combining deterministic video QC, editable multilingual transcription, effort-normalized same-age comparison, and honest hypothesis tracking (`inconclusive` allowed) without uploading unpublished media to third-party SaaS clouds.

---

## 5. Proposed Testable Research Question (For M2/M3 Empirical Study)

- **Research Question (RQ1):** On a creator's own short-form archive (`N >= 20` paired edits/posts across Instagram Reels and YouTube Shorts), does tightening the opening 3 seconds (eliminating initial silence > 0.4s and front-loading a concrete demonstration/claim hook) improve `stayed_to_watch_pct` / `1 - reels_skip_rate` and `followers_per_production_hour` compared to the creator's prior 10 baseline videos, without inflating production time beyond the 6-hour weekly budget?
- **Baseline:** Creator's trailing 10-post median (`avg_percentage_watched`, `follower_conversion_rate`, `followers_per_production_hour`) matched by platform and snapshot age (`48h` / `7d`).
- **Falsification Criterion:** If across at least 6 paired experimental iterations (`>= 2` weeks/cycles), the median delta in 48h `avg_percentage_watched` and `follower_conversion_rate` falls inside the historical interquartile noise band (or degrades `followers_per_production_hour` due to extra editing hours), the hook-tightening hypothesis is **falsified / marked inconclusive** for this creator's niche.
