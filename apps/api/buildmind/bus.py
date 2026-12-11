"""Centralized typed CommandBus and deterministic Phase 2 command handlers."""

from __future__ import annotations

from copy import deepcopy
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from pydantic import ValidationError
from sqlalchemy.orm import Session

from buildmind.commands import (
    AddBeamPayload,
    AddColumnPayload,
    AddLevelPayload,
    AddMaterialPayload,
    AddOpeningPayload,
    AddSlabPayload,
    AddStairPayload,
    AddWallPayload,
    AssignMaterialPayload,
    BatchCommandPayload,
    CommandExecutionResponse,
    CommandRequest,
    CommandSource,
    DeleteElementPayload,
    DeleteLevelPayload,
    MoveWallPayload,
    RedoPayload,
    UndoPayload,
    UpdateBeamPayload,
    UpdateColumnPayload,
    UpdateLevelPayload,
    UpdateMaterialPayload,
    UpdateOpeningPayload,
    UpdateProjectSettingsPayload,
    UpdateRoomMetadataPayload,
    UpdateSlabPayload,
    UpdateStairPayload,
    UpdateWallPropertiesPayload,
    ValidationReportOut,
)
from buildmind.config import (
    ActorContext,
    ConflictError,
    NotFoundError,
    ValidationDomainError,
    require_editor_role,
)
from buildmind.models.orm import CommandEventORM, ProjectHistoryEntryORM, ProjectVersionORM
from buildmind.repositories.project_repo import ProjectRepository
from buildmind.schema import (
    BeamElement,
    ColumnElement,
    Level,
    MaterialDefinition,
    OpeningElement,
    ProjectModel,
    RoomElement,
    SlabElement,
    StairElement,
    WallElement,
)
from buildmind_geometry import (
    GeometryValidationReport,
    detect_rooms_for_level,
    validate_project_geometry,
)


def _sync_rooms_from_walls(model: ProjectModel) -> ProjectModel:
    existing_rooms = list(model.elements.rooms)
    new_rooms: list[RoomElement] = []
    for level in model.levels:
        detection = detect_rooms_for_level(model.elements.walls, existing_rooms, level.id)
        for detected in detection.rooms:
            new_rooms.append(RoomElement.model_validate(detected.to_canonical_room()))
    elements = model.elements.model_copy(update={"rooms": new_rooms})
    return model.model_copy(update={"elements": elements})


def apply_add_wall(
    model: ProjectModel, payload: AddWallPayload
) -> tuple[ProjectModel, dict[str, Any], list[str]]:
    candidate = deepcopy(model)
    wall_id = payload.wallId or f"wall-{uuid4().hex[:12]}"
    wall = WallElement(
        id=wall_id,
        type="wall",
        levelId=payload.levelId,
        start=payload.start,
        end=payload.end,
        thicknessM=payload.thicknessM,
        heightM=payload.heightM,
        materialId=payload.materialId,
        isExternal=payload.isExternal,
        locked=False,
        metadata=payload.metadata,
    )
    candidate.elements.walls.append(wall)
    resolved = payload.model_copy(update={"wallId": wall_id}).model_dump(mode="json")
    return candidate, resolved, [wall_id]


def apply_move_wall(
    model: ProjectModel, payload: MoveWallPayload
) -> tuple[ProjectModel, dict[str, Any], list[str]]:
    candidate = deepcopy(model)
    idx = next((i for i, w in enumerate(candidate.elements.walls) if w.id == payload.wallId), None)
    if idx is None:
        raise NotFoundError("WALL_NOT_FOUND", f"Wall '{payload.wallId}' does not exist in project.")
    wall = candidate.elements.walls[idx]
    if wall.locked:
        raise ValidationDomainError("ELEMENT_LOCKED", f"Wall '{payload.wallId}' is locked.")
    candidate.elements.walls[idx] = wall.model_copy(
        update={"start": payload.start, "end": payload.end}
    )
    return candidate, payload.model_dump(mode="json"), [payload.wallId]


def apply_update_wall_properties(
    model: ProjectModel, payload: UpdateWallPropertiesPayload
) -> tuple[ProjectModel, dict[str, Any], list[str]]:
    candidate = deepcopy(model)
    idx = next((i for i, w in enumerate(candidate.elements.walls) if w.id == payload.wallId), None)
    if idx is None:
        raise NotFoundError("WALL_NOT_FOUND", f"Wall '{payload.wallId}' does not exist in project.")
    wall = candidate.elements.walls[idx]
    is_unlock_only = (
        payload.locked is False
        and payload.thicknessM is None
        and payload.heightM is None
        and payload.materialId is None
        and payload.isExternal is None
        and payload.metadata is None
    )
    if wall.locked and not is_unlock_only:
        raise ValidationDomainError("ELEMENT_LOCKED", f"Wall '{payload.wallId}' is locked.")
    updates = {
        k: getattr(payload, k)
        for k in ("thicknessM", "heightM", "materialId", "isExternal", "locked", "metadata")
        if getattr(payload, k) is not None
    }
    candidate.elements.walls[idx] = wall.model_copy(update=updates)
    return candidate, payload.model_dump(mode="json"), [payload.wallId]


def apply_add_opening(
    model: ProjectModel, payload: AddOpeningPayload
) -> tuple[ProjectModel, dict[str, Any], list[str]]:
    candidate = deepcopy(model)
    opening_id = payload.openingId or f"{payload.openingType}-{uuid4().hex[:12]}"
    opening = OpeningElement(
        id=opening_id,
        type=payload.openingType,
        levelId=payload.levelId,
        hostWallId=payload.hostWallId,
        offsetAlongWallM=payload.offsetAlongWallM,
        widthM=payload.widthM,
        heightM=payload.heightM,
        sillHeightM=payload.sillHeightM,
        swingDirection=payload.swingDirection,
        leafCount=payload.leafCount,
        frameThicknessM=payload.frameThicknessM,
        materialId=payload.materialId,
        metadata=payload.metadata,
    )
    candidate.elements.openings.append(opening)
    resolved = payload.model_copy(update={"openingId": opening_id}).model_dump(mode="json")
    return candidate, resolved, [opening_id]


def apply_update_opening(
    model: ProjectModel, payload: UpdateOpeningPayload
) -> tuple[ProjectModel, dict[str, Any], list[str]]:
    candidate = deepcopy(model)
    idx = next(
        (i for i, o in enumerate(candidate.elements.openings) if o.id == payload.openingId), None
    )
    if idx is None:
        raise NotFoundError("OPENING_NOT_FOUND", f"Opening '{payload.openingId}' was not found.")
    op = candidate.elements.openings[idx]
    updates: dict[str, Any] = {}
    if payload.openingType is not None:
        updates["type"] = payload.openingType
    for k in (
        "offsetAlongWallM",
        "widthM",
        "heightM",
        "sillHeightM",
        "swingDirection",
        "leafCount",
        "frameThicknessM",
        "materialId",
        "metadata",
    ):
        val = getattr(payload, k)
        if val is not None:
            updates[k] = val
    candidate.elements.openings[idx] = op.model_copy(update=updates)
    return candidate, payload.model_dump(mode="json"), [payload.openingId]


def apply_delete_element(
    model: ProjectModel, payload: DeleteElementPayload
) -> tuple[ProjectModel, dict[str, Any], list[str]]:
    candidate = deepcopy(model)
    affected: list[str] = []

    if payload.elementType in (None, "wall"):
        w_idx = next(
            (i for i, w in enumerate(candidate.elements.walls) if w.id == payload.elementId), None
        )
        if w_idx is not None:
            wall = candidate.elements.walls[w_idx]
            if wall.locked:
                raise ValidationDomainError(
                    "ELEMENT_LOCKED", f"Wall '{payload.elementId}' is locked."
                )
            hosted = [
                o.id for o in candidate.elements.openings if o.hostWallId == payload.elementId
            ]
            if hosted and not payload.cascadeHostedOpenings:
                raise ValidationDomainError(
                    "WALL_HAS_HOSTED_OPENINGS",
                    f"Wall '{payload.elementId}' hosts {len(hosted)} opening(s).",
                    {"hostedOpeningIds": hosted},
                )
            candidate.elements.walls.pop(w_idx)
            affected.append(payload.elementId)
            if hosted:
                candidate.elements.openings = [
                    o for o in candidate.elements.openings if o.hostWallId != payload.elementId
                ]
                affected.extend(hosted)
            return candidate, payload.model_dump(mode="json"), affected

    collections: list[tuple[str, list[Any]]] = [
        ("opening", candidate.elements.openings),
        ("slab", candidate.elements.slabs),
        ("column", candidate.elements.columns),
        ("beam", candidate.elements.beams),
        ("stair", candidate.elements.stairs),
    ]
    for kind, coll in collections:
        if payload.elementType in (None, kind):
            idx = next((i for i, item in enumerate(coll) if item.id == payload.elementId), None)
            if idx is not None:
                coll.pop(idx)
                return candidate, payload.model_dump(mode="json"), [payload.elementId]

    raise NotFoundError(
        "ELEMENT_NOT_FOUND", f"Element '{payload.elementId}' was not found in project."
    )


def apply_add_slab(
    model: ProjectModel, payload: AddSlabPayload
) -> tuple[ProjectModel, dict[str, Any], list[str]]:
    candidate = deepcopy(model)
    slab_id = payload.slabId or f"slab-{uuid4().hex[:12]}"
    slab = SlabElement(
        id=slab_id,
        levelId=payload.levelId,
        polygon=payload.polygon,
        thicknessM=payload.thicknessM,
        elevationOffsetM=payload.elevationOffsetM,
        materialId=payload.materialId,
        source=payload.source,
        associatedRoomId=payload.associatedRoomId,
        metadata=payload.metadata,
    )
    candidate.elements.slabs.append(slab)
    resolved = payload.model_copy(update={"slabId": slab_id}).model_dump(mode="json")
    return candidate, resolved, [slab_id]


def apply_update_slab(
    model: ProjectModel, payload: UpdateSlabPayload
) -> tuple[ProjectModel, dict[str, Any], list[str]]:
    candidate = deepcopy(model)
    idx = next((i for i, s in enumerate(candidate.elements.slabs) if s.id == payload.slabId), None)
    if idx is None:
        raise NotFoundError("SLAB_NOT_FOUND", f"Slab '{payload.slabId}' was not found.")
    updates = {
        k: getattr(payload, k)
        for k in ("polygon", "thicknessM", "elevationOffsetM", "materialId", "metadata")
        if getattr(payload, k) is not None
    }
    candidate.elements.slabs[idx] = candidate.elements.slabs[idx].model_copy(update=updates)
    return candidate, payload.model_dump(mode="json"), [payload.slabId]


def apply_add_column(
    model: ProjectModel, payload: AddColumnPayload
) -> tuple[ProjectModel, dict[str, Any], list[str]]:
    candidate = deepcopy(model)
    col_id = payload.columnId or f"col-{uuid4().hex[:12]}"
    col = ColumnElement(
        id=col_id,
        levelId=payload.levelId,
        position=payload.position,
        shape=payload.shape,
        widthM=payload.widthM,
        depthM=payload.depthM,
        diameterM=payload.diameterM,
        heightM=payload.heightM,
        rotationDeg=payload.rotationDeg,
        materialId=payload.materialId,
        metadata=payload.metadata,
    )
    candidate.elements.columns.append(col)
    resolved = payload.model_copy(update={"columnId": col_id}).model_dump(mode="json")
    return candidate, resolved, [col_id]


def apply_update_column(
    model: ProjectModel, payload: UpdateColumnPayload
) -> tuple[ProjectModel, dict[str, Any], list[str]]:
    candidate = deepcopy(model)
    idx = next(
        (i for i, c in enumerate(candidate.elements.columns) if c.id == payload.columnId), None
    )
    if idx is None:
        raise NotFoundError("COLUMN_NOT_FOUND", f"Column '{payload.columnId}' was not found.")
    updates = {
        k: getattr(payload, k)
        for k in (
            "position",
            "shape",
            "widthM",
            "depthM",
            "diameterM",
            "heightM",
            "rotationDeg",
            "materialId",
            "metadata",
        )
        if getattr(payload, k) is not None
    }
    candidate.elements.columns[idx] = candidate.elements.columns[idx].model_copy(update=updates)
    return candidate, payload.model_dump(mode="json"), [payload.columnId]


def apply_add_beam(
    model: ProjectModel, payload: AddBeamPayload
) -> tuple[ProjectModel, dict[str, Any], list[str]]:
    candidate = deepcopy(model)
    beam_id = payload.beamId or f"beam-{uuid4().hex[:12]}"
    beam = BeamElement(
        id=beam_id,
        levelId=payload.levelId,
        start=payload.start,
        end=payload.end,
        widthM=payload.widthM,
        depthM=payload.depthM,
        elevationM=payload.elevationM,
        materialId=payload.materialId,
        metadata=payload.metadata,
    )
    candidate.elements.beams.append(beam)
    resolved = payload.model_copy(update={"beamId": beam_id}).model_dump(mode="json")
    return candidate, resolved, [beam_id]


def apply_update_beam(
    model: ProjectModel, payload: UpdateBeamPayload
) -> tuple[ProjectModel, dict[str, Any], list[str]]:
    candidate = deepcopy(model)
    idx = next((i for i, b in enumerate(candidate.elements.beams) if b.id == payload.beamId), None)
    if idx is None:
        raise NotFoundError("BEAM_NOT_FOUND", f"Beam '{payload.beamId}' was not found.")
    updates = {
        k: getattr(payload, k)
        for k in ("start", "end", "widthM", "depthM", "elevationM", "materialId", "metadata")
        if getattr(payload, k) is not None
    }
    candidate.elements.beams[idx] = candidate.elements.beams[idx].model_copy(update=updates)
    return candidate, payload.model_dump(mode="json"), [payload.beamId]


def apply_add_stair(
    model: ProjectModel, payload: AddStairPayload
) -> tuple[ProjectModel, dict[str, Any], list[str]]:
    candidate = deepcopy(model)
    stair_id = payload.stairId or f"stair-{uuid4().hex[:12]}"
    stair = StairElement(
        id=stair_id,
        levelId=payload.levelId,
        destinationLevelId=payload.destinationLevelId,
        start=payload.start,
        directionDeg=payload.directionDeg,
        widthM=payload.widthM,
        totalRiseM=payload.totalRiseM,
        riserCount=payload.riserCount,
        treadDepthM=payload.treadDepthM,
        landingLengthM=payload.landingLengthM,
        materialId=payload.materialId,
        metadata=payload.metadata,
    )
    candidate.elements.stairs.append(stair)
    resolved = payload.model_copy(update={"stairId": stair_id}).model_dump(mode="json")
    return candidate, resolved, [stair_id]


def apply_update_stair(
    model: ProjectModel, payload: UpdateStairPayload
) -> tuple[ProjectModel, dict[str, Any], list[str]]:
    candidate = deepcopy(model)
    idx = next(
        (i for i, s in enumerate(candidate.elements.stairs) if s.id == payload.stairId), None
    )
    if idx is None:
        raise NotFoundError("STAIR_NOT_FOUND", f"Stair '{payload.stairId}' was not found.")
    updates = {
        k: getattr(payload, k)
        for k in (
            "destinationLevelId",
            "start",
            "directionDeg",
            "widthM",
            "totalRiseM",
            "riserCount",
            "treadDepthM",
            "landingLengthM",
            "materialId",
            "metadata",
        )
        if getattr(payload, k) is not None
    }
    candidate.elements.stairs[idx] = candidate.elements.stairs[idx].model_copy(update=updates)
    return candidate, payload.model_dump(mode="json"), [payload.stairId]


def apply_add_material(
    model: ProjectModel, payload: AddMaterialPayload
) -> tuple[ProjectModel, dict[str, Any], list[str]]:
    candidate = deepcopy(model)
    mat_id = payload.materialId or f"mat-{uuid4().hex[:10]}"
    if any(m.id == mat_id for m in candidate.materials):
        raise ValidationDomainError("DUPLICATE_MATERIAL_ID", f"Material '{mat_id}' already exists.")
    mat = MaterialDefinition(
        id=mat_id,
        name=payload.name,
        category=payload.category,
        defaultThicknessM=payload.defaultThicknessM,
        colorHex=payload.colorHex,
        roughness=payload.roughness,
        metalness=payload.metalness,
        opacity=payload.opacity,
        textureHint=payload.textureHint,
        metadata=payload.metadata,
    )
    candidate.materials.append(mat)
    resolved = payload.model_copy(update={"materialId": mat_id}).model_dump(mode="json")
    return candidate, resolved, [mat_id]


def apply_update_material(
    model: ProjectModel, payload: UpdateMaterialPayload
) -> tuple[ProjectModel, dict[str, Any], list[str]]:
    candidate = deepcopy(model)
    idx = next((i for i, m in enumerate(candidate.materials) if m.id == payload.materialId), None)
    if idx is None:
        raise NotFoundError("MATERIAL_NOT_FOUND", f"Material '{payload.materialId}' was not found.")
    updates = {
        k: getattr(payload, k)
        for k in (
            "name",
            "category",
            "colorHex",
            "roughness",
            "metalness",
            "opacity",
            "textureHint",
        )
        if getattr(payload, k) is not None
    }
    candidate.materials[idx] = candidate.materials[idx].model_copy(update=updates)
    return candidate, payload.model_dump(mode="json"), [payload.materialId]


def apply_assign_material(
    model: ProjectModel, payload: AssignMaterialPayload
) -> tuple[ProjectModel, dict[str, Any], list[str]]:
    candidate = deepcopy(model)
    if not any(m.id == payload.materialId for m in candidate.materials):
        raise NotFoundError("MATERIAL_NOT_FOUND", f"Material '{payload.materialId}' was not found.")
    coll_map: dict[str, list[Any]] = {
        "wall": candidate.elements.walls,
        "opening": candidate.elements.openings,
        "slab": candidate.elements.slabs,
        "column": candidate.elements.columns,
        "beam": candidate.elements.beams,
        "stair": candidate.elements.stairs,
    }
    coll = coll_map[payload.elementType]
    idx = next((i for i, item in enumerate(coll) if item.id == payload.elementId), None)
    if idx is None:
        raise NotFoundError(
            "ELEMENT_NOT_FOUND",
            f"{payload.elementType} '{payload.elementId}' was not found.",
        )
    coll[idx] = coll[idx].model_copy(update={"materialId": payload.materialId})
    return candidate, payload.model_dump(mode="json"), [payload.elementId]


def apply_add_level(
    model: ProjectModel, payload: AddLevelPayload
) -> tuple[ProjectModel, dict[str, Any], list[str]]:
    candidate = deepcopy(model)
    level_id = payload.levelId or f"level-{uuid4().hex[:8]}"
    if any(lvl.id == level_id for lvl in candidate.levels):
        raise ValidationDomainError("DUPLICATE_LEVEL_ID", f"Level '{level_id}' already exists.")
    next_order = (
        payload.orderIndex
        if payload.orderIndex is not None
        else max(lvl.orderIndex for lvl in candidate.levels) + 1
    )
    level = Level(
        id=level_id,
        name=payload.name,
        elevationM=payload.elevationM,
        floorToFloorHeightM=payload.floorToFloorHeightM,
        orderIndex=next_order,
    )
    candidate.levels.append(level)
    candidate.levels.sort(key=lambda lvl: (lvl.orderIndex, lvl.elevationM))
    resolved = payload.model_copy(
        update={"levelId": level_id, "orderIndex": next_order}
    ).model_dump(mode="json")
    return candidate, resolved, [level_id]


def apply_update_level(
    model: ProjectModel, payload: UpdateLevelPayload
) -> tuple[ProjectModel, dict[str, Any], list[str]]:
    candidate = deepcopy(model)
    idx = next((i for i, lvl in enumerate(candidate.levels) if lvl.id == payload.levelId), None)
    if idx is None:
        raise NotFoundError("LEVEL_NOT_FOUND", f"Level '{payload.levelId}' was not found.")
    updates = {
        k: getattr(payload, k)
        for k in ("name", "elevationM", "floorToFloorHeightM", "orderIndex")
        if getattr(payload, k) is not None
    }
    candidate.levels[idx] = candidate.levels[idx].model_copy(update=updates)
    candidate.levels.sort(key=lambda item: (item.orderIndex, item.elevationM))
    return candidate, payload.model_dump(mode="json"), [payload.levelId]


def apply_delete_level(
    model: ProjectModel, payload: DeleteLevelPayload
) -> tuple[ProjectModel, dict[str, Any], list[str]]:
    candidate = deepcopy(model)
    if len(candidate.levels) <= 1:
        raise ValidationDomainError(
            "CANNOT_DELETE_LAST_LEVEL", "Project must retain at least one building level."
        )
    idx = next((i for i, lvl in enumerate(candidate.levels) if lvl.id == payload.levelId), None)
    if idx is None:
        raise NotFoundError("LEVEL_NOT_FOUND", f"Level '{payload.levelId}' was not found.")
    has_elements = any(
        el.levelId == payload.levelId
        for coll in (
            candidate.elements.walls,
            candidate.elements.openings,
            candidate.elements.slabs,
            candidate.elements.columns,
            candidate.elements.beams,
            candidate.elements.stairs,
        )
        for el in coll
    )
    if has_elements:
        raise ValidationDomainError(
            "LEVEL_NOT_EMPTY",
            f"Level '{payload.levelId}' contains elements. Remove them before deleting this level.",
        )
    candidate.levels.pop(idx)
    return candidate, payload.model_dump(mode="json"), [payload.levelId]


def apply_update_room_metadata(
    model: ProjectModel, payload: UpdateRoomMetadataPayload
) -> tuple[ProjectModel, dict[str, Any], list[str]]:
    candidate = deepcopy(model)
    idx = next((i for i, r in enumerate(candidate.elements.rooms) if r.id == payload.roomId), None)
    if idx is None:
        raise NotFoundError("ROOM_NOT_FOUND", f"Room '{payload.roomId}' was not found.")
    room = candidate.elements.rooms[idx]
    merged_meta = {**room.metadata, **payload.metadata, "roomType": payload.roomType}
    candidate.elements.rooms[idx] = room.model_copy(
        update={"name": payload.name, "metadata": merged_meta}
    )
    return candidate, payload.model_dump(mode="json"), [payload.roomId]


def apply_update_project_settings(
    model: ProjectModel, payload: UpdateProjectSettingsPayload
) -> tuple[ProjectModel, dict[str, Any], list[str]]:
    candidate = deepcopy(model)
    meta_updates = {
        k: getattr(payload, k) for k in ("name", "description") if getattr(payload, k) is not None
    }
    if meta_updates:
        candidate = candidate.model_copy(
            update={"metadata": candidate.metadata.model_copy(update=meta_updates)}
        )
    unit_updates = {
        k: getattr(payload, k)
        for k in ("lengthDisplayUnit", "areaDisplayUnit", "volumeDisplayUnit")
        if getattr(payload, k) is not None
    }
    if unit_updates:
        candidate = candidate.model_copy(
            update={"units": candidate.units.model_copy(update=unit_updates)}
        )
    site_updates = {
        k: getattr(payload, k)
        for k in ("plotWidthM", "plotDepthM")
        if getattr(payload, k) is not None
    }
    if site_updates:
        candidate = candidate.model_copy(
            update={"site": candidate.site.model_copy(update=site_updates)}
        )
    return candidate, payload.model_dump(mode="json"), [str(candidate.projectId)]


_HANDLERS: dict[str, Any] = {
    "AddWall": apply_add_wall,
    "MoveWall": apply_move_wall,
    "UpdateWallProperties": apply_update_wall_properties,
    "AddOpening": apply_add_opening,
    "UpdateOpening": apply_update_opening,
    "DeleteElement": apply_delete_element,
    "AddSlab": apply_add_slab,
    "UpdateSlab": apply_update_slab,
    "AddColumn": apply_add_column,
    "UpdateColumn": apply_update_column,
    "AddBeam": apply_add_beam,
    "UpdateBeam": apply_update_beam,
    "AddStair": apply_add_stair,
    "UpdateStair": apply_update_stair,
    "AddMaterial": apply_add_material,
    "UpdateMaterial": apply_update_material,
    "AssignMaterial": apply_assign_material,
    "AddLevel": apply_add_level,
    "UpdateLevel": apply_update_level,
    "DeleteLevel": apply_delete_level,
    "UpdateRoomMetadata": apply_update_room_metadata,
    "UpdateProjectSettings": apply_update_project_settings,
}

_PAYLOAD_SCHEMAS: dict[str, Any] = {
    "AddWall": AddWallPayload,
    "MoveWall": MoveWallPayload,
    "UpdateWallProperties": UpdateWallPropertiesPayload,
    "AddOpening": AddOpeningPayload,
    "UpdateOpening": UpdateOpeningPayload,
    "DeleteElement": DeleteElementPayload,
    "AddSlab": AddSlabPayload,
    "UpdateSlab": UpdateSlabPayload,
    "AddColumn": AddColumnPayload,
    "UpdateColumn": UpdateColumnPayload,
    "AddBeam": AddBeamPayload,
    "UpdateBeam": UpdateBeamPayload,
    "AddStair": AddStairPayload,
    "UpdateStair": UpdateStairPayload,
    "AddMaterial": AddMaterialPayload,
    "UpdateMaterial": UpdateMaterialPayload,
    "AssignMaterial": AssignMaterialPayload,
    "AddLevel": AddLevelPayload,
    "UpdateLevel": UpdateLevelPayload,
    "DeleteLevel": DeleteLevelPayload,
    "UpdateRoomMetadata": UpdateRoomMetadataPayload,
    "UpdateProjectSettings": UpdateProjectSettingsPayload,
    "BatchCommand": BatchCommandPayload,
    "Undo": UndoPayload,
    "Redo": RedoPayload,
}


def _validate_and_parse_payload(command_type: str, raw_payload: dict[str, Any]) -> Any:
    schema_cls = _PAYLOAD_SCHEMAS.get(command_type)
    if schema_cls is None:
        raise ValidationDomainError(
            "UNSUPPORTED_COMMAND_TYPE", f"Unsupported commandType '{command_type}'."
        )
    try:
        return schema_cls.model_validate(raw_payload)
    except ValidationError as exc:
        raise ValidationDomainError(
            "INVALID_COMMAND_PAYLOAD",
            f"Payload validation failed for command '{command_type}'.",
            {"errors": exc.errors(include_url=False)},
        ) from exc


def _apply_single_mutating(
    model: ProjectModel, command_type: str, raw_payload: dict[str, Any]
) -> tuple[ProjectModel, dict[str, Any], list[str]]:
    parsed = _validate_and_parse_payload(command_type, raw_payload)
    if command_type == "BatchCommand":
        candidate = deepcopy(model)
        resolved_items: list[dict[str, Any]] = []
        all_affected: list[str] = []
        for item in parsed.commands:
            candidate, item_resolved, item_affected = _apply_single_mutating(
                candidate, item.commandType, item.payload
            )
            resolved_items.append({"commandType": item.commandType, "payload": item_resolved})
            for eid in item_affected:
                if eid not in all_affected:
                    all_affected.append(eid)
        return candidate, {"commands": resolved_items}, all_affected

    handler = _HANDLERS.get(command_type)
    if handler is None:
        raise ValidationDomainError(
            "PREVIEW_NOT_SUPPORTED_FOR_COMMAND",
            f"Preview simulation is not supported for '{command_type}'.",
        )
    return handler(model, parsed)


def simulate_mutating_command(
    current_model: ProjectModel,
    command_type: str,
    raw_payload: dict[str, Any],
) -> tuple[ProjectModel, dict[str, Any], list[str], GeometryValidationReport]:
    candidate, resolved, affected = _apply_single_mutating(current_model, command_type, raw_payload)

    if command_type in {
        "AddWall",
        "MoveWall",
        "UpdateWallProperties",
        "DeleteElement",
        "BatchCommand",
        "AddLevel",
        "DeleteLevel",
    }:
        candidate = _sync_rooms_from_walls(candidate)

    candidate = ProjectModel.model_validate(candidate.model_dump(mode="python"))
    report = validate_project_geometry(candidate)
    return candidate, resolved, affected, report


def _canonical_payload_matches(stored: dict[str, Any], incoming: dict[str, Any]) -> bool:
    return all(stored.get(key) == val for key, val in incoming.items())


class CommandBus:
    """Centralized, transactional command execution bus."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.repo = ProjectRepository(session)

    def get_undo_redo_flags(self, project_id: UUID) -> tuple[bool, bool]:
        return (
            self.repo.has_stack_entries(project_id, "undo"),
            self.repo.has_stack_entries(project_id, "redo"),
        )

    def execute(
        self,
        *,
        project_id: UUID,
        request: CommandRequest,
        actor: ActorContext,
        source_override: CommandSource | None = None,
    ) -> CommandExecutionResponse:
        require_editor_role(actor)
        effective_source: CommandSource = source_override or request.source

        project_orm = self.repo.get_project(project_id, for_update=True)
        if project_orm is None:
            raise NotFoundError("PROJECT_NOT_FOUND", f"Project '{project_id}' was not found.")

        existing_event = self.repo.get_command_event(project_id, request.commandId)
        if existing_event is not None:
            if existing_event.command_type != request.commandType or not _canonical_payload_matches(
                existing_event.payload, request.payload
            ):
                raise ConflictError(
                    "DUPLICATE_COMMAND_CONFLICT",
                    (
                        f"commandId '{request.commandId}' was already used with a "
                        "different command/payload."
                    ),
                )
            version_row = self.repo.get_version_by_revision(
                project_id, existing_event.resulting_revision
            )
            snapshot_dict = (
                version_row.model_snapshot if version_row else project_orm.canonical_model
            )
            snapshot_model = ProjectModel.model_validate(snapshot_dict)
            report = validate_project_geometry(snapshot_model)
            can_undo, can_redo = self.get_undo_redo_flags(project_id)
            return CommandExecutionResponse(
                commandId=existing_event.command_id,
                projectId=project_id,
                commandType=existing_event.command_type,
                baseRevision=existing_event.base_revision,
                resultingRevision=existing_event.resulting_revision,
                idempotentReplay=True,
                actorId=existing_event.actor_id,
                source=existing_event.source,  # type: ignore[arg-type]
                affectedElementIds=list(existing_event.affected_element_ids or []),
                canUndo=can_undo,
                canRedo=can_redo,
                validation=ValidationReportOut.model_validate(report.to_dict()),
                project=snapshot_model,
                executedAt=existing_event.created_at,
            )

        if request.expectedRevision != project_orm.current_revision:
            raise ConflictError(
                "REVISION_CONFLICT",
                (
                    f"Stale revision: expected {request.expectedRevision}, "
                    f"actual {project_orm.current_revision}."
                ),
                {
                    "expectedRevision": request.expectedRevision,
                    "actualRevision": project_orm.current_revision,
                },
            )

        current_model = ProjectModel.model_validate(project_orm.canonical_model)
        now = datetime.now(UTC)

        if request.commandType == "Undo":
            _validate_and_parse_payload("Undo", request.payload)
            candidate, resolved_payload, affected_ids, report = self._execute_undo(
                project_id, current_model, now
            )
        elif request.commandType == "Redo":
            _validate_and_parse_payload("Redo", request.payload)
            candidate, resolved_payload, affected_ids, report = self._execute_redo(
                project_id, current_model, now
            )
        else:
            candidate, resolved_payload, affected_ids, report = simulate_mutating_command(
                current_model, request.commandType, request.payload
            )
            if not report.valid:
                raise ValidationDomainError(
                    "GEOMETRY_VALIDATION_FAILED",
                    "Command rejected because resulting geometry is invalid.",
                    report.to_dict(),
                )
            candidate = candidate.model_copy(
                update={"revision": current_model.revision + 1, "updatedAt": now}
            )
            self.repo.push_undo_and_clear_redo(
                project_id=project_id,
                command_id=request.commandId,
                command_type=request.commandType,
                before_model=current_model.model_dump(mode="json"),
                after_model=candidate.model_dump(mode="json"),
                affected_ids=affected_ids,
                now=now,
            )

        serialized = candidate.model_dump(mode="json")
        project_orm.name = candidate.metadata.name
        project_orm.description = candidate.metadata.description
        project_orm.current_revision = candidate.revision
        project_orm.canonical_model = serialized
        project_orm.updated_at = now

        self.repo.record_commit_artifacts(
            ProjectVersionORM(
                project_id=project_id,
                revision=candidate.revision,
                schema_version=candidate.schemaVersion,
                model_snapshot=serialized,
                command_id=request.commandId,
                created_by=actor.actor_id,
                created_at=now,
            ),
            CommandEventORM(
                command_id=request.commandId,
                project_id=project_id,
                command_type=request.commandType,
                payload=resolved_payload,
                base_revision=current_model.revision,
                resulting_revision=candidate.revision,
                actor_id=actor.actor_id,
                source=effective_source,
                status="applied",
                affected_element_ids=affected_ids,
                event_metadata=request.metadata,
                created_at=now,
            ),
        )
        self.session.flush()
        can_undo, can_redo = self.get_undo_redo_flags(project_id)
        self.session.commit()

        return CommandExecutionResponse(
            commandId=request.commandId,
            projectId=project_id,
            commandType=request.commandType,
            baseRevision=current_model.revision,
            resultingRevision=candidate.revision,
            idempotentReplay=False,
            actorId=actor.actor_id,
            source=effective_source,
            affectedElementIds=affected_ids,
            canUndo=can_undo,
            canRedo=can_redo,
            validation=ValidationReportOut.model_validate(report.to_dict()),
            project=candidate,
            executedAt=now,
        )

    def _execute_undo(
        self, project_id: UUID, current_model: ProjectModel, now: datetime
    ) -> tuple[ProjectModel, dict[str, Any], list[str], GeometryValidationReport]:
        top_undo = self.repo.pop_top_stack_entry(project_id, "undo")
        if top_undo is None:
            raise ConflictError("NOTHING_TO_UNDO", "There are no commands available to undo.")
        restored = ProjectModel.model_validate(top_undo.before_model)
        restored = restored.model_copy(
            update={"revision": current_model.revision + 1, "updatedAt": now}
        )
        report = validate_project_geometry(restored)
        if not report.valid:
            raise ValidationDomainError(
                "UNDO_VALIDATION_FAILED",
                "Restored model failed geometry validation.",
                report.to_dict(),
            )
        redo_pos = self.repo.next_stack_position(project_id, "redo")
        self.repo.add_history_entry(
            ProjectHistoryEntryORM(
                project_id=project_id,
                stack_kind="redo",
                position=redo_pos,
                command_id=top_undo.command_id,
                command_type=top_undo.command_type,
                before_model=top_undo.before_model,
                after_model=top_undo.after_model,
                affected_element_ids=top_undo.affected_element_ids,
                created_at=now,
            )
        )
        return (
            restored,
            {"steps": 1, "undoneCommandId": str(top_undo.command_id)},
            list(top_undo.affected_element_ids or []),
            report,
        )

    def _execute_redo(
        self, project_id: UUID, current_model: ProjectModel, now: datetime
    ) -> tuple[ProjectModel, dict[str, Any], list[str], GeometryValidationReport]:
        top_redo = self.repo.pop_top_stack_entry(project_id, "redo")
        if top_redo is None:
            raise ConflictError(
                "NOTHING_TO_REDO", "There are no undone commands available to redo."
            )
        restored = ProjectModel.model_validate(top_redo.after_model)
        restored = restored.model_copy(
            update={"revision": current_model.revision + 1, "updatedAt": now}
        )
        report = validate_project_geometry(restored)
        if not report.valid:
            raise ValidationDomainError(
                "REDO_VALIDATION_FAILED",
                "Redone model failed geometry validation.",
                report.to_dict(),
            )
        undo_pos = self.repo.next_stack_position(project_id, "undo")
        self.repo.add_history_entry(
            ProjectHistoryEntryORM(
                project_id=project_id,
                stack_kind="undo",
                position=undo_pos,
                command_id=top_redo.command_id,
                command_type=top_redo.command_type,
                before_model=top_redo.before_model,
                after_model=top_redo.after_model,
                affected_element_ids=top_redo.affected_element_ids,
                created_at=now,
            )
        )
        return (
            restored,
            {"steps": 1, "redoneCommandId": str(top_redo.command_id)},
            list(top_redo.affected_element_ids or []),
            report,
        )
