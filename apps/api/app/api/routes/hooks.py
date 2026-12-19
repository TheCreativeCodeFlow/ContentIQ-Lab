"""Sprint 3 routes for explainable opening hook diagnostics (FR-010)."""

from __future__ import annotations

import uuid
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.routes.analysis import _get_edit_or_404
from app.core.errors import AppError
from app.db.models import HookAnalysis, HookSuggestion, Transcript
from app.db.session import get_db
from app.schemas.hooks import HookAnalysisResponse, HookSuggestionOut
from app.services.hook_analyzer import analyze_opening_hook
from app.services.transcription.persistence import latest_technical_observations_for_edit

router = APIRouter()


def _serialize_hook(row: HookAnalysis) -> HookAnalysisResponse:
    cats = list((row.categories_json or {}).get("primary_categories") or [row.hook_label])
    return HookAnalysisResponse(
        id=row.id,
        edit_version_id=row.edit_version_id,
        transcript_id=row.transcript_id,
        transcript_revision=row.transcript_revision,
        is_outdated=row.is_outdated,
        window_start_ms=row.window_start_ms,
        window_end_ms=row.window_end_ms,
        hook_label=row.hook_label,
        categories=cats,
        opening_text=row.opening_text,
        initial_silence_ms=row.initial_silence_ms,
        opening_cuts_count=row.opening_cuts_count,
        has_timing_uncertainty=row.has_timing_uncertainty,
        rationale=row.rationale,
        categories_json=row.categories_json,
        suggestions=[HookSuggestionOut.model_validate(s) for s in row.suggestions],
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


@router.post(
    "/edits/{edit_id}/hooks/analyze",
    tags=["Technical & Speech Analysis"],
    response_model=HookAnalysisResponse,
)
def run_hook_diagnostics(edit_id: UUID, db: Session = Depends(get_db)) -> HookAnalysisResponse:
    _get_edit_or_404(db, edit_id)
    tx = db.scalar(
        select(Transcript)
        .options(selectinload(Transcript.segments))
        .where(Transcript.edit_version_id == edit_id, Transcript.is_current.is_(True))
        .limit(1)
    )
    obs = latest_technical_observations_for_edit(db, edit_id)
    result = analyze_opening_hook(
        transcript=tx,
        segments=list(tx.segments) if tx else [],
        observations=obs,
    )

    analysis = HookAnalysis(
        id=uuid.uuid4(),
        edit_version_id=edit_id,
        transcript_id=tx.id if tx else None,
        transcript_revision=tx.current_revision if tx else None,
        is_outdated=False,
        window_start_ms=result["window_start_ms"],
        window_end_ms=result["window_end_ms"],
        hook_label=result["hook_label"],
        categories_json=result["categories_json"],
        opening_text=result["opening_text"],
        initial_silence_ms=result["initial_silence_ms"],
        opening_cuts_count=result["opening_cuts_count"],
        has_timing_uncertainty=result["has_timing_uncertainty"],
        rationale=result["rationale"],
    )
    db.add(analysis)
    db.flush()

    for sug in result["suggestions"]:
        db.add(
            HookSuggestion(
                id=uuid.uuid4(),
                hook_analysis_id=analysis.id,
                rank_order=sug["rank_order"],
                suggested_hook_text=sug["suggested_hook_text"],
                mechanism_reason=sug["mechanism_reason"],
                evidence_refs=sug["evidence_refs"],
            )
        )
    db.commit()

    saved = db.scalar(
        select(HookAnalysis)
        .options(selectinload(HookAnalysis.suggestions))
        .where(HookAnalysis.id == analysis.id)
    )
    assert saved is not None
    return _serialize_hook(saved)


@router.get(
    "/edits/{edit_id}/hooks",
    tags=["Technical & Speech Analysis"],
    response_model=HookAnalysisResponse,
)
def get_latest_hook_diagnostics(
    edit_id: UUID, db: Session = Depends(get_db)
) -> HookAnalysisResponse:
    _get_edit_or_404(db, edit_id)
    row = db.scalar(
        select(HookAnalysis)
        .options(selectinload(HookAnalysis.suggestions))
        .where(HookAnalysis.edit_version_id == edit_id)
        .order_by(HookAnalysis.created_at.desc())
        .limit(1)
    )
    if row is None:
        raise AppError(
            status_code=404,
            code="HOOK_ANALYSIS_NOT_FOUND",
            message="No opening hook diagnostic has been computed for this edit version yet.",
        )
    return _serialize_hook(row)
