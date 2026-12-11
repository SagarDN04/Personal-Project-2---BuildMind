"""Deterministic S-Curve time-series generator (Planned vs Baseline vs EV vs AC)."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Literal

from buildmind_costing.decimal_utils import fmt_inr
from buildmind_scheduling.calendars import parse_iso_date
from buildmind_scheduling.cashflow import _period_key_and_label, compute_daily_planned_expenditure
from buildmind_scheduling.models import (
    CPMCalculationResult,
    PlanningSchedule,
    SCurvePoint,
    SCurveReport,
)


def generate_s_curve(
    schedule: PlanningSchedule,
    cpm: CPMCalculationResult,
    *,
    baseline_schedule: PlanningSchedule | None = None,
    baseline_cpm: CPMCalculationResult | None = None,
    granularity: Literal["daily", "weekly", "monthly"] = "monthly",
) -> SCurveReport:
    """
    Generate daily, weekly, or monthly cumulative S-Curves.
    Actual EV/AC/Physical values stay None where no progress records exist on or after a period.
    """
    daily_cur = compute_daily_planned_expenditure(schedule, cpm)
    daily_base: dict[date, int] = (
        compute_daily_planned_expenditure(baseline_schedule, baseline_cpm)
        if (baseline_schedule is not None and baseline_cpm is not None)
        else {}
    )

    has_actual = len(schedule.progressRecords) > 0
    has_baseline = len(daily_base) > 0 or baseline_cpm is not None

    # Index progress records by statusDate -> activityId -> ProgressRecord (no fabrication!)
    status_date_str = schedule.statusDate or cpm.projectStartDate
    if schedule.progressRecords:
        latest_pr_date = max(pr.statusDate[:10] for pr in schedule.progressRecords)
        if latest_pr_date > status_date_str:
            status_date_str = latest_pr_date

    # Group progress entries chronologically by date for cumulative actual curves
    ev_by_date: dict[date, int] = defaultdict(int)
    ac_by_date: dict[date, int] = defaultdict(int)
    act_budget = {r.activityId: r.allocatedCostPaise for r in cpm.activities if r.activityType != "summary"}
    total_budget = sum(act_budget.values())

    # Sort progress records by statusDate so snapshots track actual reported trajectory
    latest_by_act_at_dates: dict[date, dict[str, tuple[float, int]]] = defaultdict(dict)
    sorted_prs = sorted(schedule.progressRecords, key=lambda p: (p.statusDate[:10], p.recordedAt))
    running_act_state: dict[str, tuple[float, int]] = {}
    all_pr_dates: list[date] = []
    for pr in sorted_prs:
        dt = parse_iso_date(pr.statusDate)
        running_act_state[pr.activityId] = (
            float(pr.physicalPercentComplete),
            int(pr.actualCostPaise),
        )
        latest_by_act_at_dates[dt] = dict(running_act_state)
        all_pr_dates.append(dt)

    for dt, snap in latest_by_act_at_dates.items():
        ev_sum = 0
        ac_sum = 0
        for aid, (pct, ac_p) in snap.items():
            b_p = act_budget.get(aid, 0)
            ev_sum += int(Decimal(b_p) * Decimal(str(pct)) / Decimal("100"))
            ac_sum += ac_p
        ev_by_date[dt] = ev_sum
        ac_by_date[dt] = ac_sum

    all_dates = set(daily_cur.keys()) | set(daily_base.keys()) | set(all_pr_dates)
    if not all_dates:
        all_dates = {parse_iso_date(cpm.projectStartDate)}
    d_min, d_max = min(all_dates), max(all_dates)

    # Aggregate into ordered periods
    period_cur: dict[str, int] = defaultdict(int)
    period_base: dict[str, int] = defaultdict(int)
    period_labels: dict[str, str] = {}
    period_first_date: dict[str, date] = {}
    period_last_date: dict[str, date] = {}

    cur = d_min
    while cur <= d_max:
        pk, plbl = _period_key_and_label(cur, granularity)
        period_labels[pk] = plbl
        period_cur[pk] += daily_cur.get(cur, 0)
        period_base[pk] += daily_base.get(cur, 0)
        if pk not in period_first_date:
            period_first_date[pk] = cur
        period_last_date[pk] = cur
        cur += timedelta(days=1)

    # Physical average across active/leaf activities per reported date
    leaf_count = max(1, sum(1 for a in schedule.activities if a.activityType not in ("summary", "milestone")))

    points: list[SCurvePoint] = []
    cum_cur = 0
    cum_base = 0
    latest_pr_dt = max(all_pr_dates) if all_pr_dates else None

    for pk in sorted(period_labels.keys()):
        cum_cur += period_cur[pk]
        cum_base += period_base[pk]
        p_start_date = period_first_date[pk]
        p_end_date = period_last_date[pk]

        ev_str: str | None = None
        ac_str: str | None = None
        phys_pct: float | None = None
        cost_wt_pct: float | None = None

        if has_actual and latest_pr_dt is not None and p_start_date <= latest_pr_dt:
            # Find latest recorded snapshot <= p_end_date (do NOT fabricate future/missing points)
            elig_dates = [d for d in sorted(latest_by_act_at_dates.keys()) if d <= p_end_date]
            if elig_dates:
                snap_dt = elig_dates[-1]
                snap = latest_by_act_at_dates[snap_dt]
                ev_p = ev_by_date[snap_dt]
                ac_p = ac_by_date[snap_dt]
                ev_str = fmt_inr(Decimal(ev_p) / Decimal("100"))
                ac_str = fmt_inr(Decimal(ac_p) / Decimal("100"))
                phys_pct = round(
                    sum(v[0] for v in snap.values()) / leaf_count, 2
                )
                cost_wt_pct = (
                    round((ev_p / total_budget) * 100.0, 2)
                    if total_budget > 0
                    else 0.0
                )

        points.append(
            SCurvePoint(
                periodKey=pk,
                label=period_labels[pk],
                baselinePlannedInr=(
                    fmt_inr(Decimal(cum_base) / Decimal("100")) if has_baseline else None
                ),
                currentPlannedInr=fmt_inr(Decimal(cum_cur) / Decimal("100")),
                earnedValueInr=ev_str,
                actualCostInr=ac_str,
                physicalProgressPct=phys_pct,
                costWeightedProgressPct=cost_wt_pct,
            )
        )

    notes = [
        f"S-Curve status reference date: {status_date_str}.",
        "Cost-weighted progress reflects budgeted value of completed work, distinct from physical unit completion.",
    ]
    if not has_actual:
        notes.append(
            "No actual site progress recorded yet — Earned Value and Actual Cost series remain null (never fabricated)."
        )

    return SCurveReport(
        scheduleId=schedule.scheduleId,
        granularity=granularity,
        statusDate=status_date_str,
        hasActualProgressData=has_actual,
        hasBaselineData=has_baseline,
        points=points,
        notes=notes,
    )
