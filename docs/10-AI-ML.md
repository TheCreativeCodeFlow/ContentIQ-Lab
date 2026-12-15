# ContentIQ Lab — AI, ML & Deterministic Signal Processing Specification

**Document Version:** 1.0.0  
**Date:** 2026-12-15  
**Status:** Draft for Review (Pre-Implementation)  
**Purpose:** Specify every signal-processing, machine learning, retrieval, and generative task with inputs, algorithms, baselines, alternatives, licenses, local compute assumptions, output schemas, risks, abstention rules, and evaluation procedures.  
**Dependencies:** [04-Modules.md](./04-Modules.md), [research-review.md](./evidence/research-review.md), [11-Data-and-Evaluation.md](./11-Data-and-Evaluation.md), [claims.csv](./evidence/claims.csv)  

---

## 1. Strict Separation of Paradigms

ContentIQ Lab separates three computation tiers so deterministic measurements are never confused with probabilistic ML or generative prose:
1. **Deterministic Signal Processing (M1):** FFmpeg, `ffprobe`, OpenCV, Librosa — exact reproducible timestamps and physical signal metrics (`CLM-021`).
2. **Classical / Neural ML Inference (M2–M4):** Local Whisper ASR (`CLM-023`), M3 Comment Classifier, M3 `pgvector` embeddings, and M4 Gated Forecaster (`CLM-028`).
3. **Rule-Grounded & LLM Explanations (M2–M3):** M2 uses deterministic templates citing observed cues (`FR-010`); M3 optional Ollama (`CLM-029`) generates natural-language summaries strictly constrained to verified SQL/Python query outputs.

---

## 2. Deterministic Signal Processing (`MOD-03`, M1)

| Task | Inputs | Algorithm / Baseline | Alternative | License | Output Schema (`TechnicalObservation`) | Risks & Mitigations | Evaluation |
|---|---|---|---|---|---|---|---|
| **Silence / Dead-Air Detection** | Audio stream from `.mp4`/`.mov` | FFmpeg `silencedetect=n=-40dB:d=0.4` (`SRC-007`) | Librosa `effects.split` RMS thresholding (`SRC-022`) | LGPL/GPL (`SRC-007`) / ISC | `{obs_type: "pause", start_ms, end_ms, metric_value: duration_s, severity}` | Background fan noise on MacBook Air mic masks quiet pauses -> user-tunable `-35dB` to `-50dB` preset. | Fixture clip with known silent gaps (`+/- 150ms` `TST-INT-003`). |
| **Audio Loudness & Clipping** | Audio stream | FFmpeg `ebur128=peak=true` (`SRC-007`) for integrated LUFS, LRA, true peak | Librosa short-term RMS envelope | LGPL/GPL / ISC | `{obs_type: "loudness_integrated" \| "true_peak_clipping", metric_value: lufs_or_dbtp}` | Short clips `< 3s` give unstable integrated LUFS -> report short-term max alongside integrated LUFS. | Compare against reference EBU R128 test tone (`+/- 0.5 LU`). |
| **Black Frames** | Video stream | FFmpeg `blackdetect=d=0.15:pix_th=0.10` (`SRC-007`) | OpenCV per-frame mean luma `< 16` | LGPL/GPL / Apache 2.0 | `{obs_type: "black_frame", start_ms, end_ms, severity: "high"}` | Intentional dark fade-to-black intro flagged -> mark `info` if intentional fade-in flag set. | Fixture clip with synthetic `300ms` black gap (`TST-INT-003`). |
| **Scene Cuts & Pacing** | Video stream | FFmpeg `scdet=threshold=10` / `select=gt(scene,0.30)` (`SRC-007`) | OpenCV HSV histogram diff | LGPL/GPL / Apache 2.0 | `{obs_type: "scene_cut", start_ms, metric_value: score}` | Screen-recording terminal scrolls can trigger false cuts -> merge cuts within `300ms` cooldown. | Annotated 30s DaVinci test clip cut-list F1 (`>= 0.85` `[PROPOSED TARGET]`). |

---

## 3. Multilingual Speech Transcription (`MOD-04`, M2)

- **Languages:** English (`en`), Hindi (`hi`), and Hinglish (`hinglish` — intra-sentential Hindi-English code-switching) `[CLM-005]`.
- **Evidence & Known Limitation (`CLM-025`, `CLM-026`):** Radford et al. (ICML 2023, `SRC-008`) trained Whisper on 680k hours, but Interspeech 2025 (`SRC-011`), ICASSP 2025 (`SRC-013`), and LREC (`SRC-012`) show zero-shot Whisper degrades on intra-sentence Hindi-English code-switching and mixes Devanagari/Roman scripts inconsistently.
- **Primary Engine & Alternatives:**
  - **Primary Runtime:** `whisper.cpp` (`MIT`, `SRC-009`) compiled with Apple Silicon Metal / Core ML acceleration (`CLM-024`).
  - **Baseline / Default Model (8 GB RAM safe):** `whisper-small` (~2 GB RAM `CLM-024`).
  - **Accuracy Upgrade (16 GB RAM or benchmarked safe):** `large-v3-turbo` Q5 quantized (~4–6 GB RAM `CLM-024`) or `AI4Bharat IndicWhisper` (`SRC-010`) evaluated offline during M2 benchmarking (`CLM-026`).
  - **Fallback Engine:** `faster-whisper` (`MIT`, CTranslate2 CPU INT8) if `whisper.cpp` binary unavailable.
- **Language Routing:**
  - `en`: passes `language="en"`
  - `hi`: passes `language="hi"`
  - `hinglish`: runs `language="hi"` or `auto` with domain glossary prompt (`"Technical Hindi-English Hinglish tutorial: Python, API, Git, RAG, GATE, placement"`), flags `needs_human_review = true`, and records script (`latin` / `devanagari` / `mixed`) per segment so the creator fixes terms in the UI (`FR-009`).
- **Output Schema:** `{ language_mode, asr_engine, model_name, segments: [{ start_ms, end_ms, raw_asr_text, edited_text, detected_script, confidence }] }`.
- **Abstention & Fallback:** If mean speech log-prob / VAD speech ratio `< 0.15`, abstain from generating hook suggestions (`status = "no_speech_detected"`) rather than hallucinating phrases (`Whisper` repeat-loop risk on silent music tracks).
- **Evaluation:** Compute Word Error Rate (WER) and Character Error Rate (CER) on 10 manually verified creator clips (4 EN, 3 HI, 3 Hinglish) in M2 (`TST-ML-001`).

---

## 4. Hook Classification & Grounded Suggestions (`MOD-05`, M2)

- **Inputs:** First `0–3000ms` (extended to first clause `<= 5000ms` if cut mid-sentence) of `edited_text` (or `raw_asr_text` if unedited) + MOD-03 opening telemetry (`initial_silence_ms`, `opening_cuts_count`, `opening_lufs`).
- **M2 Deterministic Baseline (Zero LLM Dependency):**
  - Rule + lexical pattern classifier assigning `hook_label` (`direct_demo`, `bold_claim`, `question`, `problem_agitation`, `delayed_intro`) + acoustic defects (`initial_silence_ms > 400`).
  - Generates 2–3 structured rewrite templates populated from the transcript's core topic/claim and paired with concrete mechanism reasons (e.g., `"Removes 800ms initial silence; moves concrete result from t=8.5s to t=0.5s"`).
- **M3 Optional Enhancement:** Local Ollama (`Qwen2.5-7B-Instruct` or `Llama-3.1-8B` Q4_K_M, ~5–6 GB unified RAM `CLM-029`, Apache 2.0 / Llama license) rewrites phrasing in Hinglish/English constrained by JSON schema and verified against original project topic tokens.
- **Abstention Rule:** If transcript is empty or unverified with `confidence < 0.4`, restrict output to structural acoustic advice (`"Cut initial silence"`) and abstain from textual hook labeling (`hook_label = "unclassified_low_confidence"`).

---

## 5. Audience Comment Classification (M3, `MOD-11`)

- **Inputs:** Imported/manual comment text (`en`, `hi`, `hinglish`).
- **Baseline & Alternatives:**
  - **Baseline:** TF-IDF + Logistic Regression (`scikit-learn`, BSD-3) once `>= 100` labeled creator comments exist, OR zero-shot prompt via local Ollama (`MIT`, `SRC-018`) in M3.
- **Output Schema:** `{ comment_id, label: "question"|"objection"|"praise"|"request"|"abstain_low_confidence", confidence: 0..1, rationale }`.
- **Abstention Rule:** Any comment with max class probability `< 0.60` or ambiguous sarcasm/slang returns `abstain_low_confidence` (`FR-021`).

---

## 6. Semantic Retrieval & Grounded Assistant (M3, `MOD-11`)

- **Retrieval:** `all-MiniLM-L6-v2` (Apache 2.0, 384-dim, < 250 MB RAM) embeds verified transcript segments, hook analyses, and experiment outcomes into PostgreSQL `pgvector` (`PostgreSQL License`, `SRC-020`).
- **Strict Grounding & Hallucination Guard (`FR-022`, `BR-10`):**
  1. Assistant parses user query -> executes **deterministic SQL/Python analytics tools** (`get_kpis`, `get_cohort`, `search_experiments`).
  2. Ollama (`MIT`, `SRC-018`) receives ONLY the retrieved JSON tool results + record IDs and formats an explanation.
  3. **Post-Generation Numeric Verifier:** Regex extracts all numbers/percentages from Ollama's draft response and verifies every number matches a field in the tool JSON output (within rounding tolerance `+/- 0.1`). Any ungrounded number causes fallback to a deterministic structured summary card (`"LLM draft rejected: ungrounded number detected"`).
- **Local Compute Assumption (`CLM-029`, `NFR-012`):** Ollama and `whisper.cpp` never execute concurrently (enforced by worker single-ML lock) so combined RSS stays within 70% of 8–16 GB MacBook Air memory (`CLM-024`, `CLM-029`).

---

## 7. Gated Performance Forecasting (M4, `MOD-12`, Disabled by Default)

- **Owner Guardrail (`BRIEF-01`, `CLM-004`):** Forecasting is **strictly disabled (`ENABLE_FORECASTING=false`)** in M1–M3 and activates in M4 **only** when all release gate rules pass (`CLM-028`):
  1. **Minimum Data Volume (Provisional Gate):** `>= 30` distinct `content_group_id` projects with `>= 48h` active snapshots per target platform (`[PROPOSED HEURISTIC]`: engineering minimum for walk-forward folds, NOT a statistical sufficiency proof; subject to M4 empirical CV variance check).
  2. **Leakage Prevention (`SRC-016`, `SRC-017`):**
     - Features use **strictly pre-publish attributes** (`duration_ms`, `initial_silence_ms`, `scene_cut_rate`, `hook_label`, `topic_tag`, `logged_production_minutes`, trailing 5-post creator median **prior to `published_at`**). Post-publish metrics are forbidden as inputs.
     - Cross-posts (IG + YT) and edit iterations (`v1`, `v2`) share `content_group_id` and MUST reside in the same fold (`GroupTimeSeriesSplit` chronological walk-forward validation `CLM-028`).
  3. **Baseline & Release Gate:** Candidate models (**Baseline:** `scikit-learn` Ridge / trailing median; **Alternative:** `XGBoost` `Apache 2.0` quantile regression for prediction intervals) must beat the trailing historical median MAE by `>= 10%` across `>= 3` chronological test windows before UI exposure (`FR-024`).
