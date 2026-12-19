#!/usr/bin/env python3
"""Download and checksum-verify official MIT-licensed multilingual GGML Whisper models into data/models/whisper/."""

from __future__ import annotations

import hashlib
import json
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
MODELS_DIR = REPO_ROOT / "data/models/whisper"

# Official ggerganov/whisper.cpp GGML multilingual models (MIT License).
# Avoid *-en models for ContentIQ Lab's EN/HI/Hinglish creator workflows.
MODEL_CATALOG: dict[str, dict[str, Any]] = {
    "tiny": {
        "filename": "ggml-tiny.bin",
        "url": "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-tiny.bin",
        "expected_sha1": "bd577a113a864445d4c299885e0cb97d4ba92b5f",
        "approx_mib": 75,
        "license": "MIT",
    },
    "base": {
        "filename": "ggml-base.bin",
        "url": "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.bin",
        "expected_sha1": "465707469ff3a37a2b9b8d8f89f2f99de7299dac",
        "approx_mib": 142,
        "license": "MIT",
    },
    "small": {
        "filename": "ggml-small.bin",
        "url": "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.bin",
        "expected_sha1": "55356645c2b361a969dfd0ef2c5a50d530afd8d5",
        "approx_mib": 466,
        "license": "MIT",
    },
}


def _hashes(path: Path) -> tuple[str, str]:
    s1 = hashlib.sha1()
    s256 = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1024 * 1024):
            s1.update(chunk)
            s256.update(chunk)
    return s1.hexdigest(), s256.hexdigest()


def _download_with_progress(url: str, dest: Path) -> float:
    tmp_dest = dest.with_suffix(".bin.part")
    t0 = time.monotonic()
    req = urllib.request.Request(url, headers={"User-Agent": "ContentIQ-Lab/0.3.0"})
    opener = urllib.request.build_opener()
    last_report = 0.0
    downloaded = 0
    with opener.open(req, timeout=45) as resp, tmp_dest.open("wb") as out:
        total = int(resp.headers.get("Content-Length") or 0)
        while True:
            buf = resp.read(1024 * 512)
            if not buf:
                break
            out.write(buf)
            downloaded += len(buf)
            now = time.monotonic()
            if now - last_report >= 3.0:
                pct = f" ({downloaded * 100 // total}%)" if total else ""
                print(f"  ... {dest.name}: {downloaded / (1024*1024):.1f} MiB{pct}", flush=True)
                last_report = now
    tmp_dest.replace(dest)
    return round(time.monotonic() - t0, 2)


def main() -> None:
    requested = sys.argv[1:] or ["tiny", "base", "small"]
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []

    for tier in requested:
        if tier not in MODEL_CATALOG:
            raise SystemExit(f"Unsupported model tier '{tier}'. Valid: {list(MODEL_CATALOG)}")
        meta = MODEL_CATALOG[tier]
        dest = MODELS_DIR / meta["filename"]
        if dest.exists():
            sha1, sha256 = _hashes(dest)
            if sha1 == meta["expected_sha1"]:
                dl_sec = 0.0
                print(f"[cached & verified] {dest.name} (sha1={sha1})")
            else:
                print(f"[re-downloading checksum mismatch] {dest.name}")
                dl_sec = _download_with_progress(meta["url"], dest)
                sha1, sha256 = _hashes(dest)
        else:
            print(f"[downloading] {meta['filename']} (~{meta['approx_mib']} MiB)...")
            dl_sec = _download_with_progress(meta["url"], dest)
            sha1, sha256 = _hashes(dest)

        if sha1 != meta["expected_sha1"]:
            raise RuntimeError(
                f"Checksum mismatch for {dest.name}: got sha1={sha1}, expected={meta['expected_sha1']}"
            )

        records.append(
            {
                "tier": tier,
                "filename": meta["filename"],
                "relpath": f"data/models/whisper/{meta['filename']}",
                "source_url": meta["url"],
                "license": meta["license"],
                "size_bytes": dest.stat().st_size,
                "size_mib": round(dest.stat().st_size / (1024 * 1024), 2),
                "sha1": sha1,
                "sha256": sha256,
                "sha1_verified": True,
                "download_sec": dl_sec,
            }
        )
        print(f"  verified {meta['filename']}: {records[-1]['size_mib']} MiB sha256={sha256[:16]}...")

    (MODELS_DIR / "manifest.json").write_text(json.dumps({"models": records}, indent=2))
    evd_dir = REPO_ROOT / "docs/evidence/checks/sprint-03"
    evd_dir.mkdir(parents=True, exist_ok=True)
    (evd_dir / "EVD-003-model-provenance.json").write_text(json.dumps({"models": records}, indent=2))
    print("Model manifest & provenance written.")


if __name__ == "__main__":
    main()
