"""Pydantic schemas for Sprint 5 Recommendations & Experiments (FR-016, FR-017)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.cohorts import CohortMetricKey
from app.schemas.publications import PlatformType

DecisionStatus = Literal["proposed", "accepted", "modified", "rejected", "deferred"]
ExperimentStatus = Literal["draft", "running", "awaiting_data", "evaluated", "cancelled"]
VerdictType = Literal["supported", "refuted", "inconclusive"]
ObservedDirection = Literal["improved", "worsened", "no_change", "unavailable"]
EvidenceStrength = Literal["insufficient", "weak", "moderate"]


class RecommendationGenerateRequest(BaseModel):
    workspace: Literal["personal", "demo"] = "personal"
    comparison_run_id: uuid.UUID
    edit_version_id: uuid.UUID | None = None
    publication_id: uuid.UUID | None = None


class RecommendationDecisionRequest(BaseModel):
    decision_status: Literal["accepted", "modified", "rejected", "deferred"]
    decision_notes: str | None = Field(default=None, max_length=1000)


class RecommendationOut(BaseModel):
    id: uuid.UUID
    workspace: Literal["personal", "demo"]
    comparison_run_id: uuid.UUID | None = None
    edit_version_id: uuid.UUID
    publication_id: uuid.UUID | None = None
    category: str
    title: str
    observation: str
    recommended_action: str
    target_metric: CohortMetricKey
    estimated_effort_minutes: int | None = None
    selection_rules: dict[str, Any]
    evidence_links: list[dict[str, Any]]
    uncertainty_note: str
    decision_status: DecisionStatus
    decision_notes: str | None = None
    decided_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class ExperimentCreateRequest(BaseModel):
    workspace: Literal["personal", "demo"] = "personal"
    recommendation_id: uuid.UUID | None = None
    baseline_edit_id: uuid.UUID | None = None
    revised_edit_id: uuid.UUID | None = None
    baseline_comparison_id: uuid.UUID | None = None
    title: str = Field(min_length=3, max_length=200)
    hypothesis_statement: str = Field(min_length=5, max_length=2000)
    intended_change: str = Field(min_length=3, max_length=1000)
    primary_metric: CohortMetricKey = "follower_conversion_rate_pct"
    expected_direction: Literal["increase", "decrease"] = "increase"
    baseline_value: float | None = None
    platform: PlatformType = "youtube_shorts"
    eligibility_criteria: dict[str, Any] = Field(default_factory=dict)
    observation_window_hours: int = Field(default=48)
    tolerance_hours: float = Field(default=12.0, ge=0.0, le=72.0)
    min_evidence_count: int = Field(default=3, ge=1, le=100)
    practical_effect_threshold: float | None = Field(default=0.25, ge=0.0)
    stopping_rule: str = Field(
        default=(
            "Evaluate at fixed observation_window_hours +/- tolerance; "
            "keep inconclusive if N < min_evidence_count."
        ),
        min_length=5,
        max_length=500,
    )
    launch_immediately: bool = False


class ExperimentUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    hypothesis_statement: str | None = Field(default=None, min_length=5, max_length=2000)
    intended_change: str | None = Field(default=None, min_length=3, max_length=1000)
    revised_edit_id: uuid.UUID | None = None
    actual_changes_made: str | None = Field(default=None, max_length=2000)
    linked_publication_ids: list[uuid.UUID] | None = None
    deviations_note: str | None = Field(default=None, max_length=1000)
    suggestion_implemented: bool | None = None


class ExperimentEvaluateRequest(BaseModel):
    override_verdict: VerdictType | None = None
    evaluator_note: str | None = Field(default=None, max_length=1000)


class ExperimentOutcomeOut(BaseModel):
    id: uuid.UUID
    experiment_id: uuid.UUID
    evaluation_version: int
    verdict: VerdictType
    observed_direction: ObservedDirection
    evidence_strength: EvidenceStrength
    baseline_value: float | None = None
    revised_value: float | None = None
    absolute_delta: float | None = None
    relative_change_pct: float | None = None
    uncertainty_note: str
    confounders_detected: list[dict[str, Any]]
    input_snapshot_revisions: dict[str, Any]
    is_stale: bool
    stale_reason: str | None = None
    sample_size_baseline: int
    sample_size_revised: int
    evaluated_at: datetime


class ExperimentOut(BaseModel):
    id: uuid.UUID
    workspace: Literal["personal", "demo"]
    recommendation_id: uuid.UUID | None = None
    baseline_edit_id: uuid.UUID | None = None
    revised_edit_id: uuid.UUID | None = None
    baseline_comparison_id: uuid.UUID | None = None
    title: str
    hypothesis_statement: str
    intended_change: str
    primary_metric: CohortMetricKey
    expected_direction: Literal["increase", "decrease"]
    baseline_value: float | None = None
    eligibility_criteria: dict[str, Any]
    observation_window_hours: int
    tolerance_hours: float
    min_evidence_count: int
    practical_effect_threshold: float | None = None
    stopping_rule: str
    plan_version: int
    locked_plan: dict[str, Any] | None = None
    plan_locked_at: datetime | None = None
    actual_changes_made: str | None = None
    linked_publication_ids: list[uuid.UUID]
    deviations_note: str | None = None
    suggestion_implemented: bool | None = None
    status: ExperimentStatus
    latest_outcome: ExperimentOutcomeOut | None = None
    outcomes: list[ExperimentOutcomeOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
