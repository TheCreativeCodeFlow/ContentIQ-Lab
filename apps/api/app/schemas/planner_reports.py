"""Pydantic schemas for Sprint 5 Weekly Planner & Portable Reports (FR-018, FR-019)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

TaskType = Literal["production", "packaging", "experiment", "review", "other"]
TaskStatus = Literal["scheduled", "unscheduled", "in_progress", "completed", "carried_over"]


class WeeklyPlanUpdateRequest(BaseModel):
    workspace: Literal["personal", "demo"] = "personal"
    week_start_date: date
    timezone: str = Field(default="UTC", max_length=64)
    budget_minutes: int = Field(ge=0, le=10080)
    availability_json: dict[str, Any] | None = None
    notes: str | None = Field(default=None, max_length=2000)


class PlannedTaskCreateRequest(BaseModel):
    workspace: Literal["personal", "demo"] = "personal"
    week_start_date: date
    timezone: str = Field(default="UTC", max_length=64)
    task_type: TaskType = "production"
    title: str = Field(min_length=2, max_length=200)
    scheduled_date: date | None = None
    priority: int = Field(default=3, ge=1, le=5)
    estimated_minutes: int = Field(ge=0, le=2400)
    actual_minutes: int | None = Field(default=None, ge=0, le=2400)
    status: Literal["scheduled", "unscheduled", "in_progress", "completed"] | None = None
    project_id: uuid.UUID | None = None
    edit_version_id: uuid.UUID | None = None
    experiment_id: uuid.UUID | None = None
    publication_id: uuid.UUID | None = None
    notes: str | None = Field(default=None, max_length=1000)


class PlannedTaskUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    task_type: TaskType | None = None
    scheduled_date: date | None = None
    clear_scheduled_date: bool = False
    priority: int | None = Field(default=None, ge=1, le=5)
    estimated_minutes: int | None = Field(default=None, ge=0, le=2400)
    actual_minutes: int | None = Field(default=None, ge=0, le=2400)
    status: TaskStatus | None = None
    notes: str | None = Field(default=None, max_length=1000)


class PlannedTaskCarryOverRequest(BaseModel):
    target_week_start_date: date
    target_scheduled_date: date | None = None
    target_timezone: str | None = Field(default=None, max_length=64)


class PlannedTaskOut(BaseModel):
    id: uuid.UUID
    weekly_plan_id: uuid.UUID
    project_id: uuid.UUID | None = None
    edit_version_id: uuid.UUID | None = None
    experiment_id: uuid.UUID | None = None
    publication_id: uuid.UUID | None = None
    resolved_edit_version_id: uuid.UUID | None = None
    task_type: TaskType
    title: str
    scheduled_date: date | None = None
    priority: int
    estimated_minutes: int
    actual_minutes: int | None = None
    status: TaskStatus
    carry_over_from_task_id: uuid.UUID | None = None
    notes: str | None = None
    sort_order: int
    is_dedup_shadowed: bool = False
    dedup_note: str | None = None
    created_at: datetime
    updated_at: datetime


class BudgetComplianceOut(BaseModel):
    budget_minutes: int
    zero_capacity_week: bool
    raw_allocated_minutes: int
    dedup_allocated_minutes: int
    shared_edit_dedup_savings_minutes: int
    remaining_minutes: int
    over_budget: bool
    excess_minutes: int
    actual_logged_minutes: int
    completed_tasks_count: int
    total_active_tasks_count: int
    scheduled_minutes: int
    unscheduled_minutes: int
    overrun_warning: str | None = None
    dedup_explanation: str


class WeeklyPlanOut(BaseModel):
    id: uuid.UUID
    workspace: Literal["personal", "demo"]
    week_start_date: date
    week_end_date: date
    timezone: str
    budget_minutes: int
    availability_json: dict[str, Any]
    notes: str | None = None
    compliance: BudgetComplianceOut
    tasks: list[PlannedTaskOut]
    created_at: datetime
    updated_at: datetime


class PortableReportProjectSection(BaseModel):
    project_id: uuid.UUID
    title: str
    topic_tag: str
    primary_language: str
    status: str
    edit_count: int
    total_logged_production_minutes: int
    edits: list[dict[str, Any]]
    publications: list[dict[str, Any]]
    experiments: list[dict[str, Any]]


class PortableProjectReportOut(BaseModel):
    report_schema_version: str = "sprint5-report-v1"
    generated_at: datetime
    workspace: Literal["personal", "demo"]
    privacy_mode: Literal["sanitized", "with_internal_paths"]
    outbound_network_calls: int = 0
    project: PortableReportProjectSection
    cohort_comparisons: list[dict[str, Any]]
    warnings: list[str]


class PortableWeeklyReportOut(BaseModel):
    report_schema_version: str = "sprint5-report-v1"
    generated_at: datetime
    workspace: Literal["personal", "demo"]
    week_start_date: date
    week_end_date: date
    timezone: str
    privacy_mode: Literal["sanitized", "with_internal_paths"]
    outbound_network_calls: int = 0
    weekly_plan: WeeklyPlanOut
    analytics_summary: dict[str, Any]
    recent_comparisons: list[dict[str, Any]]
    experiments_summary: list[dict[str, Any]]
    warnings: list[str]
