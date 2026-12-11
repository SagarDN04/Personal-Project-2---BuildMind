"""Derived 2D/3D geometry analysis, materials, validation, and room detection endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from buildmind.commands import (
    DerivedGeometryResponse,
    Geometry3DResponse,
    LevelGeometryAnalysis,
    ValidationReportOut,
)
from buildmind.config import ActorContext, NotFoundError, get_current_actor
from buildmind.database.session import get_db_session
from buildmind.repositories.project_repo import ProjectRepository
from buildmind.schema import MaterialDefinition, ProjectModel
from buildmind_geometry import (
    analyze_level_topology,
    detect_rooms_for_level,
    generate_3d_geometry,
    validate_project_geometry,
)

router = APIRouter(prefix="/projects/{project_id}", tags=["geometry"])


def _compute_derived_geometry(
    model: ProjectModel, level_id: str | None = None
) -> DerivedGeometryResponse:
    report = validate_project_geometry(model)
    target_levels = (
        [lvl for lvl in model.levels if lvl.id == level_id] if level_id else model.levels
    )
    analyses: list[LevelGeometryAnalysis] = []
    total_gross = 0.0
    for lvl in target_levels:
        topo = analyze_level_topology(model.elements.walls, lvl.id)
        rooms = detect_rooms_for_level(model.elements.walls, model.elements.rooms, lvl.id)
        total_gross += rooms.gross_area_sqm
        analyses.append(
            LevelGeometryAnalysis(
                levelId=lvl.id,
                topology=topo.to_dict(),
                roomDetection=rooms.to_dict(),
            )
        )
    return DerivedGeometryResponse(
        projectId=model.projectId,
        revision=model.revision,
        validation=ValidationReportOut.model_validate(report.to_dict()),
        levels=analyses,
        totalGrossAreaSqm=round(total_gross, 4),
    )


def _load_project_model(session: Session, project_id: UUID) -> ProjectModel:
    row = ProjectRepository(session).get_project(project_id)
    if row is None:
        raise NotFoundError("PROJECT_NOT_FOUND", f"Project '{project_id}' was not found.")
    return ProjectModel.model_validate(row.canonical_model)


@router.get("/geometry", response_model=DerivedGeometryResponse)
def get_derived_geometry(
    project_id: UUID,
    level_id: str | None = Query(default=None),
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> DerivedGeometryResponse:
    _ = actor
    model = _load_project_model(session, project_id)
    return _compute_derived_geometry(model, level_id=level_id)


@router.get("/geometry/3d", response_model=Geometry3DResponse)
def get_3d_geometry(
    project_id: UUID,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> Geometry3DResponse:
    _ = actor
    model = _load_project_model(session, project_id)
    data = generate_3d_geometry(model)
    return Geometry3DResponse.model_validate(data)


@router.get("/materials", response_model=list[MaterialDefinition])
def list_project_materials(
    project_id: UUID,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> list[MaterialDefinition]:
    _ = actor
    model = _load_project_model(session, project_id)
    return model.materials


@router.post("/geometry/validate", response_model=ValidationReportOut)
def validate_project_geometry_endpoint(
    project_id: UUID,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> ValidationReportOut:
    _ = actor
    model = _load_project_model(session, project_id)
    report = validate_project_geometry(model)
    return ValidationReportOut.model_validate(report.to_dict())


@router.post("/rooms/detect", response_model=DerivedGeometryResponse)
def detect_rooms_endpoint(
    project_id: UUID,
    level_id: str | None = Query(default=None),
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> DerivedGeometryResponse:
    _ = actor
    model = _load_project_model(session, project_id)
    return _compute_derived_geometry(model, level_id=level_id)
