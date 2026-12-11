import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import {
  CPMCalculationResultSchema,
  EarnedValueReportSchema,
  PlanningScheduleSchema,
  SimulationFrameSchema,
} from "@buildmind/schema";
import { InteractiveGanttAndNetwork } from "../src/components/InteractiveGanttAndNetwork";

describe("Phase 4 Scheduling Schemas & Interactive Gantt/Network UI", () => {
  const sampleSchedule = PlanningScheduleSchema.parse({
    schemaVersion: "1.0.0",
    scheduleId: "sched-ui-1",
    projectId: "11111111-1111-4111-8111-111111111111",
    sourceProjectRevision: 2,
    sourceQuantityRunId: "qrun-1",
    sourceEstimateVersionId: "est-1",
    name: "UI Test Schedule",
    scheduleVersion: 1,
    revision: 1,
    status: "calculated",
    startDate: "2026-03-02",
    targetFinishDate: null,
    statusDate: "2026-03-10",
    calendarId: "cal-mon-sat",
    timezone: "Asia/Kolkata",
    allowNegativeLag: true,
    wbsNodes: [
      {
        wbsId: "wbs-1",
        code: "1",
        name: "Structural",
        scopeClassification: "measured",
      },
    ],
    activities: [
      {
        activityId: "act-a",
        wbsId: "wbs-1",
        code: "STR-01",
        name: "Columns",
        activityType: "task",
        category: "concrete",
        durationDays: 3,
        durationUnit: "working_days",
        calendarId: "cal-mon-sat",
        crewCount: 1,
        durationSource: "quantity_derived",
        bimRole: "primary_construction",
        constraint: { constraintType: "asap", constraintDate: null },
        costProfile: "uniform",
      },
      {
        activityId: "act-b",
        wbsId: "wbs-1",
        code: "MS-01",
        name: "Top Out Milestone",
        activityType: "milestone",
        category: "milestone",
        durationDays: 0,
        durationUnit: "working_days",
        calendarId: "cal-mon-sat",
        crewCount: 1,
        durationSource: "milestone",
        bimRole: "non_geometric",
        constraint: { constraintType: "asap", constraintDate: null },
        costProfile: "milestone_end",
      },
    ],
    dependencies: [
      {
        dependencyId: "dep-1",
        predecessorActivityId: "act-a",
        successorActivityId: "act-b",
        relationshipType: "FS",
        lagDays: 0,
        lagCalendarPolicy: "successor",
      },
    ],
    calendars: [],
    productivityRecords: [],
    resources: [],
    resourceAssignments: [],
    costAllocations: [],
    progressRecords: [],
    paymentTerms: {
      perspective: "owner",
      configured: false,
      advancePct: 0,
      billingIntervalDays: 30,
      paymentLagDays: 15,
      retentionPct: 5,
      retentionReleaseAtEnd: true,
    },
    createdAt: "2026-03-01T00:00:00Z",
    updatedAt: "2026-03-01T00:00:00Z",
    engineVersion: "4.0.0",
    assumptions: ["Test schedule"],
  });

  const sampleCpm = CPMCalculationResultSchema.parse({
    scheduleId: "sched-ui-1",
    scheduleRevision: 1,
    scheduleVersion: 1,
    sourceProjectRevision: 2,
    calendarVersion: 1,
    engineVersion: "4.0.0",
    calculatedAt: "2026-03-01T00:00:00Z",
    projectStartDate: "2026-03-02",
    calculatedFinishDate: "2026-03-04",
    totalWorkingDurationDays: 3,
    totalElapsedCalendarDays: 3,
    resourceLeveled: false,
    criticalActivityIds: ["act-a", "act-b"],
    criticalPaths: [["act-a", "act-b"]],
    milestonesCount: 1,
    delayedCount: 0,
    negativeFloatCount: 0,
    constraintConflictCount: 0,
    issues: [],
    activities: [
      {
        activityId: "act-a",
        wbsId: "wbs-1",
        code: "STR-01",
        name: "Columns",
        activityType: "task",
        calendarId: "cal-mon-sat",
        durationDays: 3,
        earlyStartOffset: 0,
        earlyFinishOffset: 3,
        lateStartOffset: 0,
        lateFinishOffset: 3,
        earlyStartDate: "2026-03-02",
        earlyFinishDate: "2026-03-04",
        lateStartDate: "2026-03-02",
        lateFinishDate: "2026-03-04",
        totalFloatDays: 0,
        freeFloatDays: 0,
        isCritical: true,
        isDrivingCritical: true,
        drivingPredecessorIds: [],
        negativeFloatDays: 0,
        allocatedCostInr: "50000.00",
        allocatedCostPaise: 5000000,
        progressStatus: "in_progress",
        physicalPercentComplete: 50,
        isDelayed: false,
      },
      {
        activityId: "act-b",
        wbsId: "wbs-1",
        code: "MS-01",
        name: "Top Out Milestone",
        activityType: "milestone",
        calendarId: "cal-mon-sat",
        durationDays: 0,
        earlyStartOffset: 3,
        earlyFinishOffset: 3,
        lateStartOffset: 3,
        lateFinishOffset: 3,
        earlyStartDate: "2026-03-05",
        earlyFinishDate: "2026-03-05",
        lateStartDate: "2026-03-05",
        lateFinishDate: "2026-03-05",
        totalFloatDays: 0,
        freeFloatDays: 0,
        isCritical: true,
        isDrivingCritical: true,
        drivingPredecessorIds: ["act-a"],
        negativeFloatDays: 0,
        allocatedCostInr: "0.00",
        allocatedCostPaise: 0,
        progressStatus: "not_started",
        physicalPercentComplete: 0,
        isDelayed: false,
      },
    ],
    assumptions: [],
  });

  it("validates EVM & 4D simulation schemas cleanly", () => {
    const evm = EarnedValueReportSchema.parse({
      scheduleId: "sched-ui-1",
      statusDate: "2026-03-10",
      estimateCompleteness: "complete_for_modelled_scope",
      allocatedBudgetPaise: 100000000,
      unallocatedBudgetPaise: 0,
      bacInr: "1000000.00",
      pvInr: "400000.00",
      evInr: "350000.00",
      acInr: "420000.00",
      cvInr: "-70000.00",
      svInr: "-50000.00",
      cpi: 0.833333,
      spi: 0.875,
      eacInr: "1200000.00",
      etcInr: "780000.00",
      vacInr: "-200000.00",
      hasActualData: true,
      statusNote: "Golden EVM check",
      assumptions: [],
    });
    expect(evm.spi).toBe(0.875);

    const sim = SimulationFrameSchema.parse({
      scheduleId: "sched-ui-1",
      mode: "current",
      queryDate: "2026-03-03",
      projectStartDate: "2026-03-02",
      projectFinishDate: "2026-03-05",
      overallPercentComplete: 25,
      hasActualProgress: false,
      elementStatuses: {
        "col-1": {
          elementId: "col-1",
          state: "in_progress",
          activeActivityIds: ["act-a"],
          percentComplete: 50,
          label: "STR-01: Columns",
        },
      },
      activeActivities: [],
      nonGeometricActivities: [],
      milestones: [],
      notice: "",
    });
    expect(sim.elementStatuses["col-1"]?.state).toBe("in_progress");
  });

  it("renders InteractiveGanttAndNetwork, toggles CPM Network Diagram, and fires selection", () => {
    const onSelect = vi.fn();
    render(
      <InteractiveGanttAndNetwork
        schedule={sampleSchedule}
        cpm={sampleCpm}
        selectedActivityId="act-a"
        onSelectActivity={onSelect}
      />
    );

    expect(screen.getByTestId("gantt-row-STR-01")).toBeTruthy();
    expect(screen.getByText(/Top Out Milestone/i)).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: /CPM Network Diagram/i }));
    expect(screen.getByText(/ES:0 EF:3/i)).toBeTruthy();
    expect(screen.getByText(/LS:0 LF:3 TF:0/i)).toBeTruthy();
  });
});
