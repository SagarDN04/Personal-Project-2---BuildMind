"""Deterministic Critical Path Method (CPM) engine supporting FS/SS/FF/SF, lags, constraints & multi-calendars."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

from buildmind_scheduling.calendars import (
    calendar_map,
    format_iso_date,
    is_working_day,
    next_working_day,
    parse_iso_date,
    prev_working_day,
    working_day_date_at_offset,
    working_finish_display_date,
    working_offset_from_date,
)
from buildmind_scheduling.graph_validation import validate_dependency_graph
from buildmind_scheduling.models import (
    SCHEDULING_ENGINE_VERSION,
    ActivityDependency,
    CPMCalculationResult,
    ConstructionCalendar,
    PlanningSchedule,
    ScheduleActivity,
    ScheduledActivityResult,
    ScheduleIssue,
)

TOL = 1e-6


def _constraint_offsets(
    act: ScheduleActivity,
    cal: ConstructionCalendar,
    project_start: date,
) -> tuple[float | None, float | None, str | None]:
    """Return (min_ES_offset, max_LF_offset, invalid_msg)."""
    c = act.constraint
    if c.constraintType == "asap" or not c.constraintDate:
        return (None, None, None)
    try:
        cdate = parse_iso_date(c.constraintDate)
    except ValueError:
        return (None, None, f"Invalid constraintDate '{c.constraintDate}' on '{act.code}'.")

    if not is_working_day(cal, cdate):
        warn = (
            f"Constraint date {cdate.isoformat()} on '{act.code}' falls on a non-working day "
            f"in calendar '{cal.calendarId}'."
        )
    else:
        warn = None

    off = working_offset_from_date(cal, project_start, next_working_day(cal, cdate))
    dur = float(act.durationDays)
    if c.constraintType == "snet":
        return (off, None, warn)
    if c.constraintType == "fnlt":
        # Finish No Later Than cdate inclusive -> half-open finish <= off + (1 if dur>0 else 0)
        end_off = working_offset_from_date(cal, project_start, prev_working_day(cal, cdate))
        return (None, end_off + (1.0 if dur > TOL else 0.0), warn)
    if c.constraintType == "mso":
        return (off, off + dur, warn)
    if c.constraintType == "mfo":
        end_off = working_offset_from_date(cal, project_start, prev_working_day(cal, cdate))
        finish_bound = end_off + (1.0 if dur > TOL else 0.0)
        return (finish_bound - dur, finish_bound, warn)
    return (None, None, warn)


def _date_to_cal_offset(
    cal: ConstructionCalendar, project_start: date, target: date
) -> float:
    return working_offset_from_date(cal, project_start, target)


def _edge_forward_es(
    dep: ActivityDependency,
    u: ScheduleActivity,
    v: ScheduleActivity,
    es_u: float,
    ef_u: float,
    cal_u: ConstructionCalendar,
    cal_v: ConstructionCalendar,
    cal_proj: ConstructionCalendar,
    project_start: date,
    mixed_calendars: bool,
) -> float:
    lag = float(dep.lagDays)
    dur_v = float(v.durationDays)
    if not mixed_calendars or cal_u.calendarId == cal_v.calendarId:
        if dep.relationshipType == "FS":
            return ef_u + lag
        if dep.relationshipType == "SS":
            return es_u + lag
        if dep.relationshipType == "FF":
            return ef_u + lag - dur_v
        # SF
        return es_u + lag - dur_v

    # Mixed calendar date-bridge mapping (FS/SS/FF with non-negative lag validated earlier)
    if dep.relationshipType == "FS":
        u_fin_disp = working_finish_display_date(cal_u, project_start, es_u, ef_u)
        start_search = u_fin_disp + timedelta(days=1) if float(u.durationDays) > TOL else u_fin_disp
        v_start = next_working_day(cal_v, start_search)
        base_off = working_offset_from_date(cal_v, project_start, v_start)
        return base_off + lag
    if dep.relationshipType == "SS":
        u_start = working_day_date_at_offset(cal_u, project_start, es_u)
        v_start = next_working_day(cal_v, u_start)
        return working_offset_from_date(cal_v, project_start, v_start) + lag
    if dep.relationshipType == "FF":
        u_fin_disp = working_finish_display_date(cal_u, project_start, es_u, ef_u)
        v_fin = prev_working_day(cal_v, u_fin_disp)
        fin_off = working_offset_from_date(cal_v, project_start, v_fin) + (
            1.0 if dur_v > TOL else 0.0
        )
        return fin_off + lag - dur_v
    return es_u + lag - dur_v


def _edge_backward_lf(
    dep: ActivityDependency,
    u: ScheduleActivity,
    v: ScheduleActivity,
    ls_v: float,
    lf_v: float,
    cal_u: ConstructionCalendar,
    cal_v: ConstructionCalendar,
    project_start: date,
    mixed_calendars: bool,
) -> float:
    lag = float(dep.lagDays)
    dur_u = float(u.durationDays)
    if not mixed_calendars or cal_u.calendarId == cal_v.calendarId:
        if dep.relationshipType == "FS":
            return ls_v - lag
        if dep.relationshipType == "SS":
            return ls_v - lag + dur_u
        if dep.relationshipType == "FF":
            return lf_v - lag
        return lf_v - lag + dur_u

    if dep.relationshipType == "FS":
        v_ls_date = working_day_date_at_offset(cal_v, project_start, ls_v - lag)
        u_max_fin = prev_working_day(cal_u, v_ls_date - timedelta(days=1))
        return working_offset_from_date(cal_u, project_start, u_max_fin) + (
            1.0 if dur_u > TOL else 0.0
        )
    if dep.relationshipType == "SS":
        v_ls_date = working_day_date_at_offset(cal_v, project_start, ls_v - lag)
        u_ls = prev_working_day(cal_u, v_ls_date)
        return working_offset_from_date(cal_u, project_start, u_ls) + dur_u
    if dep.relationshipType == "FF":
        v_lf_disp = working_finish_display_date(cal_v, project_start, ls_v, lf_v)
        u_fin = prev_working_day(cal_u, v_lf_disp)
        return (
            working_offset_from_date(cal_u, project_start, u_fin)
            + (1.0 if dur_u > TOL else 0.0)
            - lag
        )
    return lf_v - lag + dur_u


def calculate_cpm_schedule(schedule: PlanningSchedule) -> CPMCalculationResult:
    """Execute deterministic forward/backward pass, float calculation & driving critical path analysis."""
    activities, deps, topo_order, issues = validate_dependency_graph(schedule)
    cals = calendar_map(schedule.calendars)
    proj_cal = cals.get(schedule.calendarId)
    if proj_cal is None:
        raise ValueError(f"Unknown project calendar '{schedule.calendarId}'.")

    project_start = parse_iso_date(schedule.startDate)
    act_by_id = {a.activityId: a for a in activities}
    leaf_ids = [aid for aid in topo_order]
    used_cal_ids = {
        (act_by_id[aid].calendarId or schedule.calendarId) for aid in leaf_ids
    }
    for cid in used_cal_ids:
        if cid not in cals:
            raise ValueError(f"Activity references unknown calendar '{cid}'.")
    mixed_calendars = len(used_cal_ids) > 1

    incoming: dict[str, list[ActivityDependency]] = defaultdict(list)
    outgoing: dict[str, list[ActivityDependency]] = defaultdict(list)
    for d in deps:
        incoming[d.successorActivityId].append(d)
        outgoing[d.predecessorActivityId].append(d)

    # Progress and allocated cost lookup
    latest_progress = {}
    for pr in schedule.progressRecords:
        latest_progress[pr.activityId] = pr

    cost_paise_by_act: dict[str, int] = defaultdict(int)
    for alloc in schedule.costAllocations:
        cost_paise_by_act[alloc.activityId] += alloc.allocatedAmountPaise

    # Forward Pass
    es: dict[str, float] = {}
    ef: dict[str, float] = {}
    driving_preds_fwd: dict[str, list[str]] = defaultdict(list)
    c_min_map: dict[str, float | None] = {}
    c_max_map: dict[str, float | None] = {}
    c_conflict: dict[str, str | None] = {}

    for aid in topo_order:
        act = act_by_id[aid]
        cal = cals[act.calendarId or schedule.calendarId]
        c_min, c_max, warn = _constraint_offsets(act, cal, project_start)
        c_min_map[aid] = c_min
        c_max_map[aid] = c_max
        c_conflict[aid] = warn
        if warn:
            issues.append(
                ScheduleIssue(
                    code="CONSTRAINT_CALENDAR_NOTE",
                    severity="warning",
                    message=warn,
                    activityIds=[aid],
                )
            )

        cand = 0.0
        if c_min is not None and c_min > cand:
            cand = c_min

        pred_vals: list[tuple[str, float]] = []
        for dep in incoming.get(aid, []):
            u = act_by_id[dep.predecessorActivityId]
            cal_u = cals[u.calendarId or schedule.calendarId]
            val = _edge_forward_es(
                dep,
                u,
                act,
                es[u.activityId],
                ef[u.activityId],
                cal_u,
                cal,
                proj_cal,
                project_start,
                mixed_calendars,
            )
            pred_vals.append((u.activityId, val))
            if val > cand:
                cand = val

        # Project start boundary clamp (no task starts before project start unless forced later)
        if cand < 0.0:
            cand = 0.0

        es[aid] = round(cand, 6)
        ef[aid] = round(es[aid] + float(act.durationDays), 6)

        for uid, val in pred_vals:
            if abs(val - es[aid]) <= TOL:
                driving_preds_fwd[aid].append(uid)

        if act.constraint.constraintType == "mso" and c_min is not None and es[aid] > c_min + TOL:
            msg = f"Must Start On constraint ({act.constraint.constraintDate}) violated by predecessors on '{act.code}'."
            c_conflict[aid] = msg
            issues.append(
                ScheduleIssue(
                    code="CONSTRAINT_CONFLICT",
                    severity="error",
                    message=msg,
                    activityIds=[aid],
                )
            )

    # Project completion across all leaves
    leaf_finish_dates: list[date] = []
    project_finish_offset = 0.0
    for aid in leaf_ids:
        act = act_by_id[aid]
        cal = cals[act.calendarId or schedule.calendarId]
        if not mixed_calendars:
            if ef[aid] > project_finish_offset:
                project_finish_offset = ef[aid]
        fin_d = working_finish_display_date(cal, project_start, es[aid], ef[aid])
        leaf_finish_dates.append(fin_d)
        if mixed_calendars:
            proj_fin_off = working_offset_from_date(proj_cal, project_start, fin_d) + (
                1.0 if float(act.durationDays) > TOL else 0.0
            )
            if proj_fin_off > project_finish_offset:
                project_finish_offset = proj_fin_off

    if leaf_ids:
        calc_finish_date = max(leaf_finish_dates)
    else:
        calc_finish_date = next_working_day(proj_cal, project_start)

    # Target deadline bound (can cause negative float if targetFinishDate < calc_finish_date)
    target_bound_by_cal: dict[str, float] = {}
    if schedule.targetFinishDate:
        t_date = parse_iso_date(schedule.targetFinishDate)
        for cid, cal in cals.items():
            target_bound_by_cal[cid] = working_offset_from_date(
                cal, project_start, prev_working_day(cal, t_date)
            ) + 1.0
    else:
        for cid, cal in cals.items():
            if not mixed_calendars:
                target_bound_by_cal[cid] = project_finish_offset
            else:
                target_bound_by_cal[cid] = working_offset_from_date(
                    cal, project_start, calc_finish_date
                ) + (1.0 if project_finish_offset > TOL else 0.0)

    # Backward Pass
    ls: dict[str, float] = {}
    lf: dict[str, float] = {}
    for aid in reversed(topo_order):
        act = act_by_id[aid]
        cal = cals[act.calendarId or schedule.calendarId]
        bound = target_bound_by_cal[cal.calendarId]

        c_max = c_max_map[aid]
        if c_max is not None and c_max < bound:
            bound = c_max

        for dep in outgoing.get(aid, []):
            v = act_by_id[dep.successorActivityId]
            cal_v = cals[v.calendarId or schedule.calendarId]
            val = _edge_backward_lf(
                dep,
                act,
                v,
                ls[v.activityId],
                lf[v.activityId],
                cal,
                cal_v,
                project_start,
                mixed_calendars,
            )
            if val < bound:
                bound = val

        lf[aid] = round(bound, 6)
        ls[aid] = round(lf[aid] - float(act.durationDays), 6)

    # Float + Free Float
    total_float: dict[str, float] = {}
    free_float: dict[str, float] = {}
    for aid in leaf_ids:
        tf = round(ls[aid] - es[aid], 6)
        if abs(tf) <= TOL:
            tf = 0.0
        total_float[aid] = tf

        outs = outgoing.get(aid, [])
        if not outs:
            # Terminal activity free float relative to project completion
            act = act_by_id[aid]
            cal = cals[act.calendarId or schedule.calendarId]
            term_bound = (
                project_finish_offset
                if not mixed_calendars
                else working_offset_from_date(cal, project_start, calc_finish_date)
                + (1.0 if project_finish_offset > TOL else 0.0)
            )
            ff = round(max(0.0, term_bound - ef[aid]), 6)
        else:
            slacks: list[float] = []
            act = act_by_id[aid]
            cal_u = cals[act.calendarId or schedule.calendarId]
            for dep in outs:
                v = act_by_id[dep.successorActivityId]
                cal_v = cals[v.calendarId or schedule.calendarId]
                if not mixed_calendars or cal_u.calendarId == cal_v.calendarId:
                    if dep.relationshipType == "FS":
                        slacks.append(es[v.activityId] - float(dep.lagDays) - ef[aid])
                    elif dep.relationshipType == "SS":
                        slacks.append(es[v.activityId] - float(dep.lagDays) - es[aid])
                    elif dep.relationshipType == "FF":
                        slacks.append(ef[v.activityId] - float(dep.lagDays) - ef[aid])
                    else:
                        slacks.append(ef[v.activityId] - float(dep.lagDays) - es[aid])
                else:
                    # Convert v's ES into u's calendar gap
                    req = _edge_forward_es(
                        dep, act, v, es[aid], ef[aid], cal_u, cal_v, proj_cal, project_start, True
                    )
                    slacks.append(max(0.0, es[v.activityId] - req))
            ff = round(max(0.0, min(slacks)), 6)
        if abs(ff) <= TOL:
            ff = 0.0
        free_float[aid] = ff

    # True Driving Critical Path verification (not merely zero-float marking!)
    min_tf = min((total_float[a] for a in leaf_ids), default=0.0)
    crit_threshold = min(0.0, min_tf) + TOL

    driving_edges: dict[str, list[str]] = defaultdict(list)  # v -> driving u list
    has_driving_out: set[str] = set()
    for d in deps:
        u_id, v_id = d.predecessorActivityId, d.successorActivityId
        if total_float[u_id] <= crit_threshold and total_float[v_id] <= crit_threshold:
            if abs(total_float[u_id] - total_float[v_id]) <= 1e-4 and u_id in driving_preds_fwd[v_id]:
                driving_edges[v_id].append(u_id)
                has_driving_out.add(u_id)

    terminal_crit = [
        aid
        for aid in leaf_ids
        if total_float[aid] <= crit_threshold
        and aid not in has_driving_out
        and (
            abs(ef[aid] - project_finish_offset) <= TOL
            or total_float[aid] < -TOL
        )
    ]
    if not terminal_crit and leaf_ids:
        terminal_crit = [
            aid for aid in leaf_ids if abs(ef[aid] - project_finish_offset) <= TOL
        ]

    critical_paths: list[list[str]] = []
    driving_crit_set: set[str] = set()

    def _trace(node: str, trail: list[str]) -> None:
        if len(critical_paths) >= 16:
            return
        preds = [p for p in driving_edges.get(node, []) if p not in trail]
        if not preds:
            path = list(reversed(trail))
            critical_paths.append(path)
            driving_crit_set.update(path)
            return
        for p in preds:
            _trace(p, trail + [p])

    for term in terminal_crit:
        _trace(term, [term])

    # Assemble ScheduledActivityResult list (leaves + rolled-up summaries)
    results_by_id: dict[str, ScheduledActivityResult] = {}
    status_date_str = schedule.statusDate or format_iso_date(project_start)
    delayed_count = 0
    neg_float_count = 0
    conflict_count = 0
    milestones_count = 0

    for aid in leaf_ids:
        act = act_by_id[aid]
        cal = cals[act.calendarId or schedule.calendarId]
        es_date = format_iso_date(working_day_date_at_offset(cal, project_start, es[aid]))
        ef_date = format_iso_date(
            working_finish_display_date(cal, project_start, es[aid], ef[aid])
        )
        ls_date = format_iso_date(working_day_date_at_offset(cal, project_start, ls[aid]))
        lf_date = format_iso_date(
            working_finish_display_date(cal, project_start, ls[aid], lf[aid])
        )

        tf = total_float[aid]
        neg_f = round(abs(tf), 4) if tf < -TOL else 0.0
        if neg_f > 0:
            neg_float_count += 1
        if c_conflict[aid] and "violated" in str(c_conflict[aid]).lower():
            conflict_count += 1
        if act.activityType == "milestone":
            milestones_count += 1

        pr = latest_progress.get(aid)
        p_status = pr.status if pr else "not_started"
        p_pct = pr.physicalPercentComplete if pr else 0.0
        is_delayed = False
        if p_status != "completed" and status_date_str > ef_date and (
            pr is not None or schedule.statusDate is not None
        ):
            is_delayed = True
            delayed_count += 1

        if aid in driving_crit_set:
            is_crit = True
        elif tf < -TOL:
            is_crit = True
        else:
            is_crit = False

        paise = cost_paise_by_act.get(aid, 0)
        results_by_id[aid] = ScheduledActivityResult(
            activityId=aid,
            wbsId=act.wbsId,
            code=act.code,
            name=act.name,
            activityType=act.activityType,
            calendarId=cal.calendarId,
            durationDays=float(act.durationDays),
            earlyStartOffset=es[aid],
            earlyFinishOffset=ef[aid],
            lateStartOffset=ls[aid],
            lateFinishOffset=lf[aid],
            earlyStartDate=es_date,
            earlyFinishDate=ef_date,
            lateStartDate=ls_date,
            lateFinishDate=lf_date,
            totalFloatDays=round(tf, 4),
            freeFloatDays=round(free_float[aid], 4),
            isCritical=is_crit,
            isDrivingCritical=aid in driving_crit_set,
            drivingPredecessorIds=list(driving_edges.get(aid, [])),
            constraintConflict=c_conflict[aid],
            negativeFloatDays=neg_f,
            allocatedCostInr=f"{paise / 100:.2f}",
            allocatedCostPaise=paise,
            progressStatus=p_status,
            physicalPercentComplete=p_pct,
            isDelayed=is_delayed,
        )

    # Include summary activities rolled up across same WBS leaf tasks
    ordered_results: list[ScheduledActivityResult] = []
    for act in activities:
        if act.activityType == "summary":
            children = [
                r for r in results_by_id.values() if r.wbsId == act.wbsId
            ]
            if children:
                min_es = min(r.earlyStartOffset for r in children)
                max_ef = max(r.earlyFinishOffset for r in children)
                min_es_d = min(r.earlyStartDate for r in children)
                max_ef_d = max(r.earlyFinishDate for r in children)
                tot_paise = sum(r.allocatedCostPaise for r in children)
                ordered_results.append(
                    ScheduledActivityResult(
                        activityId=act.activityId,
                        wbsId=act.wbsId,
                        code=act.code,
                        name=act.name,
                        activityType="summary",
                        calendarId=act.calendarId,
                        durationDays=round(max_ef - min_es, 4),
                        earlyStartOffset=min_es,
                        earlyFinishOffset=max_ef,
                        lateStartOffset=min_es,
                        lateFinishOffset=max_ef,
                        earlyStartDate=min_es_d,
                        earlyFinishDate=max_ef_d,
                        lateStartDate=min_es_d,
                        lateFinishDate=max_ef_d,
                        totalFloatDays=min(r.totalFloatDays for r in children),
                        freeFloatDays=0.0,
                        isCritical=any(r.isCritical for r in children),
                        isDrivingCritical=any(r.isDrivingCritical for r in children),
                        allocatedCostInr=f"{tot_paise / 100:.2f}",
                        allocatedCostPaise=tot_paise,
                    )
                )
        elif act.activityId in results_by_id:
            ordered_results.append(results_by_id[act.activityId])

    if neg_float_count > 0:
        issues.append(
            ScheduleIssue(
                code="TARGET_DATE_INFEASIBLE",
                severity="error",
                message=f"Target finish date ({schedule.targetFinishDate}) causes negative float on {neg_float_count} activities.",
                activityIds=[a for a in leaf_ids if total_float[a] < -TOL],
            )
        )

    elapsed_days = (
        (calc_finish_date - project_start).days + (1 if project_finish_offset > TOL else 0)
        if leaf_ids
        else 0
    )

    return CPMCalculationResult(
        scheduleId=schedule.scheduleId,
        scheduleRevision=schedule.revision,
        scheduleVersion=schedule.scheduleVersion,
        sourceProjectRevision=schedule.sourceProjectRevision,
        sourceQuantityRunId=schedule.sourceQuantityRunId,
        sourceEstimateVersionId=schedule.sourceEstimateVersionId,
        calendarVersion=proj_cal.calendarVersion,
        engineVersion=SCHEDULING_ENGINE_VERSION,
        projectStartDate=format_iso_date(next_working_day(proj_cal, project_start)),
        calculatedFinishDate=format_iso_date(calc_finish_date),
        totalWorkingDurationDays=round(project_finish_offset, 4),
        totalElapsedCalendarDays=max(0, elapsed_days),
        resourceLeveled=False,
        criticalActivityIds=[aid for aid in leaf_ids if aid in driving_crit_set],
        criticalPaths=critical_paths,
        milestonesCount=milestones_count,
        delayedCount=delayed_count,
        negativeFloatCount=neg_float_count,
        constraintConflictCount=conflict_count,
        issues=issues,
        activities=ordered_results,
        assumptions=list(schedule.assumptions)
        + [
            "CPM network calculated with zero resource-leveling; check Resource Demand report for crew over-allocation."
        ],
    )
