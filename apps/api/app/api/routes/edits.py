from __future__ import annotations

import mimetypes
from collections.abc import Iterator
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Header, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.db.models import EditVersion
from app.db.session import get_db
from app.schemas.edit import EditVersionOut
from app.schemas.media import MediaIngestRequest, MediaIngestResponse
from app.services.media_service import (
    CHUNK_SIZE,
    ingest_local_path,
    ingest_uploaded_file,
    parse_byte_range,
)

router = APIRouter()


def _get_edit_or_404(db: Session, edit_id: UUID) -> EditVersion:
    edit = db.get(EditVersion, edit_id)
    if edit is None:
        raise AppError(status_code=404, code="EDIT_NOT_FOUND", message="Edit version not found.")
    return edit


@router.get("/edits/{edit_id}", tags=["Projects & Media"], response_model=EditVersionOut)
def get_edit(edit_id: UUID, db: Session = Depends(get_db)) -> EditVersionOut:
    edit = _get_edit_or_404(db, edit_id)
    return EditVersionOut.model_validate(edit)


@router.post(
    "/edits/{edit_id}/media",
    tags=["Projects & Media"],
    response_model=MediaIngestResponse,
)
def ingest_media_from_local_path(
    edit_id: UUID,
    payload: MediaIngestRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MediaIngestResponse:
    edit = _get_edit_or_404(db, edit_id)
    updated, dup, matching_ids = ingest_local_path(
        db,
        settings,
        edit,
        local_path=payload.local_path,
        storage_mode=payload.media_storage_mode,
        allow_duplicate=payload.allow_duplicate,
    )
    return MediaIngestResponse(
        edit_version=EditVersionOut.model_validate(updated),
        duplicate_detected=dup,
        matching_edit_ids=matching_ids,
    )


@router.post(
    "/edits/{edit_id}/media/upload",
    tags=["Projects & Media"],
    response_model=MediaIngestResponse,
)
async def upload_media_file(
    edit_id: UUID,
    file: UploadFile = File(...),
    allow_duplicate: bool = Form(default=False),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MediaIngestResponse:
    edit = _get_edit_or_404(db, edit_id)
    updated, dup, matching_ids = await ingest_uploaded_file(
        db,
        settings,
        edit,
        upload=file,
        allow_duplicate=allow_duplicate,
    )
    return MediaIngestResponse(
        edit_version=EditVersionOut.model_validate(updated),
        duplicate_detected=dup,
        matching_edit_ids=matching_ids,
    )


def _iter_file_range(path: Path, start: int, end: int) -> Iterator[bytes]:
    remaining = end - start + 1
    with path.open("rb") as f:
        f.seek(start)
        while remaining > 0:
            chunk = f.read(min(CHUNK_SIZE, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk


@router.get("/edits/{edit_id}/media/stream", tags=["Projects & Media"])
def stream_edit_media(
    edit_id: UUID,
    range_header: str | None = Header(default=None, alias="Range"),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    edit = _get_edit_or_404(db, edit_id)
    if not edit.media_path:
        raise AppError(
            status_code=404,
            code="MEDIA_NOT_INGESTED",
            message="No media file linked to edit.",
        )
    media_file = Path(edit.media_path)
    if not media_file.exists() or not media_file.is_file():
        raise AppError(
            status_code=404,
            code="MEDIA_MISSING_ON_DISK",
            message="Linked media file is no longer present on local disk.",
        )

    file_size = media_file.stat().st_size
    guessed_type, _ = mimetypes.guess_type(media_file.name)
    content_type = guessed_type or (
        "video/quicktime" if media_file.suffix.lower() == ".mov" else "video/mp4"
    )

    if range_header:
        start, end = parse_byte_range(range_header, file_size)
        content_len = end - start + 1
        return StreamingResponse(
            _iter_file_range(media_file, start, end),
            status_code=206,
            media_type=content_type,
            headers={
                "Content-Range": f"bytes {start}-{end}/{file_size}",
                "Accept-Ranges": "bytes",
                "Content-Length": str(content_len),
                "Cache-Control": "no-store",
            },
        )

    return StreamingResponse(
        _iter_file_range(media_file, 0, file_size - 1),
        status_code=200,
        media_type=content_type,
        headers={
            "Accept-Ranges": "bytes",
            "Content-Length": str(file_size),
            "Cache-Control": "no-store",
        },
    )
