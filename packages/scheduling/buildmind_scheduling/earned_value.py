"""Earned Value Management (EVM) engine with Decimal/paise precision & safe denominators."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from buildmind_costing.decimal_utils import fmt_inr, round_inr
from buildmind_scheduling.calendars import parse_iso_date
from buildmind_scheduling.cashflow import compute_daily_planned_expenditure
from buildmind_scheduling.models import (
    CPMCalculationResult,
    EarnedValueReport,
    PlanningSchedule,
    ProgressRecord,
)


def compute_evm_metrics(
    *,
    bac_paise: int,
    pv_paise: int,
    ev_paise: int,
    ac_paise: int,
    schedule_id: str = "evm-calc",
    status_date: str = "2026-01-01",
    estimate_version_id: str | None = None,
    estimate_completeness: str = "complete_for_modelled_scope",
    allocated_budget_paise: int | None = None,
    unallocated_budget_paise: int = 0,
    has_actual_data: bool = True,
) -> EarnedValueReport:
    """
    Pure deterministic EVM core formulas in integer paise / Decimal:
      CV = EV - AC
      SV = EV - PV
      CPI = EV / AC   (None if AC == 0)
      SPI = EV / PV   (None if PV == 0)
      EAC = BAC / CPI (under explicit constant-CPI assumption; None if CPI is None or <= 0)
      ETC = EAC - AC
      VAC = BAC - EAC
    """
    bac = Decimal(bac_paise) / Decimal("100")
    pv = Decimal(pv_paise) / Decimal("100")
    ev = Decimal(ev_paise) / Decimal("100")
    ac = Decimal(ac_paise) / Decimal("100")

    cv = ev - ac
    sv = ev - pv

    cpi_dec = (ev / ac) if ac > Decimal("0") else None
    spi_dec = (ev / pv) if pv > Decimal("0") else None

    eac_dec: Decimal | None = None
    etc_dec: Decimal | None = None
    vac_dec: Decimal | None = None
    if cpi_dec is not None and cpi_dec > Decimal("0"):
        eac_dec = round_inr(bac / cpi_dec)
        etc_dec = round_inr(eac_dec - ac)
        vac_dec = round_inr(bac - eac_dec)

    status_note = (
        "EVM calculated from approved/current budget baseline and recorded actual progress."
        if has_actual_data
        else "No actual site progress/cost recorded yet — CPI/EAC marked unavailable instead of artificial zero/infinity."
    )

    return EarnedValueReport(
        scheduleId=schedule_id,
        statusDate=status_date,
        estimateVersionId=estimate_version_id,
        estimateCompleteness=estimate_completeness,
        allocatedBudgetPaise=(
            allocated_budget_paise if allocated_budget_paise is not None else bac_paise
        ),
        unallocatedBudgetPaise=unallocated_budget_paise,
        bacInr=fmt_inr(bac),
        pvInr=fmt_inr(pv),
        evInr=fmt_inr(ev),
        acInr=fmt_inr(ac),
        cvInr=fmt_inr(cv),
        svInr=fmt_inr(sv),
        cpi=float(round(cpi_dec, 6)) if cpi_dec is not None else None,
        spi=float(round(spi_dec, 6)) if spi_dec is not None else None,
        eacInr=fmt_inr(eac_dec) if eac_dec is not None else None,
        etcInr=fmt_inr(etc_dec) if etc_dec is not None else None,
        vacInr=fmt_inr(vac_dec) if vac_dec is not None else None,
        hasActualData=has_actual_data,
        statusNote=status_note,
        assumptions=[
            "Earned Value (EV) = sum(activity_budget * physical_percent_complete / 100).",
            "EAC = BAC / CPI strictly assumes current cost efficiency (CPI) continues unchanged.",
            "Zero denominators (AC=0 or PV=0) safely return null instead of artificial 0 or Infinity.",
        ],
    )


def calculate_schedule_evm(
    schedule: PlanningSchedule,
    cpm: CPMCalculationResult,
    *,
    status_date: str | None = None,
    estimate_total_paise: int | None = None,
    estimate_completeness: str = "unavailable",
) -> EarnedValueReport:
    """Compute schedule EVM at `status_date` using allocated budgets and latest progress records."""
    eff_status_date = status_date or schedule.statusDate
    if not eff_status_date and schedule.progressRecords:
        eff_status_date = max(pr.statusDate[:10] for pr in schedule.progressRecords)
    if not eff_status_date:
        eff_status_date = cpm.projectStartDate
    sd: date = parse_iso_date(eff_status_date)

    daily_planned = compute_daily_planned_expenditure(schedule, cpm)
    allocated_paise = sum(
        r.allocatedCostPaise for r in cpm.activities if r.activityType != "summary"
    )
    unallocated_paise = (
        max(0, estimate_total_paise - allocated_paise)
        if estimate_total_paise is not None
        else 0
    )

    pv_paise = sum(amt for dt, amt in daily_planned.items() if dt <= sd)

    # Latest progress record per activity on or before statusDate
    latest_pr: dict[str, ProgressRecord] = {}
    for pr in sorted(schedule.progressRecords, key=lambda p: (p.statusDate[:10], p.recordedAt)):
        if parse_iso_date(pr.statusDate) <= sd:
            latest_pr[pr.activityId] = pr

    ev_paise = 0
    ac_paise = 0
    act_budget = {
        r.activityId: r.allocatedCostPaise
        for r in cpm.activities
        if r.activityType != "summary"
    }
    for aid, pr in latest_pr.items():
        b_p = act_budget.get(aid, 0)
        ev_paise += int(
            Decimal(b_p) * Decimal(str(pr.physicalPercentComplete)) / Decimal("100")
        )
        ac_paise += int(pr.actualCostPaise)

    return compute_evm_metrics(
        bac_paise=allocated_paise,
        pv_paise=pv_paise,
        ev_paise=ev_paise,
        ac_paise=ac_paise,
        schedule_id=schedule.scheduleId,
        status_date=eff_status_date,
        estimate_version_id=schedule.sourceEstimateVersionId,
        estimate_completeness=estimate_completeness,
        allocated_budget_paise=allocated_paise,
        unallocated_budget_paise=unallocated_paise,
        has_actual_data=len(latest_pr) > 0,
    )
