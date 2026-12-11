"""Deterministic quantity takeoff and BOQ domain models (Phase 3)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

QUANTITY_ENGINE_VERSION = "3.0.0"

QuantityClassification = Literal[
    "measured",
    "derived",
    "assumption",
    "allowance",
    "user_entered",
    "unsupported",
]

WorkCategory = Literal[
    "masonry",
    "concrete",
    "doors_windows",
    "flooring",
    "plastering",
    "painting",
    "staircase",
    "roofing",
    "preliminary_steel",
    "allowances",
]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class MeasurementRule(StrictModel):
    ruleId: str
    name: str
    description: str
    version: str = "1.0.0"
    category: WorkCategory
    source: str = "BuildMind Deterministic Geometric Measurement Policy"
    verificationStatus: Literal["geometric_policy", "verified", "user_defined"] = (
        "geometric_policy"
    )


class OptionalAllowanceConfig(StrictModel):
    allowanceId: str = Field(default_factory=lambda: str(uuid4())[:8])
    name: str
    workCategory: WorkCategory = "allowances"
    basisDescription: str
    quantity: float = Field(..., ge=0.0)
    unit: str
    defaultRateInr: float | None = Field(default=None, ge=0.0)
    enabled: bool = True
    source: str = "User / Preliminary Assumption (Not Measured)"


class MeasurementConfig(StrictModel):
    configId: str = "default-geometric-policy"
    configVersion: str = "1.0.0"
    minOpeningDeductionSqm: float = Field(default=0.0, ge=0.0, le=5.0)
    deductPlasterOpenings: bool = True

    # Configurable masonry module sizes & mortar joint (never hardcoded magic counts)
    clayBrickLengthM: float = Field(default=0.19, gt=0.05, le=1.0)
    clayBrickWidthM: float = Field(default=0.09, gt=0.04, le=1.0)
    clayBrickHeightM: float = Field(default=0.09, gt=0.04, le=1.0)
    mortarJointM: float = Field(default=0.01, ge=0.0, le=0.05)

    aacBlockLengthM: float = Field(default=0.60, gt=0.10, le=1.5)
    aacBlockWidthM: float = Field(default=0.20, gt=0.05, le=0.5)
    aacBlockHeightM: float = Field(default=0.20, gt=0.05, le=0.5)

    masonryWastagePct: float = Field(default=5.0, ge=0.0, le=30.0)
    concreteWastagePct: float = Field(default=2.0, ge=0.0, le=20.0)
    flooringTileWidthM: float = Field(default=0.60, gt=0.05, le=3.0)
    flooringTileLengthM: float = Field(default=0.60, gt=0.05, le=3.0)
    flooringWastagePct: float = Field(default=7.0, ge=0.0, le=30.0)
    skirtingHeightM: float = Field(default=0.10, ge=0.0, le=0.5)
    deductDoorsFromSkirting: bool = True

    plasterCoats: int = Field(default=1, ge=1, le=3)
    plasterWastagePct: float = Field(default=3.0, ge=0.0, le=25.0)
    paintCoats: int = Field(default=2, ge=1, le=5)
    paintCoverageSqmPerLiter: float = Field(default=11.0, gt=1.0, le=40.0)
    paintWastagePct: float = Field(default=5.0, ge=0.0, le=25.0)

    includePreliminarySteelAllowance: bool = False
    steelKgPerCumConcrete: float = Field(default=85.0, ge=0.0, le=400.0)
    includeCeilingFinishWithRooms: bool = True

    concreteOverlapPrecedence: Literal["column_then_slab_then_beam"] = (
        "column_then_slab_then_beam"
    )
    quantityRoundingDecimals: int = Field(default=4, ge=0, le=6)
    manualOverrides: dict[str, float] = Field(default_factory=dict)
    optionalAllowances: list[OptionalAllowanceConfig] = Field(default_factory=list)


class QuantityItem(StrictModel):
    quantityId: str
    itemCode: str
    description: str
    workCategory: WorkCategory
    materialCategory: str
    quantity: float
    rawQuantity: float
    procurementQuantity: float
    wastagePct: float = 0.0
    unit: str
    classification: QuantityClassification
    calculationMethod: str
    elementIds: list[str] = Field(default_factory=list)
    levelIds: list[str] = Field(default_factory=list)
    materialId: str | None = None
    assumptions: list[str] = Field(default_factory=list)
    ruleId: str
    engineVersion: str = QUANTITY_ENGINE_VERSION
    validationStatus: Literal["valid", "warning", "unsupported"] = "valid"
    missingData: str | None = None


class BOQLineItem(StrictModel):
    boqLineId: str
    serialNo: int
    itemCode: str
    description: str
    workCategory: WorkCategory
    materialCategory: str
    measuredQuantity: float
    billableQuantity: float
    unit: str
    levelId: str
    levelName: str
    elementIds: list[str] = Field(default_factory=list)
    materialId: str | None = None
    measurementRuleId: str
    calculationMethod: str
    classification: QuantityClassification
    assumptions: list[str] = Field(default_factory=list)
    wastagePct: float = 0.0
    isManualOverride: bool = False
    rateId: str | None = None
    rateStatus: Literal["unpriced", "priced", "unit_mismatch"] = "unpriced"
    unitRateInr: str | None = None
    lineAmountInr: str | None = None


class QuantitySummary(StrictModel):
    totalWallLengthM: float = 0.0
    grossWallFaceAreaSqm: float = 0.0
    netWallFaceAreaSqm: float = 0.0
    grossMasonryVolumeCum: float = 0.0
    netMasonryVolumeCum: float = 0.0
    openingDeductionAreaSqm: float = 0.0
    wallFootprintAreaSqm: float = 0.0
    clearFloorAreaSqm: float = 0.0
    centerlineFloorAreaSqm: float = 0.0
    grossFloorAreaSqm: float = 0.0
    slabAreaSqm: float = 0.0
    ceilingAreaSqm: float = 0.0
    skirtingLengthM: float = 0.0
    plasterAreaSqm: float = 0.0
    paintAreaSqm: float = 0.0
    paintLiters: float = 0.0
    concreteVolumeCum: float = 0.0
    slabConcreteCum: float = 0.0
    columnConcreteCum: float = 0.0
    beamConcreteCum: float = 0.0
    stairConcreteCum: float = 0.0
    doorCount: int = 0
    windowCount: int = 0
    genericOpeningCount: int = 0
    doorAreaSqm: float = 0.0
    windowAreaSqm: float = 0.0
    preliminaryBrickCount: float = 0.0
    preliminaryAacBlockCount: float = 0.0
    preliminaryTileCount: float = 0.0
    preliminarySteelKg: float = 0.0


class QuantityAndBOQResponse(StrictModel):
    runId: str = Field(default_factory=lambda: str(uuid4()))
    projectId: str
    projectRevision: int
    schemaVersion: str
    geometryEngineVersion: str
    quantityEngineVersion: str = QUANTITY_ENGINE_VERSION
    measurementConfigVersion: str
    calculatedAt: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    summary: QuantitySummary
    rulesApplied: list[MeasurementRule] = Field(default_factory=list)
    quantityItems: list[QuantityItem] = Field(default_factory=list)
    boqLines: list[BOQLineItem] = Field(default_factory=list)
    missingSpecifications: list[str] = Field(default_factory=list)
    unsupportedItems: list[str] = Field(default_factory=list)
    disclaimers: list[str] = Field(
        default_factory=lambda: [
            "Preliminary quantities derived strictly from canonical BIM geometry descriptors.",
            "Columns, beams, slabs, and preliminary steel allowances are conceptual and NOT structurally engineered.",
            "Brick counts, tile counts, paint liters, and allowances depend on user/default sizing assumptions.",
            "Verify quantities and specifications with a qualified Quantity Surveyor before tendering.",
        ]
    )
