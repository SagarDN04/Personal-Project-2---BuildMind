"""PostgreSQL repository for Phase 4 schedules, calendars, productivity, baselines & progress."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from buildmind.config import BuildMindError
from buildmind.models.orm import (
    ActivityElementLinkORM,
    CashFlowRunORM,
    ConstructionCalendarORM,
    PlanningScheduleORM,
    ProductivityRecordORM,
    ProgressRecordORM,
    ScheduleCalculationRunORM,
    ScheduleVersionORM,
)
from buildmind_scheduling import (
    CPMCalculationResult,
    CashFlowReport,
    ConstructionCalendar,
    EarnedValueReport,
    PlanningSchedule,
    ProductivityRecord,
    ProgressRecord,
    SCurveReport,
    default_calendars,
    default_productivity_records,
)


class PlanningRepository:
    """Transactional PostgreSQL persistence for Phase 4 scheduling & project controls."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def ensure_seeded_defaults(self) -> None:
        dialect = self.session.bind.dialect.name if self.session.bind is not None else ""
        cal_count = self.session.scalar(
            select(func.count(ConstructionCalendarORM.calendar_id))
        )
        if not cal_count:
            for cal in default_calendars():
                vals = {
                    "calendar_id": cal.calendarId,
                    "name": cal.name,
                    "calendar_version": cal.calendarVersion,
                    "timezone": cal.timezone,
                    "template_kind": cal.templateKind,
                    "calendar_json": cal.model_dump(mode="json"),
                }
                if dialect == "postgresql":
                    self.session.execute(
                        pg_insert(ConstructionCalendarORM)
                        .values(**vals)
                        .on_conflict_do_nothing(index_elements=["calendar_id"])
                    )
                else:
                    self.session.add(ConstructionCalendarORM(**vals))

        prod_count = self.session.scalar(
            select(func.count(ProductivityRecordORM.productivity_id))
        )
        if not prod_count:
            for pr in default_productivity_records():
                vals = {
                    "productivity_id": pr.productivityId,
                    "activity_category": pr.activityCategory,
                    "name": pr.name,
                    "quantity_unit": pr.quantityUnit,
                    "output_per_crew_day": pr.outputPerCrewPerDay,
                    "verification_status": pr.verificationStatus,
                    "record_json": pr.model_dump(mode="json"),
                }
                if dialect == "postgresql":
                    self.session.execute(
                        pg_insert(ProductivityRecordORM)
                        .values(**vals)
                        .on_conflict_do_nothing(index_elements=["productivity_id"])
                    )
                else:
                    self.session.add(ProductivityRecordORM(**vals))
        self.session.flush()

    def list_calendars(self) -> list[ConstructionCalendar]:
        self.ensure_seeded_defaults()
        rows = self.session.scalars(
            select(ConstructionCalendarORM).order_by(ConstructionCalendarORM.calendar_id)
        ).all()
        return [ConstructionCalendar.model_validate(r.calendar_json) for r in rows]

    def upsert_calendar(self, cal: ConstructionCalendar) -> ConstructionCalendar:
        row = self.session.get(ConstructionCalendarORM, cal.calendarId)
        if row is None:
            self.session.add(
                ConstructionCalendarORM(
                    calendar_id=cal.calendarId,
                    name=cal.name,
                    calendar_version=cal.calendarVersion,
                    timezone=cal.timezone,
                    template_kind=cal.templateKind,
                    calendar_json=cal.model_dump(mode="json"),
                )
            )
        else:
            row.name = cal.name
            row.calendar_version = cal.calendarVersion
            row.timezone = cal.timezone
            row.template_kind = cal.templateKind
            row.calendar_json = cal.model_dump(mode="json")
        self.session.flush()
        return cal

    def list_productivity_records(self) -> list[ProductivityRecord]:
        self.ensure_seeded_defaults()
        rows = self.session.scalars(
            select(ProductivityRecordORM).order_by(ProductivityRecordORM.activity_category)
        ).all()
        return [ProductivityRecord.model_validate(r.record_json) for r in rows]

    def upsert_productivity_record(self, rec: ProductivityRecord) -> ProductivityRecord:
        row = self.session.get(ProductivityRecordORM, rec.productivityId)
        if row is None:
            self.session.add(
                ProductivityRecordORM(
                    productivity_id=rec.productivityId,
                    activity_category=rec.activityCategory,
                    name=rec.name,
                    quantity_unit=rec.quantityUnit,
                    output_per_crew_day=rec.outputPerCrewPerDay,
                    verification_status=rec.verificationStatus,
                    record_json=rec.model_dump(mode="json"),
                )
            )
        else:
            row.name = rec.name
            row.output_per_crew_day = rec.outputPerCrewPerDay
            row.verification_status = rec.verificationStatus
            row.record_json = rec.model_dump(mode="json")
        self.session.flush()
        return rec

    def list_schedules_for_project(self, project_id: UUID) -> list[PlanningScheduleORM]:
        return list(
            self.session.scalars(
                select(PlanningScheduleORM)
                .where(PlanningScheduleORM.project_id == project_id)
                .order_by(PlanningScheduleORM.updated_at.desc())
            ).all()
        )

    def get_schedule_row(
        self, project_id: UUID, schedule_id: str, *, for_update: bool = False
    ) -> PlanningScheduleORM:
        stmt = select(PlanningScheduleORM).where(
            PlanningScheduleORM.schedule_id == schedule_id,
            PlanningScheduleORM.project_id == project_id,
        )
        if for_update:
            stmt = stmt.with_for_update()
        row = self.session.scalar(stmt)
        if row is None:
            raise BuildMindError(
                code="SCHEDULE_NOT_FOUND",
                message=f"Schedule '{schedule_id}' not found for project '{project_id}'.",
                status_code=404,
            )
        return row

    def create_schedule(
        self,
        *,
        project_id: UUID,
        schedule: PlanningSchedule,
        actor_id: str,
    ) -> PlanningSchedule:
        self.ensure_seeded_defaults()
        now = datetime.now(UTC)
        schedule.createdAt = now
        schedule.updatedAt = now
        if not schedule.calendars:
            schedule.calendars = self.list_calendars()
        if not schedule.productivityRecords:
            schedule.productivityRecords = self.list_productivity_records()

        row = PlanningScheduleORM(
            schedule_id=schedule.scheduleId,
            project_id=project_id,
            source_project_revision=schedule.sourceProjectRevision,
            source_quantity_run_id=schedule.sourceQuantityRunId,
            source_estimate_version_id=schedule.sourceEstimateVersionId,
            name=schedule.name,
            schedule_version=schedule.scheduleVersion,
            revision=schedule.revision,
            status=schedule.status,
            start_date=schedule.startDate,
            target_finish_date=schedule.targetFinishDate,
            calendar_id=schedule.calendarId,
            timezone=schedule.timezone,
            engine_version=schedule.engineVersion,
            schedule_json=schedule.model_dump(mode="json"),
            created_by=actor_id,
            created_at=now,
            updated_at=now,
        )
        self.session.add(row)
        self.session.flush()
        self._sync_activity_links(schedule)
        return schedule

    def save_schedule_mutation(
        self,
        *,
        project_id: UUID,
        schedule: PlanningSchedule,
    ) -> PlanningSchedule:
        row = self.get_schedule_row(project_id, schedule.scheduleId, for_update=True)
        now = datetime.now(UTC)
        schedule.updatedAt = now
        row.name = schedule.name
        row.source_project_revision = schedule.sourceProjectRevision
        row.source_quantity_run_id = schedule.sourceQuantityRunId
        row.source_estimate_version_id = schedule.sourceEstimateVersionId
        row.schedule_version = schedule.scheduleVersion
        row.revision = schedule.revision
        row.status = schedule.status
        row.start_date = schedule.startDate
        row.target_finish_date = schedule.targetFinishDate
        row.calendar_id = schedule.calendarId
        row.timezone = schedule.timezone
        row.schedule_json = schedule.model_dump(mode="json")
        row.updated_at = now
        self.session.flush()
        self._sync_activity_links(schedule)
        return schedule

    def _sync_activity_links(self, schedule: PlanningSchedule) -> None:
        self.session.execute(
            delete(ActivityElementLinkORM).where(
                ActivityElementLinkORM.schedule_id == schedule.scheduleId
            )
        )
        alc_by_act: dict[str, list[tuple[str, int]]] = {}
        for alc in schedule.costAllocations:
            alc_by_act.setdefault(alc.activityId, []).append(
                (alc.boqItemId, alc.allocatedAmountPaise)
            )
        seen_ids: set[str] = set()
        for act in schedule.activities:
            for eid in act.linkedElementIds:
                lid = hashlib.sha256(
                    f"{schedule.scheduleId}|{act.activityId}|el|{eid}".encode()
                ).hexdigest()[:64]
                if lid in seen_ids:
                    continue
                seen_ids.add(lid)
                self.session.add(
                    ActivityElementLinkORM(
                        link_id=lid,
                        schedule_id=schedule.scheduleId,
                        activity_id=act.activityId,
                        element_id=eid,
                        boq_item_id=None,
                        allocated_paise=0,
                        bim_role=act.bimRole,
                    )
                )
            for bid, paise in alc_by_act.get(act.activityId, []):
                lid = hashlib.sha256(
                    f"{schedule.scheduleId}|{act.activityId}|boq|{bid}".encode()
                ).hexdigest()[:64]
                if lid in seen_ids:
                    continue
                seen_ids.add(lid)
                self.session.add(
                    ActivityElementLinkORM(
                        link_id=lid,
                        schedule_id=schedule.scheduleId,
                        activity_id=act.activityId,
                        element_id=None,
                        boq_item_id=bid,
                        allocated_paise=paise,
                        bim_role=act.bimRole,
                    )
                )
        self.session.flush()

    def save_cpm_run(self, cpm: CPMCalculationResult) -> None:
        self.session.add(
            ScheduleCalculationRunORM(
                run_id=f"crun-{str(uuid4())[:12]}",
                schedule_id=cpm.scheduleId,
                schedule_revision=cpm.scheduleRevision,
                source_project_revision=cpm.sourceProjectRevision,
                engine_version=cpm.engineVersion,
                calculated_finish_date=cpm.calculatedFinishDate,
                total_duration_days=cpm.totalWorkingDurationDays,
                result_json=cpm.model_dump(mode="json"),
            )
        )
        self.session.flush()

    def get_latest_cpm_run(
        self, schedule_id: str, schedule_revision: int
    ) -> CPMCalculationResult | None:
        row = self.session.scalar(
            select(ScheduleCalculationRunORM)
            .where(
                ScheduleCalculationRunORM.schedule_id == schedule_id,
                ScheduleCalculationRunORM.schedule_revision == schedule_revision,
            )
            .order_by(ScheduleCalculationRunORM.created_at.desc())
        )
        if row is None:
            return None
        return CPMCalculationResult.model_validate(row.result_json)

    def create_immutable_version(
        self,
        *,
        project_id: UUID,
        schedule: PlanningSchedule,
        cpm: CPMCalculationResult,
        snapshot_kind: str,
        notes: str,
        actor_id: str,
    ) -> dict[str, Any]:
        max_ver = self.session.scalar(
            select(func.coalesce(func.max(ScheduleVersionORM.schedule_version), 0)).where(
                ScheduleVersionORM.schedule_id == schedule.scheduleId
            )
        )
        next_ver = int(max_ver or 0) + 1
        allocated_paise = sum(
            r.allocatedCostPaise for r in cpm.activities if r.activityType != "summary"
        )
        vid = f"sver-{str(uuid4())[:12]}"
        snap_sched = schedule.model_copy(deep=True)
        snap_sched.scheduleVersion = next_ver
        snap_sched.status = snapshot_kind  # type: ignore[assignment]

        row = ScheduleVersionORM(
            version_id=vid,
            schedule_id=schedule.scheduleId,
            project_id=project_id,
            schedule_version=next_ver,
            snapshot_kind=snapshot_kind,
            source_project_revision=schedule.sourceProjectRevision,
            source_estimate_version_id=schedule.sourceEstimateVersionId,
            calculated_finish_date=cpm.calculatedFinishDate,
            total_duration_days=cpm.totalWorkingDurationDays,
            allocated_budget_paise=allocated_paise,
            schedule_json=snap_sched.model_dump(mode="json"),
            cpm_result_json=cpm.model_dump(mode="json"),
            notes=notes,
            created_by=actor_id,
        )
        self.session.add(row)
        self.session.flush()
        return {
            "versionId": vid,
            "scheduleId": schedule.scheduleId,
            "scheduleVersion": next_ver,
            "snapshotKind": snapshot_kind,
            "sourceProjectRevision": schedule.sourceProjectRevision,
            "sourceEstimateVersionId": schedule.sourceEstimateVersionId,
            "calculatedFinishDate": cpm.calculatedFinishDate,
            "totalDurationDays": cpm.totalWorkingDurationDays,
            "allocatedBudgetPaise": allocated_paise,
            "allocatedBudgetInr": f"{allocated_paise / 100:.2f}",
            "notes": notes,
            "createdBy": actor_id,
            "createdAt": row.created_at.isoformat()
            if row.created_at
            else datetime.now(UTC).isoformat(),
        }

    def list_versions(self, schedule_id: str) -> list[dict[str, Any]]:
        rows = self.session.scalars(
            select(ScheduleVersionORM)
            .where(ScheduleVersionORM.schedule_id == schedule_id)
            .order_by(ScheduleVersionORM.schedule_version.desc())
        ).all()
        return [
            {
                "versionId": r.version_id,
                "scheduleId": r.schedule_id,
                "scheduleVersion": r.schedule_version,
                "snapshotKind": r.snapshot_kind,
                "sourceProjectRevision": r.source_project_revision,
                "sourceEstimateVersionId": r.source_estimate_version_id,
                "calculatedFinishDate": r.calculated_finish_date,
                "totalDurationDays": r.total_duration_days,
                "allocatedBudgetPaise": int(r.allocated_budget_paise),
                "allocatedBudgetInr": f"{int(r.allocated_budget_paise) / 100:.2f}",
                "notes": r.notes,
                "createdBy": r.created_by,
                "createdAt": r.created_at.isoformat(),
            }
            for r in rows
        ]

    def get_version_row(self, schedule_id: str, version_id: str) -> ScheduleVersionORM | None:
        return self.session.scalar(
            select(ScheduleVersionORM).where(
                ScheduleVersionORM.schedule_id == schedule_id,
                ScheduleVersionORM.version_id == version_id,
            )
        )

    def get_latest_baseline_row(self, schedule_id: str) -> ScheduleVersionORM | None:
        return self.session.scalar(
            select(ScheduleVersionORM)
            .where(
                ScheduleVersionORM.schedule_id == schedule_id,
                ScheduleVersionORM.snapshot_kind == "baseline",
            )
            .order_by(ScheduleVersionORM.schedule_version.desc())
        )

    def append_progress_record(
        self, *, project_id: UUID, schedule_id: str, pr: ProgressRecord
    ) -> ProgressRecord:
        self.session.add(
            ProgressRecordORM(
                progress_id=pr.progressId,
                schedule_id=schedule_id,
                project_id=project_id,
                activity_id=pr.activityId,
                status_date=pr.statusDate,
                actual_start=pr.actualStart,
                actual_finish=pr.actualFinish,
                physical_percent_complete=pr.physicalPercentComplete,
                actual_quantity=pr.actualQuantity,
                remaining_duration_days=pr.remainingDurationDays,
                actual_cost_paise=pr.actualCostPaise,
                status=pr.status,
                notes=pr.notes,
                source=pr.source,
                recorded_by=pr.recordedBy,
                recorded_at=pr.recordedAt,
            )
        )
        self.session.flush()
        return pr

    def list_progress_records(self, schedule_id: str) -> list[ProgressRecord]:
        rows = self.session.scalars(
            select(ProgressRecordORM)
            .where(ProgressRecordORM.schedule_id == schedule_id)
            .order_by(ProgressRecordORM.status_date, ProgressRecordORM.recorded_at)
        ).all()
        return [
            ProgressRecord(
                progressId=r.progress_id,
                activityId=r.activity_id,
                statusDate=r.status_date,
                actualStart=r.actual_start,
                actualFinish=r.actual_finish,
                physicalPercentComplete=r.physical_percent_complete,
                actualQuantity=r.actual_quantity,
                remainingDurationDays=r.remaining_duration_days,
                actualCostInr=f"{int(r.actual_cost_paise) / 100:.2f}",
                actualCostPaise=int(r.actual_cost_paise),
                status=r.status,  # type: ignore[arg-type]
                notes=r.notes,
                source=r.source,
                recordedBy=r.recorded_by,
                recordedAt=r.recorded_at,
            )
            for r in rows
        ]

    def save_cashflow_run(
        self,
        *,
        schedule_id: str,
        schedule_revision: int,
        granularity: str,
        cf: CashFlowReport,
        sc: SCurveReport,
        ev: EarnedValueReport,
    ) -> None:
        self.session.add(
            CashFlowRunORM(
                run_id=f"cfrun-{str(uuid4())[:12]}",
                schedule_id=schedule_id,
                schedule_revision=schedule_revision,
                granularity=granularity,
                allocated_budget_paise=cf.allocatedBudgetPaise,
                unallocated_budget_paise=cf.unallocatedBudgetPaise,
                report_json=cf.model_dump(mode="json"),
                s_curve_json=sc.model_dump(mode="json"),
                evm_json=ev.model_dump(mode="json"),
            )
        )
        self.session.flush()
