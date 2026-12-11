"""Phase 3 tables: material specs, rate catalogs/rates, measurement config, quantity runs, estimates, exports.

Revision ID: 20261211_0002
Revises: 20261210_0001
Create Date: 2026-12-11
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261211_0002"
down_revision: str | None = "20261210_0001"
branch_labels: str | tuple[str, ...] | None = None
depends_on: str | tuple[str, ...] | None = None

JsonType = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "material_specifications",
        sa.Column("spec_id", sa.String(length=64), primary_key=True),
        sa.Column("material_id", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("unit", sa.String(length=24), nullable=False),
        sa.Column("spec_json", JsonType, nullable=False),
        sa.Column(
            "verification_status",
            sa.String(length=32),
            nullable=False,
            server_default="demonstration",
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_material_specifications_material_id",
        "material_specifications",
        ["material_id"],
    )

    op.create_table(
        "rate_catalogs",
        sa.Column("catalog_id", sa.String(length=64), primary_key=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column(
            "region_city",
            sa.String(length=100),
            nullable=False,
            server_default="Kolhapur",
        ),
        sa.Column(
            "region_state",
            sa.String(length=100),
            nullable=False,
            server_default="Maharashtra",
        ),
        sa.Column(
            "region_country",
            sa.String(length=100),
            nullable=False,
            server_default="India",
        ),
        sa.Column(
            "currency", sa.String(length=12), nullable=False, server_default="INR"
        ),
        sa.Column("active_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column(
            "is_demonstration", sa.Boolean(), nullable=False, server_default="false"
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "construction_rates",
        sa.Column("rate_id", sa.String(length=64), primary_key=True),
        sa.Column(
            "catalog_id",
            sa.String(length=64),
            sa.ForeignKey("rate_catalogs.catalog_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("catalog_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("rate_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("supersedes_rate_id", sa.String(length=64), nullable=True),
        sa.Column("item_code", sa.String(length=64), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("work_category", sa.String(length=64), nullable=False),
        sa.Column(
            "material_category",
            sa.String(length=64),
            nullable=False,
            server_default="other",
        ),
        sa.Column("unit", sa.String(length=24), nullable=False),
        sa.Column("rate_amount_inr", sa.Numeric(14, 2), nullable=False),
        sa.Column("rate_paise", sa.BigInteger(), nullable=False),
        sa.Column(
            "city", sa.String(length=100), nullable=False, server_default="Kolhapur"
        ),
        sa.Column(
            "state", sa.String(length=100), nullable=False, server_default="Maharashtra"
        ),
        sa.Column(
            "country", sa.String(length=100), nullable=False, server_default="India"
        ),
        sa.Column(
            "rate_kind",
            sa.String(length=32),
            nullable=False,
            server_default="composite",
        ),
        sa.Column(
            "source_type",
            sa.String(length=32),
            nullable=False,
            server_default="user_entered",
        ),
        sa.Column("source_name", sa.String(length=255), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("publication_date", sa.String(length=32), nullable=True),
        sa.Column("effective_date", sa.String(length=32), nullable=True),
        sa.Column("retrieval_date", sa.String(length=32), nullable=True),
        sa.Column(
            "verification_status",
            sa.String(length=32),
            nullable=False,
            server_default="unverified",
        ),
        sa.Column("record_json", JsonType, nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "catalog_id", "item_code", "rate_version", name="uq_rate_catalog_code_ver"
        ),
    )
    op.create_index(
        "ix_construction_rates_item_code", "construction_rates", ["item_code"]
    )
    op.create_index(
        "ix_rates_catalog_active",
        "construction_rates",
        ["catalog_id", "active", "work_category"],
    )

    op.create_table(
        "measurement_configurations",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "project_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "config_version",
            sa.String(length=32),
            nullable=False,
            server_default="1.0.0",
        ),
        sa.Column("config_json", JsonType, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("project_id", name="uq_measurement_config_project"),
    )

    op.create_table(
        "quantity_runs",
        sa.Column("run_id", sa.String(length=64), primary_key=True),
        sa.Column(
            "project_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("project_revision", sa.Integer(), nullable=False),
        sa.Column("geometry_engine_version", sa.String(length=32), nullable=False),
        sa.Column("quantity_engine_version", sa.String(length=32), nullable=False),
        sa.Column("measurement_config_version", sa.String(length=32), nullable=False),
        sa.Column("summary_json", JsonType, nullable=False),
        sa.Column("result_json", JsonType, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_qty_runs_project_rev", "quantity_runs", ["project_id", "project_revision"]
    )

    op.create_table(
        "estimate_versions",
        sa.Column("estimate_id", sa.String(length=64), primary_key=True),
        sa.Column(
            "project_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("project_revision", sa.Integer(), nullable=False),
        sa.Column("estimate_version", sa.Integer(), nullable=False),
        sa.Column(
            "quantity_run_id",
            sa.String(length=64),
            sa.ForeignKey("quantity_runs.run_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("rate_catalog_id", sa.String(length=64), nullable=False),
        sa.Column("rate_catalog_version", sa.Integer(), nullable=False),
        sa.Column(
            "scenario", sa.String(length=32), nullable=False, server_default="standard"
        ),
        sa.Column("completeness_status", sa.String(length=48), nullable=False),
        sa.Column("grand_total_inr", sa.Numeric(16, 2), nullable=False),
        sa.Column("grand_total_paise", sa.BigInteger(), nullable=False),
        sa.Column("result_json", JsonType, nullable=False),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_by", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "project_id", "estimate_version", name="uq_estimate_versions_project_ver"
        ),
    )
    op.create_index(
        "ix_estimate_versions_project_rev",
        "estimate_versions",
        ["project_id", "project_revision"],
    )

    op.create_table(
        "export_jobs",
        sa.Column("export_id", sa.String(length=64), primary_key=True),
        sa.Column(
            "project_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("project_revision", sa.Integer(), nullable=False),
        sa.Column("estimate_id", sa.String(length=64), nullable=True),
        sa.Column("export_format", sa.String(length=16), nullable=False),
        sa.Column(
            "status", sa.String(length=24), nullable=False, server_default="completed"
        ),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=128), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("generation_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("artifact_bytes", sa.LargeBinary(), nullable=True),
        sa.Column("metadata_json", JsonType, nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_by", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_export_jobs_project_created", "export_jobs", ["project_id", "created_at"]
    )


def downgrade() -> None:
    op.drop_table("export_jobs")
    op.drop_table("estimate_versions")
    op.drop_table("quantity_runs")
    op.drop_table("measurement_configurations")
    op.drop_table("construction_rates")
    op.drop_table("rate_catalogs")
    op.drop_table("material_specifications")
