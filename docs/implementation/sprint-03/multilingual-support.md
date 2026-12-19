# Multilingual Support & Hinglish Handling (`TSK-009`)

**Implementation:** [`apps/api/app/services/transcription/script_detect.py`](../../../apps/api/app/services/transcription/script_detect.py)

---

## 1. Engine Support & Honest Boundaries

- `whisper.cpp` supports native `-l auto`, `-l en`, and `-l hi`; it does **not** have a native dedicated `hinglish` language parameter. ContentIQ Lab exposes only `auto`, `en`, and `hi` in both API contracts (`docs/openapi.yaml`) and UI selectors, avoiding misrepresenting Hinglish as a native Whisper mode.
- **Unicode & Devanagari Preservation:** All subprocess JSON outputs drop `-ojf` (avoiding partial UTF-8 BPE splits), read bytes as UTF-8 (`errors="replace"`), and preserve Devanagari (`U+0900–U+097F`) and Latin scripts intact without silent translation.
- **Code-Mixed Behaviour (`EVD-005`):** With `auto`, Hindi-initial Hinglish audio triggers Hindi decoding (`WER = 0.7273` due to phonetic Devanagari transliteration of Latin tech words); with `en` + domain prompt (`--prompt`), Whisper retains Romanized Hindi and exact Latin technical terms (`PostgreSQL`, `FFmpeg`).
- **Human Review Signals:** All non-silent transcripts default `needs_human_review = true` and `review_status = 'needs_review'`; raw Whisper scores are never displayed as calibrated accuracy percentages.
