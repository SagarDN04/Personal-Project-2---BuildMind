"""Authoritative canonical versioned ProjectModel (Single Source of Truth)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

SCHEMA_VERSION = "1.0.0"

LengthDisplayUnit = Literal["m", "cm", "mm", "ft", "in"]
AreaDisplayUnit = Literal["sqm", "sqft"]
VolumeDisplayUnit = Literal["cum", "cuft"]
BuildingType = Literal["residential", "commercial", "mixed", "institutional"]
EstimateScenario = Literal["economy", "standard", "premium", "custom"]
OpeningKind = Literal["door", "window", "opening"]
SwingDirection = Literal["left_in", "right_in", "left_out", "right_out", "sliding", "none"]
MaterialCategory = Literal[
    "masonry",
    "concrete",
    "timber",
    "metal",
    "glazing",
    "finish",
    "stone",
    "other",
]
ColumnShape = Literal["rectangular", "circular"]
SlabSource = Literal["manual", "room_derived"]


class StrictModel(BaseModel):
    """Base model forbidding unknown keys and non-finite floats (NaN/Inf)."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Point2D(StrictModel):
    """Local Cartesian coordinate in SI meters."""

    x: float = Field(..., ge=-100000.0, le=100000.0)
    y: float = Field(..., ge=-100000.0, le=100000.0)


class ProjectMetadata(StrictModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str = Field(default="", max_length=2000)
    buildingType: BuildingType = "residential"
    clientName: str = Field(default="", max_length=200)
    author: str = Field(default="", max_length=200)


class UnitConfig(StrictModel):
    internalLengthUnit: Literal["m"] = "m"
    lengthDisplayUnit: LengthDisplayUnit = "m"
    areaDisplayUnit: AreaDisplayUnit = "sqm"
    volumeDisplayUnit: VolumeDisplayUnit = "cum"


class RegionConfig(StrictModel):
    country: str = Field(default="India", min_length=1, max_length=100)
    state: str = Field(default="Maharashtra", min_length=1, max_length=100)
    city: str = Field(default="Kolhapur", min_length=1, max_length=100)
    currency: Literal["INR"] = "INR"
    timezone: str = Field(default="Asia/Kolkata", min_length=1, max_length=64)


class SiteConfig(StrictModel):
    plotWidthM: float = Field(default=9.144, ge=1.0, le=10000.0)
    plotDepthM: float = Field(default=12.192, ge=1.0, le=10000.0)
    northAngleDeg: float = Field(default=0.0, ge=0.0, lt=360.0)
    coordinateSystem: Literal["local_cartesian_meters"] = "local_cartesian_meters"


class Level(StrictModel):
    id: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=100)
    elevationM: float = Field(default=0.0, ge=-100.0, le=500.0)
    floorToFloorHeightM: float = Field(default=3.0, ge=1.5, le=20.0)
    orderIndex: int = Field(default=0, ge=-20, le=200)


class MaterialDefinition(StrictModel):
    id: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=120)
    category: MaterialCategory
    defaultThicknessM: float | None = Field(default=None, gt=0.0, le=5.0)
    colorHex: str = Field(default="#cbd5e1", pattern=r"^#[0-9A-Fa-f]{6}$")
    roughness: float = Field(default=0.8, ge=0.0, le=1.0)
    metalness: float = Field(default=0.05, ge=0.0, le=1.0)
    opacity: float = Field(default=1.0, ge=0.05, le=1.0)
    textureHint: str | None = Field(default=None, max_length=64)
    metadata: dict[str, Any] = Field(default_factory=dict)


class WallElement(StrictModel):
    id: str = Field(..., min_length=1, max_length=64)
    type: Literal["wall"] = "wall"
    levelId: str = Field(..., min_length=1, max_length=64)
    start: Point2D
    end: Point2D
    thicknessM: float = Field(default=0.23, ge=0.05, le=2.0)
    heightM: float = Field(default=3.0, ge=0.5, le=20.0)
    materialId: str = Field(default="mat-brick-masonry", min_length=1, max_length=64)
    isExternal: bool = True
    locked: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


class OpeningElement(StrictModel):
    """Hosted opening where offsetAlongWallM is measured from host wall start to opening start."""

    id: str = Field(..., min_length=1, max_length=64)
    type: OpeningKind
    levelId: str = Field(..., min_length=1, max_length=64)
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


class RoomElement(StrictModel):
    id: str = Field(..., min_length=1, max_length=64)
    type: Literal["room"] = "room"
    levelId: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=100)
    polygon: list[Point2D] = Field(..., min_length=3)
    metadata: dict[str, Any] = Field(default_factory=dict)


class SlabElement(StrictModel):
    """Conceptual architectural floor/roof slab element."""

    id: str = Field(..., min_length=1, max_length=64)
    type: Literal["slab"] = "slab"
    levelId: str = Field(..., min_length=1, max_length=64)
    polygon: list[Point2D] = Field(..., min_length=3)
    thicknessM: float = Field(default=0.15, ge=0.05, le=2.0)
    elevationOffsetM: float = Field(default=0.0, ge=-10.0, le=20.0)
    materialId: str = Field(default="mat-rcc-m25", min_length=1, max_length=64)
    source: SlabSource = "manual"
    associatedRoomId: str | None = Field(default=None, min_length=1, max_length=64)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ColumnElement(StrictModel):
    """Conceptual vertical column geometry (not an engineered structural design)."""

    id: str = Field(..., min_length=1, max_length=64)
    type: Literal["column"] = "column"
    levelId: str = Field(..., min_length=1, max_length=64)
    position: Point2D
    shape: ColumnShape = "rectangular"
    widthM: float = Field(default=0.30, ge=0.10, le=3.0)
    depthM: float = Field(default=0.30, ge=0.10, le=3.0)
    diameterM: float | None = Field(default=None, ge=0.10, le=3.0)
    heightM: float = Field(default=3.0, ge=0.5, le=20.0)
    rotationDeg: float = Field(default=0.0, ge=-360.0, le=360.0)
    materialId: str = Field(default="mat-rcc-m25", min_length=1, max_length=64)
    metadata: dict[str, Any] = Field(default_factory=dict)


class BeamElement(StrictModel):
    """Conceptual horizontal beam geometry (elevationM is top-of-beam relative to level)."""

    id: str = Field(..., min_length=1, max_length=64)
    type: Literal["beam"] = "beam"
    levelId: str = Field(..., min_length=1, max_length=64)
    start: Point2D
    end: Point2D
    widthM: float = Field(default=0.23, ge=0.10, le=2.0)
    depthM: float = Field(default=0.45, ge=0.10, le=3.0)
    elevationM: float = Field(default=3.0, ge=0.5, le=20.0)
    materialId: str = Field(default="mat-rcc-m25", min_length=1, max_length=64)
    metadata: dict[str, Any] = Field(default_factory=dict)


class StairElement(StrictModel):
    """Preliminary straight-flight staircase MVP (not certified for statutory compliance)."""

    id: str = Field(..., min_length=1, max_length=64)
    type: Literal["stair"] = "stair"
    levelId: str = Field(..., min_length=1, max_length=64)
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


class ProjectElements(StrictModel):
    """Canonical physical and drafting collections."""

    walls: list[WallElement] = Field(default_factory=list)
    openings: list[OpeningElement] = Field(default_factory=list)
    rooms: list[RoomElement] = Field(default_factory=list)
    columns: list[ColumnElement] = Field(default_factory=list)
    beams: list[BeamElement] = Field(default_factory=list)
    slabs: list[SlabElement] = Field(default_factory=list)
    stairs: list[StairElement] = Field(default_factory=list)
    roofs: list[dict[str, Any]] = Field(default_factory=list)
    dimensions: list[dict[str, Any]] = Field(default_factory=list)
    annotations: list[dict[str, Any]] = Field(default_factory=list)
    draftingEntities: list[dict[str, Any]] = Field(default_factory=list)


class PlanningParams(StrictModel):
    targetBudgetInrPaise: int | None = Field(default=None, ge=0)
    estimateScenario: EstimateScenario = "standard"


class ProjectModel(StrictModel):
    """Authoritative, single-source-of-truth canonical building project model."""

    schemaVersion: Literal["1.0.0"] = SCHEMA_VERSION
    revision: int = Field(default=0, ge=0)
    projectId: UUID
    createdAt: datetime
    updatedAt: datetime
    metadata: ProjectMetadata
    units: UnitConfig = Field(default_factory=UnitConfig)
    region: RegionConfig = Field(default_factory=RegionConfig)
    site: SiteConfig = Field(default_factory=SiteConfig)
    levels: list[Level] = Field(..., min_length=1)
    materials: list[MaterialDefinition] = Field(default_factory=list)
    elements: ProjectElements = Field(default_factory=ProjectElements)
    planningParams: PlanningParams = Field(default_factory=PlanningParams)
    extensions: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_unique_level_ids(self) -> ProjectModel:
        seen: set[str] = set()
        for level in self.levels:
            if level.id in seen:
                raise ValueError(f"Duplicate level id '{level.id}'.")
            seen.add(level.id)
        return self


def default_materials() -> list[MaterialDefinition]:
    return [
        MaterialDefinition(
            id="mat-brick-masonry",
            name="Burnt Clay Brick Masonry (230 mm)",
            category="masonry",
            defaultThicknessM=0.23,
            colorHex="#b45309",
            roughness=0.88,
            metalness=0.02,
            textureHint="brick",
        ),
        MaterialDefinition(
            id="mat-aac-block",
            name="AAC Block Masonry (150 mm)",
            category="masonry",
            defaultThicknessM=0.15,
            colorHex="#cbd5e1",
            roughness=0.85,
            metalness=0.02,
            textureHint="aac",
        ),
        MaterialDefinition(
            id="mat-rcc-m25",
            name="Reinforced Cement Concrete M25",
            category="concrete",
            colorHex="#94a3b8",
            roughness=0.80,
            metalness=0.05,
            textureHint="concrete",
        ),
        MaterialDefinition(
            id="mat-cement-plaster",
            name="Cement Plaster Finish",
            category="finish",
            colorHex="#e2e8f0",
            roughness=0.75,
            metalness=0.02,
            textureHint="plaster",
        ),
        MaterialDefinition(
            id="mat-timber-door",
            name="Seasoned Teak / Flush Timber Door",
            category="timber",
            colorHex="#92400e",
            roughness=0.60,
            metalness=0.05,
            textureHint="timber",
        ),
        MaterialDefinition(
            id="mat-upvc-window",
            name="uPVC Glazed Window",
            category="glazing",
            colorHex="#38bdf8",
            roughness=0.15,
            metalness=0.10,
            opacity=0.45,
            textureHint="glass",
        ),
        MaterialDefinition(
            id="mat-structural-steel",
            name="Structural Steel Section",
            category="metal",
            colorHex="#475569",
            roughness=0.35,
            metalness=0.85,
            textureHint="steel",
        ),
        MaterialDefinition(
            id="mat-ceramic-tile",
            name="Vitrified / Ceramic Floor Tile",
            category="finish",
            colorHex="#f1f5f9",
            roughness=0.30,
            metalness=0.05,
            textureHint="tile",
        ),
        MaterialDefinition(
            id="mat-kota-stone",
            name="Polished Kota / Shahabad Stone",
            category="stone",
            colorHex="#64748b",
            roughness=0.55,
            metalness=0.05,
            textureHint="stone",
        ),
    ]


def create_initial_project_model(
    *,
    project_id: UUID | None = None,
    name: str,
    description: str = "",
    building_type: BuildingType = "residential",
    author: str = "",
    plot_width_m: float = 9.144,
    plot_depth_m: float = 12.192,
    length_display_unit: LengthDisplayUnit = "m",
    target_budget_inr_paise: int | None = None,
    now: datetime | None = None,
) -> ProjectModel:
    ts = now or datetime.now(UTC)
    pid = project_id or uuid4()
    return ProjectModel(
        schemaVersion=SCHEMA_VERSION,
        revision=0,
        projectId=pid,
        createdAt=ts,
        updatedAt=ts,
        metadata=ProjectMetadata(
            name=name,
            description=description,
            buildingType=building_type,
            author=author,
        ),
        units=UnitConfig(lengthDisplayUnit=length_display_unit),
        region=RegionConfig(),
        site=SiteConfig(plotWidthM=plot_width_m, plotDepthM=plot_depth_m),
        levels=[
            Level(
                id="level-ground",
                name="Ground Floor",
                elevationM=0.0,
                floorToFloorHeightM=3.0,
                orderIndex=0,
            )
        ],
        materials=default_materials(),
        elements=ProjectElements(),
        planningParams=PlanningParams(targetBudgetInrPaise=target_budget_inr_paise),
    )
