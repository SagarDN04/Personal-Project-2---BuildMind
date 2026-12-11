"""Centralized CommandBus unit & transactional tests (Phase 0 + Phase 1 commands)."""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest
from sqlalchemy.orm import Session, sessionmaker

from buildmind.bus import CommandBus
from buildmind.commands import CommandRequest, CreateProjectRequest
from buildmind.config import ActorContext, ConflictError, ValidationDomainError
from buildmind.services.project_service import ProjectService


def _actor() -> ActorContext:
    return ActorContext(actor_id="bus-tester", role="owner", auth_mode="pytest")


def _new_project(session: Session) -> UUID:
    resp = ProjectService(session).create_project(
        request=CreateProjectRequest(name="Bus Test Project"),
        actor=_actor(),
    )
    return resp.project.projectId


def test_command_bus_add_move_opening_delete_undo_redo(
    session_factory: sessionmaker[Session],
) -> None:
    with session_factory() as session:
        pid = _new_project(session)
        bus = CommandBus(session)

        r1 = bus.execute(
            project_id=pid,
            actor=_actor(),
            request=CommandRequest(
                commandId=uuid4(),
                commandType="AddWall",
                expectedRevision=0,
                payload={"wallId": "w1", "start": {"x": 0, "y": 0}, "end": {"x": 5, "y": 0}},
            ),
        )
        assert r1.resultingRevision == 1
        assert r1.canUndo is True

        r2 = bus.execute(
            project_id=pid,
            actor=_actor(),
            request=CommandRequest(
                commandId=uuid4(),
                commandType="AddOpening",
                expectedRevision=1,
                payload={
                    "openingId": "d1",
                    "openingType": "door",
                    "hostWallId": "w1",
                    "offsetAlongWallM": 1.0,
                    "widthM": 0.9,
                    "heightM": 2.1,
                },
            ),
        )
        assert r2.resultingRevision == 2

        # Shrinking wall so hosted opening no longer fits must fail atomically
        with pytest.raises(ValidationDomainError) as exc_shrink:
            bus.execute(
                project_id=pid,
                actor=_actor(),
                request=CommandRequest(
                    commandId=uuid4(),
                    commandType="MoveWall",
                    expectedRevision=2,
                    payload={"wallId": "w1", "start": {"x": 0, "y": 0}, "end": {"x": 1.2, "y": 0}},
                ),
            )
        assert exc_shrink.value.code == "GEOMETRY_VALIDATION_FAILED"

        r3 = bus.execute(
            project_id=pid,
            actor=_actor(),
            request=CommandRequest(
                commandId=uuid4(),
                commandType="MoveWall",
                expectedRevision=2,
                payload={"wallId": "w1", "start": {"x": 0, "y": 0}, "end": {"x": 6, "y": 0}},
            ),
        )
        assert r3.resultingRevision == 3
        assert r3.project.elements.walls[0].end.x == 6.0

        r4 = bus.execute(
            project_id=pid,
            actor=_actor(),
            request=CommandRequest(
                commandId=uuid4(), commandType="Undo", expectedRevision=3, payload={"steps": 1}
            ),
        )
        assert r4.resultingRevision == 4
        assert r4.project.elements.walls[0].end.x == 5.0
        assert r4.canRedo is True

        r5 = bus.execute(
            project_id=pid,
            actor=_actor(),
            request=CommandRequest(
                commandId=uuid4(), commandType="Redo", expectedRevision=4, payload={"steps": 1}
            ),
        )
        assert r5.resultingRevision == 5
        assert r5.project.elements.walls[0].end.x == 6.0

        r6 = bus.execute(
            project_id=pid,
            actor=_actor(),
            request=CommandRequest(
                commandId=uuid4(),
                commandType="DeleteElement",
                expectedRevision=5,
                payload={"elementId": "w1", "cascadeHostedOpenings": True},
            ),
        )
        assert r6.resultingRevision == 6
        assert r6.project.elements.walls == []
        assert r6.project.elements.openings == []


def test_command_bus_rejects_invalid_geometry_duplicate_ids_and_conflicts(
    session_factory: sessionmaker[Session],
) -> None:
    with session_factory() as session:
        pid = _new_project(session)
        bus = CommandBus(session)

        with pytest.raises(ValidationDomainError) as exc_zero:
            bus.execute(
                project_id=pid,
                actor=_actor(),
                request=CommandRequest(
                    commandId=uuid4(),
                    commandType="AddWall",
                    expectedRevision=0,
                    payload={"start": {"x": 1, "y": 1}, "end": {"x": 1, "y": 1}},
                ),
            )
        assert exc_zero.value.code == "GEOMETRY_VALIDATION_FAILED"

        cmd_id = uuid4()
        req = CommandRequest(
            commandId=cmd_id,
            commandType="AddWall",
            expectedRevision=0,
            payload={"wallId": "w1", "start": {"x": 0, "y": 0}, "end": {"x": 4, "y": 0}},
        )
        first = bus.execute(project_id=pid, actor=_actor(), request=req)
        assert first.resultingRevision == 1

        replay = bus.execute(project_id=pid, actor=_actor(), request=req)
        assert replay.idempotentReplay is True
        assert replay.resultingRevision == 1

        with pytest.raises(ConflictError) as exc_dup:
            bus.execute(
                project_id=pid,
                actor=_actor(),
                request=CommandRequest(
                    commandId=cmd_id,
                    commandType="AddWall",
                    expectedRevision=1,
                    payload={"wallId": "w2", "start": {"x": 0, "y": 2}, "end": {"x": 4, "y": 2}},
                ),
            )
        assert exc_dup.value.code == "DUPLICATE_COMMAND_CONFLICT"

        with pytest.raises(ConflictError) as exc_rev:
            bus.execute(
                project_id=pid,
                actor=_actor(),
                request=CommandRequest(
                    commandId=uuid4(),
                    commandType="AddWall",
                    expectedRevision=0,
                    payload={"wallId": "w3", "start": {"x": 0, "y": 2}, "end": {"x": 4, "y": 2}},
                ),
            )
        assert exc_rev.value.code == "REVISION_CONFLICT"


def test_phase1_batch_room_sync_wall_props_and_level_management(
    session_factory: sessionmaker[Session],
) -> None:
    with session_factory() as session:
        pid = _new_project(session)
        bus = CommandBus(session)

        # Atomic BatchCommand failure: 4th wall is zero-length -> whole batch rolls back!
        with pytest.raises(ValidationDomainError):
            bus.execute(
                project_id=pid,
                actor=_actor(),
                request=CommandRequest(
                    commandId=uuid4(),
                    commandType="BatchCommand",
                    expectedRevision=0,
                    payload={
                        "commands": [
                            {
                                "commandType": "AddWall",
                                "payload": {
                                    "wallId": "b1",
                                    "start": {"x": 0, "y": 0},
                                    "end": {"x": 5, "y": 0},
                                },
                            },
                            {
                                "commandType": "AddWall",
                                "payload": {
                                    "wallId": "b2",
                                    "start": {"x": 5, "y": 0},
                                    "end": {"x": 5, "y": 4},
                                },
                            },
                            {
                                "commandType": "AddWall",
                                "payload": {
                                    "wallId": "b3",
                                    "start": {"x": 5, "y": 4},
                                    "end": {"x": 0, "y": 4},
                                },
                            },
                            {
                                "commandType": "AddWall",
                                "payload": {
                                    "wallId": "b4",
                                    "start": {"x": 0, "y": 4},
                                    "end": {"x": 0, "y": 4},
                                },
                            },
                        ]
                    },
                ),
            )
        assert ProjectService(session).get_project(pid).project.revision == 0

        # Valid 5x4 rectangle batch -> auto-detects 1 room!
        rect = bus.execute(
            project_id=pid,
            actor=_actor(),
            request=CommandRequest(
                commandId=uuid4(),
                commandType="BatchCommand",
                expectedRevision=0,
                payload={
                    "commands": [
                        {
                            "commandType": "AddWall",
                            "payload": {
                                "wallId": "w1",
                                "start": {"x": 0, "y": 0},
                                "end": {"x": 5, "y": 0},
                            },
                        },
                        {
                            "commandType": "AddWall",
                            "payload": {
                                "wallId": "w2",
                                "start": {"x": 5, "y": 0},
                                "end": {"x": 5, "y": 4},
                            },
                        },
                        {
                            "commandType": "AddWall",
                            "payload": {
                                "wallId": "w3",
                                "start": {"x": 5, "y": 4},
                                "end": {"x": 0, "y": 4},
                            },
                        },
                        {
                            "commandType": "AddWall",
                            "payload": {
                                "wallId": "w4",
                                "start": {"x": 0, "y": 4},
                                "end": {"x": 0, "y": 0},
                            },
                        },
                    ]
                },
            ),
        )
        assert rect.resultingRevision == 1
        assert len(rect.project.elements.rooms) == 1
        room_id = rect.project.elements.rooms[0].id

        # UpdateWallProperties + UpdateRoomMetadata
        upd_wall = bus.execute(
            project_id=pid,
            actor=_actor(),
            request=CommandRequest(
                commandId=uuid4(),
                commandType="UpdateWallProperties",
                expectedRevision=1,
                payload={"wallId": "w1", "thicknessM": 0.15, "heightM": 3.2},
            ),
        )
        assert upd_wall.resultingRevision == 2
        assert upd_wall.project.elements.walls[0].thicknessM == 0.15

        upd_room = bus.execute(
            project_id=pid,
            actor=_actor(),
            request=CommandRequest(
                commandId=uuid4(),
                commandType="UpdateRoomMetadata",
                expectedRevision=2,
                payload={"roomId": room_id, "name": "Living Room", "roomType": "living_room"},
            ),
        )
        assert upd_room.resultingRevision == 3
        assert upd_room.project.elements.rooms[0].name == "Living Room"

        # Level creation, rename, populated-level delete rejection, empty-level deletion
        add_lvl = bus.execute(
            project_id=pid,
            actor=_actor(),
            request=CommandRequest(
                commandId=uuid4(),
                commandType="AddLevel",
                expectedRevision=3,
                payload={"levelId": "level-1", "name": "First Floor", "elevationM": 3.0},
            ),
        )
        assert add_lvl.resultingRevision == 4
        assert len(add_lvl.project.levels) == 2

        ren_lvl = bus.execute(
            project_id=pid,
            actor=_actor(),
            request=CommandRequest(
                commandId=uuid4(),
                commandType="UpdateLevel",
                expectedRevision=4,
                payload={"levelId": "level-1", "name": "Upper Floor"},
            ),
        )
        assert ren_lvl.resultingRevision == 5
        assert ren_lvl.project.levels[1].name == "Upper Floor"

        # Populated ground floor cannot be deleted
        with pytest.raises(ValidationDomainError) as exc_pop:
            bus.execute(
                project_id=pid,
                actor=_actor(),
                request=CommandRequest(
                    commandId=uuid4(),
                    commandType="DeleteLevel",
                    expectedRevision=5,
                    payload={"levelId": "level-ground"},
                ),
            )
        assert exc_pop.value.code == "LEVEL_NOT_EMPTY"

        # Empty upper floor can be deleted
        del_lvl = bus.execute(
            project_id=pid,
            actor=_actor(),
            request=CommandRequest(
                commandId=uuid4(),
                commandType="DeleteLevel",
                expectedRevision=5,
                payload={"levelId": "level-1"},
            ),
        )
        assert del_lvl.resultingRevision == 6
        assert len(del_lvl.project.levels) == 1
