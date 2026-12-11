"""Phase 0 initial schema: projects, versions, commands, history stacks, and AI proposals.

Revision ID: 20261210_0001
Revises:
Create Date: 2026-12-10
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261210_0001"
down_revision: str | None = None
branch_labels: str | tuple[str, ...] | None = None
depends_on: str | tuple[str, ...] | None = None

JsonType = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "projects",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "building_type", sa.String(length=32), nullable=False, server_default="residential"
        ),
        sa.Column("city", sa.String(length=100), nullable=False, server_default="Kolhapur"),
        sa.Column("state", sa.String(length=100), nullable=False, server_default="Maharashtra"),
        sa.Column("country", sa.String(length=100), nullable=False, server_default="India"),
        sa.Column("current_revision", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("schema_version", sa.String(length=32), nullable=False, server_default="1.0.0"),
        sa.Column("canonical_model", JsonType, nullable=False),
        sa.Column("created_by", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_projects_name", "projects", ["name"])

    op.create_table(
        "project_versions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "project_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("schema_version", sa.String(length=32), nullable=False),
        sa.Column("model_snapshot", JsonType, nullable=False),
        sa.Column("command_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("created_by", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("project_id", "revision", name="uq_project_versions_project_revision"),
    )
    op.create_index("ix_project_versions_project_id", "project_versions", ["project_id"])

    op.create_table(
        "command_events",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("command_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column(
            "project_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("command_type", sa.String(length=64), nullable=False),
        sa.Column("payload", JsonType, nullable=False),
        sa.Column("base_revision", sa.Integer(), nullable=False),
        sa.Column("resulting_revision", sa.Integer(), nullable=False),
        sa.Column("actor_id", sa.String(length=128), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="applied"),
        sa.Column("affected_element_ids", JsonType, nullable=False),
        sa.Column("event_metadata", JsonType, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("project_id", "command_id", name="uq_command_events_project_command"),
    )
    op.create_index(
        "ix_command_events_project_rev",
        "command_events",
        ["project_id", "resulting_revision"],
    )

    op.create_table(
        "project_history_entries",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "project_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("stack_kind", sa.String(length=16), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("command_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("command_type", sa.String(length=64), nullable=False),
        sa.Column("before_model", JsonType, nullable=False),
        sa.Column("after_model", JsonType, nullable=False),
        sa.Column("affected_element_ids", JsonType, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "project_id", "stack_kind", "position", name="uq_history_project_stack_pos"
        ),
    )
    op.create_index(
        "ix_history_project_stack", "project_history_entries", ["project_id", "stack_kind"]
    )

    op.create_table(
        "ai_proposals",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "project_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("base_revision", sa.Integer(), nullable=False),
        sa.Column("command_type", sa.String(length=64), nullable=False),
        sa.Column("payload", JsonType, nullable=False),
        sa.Column("proposal_hash", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("actor_id", sa.String(length=128), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("impact_summary", JsonType, nullable=False),
        sa.Column("validation_report", JsonType, nullable=False),
        sa.Column("before_model", JsonType, nullable=False),
        sa.Column("after_model", JsonType, nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decision_actor_id", sa.String(length=128), nullable=True),
        sa.Column("decision_reason", sa.Text(), nullable=True),
        sa.Column("applied_command_id", sa.Uuid(as_uuid=True), nullable=True),
    )
    op.create_index(
        "ix_ai_proposals_project_status",
        "ai_proposals",
        ["project_id", "status"],
    )


def downgrade() -> None:
    op.drop_table("ai_proposals")
    op.drop_table("project_history_entries")
    op.drop_table("command_events")
    op.drop_table("project_versions")
    op.drop_table("projects")
