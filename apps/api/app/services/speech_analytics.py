"""Transparent, reproducible multilingual speech analytics (FR-009)."""

from __future__ import annotations

import re
from typing import Any

from app.db.models import TechnicalObservation, Transcript, TranscriptSegment
from app.services.transcription.script_detect import tokenize_multilingual_words

ENGLISH_HESITATION_FILLERS = {"um", "uh", "uhh", "umm", "er", "erm", "ah"}
ENGLISH_CONTEXT_FILLERS = {"like", "basically", "actually", "literally", "seriously"}
ENGLISH_PHRASE_FILLERS = ("you know", "i mean", "sort of", "kind of")

HINDI_HINGLISH_CONTEXT_FILLERS = {
    "matlab",
    "toh",
    "yaar",
    "na",
    "woh",
    "achha",
    "accha",
    "मतलब",
    "तो",
    "यार",
    "अच्छा",
    "वो",
}

DEFAULT_FILLER_LISTS: dict[str, Any] = {
    "english_hesitation": sorted(ENGLISH_HESITATION_FILLERS),
    "english_contextual": sorted(ENGLISH_CONTEXT_FILLERS),
    "english_phrases": list(ENGLISH_PHRASE_FILLERS),
    "hindi_hinglish_contextual": sorted(HINDI_HINGLISH_CONTEXT_FILLERS),
}

_MEANINGFUL_REPEAT_WORDS = {"very", "really", "so", "again", "much", "बहुत", "धीरे", "बार"}


def _merge_intervals(intervals: list[tuple[int, int]]) -> list[tuple[int, int]]:
    valid = sorted((max(0, s), max(s, e)) for s, e in intervals if e > s)
    if not valid:
        return []
    merged: list[tuple[int, int]] = [valid[0]]
    for s, e in valid[1:]:
        ls, le = merged[-1]
        if s <= le:
            merged[-1] = (ls, max(le, e))
        else:
            merged.append((s, e))
    return merged


def _intervals_duration_ms(intervals: list[tuple[int, int]]) -> int:
    return sum(max(0, e - s) for s, e in intervals)


def _overlap_duration_ms(a: list[tuple[int, int]], b: list[tuple[int, int]]) -> int:
    if not a or not b:
        return 0
    total = 0
    for s1, e1 in a:
        for s2, e2 in b:
            lo = max(s1, s2)
            hi = min(e1, e2)
            if hi > lo:
                total += hi - lo
    return total


def compute_speech_analytics(
    *,
    transcript: Transcript,
    segments: list[TranscriptSegment],
    video_duration_ms: int | None,
    observations: list[TechnicalObservation],
    custom_fillers: list[str] | None = None,
) -> dict[str, Any]:
    """Compute transparent multilingual speech metrics with explicit formulas & limitations."""
    ordered = sorted(segments, key=lambda s: (s.segment_index, s.start_ms))

    segment_tokens: list[tuple[TranscriptSegment, list[str]]] = []
    total_words = 0
    first_speech_seg: TranscriptSegment | None = None
    for seg in ordered:
        tokens = tokenize_multilingual_words(seg.edited_text)
        segment_tokens.append((seg, tokens))
        total_words += len(tokens)
        if tokens and first_speech_seg is None:
            first_speech_seg = seg

    # Pause intervals from FFmpeg silencedetect + inter-segment transcript gaps (merged safely)
    silence_intervals: list[tuple[int, int]] = []
    for obs in observations:
        if obs.obs_type == "pause" and obs.end_ms > obs.start_ms:
            silence_intervals.append((int(obs.start_ms), int(obs.end_ms)))
    merged_silence = _merge_intervals(silence_intervals)

    speech_raw_intervals = _merge_intervals(
        [
            (int(s.start_ms), int(s.end_ms))
            for s, toks in segment_tokens
            if toks and s.end_ms > s.start_ms
        ]
    )
    raw_speech_span_ms = _intervals_duration_ms(speech_raw_intervals)
    silence_inside_speech_ms = _overlap_duration_ms(speech_raw_intervals, merged_silence)
    active_speech_ms = max(0, raw_speech_span_ms - silence_inside_speech_ms)

    inter_segment_gaps: list[tuple[int, int]] = []
    spoken_segs = [(int(s.start_ms), int(s.end_ms)) for s, toks in segment_tokens if toks]
    for idx in range(len(spoken_segs) - 1):
        prev_end = spoken_segs[idx][1]
        next_start = spoken_segs[idx + 1][0]
        if next_start - prev_end >= 250:
            inter_segment_gaps.append((prev_end, next_start))
    merged_gaps = _merge_intervals(inter_segment_gaps)
    merged_all_pauses = _merge_intervals([*merged_silence, *merged_gaps])

    initial_silence_ms: int | None = None
    if merged_silence and merged_silence[0][0] <= 250:
        initial_silence_ms = merged_silence[0][1] - merged_silence[0][0]
    elif first_speech_seg is not None and first_speech_seg.start_ms > 0:
        initial_silence_ms = int(first_speech_seg.start_ms)

    # Rates (handle zero denominators honestly)
    overall_wpm: float | None = None
    if video_duration_ms and video_duration_ms > 0:
        overall_wpm = round(total_words / (video_duration_ms / 60_000.0), 1)

    active_wpm: float | None = None
    if active_speech_ms > 0 and total_words > 0:
        active_wpm = round(total_words / (active_speech_ms / 60_000.0), 1)

    # Contextual filler analysis (EN, HI, Hinglish + custom)
    custom_set = {w.strip().lower() for w in (custom_fillers or []) if w.strip()}
    filler_hits: dict[str, dict[str, Any]] = {}

    def _record_filler(
        term: str, category: str, needs_context: bool, seg: TranscriptSegment
    ) -> None:
        entry = filler_hits.setdefault(
            term,
            {
                "term": term,
                "count": 0,
                "category": category,
                "needs_context_review": needs_context,
                "note": (
                    "Pure hesitation marker."
                    if not needs_context
                    else (
                        "Contextual discourse/grammatical word; verify whether it is a filler "
                        "before cutting."
                    )
                ),
                "occurrences": [],
            },
        )
        entry["count"] += 1
        if len(entry["occurrences"]) < 20:
            entry["occurrences"].append(
                {
                    "segment_id": str(seg.id),
                    "segment_index": seg.segment_index,
                    "start_ms": seg.start_ms,
                    "snippet": seg.edited_text[:140],
                }
            )

    for seg, tokens in segment_tokens:
        lower_tokens = [t.lower() for t in tokens]
        for tok in lower_tokens:
            if tok in ENGLISH_HESITATION_FILLERS:
                _record_filler(tok, "hesitation", False, seg)
            elif tok in ENGLISH_CONTEXT_FILLERS:
                _record_filler(tok, "english_contextual", True, seg)
            elif tok in HINDI_HINGLISH_CONTEXT_FILLERS:
                _record_filler(tok, "hindi_hinglish_contextual", True, seg)
            elif tok in custom_set:
                _record_filler(tok, "custom", True, seg)

        norm_text = " ".join(lower_tokens)
        for phrase in ENGLISH_PHRASE_FILLERS:
            for _ in re.finditer(rf"(?<!\w){re.escape(phrase)}(?!\w)", norm_text):
                _record_filler(phrase, "phrase_contextual", True, seg)

    filler_items = sorted(filler_hits.values(), key=lambda x: (-x["count"], x["term"]))
    total_filler_occurrences = sum(item["count"] for item in filler_items)

    # Repetition detection (consecutive duplicate words/phrases, preserving emphasis)
    repetitions: list[dict[str, Any]] = []
    for seg, tokens in segment_tokens:
        lower = [t.lower() for t in tokens]
        i = 0
        while i < len(lower) - 1:
            w = lower[i]
            if w == lower[i + 1] and len(w) >= 2:
                meaningful = w in _MEANINGFUL_REPEAT_WORDS
                repetitions.append(
                    {
                        "phrase": f"{w} {w}",
                        "kind": "immediate_word_repeat",
                        "likely_meaningful_emphasis": meaningful,
                        "segment_id": str(seg.id),
                        "segment_index": seg.segment_index,
                        "start_ms": seg.start_ms,
                        "note": (
                            "Possible intentional rhetorical emphasis; keep if deliberate."
                            if meaningful
                            else "Consecutive duplicate word detected in transcript."
                        ),
                    }
                )
                i += 2
                continue
            # Check bigram repeat: a b a b
            if i + 3 < len(lower) and lower[i : i + 2] == lower[i + 2 : i + 4]:
                phrase = f"{lower[i]} {lower[i + 1]}"
                repetitions.append(
                    {
                        "phrase": phrase,
                        "kind": "immediate_bigram_repeat",
                        "likely_meaningful_emphasis": False,
                        "segment_id": str(seg.id),
                        "segment_index": seg.segment_index,
                        "start_ms": seg.start_ms,
                        "note": (
                            "Repeated two-word phrase; check for false start or deliberate "
                            "emphasis."
                        ),
                    }
                )
                i += 4
                continue
            i += 1

    longest_pause_ms = max((e - s for s, e in merged_all_pauses), default=0)
    merged_pause_ms = _intervals_duration_ms(merged_all_pauses)

    metrics = {
        "word_count": {
            "label": "Word Count",
            "value": total_words,
            "unit": "words",
            "available": True,
            "formula": "Count of multilingual word tokens across edited transcript segments",
            "inputs": {"segment_count": len(ordered)},
            "limitations": (
                "Tokenizes contiguous Devanagari (U+0900-U+097F) and Latin alphanumeric words; "
                "hyphenated compounds count as 1 token."
            ),
        },
        "overall_wpm": {
            "label": "Overall Speaking Rate",
            "value": overall_wpm,
            "unit": "WPM",
            "available": overall_wpm is not None,
            "formula": "Word count / (Video duration ms / 60,000)",
            "inputs": {"word_count": total_words, "video_duration_ms": video_duration_ms},
            "limitations": (
                "Video duration is missing or zero."
                if overall_wpm is None
                else (
                    "Includes silent intros, B-roll pauses, and non-speech gaps across total "
                    "edit duration."
                )
            ),
        },
        "active_wpm": {
            "label": "Active Speech Rate",
            "value": active_wpm,
            "unit": "WPM",
            "available": active_wpm is not None,
            "formula": (
                "Word count / (Active speech ms / 60,000), where Active speech ms = "
                "union(transcript spoken segments) - overlap(FFmpeg silencedetect intervals)"
            ),
            "inputs": {
                "word_count": total_words,
                "raw_segment_span_ms": raw_speech_span_ms,
                "overlap_silence_subtracted_ms": silence_inside_speech_ms,
                "active_speech_ms": active_speech_ms,
            },
            "limitations": (
                "No measurable active speech segments detected."
                if active_wpm is None
                else (
                    "Derived from whisper.cpp segment bounds minus FFmpeg silence intervals; "
                    "assumes speech spans exist only where transcript segments exist "
                    "(not every non-silent interval contains speech)."
                )
            ),
        },
        "first_speech": {
            "label": "First Speech Timestamp",
            "value": int(first_speech_seg.start_ms) if first_speech_seg else None,
            "unit": "ms",
            "available": first_speech_seg is not None,
            "timestamp_ms": int(first_speech_seg.start_ms) if first_speech_seg else None,
            "segment_id": str(first_speech_seg.id) if first_speech_seg else None,
            "text": first_speech_seg.edited_text[:120] if first_speech_seg else None,
            "formula": (
                "Minimum segment.start_ms among transcript segments containing >= 1 word token"
            ),
            "inputs": {"segment_count": len(ordered)},
            "limitations": (
                "whisper.cpp outputs segment-level bounds without word timestamps, so exact "
                "onset inside segment 0 has segment-grain uncertainty."
            ),
        },
        "filler_summary": {
            "label": "Filler Word Review",
            "value": total_filler_occurrences,
            "unit": "occurrences",
            "available": True,
            "items": filler_items,
            "configured_lists": {**DEFAULT_FILLER_LISTS, "custom": sorted(custom_set)},
            "formula": (
                "Case-insensitive whole-token & bigram match against EN/HI/Hinglish filler lists"
            ),
            "inputs": {"word_count": total_words},
            "limitations": (
                "Words such as 'like', 'actually', 'toh', and 'matlab' frequently carry valid "
                "grammatical meaning and must be reviewed in context."
            ),
        },
        "repetition_summary": {
            "label": "Repeated Words & Phrases",
            "value": len(repetitions),
            "unit": "matches",
            "available": True,
            "items": repetitions,
            "formula": (
                "Consecutive duplicate unigrams or immediately repeated bigrams within a segment"
            ),
            "inputs": {"segment_count": len(ordered)},
            "limitations": (
                "Emphasis repetitions (e.g., 'very very') are preserved for human judgement "
                "and flagged as likely intentional emphasis."
            ),
        },
        "pause_summary": {
            "label": "Pause & Silence Breakdown",
            "value": merged_pause_ms,
            "unit": "ms",
            "available": True,
            "pause_count": len(merged_all_pauses),
            "technical_silence_ms": _intervals_duration_ms(merged_silence),
            "inter_segment_gap_ms": _intervals_duration_ms(merged_gaps),
            "merged_non_overlapping_pause_ms": merged_pause_ms,
            "longest_pause_ms": longest_pause_ms,
            "initial_silence_ms": initial_silence_ms,
            "formula": (
                "Union duration of FFmpeg silencedetect pauses and >=250ms inter-segment gaps"
            ),
            "inputs": {
                "silence_observation_count": len(merged_silence),
                "inter_segment_gap_count": len(merged_gaps),
            },
            "limitations": (
                "Overlapping intervals between FFmpeg silencedetect and transcript segment gaps "
                "are merged via interval union to prevent double-counting. "
                + (
                    "No technical analysis silence observations found; using transcript "
                    "inter-segment gaps >=250ms only."
                    if not merged_silence
                    else ""
                )
            ).strip(),
        },
    }
    return {
        "transcript_id": str(transcript.id),
        "transcript_revision": transcript.current_revision,
        "metrics": metrics,
    }
