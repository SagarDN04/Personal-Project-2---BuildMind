"""Deterministic rate matching & unit compatibility verification."""

from __future__ import annotations

from buildmind_costing.models import ConstructionRateRecord

_UNIT_ALIASES: dict[str, str] = {
    "m3": "m3",
    "cum": "m3",
    "m^3": "m3",
    "m2": "m2",
    "sqm": "m2",
    "m^2": "m2",
    "m": "m",
    "rmt": "m",
    "nos": "nos",
    "no": "nos",
    "unit": "nos",
    "kg": "kg",
    "l": "L",
    "ltr": "L",
    "liter": "L",
    "ls": "ls",
}


def normalize_unit(unit: str) -> str:
    return _UNIT_ALIASES.get(unit.strip().lower(), unit.strip())


def units_are_compatible(qty_unit: str, rate_unit: str) -> bool:
    """Strictly verify measurement unit compatibility (prevents m2 x m3 errors)."""
    return normalize_unit(qty_unit) == normalize_unit(rate_unit)


def match_rate_for_boq_line(
    *,
    boq_item_code: str,
    work_category: str,
    material_category: str,
    qty_unit: str,
    rates: list[ConstructionRateRecord],
    explicit_rate_overrides: dict[str, str] | None = None,
) -> tuple[ConstructionRateRecord | None, str]:
    """Match an explicit override or compatible rate record.

    Returns `(matched_rate, status)` where status in {'priced', 'unpriced', 'unit_mismatch'}.
    """
    active_rates = [r for r in rates if r.active]
    rate_by_id = {r.rateId: r for r in active_rates}
    rate_by_code = {r.itemCode: r for r in active_rates}

    if explicit_rate_overrides:
        override_id = explicit_rate_overrides.get(boq_item_code)
        if override_id:
            r = rate_by_id.get(override_id) or rate_by_code.get(override_id)
            if r is None:
                return None, "unpriced"
            if not units_are_compatible(qty_unit, r.unit):
                return r, "unit_mismatch"
            return r, "priced"

    # Priority 1: exact itemCode match
    if boq_item_code in rate_by_code:
        r = rate_by_code[boq_item_code]
        return (
            (r, "priced")
            if units_are_compatible(qty_unit, r.unit)
            else (r, "unit_mismatch")
        )

    # Priority 2: exact (workCategory + materialCategory + compatible unit)
    for r in active_rates:
        if (
            r.workCategory == work_category
            and r.materialCategory == material_category
            and units_are_compatible(qty_unit, r.unit)
        ):
            return r, "priced"

    # Priority 3: workCategory + compatible unit (skip raw brick/paint counts when composite applies)
    for r in active_rates:
        if r.workCategory == work_category and units_are_compatible(qty_unit, r.unit):
            return r, "priced"

    return None, "unpriced"
