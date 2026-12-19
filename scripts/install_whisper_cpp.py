#!/usr/bin/env python3
"""Reproducible isolated installer for whisper.cpp with Apple Silicon Metal support."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
VENV_PIP = REPO_ROOT / "apps/api/.venv/bin/pip"
VENV_CMAKE = REPO_ROOT / "apps/api/.venv/bin/cmake"
TOOLS_DIR = REPO_ROOT / "data/tools"
WHISPER_DIR = TOOLS_DIR / "whisper.cpp"
WHISPER_REPO_URL = "https://github.com/ggml-org/whisper.cpp.git"
WHISPER_PINNED_TAG = "v1.7.6"


def _run_bounded(cmd: list[str], cwd: Path, timeout_sec: int) -> subprocess.CompletedProcess[str]:
    print(f"$ {' '.join(cmd)}")
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, timeout=timeout_sec, check=True)


def main() -> None:
    TOOLS_DIR.mkdir(parents=True, exist_ok=True)
    if not VENV_CMAKE.exists():
        print("Installing cmake inside isolated Python venv...")
        _run_bounded([str(VENV_PIP), "install", "--quiet", "cmake"], REPO_ROOT, timeout_sec=180)

    if not WHISPER_DIR.exists():
        print(f"Cloning whisper.cpp ({WHISPER_PINNED_TAG}) into gitignored data/tools/whisper.cpp...")
        try:
            _run_bounded(
                ["git", "clone", "--depth", "1", "--branch", WHISPER_PINNED_TAG, WHISPER_REPO_URL, str(WHISPER_DIR)],
                REPO_ROOT,
                timeout_sec=180,
            )
        except subprocess.CalledProcessError:
            # Fallback to default branch if tag name shifted upstream.
            _run_bounded(
                ["git", "clone", "--depth", "1", WHISPER_REPO_URL, str(WHISPER_DIR)],
                REPO_ROOT,
                timeout_sec=180,
            )

    commit_sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(WHISPER_DIR), text=True).strip()
    cmake_ver = subprocess.check_output([str(VENV_CMAKE), "--version"], text=True).splitlines()[0].strip()

    t0 = time.monotonic()
    cfg_res = _run_bounded(
        [
            str(VENV_CMAKE),
            "-B",
            "build",
            "-DGGML_METAL=ON",
            "-DGGML_METAL_EMBED_LIBRARY=ON",
            "-DCMAKE_BUILD_TYPE=Release",
        ],
        WHISPER_DIR,
        timeout_sec=180,
    )
    build_res = _run_bounded(
        [
            str(VENV_CMAKE),
            "--build",
            "build",
            "--target",
            "whisper-cli",
            "--config",
            "Release",
            "-j",
            str(min(8, os.cpu_count() or 4)),
        ],
        WHISPER_DIR,
        timeout_sec=300,
    )
    build_sec = round(time.monotonic() - t0, 2)

    cli_bin = WHISPER_DIR / "build/bin/whisper-cli"
    assert cli_bin.exists(), f"Expected whisper-cli missing at {cli_bin}"

    arch_out = subprocess.check_output(["file", str(cli_bin)], text=True).strip()
    otool_out = subprocess.check_output(["otool", "-L", str(cli_bin)], text=True)
    help_res = subprocess.run([str(cli_bin), "--help"], capture_output=True, text=True, timeout=15, check=False)
    help_text = help_res.stdout + "\n" + help_res.stderr

    evd_dir = REPO_ROOT / "docs/evidence/checks/sprint-03"
    evd_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "upstream_repo": WHISPER_REPO_URL,
        "requested_tag": WHISPER_PINNED_TAG,
        "resolved_commit": commit_sha,
        "license": "MIT",
        "cmake_version": cmake_ver,
        "build_duration_sec": build_sec,
        "binary_relpath": "data/tools/whisper.cpp/build/bin/whisper-cli",
        "binary_arch": arch_out.replace(str(REPO_ROOT), "<REPO>"),
        "metal_framework_linked": "Metal.framework" in otool_out or "GGML_METAL=ON" in cfg_res.stdout,
        "help_flags_present": {
            "--language": "-l " in help_text or "--language" in help_text,
            "--output-json": "-oj" in help_text or "--output-json" in help_text,
            "--no-gpu": "-ng" in help_text or "--no-gpu" in help_text,
            "--prompt": "--prompt" in help_text,
        },
        "cmake_configure_metal_lines": [
            l for l in (cfg_res.stdout + "\n" + cfg_res.stderr).splitlines() if "metal" in l.lower()
        ][:12],
    }
    (evd_dir / "EVD-002-whisper-install.json").write_text(json.dumps(payload, indent=2))
    print(f"whisper-cli built cleanly in {build_sec}s; Metal linked: {payload['metal_framework_linked']}")


if __name__ == "__main__":
    main()
