"""Project creation, listing, and retrieval endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from buildmind.commands import CreateProjectRequest, ProjectResponse, ProjectSummary
from buildmind.config import ActorContext, get_current_actor
from buildmind.database.session import get_db_session
from buildmind.services.project_service import ProjectService

router = APIRouter(prefix="/projects", tags=["projects"])


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    body: CreateProjectRequest,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> ProjectResponse:
    return ProjectService(session).create_project(request=body, actor=actor)


@router.get("", response_model=list[ProjectSummary])
def list_projects(
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> list[ProjectSummary]:
    _ = actor
    return ProjectService(session).list_projects()


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(
    project_id: UUID,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> ProjectResponse:
    _ = actor
    return ProjectService(session).get_project(project_id)
