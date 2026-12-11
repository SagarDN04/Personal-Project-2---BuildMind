"""Preview proposal, listing, approval, and rejection endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from buildmind.commands import (
    ApprovePreviewRequest,
    ApprovePreviewResponse,
    CreatePreviewRequest,
    PreviewResponse,
)
from buildmind.config import ActorContext, get_current_actor
from buildmind.database.session import get_db_session
from buildmind.services.preview_service import PreviewService

router = APIRouter(prefix="/projects/{project_id}/previews", tags=["previews"])


@router.post("", response_model=PreviewResponse, status_code=status.HTTP_201_CREATED)
def create_preview(
    project_id: UUID,
    body: CreatePreviewRequest,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> PreviewResponse:
    return PreviewService(session).create_preview(project_id=project_id, request=body, actor=actor)


@router.get("", response_model=list[PreviewResponse])
def list_previews(
    project_id: UUID,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> list[PreviewResponse]:
    _ = actor
    return PreviewService(session).list_previews(project_id)


@router.post("/{preview_id}/approve", response_model=ApprovePreviewResponse)
def approve_preview(
    project_id: UUID,
    preview_id: UUID,
    body: ApprovePreviewRequest,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> ApprovePreviewResponse:
    preview, execution = PreviewService(session).approve_preview(
        project_id=project_id, preview_id=preview_id, request=body, actor=actor
    )
    return ApprovePreviewResponse(preview=preview, execution=execution)


@router.delete("/{preview_id}", response_model=PreviewResponse)
def reject_preview(
    project_id: UUID,
    preview_id: UUID,
    reason: str = Query(default="Rejected by user", max_length=500),
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> PreviewResponse:
    return PreviewService(session).reject_preview(
        project_id=project_id, preview_id=preview_id, reason=reason, actor=actor
    )
