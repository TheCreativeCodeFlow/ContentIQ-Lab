"""Safe FFmpeg subprocess runner with process-group isolation, bounded logs, and cancel."""

from __future__ import annotations

import os
import re
import resource
import signal
import subprocess
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.services.analyzers.probe import MediaAnalysisError

_OUT_TIME_US_RE = re.compile(r"^out_time_us=(\d+)$")


class JobCancelledError(RuntimeError):
    """Raised when a running job receives a cancellation request."""


@dataclass(slots=True)
class SubprocessResult:
    returncode: int
    stderr_text: str
    elapsed_ms: int
    peak_rss_mb: float | None


def terminate_process_group(pgid: int) -> None:
    """Terminate and reap an entire subprocess process group safely (macOS zombie-safe)."""
    try:
        os.killpg(pgid, signal.SIGTERM)
    except (ProcessLookupError, PermissionError):
        return
    deadline = time.monotonic() + 1.5
    while time.monotonic() < deadline:
        try:
            os.killpg(pgid, 0)
        except (ProcessLookupError, PermissionError):
            return
        time.sleep(0.05)
    try:
        os.killpg(pgid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        return


def _drain_stderr(pipe: object, chunks: list[bytes], max_bytes: int) -> None:
    stream = pipe
    if stream is None:
        return
    total = 0
    truncated = False
    while True:
        chunk = stream.read(8192)  # type: ignore[attr-defined]
        if not chunk:
            break
        if total < max_bytes:
            keep = chunk[: max_bytes - total]
            chunks.append(keep)
            total += len(keep)
            if len(chunk) > len(keep):
                truncated = True
        else:
            truncated = True
    if truncated:
        chunks.append(b"\n...[stderr truncated at configured buffer limit]...\n")


def _drain_progress_stdout(
    pipe: object,
    media_duration_ms: int | None,
    stage_start_pct: int,
    stage_span_pct: int,
    on_progress: Callable[[int | None], None] | None,
) -> None:
    stream = pipe
    if stream is None or on_progress is None:
        return
    last_reported = -1
    for raw_line in stream:  # type: ignore[attr-defined]
        line = raw_line.decode("utf-8", errors="replace").strip()
        m = _OUT_TIME_US_RE.match(line)
        if not m:
            continue
        if not media_duration_ms or media_duration_ms <= 0:
            on_progress(None)
            continue
        out_ms = int(m.group(1)) / 1000.0
        ratio = max(0.0, min(1.0, out_ms / float(media_duration_ms)))
        pct = min(99, stage_start_pct + int(round(ratio * stage_span_pct)))
        if pct > last_reported:
            last_reported = pct
            on_progress(pct)


def run_controlled_ffmpeg(
    cmd: list[str],
    *,
    cwd: Path,
    timeout_seconds: int,
    max_stderr_bytes: int,
    media_duration_ms: int | None = None,
    stage_start_pct: int = 0,
    stage_span_pct: int = 100,
    on_progress: Callable[[int | None], Any] | None = None,
    on_heartbeat: Callable[[int], Any] | None = None,
    should_cancel: Callable[[], bool] | None = None,
    heartbeat_interval_sec: float = 2.0,
) -> SubprocessResult:
    """Execute FFmpeg via explicit argument array in an isolated process group."""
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

    stderr_chunks: list[bytes] = []
    t_err = threading.Thread(
        target=_drain_stderr,
        args=(proc.stderr, stderr_chunks, max_stderr_bytes),
        daemon=True,
    )
    t_out = threading.Thread(
        target=_drain_progress_stdout,
        args=(proc.stdout, media_duration_ms, stage_start_pct, stage_span_pct, on_progress),
        daemon=True,
    )
    t_err.start()
    t_out.start()

    try:
        while proc.poll() is None:
            now = time.monotonic()
            if should_cancel and should_cancel():
                terminate_process_group(pgid)
                proc.wait(timeout=3)
                raise JobCancelledError("Analysis cancelled while subprocess was running.")
            if now - started > timeout_seconds:
                terminate_process_group(pgid)
                proc.wait(timeout=3)
                raise MediaAnalysisError(
                    "FFMPEG_TIMEOUT",
                    f"FFmpeg subprocess exceeded timeout of {timeout_seconds}s.",
                    retryable=True,
                )
            if on_heartbeat and (now - last_hb >= heartbeat_interval_sec):
                on_heartbeat(proc.pid)
                last_hb = now
            time.sleep(0.15)
    finally:
        t_err.join(timeout=2.0)
        t_out.join(timeout=2.0)

    elapsed_ms = int((time.monotonic() - started) * 1000)
    ru_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    # On macOS ru_maxrss is in bytes (Linux is KiB); record best-effort child high-water mark.
    divisor = 1024.0 * 1024.0 if os.uname().sysname == "Darwin" else 1024.0
    max_rss = max(ru_before.ru_maxrss, ru_after.ru_maxrss)
    peak_rss_mb = round(max_rss / divisor, 2) if max_rss > 0 else None

    stderr_text = b"".join(stderr_chunks).decode("utf-8", errors="replace")
    return SubprocessResult(
        returncode=int(proc.returncode or 0),
        stderr_text=stderr_text,
        elapsed_ms=elapsed_ms,
        peak_rss_mb=peak_rss_mb,
    )
