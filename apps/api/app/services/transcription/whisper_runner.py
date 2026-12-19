"""Controlled whisper.cpp subprocess runner with Metal support, progress, and cancel."""

from __future__ import annotations

import json
import os
import re
import resource
import shutil
import subprocess
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.core.config import REPO_ROOT, Settings
from app.services.analyzers.probe import MediaAnalysisError
from app.services.analyzers.runner import JobCancelledError, _drain_stderr, terminate_process_group

_PROGRESS_RE = re.compile(r"progress\s*=\s*(\d+)%")
_LOAD_MS_RE = re.compile(r"load time\s*=\s*([\d.]+)\s*ms")
_TOTAL_MS_RE = re.compile(r"total time\s*=\s*([\d.]+)\s*ms")
_AUTO_LANG_RE = re.compile(r"auto-detected language:\s*(\w+)")


@dataclass(slots=True)
class WhisperCliOutput:
    segments: list[dict[str, Any]]
    detected_language: str | None
    metal_active: bool
    load_ms: float | None
    whisper_total_ms: float | None
    elapsed_ms: int
    peak_rss_mb: float | None
    stderr_text: str


def resolve_whisper_binary(settings: Settings) -> Path | None:
    """Resolve whisper-cli from configured path, repo-local data/tools build, or PATH."""
    if settings.WHISPER_CLI_BIN.strip():
        candidate = settings.resolve_path(Path(settings.WHISPER_CLI_BIN.strip()))
        return candidate if candidate.exists() and os.access(candidate, os.X_OK) else None
    local_bin = REPO_ROOT / "data" / "tools" / "whisper.cpp" / "build" / "bin" / "whisper-cli"
    if local_bin.exists() and os.access(local_bin, os.X_OK):
        return local_bin
    on_path = shutil.which("whisper-cli")
    return Path(on_path) if on_path else None


def resolve_whisper_model(settings: Settings, model_name: str) -> tuple[Path, str]:
    """Verify GGML multilingual model exists cleanly and return path + version identifier."""
    filename = f"ggml-{model_name}.bin"
    models_dir = settings.resolve_path(settings.WHISPER_MODELS_DIR)
    model_path = models_dir / filename
    if not model_path.exists() or not model_path.is_file() or model_path.stat().st_size < 1_048_576:
        raise MediaAnalysisError(
            "WHISPER_MODEL_MISSING",
            (
                f"Whisper model '{filename}' was not found or is incomplete in local storage. "
                "Run scripts/download_whisper_models.py to install offline models."
            ),
            retryable=False,
        )
    size_mib = round(model_path.stat().st_size / (1024 * 1024), 2)
    return model_path, f"{filename} ({size_mib} MiB)"


def _drain_whisper_progress(
    pipe: object,
    stderr_chunks: list[bytes],
    max_bytes: int,
    stage_start_pct: int,
    stage_span_pct: int,
    on_progress: Callable[[int | None], Any] | None,
) -> None:
    stream = pipe
    if stream is None:
        return
    total = 0
    truncated = False
    last_reported = -1
    for raw_line in stream:  # type: ignore[attr-defined]
        if total < max_bytes:
            keep = raw_line[: max_bytes - total]
            stderr_chunks.append(keep)
            total += len(keep)
            if len(raw_line) > len(keep):
                truncated = True
        else:
            truncated = True

        if on_progress is not None:
            line = raw_line.decode("utf-8", errors="replace")
            m = _PROGRESS_RE.search(line)
            if m:
                raw_pct = max(0, min(100, int(m.group(1))))
                mapped = min(98, stage_start_pct + int(round((raw_pct / 100.0) * stage_span_pct)))
                if mapped > last_reported:
                    last_reported = mapped
                    on_progress(mapped)
    if truncated:
        stderr_chunks.append(b"\n...[whisper stderr truncated at buffer limit]...\n")


def run_whisper_cli(
    *,
    whisper_bin: Path,
    model_path: Path,
    wav_path: Path,
    out_prefix: Path,
    language_mode: str,
    domain_prompt: str | None,
    disable_gpu: bool,
    cwd: Path,
    timeout_seconds: int,
    max_stderr_bytes: int,
    on_progress: Callable[[int | None], Any] | None = None,
    on_heartbeat: Callable[[int], Any] | None = None,
    should_cancel: Callable[[], bool] | None = None,
    heartbeat_interval_sec: float = 2.0,
) -> WhisperCliOutput:
    """Execute whisper-cli in an isolated process group with bounded output and cancel."""
    cmd = [
        str(whisper_bin),
        "-m",
        str(model_path),
        "-f",
        str(wav_path),
        "-l",
        language_mode,
        "-oj",
        "-of",
        str(out_prefix),
        "-pp",
    ]
    if domain_prompt:
        cmd.extend(["--prompt", domain_prompt])
    if disable_gpu:
        cmd.append("--no-gpu")

    started = time.monotonic()
    last_hb = started
    ru_before = resource.getrusage(resource.RUSAGE_CHILDREN)

    proc = subprocess.Popen(
        cmd,
        cwd=str(cwd),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        shell=False,
        start_new_session=True,
    )
    pgid = proc.pid

    stdout_chunks: list[bytes] = []
    stderr_chunks: list[bytes] = []
    t_out = threading.Thread(
        target=_drain_stderr,
        args=(proc.stdout, stdout_chunks, max_stderr_bytes),
        daemon=True,
    )
    t_err = threading.Thread(
        target=_drain_whisper_progress,
        args=(proc.stderr, stderr_chunks, max_stderr_bytes, 30, 62, on_progress),
        daemon=True,
    )
    t_out.start()
    t_err.start()

    try:
        while proc.poll() is None:
            now = time.monotonic()
            if should_cancel and should_cancel():
                terminate_process_group(pgid)
                proc.wait(timeout=3)
                raise JobCancelledError("Transcription cancelled while whisper.cpp was running.")
            if now - started > timeout_seconds:
                terminate_process_group(pgid)
                proc.wait(timeout=3)
                raise MediaAnalysisError(
                    "WHISPER_TIMEOUT",
                    f"whisper.cpp exceeded timeout of {timeout_seconds}s.",
                    retryable=True,
                )
            if on_heartbeat and (now - last_hb >= heartbeat_interval_sec):
                on_heartbeat(proc.pid)
                last_hb = now
            time.sleep(0.15)
    finally:
        t_out.join(timeout=2.0)
        t_err.join(timeout=2.0)

    elapsed_ms = int((time.monotonic() - started) * 1000)
    ru_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    divisor = 1024.0 * 1024.0 if os.uname().sysname == "Darwin" else 1024.0
    max_rss = max(ru_before.ru_maxrss, ru_after.ru_maxrss)
    peak_rss_mb = round(max_rss / divisor, 2) if max_rss > 0 else None

    stderr_text = b"".join(stderr_chunks).decode("utf-8", errors="replace")
    stdout_text = b"".join(stdout_chunks).decode("utf-8", errors="replace")
    combined_log = stderr_text + "\n" + stdout_text

    if int(proc.returncode or 0) != 0:
        last_line = [ln.strip() for ln in combined_log.splitlines() if ln.strip()][-1:] or [
            "whisper.cpp returned non-zero exit status"
        ]
        raise MediaAnalysisError(
            "WHISPER_EXECUTION_FAILED",
            f"Local whisper.cpp execution failed (exit {proc.returncode}): {last_line[0][:240]}",
            retryable=False,
        )

    json_file = Path(f"{out_prefix}.json")
    if not json_file.exists():
        raise MediaAnalysisError(
            "WHISPER_OUTPUT_MISSING",
            "whisper.cpp completed without producing JSON transcript output.",
            retryable=False,
        )

    try:
        payload = json.loads(json_file.read_bytes().decode("utf-8", errors="replace"))
    except json.JSONDecodeError as exc:
        raise MediaAnalysisError(
            "WHISPER_OUTPUT_INVALID",
            f"whisper.cpp emitted malformed JSON output: {exc}",
            retryable=False,
        ) from exc

    m_load = _LOAD_MS_RE.search(combined_log)
    m_tot = _TOTAL_MS_RE.search(combined_log)
    m_lang = _AUTO_LANG_RE.search(combined_log)
    detected_lang = (
        m_lang.group(1)
        if m_lang
        else (payload.get("result") or {}).get("language") or language_mode
    )
    metal_active = (
        "ggml_metal" in combined_log.lower() or "using metal backend" in combined_log.lower()
    ) and not disable_gpu

    return WhisperCliOutput(
        segments=list(payload.get("transcription") or []),
        detected_language=str(detected_lang) if detected_lang else None,
        metal_active=metal_active,
        load_ms=float(m_load.group(1)) if m_load else None,
        whisper_total_ms=float(m_tot.group(1)) if m_tot else None,
        elapsed_ms=elapsed_ms,
        peak_rss_mb=peak_rss_mb,
        stderr_text=stderr_text,
    )
