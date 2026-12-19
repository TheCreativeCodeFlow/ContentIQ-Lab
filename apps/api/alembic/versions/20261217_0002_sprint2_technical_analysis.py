"""Sprint 2 technical analysis job & observation provenance extensions

Revision ID: 20261217_0002
Revises: 20261215_0001
Create Date: 2026-12-17 17:45:00
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261217_0002"
down_revision = "20261215_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "analysis_jobs",
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default=sa.text("3")),
    )
    op.add_column("analysis_jobs", sa.Column("progress_pct", sa.Integer(), nullable=True))
    op.add_column(
        "analysis_jobs", sa.Column("progress_stage", sa.String(length=64), nullable=True)
    )
    op.add_column(
        "analysis_jobs",
        sa.Column(
            "cancel_requested",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.add_column("analysis_jobs", sa.Column("worker_id", sa.String(length=128), nullable=True))
    op.add_column(
        "analysis_jobs", sa.Column("idempotency_key", sa.String(length=128), nullable=True)
    )
    op.add_column(
        "analysis_jobs",
        sa.Column("config_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "analysis_jobs",
        sa.Column(
            "detector_versions_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True
        ),
    )
    op.add_column(
        "analysis_jobs",
        sa.Column("summary_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "analysis_jobs", sa.Column("execution_duration_ms", sa.Integer(), nullable=True)
    )

    op.create_check_constraint(
        "ck_analysis_jobs_max_attempts_pos", "analysis_jobs", "max_attempts >= 1"
    )
    op.create_check_constraint(
        "ck_analysis_jobs_progress_pct_range",
        "analysis_jobs",
        "progress_pct IS NULL OR (progress_pct >= 0 AND progress_pct <= 100)",
    )
    op.create_check_constraint(
        "ck_analysis_jobs_exec_duration_nonneg",
        "analysis_jobs",
        "execution_duration_ms IS NULL OR execution_duration_ms >= 0",
    )
    op.create_index(
        "idx_jobs_edit_created", "analysis_jobs", ["edit_version_id", "created_at"]
    )
    op.create_index(
        "idx_jobs_running_heartbeat",
        "analysis_jobs",
        ["status", "heartbeat_at"],
        postgresql_where=sa.text("status = 'running'"),
    )
    op.create_index(
        "uq_jobs_idempotency",
        "analysis_jobs",
        ["edit_version_id", "job_type", "idempotency_key"],
        unique=True,
        postgresql_where=sa.text("idempotency_key IS NOT NULL"),
    )

    op.add_column(
        "technical_observations", sa.Column("duration_ms", sa.Integer(), nullable=True)
    )
    op.add_column(
        "technical_observations",
        sa.Column("threshold_value", sa.Numeric(precision=10, scale=3), nullable=True),
    )
    op.add_column(
        "technical_observations",
        sa.Column("detector_version", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "technical_observations",
        sa.Column("observation_key", sa.String(length=128), nullable=True),
    )
    op.add_column("technical_observations", sa.Column("explanation", sa.Text(), nullable=True))
    op.add_column(
        "technical_observations", sa.Column("suggested_action", sa.Text(), nullable=True)
    )

    op.drop_constraint("ck_tech_obs_type", "technical_observations", type_="check")
    op.create_check_constraint(
        "ck_tech_obs_type",
        "technical_observations",
        "obs_type IN ('pause','loudness_integrated','loudness_range',"
        "'loudness_momentary','loudness_shortterm','loudness_dip',"
        "'sample_peak','true_peak','true_peak_clipping','black_frame',"
        "'scene_cut','audio_unavailable')",
    )
    op.create_check_constraint(
        "ck_tech_obs_duration_nonneg",
        "technical_observations",
        "duration_ms IS NULL OR duration_ms >= 0",
    )
    op.create_unique_constraint(
        "uq_tech_obs_job_key", "technical_observations", ["job_id", "observation_key"]
    )
    op.create_index(
        "idx_tech_obs_job_start", "technical_observations", ["job_id", "start_ms"]
    )


def downgrade() -> None:
    op.drop_index("idx_tech_obs_job_start", table_name="technical_observations")
    op.drop_constraint("uq_tech_obs_job_key", "technical_observations", type_="unique")
    op.drop_constraint("ck_tech_obs_duration_nonneg", "technical_observations", type_="check")
    op.drop_constraint("ck_tech_obs_type", "technical_observations", type_="check")
    op.create_check_constraint(
        "ck_tech_obs_type",
        "technical_observations",
        "obs_type IN ('pause','loudness_integrated','loudness_dip',"
        "'true_peak_clipping','black_frame','scene_cut')",
    )
    op.drop_column("technical_observations", "suggested_action")
    op.drop_column("technical_observations", "explanation")
    op.drop_column("technical_observations", "observation_key")
    op.drop_column("technical_observations", "detector_version")
    op.drop_column("technical_observations", "threshold_value")
    op.drop_column("technical_observations", "duration_ms")

    op.drop_index("uq_jobs_idempotency", table_name="analysis_jobs")
    op.drop_index("idx_jobs_running_heartbeat", table_name="analysis_jobs")
    op.drop_index("idx_jobs_edit_created", table_name="analysis_jobs")
    op.drop_constraint(
        "ck_analysis_jobs_exec_duration_nonneg", "analysis_jobs", type_="check"
    )
    op.drop_constraint(
        "ck_analysis_jobs_progress_pct_range", "analysis_jobs", type_="check"
    )
    op.drop_constraint(
        "ck_analysis_jobs_max_attempts_pos", "analysis_jobs", type_="check"
    )
    op.drop_column("analysis_jobs", "execution_duration_ms")
    op.drop_column("analysis_jobs", "summary_json")
    op.drop_column("analysis_jobs", "detector_versions_json")
    op.drop_column("analysis_jobs", "config_json")
    op.drop_column("analysis_jobs", "idempotency_key")
    op.drop_column("analysis_jobs", "worker_id")
    op.drop_column("analysis_jobs", "cancel_requested")
    op.drop_column("analysis_jobs", "progress_stage")
    op.drop_column("analysis_jobs", "progress_pct")
    op.drop_column("analysis_jobs", "max_attempts")
