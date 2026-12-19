"""Unicode script classification, multilingual tokenization, and prompt sanitization."""

from __future__ import annotations

import re
from typing import Literal

DetectedScript = Literal["latin", "devanagari", "mixed", "unknown"]

_LATIN_RE = re.compile(r"[A-Za-z\u00C0-\u024F]")
_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
# Keeps whole Devanagari words (base consonant + vowel matras + virama + anusvara) together
# as well as Latin/alphanumeric contractions and hyphenated terms.
_MULTILINGUAL_WORD_RE = re.compile(
    r"[\u0900-\u097F]+(?:['’-][\u0900-\u097F]+)*"
    r"|[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*"
)


def detect_script(text: str) -> DetectedScript:
    """Classify dominant script of a segment into latin, devanagari, mixed, or unknown."""
    if not text or not text.strip():
        return "unknown"
    latin_count = len(_LATIN_RE.findall(text))
    dev_count = len(_DEVANAGARI_RE.findall(text))
    if latin_count == 0 and dev_count == 0:
        return "unknown"
    if latin_count > 0 and dev_count > 0:
        return "mixed"
    if dev_count > 0:
        return "devanagari"
    return "latin"


def tokenize_multilingual_words(text: str) -> list[str]:
    """Tokenize English, Devanagari Hindi, and code-mixed text reproducibly.

    Rule: captures contiguous Devanagari sequences (preserving combining vowel matras
    and nukta/virama characters inside the word) and Latin alphanumeric tokens
    (preserving internal apostrophes/hyphens), stripping standalone punctuation.
    """
    if not text:
        return []
    return _MULTILINGUAL_WORD_RE.findall(text)


def sanitize_prompt(prompt: str | None) -> str | None:
    """Strip control characters and collapse whitespace from an optional Whisper prompt."""
    if not prompt:
        return None
    cleaned = re.sub(r"[\r\n\t\x00-\x1f\x7f]+", " ", prompt).strip()
    if not cleaned:
        return None
    return cleaned[:500]
