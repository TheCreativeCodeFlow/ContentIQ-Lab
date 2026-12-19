"""Sprint 5 schema: active snapshot restoration index fix, cohorts, experiments, planner.

Revision ID: 20261219_0005
Revises: 20261219_0004
Create Date: 2026-12-19 12:25:00.000000
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261219_0005"
down_revision = "20261219_0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Fix Sprint 4 defect: allow A -> B -> A snapshot restoration while blocking active dupes
    op.drop_constraint("uq_ms_pub_bucket_payload_hash", "metric_snapshots", type_="unique")
    op.create_index(
        "uq_ms_active_pub_bucket_payload_hash",
        "metric_snapshots",
        ["publication_id", "age_bucket_hours", "row_payload_hash"],
        unique=True,
        postgresql_where=sa.text("is_active = true"),
    )

    op.create_table(
        "comparison_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "profile_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("creator_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column(
            "comparison_mode",
            sa.String(length=24),
            nullable=False,
            server_default="focal_post",
        ),
        sa.Column(
            "focal_publication_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("publications.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("goal", sa.String(length=32), nullable=False),
        sa.Column("primary_metric", sa.String(length=48), nullable=False),
        sa.Column("platform", sa.String(length=32), nullable=False),
        sa.Column("account_label", sa.String(length=120), nullable=True),
        sa.Column("age_bucket_hours", sa.Integer(), nullable=False, server_default="48"),
        sa.Column(
            "tolerance_hours",
            sa.Numeric(6, 2),
            nullable=False,
            server_default="12.00",
        ),
        sa.Column(
            "filters_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "definition_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "summary_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "included_posts_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "excluded_posts_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "input_snapshot_revisions_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "comparison_mode IN ('focal_post','two_groups')",
            name="ck_comparison_runs_mode",
        ),
        sa.CheckConstraint(
            "platform IN ('instagram_reels','youtube_shorts')",
            name="ck_comparison_runs_platform",
        ),
        sa.CheckConstraint(
            "age_bucket_hours IN (6,12,24,48,72,168,336,720)",
            name="ck_comparison_runs_bucket",
        ),
    )
    op.create_index(
        "idx_comparison_runs_demo_created",
        "comparison_runs",
        ["is_demo", "created_at"],
        unique=False,
    )

    op.create_table(
        "recommendations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "comparison_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("comparison_runs.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "edit_version_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("edit_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "publication_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("publications.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("category", sa.String(length=48), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("observation", sa.Text(), nullable=False),
        sa.Column("recommended_action", sa.Text(), nullable=False),
        sa.Column("target_metric", sa.String(length=48), nullable=False),
        sa.Column("estimated_effort_minutes", sa.Integer(), nullable=True),
        sa.Column(
            "selection_rules_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "evidence_links_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("uncertainty_note", sa.Text(), nullable=False),
        sa.Column(
            "decision_status",
            sa.String(length=24),
            nullable=False,
            server_default="proposed",
        ),
        sa.Column("decision_notes", sa.Text(), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "decision_status IN ('proposed','accepted','modified','rejected','deferred')",
            name="ck_recommendations_decision",
        ),
    )
    op.create_index(
        "idx_recommendations_demo_status",
        "recommendations",
        ["is_demo", "decision_status"],
        unique=False,
    )

    op.create_table(
        "experiments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "recommendation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("recommendations.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "baseline_edit_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("edit_versions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "revised_edit_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("edit_versions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "baseline_comparison_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("comparison_runs.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("hypothesis_statement", sa.Text(), nullable=False),
        sa.Column("intended_change", sa.Text(), nullable=False),
        sa.Column("primary_metric", sa.String(length=48), nullable=False),
        sa.Column(
            "expected_direction",
            sa.String(length=16),
            nullable=False,
            server_default="increase",
        ),
        sa.Column("baseline_value", sa.Numeric(12, 4), nullable=True),
        sa.Column(
            "eligibility_criteria_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "observation_window_hours",
            sa.Integer(),
            nullable=False,
            server_default="48",
        ),
        sa.Column(
            "tolerance_hours",
            sa.Numeric(6, 2),
            nullable=False,
            server_default="12.00",
        ),
        sa.Column("min_evidence_count", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("practical_effect_threshold", sa.Numeric(12, 4), nullable=True),
        sa.Column("stopping_rule", sa.Text(), nullable=False),
        sa.Column("plan_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("locked_plan_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("plan_locked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("actual_changes_made", sa.Text(), nullable=True),
        sa.Column(
            "linked_publication_ids_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("deviations_note", sa.Text(), nullable=True),
        sa.Column("suggestion_implemented", sa.Boolean(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="draft"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "expected_direction IN ('increase','decrease')",
            name="ck_experiments_direction",
        ),
        sa.CheckConstraint(
            "status IN ('draft','running','awaiting_data','evaluated','cancelled')",
            name="ck_experiments_status",
        ),
        sa.CheckConstraint("min_evidence_count >= 1", name="ck_experiments_min_evidence_pos"),
        sa.CheckConstraint("plan_version >= 1", name="ck_experiments_plan_ver_pos"),
    )
    op.create_index("idx_experiments_demo_status", "experiments", ["is_demo", "status"])

    op.create_table(
        "experiment_outcomes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "experiment_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("experiments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("evaluation_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("verdict", sa.String(length=24), nullable=False),
        sa.Column("observed_direction", sa.String(length=24), nullable=False),
        sa.Column("evidence_strength", sa.String(length=24), nullable=False),
        sa.Column("baseline_value", sa.Numeric(12, 4), nullable=True),
        sa.Column("revised_value", sa.Numeric(12, 4), nullable=True),
        sa.Column("absolute_delta", sa.Numeric(12, 4), nullable=True),
        sa.Column("relative_change_pct", sa.Numeric(12, 4), nullable=True),
        sa.Column("uncertainty_note", sa.Text(), nullable=False),
        sa.Column(
            "confounders_detected_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "input_snapshot_revisions_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("is_stale", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("stale_reason", sa.Text(), nullable=True),
        sa.Column("sample_size_baseline", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("sample_size_revised", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "evaluated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "verdict IN ('supported','refuted','inconclusive')",
            name="ck_experiment_outcomes_verdict",
        ),
        sa.CheckConstraint(
            "observed_direction IN ('improved','worsened','no_change','unavailable')",
            name="ck_experiment_outcomes_dir",
        ),
        sa.CheckConstraint(
            "evidence_strength IN ('insufficient','weak','moderate')",
            name="ck_experiment_outcomes_strength",
        ),
        sa.UniqueConstraint("experiment_id", "evaluation_version", name="uq_exp_outcome_ver"),
    )

    op.create_table(
        "weekly_plans",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "profile_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("creator_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("week_start_date", sa.Date(), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False, server_default="UTC"),
        sa.Column("budget_minutes", sa.Integer(), nullable=False, server_default="360"),
        sa.Column(
            "availability_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint("budget_minutes >= 0", name="ck_weekly_plans_budget_nonneg"),
        sa.UniqueConstraint(
            "profile_id",
            "is_demo",
            "week_start_date",
            "timezone",
            name="uq_weekly_plans_profile_week_tz",
        ),
    )

    op.create_table(
        "planned_tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "weekly_plan_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("weekly_plans.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "project_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("content_projects.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "edit_version_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("edit_versions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "experiment_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("experiments.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "publication_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("publications.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("task_type", sa.String(length=24), nullable=False, server_default="production"),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("scheduled_date", sa.Date(), nullable=True),
        sa.Column("priority", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("estimated_minutes", sa.Integer(), nullable=False),
        sa.Column("actual_minutes", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="scheduled"),
        sa.Column(
            "carry_over_from_task_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("planned_tasks.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "task_type IN ('production','packaging','experiment','review','other')",
            name="ck_planned_tasks_type",
        ),
        sa.CheckConstraint("priority >= 1 AND priority <= 5", name="ck_planned_tasks_priority"),
        sa.CheckConstraint("estimated_minutes >= 0", name="ck_planned_tasks_est_nonneg"),
        sa.CheckConstraint(
            "actual_minutes IS NULL OR actual_minutes >= 0",
            name="ck_planned_tasks_actual_nonneg",
        ),
        sa.CheckConstraint(
            "status IN ('scheduled','unscheduled','in_progress','completed','carried_over')",
            name="ck_planned_tasks_status",
        ),
    )
    op.create_index("idx_planned_tasks_plan_status", "planned_tasks", ["weekly_plan_id", "status"])


def downgrade() -> None:
    op.drop_index("idx_planned_tasks_plan_status", table_name="planned_tasks")
    op.drop_table("planned_tasks")
    op.drop_table("weekly_plans")
    op.drop_table("experiment_outcomes")
    op.drop_index("idx_experiments_demo_status", table_name="experiments")
    op.drop_table("experiments")
    op.drop_index("idx_recommendations_demo_status", table_name="recommendations")
    op.drop_table("recommendations")
    op.drop_index("idx_comparison_runs_demo_created", table_name="comparison_runs")
    op.drop_table("comparison_runs")

    op.drop_index("uq_ms_active_pub_bucket_payload_hash", table_name="metric_snapshots")
    op.create_unique_constraint(
        "uq_ms_pub_bucket_payload_hash",
        "metric_snapshots",
        ["publication_id", "age_bucket_hours", "row_payload_hash"],
    )
