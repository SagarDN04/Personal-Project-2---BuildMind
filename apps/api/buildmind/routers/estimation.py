"""Quantity takeoff, BOQ, 5D Cost Estimation & Scenario comparison endpoints."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from buildmind.config import ActorContext, BuildMindError, get_current_actor
from buildmind.database.session import get_db_session
from buildmind.repositories.estimation_repo import EstimationRepository
from buildmind.repositories.project_repo import ProjectRepository
from buildmind.schema import ProjectModel
from buildmind_costing import (
    CostAdjustmentsConfig,
    CostEstimateResult,
    ScenarioComparisonResult,
    ScenarioKind,
    apply_scenario_rate_profile,
    calculate_cost_estimate,
    compare_estimates,
    scenario_adjustments,
)
from buildmind_quantity import (
    MeasurementConfig,
    QuantityAndBOQResponse,
    calculate_quantities_and_boq,
)

router = APIRouter(prefix="/projects/{project_id}", tags=["estimation"])


class StrictReq(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CalculateQuantitiesRequest(StrictReq):
    config: MeasurementConfig | None = None
    forceRecalculate: bool = True


class CreateEstimateRequest(StrictReq):
    rateCatalogId: str = "cat-kolhapur-demo"
    scenario: ScenarioKind = "standard"
    adjustments: CostAdjustmentsConfig | None = None
    explicitRateOverrides: dict[str, str] = Field(default_factory=dict)
    save: bool = False
    notes: str = ""
    expectedRevision: int | None = None


class CompareEstimatesRequest(StrictReq):
    baselineEstimateId: str | None = None
    scenarioEstimateId: str | None = None
    baselineScenario: ScenarioKind = "standard"
    targetScenario: ScenarioKind = "economy"
    rateCatalogId: str = "cat-kolhapur-demo"


def _load_project_and_qty(
    session: Session,
    project_id: UUID,
    *,
    config_override: MeasurementConfig | None = None,
    force: bool = False,
) -> tuple[ProjectModel, QuantityAndBOQResponse, EstimationRepository]:
    proj_repo = ProjectRepository(session)
    row = proj_repo.get_project(project_id)
    if row is None:
        raise BuildMindError(
            "PROJECT_NOT_FOUND", f"Project '{project_id}' not found.", status_code=404
        )
    model = ProjectModel.model_validate(row.canonical_model)
    est_repo = EstimationRepository(session)

    if config_override is not None:
        cfg = est_repo.save_measurement_config(project_id, config_override)
    else:
        cfg = est_repo.get_measurement_config(project_id)

    cached = (
        None
        if (force or config_override is not None)
        else est_repo.get_cached_quantity_run(
            project_id, model.revision, cfg.configVersion
        )
    )
    if cached is not None:
        return model, cached, est_repo

    qty_res = calculate_quantities_and_boq(model, cfg)
    est_repo.save_quantity_run(project_id, qty_res)
    session.commit()
    return model, qty_res, est_repo


@router.get("/quantities", response_model=QuantityAndBOQResponse)
def get_project_quantities(
    project_id: UUID,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> QuantityAndBOQResponse:
    _ = actor
    _model, qty_res, _repo = _load_project_and_qty(session, project_id, force=False)
    return qty_res


@router.post("/quantities/calculate", response_model=QuantityAndBOQResponse)
def calculate_project_quantities(
    project_id: UUID,
    body: CalculateQuantitiesRequest,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> QuantityAndBOQResponse:
    _ = actor
    _model, qty_res, _repo = _load_project_and_qty(
        session, project_id, config_override=body.config, force=body.forceRecalculate
    )
    return qty_res


@router.get("/boq", response_model=dict[str, Any])
def get_project_boq(
    project_id: UUID,
    rateCatalogId: str = Query(default="cat-kolhapur-demo"),
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> dict[str, Any]:
    _ = actor
    model, qty_res, est_repo = _load_project_and_qty(session, project_id, force=False)
    rates = est_repo.list_rates(catalog_id=rateCatalogId)
    preview_est = calculate_cost_estimate(
        qty_res,
        rates,
        rate_catalog_id=rateCatalogId,
        rate_catalog_version=1,
        estimate_version=0,
    )
    return {
        "projectId": str(model.projectId),
        "projectRevision": model.revision,
        "quantityRunId": qty_res.runId,
        "rateCatalogId": rateCatalogId,
        "summary": qty_res.summary.model_dump(mode="json"),
        "boqLines": [ln.model_dump(mode="json") for ln in preview_est.lineItems],
        "completeness": preview_est.completeness.model_dump(mode="json"),
        "grandTotalInr": preview_est.grandTotalInr,
        "disclaimers": qty_res.disclaimers,
    }


@router.get("/estimates", response_model=list[dict[str, Any]])
def list_project_estimates(
    project_id: UUID,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> list[dict[str, Any]]:
    _ = actor
    proj_repo = ProjectRepository(session)
    row = proj_repo.get_project(project_id)
    if row is None:
        raise BuildMindError(
            "PROJECT_NOT_FOUND", f"Project '{project_id}' not found.", status_code=404
        )
    est_repo = EstimationRepository(session)
    estimates = est_repo.list_estimates(project_id)
    for item in estimates:
        item["isStaleRevision"] = item["projectRevision"] != row.current_revision
        item["currentProjectRevision"] = row.current_revision
    return estimates


@router.post("/estimates", response_model=CostEstimateResult)
def create_or_calculate_estimate(
    project_id: UUID,
    body: CreateEstimateRequest,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> CostEstimateResult:
    model, qty_res, est_repo = _load_project_and_qty(session, project_id, force=False)
    if body.expectedRevision is not None and body.expectedRevision != model.revision:
        raise BuildMindError(
            "REVISION_CONFLICT",
            f"Expected project revision {body.expectedRevision}, actual {model.revision}.",
            status_code=409,
        )

    rates = est_repo.list_rates(catalog_id=body.rateCatalogId)
    adj = body.adjustments or scenario_adjustments(body.scenario)
    adj.scenario = body.scenario
    adj_rates = apply_scenario_rate_profile(rates, body.scenario)

    catalogs = {c["catalogId"]: c for c in est_repo.list_rate_catalogs()}
    cat_ver = int(catalogs.get(body.rateCatalogId, {}).get("activeVersion", 1))
    est_ver = est_repo.next_estimate_version(project_id) if body.save else 0

    result = calculate_cost_estimate(
        qty_res,
        adj_rates,
        adjustments=adj,
        explicit_rate_overrides=body.explicitRateOverrides or None,
        rate_catalog_id=body.rateCatalogId,
        rate_catalog_version=cat_ver,
        estimate_version=est_ver,
    )
    if body.save:
        est_repo.save_estimate(
            project_id=project_id,
            estimate=result,
            notes=body.notes,
            actor_id=actor.actor_id,
        )
        session.commit()
    return result


@router.get("/estimates/{estimate_id}", response_model=CostEstimateResult)
def get_project_estimate(
    project_id: UUID,
    estimate_id: str,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> CostEstimateResult:
    _ = actor
    est_repo = EstimationRepository(session)
    return est_repo.get_estimate(project_id, estimate_id)


@router.post("/estimates/compare", response_model=ScenarioComparisonResult)
def compare_project_estimates(
    project_id: UUID,
    body: CompareEstimatesRequest,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> ScenarioComparisonResult:
    _ = actor
    model, qty_res, est_repo = _load_project_and_qty(session, project_id, force=False)
    _ = model
    if body.baselineEstimateId and body.scenarioEstimateId:
        base_est = est_repo.get_estimate(project_id, body.baselineEstimateId)
        scen_est = est_repo.get_estimate(project_id, body.scenarioEstimateId)
        return compare_estimates(base_est, scen_est)

    rates = est_repo.list_rates(catalog_id=body.rateCatalogId)
    base_est = calculate_cost_estimate(
        qty_res,
        apply_scenario_rate_profile(rates, body.baselineScenario),
        adjustments=scenario_adjustments(body.baselineScenario),
        rate_catalog_id=body.rateCatalogId,
        estimate_version=0,
    )
    scen_est = calculate_cost_estimate(
        qty_res,
        apply_scenario_rate_profile(rates, body.targetScenario),
        adjustments=scenario_adjustments(body.targetScenario),
        rate_catalog_id=body.rateCatalogId,
        estimate_version=0,
    )
    return compare_estimates(base_est, scen_est)
