"""Human-in-the-loop preview, impact analysis, approval, and rejection service."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from buildmind.bus import CommandBus, simulate_mutating_command
from buildmind.commands import (
    ApprovePreviewRequest,
    CommandExecutionResponse,
    CommandRequest,
    CreatePreviewRequest,
    PreviewImpactSummary,
    PreviewResponse,
    ValidationReportOut,
)
from buildmind.config import (
    ActorContext,
    ConflictError,
    NotFoundError,
    ValidationDomainError,
    require_editor_role,
)
from buildmind.models.orm import AiProposalORM
from buildmind.repositories.project_repo import ProjectRepository
from buildmind.schema import ProjectModel


def _ensure_aware_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def _compute_proposal_hash(
    project_id: UUID,
    base_revision: int,
    command_type: str,
    resolved_payload: dict[str, Any],
) -> str:
    canonical = json.dumps(
        {
            "projectId": str(project_id),
            "baseRevision": base_revision,
            "commandType": command_type,
            "payload": resolved_payload,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _compute_impact(
    before: ProjectModel,
    after: ProjectModel,
    *,
    rationale: str,
    assumptions: list[str],
) -> PreviewImpactSummary:
    bw = {w.id: w for w in before.elements.walls}
    aw = {w.id: w for w in after.elements.walls}
    bo = {o.id: o for o in before.elements.openings}
    ao = {o.id: o for o in after.elements.openings}

    added, modified, removed = [], [], []
    for wid, w in aw.items():
        if wid not in bw:
            added.append(wid)
        elif w != bw[wid]:
            modified.append(wid)
    for wid in bw:
        if wid not in aw:
            removed.append(wid)
    for oid, o in ao.items():
        if oid not in bo:
            added.append(oid)
        elif o != bo[oid]:
            modified.append(oid)
    for oid in bo:
        if oid not in ao:
            removed.append(oid)

    return PreviewImpactSummary(
        beforeWallCount=len(bw),
        afterWallCount=len(aw),
        beforeOpeningCount=len(bo),
        afterOpeningCount=len(ao),
        addedElementIds=added,
        modifiedElementIds=modified,
        removedElementIds=removed,
        assumptions=assumptions,
        rationale=rationale,
    )


class PreviewService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.repo = ProjectRepository(session)

    def create_preview(
        self,
        *,
        project_id: UUID,
        request: CreatePreviewRequest,
        actor: ActorContext,
    ) -> PreviewResponse:
        require_editor_role(actor)
        project_orm = self.repo.get_project(project_id)
        if project_orm is None:
            raise NotFoundError("PROJECT_NOT_FOUND", f"Project '{project_id}' was not found.")

        if request.baseRevision != project_orm.current_revision:
            raise ConflictError(
                "STALE_PREVIEW_BASE_REVISION",
                (
                    f"Cannot create preview for revision {request.baseRevision}; "
                    f"project is at {project_orm.current_revision}."
                ),
                {
                    "baseRevision": request.baseRevision,
                    "actualRevision": project_orm.current_revision,
                },
            )

        before_model = ProjectModel.model_validate(project_orm.canonical_model)
        after_model, resolved_payload, _, report = simulate_mutating_command(
            before_model, request.commandType, request.payload
        )
        now = datetime.now(UTC)
        after_preview = after_model.model_copy(
            update={"revision": before_model.revision + 1, "updatedAt": now}
        )
        impact = _compute_impact(
            before_model,
            after_preview,
            rationale=request.rationale,
            assumptions=request.assumptions,
        )
        proposal_hash = _compute_proposal_hash(
            project_id, request.baseRevision, request.commandType, resolved_payload
        )
        validation_out = ValidationReportOut.model_validate(report.to_dict())

        orm = AiProposalORM(
            id=uuid4(),
            project_id=project_id,
            base_revision=request.baseRevision,
            command_type=request.commandType,
            payload=resolved_payload,
            proposal_hash=proposal_hash,
            status="pending",
            actor_id=actor.actor_id,
            source=request.source,
            impact_summary=impact.model_dump(mode="json"),
            validation_report=validation_out.model_dump(mode="json"),
            before_model=before_model.model_dump(mode="json"),
            after_model=after_preview.model_dump(mode="json"),
            expires_at=now + timedelta(seconds=request.ttlSeconds),
            created_at=now,
        )
        self.repo.add_proposal(orm)
        self.session.commit()
        return self._to_response(orm)

    def list_previews(self, project_id: UUID) -> list[PreviewResponse]:
        if not self.repo.project_exists(project_id):
            raise NotFoundError("PROJECT_NOT_FOUND", f"Project '{project_id}' was not found.")
        return [self._to_response(r) for r in self.repo.list_proposals(project_id)]

    def approve_preview(
        self,
        *,
        project_id: UUID,
        preview_id: UUID,
        request: ApprovePreviewRequest,
        actor: ActorContext,
    ) -> tuple[PreviewResponse, CommandExecutionResponse]:
        require_editor_role(actor)
        orm = self._get_or_404(project_id, preview_id)

        if orm.status != "pending":
            raise ConflictError(
                "PREVIEW_NOT_PENDING",
                f"Preview '{preview_id}' has status '{orm.status}' and cannot be approved.",
            )

        now = datetime.now(UTC)
        if now > _ensure_aware_utc(orm.expires_at):
            orm.status = "expired"
            orm.decided_at = now
            self.session.commit()
            raise ConflictError("PREVIEW_EXPIRED", f"Preview '{preview_id}' has expired.")

        if request.expectedBaseRevision != orm.base_revision:
            raise ConflictError(
                "PREVIEW_REVISION_MISMATCH",
                (
                    f"Approval expectedBaseRevision {request.expectedBaseRevision} "
                    f"!= {orm.base_revision}."
                ),
            )
        if request.proposalHash != orm.proposal_hash:
            raise ConflictError("PREVIEW_HASH_MISMATCH", "Approval proposalHash mismatch.")
        if not orm.validation_report.get("valid", False):
            raise ValidationDomainError(
                "INVALID_PREVIEW_CANNOT_APPROVE",
                "Preview failed geometry validation and cannot be approved.",
                orm.validation_report,
            )

        cmd_req = CommandRequest(
            commandId=request.commandId or uuid4(),
            commandType=orm.command_type,  # type: ignore[arg-type]
            payload=orm.payload,
            expectedRevision=orm.base_revision,
            source="user_ui",
            metadata={"approvedPreviewId": str(preview_id), "proposalHash": orm.proposal_hash},
        )
        source_override = "ai_proposal" if orm.source == "ai_proposal" else "user_ui"
        exec_res = CommandBus(self.session).execute(
            project_id=project_id,
            request=cmd_req,
            actor=actor,
            source_override=source_override,
        )

        orm = self._get_or_404(project_id, preview_id)
        orm.status = "approved"
        orm.decided_at = datetime.now(UTC)
        orm.decision_actor_id = actor.actor_id
        orm.applied_command_id = exec_res.commandId
        self.session.commit()
        return self._to_response(orm), exec_res

    def reject_preview(
        self,
        *,
        project_id: UUID,
        preview_id: UUID,
        reason: str,
        actor: ActorContext,
    ) -> PreviewResponse:
        require_editor_role(actor)
        orm = self._get_or_404(project_id, preview_id)
        if orm.status != "pending":
            raise ConflictError(
                "PREVIEW_NOT_PENDING",
                f"Preview '{preview_id}' has status '{orm.status}' and cannot be rejected.",
            )
        orm.status = "rejected"
        orm.decided_at = datetime.now(UTC)
        orm.decision_actor_id = actor.actor_id
        orm.decision_reason = reason
        self.session.commit()
        return self._to_response(orm)

    def _get_or_404(self, project_id: UUID, preview_id: UUID) -> AiProposalORM:
        orm = self.repo.get_proposal(project_id, preview_id)
        if orm is None:
            raise NotFoundError(
                "PREVIEW_NOT_FOUND",
                f"Preview '{preview_id}' was not found for project '{project_id}'.",
            )
        return orm

    def _to_response(self, orm: AiProposalORM) -> PreviewResponse:
        return PreviewResponse(
            previewId=orm.id,
            projectId=orm.project_id,
            baseRevision=orm.base_revision,
            commandType=orm.command_type,
            payload=orm.payload,
            proposalHash=orm.proposal_hash,
            status=orm.status,  # type: ignore[arg-type]
            actorId=orm.actor_id,
            source=orm.source,
            validation=ValidationReportOut.model_validate(orm.validation_report),
            impact=PreviewImpactSummary.model_validate(orm.impact_summary),
            beforeModel=ProjectModel.model_validate(orm.before_model),
            afterModel=ProjectModel.model_validate(orm.after_model),
            expiresAt=orm.expires_at,
            createdAt=orm.created_at,
            decidedAt=orm.decided_at,
            decisionActorId=orm.decision_actor_id,
            decisionReason=orm.decision_reason,
            appliedCommandId=orm.applied_command_id,
        )
