"""Sprint 3 transcript, revision history, speech analytics, and hook diagnostic tables

Revision ID: 20261219_0003
Revises: 20261217_0002
Create Date: 2026-12-19 07:55:00
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261219_0003"
down_revision = "20261217_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "transcripts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "edit_version_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("edit_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "job_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("analysis_jobs.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("is_current", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("language_mode", sa.String(length=16), nullable=False, server_default="auto"),
        sa.Column("detected_language", sa.String(length=16), nullable=True),
        sa.Column("asr_engine", sa.String(length=40), nullable=False, server_default="whisper.cpp"),
        sa.Column("model_name", sa.String(length=64), nullable=False),
        sa.Column("model_version", sa.String(length=64), nullable=True),
        sa.Column("inference_config_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("current_revision", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("word_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column(
            "needs_human_review", sa.Boolean(), nullable=False, server_default=sa.text("true")
        ),
        sa.Column(
            "review_status",
            sa.String(length=24),
            nullable=False,
            server_default="needs_review",
        ),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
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
            "language_mode IN ('auto','en','hi')", name="ck_transcripts_language_mode"
        ),
        sa.CheckConstraint(
            "review_status IN ('needs_review','reviewed','outdated')",
            name="ck_transcripts_review_status",
        ),
        sa.CheckConstraint("current_revision >= 1", name="ck_transcripts_revision_pos"),
        sa.CheckConstraint("word_count >= 0", name="ck_transcripts_word_count_nonneg"),
    )
    op.create_index(
        "uq_transcripts_edit_current",
        "transcripts",
        ["edit_version_id"],
        unique=True,
        postgresql_where=sa.text("is_current = true"),
    )
    op.create_index(
        "idx_transcripts_edit_created", "transcripts", ["edit_version_id", "created_at"]
    )

    op.create_table(
        "transcript_segments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "transcript_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("transcripts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("segment_index", sa.Integer(), nullable=False),
        sa.Column("start_ms", sa.Integer(), nullable=False),
        sa.Column("end_ms", sa.Integer(), nullable=False),
        sa.Column("raw_asr_text", sa.Text(), nullable=False),
        sa.Column("edited_text", sa.Text(), nullable=False),
        sa.Column(
            "detected_script", sa.String(length=16), nullable=False, server_default="unknown"
        ),
        sa.Column(
            "is_human_verified", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column("revision_number", sa.Integer(), nullable=False, server_default=sa.text("1")),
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
        sa.CheckConstraint("segment_index >= 0", name="ck_tseg_index_nonneg"),
        sa.CheckConstraint("start_ms >= 0", name="ck_tseg_start_nonneg"),
        sa.CheckConstraint("end_ms >= start_ms", name="ck_tseg_end_ge_start"),
        sa.CheckConstraint(
            "detected_script IN ('latin','devanagari','mixed','unknown')", name="ck_tseg_script"
        ),
        sa.CheckConstraint("revision_number >= 1", name="ck_tseg_revision_pos"),
        sa.UniqueConstraint("transcript_id", "segment_index", name="uq_tseg_transcript_index"),
    )
    op.create_index("idx_tseg_transcript_start", "transcript_segments", ["transcript_id", "start_ms"])

    op.create_table(
        "transcript_revisions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "transcript_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("transcripts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("revision_number", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(length=24), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("word_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column(
            "segments_snapshot_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint("revision_number >= 1", name="ck_trev_number_pos"),
        sa.CheckConstraint(
            "source IN ('asr_initial','manual_edit','restore','mark_reviewed')",
            name="ck_trev_source",
        ),
        sa.CheckConstraint("word_count >= 0", name="ck_trev_word_count_nonneg"),
        sa.UniqueConstraint("transcript_id", "revision_number", name="uq_trev_transcript_num"),
    )

    op.create_table(
        "speech_analytics",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "edit_version_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("edit_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "transcript_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("transcripts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("transcript_revision", sa.Integer(), nullable=False),
        sa.Column("is_outdated", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("metrics_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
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
        sa.CheckConstraint("transcript_revision >= 1", name="ck_speech_analytics_rev_pos"),
    )
    op.create_index(
        "idx_speech_analytics_edit_created",
        "speech_analytics",
        ["edit_version_id", "created_at"],
    )

    op.create_table(
        "hook_analyses",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "edit_version_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("edit_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "transcript_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("transcripts.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("transcript_revision", sa.Integer(), nullable=True),
        sa.Column("is_outdated", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("window_start_ms", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("window_end_ms", sa.Integer(), nullable=False, server_default=sa.text("3000")),
        sa.Column("hook_label", sa.String(length=40), nullable=False),
        sa.Column("categories_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("opening_text", sa.Text(), nullable=True),
        sa.Column("initial_silence_ms", sa.Integer(), nullable=True),
        sa.Column("opening_cuts_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column(
            "has_timing_uncertainty", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column("rationale", sa.Text(), nullable=False),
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
        sa.CheckConstraint("window_start_ms >= 0", name="ck_hook_win_start_nonneg"),
        sa.CheckConstraint("window_end_ms > window_start_ms", name="ck_hook_win_end_gt_start"),
        sa.CheckConstraint("opening_cuts_count >= 0", name="ck_hook_cuts_nonneg"),
    )
    op.create_index(
        "idx_hook_analyses_edit_created", "hook_analyses", ["edit_version_id", "created_at"]
    )

    op.create_table(
        "hook_suggestions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "hook_analysis_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("hook_analyses.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("rank_order", sa.Integer(), nullable=False),
        sa.Column("suggested_hook_text", sa.Text(), nullable=False),
        sa.Column("mechanism_reason", sa.Text(), nullable=False),
        sa.Column("evidence_refs", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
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
        sa.CheckConstraint("rank_order >= 1", name="ck_hook_sug_rank_pos"),
        sa.UniqueConstraint("hook_analysis_id", "rank_order", name="uq_hook_sug_rank"),
    )


def downgrade() -> None:
    op.drop_table("hook_suggestions")
    op.drop_index("idx_hook_analyses_edit_created", table_name="hook_analyses")
    op.drop_table("hook_analyses")
    op.drop_index("idx_speech_analytics_edit_created", table_name="speech_analytics")
    op.drop_table("speech_analytics")
    op.drop_table("transcript_revisions")
    op.drop_index("idx_tseg_transcript_start", table_name="transcript_segments")
    op.drop_table("transcript_segments")
    op.drop_index("idx_transcripts_edit_created", table_name="transcripts")
    op.drop_index("uq_transcripts_edit_current", table_name="transcripts")
    op.drop_table("transcripts")
