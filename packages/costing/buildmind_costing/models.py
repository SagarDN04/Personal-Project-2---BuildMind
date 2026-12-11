"""Material specifications and versioned regional rate catalog models."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

COST_ENGINE_VERSION = "3.0.0"

RateKind = Literal[
    "material",
    "labour",
    "equipment",
    "composite",
    "transport",
    "user_defined",
]

RateSourceType = Literal[
    "official_schedule",
    "supplier_quote",
    "user_entered",
    "demonstration",
]

RateVerificationStatus = Literal[
    "demonstration",
    "user_verified",
    "official_verified",
    "unverified",
    "outdated",
]

TaxTreatment = Literal["exclusive", "inclusive", "exempt"]

ScenarioKind = Literal["economy", "standard", "premium", "custom"]

CompletenessStatus = Literal[
    "complete_for_modelled_scope",
    "partially_priced",
    "missing_required_data",
    "requires_professional_review",
]

AreaDenominatorKind = Literal["clear_floor_area", "gross_floor_area", "slab_area"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class MaterialSpecification(StrictModel):
    """Physical and measurement properties separate from 3D colors and unit prices."""

    specId: str
    materialId: str
    name: str
    category: str
    unit: str
    nominalDimensions: str = ""
    actualDimensions: str = ""
    densityKgPerCum: float | None = None
    coverageRateDesc: str | None = None
    defaultWastagePct: float = Field(default=5.0, ge=0.0, le=30.0)
    manufacturerRef: str = ""
    sourceName: str = "BuildMind Physical Spec Policy (User Configurable)"
    verificationStatus: Literal[
        "demonstration", "user_verified", "manufacturer_supplied"
    ] = "demonstration"


class ConstructionRateRecord(StrictModel):
    rateId: str = Field(default_factory=lambda: str(uuid4()))
    catalogId: str = "cat-kolhapur-demo"
    catalogVersion: int = Field(default=1, ge=1)
    rateVersion: int = Field(default=1, ge=1)
    supersedesRateId: str | None = None
    itemCode: str
    description: str
    workCategory: str
    materialCategory: str
    unit: str
    rateAmountInr: str  # Decimal string for exact financial serialization
    ratePaise: int = Field(..., ge=0)
    currency: Literal["INR"] = "INR"
    country: str = "India"
    state: str = "Maharashtra"
    city: str = "Kolhapur"
    rateKind: RateKind = "composite"
    sourceType: RateSourceType = "demonstration"
    sourceName: str
    sourceUrl: str | None = None
    publicationDate: str | None = None
    effectiveDate: str | None = None
    retrievalDate: str | None = None
    verificationStatus: RateVerificationStatus = "demonstration"
    includesMaterial: bool = True
    includesLabour: bool = True
    includesEquipment: bool = False
    includesTransport: bool = False
    includesTax: bool = False
    includesOverhead: bool = False
    applicableAssumptions: list[str] = Field(default_factory=list)
    active: bool = True
    createdAt: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class TaxConfiguration(StrictModel):
    treatment: TaxTreatment = "exclusive"
    defaultTaxRatePct: float = Field(default=18.0, ge=0.0, le=50.0)
    categoryTaxRatesPct: dict[str, float] = Field(default_factory=dict)
    taxNote: str = (
        "Illustrative configurable tax rate ONLY. Verify GST/works-contract tax applicability "
        "with a qualified tax practitioner before financial commitment."
    )


class CostAdjustmentsConfig(StrictModel):
    overheadPct: float = Field(default=10.0, ge=0.0, le=50.0)
    contractorProfitPct: float = Field(default=10.0, ge=0.0, le=50.0)
    contingencyPct: float = Field(default=5.0, ge=0.0, le=30.0)
    escalationPct: float = Field(default=0.0, ge=0.0, le=30.0)
    transportationPct: float = Field(default=0.0, ge=0.0, le=30.0)
    discountInr: str = "0.00"
    areaDenominatorKind: AreaDenominatorKind = "clear_floor_area"
    scenario: ScenarioKind = "standard"
    tax: TaxConfiguration = Field(default_factory=TaxConfiguration)


class EstimateLineCost(StrictModel):
    boqLineId: str
    itemCode: str
    description: str
    workCategory: str
    materialCategory: str
    levelId: str
    levelName: str
    measuredQuantity: float
    billableQuantity: float
    unit: str
    rateId: str | None = None
    rateItemCode: str | None = None
    rateKind: RateKind | None = None
    rateSourceType: RateSourceType | None = None
    rateVerificationStatus: RateVerificationStatus | None = None
    rateAmountInr: str | None = None
    lineAmountInr: str = "0.00"
    lineAmountPaise: int = 0
    rateStatus: Literal["priced", "unpriced", "unit_mismatch"]
    classification: str
    notes: list[str] = Field(default_factory=list)


class EstimateCompleteness(StrictModel):
    status: CompletenessStatus
    totalBoqLines: int
    pricedLines: int
    unpricedLines: int
    unitMismatchLines: int
    unsupportedQuantities: int
    measuredScopeCount: int
    allowanceScopeCount: int
    missingScopeNotes: list[str] = Field(default_factory=list)


class CostEstimateResult(StrictModel):
    estimateId: str = Field(default_factory=lambda: str(uuid4()))
    projectId: str
    projectRevision: int
    estimateVersion: int = 1
    quantityRunId: str
    boqVersion: str = "3.0.0"
    rateCatalogId: str
    rateCatalogVersion: int
    costEngineVersion: str = COST_ENGINE_VERSION
    scenario: ScenarioKind
    currency: Literal["INR"] = "INR"
    createdAt: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())

    materialCostInr: str
    labourCostInr: str
    equipmentCostInr: str
    compositeWorkCostInr: str
    transportCostInr: str
    allowanceCostInr: str
    knownSubtotalInr: str
    overheadAmountInr: str
    profitAmountInr: str
    contingencyAmountInr: str
    escalationAmountInr: str
    discountInr: str
    preTaxTotalInr: str
    taxAmountInr: str
    grandTotalInr: str
    grandTotalPaise: int

    areaDenominatorKind: AreaDenominatorKind
    areaDenominatorSqm: float
    areaDenominatorSqft: float
    costPerSqmInr: str | None = None
    costPerSqftInr: str | None = None

    completeness: EstimateCompleteness
    selectedRateIds: list[str] = Field(default_factory=list)
    lineItems: list[EstimateLineCost] = Field(default_factory=list)
    categoryBreakdown: dict[str, str] = Field(default_factory=dict)
    floorBreakdown: dict[str, str] = Field(default_factory=dict)
    materialBreakdown: dict[str, str] = Field(default_factory=dict)
    assumptions: list[str] = Field(default_factory=list)
    disclaimers: list[str] = Field(
        default_factory=lambda: [
            "Preliminary cost estimate derived from modelled BIM scope and selected rate records.",
            "Regional demonstration rates are illustrative ONLY — not verified Kolhapur CSR or contractor bids.",
            "Missing rates, unmodelled foundations/MEP, and tax rules can materially alter total construction cost.",
            "Requires review by a qualified Quantity Surveyor and licensed engineer before tendering.",
        ]
    )


class ScenarioComparisonResult(StrictModel):
    baselineEstimate: CostEstimateResult
    scenarioEstimate: CostEstimateResult
    absoluteDiffInr: str
    percentageDiff: float
    changedAssumptions: list[str]
    affectedCategoryDiffsInr: dict[str, str]
