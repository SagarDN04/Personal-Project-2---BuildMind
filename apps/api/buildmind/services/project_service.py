"""Project application services."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from buildmind.bus import CommandBus
from buildmind.commands import (
    CommandHistoryEntry,
    CreateProjectRequest,
    ProjectResponse,
    ProjectSummary,
)
from buildmind.config import ActorContext, NotFoundError, require_editor_role
from buildmind.models.orm import ProjectORM, ProjectVersionORM
from buildmind.repositories.project_repo import ProjectRepository
from buildmind.schema import ProjectModel, create_initial_project_model


class ProjectService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.repo = ProjectRepository(session)

    def create_project(
        self, *, request: CreateProjectRequest, actor: ActorContext
    ) -> ProjectResponse:
        require_editor_role(actor)
        now = datetime.now(UTC)
        model = create_initial_project_model(
            name=request.name,
            description=request.description,
            building_type=request.buildingType,
            author=request.author or actor.actor_id,
            plot_width_m=request.plotWidthM,
            plot_depth_m=request.plotDepthM,
            length_display_unit=request.lengthDisplayUnit,
            target_budget_inr_paise=request.targetBudgetInrPaise,
            now=now,
        )
        serialized = model.model_dump(mode="json")
        self.repo.add_project_with_initial_version(
            ProjectORM(
                id=model.projectId,
                name=model.metadata.name,
                description=model.metadata.description,
                building_type=model.metadata.buildingType,
                city=model.region.city,
                state=model.region.state,
                country=model.region.country,
                current_revision=model.revision,
                schema_version=model.schemaVersion,
                canonical_model=serialized,
                created_by=actor.actor_id,
                created_at=now,
                updated_at=now,
            ),
            ProjectVersionORM(
                project_id=model.projectId,
                revision=0,
                schema_version=model.schemaVersion,
                model_snapshot=serialized,
                command_id=None,
                created_by=actor.actor_id,
                created_at=now,
            ),
        )
        self.session.commit()
        return ProjectResponse(project=model, canUndo=False, canRedo=False)

    def list_projects(self) -> list[ProjectSummary]:
        summaries: list[ProjectSummary] = []
        for row in self.repo.list_projects():
            elements = row.canonical_model.get("elements", {})
            summaries.append(
                ProjectSummary(
                    projectId=row.id,
                    name=row.name,
                    description=row.description,
                    buildingType=row.building_type,  # type: ignore[arg-type]
                    city=row.city,
                    state=row.state,
                    country=row.country,
                    revision=row.current_revision,
                    schemaVersion=row.schema_version,
                    wallCount=len(elements.get("walls", [])),
                    openingCount=len(elements.get("openings", [])),
                    createdAt=row.created_at,
                    updatedAt=row.updated_at,
                )
            )
        return summaries

    def get_project(self, project_id: UUID) -> ProjectResponse:
        row = self.repo.get_project(project_id)
        if row is None:
            raise NotFoundError(
                "PROJECT_NOT_FOUND",
                f"Project '{project_id}' was not found.",
                {"projectId": str(project_id)},
            )
        model = ProjectModel.model_validate(row.canonical_model)
        can_undo, can_redo = CommandBus(self.session).get_undo_redo_flags(project_id)
        return ProjectResponse(project=model, canUndo=can_undo, canRedo=can_redo)

    def list_command_history(self, project_id: UUID) -> list[CommandHistoryEntry]:
        if not self.repo.project_exists(project_id):
            raise NotFoundError("PROJECT_NOT_FOUND", f"Project '{project_id}' was not found.")
        return [
            CommandHistoryEntry(
                id=r.id,
                commandId=r.command_id,
                projectId=r.project_id,
                commandType=r.command_type,
                payload=r.payload,
                baseRevision=r.base_revision,
                resultingRevision=r.resulting_revision,
                actorId=r.actor_id,
                source=r.source,  # type: ignore[arg-type]
                status=r.status,
                metadata=r.event_metadata or {},
                createdAt=r.created_at,
            )
            for r in self.repo.list_command_history(project_id)
        ]
