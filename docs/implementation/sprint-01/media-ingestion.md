# Sprint 1 — Media Ingestion & Integrity Implementation

**Document Version:** 1.0.0  
**Date:** 2026-12-15  
**Scope:** Local `.mp4` and `.mov` ingestion, metadata extraction, duplicate detection, byte-range streaming, and original file preservation (`FR-004`, `NFR-003`, `TST-PRIV-001`).  

## 1. Ingestion Pipeline (`apps/api/app/services/media_service.py`)

1. **Extension & Size Validation:** Rejects extensions outside `{".mp4", ".mov"}` (`422 UNSUPPORTED_EXTENSION`), rejects `0-byte` uploads (`422 EMPTY_FILE`), rejects symlinks (`422 SYMLINK_REJECTED`), and enforces `MAX_UPLOAD_SIZE_BYTES` (`500 MiB` default, `422 FILE_TOO_LARGE`).
2. **Untrusted Container & Stream Inspection (`ffprobe`):**
   - Executed via `subprocess.run(..., shell=False, timeout=15)` with an explicit argument array (`-v error -print_format json -show_format -show_streams`).
   - Rejects spoofed `.mp4`/`.mov` files whose container is not MP4/MOV (`422 INVALID_MEDIA_FILE` / `UNSUPPORTED_MEDIA_CONTAINER`), files lacking a video stream (`422 NO_VIDEO_STREAM`), or invalid durations/dimensions.
   - Extracts `media_format`, `video_codec`, `audio_codec`, `duration_ms`, `width_px`, `height_px`, and `fps`.
3. **SHA-256 Hashing & Duplicate Detection:**
   - Computes 64-char SHA-256 streaming in `1 MiB` read-only chunks (`rb`).
   - Queries `edit_versions.file_sha256` within the active workspace (`is_demo`) to detect duplicates (`409 DUPLICATE_MEDIA` by default, or `duplicate_detected: true` when `allow_duplicate=true`).
4. **Original File Preservation:**
   - `reference_readonly`: opens original file read-only (`rb`), passes path read-only to `ffprobe`, never modifies permissions or bytes, and never deletes the external file during project deletion.
   - `managed_copy` / multipart upload: stages inside `data/derived/.tmp/`, validates via `ffprobe`, moves atomically to `data/media/{edit_id}/{sha[:12]}_{safe_name}`, and marks `chmod 0444`.
5. **Byte-Range Streaming (`GET /api/v1/edits/{edit_id}/media/stream`):**
   - Parses `Range: bytes=start-end` strictly, returning `206 Partial Content` with `Content-Range` and `Accept-Ranges: bytes`, or `416 RANGE_NOT_SATISFIABLE` for invalid ranges.
