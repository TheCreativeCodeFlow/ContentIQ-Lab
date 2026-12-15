from __future__ import annotations

from pathlib import Path

import pytest

from app.core.errors import AppError
from app.services.media_service import (
    compute_sha256_readonly,
    parse_byte_range,
    sanitize_filename,
    validate_extension,
)


def test_sanitize_filename() -> None:
    assert sanitize_filename("../../evil dir/my reel (v1).mov") == "my_reel_v1_.mov"
    assert sanitize_filename("...") == "video.mp4"


def test_validate_extension() -> None:
    assert validate_extension("demo.MP4") == ".mp4"
    assert validate_extension("resolve_export.mov") == ".mov"
    with pytest.raises(AppError) as exc:
        validate_extension("malware.exe")
    assert exc.value.status_code == 422


def test_parse_byte_range() -> None:
    assert parse_byte_range("bytes=0-99", 1000) == (0, 99)
    assert parse_byte_range("bytes=500-", 1000) == (500, 999)
    assert parse_byte_range("bytes=-100", 1000) == (900, 999)

    for bad in ("bytes=1000-1005", "bytes=500-200", "items=0-10", "bytes=-0"):
        with pytest.raises(AppError) as exc:
            parse_byte_range(bad, 1000)
        assert exc.value.status_code == 416


def test_compute_sha256_readonly_preserves_file(tmp_path: Path) -> None:
    f = tmp_path / "clip.mp4"
    f.write_bytes(b"deterministic-media-bytes")
    stat_before = f.stat()
    h1 = compute_sha256_readonly(f)
    h2 = compute_sha256_readonly(f)
    stat_after = f.stat()
    assert h1 == h2
    assert len(h1) == 64
    assert stat_before.st_mtime_ns == stat_after.st_mtime_ns
