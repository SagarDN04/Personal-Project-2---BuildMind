"""Pydantic v2 domain contracts for BuildMind Phase 4 scheduling, 4D BIM, cash flow & EVM."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

SCHEDULING_ENGINE_VERSION = "4.0.0"
SCHEDULE_SCHEMA_VERSION = "1.0.0"

ActivityType = Literal["task", "milestone", "summary", "loe"]
DurationSource = Literal[
    "quantity_derived", "user_entered", "milestone", "fixed", "allowance"
]
DependencyType = Literal["FS", "SS", "FF", "SF"]
LagCalendarPolicy = Literal["successor", "predecessor", "continuous"]
ConstraintType = Literal["asap", "snet", "fnlt", "mso", "mfo"]
ScheduleStatus = Literal["draft", "calculated", "baseline", "revised", "archived"]
ProgressStatus = Literal["not_started", "in_progress", "completed", "on_hold"]
CostProfileKind = Literal["uniform", "front_loaded", "back_loaded", "milestone_end"]
AllocationMethodKind = Literal[
    "quantity", "percentage", "manual", "shared", "allowance"
]
SimulationMode = Literal["baseline", "current", "actual"]
BimActivityRole = Literal[
    "primary_construction",
    "finish",
    "inspection",
    "procurement",
    "non_geometric",
]
ElementSimState = Literal[
    "future", "in_progress", "completed", "delayed", "no_actual_data"
]


class StrictSchedModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class CalendarHoliday(StrictSchedModel):
    date: str  # YYYY-MM-DD
    name: str
    source: str = "User-Defined Holiday"
    year: int | None = None


class CalendarException(StrictSchedModel):
    date: str  # YYYY-MM-DD
    isWorking: bool
    hours: float = Field(default=8.0, ge=0.0, le=24.0)
    reason: str = ""


class ConstructionCalendar(StrictSchedModel):
    calendarId: str
    name: str
    calendarVersion: int = Field(default=1, ge=1)
    timezone: str = "Asia/Kolkata"
    workingWeekdays: list[int] = Field(
        default_factory=lambda: [0, 1, 2, 3, 4, 5]
    )  # 0=Mon..6=Sun
    hoursPerDay: float = Field(default=8.0, gt=0.0, le=24.0)
    workStartHour: int = Field(default=9, ge=0, le=23)
    templateKind: Literal["mon_sat", "mon_fri", "continuous", "custom"] = "mon_sat"
    holidays: list[CalendarHoliday] = Field(default_factory=list)
    exceptions: list[CalendarException] = Field(default_factory=list)
    assumptions: str = (
        "Half-open [start, finish) working-day slot convention; default timezone Asia/Kolkata."
    )


class ProductivityRecord(StrictSchedModel):
    productivityId: str
    activityCategory: str
    name: str
    quantityUnit: str
    outputPerCrewPerDay: float = Field(..., gt=0.0)
    crewComposition: str
    region: str = "Kolhapur, Maharashtra (Demonstration)"
    source: str = "BuildMind Demonstration Productivity Dataset"
    sourceReference: str = "Illustrative testing baseline only — NOT PWD/CPWD standard"
    effectiveDate: str = "2026-01-01"
    verificationStatus: Literal["demonstration", "user_verified"] = "demonstration"
    assumptions: str = (
        "Linear crew scaling assumption: duration = quantity / (output_per_crew_day * crew_count)."
    )


class WBSNode(StrictSchedModel):
    wbsId: str = Field(default_factory=lambda: f"wbs-{str(uuid4())[:8]}")
    parentWbsId: str | None = None
    code: str
    name: str
    description: str = ""
    sortOrder: int = 0
    scopeClassification: Literal["measured", "user_defined", "allowance"] = "measured"
    linkedLevelIds: list[str] = Field(default_factory=list)
    linkedElementIds: list[str] = Field(default_factory=list)


class ActivityConstraint(StrictSchedModel):
    constraintType: ConstraintType = "asap"
    constraintDate: str | None = None  # ISO YYYY-MM-DD


class ScheduleActivity(StrictSchedModel):
    activityId: str = Field(default_factory=lambda: f"act-{str(uuid4())[:8]}")
    wbsId: str
    code: str
    name: str
    description: str = ""
    activityType: ActivityType = "task"
    category: str = "general"
    levelId: str | None = None
    durationDays: float = Field(default=1.0, ge=0.0)
    durationUnit: Literal["working_days"] = "working_days"
    calendarId: str = "cal-mon-sat"
    quantity: float | None = Field(default=None, ge=0.0)
    quantityUnit: str | None = None
    productivityId: str | None = None
    productivityRate: float | None = Field(default=None, gt=0.0)
    crewCount: float = Field(default=1.0, gt=0.0)
    durationSource: DurationSource = "user_entered"
    assignedResourceIds: list[str] = Field(default_factory=list)
    linkedElementIds: list[str] = Field(default_factory=list)
    linkedBoqItemIds: list[str] = Field(default_factory=list)
    bimRole: BimActivityRole = "primary_construction"
    constraint: ActivityConstraint = Field(default_factory=ActivityConstraint)
    costProfile: CostProfileKind = "uniform"
    sortOrder: int = 0
    notes: str = ""
    assumptions: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_milestone_duration(self) -> ScheduleActivity:
        if self.activityType == "milestone" and abs(self.durationDays) > 1e-9:
            raise ValueError("Milestones must have durationDays = 0.")
        return self


class ActivityDependency(StrictSchedModel):
    dependencyId: str = Field(default_factory=lambda: f"dep-{str(uuid4())[:8]}")
    predecessorActivityId: str
    successorActivityId: str
    relationshipType: DependencyType = "FS"
    lagDays: float = 0.0
    lagCalendarPolicy: LagCalendarPolicy = "successor"

    @model_validator(mode="after")
    def _no_self_loop(self) -> ActivityDependency:
        if self.predecessorActivityId == self.successorActivityId:
            raise ValueError("Self-dependency is not permitted.")
        return self


class ResourceDefinition(StrictSchedModel):
    resourceId: str = Field(default_factory=lambda: f"res-{str(uuid4())[:8]}")
    name: str
    kind: Literal["labour_crew", "equipment", "subcontractor"] = "labour_crew"
    unit: str = "crew"
    maxUnitsPerDay: float = Field(default=2.0, gt=0.0)
    calendarId: str = "cal-mon-sat"
    notes: str = ""


class ResourceAssignment(StrictSchedModel):
    assignmentId: str = Field(default_factory=lambda: f"asg-{str(uuid4())[:8]}")
    activityId: str
    resourceId: str
    unitsPerDay: float = Field(default=1.0, gt=0.0)


class CostAllocationRecord(StrictSchedModel):
    allocationId: str = Field(default_factory=lambda: f"alc-{str(uuid4())[:8]}")
    scheduleId: str
    estimateVersionId: str
    activityId: str
    boqItemId: str
    itemCode: str
    allocationMethod: AllocationMethodKind = "manual"
    allocatedQuantity: float | None = Field(default=None, ge=0.0)
    allocationPercentage: float = Field(default=100.0, ge=0.0, le=100.0)
    allocatedAmountInr: str
    allocatedAmountPaise: int = Field(..., ge=0)
    assumptions: str = ""


class ProgressRecord(StrictSchedModel):
    progressId: str = Field(default_factory=lambda: f"prg-{str(uuid4())[:8]}")
    activityId: str
    statusDate: str  # ISO YYYY-MM-DD
    actualStart: str | None = None
    actualFinish: str | None = None
    physicalPercentComplete: float = Field(default=0.0, ge=0.0, le=100.0)
    actualQuantity: float | None = Field(default=None, ge=0.0)
    remainingDurationDays: float | None = Field(default=None, ge=0.0)
    actualCostInr: str = "0.00"
    actualCostPaise: int = Field(default=0, ge=0)
    status: ProgressStatus = "not_started"
    notes: str = ""
    source: str = "Site Engineer Entry"
    recordedBy: str = "dev-architect"
    recordedAt: datetime = Field(default_factory=lambda: datetime.now(UTC))


class PaymentTermsConfig(StrictSchedModel):
    perspective: Literal["owner", "contractor"] = "owner"
    configured: bool = False
    advancePct: float = Field(default=0.0, ge=0.0, le=50.0)
    billingIntervalDays: int = Field(default=30, ge=1, le=90)
    paymentLagDays: int = Field(default=15, ge=0, le=120)
    retentionPct: float = Field(default=5.0, ge=0.0, le=20.0)
    retentionReleaseAtEnd: bool = True


class PlanningSchedule(StrictSchedModel):
    schemaVersion: str = SCHEDULE_SCHEMA_VERSION
    scheduleId: str = Field(default_factory=lambda: str(uuid4()))
    projectId: str
    sourceProjectRevision: int = 0
    sourceQuantityRunId: str | None = None
    sourceEstimateVersionId: str | None = None
    name: str
    scheduleVersion: int = Field(default=1, ge=1)
    revision: int = Field(default=1, ge=1)
    status: ScheduleStatus = "draft"
    startDate: str  # YYYY-MM-DD
    targetFinishDate: str | None = None
    statusDate: str | None = None
    calendarId: str = "cal-mon-sat"
    timezone: str = "Asia/Kolkata"
    allowNegativeLag: bool = True
    wbsNodes: list[WBSNode] = Field(default_factory=list)
    activities: list[ScheduleActivity] = Field(default_factory=list)
    dependencies: list[ActivityDependency] = Field(default_factory=list)
    calendars: list[ConstructionCalendar] = Field(default_factory=list)
    productivityRecords: list[ProductivityRecord] = Field(default_factory=list)
    resources: list[ResourceDefinition] = Field(default_factory=list)
    resourceAssignments: list[ResourceAssignment] = Field(default_factory=list)
    costAllocations: list[CostAllocationRecord] = Field(default_factory=list)
    progressRecords: list[ProgressRecord] = Field(default_factory=list)
    paymentTerms: PaymentTermsConfig = Field(default_factory=PaymentTermsConfig)
    createdAt: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updatedAt: datetime = Field(default_factory=lambda: datetime.now(UTC))
    engineVersion: str = SCHEDULING_ENGINE_VERSION
    assumptions: list[str] = Field(
        default_factory=lambda: [
            "Preliminary planning schedule only — NOT resource-leveled unless explicitly run.",
            "Demonstration productivity rates are illustrative only and require regional engineering review.",
        ]
    )


# --- Calculation & Analytical Response Models ---


class ScheduledActivityResult(StrictSchedModel):
    activityId: str
    wbsId: str
    code: str
    name: str
    activityType: ActivityType
    calendarId: str
    durationDays: float
    earlyStartOffset: float
    earlyFinishOffset: float
    lateStartOffset: float
    lateFinishOffset: float
    earlyStartDate: str
    earlyFinishDate: str
    lateStartDate: str
    lateFinishDate: str
    totalFloatDays: float
    freeFloatDays: float
    isCritical: bool
    isDrivingCritical: bool
    drivingPredecessorIds: list[str] = Field(default_factory=list)
    constraintConflict: str | None = None
    negativeFloatDays: float = 0.0
    allocatedCostInr: str = "0.00"
    allocatedCostPaise: int = 0
    progressStatus: ProgressStatus = "not_started"
    physicalPercentComplete: float = 0.0
    isDelayed: bool = False


class ScheduleIssue(StrictSchedModel):
    code: str
    severity: Literal["error", "warning", "info"]
    message: str
    activityIds: list[str] = Field(default_factory=list)


class CPMCalculationResult(StrictSchedModel):
    scheduleId: str
    scheduleRevision: int
    scheduleVersion: int
    sourceProjectRevision: int
    sourceQuantityRunId: str | None = None
    sourceEstimateVersionId: str | None = None
    calendarVersion: int = 1
    engineVersion: str = SCHEDULING_ENGINE_VERSION
    calculatedAt: datetime = Field(default_factory=lambda: datetime.now(UTC))
    projectStartDate: str
    calculatedFinishDate: str
    totalWorkingDurationDays: float
    totalElapsedCalendarDays: int
    resourceLeveled: bool = False
    criticalActivityIds: list[str] = Field(default_factory=list)
    criticalPaths: list[list[str]] = Field(default_factory=list)
    milestonesCount: int = 0
    delayedCount: int = 0
    negativeFloatCount: int = 0
    constraintConflictCount: int = 0
    issues: list[ScheduleIssue] = Field(default_factory=list)
    activities: list[ScheduledActivityResult] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)


class ResourceDailyLoad(StrictSchedModel):
    date: str
    resourceId: str
    resourceName: str
    demandUnits: float
    capacityUnits: float
    overAllocated: bool


class ResourceUtilizationSummary(StrictSchedModel):
    resourceId: str
    name: str
    kind: str
    maxUnitsPerDay: float
    peakDemandUnits: float
    overAllocatedDaysCount: int
    totalAssignedUnitsDays: float


class ResourceDemandReport(StrictSchedModel):
    scheduleId: str
    resourceLeveled: bool = False
    notice: str = (
        "Resource demand calculated from CPM Early dates. CPM schedule is NOT automatically resource-leveled."
    )
    summaries: list[ResourceUtilizationSummary] = Field(default_factory=list)
    overAllocationDates: list[ResourceDailyLoad] = Field(default_factory=list)
    dailyLoads: list[ResourceDailyLoad] = Field(default_factory=list)


class CashFlowPeriodPoint(StrictSchedModel):
    periodKey: str
    label: str
    plannedExpenditureInr: str
    plannedExpenditurePaise: int
    cumulativeExpenditureInr: str
    cumulativeExpenditurePaise: int
    expectedPaymentInr: str
    expectedPaymentPaise: int
    cumulativePaymentInr: str
    cumulativePaymentPaise: int
    netCashInr: str
    netCashPaise: int


class CashFlowReport(StrictSchedModel):
    scheduleId: str
    granularity: Literal["daily", "weekly", "monthly"]
    perspective: Literal["owner", "contractor"]
    paymentTermsConfigured: bool
    classificationLabel: str
    allocatedBudgetInr: str
    allocatedBudgetPaise: int
    unallocatedBudgetInr: str
    unallocatedBudgetPaise: int
    peakFundingRequirementInr: str
    peakFundingRequirementPaise: int
    periods: list[CashFlowPeriodPoint] = Field(default_factory=list)
    disclaimers: list[str] = Field(default_factory=list)


class SCurvePoint(StrictSchedModel):
    periodKey: str
    label: str
    baselinePlannedInr: str | None = None
    currentPlannedInr: str
    earnedValueInr: str | None = None
    actualCostInr: str | None = None
    physicalProgressPct: float | None = None
    costWeightedProgressPct: float | None = None


class SCurveReport(StrictSchedModel):
    scheduleId: str
    granularity: Literal["daily", "weekly", "monthly"]
    statusDate: str
    hasActualProgressData: bool
    hasBaselineData: bool
    points: list[SCurvePoint] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class EarnedValueReport(StrictSchedModel):
    scheduleId: str
    statusDate: str
    estimateVersionId: str | None = None
    estimateCompleteness: str = "unavailable"
    allocatedBudgetPaise: int
    unallocatedBudgetPaise: int
    bacInr: str
    pvInr: str
    evInr: str
    acInr: str
    cvInr: str
    svInr: str
    cpi: float | None = None
    spi: float | None = None
    eacInr: str | None = None
    etcInr: str | None = None
    vacInr: str | None = None
    hasActualData: bool = False
    statusNote: str = ""
    assumptions: list[str] = Field(default_factory=list)


class SimulationElementStatus(StrictSchedModel):
    elementId: str
    state: ElementSimState
    activeActivityIds: list[str] = Field(default_factory=list)
    primaryActivityId: str | None = None
    percentComplete: float = 0.0
    label: str = ""


class SimulationFrame(StrictSchedModel):
    scheduleId: str
    mode: SimulationMode
    queryDate: str
    projectStartDate: str
    projectFinishDate: str
    overallPercentComplete: float
    hasActualProgress: bool
    elementStatuses: dict[str, SimulationElementStatus] = Field(default_factory=dict)
    activeActivities: list[ScheduledActivityResult] = Field(default_factory=list)
    nonGeometricActivities: list[ScheduledActivityResult] = Field(default_factory=list)
    milestones: list[ScheduledActivityResult] = Field(default_factory=list)
    notice: str = ""


class ActivityComparisonDelta(StrictSchedModel):
    activityId: str
    code: str
    name: str
    changeKind: Literal["unchanged", "modified", "added", "removed"]
    durationDeltaDays: float = 0.0
    finishDateBaseline: str | None = None
    finishDateCurrent: str | None = None
    totalFloatDeltaDays: float = 0.0
    criticalityChanged: bool = False


class ScheduleComparisonResult(StrictSchedModel):
    baselineLabel: str
    targetLabel: str
    baselineFinishDate: str
    targetFinishDate: str
    durationDeltaDays: float
    finishCalendarDeltaDays: int
    criticalPathChanged: bool
    changedAssumptions: list[str] = Field(default_factory=list)
    activityDeltas: list[ActivityComparisonDelta] = Field(default_factory=list)


class GeneratedSchedulePreview(StrictSchedModel):
    projectId: str
    sourceProjectRevision: int
    sourceQuantityRunId: str | None = None
    sourceEstimateVersionId: str | None = None
    wbsNodes: list[WBSNode]
    activities: list[ScheduleActivity]
    dependencies: list[ActivityDependency]
    resources: list[ResourceDefinition]
    resourceAssignments: list[ResourceAssignment]
    costAllocations: list[CostAllocationRecord]
    missingInputs: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
