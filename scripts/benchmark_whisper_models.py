#!/usr/bin/env python3
"""Controlled Apple M5 Metal benchmark comparing multilingual tiny, base, and small GGML models."""

from __future__ import annotations

import json
import os
import re
import resource
import signal
import subprocess
import sys
import tempfile
import time
import unicodedata
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "apps/api"))

from app.core.config import Settings  # noqa: E402
from app.services.media_service import resolve_ffmpeg_binaries  # noqa: E402

WHISPER_CLI = REPO_ROOT / "data/tools/whisper.cpp/build/bin/whisper-cli"
MODELS_DIR = REPO_ROOT / "data/models/whisper"


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFC", text.lower())
    text = re.sub(r"[^\w\s\u0900-\u097F]", " ", text)
    return " ".join(text.split())


def compute_wer_and_cer(ref: str, hyp: str, *, normalize: bool = True) -> dict[str, Any]:
    r_str = normalize_text(ref) if normalize else " ".join(ref.split())
    h_str = normalize_text(hyp) if normalize else " ".join(hyp.split())
    r_words = r_str.split()
    h_words = h_str.split()

    def _lev(a: list[str] | str, b: list[str] | str) -> int:
        dp = list(range(len(b) + 1))
        for i, ca in enumerate(a, 1):
            prev = dp[0]
            dp[0] = i
            for j, cb in enumerate(b, 1):
                cur = dp[j]
                if ca == cb:
                    dp[j] = prev
                else:
                    dp[j] = 1 + min(prev, dp[j], dp[j - 1])
                prev = cur
        return dp[-1]

    if not r_words:
        return {"wer": None, "cer": None, "ref_words": 0, "hyp_words": len(h_words)}

    w_dist = _lev(r_words, h_words)
    c_dist = _lev(r_str, h_str)
    return {
        "wer": round(w_dist / len(r_words), 4),
        "cer": round(c_dist / max(1, len(r_str)), 4),
        "ref_words": len(r_words),
        "hyp_words": len(h_words),
    }


def _synth_wav(ff: str, fp: str, tmp: Path, voice: str, text: str, dest_wav: Path, rate: int | None = None, extra_af: str | None = None) -> float:
    aiff = tmp / f"{dest_wav.stem}.aiff"
    cmd = ["/usr/bin/say", "-v", voice]
    if rate:
        cmd.extend(["-r", str(rate)])
    cmd.extend(["-o", str(aiff), text])
    subprocess.run(cmd, check=True, timeout=30)

    ff_cmd = [ff, "-y", "-hide_banner", "-loglevel", "error", "-i", str(aiff)]
    if extra_af:
        ff_cmd.extend(["-af", extra_af])
    ff_cmd.extend(["-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(dest_wav)])
    subprocess.run(ff_cmd, check=True, timeout=30)

    dur_out = subprocess.check_output(
        [fp, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(dest_wav)],
        text=True,
    ).strip()
    return float(dur_out)


def _run_whisper(model_path: Path, wav_path: Path, lang: str, out_prefix: Path, prompt: str | None = None) -> dict[str, Any]:
    cmd = [
        str(WHISPER_CLI),
        "-m", str(model_path),
        "-f", str(wav_path),
        "-l", lang,
        "-oj",
        "-of", str(out_prefix),
        "-pp",
    ]
    if prompt:
        cmd.extend(["--prompt", prompt])

    # Wrap with /usr/bin/time -l on macOS for exact per-process peak RSS
    run_cmd = ["/usr/bin/time", "-l", *cmd] if os.uname().sysname == "Darwin" else cmd
    t0 = time.monotonic()
    p = subprocess.run(
        run_cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        check=True,
    )
    wall_sec = round(time.monotonic() - t0, 3)

    stderr = (p.stderr or "") + "\n" + (p.stdout or "")
    m_rss = re.search(r"(\d+)\s+maximum resident set size", stderr)
    rss_mb = round(int(m_rss.group(1)) / (1024.0 * 1024.0), 2) if m_rss else None
    metal_active = "ggml_metal" in stderr.lower() or "using metal backend" in stderr.lower()
    m_load = re.search(r"load time\s*=\s*([\d.]+)\s*ms", stderr)
    m_tot = re.search(r"total time\s*=\s*([\d.]+)\s*ms", stderr)
    m_lang = re.search(r"auto-detected language:\s*(\w+)\s*\(p\s*=\s*([\d.]+)\)", stderr)

    json_file = Path(f"{out_prefix}.json")
    data = json.loads(json_file.read_bytes().decode("utf-8", errors="replace")) if json_file.exists() else {}
    segments = [
        {
            "start_ms": seg.get("offsets", {}).get("from", 0),
            "end_ms": seg.get("offsets", {}).get("to", 0),
            "text": (seg.get("text") or "").strip(),
        }
        for seg in data.get("transcription", [])
    ]
    full_text = " ".join(s["text"] for s in segments).strip()

    return {
        "wall_sec": wall_sec,
        "load_ms": float(m_load.group(1)) if m_load else None,
        "whisper_total_ms": float(m_tot.group(1)) if m_tot else None,
        "peak_rss_mb": rss_mb,
        "metal_detected_in_log": metal_active,
        "detected_language": m_lang.group(1) if m_lang else data.get("result", {}).get("language"),
        "segment_count": len(segments),
        "text": full_text,
        "sample_segments": segments[:3],
    }


def main() -> None:
    settings = Settings()
    ff, fp = resolve_ffmpeg_binaries(settings)
    assert ff and fp and WHISPER_CLI.exists()

    with tempfile.TemporaryDirectory(prefix="ciq_whisper_bench_") as tmp:
        d = Path(tmp)
        clips: list[dict[str, Any]] = []

        # 1. English hook + topic (~8s)
        w_en = d / "en_standard.wav"
        ref_en = "Stop shipping slow Python scripts. Today we benchmark local AI models directly on Apple Silicon hardware."
        dur_en = _synth_wav(ff, fp, d, "Samantha", ref_en, w_en)
        clips.append({"id": "SP-EN", "lang": "en", "prompt": None, "path": w_en, "duration_sec": dur_en, "reference": ref_en})

        # 2. Hindi (Lekha hi_IN)
        w_hi = d / "hi_standard.wav"
        ref_hi = "नमस्ते दोस्तों, आज हम अपने लोकल कंप्यूटर पर आर्टिफिशियल इंटेलिजेंस की स्पीड और प्राइवेसी टेस्ट कर रहे हैं।"
        dur_hi = _synth_wav(ff, fp, d, "Lekha", ref_hi, w_hi)
        clips.append({"id": "SP-HI", "lang": "hi", "prompt": None, "path": w_hi, "duration_sec": dur_hi, "reference": ref_hi})

        # 3. Hinglish code-mixed (Rishi en_IN + Lekha hi_IN joined cleanly)
        w_hg1 = d / "hg1.wav"
        w_hg2 = d / "hg2.wav"
        w_hg = d / "hinglish_mixed.wav"
        _synth_wav(ff, fp, d, "Lekha", "आज हम देखेंगे कि", w_hg1)
        _synth_wav(ff, fp, d, "Rishi", "PostgreSQL worker and FFmpeg pipeline latency actually works", w_hg2)
        subprocess.run([ff, "-y", "-hide_banner", "-loglevel", "error", "-i", str(w_hg1), "-i", str(w_hg2), "-filter_complex", "[0:a][1:a]concat=n=2:v=0:a=1[a]", "-map", "[a]", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(w_hg)], check=True)
        ref_hg = "आज हम देखेंगे कि PostgreSQL worker and FFmpeg pipeline latency actually works"
        clips.append({"id": "SP-HINGLISH", "lang": "auto", "prompt": "Technical Hindi-English Hinglish tutorial: PostgreSQL, FFmpeg, API, Python", "path": w_hg, "duration_sec": 7.0, "reference": ref_hg})

        # 4. Background music + speech mix
        w_bgm = d / "en_bgm.wav"
        subprocess.run([ff, "-y", "-hide_banner", "-loglevel", "error", "-i", str(w_en), "-f", "lavfi", "-i", f"sine=f=220:r=16000:d={dur_en}", "-filter_complex", "[1:a]volume=0.12[m];[0:a][m]amix=inputs=2:duration=first[a]", "-map", "[a]", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(w_bgm)], check=True)
        clips.append({"id": "SP-BGM", "lang": "en", "prompt": None, "path": w_bgm, "duration_sec": dur_en, "reference": ref_en})

        # 5. Quiet speech (-18 dB)
        w_quiet = d / "en_quiet.wav"
        _synth_wav(ff, fp, d, "Samantha", "Quiet speech check on an Apple Silicon microphone.", w_quiet, extra_af="volume=-18dB")
        clips.append({"id": "SP-QUIET", "lang": "en", "prompt": None, "path": w_quiet, "duration_sec": 3.5, "reference": "Quiet speech check on an Apple Silicon microphone."})

        # 6. Fast speech (rate 250 wpm)
        w_fast = d / "en_fast.wav"
        ref_fast = "Why did your database query lock during testing? Because an uncommitted read kept holding an exclusive row lock."
        dur_fast = _synth_wav(ff, fp, d, "Daniel", ref_fast, w_fast, rate=250)
        clips.append({"id": "SP-FAST", "lang": "en", "prompt": None, "path": w_fast, "duration_sec": dur_fast, "reference": ref_fast})

        # 7. Pure Silence
        w_sil = d / "pure_silence.wav"
        subprocess.run([ff, "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono:d=4.0", "-c:a", "pcm_s16le", str(w_sil)], check=True)
        clips.append({"id": "SP-SILENCE", "lang": "auto", "prompt": None, "path": w_sil, "duration_sec": 4.0, "reference": ""})

        # 8. Multi-speaker EN (Samantha + Daniel)
        w_m1 = d / "m1.wav"
        w_m2 = d / "m2.wav"
        w_multi = d / "en_multispeaker.wav"
        _synth_wav(ff, fp, d, "Samantha", "Three things slowed down my video exports.", w_m1)
        _synth_wav(ff, fp, d, "Daniel", "First, unindexed logs. Second, bloated caches.", w_m2)
        subprocess.run([ff, "-y", "-hide_banner", "-loglevel", "error", "-i", str(w_m1), "-i", str(w_m2), "-filter_complex", "[0:a][1:a]concat=n=2:v=0:a=1[a]", "-map", "[a]", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(w_multi)], check=True)
        clips.append({"id": "SP-MULTISPEAKER", "lang": "en", "prompt": None, "path": w_multi, "duration_sec": 6.5, "reference": "Three things slowed down my video exports. First, unindexed logs. Second, bloated caches."})

        # Longer 30s speech benchmark clip for RTF measurement
        w_30s = d / "en_30s.wav"
        long_ref = " ".join([ref_en] * 4)
        dur_30s = _synth_wav(ff, fp, d, "Samantha", long_ref, w_30s)

        results: dict[str, Any] = {"models": {}}
        for tier in ["tiny", "base", "small"]:
            m_path = MODELS_DIR / f"ggml-{tier}.bin"
            tier_runs: list[dict[str, Any]] = []
            for cl in clips:
                r = _run_whisper(m_path, cl["path"], cl["lang"], d / f"out_{tier}_{cl['id']}", prompt=cl["prompt"])
                metrics = compute_wer_and_cer(cl["reference"], r["text"])
                rtf = round(r["wall_sec"] / max(0.1, cl["duration_sec"]), 4)
                tier_runs.append({"clip_id": cl["id"], "lang_mode": cl["lang"], "audio_sec": round(cl["duration_sec"], 2), "rtf": rtf, **r, **metrics})
                print(f"[{tier}][{cl['id']}] wall={r['wall_sec']}s load={r['load_ms']}ms wer={metrics['wer']} metal={r['metal_detected_in_log']} | text={r['text'][:70]}")

            r_30 = _run_whisper(m_path, w_30s, "en", d / f"out_{tier}_30s")
            # Cancellation latency test on 30s clip
            c_proc = subprocess.Popen(
                [str(WHISPER_CLI), "-m", str(m_path), "-f", str(w_30s), "-l", "en"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            time.sleep(0.15)
            ct0 = time.monotonic()
            try:
                os.killpg(c_proc.pid, signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                pass
            c_proc.wait(timeout=5)
            cancel_ms = round((time.monotonic() - ct0) * 1000, 2)

            results["models"][tier] = {
                "model_size_mib": round(m_path.stat().st_size / (1024 * 1024), 2),
                "clip_runs": tier_runs,
                "long_clip_bench": {
                    "audio_sec": round(dur_30s, 2),
                    "wall_sec": r_30["wall_sec"],
                    "rtf": round(r_30["wall_sec"] / max(0.1, dur_30s), 4),
                    "load_ms": r_30["load_ms"],
                    "peak_rss_mb": r_30["peak_rss_mb"],
                    "metal_active": r_30["metal_detected_in_log"],
                    "cancel_latency_ms": cancel_ms,
                },
            }

        evd_path = REPO_ROOT / "docs/evidence/checks/sprint-03/EVD-004-whisper-benchmarks.json"
        evd_path.write_text(json.dumps(results, indent=2, ensure_ascii=False))
        print("Saved:", evd_path.name)


if __name__ == "__main__":
    main()
