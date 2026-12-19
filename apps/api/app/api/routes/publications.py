"""Sprint 4 routes for publications, metric snapshots, CSV dry-run/commit, and KPI analytics."""

from __future__ import annotations

import json
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Header, Query, UploadFile
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import AppError
from app.db.models import EditVersion, ImportBatch, Publication
from app.db.session import get_db
from app.schemas.publications import (
    AnalyticsSummaryResponse,
    CsvCommitRequest,
    CsvCommitResponse,
    CsvSourceFormat,
    CsvValidationResponse,
    PublicationCreate,
    PublicationDetailOut,
    PublicationOut,
    PublicationUpdate,
    SnapshotCreate,
    SnapshotIngestResult,
)
from app.services.csv_import_service import (
    MAX_CSV_BYTES,
    cancel_csv_preview,
    canonical_template_csv,
    commit_validated_csv,
    purge_expired_csv_previews,
    validate_csv_dry_run,
)
from app.services.metrics_calculator import AGE_TOLERANCE_DEFAULT_HOURS
from app.services.publication_service import (
    build_analytics_summary,
    create_publication,
    get_publication_detail,
    ingest_snapshot_atomic,
    publication_to_out,
    update_publication,
)

router = APIRouter()


@router.get("/publications", tags=["Publications & Metrics"], response_model=list[PublicationOut])
def list_publications(
    workspace: Literal["personal", "demo"] = Query(default="personal"),
    edit_version_id: UUID | None = Query(default=None),
    platform: Literal["all", "instagram_reels", "youtube_shorts"] = Query(default="all"),
    status: Literal["active", "archived", "all"] = Query(default="active"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[PublicationOut]:
    is_demo = workspace == "demo"
    q = (
        select(Publication)
        .options(selectinload(Publication.edit_version).selectinload(EditVersion.project))
        .where(Publication.is_demo.is_(is_demo))
        .order_by(Publication.published_at.desc())
        .limit(limit)
        .offset(offset)
    )
    if edit_version_id is not None:
        q = q.where(Publication.edit_version_id == edit_version_id)
    if platform in ("instagram_reels", "youtube_shorts"):
        q = q.where(Publication.platform == platform)
    if status in ("active", "archived"):
        q = q.where(Publication.status == status)
    rows = list(db.scalars(q).all())
    return [publication_to_out(db, r) for r in rows]


@router.post(
    "/publications",
    tags=["Publications & Metrics"],
    status_code=201,
    response_model=PublicationOut,
)
def post_publication(payload: PublicationCreate, db: Session = Depends(get_db)) -> PublicationOut:
    return create_publication(db, payload)


@router.get(
    "/publications/{publication_id}",
    tags=["Publications & Metrics"],
    response_model=PublicationDetailOut,
)
def get_publication(publication_id: UUID, db: Session = Depends(get_db)) -> PublicationDetailOut:
    return get_publication_detail(db, publication_id)


@router.patch(
    "/publications/{publication_id}",
    tags=["Publications & Metrics"],
    response_model=PublicationOut,
)
def patch_publication(
    publication_id: UUID,
    payload: PublicationUpdate,
    db: Session = Depends(get_db),
) -> PublicationOut:
    return update_publication(db, publication_id, payload)


@router.post(
    "/publications/{publication_id}/snapshots",
    tags=["Publications & Metrics"],
    response_model=SnapshotIngestResult,
)
def post_publication_snapshot(
    publication_id: UUID,
    payload: SnapshotCreate,
    db: Session = Depends(get_db),
) -> SnapshotIngestResult:
    return ingest_snapshot_atomic(db, publication_id=publication_id, payload=payload)


@router.get("/imports/csv/template", tags=["Publications & Metrics"])
def download_csv_template() -> PlainTextResponse:
    return PlainTextResponse(
        content=canonical_template_csv(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="contentiq-canonical-metrics-template.csv"'
        },
    )


@router.post(
    "/imports/csv/validate",
    tags=["Publications & Metrics"],
    response_model=CsvValidationResponse,
)
async def validate_csv_import(
    source_format: CsvSourceFormat = Form(default="canonical_csv"),
    file: UploadFile | None = File(default=None),
    csv_text: str | None = Form(default=None),
    column_mapping: str | None = Form(default=None),
    db: Session = Depends(get_db),
) -> CsvValidationResponse:
    raw_bytes = b""
    filename: str | None = None
    if file is not None:
        filename = file.filename
        chunks: list[bytes] = []
        total = 0
        try:
            while True:
                chunk = await file.read(65536)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_CSV_BYTES:
                    raise AppError(
                        status_code=422,
                        code="CSV_SIZE_EXCEEDED",
                        message=(
                            f"CSV exceeds maximum allowed size of "
                            f"{MAX_CSV_BYTES // (1024 * 1024)} MiB."
                        ),
                    )
                chunks.append(chunk)
        finally:
            await file.close()
        raw_bytes = b"".join(chunks)
    elif csv_text is not None:
        raw_bytes = csv_text.encode("utf-8")
        filename = "pasted_input.csv"
    else:
        raise AppError(
            status_code=422,
            code="CSV_INPUT_MISSING",
            message="Supply either an uploaded CSV file or pasted csv_text.",
        )

    parsed_map: dict[str, str] | None = None
    if column_mapping and column_mapping.strip():
        try:
            raw_map = json.loads(column_mapping)
            if not isinstance(raw_map, dict):
                raise ValueError("column_mapping must be a JSON object")
            parsed_map = {str(k): str(v) for k, v in raw_map.items()}
        except Exception as exc:
            raise AppError(
                status_code=422,
                code="INVALID_COLUMN_MAPPING_JSON",
                message=f"column_mapping JSON invalid: {exc}",
            ) from exc

    return validate_csv_dry_run(
        db,
        raw_bytes=raw_bytes,
        filename=filename,
        source_format=source_format,
        column_mapping=parsed_map,
    )


@router.post(
    "/imports/csv/commit",
    tags=["Publications & Metrics"],
    response_model=CsvCommitResponse,
)
def commit_csv_import(
    payload: CsvCommitRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
) -> CsvCommitResponse:
    return commit_validated_csv(db, payload=payload, idempotency_key=idempotency_key)


@router.delete("/imports/csv/preview/{validation_token}", tags=["Publications & Metrics"])
def delete_csv_preview(validation_token: str, db: Session = Depends(get_db)) -> dict[str, object]:
    return cancel_csv_preview(db, validation_token)


@router.get("/imports", tags=["Publications & Metrics"])
def list_import_batches(
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    purge_expired_csv_previews(db)
    rows = list(
        db.scalars(select(ImportBatch).order_by(ImportBatch.created_at.desc()).limit(limit)).all()
    )
    return [
        {
            "id": str(r.id),
            "status": r.status,
            "source_format": r.source_format,
            "filename": r.filename,
            "rows_total": r.rows_total,
            "rows_inserted": r.rows_inserted,
            "rows_superseded": r.rows_superseded,
            "rows_skipped_dup": r.rows_skipped_dup,
            "rows_rejected": r.rows_rejected,
            "committed_at": r.committed_at.isoformat() if r.committed_at else None,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get(
    "/analytics/summary",
    tags=["Publications & Metrics"],
    response_model=AnalyticsSummaryResponse,
)
def get_analytics_summary(
    workspace: Literal["personal", "demo"] = Query(default="personal"),
    platform: Literal["all", "instagram_reels", "youtube_shorts"] = Query(default="all"),
    age_bucket_hours: int = Query(default=48),
    tolerance_hours: float = Query(default=AGE_TOLERANCE_DEFAULT_HOURS, ge=0.0, le=72.0),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> AnalyticsSummaryResponse:
    summary = build_analytics_summary(
        db,
        workspace=workspace,
        platform_filter=platform,
        age_bucket_hours=age_bucket_hours,
        tolerance_hours=tolerance_hours,
        date_from=date_from,
        date_to=date_to,
    )
    return AnalyticsSummaryResponse(**summary)
