"""Repository pattern encapsulating PostgreSQL/SQLAlchemy persistence operations."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from buildmind.models.orm import (
    AiProposalORM,
    CommandEventORM,
    ProjectHistoryEntryORM,
    ProjectORM,
    ProjectVersionORM,
)


class ProjectRepository:
    """Data-access repository for canonical projects, versions, history, and proposals."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def get_project(self, project_id: UUID, *, for_update: bool = False) -> ProjectORM | None:
        stmt = select(ProjectORM).where(ProjectORM.id == project_id)
        if (
            for_update
            and self.session.bind is not None
            and self.session.bind.dialect.name == "postgresql"
        ):
            stmt = stmt.with_for_update()
        return self.session.execute(stmt).scalar_one_or_none()

    def project_exists(self, project_id: UUID) -> bool:
        return (
            self.session.execute(select(ProjectORM.id).where(ProjectORM.id == project_id)).first()
            is not None
        )

    def list_projects(self) -> list[ProjectORM]:
        return list(
            self.session.execute(select(ProjectORM).order_by(ProjectORM.updated_at.desc()))
            .scalars()
            .all()
        )

    def add_project_with_initial_version(
        self, project: ProjectORM, initial_version: ProjectVersionORM
    ) -> None:
        self.session.add(project)
        self.session.add(initial_version)

    def get_command_event(self, project_id: UUID, command_id: UUID) -> CommandEventORM | None:
        return self.session.execute(
            select(CommandEventORM).where(
                CommandEventORM.project_id == project_id,
                CommandEventORM.command_id == command_id,
            )
        ).scalar_one_or_none()

    def get_version_by_revision(self, project_id: UUID, revision: int) -> ProjectVersionORM | None:
        return self.session.execute(
            select(ProjectVersionORM).where(
                ProjectVersionORM.project_id == project_id,
                ProjectVersionORM.revision == revision,
            )
        ).scalar_one_or_none()

    def list_command_history(self, project_id: UUID) -> list[CommandEventORM]:
        return list(
            self.session.execute(
                select(CommandEventORM)
                .where(CommandEventORM.project_id == project_id)
                .order_by(CommandEventORM.resulting_revision.desc())
            )
            .scalars()
            .all()
        )

    def has_stack_entries(self, project_id: UUID, stack_kind: str) -> bool:
        return (
            self.session.execute(
                select(ProjectHistoryEntryORM.id)
                .where(
                    ProjectHistoryEntryORM.project_id == project_id,
                    ProjectHistoryEntryORM.stack_kind == stack_kind,
                )
                .limit(1)
            ).first()
            is not None
        )

    def next_stack_position(self, project_id: UUID, stack_kind: str) -> int:
        top = self.session.execute(
            select(ProjectHistoryEntryORM.position)
            .where(
                ProjectHistoryEntryORM.project_id == project_id,
                ProjectHistoryEntryORM.stack_kind == stack_kind,
            )
            .order_by(ProjectHistoryEntryORM.position.desc())
            .limit(1)
        ).scalar_one_or_none()
        return 0 if top is None else top + 1

    def pop_top_stack_entry(
        self, project_id: UUID, stack_kind: str
    ) -> ProjectHistoryEntryORM | None:
        entry = self.session.execute(
            select(ProjectHistoryEntryORM)
            .where(
                ProjectHistoryEntryORM.project_id == project_id,
                ProjectHistoryEntryORM.stack_kind == stack_kind,
            )
            .order_by(ProjectHistoryEntryORM.position.desc())
            .limit(1)
        ).scalar_one_or_none()
        if entry is not None:
            self.session.delete(entry)
            self.session.flush()
        return entry

    def push_undo_and_clear_redo(
        self,
        *,
        project_id: UUID,
        command_id: UUID,
        command_type: str,
        before_model: dict,
        after_model: dict,
        affected_ids: list[str],
        now: datetime,
    ) -> None:
        self.session.execute(
            delete(ProjectHistoryEntryORM).where(
                ProjectHistoryEntryORM.project_id == project_id,
                ProjectHistoryEntryORM.stack_kind == "redo",
            )
        )
        pos = self.next_stack_position(project_id, "undo")
        self.session.add(
            ProjectHistoryEntryORM(
                project_id=project_id,
                stack_kind="undo",
                position=pos,
                command_id=command_id,
                command_type=command_type,
                before_model=before_model,
                after_model=after_model,
                affected_element_ids=affected_ids,
                created_at=now,
            )
        )

    def add_history_entry(self, entry: ProjectHistoryEntryORM) -> None:
        self.session.add(entry)

    def record_commit_artifacts(self, version: ProjectVersionORM, event: CommandEventORM) -> None:
        self.session.add(version)
        self.session.add(event)

    def add_proposal(self, proposal: AiProposalORM) -> None:
        self.session.add(proposal)

    def get_proposal(self, project_id: UUID, preview_id: UUID) -> AiProposalORM | None:
        return self.session.execute(
            select(AiProposalORM).where(
                AiProposalORM.id == preview_id,
                AiProposalORM.project_id == project_id,
            )
        ).scalar_one_or_none()

    def list_proposals(self, project_id: UUID) -> list[AiProposalORM]:
        return list(
            self.session.execute(
                select(AiProposalORM)
                .where(AiProposalORM.project_id == project_id)
                .order_by(AiProposalORM.created_at.desc())
            )
            .scalars()
            .all()
        )
