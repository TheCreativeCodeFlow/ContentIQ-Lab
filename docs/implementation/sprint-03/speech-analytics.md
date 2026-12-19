# Reproducible Speech Analytics (`FR-009`)

**Implementation:** [`apps/api/app/services/speech_analytics.py`](../../../apps/api/app/services/speech_analytics.py)

---

## 1. Formulas, Units & Safeguards

1. **Word Count:** Contiguous Devanagari (`[\u0900-\u097F]+`) and Latin alphanumeric word tokens across `edited_text` segments.
2. **Overall WPM:** `word_count / (video_duration_ms / 60_000)` (`available: false` when duration missing/zero).
3. **Active Speech Rate (Active WPM):** `word_count / (active_speech_ms / 60_000)`, where `active_speech_ms = union(spoken_segment_spans) - overlap(FFmpeg_silencedetect_intervals)`. Non-silent intervals outside transcript segments are never assumed to contain speech.
4. **First Speech Timestamp:** Earliest segment `start_ms` containing `>= 1` word token, explicitly noting segment-grain uncertainty.
5. **Contextual Fillers (`EN / HI / Hinglish` + Custom):** Separates pure hesitations (`um`, `uh`, `umm`, `er`) from context-dependent discourse/grammatical words (`like`, `basically`, `actually`, `matlab`, `toh`, `yaar`) flagged `needs_context_review = true`.
6. **Repetitions:** Detects consecutive unigram/bigram repeats while flagging rhetorical emphasis words (`very very`, `बहुत`) as `likely_meaningful_emphasis = true`.
7. **Non-Overlapping Pauses:** Interval union of FFmpeg `silencedetect` pauses and `>= 250ms` inter-segment gaps prevents double-counting.
