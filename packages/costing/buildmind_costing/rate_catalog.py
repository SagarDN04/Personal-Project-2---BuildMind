"""Default physical material specifications & clearly labelled demonstration rate catalog."""

from __future__ import annotations

import csv
import io
from typing import Any

from buildmind_costing.decimal_utils import fmt_inr, to_decimal, to_paise
from buildmind_costing.models import (
    ConstructionRateRecord,
    MaterialSpecification,
)


def default_material_specifications() -> list[MaterialSpecification]:
    """Return physical material specifications distinct from rendering colors."""
    return [
        MaterialSpecification(
            specId="spec-clay-brick",
            materialId="mat-brick-masonry",
            name="Burnt Clay Brick Masonry (230 mm)",
            category="masonry",
            unit="m3",
            nominalDimensions="200x100x100 mm (with 10 mm mortar joint)",
            actualDimensions="190x90x90 mm modular brick",
            defaultWastagePct=5.0,
            sourceName="Demonstration Physical Specification",
        ),
        MaterialSpecification(
            specId="spec-aac-block",
            materialId="mat-aac-block",
            name="AAC Block Masonry (150 mm)",
            category="masonry",
            unit="m3",
            nominalDimensions="610x210x210 mm (with 10 mm joint)",
            actualDimensions="600x200x200 mm AAC block",
            defaultWastagePct=5.0,
            sourceName="Demonstration Physical Specification",
        ),
        MaterialSpecification(
            specId="spec-rcc-m25",
            materialId="mat-rcc-m25",
            name="Reinforced Cement Concrete M25",
            category="concrete",
            unit="m3",
            defaultWastagePct=2.0,
            sourceName="Demonstration Physical Specification (Structural sizing not certified)",
        ),
        MaterialSpecification(
            specId="spec-cement-plaster",
            materialId="mat-cement-plaster",
            name="Cement Plaster & Interior Paint Finish",
            category="finish",
            unit="m2",
            coverageRateDesc="Illustrative paint coverage 11.0 m2/L per coat",
            defaultWastagePct=3.0,
            sourceName="Demonstration Physical Specification",
        ),
        MaterialSpecification(
            specId="spec-timber-door",
            materialId="mat-timber-door",
            name="Flush / Seasoned Timber Door Unit",
            category="timber",
            unit="nos",
            defaultWastagePct=0.0,
            sourceName="Demonstration Physical Specification",
        ),
        MaterialSpecification(
            specId="spec-upvc-window",
            materialId="mat-upvc-window",
            name="uPVC / Aluminum Glazed Window",
            category="glazing",
            unit="m2",
            defaultWastagePct=0.0,
            sourceName="Demonstration Physical Specification",
        ),
        MaterialSpecification(
            specId="spec-ceramic-tile",
            materialId="mat-ceramic-tile",
            name="Vitrified / Ceramic Floor Tile (600x600 mm)",
            category="finish",
            unit="m2",
            actualDimensions="600x600 mm",
            defaultWastagePct=7.0,
            sourceName="Demonstration Physical Specification",
        ),
        MaterialSpecification(
            specId="spec-steel-allow",
            materialId="mat-structural-steel",
            name="Structural / Reinforcement Steel Allowance",
            category="metal",
            unit="kg",
            defaultWastagePct=2.0,
            sourceName="Demonstration Physical Specification (Allowance only)",
        ),
    ]


def demonstration_kolhapur_rates() -> list[ConstructionRateRecord]:
    """Clearly labelled DEMONSTRATION rates for testing & preview workflows ONLY.

    These are NOT official Kolhapur PWD SSR schedules or verified current contractor prices.
    """
    raw_items: list[dict[str, Any]] = [
        {
            "rateId": "rate-demo-brick-m3",
            "itemCode": "DEMO-MAS-BRK",
            "description": "[DEMO] Burnt Clay Brick Masonry Work (Incl. Mortar & Labour)",
            "workCategory": "masonry",
            "materialCategory": "masonry",
            "unit": "m3",
            "rateAmountInr": "6500.00",
            "rateKind": "composite",
            "includesMaterial": True,
            "includesLabour": True,
        },
        {
            "rateId": "rate-demo-brick-nos",
            "itemCode": "DEMO-BRK-NOS",
            "description": "[DEMO] Modular Burnt Clay Bricks (Material Supply Only)",
            "workCategory": "masonry",
            "materialCategory": "masonry",
            "unit": "nos",
            "rateAmountInr": "8.00",
            "rateKind": "material",
            "includesMaterial": True,
            "includesLabour": False,
        },
        {
            "rateId": "rate-demo-rcc-m3",
            "itemCode": "DEMO-CON-M25",
            "description": "[DEMO] M25 Cement Concrete Mixing & Pouring (Excl. Steel)",
            "workCategory": "concrete",
            "materialCategory": "concrete",
            "unit": "m3",
            "rateAmountInr": "6200.00",
            "rateKind": "composite",
            "includesMaterial": True,
            "includesLabour": True,
        },
        {
            "rateId": "rate-demo-stair-m3",
            "itemCode": "DEMO-STR-M25",
            "description": "[DEMO] Straight-Flight RCC Staircase Concrete Step Work",
            "workCategory": "staircase",
            "materialCategory": "concrete",
            "unit": "m3",
            "rateAmountInr": "7200.00",
            "rateKind": "composite",
            "includesMaterial": True,
            "includesLabour": True,
        },
        {
            "rateId": "rate-demo-plaster-m2",
            "itemCode": "DEMO-PLS-CM",
            "description": "[DEMO] Cement Plaster 12-15 mm Composite Rate",
            "workCategory": "plastering",
            "materialCategory": "finish",
            "unit": "m2",
            "rateAmountInr": "320.00",
            "rateKind": "composite",
            "includesMaterial": True,
            "includesLabour": True,
        },
        {
            "rateId": "rate-demo-paint-m2",
            "itemCode": "DEMO-PNT-M2",
            "description": "[DEMO] Two-Coat Interior/Exterior Emulsion Painting",
            "workCategory": "painting",
            "materialCategory": "finish",
            "unit": "m2",
            "rateAmountInr": "210.00",
            "rateKind": "composite",
            "includesMaterial": True,
            "includesLabour": True,
        },
        {
            "rateId": "rate-demo-floor-m2",
            "itemCode": "DEMO-FLR-TIL",
            "description": "[DEMO] Vitrified Tile Flooring Laying Composite Rate",
            "workCategory": "flooring",
            "materialCategory": "finish",
            "unit": "m2",
            "rateAmountInr": "1150.00",
            "rateKind": "composite",
            "includesMaterial": True,
            "includesLabour": True,
        },
        {
            "rateId": "rate-demo-skirting-m",
            "itemCode": "DEMO-SKT-M",
            "description": "[DEMO] Tile Skirting 100 mm Running Meter",
            "workCategory": "flooring",
            "materialCategory": "finish",
            "unit": "m",
            "rateAmountInr": "180.00",
            "rateKind": "composite",
            "includesMaterial": True,
            "includesLabour": True,
        },
        {
            "rateId": "rate-demo-door-nos",
            "itemCode": "DEMO-DOR-NOS",
            "description": "[DEMO] Flush Timber Door Unit Supply & Fixing",
            "workCategory": "doors_windows",
            "materialCategory": "timber",
            "unit": "nos",
            "rateAmountInr": "14500.00",
            "rateKind": "composite",
            "includesMaterial": True,
            "includesLabour": True,
        },
        {
            "rateId": "rate-demo-win-m2",
            "itemCode": "DEMO-WIN-M2",
            "description": "[DEMO] Glazed uPVC / Aluminum Window per Sqm",
            "workCategory": "doors_windows",
            "materialCategory": "glazing",
            "unit": "m2",
            "rateAmountInr": "4800.00",
            "rateKind": "composite",
            "includesMaterial": True,
            "includesLabour": True,
        },
        {
            "rateId": "rate-demo-steel-kg",
            "itemCode": "DEMO-STL-KG",
            "description": "[DEMO] Fe500D Reinforcement Steel Supply & Fabrication Allowance",
            "workCategory": "preliminary_steel",
            "materialCategory": "metal",
            "unit": "kg",
            "rateAmountInr": "82.00",
            "rateKind": "composite",
            "includesMaterial": True,
            "includesLabour": True,
        },
    ]

    records: list[ConstructionRateRecord] = []
    for item in raw_items:
        amt = to_decimal(item["rateAmountInr"])
        records.append(
            ConstructionRateRecord(
                rateId=item["rateId"],
                catalogId="cat-kolhapur-demo",
                catalogVersion=1,
                rateVersion=1,
                itemCode=item["itemCode"],
                description=item["description"],
                workCategory=item["workCategory"],
                materialCategory=item["materialCategory"],
                unit=item["unit"],
                rateAmountInr=fmt_inr(amt),
                ratePaise=to_paise(amt),
                city="Kolhapur",
                state="Maharashtra",
                country="India",
                rateKind=item["rateKind"],
                sourceType="demonstration",
                sourceName="BuildMind Demonstration Dataset (Unverified — For Software Testing Only)",
                sourceUrl=None,
                publicationDate="2026-12-10",
                effectiveDate="2026-12-10",
                retrievalDate="2026-12-10",
                verificationStatus="demonstration",
                includesMaterial=item["includesMaterial"],
                includesLabour=item["includesLabour"],
                includesEquipment=False,
                includesTransport=False,
                includesTax=False,
                includesOverhead=False,
                applicableAssumptions=[
                    "DEMONSTRATION ONLY: Replace with official Kolhapur CSR or vendor quote."
                ],
            )
        )
    return records


def parse_rate_csv_preview(csv_text: str) -> dict[str, Any]:
    """Validate uploaded CSV rate rows without silently discarding invalid rows."""
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    required_cols = {"itemCode", "description", "workCategory", "unit", "rateAmountInr"}
    if not reader.fieldnames or not required_cols.issubset(set(reader.fieldnames)):
        return {
            "validRows": [],
            "errors": [
                {
                    "row": 1,
                    "message": (
                        f"Missing required CSV headers: {sorted(required_cols)}. "
                        f"Got: {reader.fieldnames}"
                    ),
                }
            ],
        }

    valid_units = {"m3", "m2", "m", "nos", "kg", "L", "ls"}
    valid_rows: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []

    for row_idx, row in enumerate(reader, start=2):
        try:
            code = (row.get("itemCode") or "").strip()
            desc = (row.get("description") or "").strip()
            wcat = (row.get("workCategory") or "").strip()
            unit = (row.get("unit") or "").strip()
            amt_raw = (row.get("rateAmountInr") or "").strip()
            if not code or not desc or not wcat:
                raise ValueError(
                    "itemCode, description, and workCategory are required."
                )
            if unit not in valid_units:
                raise ValueError(
                    f"Unsupported unit '{unit}'. Allowed: {sorted(valid_units)}"
                )
            amt = to_decimal(amt_raw)
            if amt <= 0:
                raise ValueError("rateAmountInr must be greater than zero.")
            valid_rows.append(
                {
                    "itemCode": code,
                    "description": desc,
                    "workCategory": wcat,
                    "materialCategory": (row.get("materialCategory") or "other").strip()
                    or "other",
                    "unit": unit,
                    "rateAmountInr": fmt_inr(amt),
                    "rateKind": (row.get("rateKind") or "user_defined").strip()
                    or "user_defined",
                    "sourceType": "user_entered",
                    "sourceName": (row.get("sourceName") or "User CSV Import").strip(),
                    "verificationStatus": "user_verified",
                    "city": (row.get("city") or "Kolhapur").strip() or "Kolhapur",
                }
            )
        except Exception as exc:  # noqa: BLE001
            errors.append({"row": row_idx, "message": str(exc), "raw": row})

    return {"validRows": valid_rows, "errors": errors}
