"""SQLAlchemy ORM models for Phase 0 PostgreSQL persistence."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

JsonType = JSON().with_variant(JSONB(), "postgresql")


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    """Declarative base for BuildMind ORM tables."""


class ProjectORM(Base):
    __tablename__ = "projects"

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    building_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default="residential"
    )
    city: Mapped[str] = mapped_column(String(100), nullable=False, default="Kolhapur")
    state: Mapped[str] = mapped_column(
        String(100), nullable=False, default="Maharashtra"
    )
    country: Mapped[str] = mapped_column(String(100), nullable=False, default="India")
    current_revision: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    schema_version: Mapped[str] = mapped_column(
        String(32), nullable=False, default="1.0.0"
    )
    canonical_model: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    created_by: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )


class ProjectVersionORM(Base):
    __tablename__ = "project_versions"
    __table_args__ = (
        UniqueConstraint(
            "project_id", "revision", name="uq_project_versions_project_revision"
        ),
        Index("ix_project_versions_project_id", "project_id"),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    schema_version: Mapped[str] = mapped_column(String(32), nullable=False)
    model_snapshot: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    command_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    created_by: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class CommandEventORM(Base):
    __tablename__ = "command_events"
    __table_args__ = (
        UniqueConstraint(
            "project_id", "command_id", name="uq_command_events_project_command"
        ),
        Index("ix_command_events_project_rev", "project_id", "resulting_revision"),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    command_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    command_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    base_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    resulting_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    actor_id: Mapped[str] = mapped_column(String(128), nullable=False)
    source: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="applied")
    affected_element_ids: Mapped[list[str]] = mapped_column(
        JsonType, nullable=False, default=list
    )
    event_metadata: Mapped[dict[str, Any]] = mapped_column(
        JsonType, nullable=False, default=dict
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class ProjectHistoryEntryORM(Base):
    """Persistent undo/redo stack entries backed by PostgreSQL."""

    __tablename__ = "project_history_entries"
    __table_args__ = (
        UniqueConstraint(
            "project_id", "stack_kind", "position", name="uq_history_project_stack_pos"
        ),
        Index("ix_history_project_stack", "project_id", "stack_kind"),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    stack_kind: Mapped[str] = mapped_column(String(16), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    command_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    command_type: Mapped[str] = mapped_column(String(64), nullable=False)
    before_model: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    after_model: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    affected_element_ids: Mapped[list[str]] = mapped_column(
        JsonType, nullable=False, default=list
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class AiProposalORM(Base):
    """Proposed commands (table: ai_proposals) awaiting human approval."""

    __tablename__ = "ai_proposals"
    __table_args__ = (Index("ix_ai_proposals_project_status", "project_id", "status"),)

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    base_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    command_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    proposal_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    actor_id: Mapped[str] = mapped_column(String(128), nullable=False)
    source: Mapped[str] = mapped_column(String(32), nullable=False)
    impact_summary: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    validation_report: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    before_model: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    after_model: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    decided_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    decision_actor_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    decision_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    applied_command_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True
    )


class MaterialSpecificationORM(Base):
    """Physical and measurement material specifications separate from 3D visuals."""

    __tablename__ = "material_specifications"

    spec_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    material_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    unit: Mapped[str] = mapped_column(String(24), nullable=False)
    spec_json: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="demonstration"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class RateCatalogORM(Base):
    """Versioned regional construction rate catalog header."""

    __tablename__ = "rate_catalogs"

    catalog_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    region_city: Mapped[str] = mapped_column(
        String(100), nullable=False, default="Kolhapur"
    )
    region_state: Mapped[str] = mapped_column(
        String(100), nullable=False, default="Maharashtra"
    )
    region_country: Mapped[str] = mapped_column(
        String(100), nullable=False, default="India"
    )
    currency: Mapped[str] = mapped_column(String(12), nullable=False, default="INR")
    active_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_demonstration: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class ConstructionRateORM(Base):
    """Immutable versioned construction unit rate record with full traceability."""

    __tablename__ = "construction_rates"
    __table_args__ = (
        UniqueConstraint(
            "catalog_id", "item_code", "rate_version", name="uq_rate_catalog_code_ver"
        ),
        Index("ix_rates_catalog_active", "catalog_id", "active", "work_category"),
    )

    rate_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    catalog_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("rate_catalogs.catalog_id", ondelete="CASCADE"),
        nullable=False,
    )
    catalog_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    rate_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    supersedes_rate_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    item_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    work_category: Mapped[str] = mapped_column(String(64), nullable=False)
    material_category: Mapped[str] = mapped_column(
        String(64), nullable=False, default="other"
    )
    unit: Mapped[str] = mapped_column(String(24), nullable=False)
    rate_amount_inr: Mapped[Any] = mapped_column(Numeric(14, 2), nullable=False)
    rate_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False, default="Kolhapur")
    state: Mapped[str] = mapped_column(
        String(100), nullable=False, default="Maharashtra"
    )
    country: Mapped[str] = mapped_column(String(100), nullable=False, default="India")
    rate_kind: Mapped[str] = mapped_column(
        String(32), nullable=False, default="composite"
    )
    source_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default="user_entered"
    )
    source_name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    publication_date: Mapped[str | None] = mapped_column(String(32), nullable=True)
    effective_date: Mapped[str | None] = mapped_column(String(32), nullable=True)
    retrieval_date: Mapped[str | None] = mapped_column(String(32), nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="unverified"
    )
    record_json: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class MeasurementConfigurationORM(Base):
    """Per-project quantity measurement rules, dimensions, wastage & allowances config."""

    __tablename__ = "measurement_configurations"
    __table_args__ = (
        UniqueConstraint("project_id", name="uq_measurement_config_project"),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    config_version: Mapped[str] = mapped_column(
        String(32), nullable=False, default="1.0.0"
    )
    config_json: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )


class QuantityRunORM(Base):
    """Revision-tagged quantity takeoff & BOQ calculation snapshot."""

    __tablename__ = "quantity_runs"
    __table_args__ = (
        Index("ix_qty_runs_project_rev", "project_id", "project_revision"),
    )

    run_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    project_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    geometry_engine_version: Mapped[str] = mapped_column(String(32), nullable=False)
    quantity_engine_version: Mapped[str] = mapped_column(String(32), nullable=False)
    measurement_config_version: Mapped[str] = mapped_column(String(32), nullable=False)
    summary_json: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    result_json: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class EstimateVersionORM(Base):
    """Immutable saved 5D cost estimate snapshots tied to exact project revision & rates."""

    __tablename__ = "estimate_versions"
    __table_args__ = (
        UniqueConstraint(
            "project_id", "estimate_version", name="uq_estimate_versions_project_ver"
        ),
        Index("ix_estimate_versions_project_rev", "project_id", "project_revision"),
    )

    estimate_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    project_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    estimate_version: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity_run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("quantity_runs.run_id", ondelete="RESTRICT"),
        nullable=False,
    )
    rate_catalog_id: Mapped[str] = mapped_column(String(64), nullable=False)
    rate_catalog_version: Mapped[int] = mapped_column(Integer, nullable=False)
    scenario: Mapped[str] = mapped_column(
        String(32), nullable=False, default="standard"
    )
    completeness_status: Mapped[str] = mapped_column(String(48), nullable=False)
    grand_total_inr: Mapped[Any] = mapped_column(Numeric(16, 2), nullable=False)
    grand_total_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    result_json: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_by: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class ExportJobORM(Base):
    """Generated construction deliverables (XLSX, PDF, DXF, IFC, JSON) stored safely."""

    __tablename__ = "export_jobs"
    __table_args__ = (
        Index("ix_export_jobs_project_created", "project_id", "created_at"),
    )

    export_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    project_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    estimate_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    export_format: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="completed")
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    byte_size: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    generation_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    artifact_bytes: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        JsonType, nullable=False, default=dict
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class ConstructionCalendarORM(Base):
    """Versioned construction working calendars."""

    __tablename__ = "construction_calendars"

    calendar_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    calendar_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    timezone: Mapped[str] = mapped_column(
        String(64), nullable=False, default="Asia/Kolkata"
    )
    template_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    calendar_json: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class ProductivityRecordORM(Base):
    """Construction productivity rates (seeded demonstration vs user-verified)."""

    __tablename__ = "productivity_records"

    productivity_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    activity_category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    quantity_unit: Mapped[str] = mapped_column(String(24), nullable=False)
    output_per_crew_day: Mapped[float] = mapped_column(Float, nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="demonstration"
    )
    record_json: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class PlanningScheduleORM(Base):
    """Versioned 4D/5D construction planning schedule (table: planning_schedules)."""

    __tablename__ = "planning_schedules"
    __table_args__ = (
        Index("ix_planning_schedules_project_rev", "project_id", "source_project_revision"),
    )

    schedule_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_project_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    source_quantity_run_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    source_estimate_version_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    schedule_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")
    start_date: Mapped[str] = mapped_column(String(16), nullable=False)
    target_finish_date: Mapped[str | None] = mapped_column(String(16), nullable=True)
    calendar_id: Mapped[str] = mapped_column(String(64), nullable=False, default="cal-mon-sat")
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="Asia/Kolkata")
    engine_version: Mapped[str] = mapped_column(String(32), nullable=False, default="4.0.0")
    schedule_json: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    created_by: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class ScheduleVersionORM(Base):
    """Immutable schedule baselines and saved snapshots (table: schedule_versions)."""

    __tablename__ = "schedule_versions"
    __table_args__ = (
        UniqueConstraint(
            "schedule_id", "schedule_version", name="uq_schedule_versions_sched_ver"
        ),
        Index("ix_schedule_versions_project_sched", "project_id", "schedule_id"),
    )

    version_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    schedule_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("planning_schedules.schedule_id", ondelete="CASCADE"),
        nullable=False,
    )
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    schedule_version: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot_kind: Mapped[str] = mapped_column(
        String(32), nullable=False, default="baseline"
    )
    source_project_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    source_estimate_version_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    calculated_finish_date: Mapped[str] = mapped_column(String(16), nullable=False)
    total_duration_days: Mapped[float] = mapped_column(Float, nullable=False)
    allocated_budget_paise: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    schedule_json: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    cpm_result_json: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_by: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class ScheduleCalculationRunORM(Base):
    """Cached deterministic CPM calculation runs keyed by schedule & revision."""

    __tablename__ = "schedule_calculation_runs"
    __table_args__ = (
        Index("ix_schedule_calc_runs_sched_rev", "schedule_id", "schedule_revision"),
    )

    run_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    schedule_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("planning_schedules.schedule_id", ondelete="CASCADE"),
        nullable=False,
    )
    schedule_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    source_project_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    engine_version: Mapped[str] = mapped_column(String(32), nullable=False)
    calculated_finish_date: Mapped[str] = mapped_column(String(16), nullable=False)
    total_duration_days: Mapped[float] = mapped_column(Float, nullable=False)
    result_json: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class ProgressRecordORM(Base):
    """Append-only versioned actual site progress entries (table: progress_records)."""

    __tablename__ = "progress_records"
    __table_args__ = (
        Index("ix_progress_records_sched_act", "schedule_id", "activity_id", "status_date"),
    )

    progress_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    schedule_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("planning_schedules.schedule_id", ondelete="CASCADE"),
        nullable=False,
    )
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    activity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    status_date: Mapped[str] = mapped_column(String(16), nullable=False)
    actual_start: Mapped[str | None] = mapped_column(String(16), nullable=True)
    actual_finish: Mapped[str | None] = mapped_column(String(16), nullable=True)
    physical_percent_complete: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    actual_quantity: Mapped[float | None] = mapped_column(Float, nullable=True)
    remaining_duration_days: Mapped[float | None] = mapped_column(Float, nullable=True)
    actual_cost_paise: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="not_started")
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    source: Mapped[str] = mapped_column(String(128), nullable=False)
    recorded_by: Mapped[str] = mapped_column(String(128), nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class ActivityElementLinkORM(Base):
    """Indexed relational projection linking schedule activities to BIM elements & BOQ allocations."""

    __tablename__ = "activity_element_links"
    __table_args__ = (
        Index("ix_activity_element_links_sched_elem", "schedule_id", "element_id"),
    )

    link_id: Mapped[str] = mapped_column(String(96), primary_key=True)
    schedule_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("planning_schedules.schedule_id", ondelete="CASCADE"),
        nullable=False,
    )
    activity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    element_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    boq_item_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    allocated_paise: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    bim_role: Mapped[str] = mapped_column(String(32), nullable=False, default="primary_construction")


class CashFlowRunORM(Base):
    """Cached cash-flow, S-curve & EVM snapshot runs per schedule revision."""

    __tablename__ = "cashflow_runs"
    __table_args__ = (
        Index("ix_cashflow_runs_sched_rev", "schedule_id", "schedule_revision"),
    )

    run_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    schedule_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("planning_schedules.schedule_id", ondelete="CASCADE"),
        nullable=False,
    )
    schedule_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    granularity: Mapped[str] = mapped_column(String(16), nullable=False)
    allocated_budget_paise: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    unallocated_budget_paise: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    report_json: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    s_curve_json: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    evm_json: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
