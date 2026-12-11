"""Centralized command execution and command audit history endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from buildmind.bus import CommandBus
from buildmind.commands import (
    CommandExecutionResponse,
    CommandHistoryEntry,
    CommandRequest,
)
from buildmind.config import ActorContext, get_current_actor
from buildmind.database.session import get_db_session
from buildmind.services.project_service import ProjectService

router = APIRouter(prefix="/projects/{project_id}", tags=["commands"])


@router.post("/commands", response_model=CommandExecutionResponse)
def execute_command(
    project_id: UUID,
    body: CommandRequest,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> CommandExecutionResponse:
    return CommandBus(session).execute(project_id=project_id, request=body, actor=actor)


@router.get("/history", response_model=list[CommandHistoryEntry])
def list_command_history(
    project_id: UUID,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> list[CommandHistoryEntry]:
    _ = actor
    return ProjectService(session).list_command_history(project_id)
