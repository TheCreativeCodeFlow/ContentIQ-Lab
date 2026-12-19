"""Explainable deterministic opening hook diagnostics over 3s / 5s / 10s windows (FR-010)."""

from __future__ import annotations

import re
from typing import Any

from app.db.models import TechnicalObservation, Transcript, TranscriptSegment
from app.services.transcription.script_detect import tokenize_multilingual_words

SUPPORTED_HOOK_CATEGORIES = (
    "question",
    "problem",
    "result",
    "curiosity",
    "challenge",
    "educational_introduction",
    "personal_introduction",
    "story_opening",
    "unclassified",
)

# Word chars + Devanagari letters/matras (excluding danda punctuation U+0964/U+0965)
_DEV_WORD_CLASS = r"\w\u0900-\u0963\u0966-\u096F\u0971-\u097F"
_WB_L = rf"(?<![{_DEV_WORD_CLASS}])"
_WB_R = rf"(?![{_DEV_WORD_CLASS}])"

_QUESTION_START_RE = re.compile(
    rf"^(who|what|when|where|why|how|did|do|does|are|is|can|could|have|would|will|"
    rf"kya|kyon|kyu|kaise|kaun|kab|क्या|क्यों|कैसे|कौन|कब){_WB_R}",
    re.IGNORECASE,
)
_PROBLEM_RE = re.compile(
    rf"{_WB_L}(mistake|mistakes|problem|problems|slow|wrong|fail|failing|failed|broken|issue|"
    rf"struggling|waste|wasting|error|bug|lock|locked|stuck|problematic|galat|dikkat|pareshan|"
    rf"गलती|समस्या|परेशान|दिक्कत){_WB_R}",
    re.IGNORECASE,
)
_RESULT_RE = re.compile(
    rf"({_WB_L}\d+(?:\.\d+)?\s*(?:%|x|times|ms|sec|seconds|minutes|hours|days|k|m|lakh|crore){_WB_R}|"
    rf"{_WB_L}(?:built|shipped|reduced|increased|doubled|saved|achieved|tested|benchmarked|"
    rf"works|without\s+[\w\u0900-\u097F]+|zero\s+[\w\u0900-\u097F]+|"
    rf"result|outcome|बनाया|कम किया|टेस्ट कर रहे){_WB_R})",
    re.IGNORECASE,
)
_CURIOSITY_RE = re.compile(
    rf"{_WB_L}(secret|secrets|nobody\s+tells|most\s+people|hidden|actually|truth|surprising|"
    rf"wait\s+until|what\s+happens|watch\s+what|reason\s+why|पता है|सच|राज़){_WB_R}",
    re.IGNORECASE,
)
_CHALLENGE_RE = re.compile(
    rf"{_WB_L}(stop|never|don't|do\s+not|quit|avoid|challenge|bet\s+you|try\s+this|"
    rf"if\s+you're|रुको|मत करो|बंद करो|चैलेंज){_WB_R}",
    re.IGNORECASE,
)
_EDU_INTRO_RE = re.compile(
    rf"{_WB_L}(today\s+we|today\s+i|in\s+this\s+video|how\s+to|tutorial|guide|step\s+by\s+step|"
    rf"let's\s+learn|we\s+are\s+going\s+to|आज\s+हम|इस\s+वीडियो\s+में|सीखेंगे|देखेंगे){_WB_R}",
    re.IGNORECASE,
)
_PERSONAL_INTRO_RE = re.compile(
    rf"{_WB_L}(my\s+name\s+is|i'm\s+[a-z]+|i\s+am\s+[a-z]+|hey\s+i'm|welcome\s+back\s+to\s+my|"
    rf"मेरा\s+नाम|मैं\s+हूँ){_WB_R}",
    re.IGNORECASE,
)
_STORY_OPENING_RE = re.compile(
    rf"{_WB_L}(yesterday|last\s+week|last\s+month|this\s+morning|one\s+day|when\s+i|"
    rf"a\s+few\s+days\s+ago|happened\s+to\s+me|कल|एक\s+बार|पिछले\s+हफ्ते){_WB_R}",
    re.IGNORECASE,
)
_GREETING_PREFIX_RE = re.compile(
    rf"^(hey|hi|hello|what's\s+up|good\s+morning|welcome(?:\s+back)?|"
    rf"namaste|hello\s+guys|hi\s+everyone|hey\s+friends|नमस्ते(?:\s+दोस्तों)?){_WB_R}"
    r"[^.?!।]{0,45}[,.!?।]?\s*",
    re.IGNORECASE,
)
_NUMERICAL_RE = re.compile(
    rf"(?:{_WB_L}\d+(?:\.\d+)?{_WB_R}|{_WB_L}(?:three|five|ten){_WB_R})",
    re.IGNORECASE,
)


def _window_segments(
    segments: list[TranscriptSegment], window_end_ms: int
) -> tuple[list[TranscriptSegment], bool]:
    matching: list[TranscriptSegment] = []
    crosses_boundary = False
    for seg in segments:
        if seg.start_ms < window_end_ms and seg.end_ms > 0:
            matching.append(seg)
            if seg.end_ms > window_end_ms:
                crosses_boundary = True
    return matching, crosses_boundary


def _classify_opening_text(text: str) -> tuple[list[str], list[dict[str, str]]]:
    cleaned = text.strip()
    if not cleaned:
        return ["unclassified"], [
            {
                "category": "unclassified",
                "rule": "empty_opening_text",
                "detail": "No spoken words were detected within the opening window.",
            }
        ]

    matched: list[str] = []
    rules: list[dict[str, str]] = []

    if "?" in cleaned or _QUESTION_START_RE.search(cleaned):
        matched.append("question")
        rules.append(
            {
                "category": "question",
                "rule": "question_mark_or_interrogative_lead",
                "detail": "Opening contains a question mark or interrogative starter.",
            }
        )
    if _PROBLEM_RE.search(cleaned):
        matched.append("problem")
        rules.append(
            {
                "category": "problem",
                "rule": "problem_keyword_match",
                "detail": "Opening names a friction point, error, or problem term.",
            }
        )
    if _RESULT_RE.search(cleaned):
        matched.append("result")
        rules.append(
            {
                "category": "result",
                "rule": "result_or_outcome_cue",
                "detail": "Opening references a concrete action outcome, metric, or deliverable.",
            }
        )
    if _CURIOSITY_RE.search(cleaned):
        matched.append("curiosity")
        rules.append(
            {
                "category": "curiosity",
                "rule": "curiosity_gap_phrase",
                "detail": "Opening contains an information-gap or reveal cue.",
            }
        )
    if _CHALLENGE_RE.search(cleaned):
        matched.append("challenge")
        rules.append(
            {
                "category": "challenge",
                "rule": "imperative_or_challenge_cue",
                "detail": "Opening uses a direct imperative or contrarian warning.",
            }
        )
    if _EDU_INTRO_RE.search(cleaned):
        matched.append("educational_introduction")
        rules.append(
            {
                "category": "educational_introduction",
                "rule": "educational_framing_phrase",
                "detail": "Opening frames what the viewer will learn or see tested.",
            }
        )
    if _PERSONAL_INTRO_RE.search(cleaned):
        matched.append("personal_introduction")
        rules.append(
            {
                "category": "personal_introduction",
                "rule": "speaker_self_introduction",
                "detail": "Opening introduces the speaker personally.",
            }
        )
    if _STORY_OPENING_RE.search(cleaned):
        matched.append("story_opening")
        rules.append(
            {
                "category": "story_opening",
                "rule": "temporal_narrative_starter",
                "detail": "Opening opens with a narrative time marker.",
            }
        )

    if not matched:
        matched.append("unclassified")
        rules.append(
            {
                "category": "unclassified",
                "rule": "no_explicit_hook_rule_matched",
                "detail": (
                    "Opening text did not match any explicit deterministic hook rule; "
                    "avoided guessing semantic intent."
                ),
            }
        )
    return matched, rules


def analyze_opening_hook(
    *,
    transcript: Transcript | None,
    segments: list[TranscriptSegment],
    observations: list[TechnicalObservation],
) -> dict[str, Any]:
    """Produce deterministic, evidence-backed 3s/5s/10s opening diagnostics."""
    ordered = sorted(segments, key=lambda s: (s.segment_index, s.start_ms))

    # Technical measurements in opening windows
    pause_obs = sorted(
        [o for o in observations if o.obs_type == "pause"],
        key=lambda o: o.start_ms,
    )
    scene_cuts = [o for o in observations if o.obs_type == "scene_cut"]

    initial_silence_ms: int | None = None
    if pause_obs and pause_obs[0].start_ms <= 250:
        initial_silence_ms = int(pause_obs[0].end_ms - pause_obs[0].start_ms)
    elif ordered and ordered[0].start_ms > 0:
        initial_silence_ms = int(ordered[0].start_ms)

    cuts_3s = sum(1 for o in scene_cuts if 0 <= o.start_ms <= 3000)
    cuts_5s = sum(1 for o in scene_cuts if 0 <= o.start_ms <= 5000)
    cuts_10s = sum(1 for o in scene_cuts if 0 <= o.start_ms <= 10000)

    first_speech_seg = next(
        (s for s in ordered if tokenize_multilingual_words(s.edited_text)), None
    )
    first_speech_ms = int(first_speech_seg.start_ms) if first_speech_seg else None

    windows_summary: dict[str, Any] = {}
    for w_sec, w_ms, w_cuts in ((3, 3000, cuts_3s), (5, 5000, cuts_5s), (10, 10000, cuts_10s)):
        w_segs, crosses = _window_segments(ordered, w_ms)
        w_text = " ".join(s.edited_text.strip() for s in w_segs if s.edited_text.strip()).strip()
        cats, cat_rules = _classify_opening_text(w_text)
        windows_summary[f"{w_sec}s"] = {
            "window_start_ms": 0,
            "window_end_ms": w_ms,
            "segment_ids": [str(s.id) for s in w_segs],
            "segment_indices": [s.segment_index for s in w_segs],
            "text": w_text,
            "word_count": len(tokenize_multilingual_words(w_text)),
            "categories": cats,
            "rules": cat_rules,
            "crosses_boundary": crosses,
            "timing_uncertainty_note": (
                f"Timing uncertainty: segment #{w_segs[-1].segment_index} starts before "
                f"{w_sec}.0s and ends at {w_segs[-1].end_ms / 1000.0:.2f}s without word-level "
                f"timestamps; not all words in this quote are verified inside 0-{w_sec}s."
                if crosses and w_segs
                else None
            ),
            "scene_cuts_count": w_cuts,
        }

    win3 = windows_summary["3s"]
    win5 = windows_summary["5s"]
    win10 = windows_summary["10s"]

    opening_text_3s = win3["text"] or None
    opening_text_5s = win5["text"] or None
    primary_cats = win3["categories"] if win3["text"] else win5["categories"]
    primary_label = primary_cats[0] if primary_cats else "unclassified"
    has_timing_uncertainty = bool(win3["crosses_boundary"])

    # Additional opening patterns over first 10s
    greeting_match = _GREETING_PREFIX_RE.match(win10["text"]) if win10["text"] else None
    has_greeting_prefix = bool(greeting_match)
    greeting_phrase = greeting_match.group(0).strip() if greeting_match else None
    has_numerical_opening = bool(_NUMERICAL_RE.search(win5["text"])) if win5["text"] else False

    repeated_opening_phrase: str | None = None
    tokens_10s = [t.lower() for t in tokenize_multilingual_words(win10["text"])]
    for i in range(len(tokens_10s) - 3):
        if tokens_10s[i : i + 2] == tokens_10s[i + 2 : i + 4]:
            repeated_opening_phrase = f"{tokens_10s[i]} {tokens_10s[i + 1]}"
            break

    # Build grounded rationale and evidence-linked recommendations
    rationale_parts: list[str] = []
    if transcript is None or not ordered:
        rationale_parts.append(
            "No transcript segments are available yet; hook classification abstained "
            "as 'unclassified' using technical measurements only."
        )
    else:
        rationale_parts.append(
            f"Primary 0-3s pattern: {', '.join(primary_cats)} "
            f"(from transcript revision {transcript.current_revision})."
        )
        if has_timing_uncertainty:
            rationale_parts.append(win3["timing_uncertainty_note"])
    if initial_silence_ms is not None and initial_silence_ms > 0:
        rationale_parts.append(
            "Initial non-speech/silence interval detected for "
            f"{initial_silence_ms / 1000.0:.2f}s at the start."
        )
    if has_greeting_prefix and greeting_phrase:
        rationale_parts.append(
            f"Opening begins with a greeting phrase ('{greeting_phrase}') "
            "before the main topic is introduced."
        )

    suggestions: list[dict[str, Any]] = []

    def _add_suggestion(
        *,
        observed_behaviour: str,
        timestamp_ms: int,
        supporting_text: str | None,
        supporting_segment_ids: list[str],
        rule_used: str,
        suggested_hook_text: str,
        mechanism_reason: str,
        evidence_limitation: str,
    ) -> None:
        suggestions.append(
            {
                "rank_order": len(suggestions) + 1,
                "suggested_hook_text": suggested_hook_text,
                "mechanism_reason": mechanism_reason,
                "evidence_refs": {
                    "observed_behaviour": observed_behaviour,
                    "timestamp_ms": timestamp_ms,
                    "supporting_text": supporting_text,
                    "supporting_segment_ids": supporting_segment_ids,
                    "rule_used": rule_used,
                    "evidence_limitation": evidence_limitation,
                },
            }
        )

    if transcript is None or not ordered:
        _add_suggestion(
            observed_behaviour="No speech transcript exists for this edit version yet.",
            timestamp_ms=0,
            supporting_text=None,
            supporting_segment_ids=[],
            rule_used="missing_transcript_abstention",
            suggested_hook_text=(
                "[Generate a transcript first, or edit your opening script directly here]"
            ),
            mechanism_reason=(
                "Generate and review a local transcript so opening speech diagnostics "
                "can cite actual timestamps and phrases."
            ),
            evidence_limitation=(
                "Without transcript text, technical silence and scene-cut counts alone "
                "cannot evaluate spoken clarity."
            ),
        )

    if initial_silence_ms is not None and initial_silence_ms >= 500:
        _add_suggestion(
            observed_behaviour=(
                f"Initial pause/silence measures {initial_silence_ms} ms "
                f"({initial_silence_ms / 1000.0:.2f}s) before spoken audio starts."
            ),
            timestamp_ms=0,
            supporting_text=first_speech_seg.edited_text[:140] if first_speech_seg else None,
            supporting_segment_ids=[str(first_speech_seg.id)] if first_speech_seg else [],
            rule_used="initial_silence_ge_500ms",
            suggested_hook_text=(
                first_speech_seg.edited_text.strip()
                if first_speech_seg
                else "[Trim opening silence before your first spoken line]"
            ),
            mechanism_reason=(
                "Consider trimming dead air before the first spoken word unless the "
                "opening visual intentionally holds tension."
            ),
            evidence_limitation=(
                "Measured from FFmpeg silence/segment bounds; does not evaluate "
                "silent visual action."
            ),
        )

    if has_greeting_prefix and greeting_phrase and win10["text"]:
        stripped_core = win10["text"][len(greeting_phrase) :].lstrip(" ,.!?-")
        core_preview = (
            stripped_core[:140]
            if stripped_core
            else "[State the core subject or problem immediately]"
        )
        _add_suggestion(
            observed_behaviour=(
                f"Opening contains a greeting ('{greeting_phrase}') "
                "before introducing the main subject."
            ),
            timestamp_ms=first_speech_ms or 0,
            supporting_text=win10["text"][:180],
            supporting_segment_ids=win10["segment_ids"][:2],
            rule_used="greeting_before_subject",
            suggested_hook_text=core_preview,
            mechanism_reason=(
                "Consider testing a variant that leads directly with your main "
                "subject/outcome and omits the warm-up greeting."
            ),
            evidence_limitation=(
                "Heuristic text pattern match; greetings can still work for returning "
                "subscribers depending on audience context."
            ),
        )

    if has_timing_uncertainty and win3["segment_ids"]:
        _add_suggestion(
            observed_behaviour=(
                "Opening transcript segment crosses the 3.00s boundary without "
                "word-level timestamps."
            ),
            timestamp_ms=0,
            supporting_text=win3["text"][:180],
            supporting_segment_ids=win3["segment_ids"],
            rule_used="boundary_crossing_uncertainty",
            suggested_hook_text=f"[Verify 0-3s cutoff] {win3['text'][:140]}",
            mechanism_reason=(
                "Play the 0:00-0:03 clip directly to confirm which exact phrase "
                "finishes before the 3-second mark."
            ),
            evidence_limitation=(
                "whisper.cpp is running in segment-only timestamp mode to preserve "
                "multilingual UTF-8 integrity."
            ),
        )

    if primary_label == "unclassified" and transcript is not None and ordered:
        _add_suggestion(
            observed_behaviour=(
                "Opening words in 0-3s did not match an explicit question, problem, "
                "result, curiosity, or challenge pattern."
            ),
            timestamp_ms=first_speech_ms or 0,
            supporting_text=(opening_text_3s or opening_text_5s or "")[:180] or None,
            supporting_segment_ids=win3["segment_ids"] or win5["segment_ids"],
            rule_used="unclassified_opening",
            suggested_hook_text=(
                f"[Question template] Why did {opening_text_5s[:80]}...?"
                if opening_text_5s
                else "[Problem-first template] Most struggle with [topic]; here is how we tested:"
            ),
            mechanism_reason=(
                "Review whether stating the core question or problem in the first 3 "
                "seconds clarifies the premise faster."
            ),
            evidence_limitation=(
                "Rule-based matching does not interpret implicit visual context or sarcasm."
            ),
        )

    if repeated_opening_phrase:
        _add_suggestion(
            observed_behaviour=(
                f"Repeated phrase '{repeated_opening_phrase}' detected inside the first 10 seconds."
            ),
            timestamp_ms=first_speech_ms or 0,
            supporting_text=win10["text"][:180],
            supporting_segment_ids=win10["segment_ids"],
            rule_used="repeated_opening_phrase",
            suggested_hook_text=win10["text"][:160],
            mechanism_reason=(
                "Verify whether this repetition in the opening is an unintended "
                "false start that can be tightened."
            ),
            evidence_limitation="Consecutive bigram repetition check without prosody awareness.",
        )

    if cuts_3s == 0 and (first_speech_ms is not None and first_speech_ms <= 400):
        _add_suggestion(
            observed_behaviour=(
                f"Speech begins promptly at {first_speech_ms} ms with 0 scene cuts "
                f"in 0-3s ({cuts_5s} cuts in 0-5s)."
            ),
            timestamp_ms=0,
            supporting_text=(opening_text_3s or "")[:160] or None,
            supporting_segment_ids=win3["segment_ids"],
            rule_used="single_shot_prompt_opening",
            suggested_hook_text=(opening_text_3s or "[Editable hook variation]")[:180],
            mechanism_reason=(
                "Pacing measurement only: continuous opening shot detected cleanly "
                "with immediate speech onset."
            ),
            evidence_limitation=(
                "Zero cuts is a factual measurement from FFmpeg scdet; static framing "
                "is not inherently negative for talking-head hooks."
            ),
        )

    return {
        "window_start_ms": 0,
        "window_end_ms": 3000,
        "hook_label": primary_label,
        "categories": primary_cats,
        "opening_text": opening_text_3s or opening_text_5s,
        "initial_silence_ms": initial_silence_ms,
        "opening_cuts_count": cuts_3s,
        "has_timing_uncertainty": has_timing_uncertainty,
        "rationale": " ".join(rationale_parts),
        "categories_json": {
            "supported_categories": list(SUPPORTED_HOOK_CATEGORIES),
            "primary_categories": primary_cats,
            "windows": windows_summary,
            "first_speech_ms": first_speech_ms,
            "has_greeting_prefix": has_greeting_prefix,
            "greeting_phrase": greeting_phrase,
            "has_numerical_opening": has_numerical_opening,
            "repeated_opening_phrase": repeated_opening_phrase,
            "technical_inputs": {
                "initial_silence_ms": initial_silence_ms,
                "cuts_3s": cuts_3s,
                "cuts_5s": cuts_5s,
                "cuts_10s": cuts_10s,
            },
        },
        "suggestions": suggestions,
    }
