"""Phase 4 performance benchmark across 20, 100, 500 & 1,000 activities + exports."""

from __future__ import annotations

import sys
import time
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parent.parent
for rel in ("apps/api", "packages/geometry", "packages/quantity", "packages/costing", "packages/exporters", "packages/scheduling"):
    p = str(ROOT / rel)
    if p not in sys.path:
        sys.path.insert(0, p)

from buildmind_exporters import export_schedule_pdf, export_schedule_xlsx  # noqa: E402
from buildmind_scheduling import (  # noqa: E402
    ActivityDependency,
    CostAllocationRecord,
    PlanningSchedule,
    ResourceAssignment,
    ResourceDefinition,
    ScheduleActivity,
    WBSNode,
    analyze_resource_demand,
    calculate_cashflow_report,
    calculate_cpm_schedule,
    calculate_schedule_evm,
    default_calendars,
    generate_s_curve,
)


def _synthetic_schedule(n_activities: int) -> PlanningSchedule:
    wbs = [WBSNode(wbsId="wbs-bench", code="1", name="Benchmark Package")]
    acts: list[ScheduleActivity] = []
    deps: list[ActivityDependency] = []
    allocs: list[CostAllocationRecord] = []
    res_asgs: list[ResourceAssignment] = []
    for i in range(n_activities):
        aid = f"a-{i:04d}"
        acts.append(
            ScheduleActivity(
                activityId=aid,
                wbsId="wbs-bench",
                code=f"A-{i:04d}",
                name=f"Task {i}",
                durationDays=float((i % 7) + 1),
                calendarId="cal-mon-sat",
            )
        )
        allocs.append(
            CostAllocationRecord(
                allocationId=f"alc-{i}",
                scheduleId="bench",
                estimateVersionId="est-bench",
                activityId=aid,
                boqItemId=f"boq-{i}",
                itemCode=f"ITM-{i}",
                allocatedAmountInr="10000.00",
                allocatedAmountPaise=1_000_000,
            )
        )
        res_asgs.append(ResourceAssignment(activityId=aid, resourceId="res-crew", unitsPerDay=1.0))
        if i > 0:
            deps.append(
                ActivityDependency(
                    predecessorActivityId=f"a-{i - 1:04d}" if i % 4 == 0 else f"a-{max(0, i - 2):04d}",
                    successorActivityId=aid,
                    relationshipType="FS",
                )
            )
    return PlanningSchedule(
        scheduleId="bench",
        projectId=str(uuid4()),
        name=f"Benchmark {n_activities} Acts",
        startDate="2026-01-05",
        calendarId="cal-mon-sat",
        calendars=default_calendars(),
        wbsNodes=wbs,
        activities=acts,
        dependencies=deps,
        resources=[ResourceDefinition(resourceId="res-crew", name="Bench Crew", maxUnitsPerDay=2.0)],
        resourceAssignments=res_asgs,
        costAllocations=allocs,
    )


def main() -> None:
    for n in (20, 100, 500, 1000):
        sched = _synthetic_schedule(n)

        t0 = time.perf_counter()
        cpm = calculate_cpm_schedule(sched)
        cpm_ms = (time.perf_counter() - t0) * 1000

        t1 = time.perf_counter()
        res_rep = analyze_resource_demand(sched, cpm)
        res_ms = (time.perf_counter() - t1) * 1000

        t2 = time.perf_counter()
        cf = calculate_cashflow_report(sched, cpm)
        cf_ms = (time.perf_counter() - t2) * 1000

        t3 = time.perf_counter()
        sc = generate_s_curve(sched, cpm)
        ev = calculate_schedule_evm(sched, cpm)
        sc_ms = (time.perf_counter() - t3) * 1000

        if n <= 100:
            t4 = time.perf_counter()
            export_schedule_xlsx("Bench", 1, sched, cpm, res_rep, cf, sc, ev)
            export_schedule_pdf("Bench", 1, sched, cpm, cf, ev, res_rep)
            exp_ms = f"{(time.perf_counter() - t4) * 1000:5.1f} ms"
        else:
            exp_ms = "skipped"

        print(
            f"n={n:4d} | cpm+cal={cpm_ms:6.2f} ms | res={res_ms:5.2f} ms | "
            f"cashflow={cf_ms:5.2f} ms | scurve+evm={sc_ms:5.2f} ms | exports={exp_ms}"
        )


if __name__ == "__main__":
    main()
