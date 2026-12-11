"""BOQ cost allocation to schedule activities with Decimal & integer paise reconciliation."""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import Any

from buildmind_costing.decimal_utils import fmt_inr, round_inr, to_decimal, to_paise
from buildmind_scheduling.models import CostAllocationRecord, PlanningSchedule


class CostAllocationError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def validate_and_reconcile_allocations(
    schedule: PlanningSchedule,
    estimate: Any | None = None,
) -> tuple[int, int, int]:
    """
    Validate all `schedule.costAllocations` against `schedule.activities` & `estimate` BOQ lines.
    Returns (estimate_total_paise, allocated_paise, unallocated_paise).
    """
    act_by_id = {a.activityId: a for a in schedule.activities}
    seen_pairs: set[tuple[str, str]] = set()
    allocated_by_boq: dict[str, int] = defaultdict(int)
    allocated_qty_by_boq: dict[str, float] = defaultdict(float)

    total_allocated_paise = 0
    for alc in schedule.costAllocations:
        if alc.activityId not in act_by_id:
            raise CostAllocationError(
                "MISSING_ACTIVITY_FOR_ALLOCATION",
                f"Cost allocation references unknown activity '{alc.activityId}'.",
            )
        if act_by_id[alc.activityId].activityType == "summary":
            raise CostAllocationError(
                "SUMMARY_COST_ALLOCATION_FORBIDDEN",
                f"Cannot allocate cost directly to summary activity '{alc.activityId}' (prevents double counting).",
            )
        pair = (alc.activityId, alc.boqItemId)
        if pair in seen_pairs:
            raise CostAllocationError(
                "DUPLICATE_COST_ALLOCATION",
                f"Duplicate allocation for activity '{alc.activityId}' and BOQ item '{alc.boqItemId}'.",
            )
        seen_pairs.add(pair)
        allocated_by_boq[alc.boqItemId] += alc.allocatedAmountPaise
        if alc.allocatedQuantity is not None:
            allocated_qty_by_boq[alc.boqItemId] += float(alc.allocatedQuantity)
        total_allocated_paise += alc.allocatedAmountPaise

    if estimate is None:
        return (total_allocated_paise, total_allocated_paise, 0)

    # Item-level budget check against priced BOQ items
    boq_budget_paise: dict[str, int] = {}
    boq_qty: dict[str, float] = {}
    for ln in estimate.lineItems:
        if ln.lineAmountPaise > 0:
            boq_budget_paise[ln.boqLineId] = int(ln.lineAmountPaise)
        boq_qty[ln.boqLineId] = float(ln.billableQuantity)

    for bid, used_paise in allocated_by_boq.items():
        if bid in boq_budget_paise and used_paise > boq_budget_paise[bid] + 1:
            raise CostAllocationError(
                "ALLOCATION_EXCEEDS_BOQ_BUDGET",
                f"Allocated cost ({used_paise / 100:.2f} INR) exceeds BOQ item '{bid}' budget ({boq_budget_paise[bid] / 100:.2f} INR).",
            )
        if bid not in boq_budget_paise and any(
            x.boqLineId == bid and x.rateStatus == "unpriced" for x in estimate.lineItems
        ):
            raise CostAllocationError(
                "UNPRICED_BOQ_ALLOCATION",
                f"Cannot allocate monetary cost from unpriced BOQ item '{bid}'. Assign a verified rate first.",
            )

    for bid, used_qty in allocated_qty_by_boq.items():
        if bid in boq_qty and used_qty > boq_qty[bid] + 1e-4:
            raise CostAllocationError(
                "ALLOCATION_EXCEEDS_BOQ_QUANTITY",
                f"Allocated quantity ({used_qty}) exceeds BOQ billable quantity ({boq_qty[bid]}) for '{bid}'.",
            )

    est_total_paise = int(estimate.grandTotalPaise)
    if total_allocated_paise > est_total_paise:
        # Allowed only if estimate adjustments/taxes weren't included; keep strictly bounded against grand total
        raise CostAllocationError(
            "TOTAL_ALLOCATION_EXCEEDS_ESTIMATE",
            f"Total allocated cost ({total_allocated_paise / 100:.2f}) exceeds estimate total ({est_total_paise / 100:.2f}).",
        )
    unallocated_paise = max(0, est_total_paise - total_allocated_paise)
    return (est_total_paise, total_allocated_paise, unallocated_paise)


def allocate_boq_item(
    schedule_id: str,
    estimate_version_id: str,
    activity_id: str,
    boq_item_id: str,
    item_code: str,
    *,
    method: str = "percentage",
    percentage: float = 100.0,
    manual_amount_inr: str | float | None = None,
    boq_line_total_inr: str | None = None,
    allocated_quantity: float | None = None,
    assumptions: str = "",
) -> CostAllocationRecord:
    if method == "manual":
        if manual_amount_inr is None:
            raise CostAllocationError("MISSING_AMOUNT", "Manual allocation requires amount.")
        amt = round_inr(to_decimal(manual_amount_inr))
    else:
        if boq_line_total_inr is None:
            raise CostAllocationError(
                "UNPRICED_BOQ_ALLOCATION",
                f"BOQ item '{item_code}' has no priced total yet.",
            )
        amt = round_inr(
            to_decimal(boq_line_total_inr) * Decimal(str(percentage)) / Decimal("100")
        )
    paise = to_paise(amt)
    return CostAllocationRecord(
        scheduleId=schedule_id,
        estimateVersionId=estimate_version_id,
        activityId=activity_id,
        boqItemId=boq_item_id,
        itemCode=item_code,
        allocationMethod=method,  # type: ignore[arg-type]
        allocatedQuantity=allocated_quantity,
        allocationPercentage=percentage,
        allocatedAmountInr=fmt_inr(amt),
        allocatedAmountPaise=paise,
        assumptions=assumptions,
    )
