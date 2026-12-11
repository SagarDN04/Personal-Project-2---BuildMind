"""Preliminary daily resource & crew demand and over-allocation detection."""

from __future__ import annotations

from collections import defaultdict
from datetime import timedelta

from buildmind_scheduling.calendars import (
    calendar_map,
    format_iso_date,
    is_working_day,
    parse_iso_date,
)
from buildmind_scheduling.models import (
    CPMCalculationResult,
    PlanningSchedule,
    ResourceDailyLoad,
    ResourceDemandReport,
    ResourceUtilizationSummary,
)


def analyze_resource_demand(
    schedule: PlanningSchedule, cpm: CPMCalculationResult
) -> ResourceDemandReport:
    """
    Aggregate crew/equipment demand per working day from CPM early dates.
    Explicitly reports over-allocation without claiming resource-constrained leveling.
    """
    cals = calendar_map(schedule.calendars)
    res_by_id = {r.resourceId: r for r in schedule.resources}
    act_res_by_id = {r.activityId: r for r in cpm.activities}

    # Build assignments from explicit ResourceAssignment list + fallback activity.assignedResourceIds
    act_assignments: dict[str, list[tuple[str, float]]] = defaultdict(list)
    seen_pair: set[tuple[str, str]] = set()
    for asg in schedule.resourceAssignments:
        act_assignments[asg.activityId].append((asg.resourceId, float(asg.unitsPerDay)))
        seen_pair.add((asg.activityId, asg.resourceId))
    for act in schedule.activities:
        for rid in act.assignedResourceIds:
            if (act.activityId, rid) not in seen_pair:
                act_assignments[act.activityId].append((rid, float(act.crewCount)))

    # Map (date_str, resourceId) -> demand units
    daily_demand: dict[tuple[str, str], float] = defaultdict(float)
    total_units_days: dict[str, float] = defaultdict(float)

    for aid, pairs in act_assignments.items():
        r_act = act_res_by_id.get(aid)
        if r_act is None or r_act.durationDays <= 1e-6:
            continue
        cal = cals.get(r_act.calendarId) or cals[schedule.calendarId]
        d_start = parse_iso_date(r_act.earlyStartDate)
        d_end = parse_iso_date(r_act.earlyFinishDate)
        cur = d_start
        while cur <= d_end:
            if is_working_day(cal, cur):
                d_str = format_iso_date(cur)
                for rid, units in pairs:
                    daily_demand[(d_str, rid)] += units
                    total_units_days[rid] += units
            cur += timedelta(days=1)

    daily_loads: list[ResourceDailyLoad] = []
    over_allocs: list[ResourceDailyLoad] = []
    peak_by_res: dict[str, float] = defaultdict(float)
    over_days_by_res: dict[str, int] = defaultdict(int)

    for (d_str, rid), dem in sorted(daily_demand.items()):
        rdef = res_by_id.get(rid)
        cap = float(rdef.maxUnitsPerDay) if rdef else 1.0
        rname = rdef.name if rdef else rid
        over = dem > cap + 1e-6
        row = ResourceDailyLoad(
            date=d_str,
            resourceId=rid,
            resourceName=rname,
            demandUnits=round(dem, 3),
            capacityUnits=round(cap, 3),
            overAllocated=over,
        )
        daily_loads.append(row)
        if over:
            over_allocs.append(row)
            over_days_by_res[rid] += 1
        if dem > peak_by_res[rid]:
            peak_by_res[rid] = dem

    summaries = [
        ResourceUtilizationSummary(
            resourceId=r.resourceId,
            name=r.name,
            kind=r.kind,
            maxUnitsPerDay=round(float(r.maxUnitsPerDay), 3),
            peakDemandUnits=round(peak_by_res.get(r.resourceId, 0.0), 3),
            overAllocatedDaysCount=over_days_by_res.get(r.resourceId, 0),
            totalAssignedUnitsDays=round(total_units_days.get(r.resourceId, 0.0), 3),
        )
        for r in schedule.resources
    ]

    return ResourceDemandReport(
        scheduleId=schedule.scheduleId,
        resourceLeveled=False,
        summaries=summaries,
        overAllocationDates=over_allocs,
        dailyLoads=daily_loads,
    )
