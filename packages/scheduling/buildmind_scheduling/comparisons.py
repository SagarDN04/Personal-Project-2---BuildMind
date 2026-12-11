"""Schedule version comparison and deterministic what-if scenario evaluation."""

from __future__ import annotations

from buildmind_scheduling.calendars import parse_iso_date
from buildmind_scheduling.cpm import calculate_cpm_schedule
from buildmind_scheduling.models import (
    ActivityComparisonDelta,
    CPMCalculationResult,
    PlanningSchedule,
    ScheduleComparisonResult,
)
from buildmind_scheduling.productivity import compute_duration_from_productivity


def compare_schedules(
    base_cpm: CPMCalculationResult,
    target_cpm: CPMCalculationResult,
    *,
    baseline_label: str = "Baseline v1",
    target_label: str = "Current Schedule",
    changed_assumptions: list[str] | None = None,
) -> ScheduleComparisonResult:
    """Compare baseline vs current/what-if CPM results without touching building geometry."""
    base_map = {a.activityId: a for a in base_cpm.activities if a.activityType != "summary"}
    targ_map = {a.activityId: a for a in target_cpm.activities if a.activityType != "summary"}

    all_ids = list(dict.fromkeys(list(base_map.keys()) + list(targ_map.keys())))
    deltas: list[ActivityComparisonDelta] = []
    for aid in all_ids:
        b = base_map.get(aid)
        t = targ_map.get(aid)
        if b is not None and t is None:
            deltas.append(
                ActivityComparisonDelta(
                    activityId=aid,
                    code=b.code,
                    name=b.name,
                    changeKind="removed",
                    durationDeltaDays=round(-b.durationDays, 3),
                    finishDateBaseline=b.earlyFinishDate,
                    finishDateCurrent=None,
                )
            )
        elif b is None and t is not None:
            deltas.append(
                ActivityComparisonDelta(
                    activityId=aid,
                    code=t.code,
                    name=t.name,
                    changeKind="added",
                    durationDeltaDays=round(t.durationDays, 3),
                    finishDateBaseline=None,
                    finishDateCurrent=t.earlyFinishDate,
                )
            )
        elif b is not None and t is not None:
            dur_d = round(t.durationDays - b.durationDays, 3)
            tf_d = round(t.totalFloatDays - b.totalFloatDays, 3)
            crit_chg = t.isCritical != b.isCritical
            modified = (
                abs(dur_d) > 1e-4
                or t.earlyFinishDate != b.earlyFinishDate
                or crit_chg
            )
            deltas.append(
                ActivityComparisonDelta(
                    activityId=aid,
                    code=t.code,
                    name=t.name,
                    changeKind="modified" if modified else "unchanged",
                    durationDeltaDays=dur_d,
                    finishDateBaseline=b.earlyFinishDate,
                    finishDateCurrent=t.earlyFinishDate,
                    totalFloatDeltaDays=tf_d,
                    criticalityChanged=crit_chg,
                )
            )

    b_fin = parse_iso_date(base_cpm.calculatedFinishDate)
    t_fin = parse_iso_date(target_cpm.calculatedFinishDate)
    cal_delta = (t_fin - b_fin).days

    return ScheduleComparisonResult(
        baselineLabel=baseline_label,
        targetLabel=target_label,
        baselineFinishDate=base_cpm.calculatedFinishDate,
        targetFinishDate=target_cpm.calculatedFinishDate,
        durationDeltaDays=round(
            target_cpm.totalWorkingDurationDays - base_cpm.totalWorkingDurationDays, 3
        ),
        finishCalendarDeltaDays=cal_delta,
        criticalPathChanged=base_cpm.criticalPaths != target_cpm.criticalPaths,
        changedAssumptions=changed_assumptions or [],
        activityDeltas=deltas,
    )


def evaluate_what_if_scenario(
    schedule: PlanningSchedule,
    *,
    new_start_date: str | None = None,
    calendar_id: str | None = None,
    crew_multiplier: float | None = None,
    delay_activity_id: str | None = None,
    delay_days: float = 0.0,
) -> tuple[PlanningSchedule, CPMCalculationResult, ScheduleComparisonResult]:
    """
    Evaluate deterministic what-if overrides on a candidate copy without mutating `schedule`.
    """
    base_cpm = calculate_cpm_schedule(schedule)
    cand = schedule.model_copy(deep=True)
    assumptions: list[str] = []

    if new_start_date:
        cand.startDate = new_start_date
        assumptions.append(f"Shifted project startDate -> {new_start_date}")
    if calendar_id:
        cand.calendarId = calendar_id
        for a in cand.activities:
            a.calendarId = calendar_id
        assumptions.append(f"Switched working calendar -> {calendar_id}")
    if crew_multiplier is not None and abs(crew_multiplier - 1.0) > 1e-6:
        for a in cand.activities:
            if (
                a.activityType == "task"
                and a.quantity is not None
                and a.productivityRate is not None
            ):
                new_crew = max(0.5, a.crewCount * crew_multiplier)
                a.crewCount = new_crew
                a.durationDays = compute_duration_from_productivity(
                    a.quantity, a.productivityRate, new_crew, min_days=1.0
                )
        assumptions.append(
            f"Scaled crew count by {crew_multiplier}x (linear productivity scaling assumption)"
        )
    if delay_activity_id and delay_days != 0.0:
        for a in cand.activities:
            if a.activityId == delay_activity_id and a.activityType == "task":
                a.durationDays = max(0.0, a.durationDays + delay_days)
                assumptions.append(f"Delayed '{a.code}' by {delay_days:+.1f} working days")

    cand_cpm = calculate_cpm_schedule(cand)
    cmp_res = compare_schedules(
        base_cpm,
        cand_cpm,
        baseline_label=f"Saved/Current Rev {schedule.revision}",
        target_label="What-If Preview (Non-Authoritative)",
        changed_assumptions=assumptions,
    )
    return (cand, cand_cpm, cmp_res)
