from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.services.media_service import compute_sha256_readonly


def _create_project_and_edit(client: TestClient, title: str) -> tuple[str, str, str]:
    proj = client.post(
        "/api/v1/projects",
        json={"title": title, "topic_tag": "demo", "primary_language": "en"},
    ).json()
    detail = client.get(f"/api/v1/projects/{proj['id']}").json()
    return proj["id"], proj["slug"], detail["edits"][0]["id"]


def test_tst_priv_001_mp4_mov_ingest_hash_and_stream(
    client: TestClient,
    sample_media_dir: Path,
) -> None:
    # 1. Local MP4 reference_readonly preserves original hash & mtime bit-for-bit (TST-PRIV-001)
    mp4_path = sample_media_dir / "sample_reel.mp4"
    orig_sha = compute_sha256_readonly(mp4_path)
    orig_mtime = mp4_path.stat().st_mtime_ns

    p1_id, p1_slug, e1_id = _create_project_and_edit(client, "MP4 Reference Project")
    resp = client.post(
        f"/api/v1/edits/{e1_id}/media",
        json={"local_path": str(mp4_path), "media_storage_mode": "reference_readonly"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["duplicate_detected"] is False
    ev = body["edit_version"]
    assert ev["file_sha256"] == orig_sha
    assert ev["width_px"] == 720
    assert ev["height_px"] == 1280
    assert ev["video_codec"] == "h264"
    assert ev["audio_codec"] == "aac"
    assert 1900 <= ev["duration_ms"] <= 2200

    # Byte-range streaming check (206 Partial Content)
    stream_full = client.get(f"/api/v1/edits/{e1_id}/media/stream")
    assert stream_full.status_code == 200
    assert stream_full.headers["accept-ranges"] == "bytes"
    assert len(stream_full.content) == ev["file_size_bytes"]

    stream_range = client.get(
        f"/api/v1/edits/{e1_id}/media/stream",
        headers={"Range": "bytes=0-1023"},
    )
    assert stream_range.status_code == 206
    assert stream_range.headers["content-range"].startswith("bytes 0-1023/")
    assert len(stream_range.content) == 1024

    # Out-of-bounds byte range -> 416
    bad_range = client.get(
        f"/api/v1/edits/{e1_id}/media/stream",
        headers={"Range": "bytes=999999999-"},
    )
    assert bad_range.status_code == 416

    # Duplicate detection blocks re-upload unless allow_duplicate=true
    _, _, e2_id = _create_project_and_edit(client, "Duplicate Check Project")
    dup_resp = client.post(
        f"/api/v1/edits/{e2_id}/media",
        json={"local_path": str(mp4_path), "media_storage_mode": "reference_readonly"},
    )
    assert dup_resp.status_code == 409
    assert dup_resp.json()["error"]["code"] == "DUPLICATE_MEDIA"

    # Multipart MOV upload (untrusted upload -> managed read-only copy)
    mov_path = sample_media_dir / "sample_davinci.mov"
    with mov_path.open("rb") as fh:
        up_resp = client.post(
            f"/api/v1/edits/{e2_id}/media/upload",
            files={"file": ("davinci_export.mov", fh, "video/quicktime")},
        )
    assert up_resp.status_code == 200
    mov_ev = up_resp.json()["edit_version"]
    assert mov_ev["width_px"] == 1080
    assert mov_ev["height_px"] == 1920
    assert mov_ev["media_storage_mode"] == "managed_copy"

    # Delete p1 and verify external original mp4_path is untouched (TST-PRIV-001)
    del_resp = client.delete(
        f"/api/v1/projects/{p1_id}",
        headers={"X-Confirm-Delete": f"DELETE {p1_slug}"},
    )
    assert del_resp.status_code == 200
    assert mp4_path.exists()
    assert compute_sha256_readonly(mp4_path) == orig_sha
    assert mp4_path.stat().st_mtime_ns == orig_mtime


def test_reject_unsupported_empty_and_malformed_files(
    client: TestClient,
    sample_media_dir: Path,
) -> None:
    _, _, e_id = _create_project_and_edit(client, "Bad Media Rejection")

    # 1. Unsupported extension (.txt)
    with (sample_media_dir / "notes.txt").open("rb") as fh:
        r_txt = client.post(
            f"/api/v1/edits/{e_id}/media/upload",
            files={"file": ("notes.txt", fh, "text/plain")},
        )
    assert r_txt.status_code == 422
    assert r_txt.json()["error"]["code"] == "UNSUPPORTED_EXTENSION"

    # 2. Empty 0-byte .mp4
    with (sample_media_dir / "empty.mp4").open("rb") as fh:
        r_empty = client.post(
            f"/api/v1/edits/{e_id}/media/upload",
            files={"file": ("empty.mp4", fh, "video/mp4")},
        )
    assert r_empty.status_code == 422
    assert r_empty.json()["error"]["code"] == "EMPTY_FILE"

    # 3. Malformed .mp4 (text bytes disguised as .mp4)
    with (sample_media_dir / "corrupt.mp4").open("rb") as fh:
        r_corrupt = client.post(
            f"/api/v1/edits/{e_id}/media/upload",
            files={"file": ("corrupt.mp4", fh, "video/mp4")},
        )
    assert r_corrupt.status_code == 422
    assert r_corrupt.json()["error"]["code"] == "INVALID_MEDIA_FILE"
