"""Phase 4 tables: calendars, productivity rates, schedules, baselines, progress, links & cashflow.

Revision ID: 20261211_0003
Revises: 20261211_0002
Create Date: 2026-12-11
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261211_0003"
down_revision: str | None = "20261211_0002"
branch_labels: str | tuple[str, ...] | None = None
depends_on: str | tuple[str, ...] | None = None

JsonType = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "construction_calendars",
        sa.Column("calendar_id", sa.String(length=64), primary_key=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("calendar_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column(
            "timezone",
            sa.String(length=64),
            nullable=False,
            server_default="Asia/Kolkata",
        ),
        sa.Column("template_kind", sa.String(length=32), nullable=False),
        sa.Column("calendar_json", JsonType, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )

    op.create_table(
        "productivity_records",
        sa.Column("productivity_id", sa.String(length=64), primary_key=True),
        sa.Column("activity_category", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("quantity_unit", sa.String(length=24), nullable=False),
        sa.Column("output_per_crew_day", sa.Float(), nullable=False),
        sa.Column(
            "verification_status",
            sa.String(length=32),
            nullable=False,
            server_default="demonstration",
        ),
        sa.Column("record_json", JsonType, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_productivity_records_activity_category",
        "productivity_records",
        ["activity_category"],
    )

    op.create_table(
        "planning_schedules",
        sa.Column("schedule_id", sa.String(length=64), primary_key=True),
        sa.Column(
            "project_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("source_project_revision", sa.Integer(), nullable=False),
        sa.Column("source_quantity_run_id", sa.String(length=64), nullable=True),
        sa.Column("source_estimate_version_id", sa.String(length=64), nullable=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("schedule_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("revision", sa.Integer(), nullable=False, server_default="1"),
        sa.Column(
            "status", sa.String(length=32), nullable=False, server_default="draft"
        ),
        sa.Column("start_date", sa.String(length=16), nullable=False),
        sa.Column("target_finish_date", sa.String(length=16), nullable=True),
        sa.Column(
            "calendar_id",
            sa.String(length=64),
            nullable=False,
            server_default="cal-mon-sat",
        ),
        sa.Column(
            "timezone",
            sa.String(length=64),
            nullable=False,
            server_default="Asia/Kolkata",
        ),
        sa.Column(
            "engine_version",
            sa.String(length=32),
            nullable=False,
            server_default="4.0.0",
        ),
        sa.Column("schedule_json", JsonType, nullable=False),
        sa.Column("created_by", sa.String(length=128), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_planning_schedules_project_rev",
        "planning_schedules",
        ["project_id", "source_project_revision"],
    )

    op.create_table(
        "schedule_versions",
        sa.Column("version_id", sa.String(length=64), primary_key=True),
        sa.Column(
            "schedule_id",
            sa.String(length=64),
            sa.ForeignKey("planning_schedules.schedule_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "project_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("schedule_version", sa.Integer(), nullable=False),
        sa.Column(
            "snapshot_kind",
            sa.String(length=32),
            nullable=False,
            server_default="baseline",
        ),
        sa.Column("source_project_revision", sa.Integer(), nullable=False),
        sa.Column("source_estimate_version_id", sa.String(length=64), nullable=True),
        sa.Column("calculated_finish_date", sa.String(length=16), nullable=False),
        sa.Column("total_duration_days", sa.Float(), nullable=False),
        sa.Column(
            "allocated_budget_paise", sa.BigInteger(), nullable=False, server_default="0"
        ),
        sa.Column("schedule_json", JsonType, nullable=False),
        sa.Column("cpm_result_json", JsonType, nullable=False),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_by", sa.String(length=128), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "schedule_id", "schedule_version", name="uq_schedule_versions_sched_ver"
        ),
    )
    op.create_index(
        "ix_schedule_versions_project_sched",
        "schedule_versions",
        ["project_id", "schedule_id"],
    )

    op.create_table(
        "schedule_calculation_runs",
        sa.Column("run_id", sa.String(length=64), primary_key=True),
        sa.Column(
            "schedule_id",
            sa.String(length=64),
            sa.ForeignKey("planning_schedules.schedule_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("schedule_revision", sa.Integer(), nullable=False),
        sa.Column("source_project_revision", sa.Integer(), nullable=False),
        sa.Column("engine_version", sa.String(length=32), nullable=False),
        sa.Column("calculated_finish_date", sa.String(length=16), nullable=False),
        sa.Column("total_duration_days", sa.Float(), nullable=False),
        sa.Column("result_json", JsonType, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_schedule_calc_runs_sched_rev",
        "schedule_calculation_runs",
        ["schedule_id", "schedule_revision"],
    )

    op.create_table(
        "progress_records",
        sa.Column("progress_id", sa.String(length=64), primary_key=True),
        sa.Column(
            "schedule_id",
            sa.String(length=64),
            sa.ForeignKey("planning_schedules.schedule_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "project_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("activity_id", sa.String(length=64), nullable=False),
        sa.Column("status_date", sa.String(length=16), nullable=False),
        sa.Column("actual_start", sa.String(length=16), nullable=True),
        sa.Column("actual_finish", sa.String(length=16), nullable=True),
        sa.Column(
            "physical_percent_complete", sa.Float(), nullable=False, server_default="0"
        ),
        sa.Column("actual_quantity", sa.Float(), nullable=True),
        sa.Column("remaining_duration_days", sa.Float(), nullable=True),
        sa.Column("actual_cost_paise", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column(
            "status",
            sa.String(length=32),
            nullable=False,
            server_default="not_started",
        ),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("source", sa.String(length=128), nullable=False),
        sa.Column("recorded_by", sa.String(length=128), nullable=False),
        sa.Column(
            "recorded_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_progress_records_sched_act",
        "progress_records",
        ["schedule_id", "activity_id", "status_date"],
    )

    op.create_table(
        "activity_element_links",
        sa.Column("link_id", sa.String(length=96), primary_key=True),
        sa.Column(
            "schedule_id",
            sa.String(length=64),
            sa.ForeignKey("planning_schedules.schedule_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("activity_id", sa.String(length=64), nullable=False),
        sa.Column("element_id", sa.String(length=64), nullable=True),
        sa.Column("boq_item_id", sa.String(length=64), nullable=True),
        sa.Column("allocated_paise", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column(
            "bim_role",
            sa.String(length=32),
            nullable=False,
            server_default="primary_construction",
        ),
    )
    op.create_index(
        "ix_activity_element_links_sched_elem",
        "activity_element_links",
        ["schedule_id", "element_id"],
    )

    op.create_table(
        "cashflow_runs",
        sa.Column("run_id", sa.String(length=64), primary_key=True),
        sa.Column(
            "schedule_id",
            sa.String(length=64),
            sa.ForeignKey("planning_schedules.schedule_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("schedule_revision", sa.Integer(), nullable=False),
        sa.Column("granularity", sa.String(length=16), nullable=False),
        sa.Column(
            "allocated_budget_paise", sa.BigInteger(), nullable=False, server_default="0"
        ),
        sa.Column(
            "unallocated_budget_paise",
            sa.BigInteger(),
            nullable=False,
            server_default="0",
        ),
        sa.Column("report_json", JsonType, nullable=False),
        sa.Column("s_curve_json", JsonType, nullable=False),
        sa.Column("evm_json", JsonType, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_cashflow_runs_sched_rev",
        "cashflow_runs",
        ["schedule_id", "schedule_revision"],
    )


def downgrade() -> None:
    op.drop_table("cashflow_runs")
    op.drop_table("activity_element_links")
    op.drop_table("progress_records")
    op.drop_table("schedule_calculation_runs")
    op.drop_table("schedule_versions")
    op.drop_table("planning_schedules")
    op.drop_table("productivity_records")
    op.drop_table("construction_calendars")
