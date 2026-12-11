"""Phase 4 golden CPM, EVM, calendar, dependency, resource, cashflow, S-curve & 4D simulation tests."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from buildmind.schema import (
    ColumnElement,
    OpeningElement,
    Point2D,
    ProjectMetadata,
    ProjectModel,
    SlabElement,
    WallElement,
    default_materials,
)
from buildmind_costing import calculate_cost_estimate, demonstration_kolhapur_rates
from buildmind_quantity import calculate_quantities_and_boq
from buildmind_scheduling import (
    ActivityConstraint,
    ActivityDependency,
    CalendarHoliday,
    CostAllocationError,
    PaymentTermsConfig,
    PlanningSchedule,
    ProgressRecord,
    ResourceAssignment,
    ResourceDefinition,
    ScheduleActivity,
    ScheduleGraphError,
    WBSNode,
    allocate_boq_item,
    analyze_resource_demand,
    calculate_cashflow_report,
    calculate_cpm_schedule,
    calculate_schedule_evm,
    compare_schedules,
    compute_duration_from_productivity,
    compute_evm_metrics,
    compute_simulation_frame,
    default_calendars,
    evaluate_what_if_scenario,
    generate_s_curve,
    is_working_day,
    merge_generated_preview_into_schedule,
    preview_generated_activities,
    validate_and_reconcile_allocations,
    working_duration_between,
)


def _continuous_schedule(
    acts: list[ScheduleActivity],
    deps: list[ActivityDependency],
    *,
    start_date: str = "2026-01-01",
    target_finish: str | None = None,
    allow_negative_lag: bool = True,
) -> PlanningSchedule:
    wbs = [WBSNode(wbsId="wbs-1", code="1", name="Golden WBS")]
    return PlanningSchedule(
        scheduleId="sched-golden",
        projectId=str(uuid4()),
        name="Golden CPM",
        startDate=start_date,
        targetFinishDate=target_finish,
        calendarId="cal-continuous",
        calendars=default_calendars(),
        allowNegativeLag=allow_negative_lag,
        wbsNodes=wbs,
        activities=acts,
        dependencies=deps,
    )


def test_golden_cpm_section_17_exact_forward_backward_float_and_path() -> None:
    # Golden CPM network (Section 17): A(3)->B(5)->D(6)->E(2), A(3)->C(4)->E(2)
    acts = [
        ScheduleActivity(activityId="A", wbsId="wbs-1", code="A", name="Act A", durationDays=3, calendarId="cal-continuous"),
        ScheduleActivity(activityId="B", wbsId="wbs-1", code="B", name="Act B", durationDays=5, calendarId="cal-continuous"),
        ScheduleActivity(activityId="C", wbsId="wbs-1", code="C", name="Act C", durationDays=4, calendarId="cal-continuous"),
        ScheduleActivity(activityId="D", wbsId="wbs-1", code="D", name="Act D", durationDays=6, calendarId="cal-continuous"),
        ScheduleActivity(activityId="E", wbsId="wbs-1", code="E", name="Act E", durationDays=2, calendarId="cal-continuous"),
    ]
    deps = [
        ActivityDependency(predecessorActivityId="A", successorActivityId="B"),
        ActivityDependency(predecessorActivityId="A", successorActivityId="C"),
        ActivityDependency(predecessorActivityId="B", successorActivityId="D"),
        ActivityDependency(predecessorActivityId="C", successorActivityId="E"),
        ActivityDependency(predecessorActivityId="D", successorActivityId="E"),
    ]
    res = calculate_cpm_schedule(_continuous_schedule(acts, deps))
    by_id = {a.activityId: a for a in res.activities}

    assert res.totalWorkingDurationDays == 16.0
    assert by_id["A"].earlyStartOffset == 0.0 and by_id["A"].earlyFinishOffset == 3.0
    assert by_id["B"].earlyStartOffset == 3.0 and by_id["B"].earlyFinishOffset == 8.0
    assert by_id["C"].earlyStartOffset == 3.0 and by_id["C"].earlyFinishOffset == 7.0
    assert by_id["D"].earlyStartOffset == 8.0 and by_id["D"].earlyFinishOffset == 14.0
    assert by_id["E"].earlyStartOffset == 14.0 and by_id["E"].earlyFinishOffset == 16.0

    assert by_id["A"].lateStartOffset == 0.0 and by_id["A"].lateFinishOffset == 3.0
    assert by_id["B"].lateStartOffset == 3.0 and by_id["B"].lateFinishOffset == 8.0
    assert by_id["C"].lateStartOffset == 10.0 and by_id["C"].lateFinishOffset == 14.0
    assert by_id["D"].lateStartOffset == 8.0 and by_id["D"].lateFinishOffset == 14.0
    assert by_id["E"].lateStartOffset == 14.0 and by_id["E"].lateFinishOffset == 16.0

    assert by_id["C"].totalFloatDays == 7.0
    assert by_id["C"].freeFloatDays == 7.0
    assert by_id["A"].totalFloatDays == 0.0
    assert res.criticalPaths == [["A", "B", "D", "E"]]
    assert res.criticalActivityIds == ["A", "B", "D", "E"]


def test_cpm_parallel_critical_paths_milestones_and_cycle_rejection() -> None:
    acts = [
        ScheduleActivity(activityId="M0", wbsId="wbs-1", code="M0", name="Start", activityType="milestone", durationDays=0, calendarId="cal-continuous"),
        ScheduleActivity(activityId="P1", wbsId="wbs-1", code="P1", name="Branch 1", durationDays=5, calendarId="cal-continuous"),
        ScheduleActivity(activityId="P2", wbsId="wbs-1", code="P2", name="Branch 2", durationDays=5, calendarId="cal-continuous"),
        ScheduleActivity(activityId="M1", wbsId="wbs-1", code="M1", name="Finish", activityType="milestone", durationDays=0, calendarId="cal-continuous"),
    ]
    deps = [
        ActivityDependency(predecessorActivityId="M0", successorActivityId="P1"),
        ActivityDependency(predecessorActivityId="M0", successorActivityId="P2"),
        ActivityDependency(predecessorActivityId="P1", successorActivityId="M1"),
        ActivityDependency(predecessorActivityId="P2", successorActivityId="M1"),
    ]
    res = calculate_cpm_schedule(_continuous_schedule(acts, deps))
    assert res.totalWorkingDurationDays == 5.0
    assert res.milestonesCount == 2
    assert len(res.criticalPaths) == 2
    assert ["M0", "P1", "M1"] in res.criticalPaths
    assert ["M0", "P2", "M1"] in res.criticalPaths

    # Cycle rejection returning exact path
    cyc_deps = deps + [ActivityDependency(predecessorActivityId="M1", successorActivityId="P1")]
    with pytest.raises(ScheduleGraphError) as exc:
        calculate_cpm_schedule(_continuous_schedule(acts, cyc_deps))
    assert exc.value.code == "DEPENDENCY_CYCLE_DETECTED"
    assert len(exc.value.cycle_path) >= 3


def test_generalized_precedence_ss_ff_sf_lags_leads_and_negative_float() -> None:
    # SS with lag +2, FF with lag +1, SF with lag +4, and lead (-1)
    acts = [
        ScheduleActivity(activityId="A", wbsId="wbs-1", code="A", name="Excavate", durationDays=6, calendarId="cal-continuous"),
        ScheduleActivity(activityId="B", wbsId="wbs-1", code="B", name="Shoring", durationDays=4, calendarId="cal-continuous"),
        ScheduleActivity(activityId="C", wbsId="wbs-1", code="C", name="Inspect", durationDays=3, calendarId="cal-continuous"),
        ScheduleActivity(activityId="D", wbsId="wbs-1", code="D", name="Backfill", durationDays=5, calendarId="cal-continuous"),
    ]
    deps = [
        ActivityDependency(predecessorActivityId="A", successorActivityId="B", relationshipType="SS", lagDays=2),   # ES_B >= 2
        ActivityDependency(predecessorActivityId="A", successorActivityId="C", relationshipType="FF", lagDays=1),   # EF_C >= 7 => ES_C >= 4
        ActivityDependency(predecessorActivityId="C", successorActivityId="D", relationshipType="FS", lagDays=-1),  # ES_D >= 7 - 1 = 6
    ]
    res = calculate_cpm_schedule(_continuous_schedule(acts, deps))
    by_id = {a.activityId: a for a in res.activities}
    assert by_id["B"].earlyStartOffset == 2.0 and by_id["B"].earlyFinishOffset == 6.0
    assert by_id["C"].earlyStartOffset == 4.0 and by_id["C"].earlyFinishOffset == 7.0
    assert by_id["D"].earlyStartOffset == 6.0 and by_id["D"].earlyFinishOffset == 11.0
    assert res.totalWorkingDurationDays == 11.0

    # SF test: Start-to-Finish (B must finish >= ES_A + 8 => ES_B >= 8 - 3 = 5)
    sf_acts = [
        ScheduleActivity(activityId="A", wbsId="wbs-1", code="A", name="Guard", durationDays=4, calendarId="cal-continuous"),
        ScheduleActivity(activityId="B", wbsId="wbs-1", code="B", name="Shift", durationDays=3, calendarId="cal-continuous"),
    ]
    sf_deps = [ActivityDependency(predecessorActivityId="A", successorActivityId="B", relationshipType="SF", lagDays=8)]
    sf_res = calculate_cpm_schedule(_continuous_schedule(sf_acts, sf_deps))
    assert sf_res.activities[1].earlyStartOffset == 5.0
    assert sf_res.activities[1].earlyFinishOffset == 8.0

    # Infeasible targetFinishDate -> deterministic negative float
    late_res = calculate_cpm_schedule(
        _continuous_schedule(acts, deps, start_date="2026-01-01", target_finish="2026-01-08")
    )
    assert late_res.negativeFloatCount > 0
    assert any(a.totalFloatDays < 0 for a in late_res.activities)

    # MSO constraint conflict detected cleanly
    mso_acts = [
        ScheduleActivity(activityId="X", wbsId="wbs-1", code="X", name="Pre", durationDays=5, calendarId="cal-continuous"),
        ScheduleActivity(
            activityId="Y",
            wbsId="wbs-1",
            code="Y",
            name="Fixed",
            durationDays=2,
            calendarId="cal-continuous",
            constraint=ActivityConstraint(constraintType="mso", constraintDate="2026-01-02"),
        ),
    ]
    mso_res = calculate_cpm_schedule(
        _continuous_schedule(mso_acts, [ActivityDependency(predecessorActivityId="X", successorActivityId="Y")])
    )
    assert mso_res.constraintConflictCount == 1


def test_calendars_weekends_holidays_and_mixed_calendars() -> None:
    cals = default_calendars()
    mon_fri = next(c for c in cals if c.calendarId == "cal-mon-fri")
    mon_fri.holidays.append(CalendarHoliday(date="2026-01-06", name="Site Shutdown Test"))
    assert is_working_day(mon_fri, date(2026, 1, 5)) is True   # Mon
    assert is_working_day(mon_fri, date(2026, 1, 6)) is False  # Holiday Tue
    assert is_working_day(mon_fri, date(2026, 1, 10)) is False # Sat
    assert working_duration_between(mon_fri, date(2026, 1, 5), date(2026, 1, 9)) == 4

    # Mixed calendars: A (Mon-Fri 5d starting Mon Jan 5 -> finishes Fri Jan 9) -> FS -> B (Mon-Sat 2d -> starts Sat Jan 10!)
    acts = [
        ScheduleActivity(activityId="A", wbsId="wbs-1", code="A", name="Office Design", durationDays=5, calendarId="cal-mon-fri"),
        ScheduleActivity(activityId="B", wbsId="wbs-1", code="B", name="Site Work", durationDays=2, calendarId="cal-mon-sat"),
    ]
    sched = PlanningSchedule(
        scheduleId="mixed",
        projectId=str(uuid4()),
        name="Mixed Cal",
        startDate="2026-01-05",
        calendarId="cal-mon-sat",
        calendars=cals,
        wbsNodes=[WBSNode(wbsId="wbs-1", code="1", name="WBS")],
        activities=acts,
        dependencies=[ActivityDependency(predecessorActivityId="A", successorActivityId="B")],
    )
    # Remove test holiday for clean 5d Mon-Fri
    mon_fri.holidays.clear()
    res = calculate_cpm_schedule(sched)
    by_id = {a.activityId: a for a in res.activities}
    assert by_id["A"].earlyStartDate == "2026-01-05"
    assert by_id["A"].earlyFinishDate == "2026-01-09"
    assert by_id["B"].earlyStartDate == "2026-01-10"  # Saturday is working in cal-mon-sat!
    assert by_id["B"].earlyFinishDate == "2026-01-12" # Skips Sunday Jan 11


def test_golden_evm_section_31_and_zero_denominators() -> None:
    # Section 31 Golden EVM: BAC=10,00,000, PV=4,00,000, EV=3,50,000, AC=4,20,000
    ev = compute_evm_metrics(
        bac_paise=1_000_000_00,
        pv_paise=400_000_00,
        ev_paise=350_000_00,
        ac_paise=420_000_00,
    )
    assert ev.cvInr == "-70000.00"
    assert ev.svInr == "-50000.00"
    assert abs((ev.cpi or 0.0) - 0.833333) < 1e-5
    assert ev.spi == 0.875
    assert ev.eacInr == "1200000.00"
    assert ev.etcInr == "780000.00"
    assert ev.vacInr == "-200000.00"

    # Zero actual cost / zero PV never return fake zero/inf
    z = compute_evm_metrics(bac_paise=500_000_00, pv_paise=0, ev_paise=0, ac_paise=0, has_actual_data=False)
    assert z.cpi is None and z.spi is None and z.eacInr is None


def test_end_to_end_bim_activity_gen_cost_allocation_cashflow_scurve_resource_and_4d() -> None:
    now = datetime.now(UTC)
    proj = ProjectModel(
        projectId=uuid4(),
        createdAt=now,
        updatedAt=now,
        metadata=ProjectMetadata(name="Phase4 BIM Planning Test"),
        levels=[{"id": "lvl-g", "name": "Ground Floor", "elevationM": 0.0, "floorToFloorHeightM": 3.0, "orderIndex": 0}],
        materials=default_materials(),
    )
    proj.elements.columns.append(
        ColumnElement(id="col-1", levelId="lvl-g", position=Point2D(x=0, y=0), widthM=0.3, depthM=0.3, heightM=3.0)
    )
    proj.elements.walls.extend([
        WallElement(id="w1", levelId="lvl-g", start=Point2D(x=0, y=0), end=Point2D(x=4, y=0), thicknessM=0.23, heightM=3.0),
        WallElement(id="w2", levelId="lvl-g", start=Point2D(x=4, y=0), end=Point2D(x=4, y=3), thicknessM=0.23, heightM=3.0),
        WallElement(id="w3", levelId="lvl-g", start=Point2D(x=4, y=3), end=Point2D(x=0, y=3), thicknessM=0.23, heightM=3.0),
        WallElement(id="w4", levelId="lvl-g", start=Point2D(x=0, y=3), end=Point2D(x=0, y=0), thicknessM=0.23, heightM=3.0),
    ])
    proj.elements.openings.append(
        OpeningElement(id="d1", type="door", levelId="lvl-g", hostWallId="w1", offsetAlongWallM=1.2, widthM=0.9, heightM=2.1, sillHeightM=0.0, swingDirection="left_in")
    )
    proj.elements.slabs.append(
        SlabElement(id="slb-1", levelId="lvl-g", polygon=[Point2D(x=0, y=0), Point2D(x=4, y=0), Point2D(x=4, y=3), Point2D(x=0, y=3)], thicknessM=0.15)
    )

    takeoff = calculate_quantities_and_boq(proj)
    est = calculate_cost_estimate(takeoff, demonstration_kolhapur_rates())

    preview = preview_generated_activities(proj, takeoff, est)
    assert len(preview.activities) >= 8
    assert any(a.activityId == "act-lvl-g-masonry" and "w1" in a.linkedElementIds for a in preview.activities)
    assert compute_duration_from_productivity(24.0, 2.0, 2.0) == 6.0

    sched = PlanningSchedule(
        scheduleId="s-bim",
        projectId=str(proj.projectId),
        sourceProjectRevision=proj.revision,
        sourceQuantityRunId=takeoff.runId,
        sourceEstimateVersionId=est.estimateId,
        name="Ground Floor Plan",
        startDate="2026-02-02",
        calendarId="cal-mon-sat",
        calendars=default_calendars(),
    )
    merge_generated_preview_into_schedule(sched, preview)
    # Merging twice must NOT duplicate activities or dependencies!
    act_count = len(sched.activities)
    merge_generated_preview_into_schedule(sched, preview)
    assert len(sched.activities) == act_count

    cpm = calculate_cpm_schedule(sched)
    assert cpm.totalWorkingDurationDays > 10.0

    # Cost allocation reconciliation & duplicate/over-budget guard
    est_tot, alloc_tot, unalloc = validate_and_reconcile_allocations(sched, est)
    assert alloc_tot > 0
    assert alloc_tot + unalloc == est_tot

    with pytest.raises(CostAllocationError):
        bad = sched.model_copy(deep=True)
        bad.costAllocations.append(
            allocate_boq_item(
                "s-bim",
                est.estimateId,
                "act-lvl-g-masonry",
                bad.costAllocations[0].boqItemId,
                "DUP",
                method="manual",
                manual_amount_inr="100.00",
            )
        )
        validate_and_reconcile_allocations(bad, est)

    # Cash flow & Payment terms toggle
    cf_unconf = calculate_cashflow_report(sched, cpm, estimate_total_paise=est.grandTotalPaise)
    assert cf_unconf.paymentTermsConfigured is False
    assert "Planned Expenditure Forecast" in cf_unconf.classificationLabel
    assert cf_unconf.periods[-1].cumulativeExpenditurePaise == alloc_tot

    sched.paymentTerms = PaymentTermsConfig(perspective="owner", configured=True, advancePct=10.0, billingIntervalDays=14, paymentLagDays=7, retentionPct=5.0)
    cf_conf = calculate_cashflow_report(sched, cpm, estimate_total_paise=est.grandTotalPaise)
    assert cf_conf.paymentTermsConfigured is True
    assert cf_conf.periods[-1].cumulativePaymentPaise == alloc_tot

    # S-Curve without actual data keeps EV/AC null (no fabrication!)
    sc_empty = generate_s_curve(sched, cpm)
    assert sc_empty.hasActualProgressData is False
    assert all(p.earnedValueInr is None and p.actualCostInr is None for p in sc_empty.points)

    # 4D simulation in Actual mode without progress returns no_actual_data
    sim_no_act = compute_simulation_frame(sched, cpm, query_date="2026-02-15", mode="actual")
    assert sim_no_act.hasActualProgress is False
    assert sim_no_act.elementStatuses["w1"].state == "no_actual_data"

    # Record progress & re-check 4D actual + S-Curve
    sched.progressRecords.append(
        ProgressRecord(
            activityId="act-lvl-g-masonry",
            statusDate="2026-02-12",
            actualStart="2026-02-10",
            physicalPercentComplete=60.0,
            actualCostInr="45000.00",
            actualCostPaise=4500000,
            status="in_progress",
        )
    )
    sc_act = generate_s_curve(sched, cpm)
    assert sc_act.hasActualProgressData is True
    assert any(p.earnedValueInr is not None for p in sc_act.points)

    # Resource over-allocation detection test
    sched.resources = [ResourceDefinition(resourceId="r1", name="Test Mason", maxUnitsPerDay=1.0)]
    sched.resourceAssignments = [
        ResourceAssignment(activityId="act-lvl-g-masonry", resourceId="r1", unitsPerDay=2.0)
    ]
    rep = analyze_resource_demand(sched, cpm)
    assert len(rep.overAllocationDates) > 0

    # What-if scenario test preserves original schedule immutably
    _, what_cpm, cmp_res = evaluate_what_if_scenario(sched, crew_multiplier=2.0)
    assert what_cpm.totalWorkingDurationDays <= cpm.totalWorkingDurationDays
    assert cmp_res.durationDeltaDays <= 0.0
    assert compare_schedules(cpm, what_cpm).baselineFinishDate == cpm.calculatedFinishDate


def test_golden_p4_two_storey_fixture() -> None:
    fx_path = Path(__file__).resolve().parents[1] / "data" / "samples" / "golden_p4_2storey_plan.json"
    raw = json.loads(fx_path.read_text(encoding="utf-8"))
    proj = ProjectModel.model_validate(raw["project"])
    sched = PlanningSchedule.model_validate(raw["schedule"])
    exp = raw["expected"]

    takeoff = calculate_quantities_and_boq(proj)
    est = calculate_cost_estimate(takeoff, demonstration_kolhapur_rates())
    cpm = calculate_cpm_schedule(sched)
    cf = calculate_cashflow_report(sched, cpm, estimate_total_paise=est.grandTotalPaise)
    ev = calculate_schedule_evm(sched, cpm, status_date=exp["evmStatusDate"], estimate_total_paise=est.grandTotalPaise)
    sim = compute_simulation_frame(sched, cpm, query_date=exp["simQueryDate"], mode="current")

    assert cpm.calculatedFinishDate == exp["calculatedFinishDate"]
    assert cpm.totalWorkingDurationDays == exp["totalWorkingDurationDays"]
    assert cpm.criticalPaths[0] == exp["criticalPath"]
    assert cf.allocatedBudgetPaise == exp["allocatedBudgetPaise"]
    assert cf.unallocatedBudgetPaise == exp["unallocatedBudgetPaise"]
    assert cf.allocatedBudgetPaise + cf.unallocatedBudgetPaise == est.grandTotalPaise
    assert ev.evInr == exp["evInr"]
    assert ev.acInr == exp["acInr"]
    assert sim.elementStatuses["w-g1"].state == exp["groundWallStateOn20260320"]
