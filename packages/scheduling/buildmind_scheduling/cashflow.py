"""Time-phased planned expenditure and contractual cash-flow forecasting."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Literal

from buildmind_costing.decimal_utils import fmt_inr
from buildmind_scheduling.calendars import (
    calendar_map,
    format_iso_date,
    is_working_day,
    parse_iso_date,
)
from buildmind_scheduling.models import (
    CPMCalculationResult,
    CashFlowPeriodPoint,
    CashFlowReport,
    PlanningSchedule,
)


def _distribute_paise(
    total_paise: int, n_slots: int, profile: str
) -> list[int]:
    """
    Deterministically distribute `total_paise` across `n_slots` working slots
    such that `sum(result) == total_paise` to the exact paisa.
    """
    if n_slots <= 0:
        return []
    if total_paise <= 0:
        return [0] * n_slots
    if profile == "milestone_end":
        out = [0] * n_slots
        out[-1] = total_paise
        return out

    if profile == "front_loaded":
        weights = [float(n_slots - i) for i in range(n_slots)]
    elif profile == "back_loaded":
        weights = [float(i + 1) for i in range(n_slots)]
    else:
        weights = [1.0] * n_slots

    w_sum = sum(weights)
    shares: list[int] = []
    allocated = 0
    for i in range(n_slots - 1):
        amt = int(Decimal(total_paise) * Decimal(str(weights[i])) / Decimal(str(w_sum)))
        shares.append(amt)
        allocated += amt
    shares.append(total_paise - allocated)  # Exact remainder reconciliation
    return shares


def compute_daily_planned_expenditure(
    schedule: PlanningSchedule, cpm: CPMCalculationResult
) -> dict[date, int]:
    """Map every active working calendar date -> planned expenditure in integer paise."""
    cals = calendar_map(schedule.calendars)
    act_def_by_id = {a.activityId: a for a in schedule.activities}
    daily_paise: dict[date, int] = defaultdict(int)

    for act_res in cpm.activities:
        if act_res.activityType == "summary" or act_res.allocatedCostPaise <= 0:
            continue
        act_def = act_def_by_id.get(act_res.activityId)
        cal = cals.get(act_res.calendarId) or cals[schedule.calendarId]
        d0 = parse_iso_date(act_res.earlyStartDate)
        d1 = parse_iso_date(act_res.earlyFinishDate)
        slots: list[date] = []
        cur = d0
        while cur <= d1:
            if is_working_day(cal, cur) or d0 == d1:
                slots.append(cur)
            cur += timedelta(days=1)
        if not slots:
            slots = [d0]
        profile = act_def.costProfile if act_def else "uniform"
        if act_res.activityType == "milestone":
            profile = "milestone_end"
        dist = _distribute_paise(act_res.allocatedCostPaise, len(slots), profile)
        for slot_d, p in zip(slots, dist, strict=True):
            daily_paise[slot_d] += p
    return dict(daily_paise)


def _period_key_and_label(d: date, granularity: str) -> tuple[str, str]:
    if granularity == "daily":
        k = format_iso_date(d)
        return (k, k)
    if granularity == "weekly":
        iso_y, iso_w, _ = d.isocalendar()
        k = f"{iso_y}-W{iso_w:02d}"
        return (k, k)
    k = f"{d.year}-{d.month:02d}"
    return (k, d.strftime("%b %Y"))


def calculate_cashflow_report(
    schedule: PlanningSchedule,
    cpm: CPMCalculationResult,
    *,
    estimate_total_paise: int | None = None,
    granularity: Literal["daily", "weekly", "monthly"] = "monthly",
) -> CashFlowReport:
    """
    Generate time-phased planned expenditure and optional contractual cash-flow schedule.
    Never claims contractual cash flow unless payment terms are explicitly configured.
    """
    daily_exp = compute_daily_planned_expenditure(schedule, cpm)
    allocated_paise = sum(
        r.allocatedCostPaise for r in cpm.activities if r.activityType != "summary"
    )
    est_tot = (
        estimate_total_paise if estimate_total_paise is not None else allocated_paise
    )
    unallocated_paise = max(0, est_tot - allocated_paise)

    start_d = parse_iso_date(cpm.projectStartDate)
    end_d = parse_iso_date(cpm.calculatedFinishDate)
    terms = schedule.paymentTerms

    # Payment cash outflows indexed by date when paymentTerms.configured is True
    daily_pay: dict[date, int] = defaultdict(int)
    if terms.configured and allocated_paise > 0:
        adv_paise = int(
            Decimal(allocated_paise) * Decimal(str(terms.advancePct)) / Decimal("100")
        )
        if adv_paise > 0:
            daily_pay[start_d] += adv_paise
        remaining_factor = (
            Decimal("1") - Decimal(str(terms.advancePct)) / Decimal("100")
        )
        retention_rate = Decimal(str(terms.retentionPct)) / Decimal("100")

        # Group expenditure into billing intervals of `billingIntervalDays`
        cur_cycle_start = start_d
        total_retained = 0
        paid_on_work = 0
        while cur_cycle_start <= end_d:
            cycle_end = min(
                end_d, cur_cycle_start + timedelta(days=terms.billingIntervalDays - 1)
            )
            cycle_exp = sum(
                amt
                for dt, amt in daily_exp.items()
                if cur_cycle_start <= dt <= cycle_end
            )
            if cycle_exp > 0:
                gross_bill = int(Decimal(cycle_exp) * remaining_factor)
                ret_amt = int(Decimal(gross_bill) * retention_rate)
                net_bill = gross_bill - ret_amt
                pay_date = cycle_end + timedelta(days=terms.paymentLagDays)
                daily_pay[pay_date] += net_bill
                total_retained += ret_amt
                paid_on_work += net_bill
            cur_cycle_start = cycle_end + timedelta(days=1)

        if terms.retentionReleaseAtEnd:
            # Reconcile exact total payments == allocated_paise including any integer truncation residual
            residual = allocated_paise - (adv_paise + paid_on_work)
            daily_pay[end_d + timedelta(days=terms.paymentLagDays)] += max(
                total_retained, residual
            )

    # Aggregate daily expenditure and daily payments into periods
    all_dates = set(daily_exp.keys()) | set(daily_pay.keys())
    if not all_dates:
        all_dates = {start_d}
    d_min, d_max = min(all_dates), max(all_dates)

    period_exp: dict[str, int] = defaultdict(int)
    period_pay: dict[str, int] = defaultdict(int)
    period_labels: dict[str, str] = {}

    cur = d_min
    while cur <= d_max:
        pk, plbl = _period_key_and_label(cur, granularity)
        period_labels[pk] = plbl
        period_exp[pk] += daily_exp.get(cur, 0)
        period_pay[pk] += daily_pay.get(cur, 0)
        cur += timedelta(days=1)

    periods: list[CashFlowPeriodPoint] = []
    cum_exp = 0
    cum_pay = 0
    peak_funding = 0
    for pk in sorted(period_labels.keys()):
        ex = period_exp[pk]
        py = period_pay[pk] if terms.configured else 0
        cum_exp += ex
        cum_pay += py
        net = cum_pay - cum_exp
        peak_funding = max(peak_funding, cum_exp, cum_pay)
        periods.append(
            CashFlowPeriodPoint(
                periodKey=pk,
                label=period_labels[pk],
                plannedExpenditureInr=fmt_inr(Decimal(ex) / Decimal("100")),
                plannedExpenditurePaise=ex,
                cumulativeExpenditureInr=fmt_inr(Decimal(cum_exp) / Decimal("100")),
                cumulativeExpenditurePaise=cum_exp,
                expectedPaymentInr=fmt_inr(Decimal(py) / Decimal("100")),
                expectedPaymentPaise=py,
                cumulativePaymentInr=fmt_inr(Decimal(cum_pay) / Decimal("100")),
                cumulativePaymentPaise=cum_pay,
                netCashInr=fmt_inr(Decimal(net) / Decimal("100")),
                netCashPaise=net,
            )
        )

    classification = (
        f"Contractual Cash-Flow Forecast ({terms.perspective.title()} Perspective)"
        if terms.configured
        else "Planned Expenditure Forecast (Contractual Payment Terms Not Configured)"
    )
    disclaimers = [
        "Planned expenditure equals allocated BOQ budget distributed over CPM working dates.",
        "Payment timing reflects configured payment assumptions ONLY, not verified bank drawdowns.",
    ]
    if not terms.configured:
        disclaimers.append(
            "Configure advance, billing interval, payment lag, and retention to enable payment forecasting."
        )

    return CashFlowReport(
        scheduleId=schedule.scheduleId,
        granularity=granularity,
        perspective=terms.perspective,
        paymentTermsConfigured=terms.configured,
        classificationLabel=classification,
        allocatedBudgetInr=fmt_inr(Decimal(allocated_paise) / Decimal("100")),
        allocatedBudgetPaise=allocated_paise,
        unallocatedBudgetInr=fmt_inr(Decimal(unallocated_paise) / Decimal("100")),
        unallocatedBudgetPaise=unallocated_paise,
        peakFundingRequirementInr=fmt_inr(Decimal(peak_funding) / Decimal("100")),
        peakFundingRequirementPaise=peak_funding,
        periods=periods,
        disclaimers=disclaimers,
    )
