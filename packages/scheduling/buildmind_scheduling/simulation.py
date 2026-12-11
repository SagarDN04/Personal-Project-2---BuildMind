"""4D BIM timeline simulation state engine across Baseline, Current & Actual modes."""

from __future__ import annotations

from collections import defaultdict

from buildmind_scheduling.models import (
    CPMCalculationResult,
    ElementSimState,
    PlanningSchedule,
    ScheduledActivityResult,
    SimulationElementStatus,
    SimulationFrame,
    SimulationMode,
)


def compute_simulation_frame(
    schedule: PlanningSchedule,
    cpm: CPMCalculationResult,
    *,
    query_date: str | None = None,
    mode: SimulationMode = "current",
    model_element_ids: set[str] | None = None,
) -> SimulationFrame:
    """
    Derive deterministic 4D element states at `query_date` without mutating canonical BIM geometry.
    - Procurement & inspection activities never prematurely mark structural/wall geometry as built.
    - Actual mode relies strictly on recorded progress records, showing `no_actual_data` when absent.
    """
    qdate = (query_date or cpm.projectStartDate)[:10]
    act_def_map = {a.activityId: a for a in schedule.activities}
    latest_pr = {pr.activityId: pr for pr in schedule.progressRecords}
    has_actual = len(latest_pr) > 0

    element_candidates: dict[str, list[tuple[ScheduledActivityResult, ElementSimState, float]]] = (
        defaultdict(list)
    )
    active_acts: list[ScheduledActivityResult] = []
    non_geom_acts: list[ScheduledActivityResult] = []
    milestones: list[ScheduledActivityResult] = []

    completed_cnt = 0
    leaf_cnt = 0

    for res in cpm.activities:
        if res.activityType == "summary":
            continue
        if res.activityType == "milestone":
            milestones.append(res)
            if qdate >= res.earlyStartDate:
                active_acts.append(res)
            continue

        leaf_cnt += 1
        act_def = act_def_map.get(res.activityId)
        bim_role = act_def.bimRole if act_def else "primary_construction"
        linked_ids = act_def.linkedElementIds if act_def else []

        # Determine activity simulation state at qdate
        if mode == "actual":
            pr = latest_pr.get(res.activityId)
            if pr is None:
                state: ElementSimState = "no_actual_data"
                pct = 0.0
            elif pr.status == "completed" or pr.physicalPercentComplete >= 99.9:
                state = "completed"
                pct = 100.0
                completed_cnt += 1
            elif pr.status == "in_progress" or pr.physicalPercentComplete > 0:
                state = "delayed" if qdate > res.earlyFinishDate else "in_progress"
                pct = float(pr.physicalPercentComplete)
                active_acts.append(res)
            else:
                state = "delayed" if qdate > res.earlyFinishDate else "future"
                pct = 0.0
        else:
            if qdate < res.earlyStartDate:
                state = "future"
                pct = 0.0
            elif qdate <= res.earlyFinishDate:
                state = "in_progress"
                pct = 50.0
                active_acts.append(res)
            else:
                state = "completed"
                pct = 100.0
                completed_cnt += 1

        # Highlight delayed in current/baseline mode if recorded behind schedule
        if mode != "actual" and res.isDelayed and state != "completed":
            state = "delayed"

        if not linked_ids or bim_role in ("inspection", "procurement", "non_geometric"):
            if state in ("in_progress", "delayed") or not linked_ids:
                non_geom_acts.append(res)
            continue

        # Only primary_construction and finish activities drive physical element status
        for eid in linked_ids:
            if model_element_ids is not None and eid not in model_element_ids:
                continue
            element_candidates[eid].append((res, state, pct))

    element_statuses: dict[str, SimulationElementStatus] = {}
    for eid, entries in element_candidates.items():
        # Prioritize primary_construction status; aggregate active/delayed states cleanly
        entries_sorted = sorted(
            entries,
            key=lambda item: (
                0
                if (
                    act_def_map.get(item[0].activityId)
                    and act_def_map[item[0].activityId].bimRole == "primary_construction"
                )
                else 1,
                item[0].earlyStartDate,
            ),
        )
        states = [s for _, s, _ in entries_sorted]
        if "delayed" in states:
            chosen_state: ElementSimState = "delayed"
        elif "in_progress" in states:
            chosen_state = "in_progress"
        elif all(s == "completed" for s in states):
            chosen_state = "completed"
        elif any(s == "completed" for s in states):
            # Primary structure built, finish activity in future/progress -> stay completed or in_progress
            prim_state = entries_sorted[0][1]
            chosen_state = prim_state
        elif all(s == "no_actual_data" for s in states):
            chosen_state = "no_actual_data"
        else:
            chosen_state = "future"

        primary_res = entries_sorted[0][0]
        element_statuses[eid] = SimulationElementStatus(
            elementId=eid,
            state=chosen_state,
            activeActivityIds=[r.activityId for r, _, _ in entries_sorted],
            primaryActivityId=primary_res.activityId,
            percentComplete=entries_sorted[0][2],
            label=f"{primary_res.code}: {primary_res.name}",
        )

    overall_pct = (
        round((completed_cnt / leaf_cnt) * 100.0, 2) if leaf_cnt > 0 else 0.0
    )
    notice = ""
    if mode == "actual" and not has_actual:
        notice = "No actual progress records exist yet. Record site progress to animate Actual 4D status (not inferred from current date)."

    return SimulationFrame(
        scheduleId=schedule.scheduleId,
        mode=mode,
        queryDate=qdate,
        projectStartDate=cpm.projectStartDate,
        projectFinishDate=cpm.calculatedFinishDate,
        overallPercentComplete=overall_pct,
        hasActualProgress=has_actual,
        elementStatuses=element_statuses,
        activeActivities=active_acts,
        nonGeometricActivities=non_geom_acts,
        milestones=milestones,
        notice=notice,
    )
