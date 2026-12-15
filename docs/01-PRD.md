# ContentIQ Lab — Product Requirements Document (PRD)

**Document Version:** 1.0.0  
**Date:** 2026-12-15  
**Status:** Draft for Review (Pre-Implementation)  
**Purpose:** Define the product vision, user persona, jobs to be done, release scope, exclusions, competitive positioning, success criteria, and creator validation plan for ContentIQ Lab.  
**Dependencies:** [BRIEF-01 / PROGRESS.md](./PROGRESS.md), [sources.csv](./evidence/sources.csv), [claims.csv](./evidence/claims.csv), [research-review.md](./evidence/research-review.md)  

---

## 1. Executive Summary & Central Product Question

ContentIQ Lab (internal working name; public naming remains open `[CLM-001]`) is a local-first creator analytics and pre-publish quality workbench designed for short-form technical and educational video creators publishing Instagram Reels and YouTube Shorts `[CLM-001]`.

- **Central Product Question (Owner Requirement — `BRIEF-01`):** *Is a specific creative change worth repeating for the creator's chosen goal, given their weekly production time budget?* `[CLM-002]`
- **Design Philosophy:** Rather than offering opaque cloud "virality scores" `[CLM-031]` or vanity lifetime counters, ContentIQ Lab pairs **deterministic local video inspection** with **human-corrected transcripts**, **same-age effort-normalized comparisons**, and **falsifiable creative experiments** that explicitly surface uncertainty and allow `inconclusive` outcomes `[CLM-003]`, `[CLM-037]`.

> **Evidence Note:** No longer "CreatorIQ Lab" proposal was supplied in the workspace `[CLM-006]`. All product requirements trace to `BRIEF-01`, verified external documentation/literature, or explicitly labeled assumptions/hypotheses.

---

## 2. Target User & Separation of Personal Needs vs. Market Hypotheses

### 2.1 Primary First User (Verified Owner Persona — `BRIEF-01`)
- **Profile:** Final-year B.Tech Computer Science & Engineering student in India balancing campus placements, GATE preparation, and independent content creation `[CLM-001]`.
- **Toolchain & Environment:** Edits vertical short-form videos (Reels / Shorts) in DaVinci Resolve on a MacBook Air (`macOS`) `[CLM-001]`, `[CLM-032]`.
- **Languages:** Produces content in English, Hindi, and Hinglish (Hindi-English code-switched speech) `[CLM-005]`.
- **Core Constraints:** Strict weekly time budget (illustrative constraint: **6 hours/week**) `[CLM-001]`; unpublished video exports must remain private on local disk without uploading to third-party SaaS clouds or spending money `[CLM-001]`, `[CLM-031]`.

### 2.2 Personal Needs vs. Broader Market Hypotheses

| Dimension | Personal Need (Owner Requirement — `BRIEF-01`) | Broader Market Hypothesis (Requires Validation) | Evidence & Next Check |
|---|---|---|---|
| **Pre-publish QC** | Catch dead pauses, low/clipping loudness, black frames, and flat opening 3s in local DaVinci exports before uploading `[CLM-001]`, `[CLM-003]`. | Other student/indie tech creators struggle with pre-publish audio/hook polish and avoid cloud tools due to upload friction or paywalls `[CLM-038]`. | `[CLM-038]` (`UNVERIFIED` market hypothesis; check via Section 8 interviews). |
| **Multilingual Script** | Transcribe and edit Hinglish/Hindi/English scripts locally `[CLM-005]`. | Indian bilingual creators find English-only cloud caption tools inaccurate on Hinglish code-mixing `[CLM-025]`. | `[CLM-025]` verified ASR gap; creator willingness-to-edit is a hypothesis. |
| **Time Budget & ROI** | Measure followers/outcomes per production hour within a ~6h/week cap `[CLM-001]`, `[CLM-004]`. | Part-time creators value "followers per production hour" over raw views `[CLM-038]`. | `[CLM-004]` owner req; `[CLM-038]` hypothesis. |
| **Platform Privacy** | Zero mandatory cloud OAuth or media uploads for MVP `[CLM-001]`, `[CLM-011]`. | Creators with Personal Instagram accounts or privacy concerns prefer CSV/manual import over converting to a Professional account or granting OAuth tokens `[CLM-011]`. | `[CLM-011]` external API constraint verified; user preference hypothesis. |

---

## 3. Problem Statement & Jobs To Be Done (JTBD)

Short-form creators face three disconnected loops: (1) editing in DaVinci Resolve with no automated objective check for pacing/loudness/hook dead-air `[CLM-032]`, (2) reviewing fragmented native dashboards where Instagram and YouTube define "views", "watch time", and "retention" differently and even change definitions mid-year `[CLM-008]`, `[CLM-016]`, `[CLM-018]`, and (3) guessing why a post performed differently without accounting for post age, topic, or production hours `[CLM-002]`, `[CLM-037]`.

### Core Jobs To Be Done

1. **JTBD-1 (Pre-Publish Technical & Hook Check):** *When I export a Reel/Short from DaVinci Resolve on my MacBook Air, I want automated timestamped feedback on pauses, loudness, black frames, scene pacing, and my opening hook in English/Hindi/Hinglish so I can fix glaring retention killers before publishing `[CLM-001]`, `[CLM-003]`, `[CLM-027]`.*
2. **JTBD-2 (Effort-Aware Unified Tracking):** *When I publish to Instagram and YouTube and export CSVs or log snapshots, I want both platforms' metrics normalized honestly—without mixing incompatible definitions or double-counting shared editing hours—so I see true return on my weekly time budget `[CLM-003]`, `[CLM-016]`, `[CLM-018]`.*
3. **JTBD-3 (Fair Same-Age Comparison):** *When comparing a new post against past work, I want to compare only comparable posts at the same post age (e.g., 48h or 7d) and see exactly why other posts were included or excluded `[CLM-003]`, `[CLM-037]`.*
4. **JTBD-4 (Falsifiable Creative Iteration):** *When I choose one suggested change to test on my next edit, I want to record what I actually changed, test it on future uploads, and see whether the outcome improved, degraded, or was inconclusive before repeating it `[CLM-002]`, `[CLM-037]`.*

---

## 4. Product Scope, Milestones & Explicit Exclusions

### 4.1 Five-Capability MVP & Phased Roadmap (`BRIEF-01`)

| Milestone | Scope Included | Primary Capabilities |
|---|---|---|
| **M1 — Foundation & Video Review Core** *(First Technical Milestone)* | Local app shell, Creator Profile & Goal settings, Weekly Time Budget & **Time Tracking** (`CLM-004`), Content Library (projects + edit versions + immutable SHA-256 original file preservation), Capability 1: FFmpeg/OpenCV/Librosa timestamped technical analysis (pauses, audio loudness, black frames, scene changes), Video Review UI with click-to-seek, Local Delete. | Foundation + Capability 1 + Time Tracking |
| **M2 — Complete Five-Capability MVP** | Capability 2: Local Whisper transcription (EN/HI/Hinglish), manual transcript editor, opening hook extraction & reasoned alternatives; Capability 3: Manual entry & validated CSV import (YT Studio / Meta Business Suite / Canonical CSV) + goal-specific ECharts analytics; Capability 4: Same-age cohort comparison with effort & inclusion/exclusion ledger; Capability 5: Single-change Recommendation -> Acceptance/Edit log -> Follow-up Outcome comparison with uncertainty & `inconclusive` verdict; Weekly Planner & Markdown/JSON/CSV Reports. | Full 5-Capability MVP |
| **M3 — Historical Insights & Local Grounded Assistant** | Audience feedback/comment classification (`question`, `objection`, `praise`, `request`, abstention on low confidence); `pgvector` semantic retrieval across transcripts, hooks & experiments; Ollama local LLM explanations grounded strictly in SQL/Python deterministic numbers & record links. | Depth & Retrieval |
| **M4 — Live Integrations & Gated Forecasting** | Optional OAuth connectors (YouTube Analytics API + Instagram Graph API for Professional accounts `[CLM-011]`, `[CLM-015]`); **Forecasting** (scikit-learn linear baseline vs XGBoost) **disabled by default behind feature flag** until chronological + `content_group_id` leakage-free evaluation passes `[CLM-004]`, `[CLM-028]`. | Conditional Automation |

### 4.2 Explicit Exclusions (MVP)
- **No cloud media uploads or multi-tenant SaaS hosting** in M1–M2 `[CLM-001]`, `[CLM-036]`.
- **No automated social posting/scheduling** to Instagram or YouTube (`BRIEF-01`).
- **No ungrounded "Virality Score" or predictive claim** before real creator dataset evidence passes M4 gates `[CLM-004]`, `[CLM-027]`.
- **No live Instagram/YouTube OAuth sync** in M1–M2 (manual + CSV import is primary so personal accounts and offline workflows work immediately `[CLM-011]`, `[CLM-015]`).
- **No video re-encoding/rendering editor** — creator edits in DaVinci Resolve; ContentIQ Lab inspects exports non-destructively `[CLM-001]`, `[CLM-003]`.

---

## 5. Evidence-Based Comparison: Native Analytics & Commercial Tools

All external claims below were verified against first-party product/API pages on 2026-12-15 (`CLM-031`, `SRC-002`–`SRC-006`, `SRC-024`–`SRC-028`).

| Capability | YouTube Studio | Instagram Insights / Meta Suite | vidIQ / TubeBuddy | OpusClip | Descript | Metricool | **ContentIQ Lab (M2 MVP)** |
|---|---|---|---|---|---|---|---|
| **Private local pre-publish DaVinci export QC** | No | No | No | Cloud upload (`SRC-026`) | Cloud/hybrid editor (`SRC-027`) | No | **Yes (local FFmpeg/Librosa/OpenCV)** `[CLM-003]` |
| **EN/HI/Hinglish editable transcript + hook review** | Post-publish auto captions | Post-publish auto captions | Title/tag AI (`SRC-024`) | Auto captions (cloud) | Multi-lang transcript (`SRC-027`) | No | **Yes (local Whisper + manual editor)** `[CLM-005]` |
| **Cross-platform IG Reels + YT Shorts normalization** | YT only (`SRC-005`) | IG/FB only (`SRC-002`) | YT-centric (`SRC-024`, `SRC-025`) | Clip export only (`SRC-026`) | No analytics | Yes (`SRC-028`) | **Yes (separate schemas, honest metrics)** `[CLM-016]` |
| **Production hour tracking & ROI (`followers/hr`)** | No | No | No | No | No | No | **Yes (M1 core)** `[CLM-004]` |
| **Same-age cohort + exclusion transparency** | Manual filtering only | No | Limited channel compare | No | No | Basic sorting | **Yes (explicit ledger)** `[CLM-003]` |
| **Causal hypothesis loop + `inconclusive` result** | No | No | Title/thumb A/B on YT (`SRC-025`) | Opaque Virality Score (`SRC-026`) | No | No | **Yes (core loop)** `[CLM-002]`, `[CLM-037]` |
| **Cost & Cloud Account Requirement** | Free (Google account) | Free (IG account) | Freemium SaaS + OAuth | ~$29/mo Pro + upload | Paid tiers + cloud | Free 30d history + OAuth | **Free local; zero OAuth in M2** `[CLM-001]` |

---

## 6. Measurable Product Success Criteria

All targets below are **`[PROPOSED TARGET]`** for personal MVP validation and M2 acceptance (`CLM-034`):

1. **Pre-Publish Utility (`M1–M2`):** Creator resolves or consciously dismisses >= 80% of high-severity technical issues (pauses > 0.7s, loudness outside target band, black frames) before publishing in >= 4 consecutive uploads `[PROPOSED TARGET]`.
2. **Time-Budget Adherence (`M1–M2`):** Creator logs production hours for 100% of tracked projects and completes weekly planning within the configured weekly cap (e.g., <= 6.0 hours/week) across 4 consecutive weeks `[PROPOSED TARGET]`.
3. **Workflow Completion Speed (`M2`):** Full post-export review (ingest -> technical analysis -> transcript correction -> hook decision) takes <= 10 minutes of creator interaction time on a 30–60s video `[PROPOSED TARGET]`.
4. **Experiment Discipline (`M2`):** At least 3 complete hypothesis cycles (recommendation -> decision -> revised edit -> fixed-age snapshot -> verdict including `inconclusive` where appropriate) executed within the first 6 weeks of personal use `[PROPOSED TARGET]`.
5. **Zero Metric Corruption (`M2`):** 0 instances of double-counted snapshots or double-counted cross-post production hours across all automated tests and manual CSV imports `[CLM-007]`.

---

## 7. Prioritization Framework (MoSCoW)

- **Must Have (M1):** Project/Edit registry, immutable local file preservation, FFmpeg technical observations (`silencedetect`, `blackdetect`, `ebur128`, `scdet`), timestamp-linked review player, time tracking & weekly budget setup, local cascade delete.
- **Must Have (M2 MVP):** Whisper EN/HI/Hinglish transcription + editor, opening hook detection & alternatives, CSV/manual import & validation, ECharts goal dashboards, same-age comparator with inclusion/exclusion reasons, recommendation -> experiment outcome loop (`inconclusive` supported), weekly planner, exportable reports.
- **Should Have (M3):** Comment classification (`abstention`-enabled), `pgvector` semantic search, grounded Ollama Q&A assistant.
- **Could Have / Conditional (M4):** Instagram Graph API + YouTube Analytics API OAuth sync, leakage-free forecasting (enabled only if evaluation gates pass).
- **Won't Have (Current Scope):** Video timeline editing, auto-publishing, paid cloud multi-tenancy, unvalidated virality scores.

---

## 8. Creator Interview & Validation Plan (De-Risking Market Hypotheses)

Because `BRIEF-01` represents one verified owner persona (`CLM-001`), broader market hypotheses (`CLM-038`) must be tested via a lightweight 2-week discovery study before building any external-facing polish:

- **Sample:** 6–8 independent Indian short-form creators (mix of B.Tech/CS student-creators, GATE/tech educators, and coding demo creators posting 1–4 Reels/Shorts per week).
- **Method:** 25-minute semi-structured interviews + 10-minute screen-share of their current DaVinci/CapCut -> YouTube Studio/Instagram Insights review workflow.
- **Key Validation Questions:**
  1. Walk through the last Reel/Short you exported—how did you check audio levels, pauses, and the first 3 seconds before posting?
  2. How many hours did that post take, and do you currently track whether extra editing hours changed followers or retention?
  3. Show a redacted CSV export from YouTube Studio / Meta Business Suite: which metric confuses you most, and what would make you distrust a recommendation?
  4. Would you keep a tool that runs locally on your laptop with manual/CSV import if it avoids connecting your social account?
- **Falsification / Pivot Criterion:** If >= 5 of 6 creators report zero willingness to log production hours or import CSVs manually even with templates, prioritize semi-automated local CSV watch-folders and reconsider M4 OAuth prioritization earlier (still subject to API prerequisites `[CLM-011]`).

---

## 9. Limitations & Unresolved Decisions

- **Hardware Unverified (`CLM-033`):** Exact MacBook Air model (M1/M2/M3), RAM (8 GB vs 16 GB+), and free SSD space are not yet checked; M1/M2 defaults must remain safe for 8 GB unified memory.
- **CSV Locale Variance (`CLM-013`, `CLM-019`):** Exact CSV column exports from the owner's YouTube Studio and Meta Business Suite accounts have not yet been inspected.
- **Public Name (`CLM-001`):** Public branding remains open; all code and docs use `ContentIQ Lab`.
