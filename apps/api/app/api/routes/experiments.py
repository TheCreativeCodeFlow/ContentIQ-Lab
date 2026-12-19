"""Sprint 5 REST routes for Recommendations & Experiments (FR-016, FR-017)."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.experiments import (
    ExperimentCreateRequest,
    ExperimentEvaluateRequest,
    ExperimentOut,
    ExperimentOutcomeOut,
    ExperimentUpdateRequest,
    RecommendationDecisionRequest,
    RecommendationGenerateRequest,
    RecommendationOut,
)
from app.services.experiment_service import (
    cancel_experiment,
    create_experiment,
    evaluate_experiment,
    generate_rule_recommendation,
    get_experiment_detail,
    launch_experiment,
    list_experiments,
    list_recommendations,
    record_recommendation_decision,
    update_experiment,
)

router = APIRouter()


@router.post(
    "/recommendations/generate",
    tags=["Recommendations"],
    status_code=201,
    response_model=RecommendationOut,
)
def post_generate_recommendation(
    payload: RecommendationGenerateRequest, db: Session = Depends(get_db)
) -> RecommendationOut:
    return generate_rule_recommendation(db, payload)


@router.get("/recommendations", tags=["Recommendations"])
def get_recommendations(
    workspace: Literal["personal", "demo"] = Query(default="personal"),
    decision_status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    return list_recommendations(
        db, workspace=workspace, decision_status=decision_status, limit=limit, offset=offset
    )


@router.post(
    "/recommendations/{recommendation_id}/decision",
    tags=["Comparisons & Experiments"],
    response_model=RecommendationOut,
)
def post_recommendation_decision(
    recommendation_id: UUID,
    payload: RecommendationDecisionRequest,
    db: Session = Depends(get_db),
) -> RecommendationOut:
    return record_recommendation_decision(db, recommendation_id=recommendation_id, payload=payload)


@router.get("/experiments", tags=["Comparisons & Experiments"])
def get_experiments(
    workspace: Literal["personal", "demo"] = Query(default="personal"),
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    return list_experiments(db, workspace=workspace, status=status, limit=limit, offset=offset)


@router.post(
    "/experiments",
    tags=["Comparisons & Experiments"],
    status_code=201,
    response_model=ExperimentOut,
)
def post_experiment(
    payload: ExperimentCreateRequest, db: Session = Depends(get_db)
) -> ExperimentOut:
    return create_experiment(db, payload)


@router.get(
    "/experiments/{experiment_id}",
    tags=["Comparisons & Experiments"],
    response_model=ExperimentOut,
)
def get_experiment(experiment_id: UUID, db: Session = Depends(get_db)) -> ExperimentOut:
    return get_experiment_detail(db, experiment_id)


@router.patch(
    "/experiments/{experiment_id}",
    tags=["Comparisons & Experiments"],
    response_model=ExperimentOut,
)
def patch_experiment(
    experiment_id: UUID,
    payload: ExperimentUpdateRequest,
    db: Session = Depends(get_db),
) -> ExperimentOut:
    return update_experiment(db, experiment_id, payload)


@router.post(
    "/experiments/{experiment_id}/launch",
    tags=["Comparisons & Experiments"],
    response_model=ExperimentOut,
)
def post_launch_experiment(experiment_id: UUID, db: Session = Depends(get_db)) -> ExperimentOut:
    return launch_experiment(db, experiment_id)


@router.post(
    "/experiments/{experiment_id}/cancel",
    tags=["Comparisons & Experiments"],
    response_model=ExperimentOut,
)
def post_cancel_experiment(experiment_id: UUID, db: Session = Depends(get_db)) -> ExperimentOut:
    return cancel_experiment(db, experiment_id)


@router.post(
    "/experiments/{experiment_id}/evaluate",
    tags=["Comparisons & Experiments"],
    response_model=ExperimentOutcomeOut,
)
def post_evaluate_experiment(
    experiment_id: UUID,
    payload: ExperimentEvaluateRequest,
    db: Session = Depends(get_db),
) -> ExperimentOutcomeOut:
    return evaluate_experiment(db, experiment_id, payload)
