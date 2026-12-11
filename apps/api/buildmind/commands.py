"""Typed command, project, preview, and 2D/3D geometry API schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import Field

from buildmind.schema import (
    AreaDisplayUnit,
    BuildingType,
    ColumnShape,
    LengthDisplayUnit,
    MaterialCategory,
    MaterialDefinition,
    OpeningKind,
    Point2D,
    ProjectModel,
    SlabSource,
    StrictModel,
    SwingDirection,
    VolumeDisplayUnit,
)

CommandSource = Literal["user_ui", "api_client", "ai_proposal", "import", "system"]
ClientCommandSource = Literal["user_ui", "api_client", "import"]
CommandTypeLiteral = Literal[
    "AddWall",
    "MoveWall",
    "UpdateWallProperties",
    "AddOpening",
    "UpdateOpening",
    "DeleteElement",
    "AddSlab",
    "UpdateSlab",
    "AddColumn",
    "UpdateColumn",
    "AddBeam",
    "UpdateBeam",
    "AddStair",
    "UpdateStair",
    "AddMaterial",
    "UpdateMaterial",
    "AssignMaterial",
    "AddLevel",
    "UpdateLevel",
    "DeleteLevel",
    "UpdateRoomMetadata",
    "UpdateProjectSettings",
    "BatchCommand",
    "Undo",
    "Redo",
]
PreviewStatusLiteral = Literal["pending", "approved", "rejected", "expired"]


class AddWallPayload(StrictModel):
    wallId: str | None = Field(default=None, min_length=1, max_length=64)
    levelId: str = Field(default="level-ground", min_length=1, max_length=64)
    start: Point2D
    end: Point2D
    thicknessM: float = Field(default=0.23, ge=0.05, le=2.0)
    heightM: float = Field(default=3.0, ge=0.5, le=20.0)
    materialId: str = Field(default="mat-brick-masonry", min_length=1, max_length=64)
    isExternal: bool = True
    metadata: dict[str, Any] = Field(default_factory=dict)


class MoveWallPayload(StrictModel):
    wallId: str = Field(..., min_length=1, max_length=64)
    start: Point2D
    end: Point2D


class UpdateWallPropertiesPayload(StrictModel):
    wallId: str = Field(..., min_length=1, max_length=64)
    thicknessM: float | None = Field(default=None, ge=0.05, le=2.0)
    heightM: float | None = Field(default=None, ge=0.5, le=20.0)
    materialId: str | None = Field(default=None, min_length=1, max_length=64)
    isExternal: bool | None = None
    locked: bool | None = None
    metadata: dict[str, Any] | None = None


class AddOpeningPayload(StrictModel):
    openingId: str | None = Field(default=None, min_length=1, max_length=64)
    openingType: OpeningKind = "door"
    levelId: str = Field(default="level-ground", min_length=1, max_length=64)
    hostWallId: str = Field(..., min_length=1, max_length=64)
    offsetAlongWallM: float = Field(..., ge=0.0, le=10000.0)
    widthM: float = Field(..., ge=0.2, le=12.0)
    heightM: float = Field(..., ge=0.2, le=10.0)
    sillHeightM: float = Field(default=0.0, ge=0.0, le=15.0)
    swingDirection: SwingDirection = "left_in"
    leafCount: Literal[1, 2] = 1
    frameThicknessM: float = Field(default=0.05, ge=0.01, le=0.25)
    materialId: str = Field(default="mat-timber-door", min_length=1, max_length=64)
    metadata: dict[str, Any] = Field(default_factory=dict)


class UpdateOpeningPayload(StrictModel):
    openingId: str = Field(..., min_length=1, max_length=64)
    openingType: OpeningKind | None = None
    offsetAlongWallM: float | None = Field(default=None, ge=0.0, le=10000.0)
    widthM: float | None = Field(default=None, ge=0.2, le=12.0)
    heightM: float | None = Field(default=None, ge=0.2, le=10.0)
    sillHeightM: float | None = Field(default=None, ge=0.0, le=15.0)
    swingDirection: SwingDirection | None = None
    leafCount: Literal[1, 2] | None = None
    frameThicknessM: float | None = Field(default=None, ge=0.01, le=0.25)
    materialId: str | None = Field(default=None, min_length=1, max_length=64)
    metadata: dict[str, Any] | None = None


class DeleteElementPayload(StrictModel):
    elementId: str = Field(..., min_length=1, max_length=64)
    elementType: Literal["wall", "opening", "slab", "column", "beam", "stair"] | None = None
    cascadeHostedOpenings: bool = True


class AddSlabPayload(StrictModel):
    slabId: str | None = Field(default=None, min_length=1, max_length=64)
    levelId: str = Field(default="level-ground", min_length=1, max_length=64)
    polygon: list[Point2D] = Field(..., min_length=3)
    thicknessM: float = Field(default=0.15, ge=0.05, le=2.0)
    elevationOffsetM: float = Field(default=0.0, ge=-10.0, le=20.0)
    materialId: str = Field(default="mat-rcc-m25", min_length=1, max_length=64)
    source: SlabSource = "manual"
    associatedRoomId: str | None = Field(default=None, min_length=1, max_length=64)
    metadata: dict[str, Any] = Field(default_factory=dict)


class UpdateSlabPayload(StrictModel):
    slabId: str = Field(..., min_length=1, max_length=64)
    polygon: list[Point2D] | None = Field(default=None, min_length=3)
    thicknessM: float | None = Field(default=None, ge=0.05, le=2.0)
    elevationOffsetM: float | None = Field(default=None, ge=-10.0, le=20.0)
    materialId: str | None = Field(default=None, min_length=1, max_length=64)
    metadata: dict[str, Any] | None = None


class AddColumnPayload(StrictModel):
    columnId: str | None = Field(default=None, min_length=1, max_length=64)
    levelId: str = Field(default="level-ground", min_length=1, max_length=64)
    position: Point2D
    shape: ColumnShape = "rectangular"
    widthM: float = Field(default=0.30, ge=0.10, le=3.0)
    depthM: float = Field(default=0.30, ge=0.10, le=3.0)
    diameterM: float | None = Field(default=None, ge=0.10, le=3.0)
    heightM: float = Field(default=3.0, ge=0.5, le=20.0)
    rotationDeg: float = Field(default=0.0, ge=-360.0, le=360.0)
    materialId: str = Field(default="mat-rcc-m25", min_length=1, max_length=64)
    metadata: dict[str, Any] = Field(default_factory=dict)


class UpdateColumnPayload(StrictModel):
    columnId: str = Field(..., min_length=1, max_length=64)
    position: Point2D | None = None
    shape: ColumnShape | None = None
    widthM: float | None = Field(default=None, ge=0.10, le=3.0)
    depthM: float | None = Field(default=None, ge=0.10, le=3.0)
    diameterM: float | None = Field(default=None, ge=0.10, le=3.0)
    heightM: float | None = Field(default=None, ge=0.5, le=20.0)
    rotationDeg: float | None = Field(default=None, ge=-360.0, le=360.0)
    materialId: str | None = Field(default=None, min_length=1, max_length=64)
    metadata: dict[str, Any] | None = None


class AddBeamPayload(StrictModel):
    beamId: str | None = Field(default=None, min_length=1, max_length=64)
    levelId: str = Field(default="level-ground", min_length=1, max_length=64)
    start: Point2D
    end: Point2D
    widthM: float = Field(default=0.23, ge=0.10, le=2.0)
    depthM: float = Field(default=0.45, ge=0.10, le=3.0)
    elevationM: float = Field(default=3.0, ge=0.5, le=20.0)
    materialId: str = Field(default="mat-rcc-m25", min_length=1, max_length=64)
    metadata: dict[str, Any] = Field(default_factory=dict)


class UpdateBeamPayload(StrictModel):
    beamId: str = Field(..., min_length=1, max_length=64)
    start: Point2D | None = None
    end: Point2D | None = None
    widthM: float | None = Field(default=None, ge=0.10, le=2.0)
    depthM: float | None = Field(default=None, ge=0.10, le=3.0)
    elevationM: float | None = Field(default=None, ge=0.5, le=20.0)
    materialId: str | None = Field(default=None, min_length=1, max_length=64)
    metadata: dict[str, Any] | None = None


class AddStairPayload(StrictModel):
    stairId: str | None = Field(default=None, min_length=1, max_length=64)
    levelId: str = Field(default="level-ground", min_length=1, max_length=64)
    destinationLevelId: str | None = Field(default=None, min_length=1, max_length=64)
    start: Point2D
    directionDeg: float = Field(default=0.0, ge=-360.0, le=360.0)
    widthM: float = Field(default=1.0, ge=0.6, le=5.0)
    totalRiseM: float = Field(default=3.0, ge=0.5, le=10.0)
    riserCount: int = Field(default=16, ge=2, le=50)
    treadDepthM: float = Field(default=0.25, ge=0.15, le=0.60)
    landingLengthM: float = Field(default=0.0, ge=0.0, le=5.0)
    materialId: str = Field(default="mat-rcc-m25", min_length=1, max_length=64)
    metadata: dict[str, Any] = Field(default_factory=dict)


class UpdateStairPayload(StrictModel):
    stairId: str = Field(..., min_length=1, max_length=64)
    destinationLevelId: str | None = Field(default=None, min_length=1, max_length=64)
    start: Point2D | None = None
    directionDeg: float | None = Field(default=None, ge=-360.0, le=360.0)
    widthM: float | None = Field(default=None, ge=0.6, le=5.0)
    totalRiseM: float | None = Field(default=None, ge=0.5, le=10.0)
    riserCount: int | None = Field(default=None, ge=2, le=50)
    treadDepthM: float | None = Field(default=None, ge=0.15, le=0.60)
    landingLengthM: float | None = Field(default=None, ge=0.0, le=5.0)
    materialId: str | None = Field(default=None, min_length=1, max_length=64)
    metadata: dict[str, Any] | None = None


class AddMaterialPayload(StrictModel):
    materialId: str | None = Field(default=None, min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=120)
    category: MaterialCategory
    defaultThicknessM: float | None = Field(default=None, gt=0.0, le=5.0)
    colorHex: str = Field(default="#cbd5e1", pattern=r"^#[0-9A-Fa-f]{6}$")
    roughness: float = Field(default=0.8, ge=0.0, le=1.0)
    metalness: float = Field(default=0.05, ge=0.0, le=1.0)
    opacity: float = Field(default=1.0, ge=0.05, le=1.0)
    textureHint: str | None = Field(default=None, max_length=64)
    metadata: dict[str, Any] = Field(default_factory=dict)


class UpdateMaterialPayload(StrictModel):
    materialId: str = Field(..., min_length=1, max_length=64)
    name: str | None = Field(default=None, min_length=1, max_length=120)
    category: MaterialCategory | None = None
    colorHex: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    roughness: float | None = Field(default=None, ge=0.0, le=1.0)
    metalness: float | None = Field(default=None, ge=0.0, le=1.0)
    opacity: float | None = Field(default=None, ge=0.05, le=1.0)
    textureHint: str | None = Field(default=None, max_length=64)


class AssignMaterialPayload(StrictModel):
    elementId: str = Field(..., min_length=1, max_length=64)
    elementType: Literal["wall", "opening", "slab", "column", "beam", "stair"]
    materialId: str = Field(..., min_length=1, max_length=64)


class AddLevelPayload(StrictModel):
    levelId: str | None = Field(default=None, min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=100)
    elevationM: float = Field(..., ge=-100.0, le=500.0)
    floorToFloorHeightM: float = Field(default=3.0, ge=1.5, le=20.0)
    orderIndex: int | None = Field(default=None, ge=-20, le=200)


class UpdateLevelPayload(StrictModel):
    levelId: str = Field(..., min_length=1, max_length=64)
    name: str | None = Field(default=None, min_length=1, max_length=100)
    elevationM: float | None = Field(default=None, ge=-100.0, le=500.0)
    floorToFloorHeightM: float | None = Field(default=None, ge=1.5, le=20.0)
    orderIndex: int | None = Field(default=None, ge=-20, le=200)


class DeleteLevelPayload(StrictModel):
    levelId: str = Field(..., min_length=1, max_length=64)


class UpdateRoomMetadataPayload(StrictModel):
    roomId: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=100)
    roomType: str = Field(default="custom", min_length=1, max_length=64)
    metadata: dict[str, Any] = Field(default_factory=dict)


class UpdateProjectSettingsPayload(StrictModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    lengthDisplayUnit: LengthDisplayUnit | None = None
    areaDisplayUnit: AreaDisplayUnit | None = None
    volumeDisplayUnit: VolumeDisplayUnit | None = None
    plotWidthM: float | None = Field(default=None, ge=1.0, le=10000.0)
    plotDepthM: float | None = Field(default=None, ge=1.0, le=10000.0)


class BatchCommandItem(StrictModel):
    commandType: Literal[
        "AddWall",
        "MoveWall",
        "UpdateWallProperties",
        "AddOpening",
        "UpdateOpening",
        "DeleteElement",
        "AddSlab",
        "UpdateSlab",
        "AddColumn",
        "UpdateColumn",
        "AddBeam",
        "UpdateBeam",
        "AddStair",
        "UpdateStair",
        "AddMaterial",
        "UpdateMaterial",
        "AssignMaterial",
        "UpdateRoomMetadata",
    ]
    payload: dict[str, Any]


class BatchCommandPayload(StrictModel):
    commands: list[BatchCommandItem] = Field(..., min_length=1, max_length=50)


class UndoPayload(StrictModel):
    steps: Literal[1] = 1


class RedoPayload(StrictModel):
    steps: Literal[1] = 1


class CommandRequest(StrictModel):
    """Client submission envelope. Authoritative actorId is resolved server-side."""

    commandId: UUID
    commandType: CommandTypeLiteral
    payload: dict[str, Any]
    expectedRevision: int = Field(..., ge=0)
    source: ClientCommandSource = "user_ui"
    timestamp: datetime | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class GeometryIssueOut(StrictModel):
    code: str
    severity: str
    message: str
    elementId: str | None = None
    elementType: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)


class ValidationReportOut(StrictModel):
    valid: bool
    errorCount: int
    warningCount: int
    issues: list[GeometryIssueOut] = Field(default_factory=list)


class CommandExecutionResponse(StrictModel):
    commandId: UUID
    projectId: UUID
    commandType: str
    baseRevision: int
    resultingRevision: int
    idempotentReplay: bool = False
    actorId: str
    source: CommandSource
    affectedElementIds: list[str] = Field(default_factory=list)
    canUndo: bool
    canRedo: bool
    validation: ValidationReportOut
    project: ProjectModel
    executedAt: datetime


class CommandHistoryEntry(StrictModel):
    id: UUID
    commandId: UUID
    projectId: UUID
    commandType: str
    payload: dict[str, Any]
    baseRevision: int
    resultingRevision: int
    actorId: str
    source: CommandSource
    status: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    createdAt: datetime


class CreateProjectRequest(StrictModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str = Field(default="", max_length=2000)
    buildingType: BuildingType = "residential"
    author: str = Field(default="", max_length=200)
    plotWidthM: float = Field(default=9.144, ge=1.0, le=10000.0)
    plotDepthM: float = Field(default=12.192, ge=1.0, le=10000.0)
    lengthDisplayUnit: LengthDisplayUnit = "m"
    targetBudgetInrPaise: int | None = Field(default=None, ge=0)


class ProjectSummary(StrictModel):
    projectId: UUID
    name: str
    description: str
    buildingType: BuildingType
    city: str
    state: str
    country: str
    revision: int
    schemaVersion: str
    wallCount: int
    openingCount: int
    createdAt: datetime
    updatedAt: datetime


class ProjectResponse(StrictModel):
    project: ProjectModel
    canUndo: bool = False
    canRedo: bool = False


class CreatePreviewRequest(StrictModel):
    commandType: Literal[
        "AddWall",
        "MoveWall",
        "UpdateWallProperties",
        "AddOpening",
        "UpdateOpening",
        "DeleteElement",
        "AddSlab",
        "AddColumn",
        "AddBeam",
        "AddStair",
        "BatchCommand",
    ]
    payload: dict[str, Any]
    baseRevision: int = Field(..., ge=0)
    source: Literal["user_ui", "api_client", "ai_proposal"] = "ai_proposal"
    rationale: str = Field(default="", max_length=1000)
    assumptions: list[str] = Field(default_factory=list)
    ttlSeconds: int = Field(default=900, ge=30, le=86400)


class PreviewImpactSummary(StrictModel):
    beforeWallCount: int
    afterWallCount: int
    beforeOpeningCount: int
    afterOpeningCount: int
    addedElementIds: list[str] = Field(default_factory=list)
    modifiedElementIds: list[str] = Field(default_factory=list)
    removedElementIds: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    rationale: str = ""


class PreviewResponse(StrictModel):
    previewId: UUID
    projectId: UUID
    baseRevision: int
    commandType: str
    payload: dict[str, Any]
    proposalHash: str
    status: PreviewStatusLiteral
    actorId: str
    source: str
    validation: ValidationReportOut
    impact: PreviewImpactSummary
    beforeModel: ProjectModel
    afterModel: ProjectModel
    expiresAt: datetime
    createdAt: datetime
    decidedAt: datetime | None = None
    decisionActorId: str | None = None
    decisionReason: str | None = None
    appliedCommandId: UUID | None = None


class ApprovePreviewRequest(StrictModel):
    expectedBaseRevision: int = Field(..., ge=0)
    proposalHash: str = Field(..., min_length=16, max_length=128)
    commandId: UUID | None = None


class ApprovePreviewResponse(StrictModel):
    preview: PreviewResponse
    execution: CommandExecutionResponse


class LevelGeometryAnalysis(StrictModel):
    levelId: str
    topology: dict[str, Any]
    roomDetection: dict[str, Any]


class DerivedGeometryResponse(StrictModel):
    projectId: UUID
    revision: int
    validation: ValidationReportOut
    levels: list[LevelGeometryAnalysis]
    totalGrossAreaSqm: float


class Geometry3DResponse(StrictModel):
    projectId: UUID
    revision: int
    geometryEngineVersion: str
    coordinateConvention: str
    units: Literal["m"]
    wallSegments: list[dict[str, Any]]
    openings: list[dict[str, Any]]
    slabs: list[dict[str, Any]]
    columns: list[dict[str, Any]]
    beams: list[dict[str, Any]]
    stairs: list[dict[str, Any]]
    boundingBox: dict[str, float]
    validation: ValidationReportOut


MaterialsListResponse = list[MaterialDefinition]
