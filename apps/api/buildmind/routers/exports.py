"""Reports and professional exports endpoints (JSON, XLSX, PDF, DXF, IFC4)."""

from __future__ import annotations

import json
import time
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from buildmind.config import ActorContext, BuildMindError, get_current_actor
from buildmind.database.session import get_db_session
from buildmind.repositories.estimation_repo import EstimationRepository
from buildmind.repositories.planning_repo import PlanningRepository
from buildmind.repositories.project_repo import ProjectRepository
from buildmind.schema import ProjectModel
from buildmind_costing import (
    CostEstimateResult,
    ScenarioKind,
    apply_scenario_rate_profile,
    calculate_cost_estimate,
    scenario_adjustments,
)
from buildmind_exporters import (
    export_dxf,
    export_ifc,
    export_pdf,
    export_schedule_csv,
    export_schedule_json,
    export_schedule_pdf,
    export_schedule_xlsx,
    export_xlsx,
    sanitize_filename,
)
from buildmind_quantity import calculate_quantities_and_boq
from buildmind_scheduling import (
    PlanningSchedule,
    analyze_resource_demand,
    calculate_cashflow_report,
    calculate_cpm_schedule,
    calculate_schedule_evm,
    generate_s_curve,
)

router = APIRouter(prefix="/projects/{project_id}/exports", tags=["exports"])


class CreateExportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    exportFormat: Literal[
        "json",
        "xlsx",
        "pdf",
        "dxf",
        "ifc",
        "schedule_xlsx",
        "schedule_pdf",
        "schedule_csv",
        "schedule_json",
    ]
    estimateId: str | None = None
    scheduleId: str | None = None
    levelId: str | None = None
    rateCatalogId: str = "cat-kolhapur-demo"
    scenario: ScenarioKind = "standard"


@router.post("", response_model=dict[str, Any])
def create_project_export(
    project_id: UUID,
    body: CreateExportRequest,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> dict[str, Any]:
    proj_repo = ProjectRepository(session)
    row = proj_repo.get_project(project_id)
    if row is None:
        raise BuildMindError(
            "PROJECT_NOT_FOUND", f"Project '{project_id}' not found.", status_code=404
        )
    model = ProjectModel.model_validate(row.canonical_model)
    est_repo = EstimationRepository(session)

    if body.exportFormat == "json":
        t0 = time.perf_counter()
        raw = json.dumps(model.model_dump(mode="json"), indent=2).encode("utf-8")
        ms = int((time.perf_counter() - t0) * 1000)
        job = est_repo.save_export_job(
            project_id=project_id,
            project_revision=model.revision,
            estimate_id=None,
            export_format="json",
            file_name=sanitize_filename(
                model.metadata.name, model.revision, "canonical", "json"
            ),
            mime_type="application/json",
            data=raw,
            generation_ms=ms,
            metadata={"schemaVersion": model.schemaVersion},
            actor_id=actor.actor_id,
        )
        session.commit()
        return est_repo._export_summary(job)

    if body.exportFormat == "dxf":
        artifact = export_dxf(model, level_id=body.levelId)
        job = est_repo.save_export_job(
            project_id=project_id,
            project_revision=model.revision,
            estimate_id=None,
            export_format="dxf",
            file_name=artifact.file_name,
            mime_type=artifact.mime_type,
            data=artifact.data,
            generation_ms=artifact.generation_ms,
            metadata=artifact.metadata,
            actor_id=actor.actor_id,
        )
        session.commit()
        return est_repo._export_summary(job)

    if body.exportFormat == "ifc":
        artifact = export_ifc(model)
        meta = dict(artifact.metadata)
        meta["unsupportedNotes"] = artifact.unsupported_notes
        job = est_repo.save_export_job(
            project_id=project_id,
            project_revision=model.revision,
            estimate_id=None,
            export_format="ifc",
            file_name=artifact.file_name,
            mime_type=artifact.mime_type,
            data=artifact.data,
            generation_ms=artifact.generation_ms,
            metadata=meta,
            actor_id=actor.actor_id,
        )
        session.commit()
        return est_repo._export_summary(job)

    # Phase 4 Planning Deliverables (schedule_xlsx, schedule_pdf, schedule_csv, schedule_json)
    if body.exportFormat in (
        "schedule_xlsx",
        "schedule_pdf",
        "schedule_csv",
        "schedule_json",
    ):
        plan_repo = PlanningRepository(session)
        sched_rows = plan_repo.list_schedules_for_project(project_id)
        if body.scheduleId:
            s_row = plan_repo.get_schedule_row(project_id, body.scheduleId)
        elif sched_rows:
            s_row = sched_rows[0]
        else:
            raise BuildMindError(
                code="SCHEDULE_NOT_FOUND",
                message="Create a construction schedule before generating schedule exports.",
                status_code=404,
            )
        sched = PlanningSchedule.model_validate(s_row.schedule_json)
        sched.progressRecords = plan_repo.list_progress_records(sched.scheduleId)
        cpm = calculate_cpm_schedule(sched)
        est_obj: CostEstimateResult | None = None
        if sched.sourceEstimateVersionId:
            est_obj = est_repo.get_estimate(project_id, sched.sourceEstimateVersionId)
        est_paise = est_obj.grandTotalPaise if est_obj else None
        res_rep = analyze_resource_demand(sched, cpm)
        cf_rep = calculate_cashflow_report(sched, cpm, estimate_total_paise=est_paise)
        sc_rep = generate_s_curve(sched, cpm)
        ev_rep = calculate_schedule_evm(
            sched,
            cpm,
            estimate_total_paise=est_paise,
            estimate_completeness=est_obj.completeness.status if est_obj else "unavailable",
        )
        if body.exportFormat == "schedule_xlsx":
            artifact = export_schedule_xlsx(
                model.metadata.name, model.revision, sched, cpm, res_rep, cf_rep, sc_rep, ev_rep
            )
        elif body.exportFormat == "schedule_pdf":
            artifact = export_schedule_pdf(
                model.metadata.name, model.revision, sched, cpm, cf_rep, ev_rep, res_rep
            )
        elif body.exportFormat == "schedule_csv":
            artifact = export_schedule_csv(model.metadata.name, model.revision, cpm)
        else:
            artifact = export_schedule_json(model.metadata.name, model.revision, sched, cpm)
        job = est_repo.save_export_job(
            project_id=project_id,
            project_revision=model.revision,
            estimate_id=sched.sourceEstimateVersionId,
            export_format=body.exportFormat,
            file_name=artifact.file_name,
            mime_type=artifact.mime_type,
            data=artifact.data,
            generation_ms=artifact.generation_ms,
            metadata=artifact.metadata,
            actor_id=actor.actor_id,
        )
        session.commit()
        return est_repo._export_summary(job)

    # Financial / Quantity deliverables (XLSX or PDF)
    cfg = est_repo.get_measurement_config(project_id)
    takeoff = calculate_quantities_and_boq(model, cfg)
    rates = est_repo.list_rates(catalog_id=body.rateCatalogId)

    if body.estimateId:
        estimate = est_repo.get_estimate(project_id, body.estimateId)
    else:
        estimate = calculate_cost_estimate(
            takeoff,
            apply_scenario_rate_profile(rates, body.scenario),
            adjustments=scenario_adjustments(body.scenario),
            rate_catalog_id=body.rateCatalogId,
            estimate_version=0,
        )

    artifact = (
        export_xlsx(model, takeoff, estimate, rates)
        if body.exportFormat == "xlsx"
        else export_pdf(model, takeoff, estimate, rates)
    )
    job = est_repo.save_export_job(
        project_id=project_id,
        project_revision=model.revision,
        estimate_id=body.estimateId,
        export_format=body.exportFormat,
        file_name=artifact.file_name,
        mime_type=artifact.mime_type,
        data=artifact.data,
        generation_ms=artifact.generation_ms,
        metadata=artifact.metadata,
        actor_id=actor.actor_id,
    )
    session.commit()
    return est_repo._export_summary(job)


@router.get("", response_model=list[dict[str, Any]])
def list_project_exports(
    project_id: UUID,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> list[dict[str, Any]]:
    _ = actor
    est_repo = EstimationRepository(session)
    return est_repo.list_export_jobs(project_id)


@router.get("/{export_id}", response_model=dict[str, Any])
def get_project_export(
    project_id: UUID,
    export_id: str,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> dict[str, Any]:
    _ = actor
    est_repo = EstimationRepository(session)
    job = est_repo.get_export_job(project_id, export_id)
    return est_repo._export_summary(job)


@router.get("/{export_id}/download")
def download_project_export(
    project_id: UUID,
    export_id: str,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> Response:
    _ = actor
    est_repo = EstimationRepository(session)
    job = est_repo.get_export_job(project_id, export_id)
    if job.artifact_bytes is None:
        raise BuildMindError(
            "EXPORT_EMPTY", "Export artifact has no binary content.", status_code=404
        )
    return Response(
        content=job.artifact_bytes,
        media_type=job.mime_type,
        headers={
            "Content-Disposition": f'attachment; filename="{job.file_name}"',
            "Cache-Control": "no-store",
        },
    )
