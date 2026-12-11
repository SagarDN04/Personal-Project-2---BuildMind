"""Typed transactional planning command handler for Phase 4 schedule modifications."""

from __future__ import annotations

from typing import Any, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from buildmind.config import ActorContext, BuildMindError
from buildmind.repositories.estimation_repo import EstimationRepository
from buildmind.repositories.planning_repo import PlanningRepository
from buildmind.repositories.project_repo import ProjectRepository
from buildmind.schema import ProjectModel
from buildmind_costing import CostEstimateResult
from buildmind_scheduling import (
    ActivityConstraint,
    ActivityDependency,
    CPMCalculationResult,
    ConstructionCalendar,
    CostAllocationError,
    PaymentTermsConfig,
    PlanningSchedule,
    ResourceAssignment,
    ScheduleActivity,
    ScheduleGraphError,
    WBSNode,
    allocate_boq_item,
    calculate_cpm_schedule,
    compute_duration_from_productivity,
    validate_and_reconcile_allocations,
    validate_wbs_tree,
)


class ScheduleCommandRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    commandType: Literal[
        "AddWBS",
        "UpdateWBS",
        "DeleteWBS",
        "AddActivity",
        "UpdateActivity",
        "DuplicateActivity",
        "DeleteActivity",
        "AddDependency",
        "DeleteDependency",
        "UpdateCalendar",
        "AssignResource",
        "AllocateCost",
        "RemoveCostAllocation",
        "UpdatePaymentTerms",
        "UpdateScheduleSettings",
        "LinkEstimateVersion",
    ]
    payload: dict[str, Any] = Field(default_factory=dict)
    expectedRevision: int


def _load_estimate_if_linked(
    est_repo: EstimationRepository,
    project_id: UUID,
    estimate_version_id: str | None,
) -> CostEstimateResult | None:
    if not estimate_version_id:
        return None
    return est_repo.get_estimate(project_id, estimate_version_id)


def _all_project_element_ids(model: ProjectModel) -> set[str]:
    els = model.elements
    ids = (
        [w.id for w in els.walls]
        + [o.id for o in els.openings]
        + [r.id for r in els.rooms]
        + [s.id for s in els.slabs]
        + [c.id for c in els.columns]
        + [b.id for b in els.beams]
        + [st.id for st in els.stairs]
    )
    return set(ids)


def execute_schedule_command(
    session: Session,
    *,
    project_id: UUID,
    schedule_id: str,
    cmd: ScheduleCommandRequest,
    actor: ActorContext,
) -> tuple[PlanningSchedule, CPMCalculationResult]:
    """
    Validate, execute against a candidate PlanningSchedule, run CPM & cost allocation
    verification, increment revision atomically, and persist.
    """
    _ = actor
    p_repo = ProjectRepository(session)
    proj_row = p_row = p_repo.get_project(project_id)
    if proj_row is None:
        raise BuildMindError(
            code="PROJECT_NOT_FOUND",
            message=f"Project '{project_id}' not found.",
            status_code=404,
        )
    model = ProjectModel.model_validate(p_row.canonical_model)
    valid_el_ids = _all_project_element_ids(model)

    plan_repo = PlanningRepository(session)
    est_repo = EstimationRepository(session)

    sched_row = plan_repo.get_schedule_row(project_id, schedule_id, for_update=True)
    if sched_row.revision != cmd.expectedRevision:
        raise BuildMindError(
            code="SCHEDULE_REVISION_CONFLICT",
            message=(
                f"Expected schedule revision {cmd.expectedRevision}, "
                f"actual revision is {sched_row.revision}."
            ),
            status_code=409,
            details={
                "expectedRevision": cmd.expectedRevision,
                "actualRevision": sched_row.revision,
            },
        )

    cand = PlanningSchedule.model_validate(sched_row.schedule_json)
    p = cmd.payload
    ctype = cmd.commandType

    try:
        if ctype == "AddWBS":
            node = WBSNode.model_validate(p)
            cand.wbsNodes.append(node)
            validate_wbs_tree(cand.wbsNodes)

        elif ctype == "UpdateWBS":
            wid = str(p["wbsId"])
            node = next((w for w in cand.wbsNodes if w.wbsId == wid), None)
            if node is None:
                raise ValueError(f"WBS node '{wid}' not found.")
            for fld in ("name", "code", "description", "parentWbsId", "sortOrder"):
                if fld in p:
                    setattr(node, fld, p[fld])
            validate_wbs_tree(cand.wbsNodes)

        elif ctype == "DeleteWBS":
            wid = str(p["wbsId"])
            if any(a.wbsId == wid for a in cand.activities):
                raise ValueError("Cannot delete WBS node while activities are assigned to it.")
            if any(w.parentWbsId == wid for w in cand.wbsNodes):
                raise ValueError("Cannot delete WBS node with active child WBS nodes.")
            cand.wbsNodes = [w for w in cand.wbsNodes if w.wbsId != wid]

        elif ctype == "AddActivity":
            act = ScheduleActivity.model_validate(p)
            for eid in act.linkedElementIds:
                if eid not in valid_el_ids:
                    raise ValueError(
                        f"Linked BIM element '{eid}' does not exist in current canonical model rev {model.revision}."
                    )
            cand.activities.append(act)

        elif ctype == "UpdateActivity":
            aid = str(p["activityId"])
            act = next((a for a in cand.activities if a.activityId == aid), None)
            if act is None:
                raise ValueError(f"Activity '{aid}' not found.")
            for fld in (
                "name",
                "code",
                "description",
                "wbsId",
                "activityType",
                "calendarId",
                "costProfile",
                "bimRole",
                "notes",
                "sortOrder",
                "durationSource",
                "quantity",
                "quantityUnit",
                "productivityId",
                "productivityRate",
                "crewCount",
                "linkedBoqItemIds",
            ):
                if fld in p:
                    setattr(act, fld, p[fld])
            if "constraint" in p and p["constraint"] is not None:
                act.constraint = ActivityConstraint.model_validate(p["constraint"])
            if "linkedElementIds" in p and p["linkedElementIds"] is not None:
                for eid in p["linkedElementIds"]:
                    if eid not in valid_el_ids:
                        raise ValueError(
                            f"Linked BIM element '{eid}' not found in canonical model rev {model.revision}."
                        )
                act.linkedElementIds = list(p["linkedElementIds"])
            if "durationDays" in p:
                dur_val = float(p["durationDays"])
                if act.activityType == "milestone" and abs(dur_val) > 1e-9:
                    raise ValueError("Milestones must have durationDays = 0.")
                act.durationDays = max(0.0, dur_val)
            elif p.get("recomputeFromProductivity") and act.quantity is not None and act.productivityRate:
                act.durationDays = compute_duration_from_productivity(
                    act.quantity, act.productivityRate, act.crewCount
                )
                act.durationSource = "quantity_derived"

        elif ctype == "DuplicateActivity":
            aid = str(p["activityId"])
            orig = next((a for a in cand.activities if a.activityId == aid), None)
            if orig is None:
                raise ValueError(f"Activity '{aid}' not found.")
            dup = orig.model_copy(deep=True)
            dup.activityId = f"act-{str(uuid4())[:8]}"
            dup.code = f"{orig.code}-COPY"
            dup.name = f"{orig.name} (Copy)"
            cand.activities.append(dup)

        elif ctype == "DeleteActivity":
            aid = str(p["activityId"])
            cand.activities = [a for a in cand.activities if a.activityId != aid]
            cand.dependencies = [
                d
                for d in cand.dependencies
                if d.predecessorActivityId != aid and d.successorActivityId != aid
            ]
            cand.resourceAssignments = [
                r for r in cand.resourceAssignments if r.activityId != aid
            ]
            cand.costAllocations = [
                c for c in cand.costAllocations if c.activityId != aid
            ]

        elif ctype == "AddDependency":
            dep = ActivityDependency.model_validate(p)
            cand.dependencies.append(dep)

        elif ctype == "DeleteDependency":
            did = str(p["dependencyId"])
            cand.dependencies = [d for d in cand.dependencies if d.dependencyId != did]

        elif ctype == "UpdateCalendar":
            cal = ConstructionCalendar.model_validate(p["calendar"])
            cal.calendarVersion += 1
            cand.calendars = [c for c in cand.calendars if c.calendarId != cal.calendarId]
            cand.calendars.append(cal)
            if p.get("setAsProjectCalendar"):
                cand.calendarId = cal.calendarId
            plan_repo.upsert_calendar(cal)

        elif ctype == "AssignResource":
            aid = str(p["activityId"])
            rid = str(p["resourceId"])
            units = float(p.get("unitsPerDay", 1.0))
            if not any(a.activityId == aid for a in cand.activities):
                raise ValueError(f"Activity '{aid}' not found.")
            if not any(r.resourceId == rid for r in cand.resources):
                raise ValueError(f"Resource '{rid}' not found.")
            cand.resourceAssignments = [
                x
                for x in cand.resourceAssignments
                if not (x.activityId == aid and x.resourceId == rid)
            ]
            cand.resourceAssignments.append(
                ResourceAssignment(activityId=aid, resourceId=rid, unitsPerDay=units)
            )
            act = next(a for a in cand.activities if a.activityId == aid)
            if rid not in act.assignedResourceIds:
                act.assignedResourceIds.append(rid)

        elif ctype == "AllocateCost":
            est_id = str(p.get("estimateVersionId") or cand.sourceEstimateVersionId or "")
            est = _load_estimate_if_linked(est_repo, project_id, est_id)
            if est is None:
                raise CostAllocationError(
                    "ESTIMATE_REQUIRED_FOR_ALLOCATION",
                    "Save or link an immutable Phase 3 Estimate snapshot before allocating costs.",
                )
            cand.sourceEstimateVersionId = est.estimateId
            boq_id = str(p["boqItemId"])
            est_line = next((x for x in est.lineItems if x.boqLineId == boq_id), None)
            if est_line is None:
                raise CostAllocationError(
                    "BOQ_ITEM_NOT_FOUND",
                    f"BOQ item '{boq_id}' not found in estimate '{est.estimateId}'.",
                )
            alc = allocate_boq_item(
                cand.scheduleId,
                est.estimateId,
                str(p["activityId"]),
                boq_id,
                est_line.itemCode,
                method=str(p.get("allocationMethod", "percentage")),
                percentage=float(p.get("allocationPercentage", 100.0)),
                manual_amount_inr=p.get("manualAmountInr"),
                boq_line_total_inr=est_line.lineAmountInr if est_line.lineAmountPaise > 0 else None,
                allocated_quantity=p.get("allocatedQuantity"),
                assumptions=str(p.get("assumptions", "")),
            )
            cand.costAllocations.append(alc)

        elif ctype == "RemoveCostAllocation":
            alcid = str(p["allocationId"])
            cand.costAllocations = [
                a for a in cand.costAllocations if a.allocationId != alcid
            ]

        elif ctype == "UpdatePaymentTerms":
            cand.paymentTerms = PaymentTermsConfig.model_validate(p)

        elif ctype == "UpdateScheduleSettings":
            for fld in (
                "name",
                "startDate",
                "targetFinishDate",
                "statusDate",
                "calendarId",
                "timezone",
                "allowNegativeLag",
            ):
                if fld in p:
                    setattr(cand, fld, p[fld])

        elif ctype == "LinkEstimateVersion":
            est_id = str(p["estimateVersionId"])
            est = _load_estimate_if_linked(est_repo, project_id, est_id)
            if est is None:
                raise ValueError(f"Saved estimate '{est_id}' not found.")
            cand.sourceEstimateVersionId = est.estimateId

        # Run full deterministic CPM & cost allocation validation BEFORE commit
        est = _load_estimate_if_linked(est_repo, project_id, cand.sourceEstimateVersionId)
        validate_and_reconcile_allocations(cand, est)
        cpm_res = calculate_cpm_schedule(cand)

    except ScheduleGraphError as exc:
        raise BuildMindError(
            code=exc.code,
            message=exc.message,
            status_code=422,
            details={"cyclePath": exc.cycle_path},
        ) from exc
    except CostAllocationError as exc:
        raise BuildMindError(
            code=exc.code,
            message=exc.message,
            status_code=422,
        ) from exc
    except (ValueError, KeyError, TypeError) as exc:
        raise BuildMindError(
            code="SCHEDULE_COMMAND_INVALID",
            message=str(exc),
            status_code=422,
        ) from exc

    cand.revision += 1
    if cand.status == "draft" and cand.activities:
        cand.status = "calculated"
    cpm_res.scheduleRevision = cand.revision
    saved = plan_repo.save_schedule_mutation(project_id=project_id, schedule=cand)
    plan_repo.save_cpm_run(cpm_res)
    return (saved, cpm_res)
