"""Sprint 5 REST routes for Same-Age Cohort Comparison (FR-015)."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.db.models import ComparisonRun
from app.db.session import get_db
from app.schemas.cohorts import CohortComparisonRequest, ComparisonRunOut
from app.services.cohort_service import (
    comparison_row_to_out,
    list_comparison_runs,
    run_cohort_comparison,
)

router = APIRouter()


@router.post(
    "/comparisons/cohort", tags=["Cohorts"], status_code=201, response_model=ComparisonRunOut
)
def post_cohort_comparison(
    payload: CohortComparisonRequest, db: Session = Depends(get_db)
) -> ComparisonRunOut:
    return run_cohort_comparison(db, payload)


@router.get("/comparisons/cohort", tags=["Cohorts"])
def get_cohort_comparisons(
    workspace: Literal["personal", "demo"] = Query(default="personal"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    return list_comparison_runs(db, workspace=workspace, limit=limit, offset=offset)


@router.get(
    "/comparisons/cohort/{comparison_id}", tags=["Cohorts"], response_model=ComparisonRunOut
)
def get_cohort_comparison(comparison_id: UUID, db: Session = Depends(get_db)) -> ComparisonRunOut:
    row = db.get(ComparisonRun, comparison_id)
    if row is None:
        raise AppError(
            status_code=404,
            code="COMPARISON_NOT_FOUND",
            message="Cohort comparison run not found.",
        )
    return comparison_row_to_out(row)
