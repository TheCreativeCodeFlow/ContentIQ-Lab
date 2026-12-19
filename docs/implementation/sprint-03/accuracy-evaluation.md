# Accuracy & Hook Evaluation (`TSK-009`, `TSK-010`)

**Script:** [`scripts/evaluate_sprint3_accuracy.py`](../../../scripts/evaluate_sprint3_accuracy.py)  
**Evidence:** [`EVD-005-accuracy-and-hook-evaluation.json`](../../evidence/checks/sprint-03/EVD-005-accuracy-and-hook-evaluation.json)

---

## 1. Speech Recognition Evaluation (`whisper.cpp` `v1.7.6`, `ggml-small.bin`, Metal GPU)

**Dataset Source & Limitations:** Offline synthetic TTS (`Samantha en_US`, `Daniel en_GB`, `Rishi en_IN`, `Lekha hi_IN`) mixed via FFmpeg (zero redistributed user audio). Clean studio TTS lacks ambient echo, fast code-switching cadence, and natural disfluencies; **real-world creator audio will have higher WER than synthetic TTS.**

| Case | Mode | Detected | WER | CER | Notes |
|---|---|---|---|---|---|
| `EVAL-EN-01` | `en` | `en` | **0.0000** | **0.0000** | Exact 16-word EN match |
| `EVAL-EN-SIL-PAD` (`1.5s` initial silence) | `en` | `en` | 0.3333 | 0.1250 | Digit normalization (`"Three"` -> `"3"`); `whisper-cli` segment 0 snapped start to `0ms` (`1500ms` onset diff vs FFmpeg `silencedetect` exact `1500ms`) |
| `EVAL-HI-01` | `hi` | `hi` | 0.3846 | 0.1304 | Devanagari vowel matra minor substitutions on TTS Hindi |
| `EVAL-HINGLISH-AUTO` | `auto` | `hi` | 0.7273 | 0.7391 | Auto locked to `hi` and transliterated Latin tech words to Devanagari |
| `EVAL-HINGLISH-EN` (+ prompt) | `en` | `en` | 0.4545 | 0.2899 | Kept Romanized Hindi + exact Latin `PostgreSQL`, `FFmpeg`, `pipeline` |

## 2. Opening Hook Classification (`10` Labelled Examples)

- **Hit Rate / Recall:** `10 / 10` (`1.0000`, `0` false negatives).
- **Precision (exact single-label strict count):** `0.7692` (`3` secondary multi-label matches on compound openings such as `HK-01` `"Why did our PostgreSQL worker fail?"` triggering both `question` and `problem`).
