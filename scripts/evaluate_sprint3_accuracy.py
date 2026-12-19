#!/usr/bin/env python3
"""Reproducible WER/CER, timestamp alignment, and hook classification accuracy evaluation (EVD-005).

Uses macOS native TTS voices + FFmpeg for offline reproducible synthetic evaluation
and distinguishes synthetic TTS results from real creator recordings.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "apps" / "api"))

from app.core.config import Settings  # noqa: E402
from app.db.models import TechnicalObservation, TranscriptSegment  # noqa: E402
from app.services.hook_analyzer import analyze_opening_hook  # noqa: E402
from app.services.media_service import resolve_ffmpeg_binaries  # noqa: E402
from app.services.transcription.config import TranscriptionConfig  # noqa: E402
from app.services.transcription.pipeline import run_transcription_pipeline  # noqa: E402

OUT_PATH = (
    REPO_ROOT / "docs" / "evidence" / "checks" / "sprint-03" / "EVD-005-accuracy-and-hook-evaluation.json"
)


def _normalize_text(text: str, *, fold_devanagari: bool = False) -> str:
    # Lowercase and remove punctuation while preserving Devanagari vowel signs
    cleaned = re.sub(r"[.,!?;:\"'`()\[\]{}।\-–—]", " ", text.lower())
    if fold_devanagari:
        # Optional normalized comparison check for transliteration differences
        cleaned = cleaned.replace("ऑ", "आ")
    return " ".join(cleaned.split())


def _edit_distance(a: list[str] | str, b: list[str] | str) -> int:
    n, m = len(a), len(b)
    dp = list(range(m + 1))
    for i in range(1, n + 1):
        prev = dp[0]
        dp[0] = i
        for j in range(1, m + 1):
            cur = dp[j]
            cost = 0 if a[i - 1] == b[j - 1] else 1
            dp[j] = min(dp[j] + 1, dp[j - 1] + 1, prev + cost)
            prev = cur
    return dp[m]


def compute_wer_cer(ref: str, hyp: str) -> dict[str, float | int | None]:
    r_norm = _normalize_text(ref)
    h_norm = _normalize_text(hyp)
    r_words = r_norm.split()
    h_words = h_norm.split()
    if not r_words:
        return {"wer": None, "cer": None, "ref_words": 0, "hyp_words": len(h_words)}
    wer = round(_edit_distance(r_words, h_words) / float(len(r_words)), 4)
    cer = round(_edit_distance(r_norm, h_norm) / float(max(1, len(r_norm))), 4)
    return {"wer": wer, "cer": cer, "ref_words": len(r_words), "hyp_words": len(h_words)}


def _synth_tts_mp4(
    ff: str, tmp: Path, parts: list[tuple[str, str]], dest_mp4: Path, leading_silence_sec: float = 0.0
) -> None:
    wav_inputs: list[Path] = []
    if leading_silence_sec > 0:
        sil = tmp / f"{dest_mp4.stem}_sil.wav"
        subprocess.run(
            [ff, "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", f"anullsrc=r=16000:cl=mono:d={leading_silence_sec}", "-c:a", "pcm_s16le", str(sil)],
            check=True,
        )
        wav_inputs.append(sil)
    for idx, (voice, txt) in enumerate(parts):
        aiff = tmp / f"{dest_mp4.stem}_{idx}.aiff"
        wav = tmp / f"{dest_mp4.stem}_{idx}.wav"
        subprocess.run(["/usr/bin/say", "-v", voice, "-o", str(aiff), txt], check=True)
        subprocess.run(
            [ff, "-y", "-hide_banner", "-loglevel", "error", "-i", str(aiff), "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav)],
            check=True,
        )
        wav_inputs.append(wav)

    concat_wav = tmp / f"{dest_mp4.stem}_full.wav"
    cmd = [ff, "-y", "-hide_banner", "-loglevel", "error"]
    for w in wav_inputs:
        cmd.extend(["-i", str(w)])
    filter_expr = "".join(f"[{i}:a]" for i in range(len(wav_inputs))) + f"concat=n={len(wav_inputs)}:v=0:a=1[a]"
    cmd.extend(["-filter_complex", filter_expr, "-map", "[a]", "-c:a", "pcm_s16le", str(concat_wav)])
    subprocess.run(cmd, check=True)

    subprocess.run(
        [
            ff,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=0x111827:s=640x360:r=24:d=20",
            "-i",
            str(concat_wav),
            "-shortest",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(dest_mp4),
        ],
        check=True,
    )


def evaluate_hook_rules() -> dict[str, object]:
    cases = [
        {"id": "HK-01", "text": "Why did our PostgreSQL worker fail?", "expected": "question"},
        {"id": "HK-02", "text": "Most creators make this expensive mistake when exporting.", "expected": "problem"},
        {"id": "HK-03", "text": "We reduced latency by 3x without upgrading servers.", "expected": "result"},
        {"id": "HK-04", "text": "Nobody tells you what happens after 1000 requests.", "expected": "curiosity"},
        {"id": "HK-05", "text": "Stop shipping untested database migrations today.", "expected": "challenge"},
        {"id": "HK-06", "text": "Today we are going to build a local FFmpeg analyzer.", "expected": "educational_introduction"},
        {"id": "HK-07", "text": "My name is Alex and welcome back to my studio.", "expected": "personal_introduction"},
        {"id": "HK-08", "text": "Last week a crashed job locked our local test database.", "expected": "story_opening"},
        {"id": "HK-09", "text": "Green apples grow nicely in cool mountain orchards.", "expected": "unclassified"},
        {"id": "HK-10", "text": "आज हम देखेंगे कि लोकल मॉडल कैसे चलता है।", "expected": "educational_introduction"},
    ]
    tx = SimpleNamespace(id=uuid.uuid4(), current_revision=1)
    tp = fp = fn = 0
    details = []
    for c in cases:
        seg = TranscriptSegment(
            id=uuid.uuid4(),
            transcript_id=tx.id,  # type: ignore[arg-type]
            segment_index=0,
            start_ms=0,
            end_ms=2600,
            raw_asr_text=c["text"],
            edited_text=c["text"],
            detected_script="mixed",
            is_human_verified=False,
            revision_number=1,
        )
        res = analyze_opening_hook(transcript=tx, segments=[seg], observations=[])  # type: ignore[arg-type]
        matched = set(res["categories"])
        exp = c["expected"]
        hit = exp in matched
        extra_cats = matched - {exp} if exp != "unclassified" else (matched - {"unclassified"})
        if hit:
            tp += 1
        else:
            fn += 1
        fp += len(extra_cats)
        details.append({"id": c["id"], "expected": exp, "predicted": sorted(matched), "hit": hit, "extra_categories": sorted(extra_cats)})

    precision = round(tp / float(max(1, tp + fp)), 4)
    recall = round(tp / float(max(1, tp + fn)), 4)
    return {
        "total_cases": len(cases),
        "true_positives": tp,
        "false_positives_extra_labels": fp,
        "false_negatives": fn,
        "precision": precision,
        "recall": recall,
        "cases": details,
    }


def main() -> None:
    settings = Settings()
    ff, _ = resolve_ffmpeg_binaries(settings)
    assert ff

    speech_cases = []
    with tempfile.TemporaryDirectory(prefix="ciq_s3_eval_") as tmp:
        d = Path(tmp)
        fixtures = [
            {
                "id": "EVAL-EN-01",
                "language_group": "en",
                "language_mode": "en",
                "domain_prompt": None,
                "leading_silence_sec": 0.0,
                "parts": [("Samantha", "Stop shipping slow Python scripts. Today we benchmark local AI models directly on Apple Silicon hardware.")],
                "reference": "Stop shipping slow Python scripts. Today we benchmark local AI models directly on Apple Silicon hardware.",
            },
            {
                "id": "EVAL-EN-SIL-PAD",
                "language_group": "en",
                "language_mode": "en",
                "domain_prompt": None,
                "leading_silence_sec": 1.5,
                "parts": [("Daniel", "Three things slowed down my exports. First, unindexed logs.")],
                "reference": "Three things slowed down my exports. First, unindexed logs.",
            },
            {
                "id": "EVAL-HI-01",
                "language_group": "hi",
                "language_mode": "hi",
                "domain_prompt": None,
                "leading_silence_sec": 0.0,
                "parts": [("Lekha", "नमस्ते दोस्तों आज हम अपने लोकल कंप्यूटर पर प्राइवेसी टेस्ट कर रहे हैं।")],
                "reference": "नमस्ते दोस्तों आज हम अपने लोकल कंप्यूटर पर प्राइवेसी टेस्ट कर रहे हैं।",
            },
            {
                "id": "EVAL-HINGLISH-AUTO",
                "language_group": "hinglish",
                "language_mode": "auto",
                "domain_prompt": "Technical Hinglish tutorial: PostgreSQL, FFmpeg, ContentIQ Lab",
                "leading_silence_sec": 0.0,
                "parts": [("Lekha", "आज हम देखेंगे कि"), ("Rishi", "PostgreSQL worker and FFmpeg pipeline actually works")],
                "reference": "आज हम देखेंगे कि PostgreSQL worker and FFmpeg pipeline actually works",
            },
            {
                "id": "EVAL-HINGLISH-EN",
                "language_group": "hinglish",
                "language_mode": "en",
                "domain_prompt": "Technical Hinglish tutorial: aaj hum dekhenge PostgreSQL worker FFmpeg pipeline",
                "leading_silence_sec": 0.0,
                "parts": [("Lekha", "आज हम देखेंगे कि"), ("Rishi", "PostgreSQL worker and FFmpeg pipeline actually works")],
                "reference": "आज हम देखेंगे कि PostgreSQL worker and FFmpeg pipeline actually works",
            },
        ]

        for fx in fixtures:
            mp4 = d / f"{fx['id']}.mp4"
            _synth_tts_mp4(ff, d, fx["parts"], mp4, leading_silence_sec=fx["leading_silence_sec"])
            res = run_transcription_pipeline(
                media_path=mp4,
                expected_sha256=None,
                edit_version_id=uuid.uuid4(),
                job_id=uuid.uuid4(),
                config=TranscriptionConfig(
                    language_mode=fx["language_mode"],
                    model_name="small",
                    domain_prompt=fx["domain_prompt"],
                ),
                settings=settings,
            )
            hyp = " ".join(s.raw_asr_text for s in res.segments).strip()
            scores = compute_wer_cer(fx["reference"], hyp)
            onset_ms = res.segments[0].start_ms if res.segments else None
            expected_onset_ms = int(fx["leading_silence_sec"] * 1000)
            onset_err_ms = (
                abs(onset_ms - expected_onset_ms) if onset_ms is not None and expected_onset_ms > 0 else None
            )
            speech_cases.append(
                {
                    "id": fx["id"],
                    "language_group": fx["language_group"],
                    "language_mode": fx["language_mode"],
                    "model_name": "small",
                    "detected_language": res.detected_language,
                    "reference": fx["reference"],
                    "hypothesis": hyp,
                    **scores,
                    "expected_onset_ms": expected_onset_ms,
                    "measured_first_segment_start_ms": onset_ms,
                    "onset_alignment_abs_error_ms": onset_err_ms,
                }
            )

    payload = {
        "evidence_id": "EVD-005",
        "executed_at": datetime.now(UTC).isoformat(),
        "dataset_source": "Offline synthetic TTS (Apple macOS /usr/bin/say Samantha, Daniel, Rishi en_IN, Lekha hi_IN) + FFmpeg lavfi",
        "dataset_license": "Locally generated synthetic test stimuli (not redistributed training audio); zero external datasets",
        "limitation_notice": "Synthetic TTS voices produce clean acoustic signals without room reverb, crosstalk, or regional human speaker diversity. Real-world creator accents will show higher WER than synthetic TTS.",
        "model_configuration": {"asr_engine": "whisper.cpp", "version": "v1.7.6", "model": "ggml-small.bin", "metal_gpu": True},
        "speech_evaluations": speech_cases,
        "hook_rule_evaluation": evaluate_hook_rules(),
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {OUT_PATH.name} ({len(speech_cases)} ASR cases + {payload['hook_rule_evaluation']['total_cases']} hook cases)")


if __name__ == "__main__":
    main()
