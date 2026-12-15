from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import uuid
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError
from app.db.models import ContentProject, EditVersion

ALLOWED_EXTENSIONS = {".mp4", ".mov"}
ALLOWED_CONTAINER_TOKENS = {"mp4", "mov"}
CHUNK_SIZE = 1024 * 1024  # 1 MiB


@dataclass(frozen=True)
class MediaMetadata:
    media_format: str
    video_codec: str
    audio_codec: str | None
    duration_ms: int
    width_px: int
    height_px: int
    fps: Decimal | None


def resolve_ffmpeg_binaries(settings: Settings) -> tuple[str | None, str | None]:
    """Locate ffmpeg and ffprobe safely without mutating global PATH."""
    ffmpeg_bin = settings.FFMPEG_BIN or shutil.which("ffmpeg")
    ffprobe_bin = settings.FFPROBE_BIN or shutil.which("ffprobe")
    if ffmpeg_bin and ffprobe_bin:
        return ffmpeg_bin, ffprobe_bin

    try:
        from static_ffmpeg import run as static_run

        ff, fp = static_run.get_or_fetch_platform_executables_else_raise()
        return ffmpeg_bin or str(ff), ffprobe_bin or str(fp)
    except Exception:
        return ffmpeg_bin, ffprobe_bin


def sanitize_filename(raw_name: str) -> str:
    base = Path(raw_name).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    if not cleaned:
        return "video.mp4"
    return cleaned[:180]


def validate_extension(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise AppError(
            status_code=422,
            code="UNSUPPORTED_EXTENSION",
            message=f"Only .mp4 and .mov files are supported (got '{ext or 'none'}').",
        )
    return ext


def compute_sha256_readonly(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(CHUNK_SIZE)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _parse_fps(rate_str: str | None) -> Decimal | None:
    if not rate_str or rate_str in {"0/0", "0"}:
        return None
    if "/" in rate_str:
        num_s, den_s = rate_str.split("/", 1)
        try:
            num = float(num_s)
            den = float(den_s)
            if den <= 0 or num <= 0:
                return None
            return Decimal(f"{num / den:.3f}")
        except ValueError:
            return None
    try:
        val = float(rate_str)
        return Decimal(f"{val:.3f}") if val > 0 else None
    except ValueError:
        return None


def inspect_media_with_ffprobe(path: Path, settings: Settings) -> MediaMetadata:
    """Run ffprobe with strict argument array and timeout; treat input as untrusted."""
    _, ffprobe_bin = resolve_ffmpeg_binaries(settings)
    if not ffprobe_bin:
        raise AppError(
            status_code=503,
            code="DEPENDENCY_UNAVAILABLE",
            message="ffprobe binary is unavailable; cannot inspect media container.",
        )

    cmd = [
        ffprobe_bin,
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(path),
    ]
    try:
        proc = subprocess.run(
            cmd,
            shell=False,
            capture_output=True,
            text=True,
            timeout=settings.FFPROBE_TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise AppError(
            status_code=422,
            code="MEDIA_PROBE_TIMEOUT",
            message="Media inspection timed out; file may be malformed or too complex.",
        ) from exc

    if proc.returncode != 0:
        err_preview = (proc.stderr or "").strip()[:240]
        raise AppError(
            status_code=422,
            code="INVALID_MEDIA_FILE",
            message=f"ffprobe rejected media file: {err_preview or 'malformed container'}",
        )

    try:
        payload: dict[str, Any] = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise AppError(
            status_code=422,
            code="INVALID_MEDIA_METADATA",
            message="ffprobe output was not valid JSON.",
        ) from exc

    fmt = payload.get("format") or {}
    format_name = str(fmt.get("format_name", "")).lower()
    format_tokens = {tok.strip() for tok in format_name.split(",") if tok.strip()}
    if not (format_tokens & ALLOWED_CONTAINER_TOKENS):
        raise AppError(
            status_code=422,
            code="UNSUPPORTED_MEDIA_CONTAINER",
            message=f"Detected container '{format_name or 'unknown'}' is not MP4/MOV.",
        )

    streams: list[dict[str, Any]] = payload.get("streams") or []
    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    if not video_stream:
        raise AppError(
            status_code=422,
            code="NO_VIDEO_STREAM",
            message="Media file does not contain a valid video stream.",
        )
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    duration_raw = fmt.get("duration") or video_stream.get("duration")
    if duration_raw is None:
        raise AppError(
            status_code=422,
            code="MISSING_DURATION",
            message="Could not determine positive video duration from media file.",
        )
    try:
        duration_sec = float(duration_raw)
    except (TypeError, ValueError) as exc:
        raise AppError(
            status_code=422,
            code="MISSING_DURATION",
            message="Could not determine positive video duration from media file.",
        ) from exc

    duration_ms = int(round(duration_sec * 1000))
    if duration_ms <= 0:
        raise AppError(
            status_code=422,
            code="INVALID_DURATION",
            message="Video duration must be greater than 0 ms.",
        )

    width_px = int(video_stream.get("width") or 0)
    height_px = int(video_stream.get("height") or 0)
    if width_px <= 0 or height_px <= 0:
        raise AppError(
            status_code=422,
            code="INVALID_RESOLUTION",
            message="Video stream has invalid resolution dimensions.",
        )

    fps = _parse_fps(video_stream.get("avg_frame_rate") or video_stream.get("r_frame_rate"))
    return MediaMetadata(
        media_format=format_name,
        video_codec=str(video_stream.get("codec_name") or "unknown"),
        audio_codec=str(audio_stream.get("codec_name")) if audio_stream else None,
        duration_ms=duration_ms,
        width_px=width_px,
        height_px=height_px,
        fps=fps,
    )


def find_duplicate_edits(
    db: Session,
    sha256: str,
    edit: EditVersion,
) -> list[uuid.UUID]:
    stmt = (
        select(EditVersion.id)
        .join(ContentProject, ContentProject.id == EditVersion.project_id)
        .where(
            EditVersion.file_sha256 == sha256,
            EditVersion.id != edit.id,
            ContentProject.is_demo == edit.project.is_demo,
        )
    )
    return list(db.scalars(stmt).all())


def _apply_media_to_edit(
    db: Session,
    edit: EditVersion,
    *,
    original_filename: str,
    stored_path: Path,
    storage_mode: str,
    sha256: str,
    size_bytes: int,
    meta: MediaMetadata,
) -> EditVersion:
    edit.original_filename = original_filename
    edit.media_path = str(stored_path)
    edit.media_storage_mode = storage_mode
    edit.file_sha256 = sha256
    edit.file_size_bytes = size_bytes
    edit.media_format = meta.media_format
    edit.video_codec = meta.video_codec
    edit.audio_codec = meta.audio_codec
    edit.duration_ms = meta.duration_ms
    edit.width_px = meta.width_px
    edit.height_px = meta.height_px
    edit.fps = meta.fps
    db.add(edit)
    db.commit()
    db.refresh(edit)
    return edit


def ingest_local_path(
    db: Session,
    settings: Settings,
    edit: EditVersion,
    *,
    local_path: str,
    storage_mode: str,
    allow_duplicate: bool,
) -> tuple[EditVersion, bool, list[uuid.UUID]]:
    raw = Path(local_path).expanduser()
    if not raw.exists() or not raw.is_file():
        raise AppError(
            status_code=422,
            code="MEDIA_NOT_FOUND",
            message="Specified local media path does not exist or is not a regular file.",
        )
    if raw.is_symlink():
        raise AppError(
            status_code=422,
            code="SYMLINK_REJECTED",
            message="Symlinked media paths are rejected for local security.",
        )

    resolved = raw.resolve(strict=True)
    validate_extension(resolved.name)
    size_bytes = resolved.stat().st_size
    if size_bytes <= 0:
        raise AppError(status_code=422, code="EMPTY_FILE", message="Media file is empty (0 bytes).")
    if size_bytes > settings.MAX_UPLOAD_SIZE_BYTES:
        raise AppError(
            status_code=422,
            code="FILE_TOO_LARGE",
            message=f"File exceeds maximum allowed size ({settings.MAX_UPLOAD_SIZE_BYTES} bytes).",
        )

    sha256 = compute_sha256_readonly(resolved)
    matching = find_duplicate_edits(db, sha256, edit)
    if matching and not allow_duplicate:
        raise AppError(
            status_code=409,
            code="DUPLICATE_MEDIA",
            message="Identical video (matching SHA-256) already exists in workspace.",
            details=[{"matching_edit_id": str(mid)} for mid in matching],
        )

    meta = inspect_media_with_ffprobe(resolved, settings)
    safe_name = sanitize_filename(resolved.name)

    final_path = resolved
    if storage_mode == "managed_copy":
        media_dir = settings.resolve_path(settings.MEDIA_STORAGE_DIR) / str(edit.id)
        media_dir.mkdir(parents=True, exist_ok=True)
        dest = media_dir / f"{sha256[:12]}_{safe_name}"
        if not dest.exists():
            shutil.copyfile(resolved, dest)
            os.chmod(dest, 0o444)
        final_path = dest

    updated = _apply_media_to_edit(
        db,
        edit,
        original_filename=safe_name,
        stored_path=final_path,
        storage_mode=storage_mode,
        sha256=sha256,
        size_bytes=size_bytes,
        meta=meta,
    )
    return updated, bool(matching), matching


async def ingest_uploaded_file(
    db: Session,
    settings: Settings,
    edit: EditVersion,
    *,
    upload: UploadFile,
    allow_duplicate: bool,
) -> tuple[EditVersion, bool, list[uuid.UUID]]:
    raw_filename = upload.filename or ""
    safe_name = sanitize_filename(raw_filename)
    validate_extension(safe_name)

    tmp_dir = settings.resolve_path(settings.DERIVED_CACHE_DIR) / ".tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    tmp_path = tmp_dir / f"upload_{uuid.uuid4().hex}_{safe_name}"

    digest = hashlib.sha256()
    size_bytes = 0
    try:
        with tmp_path.open("wb") as out:
            while True:
                chunk = await upload.read(CHUNK_SIZE)
                if not chunk:
                    break
                size_bytes += len(chunk)
                if size_bytes > settings.MAX_UPLOAD_SIZE_BYTES:
                    raise AppError(
                        status_code=422,
                        code="FILE_TOO_LARGE",
                        message=(
                            "Upload exceeds maximum allowed size "
                            f"({settings.MAX_UPLOAD_SIZE_BYTES} bytes)."
                        ),
                    )
                digest.update(chunk)
                out.write(chunk)

        if size_bytes <= 0:
            raise AppError(
                status_code=422,
                code="EMPTY_FILE",
                message="Uploaded file is empty (0 bytes).",
            )

        sha256 = digest.hexdigest()
        matching = find_duplicate_edits(db, sha256, edit)
        if matching and not allow_duplicate:
            raise AppError(
                status_code=409,
                code="DUPLICATE_MEDIA",
                message="Identical video (matching SHA-256) already exists in workspace.",
                details=[{"matching_edit_id": str(mid)} for mid in matching],
            )

        meta = inspect_media_with_ffprobe(tmp_path, settings)
        media_dir = settings.resolve_path(settings.MEDIA_STORAGE_DIR) / str(edit.id)
        media_dir.mkdir(parents=True, exist_ok=True)
        dest = media_dir / f"{sha256[:12]}_{safe_name}"
        if dest.exists():
            tmp_path.unlink(missing_ok=True)
        else:
            shutil.move(str(tmp_path), str(dest))
            os.chmod(dest, 0o444)

        updated = _apply_media_to_edit(
            db,
            edit,
            original_filename=safe_name,
            stored_path=dest,
            storage_mode="managed_copy",
            sha256=sha256,
            size_bytes=size_bytes,
            meta=meta,
        )
        return updated, bool(matching), matching
    finally:
        await upload.close()
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)


def parse_byte_range(range_header: str, file_size: int) -> tuple[int, int]:
    """Parse HTTP Range: bytes=start-end strictly; raise 416-mapped AppError on invalid range."""
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", range_header.strip())
    if not match:
        raise AppError(status_code=416, code="INVALID_RANGE", message="Malformed Range header.")
    start_s, end_s = match.groups()
    if not start_s and not end_s:
        raise AppError(status_code=416, code="INVALID_RANGE", message="Empty Range bounds.")

    if start_s == "":
        suffix_len = int(end_s)
        if suffix_len <= 0:
            raise AppError(
                status_code=416,
                code="INVALID_RANGE",
                message="Invalid suffix byte length.",
            )
        start = max(0, file_size - suffix_len)
        end = file_size - 1
    else:
        start = int(start_s)
        end = int(end_s) if end_s else file_size - 1

    if start >= file_size or end < start:
        raise AppError(
            status_code=416,
            code="RANGE_NOT_SATISFIABLE",
            message="Byte range out of bounds.",
        )
    end = min(end, file_size - 1)
    return start, end
