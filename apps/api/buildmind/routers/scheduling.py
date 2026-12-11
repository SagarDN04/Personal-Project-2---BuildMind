"""Phase 4 REST API router: WBS, Activity Generation, CPM, 4D Simulation, Resources, Cash Flow, S-Curve, EVM & Progress."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from buildmind.config import ActorContext, BuildMindError, get_current_actor
from buildmind.database.session import get_db_session
from buildmind.repositories.estimation_repo import EstimationRepository
from buildmind.repositories.planning_repo import PlanningRepository
from buildmind.repositories.project_repo import ProjectRepository
from buildmind.schema import ProjectModel
from buildmind.services.planning_service import (
    ScheduleCommandRequest,
    execute_schedule_command,
)
from buildmind_costing import CostEstimateResult
from buildmind_costing.decimal_utils import fmt_inr, round_inr, to_decimal, to_paise
from buildmind_quantity import calculate_quantities_and_boq
from buildmind_scheduling import (
    CPMCalculationResult,
    ConstructionCalendar,
    GeneratedSchedulePreview,
    PlanningSchedule,
    ProductivityRecord,
    ProgressRecord,
    ScheduleGraphError,
    analyze_resource_demand,
    calculate_cashflow_report,
    calculate_cpm_schedule,
    calculate_schedule_evm,
    compare_schedules,
    compute_simulation_frame,
    default_residential_wbs,
    evaluate_what_if_scenario,
    generate_s_curve,
    merge_generated_preview_into_schedule,
    preview_generated_activities,
)

router = APIRouter(tags=["scheduling"])


class StrictSchedReq(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CreateScheduleRequest(StrictSchedReq):
    name: str = Field(default="Master Construction Schedule", min_length=2, max_length=200)
    startDate: str = Field(default_factory=lambda: date.today().isoformat())
    targetFinishDate: str | None = None
    calendarId: str = "cal-mon-sat"
    sourceEstimateVersionId: str | None = None


class GeneratePreviewRequest(StrictSchedReq):
    includeNonModelledTemplates: bool = True
    estimateVersionId: str | None = None


class ApproveGenerateRequest(StrictSchedReq):
    expectedRevision: int
    preview: GeneratedSchedulePreview


class SaveBaselineRequest(StrictSchedReq):
    snapshotKind: Literal["baseline", "revised", "archived"] = "baseline"
    notes: str = ""


class CompareSchedulesRequest(StrictSchedReq):
    baselineVersionId: str | None = None
    targetVersionId: str | None = None


class WhatIfRequest(StrictSchedReq):
    newStartDate: str | None = None
    calendarId: str | None = None
    crewMultiplier: float | None = Field(default=None, gt=0.1, le=10.0)
    delayActivityId: str | None = None
    delayDays: float = 0.0


class RecordProgressRequest(StrictSchedReq):
    activityId: str
    statusDate: str
    actualStart: str | None = None
    actualFinish: str | None = None
    physicalPercentComplete: float = Field(..., ge=0.0, le=100.0)
    actualQuantity: float | None = Field(default=None, ge=0.0)
    remainingDurationDays: float | None = Field(default=None, ge=0.0)
    actualCostInr: str | float | int = "0.00"
    status: Literal["not_started", "in_progress", "completed", "on_hold"] = "in_progress"
    notes: str = ""
    source: str = "Site Progress Log"


def _load_schedule_context(
    session: Session, project_id: UUID, schedule_id: str
) -> tuple[ProjectModel, PlanningSchedule, CostEstimateResult | None, PlanningRepository, EstimationRepository]:
    proj_repo = ProjectRepository(session)
    p_row = proj_repo.get_project(project_id)
    if p_row is None:
        raise BuildMindError(
            code="PROJECT_NOT_FOUND",
            message=f"Project '{project_id}' not found.",
            status_code=404,
        )
    model = ProjectModel.model_validate(p_row.canonical_model)
    plan_repo = PlanningRepository(session)
    est_repo = EstimationRepository(session)
    s_row = plan_repo.get_schedule_row(project_id, schedule_id)
    sched = PlanningSchedule.model_validate(s_row.schedule_json)
    sched.progressRecords = plan_repo.list_progress_records(schedule_id)
    est: CostEstimateResult | None = None
    if sched.sourceEstimateVersionId:
        est = est_repo.get_estimate(project_id, sched.sourceEstimateVersionId)
    return (model, sched, est, plan_repo, est_repo)


def _ensure_cpm(
    plan_repo: PlanningRepository, sched: PlanningSchedule
) -> CPMCalculationResult:
    cached = plan_repo.get_latest_cpm_run(sched.scheduleId, sched.revision)
    if cached is not None and not sched.progressRecords:
        return cached
    cpm = calculate_cpm_schedule(sched)
    if cached is None:
        plan_repo.save_cpm_run(cpm)
    return cpm


@router.get("/calendars", response_model=list[ConstructionCalendar])
def list_construction_calendars(
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> list[ConstructionCalendar]:
    _ = actor
    repo = PlanningRepository(session)
    cals = repo.list_calendars()
    session.commit()
    return cals


@router.get("/productivity-records", response_model=list[ProductivityRecord])
def list_productivity_rates(
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> list[ProductivityRecord]:
    _ = actor
    repo = PlanningRepository(session)
    recs = repo.list_productivity_records()
    session.commit()
    return recs


@router.get("/projects/{project_id}/schedules", response_model=list[dict[str, Any]])
def list_project_schedules(
    project_id: UUID,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> list[dict[str, Any]]:
    _ = actor
    proj_repo = ProjectRepository(session)
    p_row = proj_repo.get_project(project_id)
    if p_row is None:
        raise BuildMindError(
            code="PROJECT_NOT_FOUND", message=f"Project '{project_id}' not found.", status_code=404
        )
    repo = PlanningRepository(session)
    rows = repo.list_schedules_for_project(project_id)
    est_repo = EstimationRepository(session)
    latest_est = est_repo.list_estimates(project_id)
    latest_est_id = latest_est[0]["estimateId"] if latest_est else None
    out: list[dict[str, Any]] = []
    for r in rows:
        is_geom_stale = r.source_project_revision != p_row.current_revision
        is_est_stale = (
            bool(latest_est_id)
            and bool(r.source_estimate_version_id)
            and r.source_estimate_version_id != latest_est_id
        )
        out.append(
            {
                "scheduleId": r.schedule_id,
                "projectId": str(r.project_id),
                "name": r.name,
                "revision": r.revision,
                "scheduleVersion": r.schedule_version,
                "status": r.status,
                "startDate": r.start_date,
                "targetFinishDate": r.target_finish_date,
                "calendarId": r.calendar_id,
                "sourceProjectRevision": r.source_project_revision,
                "sourceEstimateVersionId": r.source_estimate_version_id,
                "isGeometryStale": is_geom_stale,
                "isEstimateStale": is_est_stale,
                "updatedAt": r.updated_at.isoformat(),
            }
        )
    return out


@router.post("/projects/{project_id}/schedules", response_model=dict[str, Any], status_code=201)
def create_project_schedule(
    project_id: UUID,
    body: CreateScheduleRequest,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> dict[str, Any]:
    proj_repo = ProjectRepository(session)
    p_row = proj_repo.get_project(project_id)
    if p_row is None:
        raise BuildMindError(
            code="PROJECT_NOT_FOUND", message=f"Project '{project_id}' not found.", status_code=404
        )
    model = ProjectModel.model_validate(p_row.canonical_model)
    est_repo = EstimationRepository(session)
    plan_repo = PlanningRepository(session)

    est_id = body.sourceEstimateVersionId
    if est_id is None:
        saved_est = est_repo.list_estimates(project_id)
        if saved_est:
            est_id = saved_est[0]["estimateId"]

    sched = PlanningSchedule(
        projectId=str(project_id),
        sourceProjectRevision=model.revision,
        sourceEstimateVersionId=est_id,
        name=body.name,
        startDate=body.startDate,
        targetFinishDate=body.targetFinishDate,
        calendarId=body.calendarId,
        wbsNodes=default_residential_wbs([lv.id for lv in model.levels]),
    )
    saved = plan_repo.create_schedule(
        project_id=project_id, schedule=sched, actor_id=actor.actor_id
    )
    cpm = calculate_cpm_schedule(saved)
    plan_repo.save_cpm_run(cpm)
    session.commit()
    return {
        "schedule": saved.model_dump(mode="json"),
        "cpm": cpm.model_dump(mode="json"),
        "isGeometryStale": False,
        "isEstimateStale": False,
    }


@router.get("/projects/{project_id}/schedules/{schedule_id}", response_model=dict[str, Any])
def get_project_schedule(
    project_id: UUID,
    schedule_id: str,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> dict[str, Any]:
    _ = actor
    model, sched, est, plan_repo, est_repo = _load_schedule_context(
        session, project_id, schedule_id
    )
    cpm = _ensure_cpm(plan_repo, sched)
    latest_est = est_repo.list_estimates(project_id)
    latest_est_id = latest_est[0]["estimateId"] if latest_est else None
    is_geom_stale = sched.sourceProjectRevision != model.revision
    is_est_stale = (
        bool(latest_est_id)
        and bool(sched.sourceEstimateVersionId)
        and sched.sourceEstimateVersionId != latest_est_id
    )
    session.commit()
    return {
        "schedule": sched.model_dump(mode="json"),
        "cpm": cpm.model_dump(mode="json"),
        "isGeometryStale": is_geom_stale,
        "isEstimateStale": is_est_stale,
        "currentProjectRevision": model.revision,
        "latestEstimateId": latest_est_id,
    }


@router.post("/projects/{project_id}/schedules/{schedule_id}/commands", response_model=dict[str, Any])
def post_schedule_command(
    project_id: UUID,
    schedule_id: str,
    body: ScheduleCommandRequest,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> dict[str, Any]:
    saved, cpm = execute_schedule_command(
        session, project_id=project_id, schedule_id=schedule_id, cmd=body, actor=actor
    )
    session.commit()
    return {
        "schedule": saved.model_dump(mode="json"),
        "cpm": cpm.model_dump(mode="json"),
    }


@router.post(
    "/projects/{project_id}/schedules/{schedule_id}/generate/preview",
    response_model=GeneratedSchedulePreview,
)
def generate_schedule_preview(
    project_id: UUID,
    schedule_id: str,
    body: GeneratePreviewRequest,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> GeneratedSchedulePreview:
    _ = actor
    model, sched, est, _, est_repo = _load_schedule_context(
        session, project_id, schedule_id
    )
    cfg = est_repo.get_measurement_config(project_id)
    takeoff = calculate_quantities_and_boq(model, cfg)
    est_use = est
    if body.estimateVersionId:
        est_use = est_repo.get_estimate(project_id, body.estimateVersionId) or est
    preview = preview_generated_activities(
        model,
        takeoff,
        est_use,
        schedule_id=sched.scheduleId,
        calendar_id=sched.calendarId,
        include_non_modelled_templates=body.includeNonModelledTemplates,
    )
    session.commit()
    return preview


@router.post(
    "/projects/{project_id}/schedules/{schedule_id}/generate/approve",
    response_model=dict[str, Any],
)
def approve_generated_schedule(
    project_id: UUID,
    schedule_id: str,
    body: ApproveGenerateRequest,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> dict[str, Any]:
    _ = actor
    plan_repo = PlanningRepository(session)
    row = plan_repo.get_schedule_row(project_id, schedule_id, for_update=True)
    if row.revision != body.expectedRevision:
        raise BuildMindError(
            code="SCHEDULE_REVISION_CONFLICT",
            message=f"Expected revision {body.expectedRevision}, actual revision is {row.revision}.",
            status_code=409,
        )
    sched = PlanningSchedule.model_validate(row.schedule_json)
    merge_generated_preview_into_schedule(sched, body.preview)
    sched.revision += 1
    sched.status = "calculated"
    cpm = calculate_cpm_schedule(sched)
    saved = plan_repo.save_schedule_mutation(project_id=project_id, schedule=sched)
    plan_repo.save_cpm_run(cpm)
    session.commit()
    return {
        "schedule": saved.model_dump(mode="json"),
        "cpm": cpm.model_dump(mode="json"),
    }


@router.post(
    "/projects/{project_id}/schedules/{schedule_id}/calculate",
    response_model=CPMCalculationResult,
)
def calculate_schedule_endpoint(
    project_id: UUID,
    schedule_id: str,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> CPMCalculationResult:
    _ = actor
    _, sched, _, plan_repo, _ = _load_schedule_context(session, project_id, schedule_id)
    try:
        cpm = calculate_cpm_schedule(sched)
    except ScheduleGraphError as exc:
        raise BuildMindError(
            code=exc.code,
            message=exc.message,
            status_code=422,
            details={"cyclePath": exc.cycle_path},
        ) from exc
    plan_repo.save_cpm_run(cpm)
    session.commit()
    return cpm


@router.get("/projects/{project_id}/schedules/{schedule_id}/critical-path", response_model=dict[str, Any])
def get_critical_path(
    project_id: UUID,
    schedule_id: str,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> dict[str, Any]:
    _ = actor
    _, sched, _, plan_repo, _ = _load_schedule_context(session, project_id, schedule_id)
    cpm = _ensure_cpm(plan_repo, sched)
    session.commit()
    return {
        "scheduleId": sched.scheduleId,
        "criticalActivityIds": cpm.criticalActivityIds,
        "criticalPaths": cpm.criticalPaths,
        "totalWorkingDurationDays": cpm.totalWorkingDurationDays,
        "calculatedFinishDate": cpm.calculatedFinishDate,
    }


@router.get("/projects/{project_id}/schedules/{schedule_id}/versions", response_model=list[dict[str, Any]])
def list_schedule_versions(
    project_id: UUID,
    schedule_id: str,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> list[dict[str, Any]]:
    _ = actor
    _, _, _, plan_repo, _ = _load_schedule_context(session, project_id, schedule_id)
    return plan_repo.list_versions(schedule_id)


@router.post("/projects/{project_id}/schedules/{schedule_id}/baselines", response_model=dict[str, Any], status_code=201)
def create_schedule_baseline(
    project_id: UUID,
    schedule_id: str,
    body: SaveBaselineRequest,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> dict[str, Any]:
    _, sched, _, plan_repo, _ = _load_schedule_context(session, project_id, schedule_id)
    cpm = calculate_cpm_schedule(sched)
    ver = plan_repo.create_immutable_version(
        project_id=project_id,
        schedule=sched,
        cpm=cpm,
        snapshot_kind=body.snapshotKind,
        notes=body.notes,
        actor_id=actor.actor_id,
    )
    sched.scheduleVersion = int(ver["scheduleVersion"])
    plan_repo.save_schedule_mutation(project_id=project_id, schedule=sched)
    session.commit()
    return ver


@router.post("/projects/{project_id}/schedules/{schedule_id}/compare", response_model=dict[str, Any])
def compare_schedule_versions_endpoint(
    project_id: UUID,
    schedule_id: str,
    body: CompareSchedulesRequest,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> dict[str, Any]:
    _ = actor
    _, sched, _, plan_repo, _ = _load_schedule_context(session, project_id, schedule_id)
    cur_cpm = _ensure_cpm(plan_repo, sched)

    if body.baselineVersionId:
        b_row = plan_repo.get_version_row(schedule_id, body.baselineVersionId)
    else:
        b_row = plan_repo.get_latest_baseline_row(schedule_id)
    if b_row is None:
        raise BuildMindError(
            code="BASELINE_NOT_FOUND",
            message="No saved schedule baseline exists yet to compare against.",
            status_code=404,
        )
    base_cpm = CPMCalculationResult.model_validate(b_row.cpm_result_json)
    targ_cpm = cur_cpm
    t_label = f"Current Schedule (rev {sched.revision})"
    if body.targetVersionId:
        t_row = plan_repo.get_version_row(schedule_id, body.targetVersionId)
        if t_row is not None:
            targ_cpm = CPMCalculationResult.model_validate(t_row.cpm_result_json)
            t_label = f"Saved v{t_row.schedule_version} ({t_row.snapshot_kind})"

    res = compare_schedules(
        base_cpm,
        targ_cpm,
        baseline_label=f"Baseline v{b_row.schedule_version} ({b_row.snapshot_kind})",
        target_label=t_label,
    )
    session.commit()
    return res.model_dump(mode="json")


@router.post("/projects/{project_id}/schedules/{schedule_id}/what-if", response_model=dict[str, Any])
def evaluate_what_if_endpoint(
    project_id: UUID,
    schedule_id: str,
    body: WhatIfRequest,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> dict[str, Any]:
    _ = actor
    _, sched, _, _, _ = _load_schedule_context(session, project_id, schedule_id)
    _, cand_cpm, cmp_res = evaluate_what_if_scenario(
        sched,
        new_start_date=body.newStartDate,
        calendar_id=body.calendarId,
        crew_multiplier=body.crewMultiplier,
        delay_activity_id=body.delayActivityId,
        delay_days=body.delayDays,
    )
    return {
        "previewCpm": cand_cpm.model_dump(mode="json"),
        "comparison": cmp_res.model_dump(mode="json"),
    }


@router.get("/projects/{project_id}/schedules/{schedule_id}/simulation", response_model=dict[str, Any])
def get_4d_simulation_frame(
    project_id: UUID,
    schedule_id: str,
    queryDate: str | None = Query(default=None),
    mode: Literal["baseline", "current", "actual"] = Query(default="current"),
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> dict[str, Any]:
    _ = actor
    model, sched, _, plan_repo, _ = _load_schedule_context(session, project_id, schedule_id)
    els = model.elements
    el_ids = set(
        [w.id for w in els.walls]
        + [o.id for o in els.openings]
        + [r.id for r in els.rooms]
        + [s.id for s in els.slabs]
        + [c.id for c in els.columns]
        + [b.id for b in els.beams]
        + [st.id for st in els.stairs]
    )

    if mode == "baseline":
        b_row = plan_repo.get_latest_baseline_row(schedule_id)
        if b_row is None:
            raise BuildMindError(
                code="BASELINE_NOT_FOUND",
                message="Save a schedule baseline before simulating Baseline 4D plan.",
                status_code=404,
            )
        b_sched = PlanningSchedule.model_validate(b_row.schedule_json)
        b_cpm = CPMCalculationResult.model_validate(b_row.cpm_result_json)
        frame = compute_simulation_frame(
            b_sched, b_cpm, query_date=queryDate, mode="baseline", model_element_ids=el_ids
        )
    else:
        cpm = _ensure_cpm(plan_repo, sched)
        frame = compute_simulation_frame(
            sched, cpm, query_date=queryDate, mode=mode, model_element_ids=el_ids
        )
    session.commit()
    return frame.model_dump(mode="json")


@router.get("/projects/{project_id}/schedules/{schedule_id}/resources", response_model=dict[str, Any])
def get_resource_demand(
    project_id: UUID,
    schedule_id: str,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> dict[str, Any]:
    _ = actor
    _, sched, _, plan_repo, _ = _load_schedule_context(session, project_id, schedule_id)
    cpm = _ensure_cpm(plan_repo, sched)
    rep = analyze_resource_demand(sched, cpm)
    session.commit()
    return rep.model_dump(mode="json")


@router.get("/projects/{project_id}/schedules/{schedule_id}/cashflow", response_model=dict[str, Any])
def get_cashflow(
    project_id: UUID,
    schedule_id: str,
    granularity: Literal["daily", "weekly", "monthly"] = Query(default="monthly"),
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> dict[str, Any]:
    _ = actor
    _, sched, est, plan_repo, _ = _load_schedule_context(session, project_id, schedule_id)
    cpm = _ensure_cpm(plan_repo, sched)
    cf = calculate_cashflow_report(
        sched,
        cpm,
        estimate_total_paise=est.grandTotalPaise if est else None,
        granularity=granularity,
    )
    sc = generate_s_curve(sched, cpm, granularity=granularity)
    ev = calculate_schedule_evm(
        sched,
        cpm,
        estimate_total_paise=est.grandTotalPaise if est else None,
        estimate_completeness=est.completeness.status if est else "unavailable",
    )
    plan_repo.save_cashflow_run(
        schedule_id=schedule_id,
        schedule_revision=sched.revision,
        granularity=granularity,
        cf=cf,
        sc=sc,
        ev=ev,
    )
    session.commit()
    return cf.model_dump(mode="json")


@router.get("/projects/{project_id}/schedules/{schedule_id}/s-curve", response_model=dict[str, Any])
def get_s_curve(
    project_id: UUID,
    schedule_id: str,
    granularity: Literal["daily", "weekly", "monthly"] = Query(default="monthly"),
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> dict[str, Any]:
    _ = actor
    _, sched, _, plan_repo, _ = _load_schedule_context(session, project_id, schedule_id)
    cpm = _ensure_cpm(plan_repo, sched)
    b_row = plan_repo.get_latest_baseline_row(schedule_id)
    b_sched = PlanningSchedule.model_validate(b_row.schedule_json) if b_row else None
    b_cpm = CPMCalculationResult.model_validate(b_row.cpm_result_json) if b_row else None
    sc = generate_s_curve(
        sched,
        cpm,
        baseline_schedule=b_sched,
        baseline_cpm=b_cpm,
        granularity=granularity,
    )
    session.commit()
    return sc.model_dump(mode="json")


@router.get("/projects/{project_id}/schedules/{schedule_id}/earned-value", response_model=dict[str, Any])
def get_earned_value(
    project_id: UUID,
    schedule_id: str,
    statusDate: str | None = Query(default=None),
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> dict[str, Any]:
    _ = actor
    _, sched, est, plan_repo, _ = _load_schedule_context(session, project_id, schedule_id)
    cpm = _ensure_cpm(plan_repo, sched)
    ev = calculate_schedule_evm(
        sched,
        cpm,
        status_date=statusDate,
        estimate_total_paise=est.grandTotalPaise if est else None,
        estimate_completeness=est.completeness.status if est else "unavailable",
    )
    session.commit()
    return ev.model_dump(mode="json")


@router.post("/projects/{project_id}/schedules/{schedule_id}/progress", response_model=dict[str, Any], status_code=201)
def record_progress_entry(
    project_id: UUID,
    schedule_id: str,
    body: RecordProgressRequest,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> dict[str, Any]:
    _, sched, _, plan_repo, _ = _load_schedule_context(session, project_id, schedule_id)
    if not any(a.activityId == body.activityId for a in sched.activities):
        raise BuildMindError(
            code="ACTIVITY_NOT_FOUND",
            message=f"Activity '{body.activityId}' not found in schedule.",
            status_code=404,
        )
    if body.actualStart and body.actualFinish and body.actualFinish < body.actualStart:
        raise BuildMindError(
            code="INVALID_ACTUAL_DATES",
            message="actualFinish cannot precede actualStart.",
            status_code=422,
        )
    cost_dec = round_inr(to_decimal(body.actualCostInr))
    if cost_dec < Decimal("0.00"):
        raise BuildMindError(
            code="INVALID_ACTUAL_COST",
            message="Actual cost cannot be negative.",
            status_code=422,
        )
    pr = ProgressRecord(
        activityId=body.activityId,
        statusDate=body.statusDate,
        actualStart=body.actualStart,
        actualFinish=body.actualFinish,
        physicalPercentComplete=body.physicalPercentComplete,
        actualQuantity=body.actualQuantity,
        remainingDurationDays=body.remainingDurationDays,
        actualCostInr=fmt_inr(cost_dec),
        actualCostPaise=to_paise(cost_dec),
        status=body.status,
        notes=body.notes,
        source=body.source,
        recordedBy=actor.actor_id,
    )
    plan_repo.append_progress_record(
        project_id=project_id, schedule_id=schedule_id, pr=pr
    )
    sched.statusDate = body.statusDate
    plan_repo.save_schedule_mutation(project_id=project_id, schedule=sched)
    session.commit()
    return pr.model_dump(mode="json")


@router.get("/projects/{project_id}/schedules/{schedule_id}/progress", response_model=list[ProgressRecord])
def list_progress_entries(
    project_id: UUID,
    schedule_id: str,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> list[ProgressRecord]:
    _ = actor
    _, _, _, plan_repo, _ = _load_schedule_context(session, project_id, schedule_id)
    return plan_repo.list_progress_records(schedule_id)
