"""Estimation scenarios (economy / standard / premium / custom) without mutating geometry."""

from __future__ import annotations

from buildmind_costing.decimal_utils import fmt_inr, round_inr, to_decimal, to_paise
from buildmind_costing.models import (
    ConstructionRateRecord,
    CostAdjustmentsConfig,
    ScenarioKind,
)


def scenario_adjustments(
    kind: ScenarioKind, base: CostAdjustmentsConfig | None = None
) -> CostAdjustmentsConfig:
    """Return non-geometric estimation parameters for the selected scenario."""
    cfg = base.model_copy(deep=True) if base else CostAdjustmentsConfig()
    cfg.scenario = kind
    if kind == "economy":
        cfg.overheadPct = 7.0
        cfg.contractorProfitPct = 8.0
        cfg.contingencyPct = 3.0
        cfg.escalationPct = 0.0
    elif kind == "standard":
        cfg.overheadPct = 10.0
        cfg.contractorProfitPct = 10.0
        cfg.contingencyPct = 5.0
        cfg.escalationPct = 0.0
    elif kind == "premium":
        cfg.overheadPct = 12.0
        cfg.contractorProfitPct = 12.0
        cfg.contingencyPct = 7.5
        cfg.escalationPct = 3.0
    return cfg


def apply_scenario_rate_profile(
    rates: list[ConstructionRateRecord],
    kind: ScenarioKind,
) -> list[ConstructionRateRecord]:
    """Produce non-destructive scenario-adjusted rate copies for material/finish grades.

    Never mutates underlying historical rate catalog records or building geometry.
    """
    if kind in ("standard", "custom"):
        return rates

    # Explicit documented grade factors only for Economy finishes vs Premium finishes
    finish_factor = to_decimal("0.85") if kind == "economy" else to_decimal("1.25")
    adjusted: list[ConstructionRateRecord] = []
    for r in rates:
        if r.workCategory in ("flooring", "painting", "doors_windows", "plastering"):
            new_amt = round_inr(to_decimal(r.rateAmountInr) * finish_factor)
            copy = r.model_copy(deep=True)
            copy.rateAmountInr = fmt_inr(new_amt)
            copy.ratePaise = to_paise(new_amt)
            copy.applicableAssumptions = [
                *copy.applicableAssumptions,
                f"Scenario '{kind}' finish specification factor {finish_factor} applied (model geometry unchanged).",
            ]
            adjusted.append(copy)
        else:
            adjusted.append(r)
    return adjusted
