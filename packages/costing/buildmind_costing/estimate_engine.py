"""Deterministic Decimal financial estimate & adjustment engine."""

from __future__ import annotations

from decimal import Decimal

from buildmind_costing.decimal_utils import fmt_inr, round_inr, to_decimal, to_paise
from buildmind_costing.models import (
    CompletenessStatus,
    ConstructionRateRecord,
    CostAdjustmentsConfig,
    CostEstimateResult,
    EstimateCompleteness,
    EstimateLineCost,
    ScenarioComparisonResult,
)
from buildmind_costing.rate_matching import match_rate_for_boq_line
from buildmind_quantity.models import QuantityAndBOQResponse

SQFT_PER_SQM = Decimal("10.7639104167")


def calculate_cost_estimate(
    takeoff: QuantityAndBOQResponse,
    rates: list[ConstructionRateRecord],
    *,
    adjustments: CostAdjustmentsConfig | None = None,
    explicit_rate_overrides: dict[str, str] | None = None,
    rate_catalog_id: str = "cat-kolhapur-demo",
    rate_catalog_version: int = 1,
    estimate_version: int = 1,
) -> CostEstimateResult:
    """Compute a deterministic Decimal cost estimate from a Quantity/BOQ run and rate catalog."""
    adj = adjustments or CostAdjustmentsConfig()

    mat_total = Decimal("0.00")
    lab_total = Decimal("0.00")
    eqp_total = Decimal("0.00")
    comp_total = Decimal("0.00")
    trn_total = Decimal("0.00")
    alw_total = Decimal("0.00")

    overhead_eligible_base = Decimal("0.00")
    transport_eligible_base = Decimal("0.00")
    tax_exclusive_base_by_cat: dict[str, Decimal] = {}

    category_totals: dict[str, Decimal] = {}
    floor_totals: dict[str, Decimal] = {}
    material_totals: dict[str, Decimal] = {}

    selected_rate_ids: set[str] = set()
    line_costs: list[EstimateLineCost] = []

    priced_count = 0
    unpriced_count = 0
    mismatch_count = 0
    measured_count = 0
    allowance_count = 0

    for line in takeoff.boqLines:
        if line.classification in ("measured", "derived", "user_entered", "assumption"):
            measured_count += 1
        elif line.classification == "allowance":
            allowance_count += 1

        # Avoid double-counting derived unit counts (bricks/tiles/paint liters) when composite work
        # rates in m3/m2 already include materials (mark unit_supply items explicitly or only price
        # when user explicitly overrides them!)
        is_redundant_subcomponent = line.itemCode.startswith(
            ("BRK-", "BLK-", "TIL-", "PNT-LTR-")
        )
        overrides_to_use = explicit_rate_overrides
        if is_redundant_subcomponent and not (
            explicit_rate_overrides and line.itemCode in explicit_rate_overrides
        ):
            # Exclude auxiliary procurement counts from monetary subtotal when composite m3/m2 rates apply
            line_costs.append(
                EstimateLineCost(
                    boqLineId=line.boqLineId,
                    itemCode=line.itemCode,
                    description=line.description,
                    workCategory=line.workCategory,
                    materialCategory=line.materialCategory,
                    levelId=line.levelId,
                    levelName=line.levelName,
                    measuredQuantity=line.measuredQuantity,
                    billableQuantity=line.billableQuantity,
                    unit=line.unit,
                    rateStatus="unpriced",
                    classification=line.classification,
                    notes=[
                        "Excluded from subtotal by default to avoid double counting material supply "
                        "inside composite masonry/flooring/painting work rates (override rate to price separately)."
                    ],
                )
            )
            continue

        matched_rate, status = match_rate_for_boq_line(
            boq_item_code=line.itemCode,
            work_category=line.workCategory,
            material_category=line.materialCategory,
            qty_unit=line.unit,
            rates=rates,
            explicit_rate_overrides=overrides_to_use,
        )

        if status == "unit_mismatch" and matched_rate is not None:
            mismatch_count += 1
            line_costs.append(
                EstimateLineCost(
                    boqLineId=line.boqLineId,
                    itemCode=line.itemCode,
                    description=line.description,
                    workCategory=line.workCategory,
                    materialCategory=line.materialCategory,
                    levelId=line.levelId,
                    levelName=line.levelName,
                    measuredQuantity=line.measuredQuantity,
                    billableQuantity=line.billableQuantity,
                    unit=line.unit,
                    rateId=matched_rate.rateId,
                    rateItemCode=matched_rate.itemCode,
                    rateKind=matched_rate.rateKind,
                    rateSourceType=matched_rate.sourceType,
                    rateVerificationStatus=matched_rate.verificationStatus,
                    rateAmountInr=matched_rate.rateAmountInr,
                    rateStatus="unit_mismatch",
                    classification=line.classification,
                    notes=[
                        f"UNIT MISMATCH: Quantity is '{line.unit}' but rate '{matched_rate.itemCode}' "
                        f"is '{matched_rate.unit}'. Refusing multiplication."
                    ],
                )
            )
            continue

        if status != "priced" or matched_rate is None:
            unpriced_count += 1
            line_costs.append(
                EstimateLineCost(
                    boqLineId=line.boqLineId,
                    itemCode=line.itemCode,
                    description=line.description,
                    workCategory=line.workCategory,
                    materialCategory=line.materialCategory,
                    levelId=line.levelId,
                    levelName=line.levelName,
                    measuredQuantity=line.measuredQuantity,
                    billableQuantity=line.billableQuantity,
                    unit=line.unit,
                    rateStatus="unpriced",
                    classification=line.classification,
                    notes=["Missing compatible rate record — excluded from subtotal."],
                )
            )
            continue

        priced_count += 1
        selected_rate_ids.add(matched_rate.rateId)
        qty_dec = to_decimal(line.billableQuantity)
        rate_dec = to_decimal(matched_rate.rateAmountInr)
        raw_amount = qty_dec * rate_dec
        amt_rounded = round_inr(raw_amount)
        amt_paise = to_paise(raw_amount)

        if line.classification == "allowance":
            alw_total += amt_rounded
        elif matched_rate.rateKind == "composite" or (
            matched_rate.includesMaterial and matched_rate.includesLabour
        ):
            comp_total += amt_rounded
        elif matched_rate.rateKind == "material":
            mat_total += amt_rounded
        elif matched_rate.rateKind == "labour":
            lab_total += amt_rounded
        elif matched_rate.rateKind == "equipment":
            eqp_total += amt_rounded
        elif matched_rate.rateKind == "transport":
            trn_total += amt_rounded
        else:
            comp_total += amt_rounded

        if not matched_rate.includesOverhead:
            overhead_eligible_base += amt_rounded
        if not matched_rate.includesTransport:
            transport_eligible_base += amt_rounded
        if not matched_rate.includesTax and adj.tax.treatment == "exclusive":
            tax_exclusive_base_by_cat[line.workCategory] = (
                tax_exclusive_base_by_cat.get(line.workCategory, Decimal("0.00"))
                + amt_rounded
            )

        category_totals[line.workCategory] = (
            category_totals.get(line.workCategory, Decimal("0.00")) + amt_rounded
        )
        floor_totals[line.levelName] = (
            floor_totals.get(line.levelName, Decimal("0.00")) + amt_rounded
        )
        mat_key = line.materialId or line.materialCategory
        material_totals[mat_key] = (
            material_totals.get(mat_key, Decimal("0.00")) + amt_rounded
        )

        notes = list(matched_rate.applicableAssumptions)
        if matched_rate.rateKind == "composite":
            notes.append(
                "Composite rate includes material and labour; no split invented."
            )

        line_costs.append(
            EstimateLineCost(
                boqLineId=line.boqLineId,
                itemCode=line.itemCode,
                description=line.description,
                workCategory=line.workCategory,
                materialCategory=line.materialCategory,
                levelId=line.levelId,
                levelName=line.levelName,
                measuredQuantity=line.measuredQuantity,
                billableQuantity=line.billableQuantity,
                unit=line.unit,
                rateId=matched_rate.rateId,
                rateItemCode=matched_rate.itemCode,
                rateKind=matched_rate.rateKind,
                rateSourceType=matched_rate.sourceType,
                rateVerificationStatus=matched_rate.verificationStatus,
                rateAmountInr=matched_rate.rateAmountInr,
                lineAmountInr=fmt_inr(amt_rounded),
                lineAmountPaise=amt_paise,
                rateStatus="priced",
                classification=line.classification,
                notes=notes,
            )
        )

    known_subtotal = (
        mat_total + lab_total + eqp_total + comp_total + trn_total + alw_total
    )

    # Documented adjustment pipeline (never double-counting rate-included transport/overhead/tax)
    extra_transport = round_inr(
        transport_eligible_base * to_decimal(adj.transportationPct) / Decimal("100")
    )
    trn_total_final = trn_total + extra_transport
    base_with_transport = known_subtotal + extra_transport

    overhead_amt = round_inr(
        (overhead_eligible_base + extra_transport)
        * to_decimal(adj.overheadPct)
        / Decimal("100")
    )
    profit_amt = round_inr(
        (base_with_transport + overhead_amt)
        * to_decimal(adj.contractorProfitPct)
        / Decimal("100")
    )
    contingency_amt = round_inr(
        (base_with_transport + overhead_amt + profit_amt)
        * to_decimal(adj.contingencyPct)
        / Decimal("100")
    )
    escalation_amt = round_inr(
        base_with_transport * to_decimal(adj.escalationPct) / Decimal("100")
    )
    discount_amt = round_inr(max(Decimal("0.00"), to_decimal(adj.discountInr)))

    pre_tax_total = max(
        Decimal("0.00"),
        base_with_transport
        + overhead_amt
        + profit_amt
        + contingency_amt
        + escalation_amt
        - discount_amt,
    )

    tax_amt = Decimal("0.00")
    if adj.tax.treatment == "exclusive" and known_subtotal > Decimal("0.00"):
        # Apply configured category tax rates proportionally to pre-tax total where eligible
        eligible_fraction = (
            sum(tax_exclusive_base_by_cat.values(), Decimal("0.00")) / known_subtotal
        )
        for wcat, cat_base in tax_exclusive_base_by_cat.items():
            share = cat_base / max(
                Decimal("0.01"),
                sum(tax_exclusive_base_by_cat.values(), Decimal("0.00")),
            )
            tax_pct = to_decimal(
                adj.tax.categoryTaxRatesPct.get(wcat, adj.tax.defaultTaxRatePct)
            )
            tax_amt += round_inr(
                (pre_tax_total * eligible_fraction * share) * tax_pct / Decimal("100")
            )
    tax_amt = round_inr(tax_amt)

    grand_total = round_inr(pre_tax_total + tax_amt)
    grand_paise = to_paise(grand_total)

    # Explicit labelled area denominator (never silently switching!)
    if adj.areaDenominatorKind == "gross_floor_area":
        area_sqm = takeoff.summary.grossFloorAreaSqm
    elif adj.areaDenominatorKind == "slab_area":
        area_sqm = takeoff.summary.slabAreaSqm
    else:
        area_sqm = takeoff.summary.clearFloorAreaSqm

    area_sqft = float(to_decimal(area_sqm) * SQFT_PER_SQM)
    cost_per_sqm = (
        fmt_inr(grand_total / to_decimal(area_sqm)) if area_sqm > 1e-4 else None
    )
    cost_per_sqft = (
        fmt_inr(grand_total / to_decimal(area_sqft)) if area_sqft > 1e-4 else None
    )

    # Completeness status rules
    total_considered = priced_count + unpriced_count + mismatch_count
    unsupported_cnt = len(takeoff.unsupportedItems)
    missing_notes = list(takeoff.missingSpecifications)

    status: CompletenessStatus
    if total_considered == 0 or (
        priced_count == 0 and (unpriced_count > 0 or mismatch_count > 0)
    ):
        status = "missing_required_data"
    elif unpriced_count > 0 or mismatch_count > 0:
        status = "partially_priced"
    elif unsupported_cnt > 0 or allowance_count > 0:
        status = "requires_professional_review"
    else:
        status = "complete_for_modelled_scope"

    completeness = EstimateCompleteness(
        status=status,
        totalBoqLines=total_considered,
        pricedLines=priced_count,
        unpricedLines=unpriced_count,
        unitMismatchLines=mismatch_count,
        unsupportedQuantities=unsupported_cnt,
        measuredScopeCount=measured_count,
        allowanceScopeCount=allowance_count,
        missingScopeNotes=missing_notes,
    )

    return CostEstimateResult(
        projectId=takeoff.projectId,
        projectRevision=takeoff.projectRevision,
        estimateVersion=estimate_version,
        quantityRunId=takeoff.runId,
        rateCatalogId=rate_catalog_id,
        rateCatalogVersion=rate_catalog_version,
        scenario=adj.scenario,
        materialCostInr=fmt_inr(mat_total),
        labourCostInr=fmt_inr(lab_total),
        equipmentCostInr=fmt_inr(eqp_total),
        compositeWorkCostInr=fmt_inr(comp_total),
        transportCostInr=fmt_inr(trn_total_final),
        allowanceCostInr=fmt_inr(alw_total),
        knownSubtotalInr=fmt_inr(known_subtotal),
        overheadAmountInr=fmt_inr(overhead_amt),
        profitAmountInr=fmt_inr(profit_amt),
        contingencyAmountInr=fmt_inr(contingency_amt),
        escalationAmountInr=fmt_inr(escalation_amt),
        discountInr=fmt_inr(discount_amt),
        preTaxTotalInr=fmt_inr(pre_tax_total),
        taxAmountInr=fmt_inr(tax_amt),
        grandTotalInr=fmt_inr(grand_total),
        grandTotalPaise=grand_paise,
        areaDenominatorKind=adj.areaDenominatorKind,
        areaDenominatorSqm=round(area_sqm, 4),
        areaDenominatorSqft=round(area_sqft, 2),
        costPerSqmInr=cost_per_sqm,
        costPerSqftInr=cost_per_sqft,
        completeness=completeness,
        selectedRateIds=sorted(selected_rate_ids),
        lineItems=line_costs,
        categoryBreakdown={k: fmt_inr(v) for k, v in sorted(category_totals.items())},
        floorBreakdown={k: fmt_inr(v) for k, v in sorted(floor_totals.items())},
        materialBreakdown={k: fmt_inr(v) for k, v in sorted(material_totals.items())},
        assumptions=[
            f"Scenario: {adj.scenario} | Area denominator: {adj.areaDenominatorKind}",
            f"Overhead: {adj.overheadPct}% | Profit: {adj.contractorProfitPct}% | "
            f"Contingency: {adj.contingencyPct}% | Escalation: {adj.escalationPct}%",
            f"Tax treatment: {adj.tax.treatment} ({adj.tax.defaultTaxRatePct}% illustrative default)",
        ],
    )


def compare_estimates(
    baseline: CostEstimateResult,
    scenario: CostEstimateResult,
) -> ScenarioComparisonResult:
    """Compare two estimates deterministically using Decimal subtraction."""
    b_total = to_decimal(baseline.grandTotalInr)
    s_total = to_decimal(scenario.grandTotalInr)
    diff = round_inr(s_total - b_total)
    pct = float((diff / b_total) * Decimal("100")) if b_total > Decimal("0.00") else 0.0

    all_cats = set(baseline.categoryBreakdown.keys()) | set(
        scenario.categoryBreakdown.keys()
    )
    cat_diffs: dict[str, str] = {}
    for cat in sorted(all_cats):
        bv = to_decimal(baseline.categoryBreakdown.get(cat, "0.00"))
        sv = to_decimal(scenario.categoryBreakdown.get(cat, "0.00"))
        cat_diffs[cat] = fmt_inr(sv - bv)

    changed: list[str] = []
    if baseline.scenario != scenario.scenario:
        changed.append(
            f"Scenario changed from '{baseline.scenario}' to '{scenario.scenario}'."
        )
    if baseline.projectRevision != scenario.projectRevision:
        changed.append(
            f"Project revision changed from {baseline.projectRevision} to {scenario.projectRevision}."
        )
    if baseline.rateCatalogVersion != scenario.rateCatalogVersion:
        changed.append(
            f"Rate catalog version changed from {baseline.rateCatalogVersion} to {scenario.rateCatalogVersion}."
        )

    return ScenarioComparisonResult(
        baselineEstimate=baseline,
        scenarioEstimate=scenario,
        absoluteDiffInr=fmt_inr(diff),
        percentageDiff=round(pct, 2),
        changedAssumptions=changed or list(scenario.assumptions),
        affectedCategoryDiffsInr=cat_diffs,
    )
