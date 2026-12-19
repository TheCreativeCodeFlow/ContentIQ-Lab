# Sprint 3 Evidence Reconciliation (`EVD-004`, `EVD-005`)

**Evidence JSON:** [`EVD-001-sprint3-reconciliation.json`](../../evidence/checks/sprint-04/EVD-001-sprint3-reconciliation.json)  
**Reconciliation Script:** [`scripts/reconcile_sprint3_evidence.py`](../../../scripts/reconcile_sprint3_evidence.py)  
**Audited Sources:** [`EVD-004-whisper-benchmarks.json`](../../evidence/checks/sprint-03/EVD-004-whisper-benchmarks.json), [`EVD-005-accuracy-and-hook-evaluation.json`](../../evidence/checks/sprint-03/EVD-005-accuracy-and-hook-evaluation.json), [`benchmark_whisper_models.py`](../../../scripts/benchmark_whisper_models.py), [`evaluate_sprint3_accuracy.py`](../../../scripts/evaluate_sprint3_accuracy.py)

---

## 1. Reconciliation of `0.0` English WER (`EVD-004`) vs `0.3333` English WER (`EVD-005`)

1. **`EVD-004` (`small` model, 5 English runs):**
   - `SP-EN` (`en`, 16 ref / 16 hyp tokens): raw `0` word edits, normalized `0` word edits (`0.0000` WER, `0.0000` CER).
   - `SP-BGM` (`en`, 16 ref / 16 hyp tokens): raw `0`, normalized `0` (`0.0000` WER).
   - `SP-QUIET` (`en`, 8 ref / 8 hyp tokens): raw `0`, normalized `0` (`0.0000` WER).
   - `SP-FAST` (`en`, 18 ref / 18 hyp tokens): raw `0`, normalized `0` (`0.0000` WER).
   - `SP-MULTISPEAKER` (`en`, 13 ref / 13 hyp tokens): `Samantha` spoke `"Three things slowed down my video exports."` then `Daniel` spoke `"First, unindexed logs. Second, bloated caches."` -> `0` raw & normalized edits (`0.0000` WER).
2. **`EVD-005` `EVAL-EN-SIL-PAD` (`small` model, forced `en`, detected `en`):**
   - Stimulus differed materially from `SP-MULTISPEAKER`: a `1.5s` `anullsrc` lead-in followed by **`Daniel` alone** speaking `"Three things slowed down my exports. First, unindexed logs."` (9 normalized words).
   - Output hypothesis: `"3 things slowed down my exports, first, an indexed logs."` (10 normalized words).
   - **Exact Edit Breakdown:**
     - **Raw (case/punctuation sensitive):** `5` word edits / `9` tokens (`WER = 0.5556`), `9` char edits (`CER = 0.1525`).
     - **Normalized (lowercased, punctuation removed):** `3` word edits / `9` tokens (`WER = 0.3333`, `7` char edits `CER = 0.1250`): numeral formatting `"Three"` -> `"3"` (`1` substitution) + compound word split `"unindexed"` -> `"an indexed"` (`1` substitution + `1` insertion). Both `benchmark_whisper_models.py` (`norm_bench`) and `evaluate_sprint3_accuracy.py` (`norm_eval`) agree on `0.3333`.
3. **Forced vs Detected Language & Glossary Check:**
   - `EVAL-HI-01` (`forced=hi, detected=hi`): Raw `6/13` edits (`WER 0.4615`), `norm_eval` `5/13` (`0.3846`, strips `।`), `norm_bench` `6/13` (`0.4615`, retains `।`).
   - `EVAL-HINGLISH-AUTO` (`forced=auto, detected=hi`): Prompt `"Technical Hinglish tutorial: PostgreSQL, FFmpeg, ContentIQ Lab"` contained `"PostgreSQL"` and `"FFmpeg"`, omitted `"worker"`, `"pipeline"`, `"actually"`, `"works"`. Because `-l auto` selected `hi`, `whisper.cpp` transliterated all English nouns into Devanagari (`0` Latin terms recovered, raw & normalized `8/11` word edits = `0.7273`).
   - `EVAL-HINGLISH-EN` (`forced=en, detected=en`): Prompt included `"aaj hum dekhenge PostgreSQL worker FFmpeg pipeline"`, recovering all 6 English tokens verbatim while outputting Romanized Hindi (`5/11` normalized word edits = `0.4545` against Devanagari reference).

---

## 2. Hook Rule Evaluator Reconciliation (`10` Cases)

- **Scoring Convention Used:** Each of the 10 synthetic cases in `EVD-005` carried **one** reference label (`expected`), **not** full multi-label ground truth. Hit rate measured `expected in predicted_set` (`10 / 10` = `1.0` any-label recall; `0` false negatives; `7 / 10` exact single-label matches).
- **Confusion / Extra-Label Breakdown (`3` extras -> `0.7692` single-label precision against single-expected convention):**
  1. `HK-01` (`"Why did our PostgreSQL worker fail?"`, expected `question`): predicted `['problem', 'question']` (legitimate dual cue `"Why ...?"` + `"fail"`).
  2. `HK-08` (`"Last week a crashed job locked..."`, expected `story_opening`): predicted `['problem', 'story_opening']`; because `_classify_opening_text` evaluates `problem` before `story_opening`, primary `hook_label` was `problem`.
  3. `HK-10` (`"आज हम देखेंगे कि लोकल मॉडल कैसे चलता है।"`, expected `educational_introduction`): predicted `['educational_introduction', 'story_opening']` — **genuine false positive** caused by Python regex `\bकल\b` matching `"कल"` inside `"लोकल"` (`"local"`) after Devanagari vowel matra `ो`! Kept original predicted labels untouched in evidence (`EVD-005`/`EVD-001`) without relabeling.

---

## 3. Consented Human Evaluation Protocol (Pending)

- **Status:** `PENDING_NO_USER_CLIPS_SUPPLIED`. No human-recorded creator speech was supplied; general accuracy cannot be extrapolated from macOS TTS fixtures, and default model selection (`small`) is kept unchanged.
- **Standard Local Procedure (When Creator Clips Become Available):** Collect explicit creator consent -> store audio exclusively inside gitignored `data/` -> author verbatim independent EN/HI/Hinglish (Devanagari + Romanized dual-reference) text files with timestamps -> run local `whisper.cpp` benchmark under `-l auto`, `-l en`, `-l hi` -> report raw/normalized WER, transliteration-adjusted WER, and boundary error separately without uploading audio or committing personal text to Git.
