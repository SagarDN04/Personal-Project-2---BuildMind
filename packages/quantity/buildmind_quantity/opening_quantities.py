"""Deterministic door, window, and opening quantity calculations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from buildmind_quantity.models import MeasurementConfig, QuantityItem


@dataclass
class OpeningLevelTakeoff:
    level_id: str
    door_count: int
    window_count: int
    generic_count: int
    door_area_sqm: float
    window_area_sqm: float
    items: list[QuantityItem]
    missing_specs: list[str]


def calculate_opening_quantities_for_level(
    openings: list[Any],
    materials_by_id: dict[str, Any],
    level_id: str,
    level_name: str,
    config: MeasurementConfig,
) -> OpeningLevelTakeoff:
    lvl_ops = [o for o in openings if o.levelId == level_id]
    if not lvl_ops:
        return OpeningLevelTakeoff(
            level_id=level_id,
            door_count=0,
            window_count=0,
            generic_count=0,
            door_area_sqm=0.0,
            window_area_sqm=0.0,
            items=[],
            missing_specs=[],
        )

    door_count = 0
    window_count = 0
    generic_count = 0
    door_area = 0.0
    window_area = 0.0
    missing_specs: list[str] = []

    groups: dict[tuple[str, float, float, float, str], dict[str, Any]] = {}
    for op in lvl_ops:
        area = float(op.widthM) * float(op.heightM)
        perim = 2.0 * (float(op.widthM) + float(op.heightM))
        if op.type == "door":
            door_count += 1
            door_area += area
        elif op.type == "window":
            window_count += 1
            window_area += area
        else:
            generic_count += 1

        key = (
            op.type,
            round(float(op.widthM), 3),
            round(float(op.heightM), 3),
            round(float(op.sillHeightM), 3),
            op.materialId,
        )
        grp = groups.setdefault(
            key,
            {
                "type": op.type,
                "widthM": float(op.widthM),
                "heightM": float(op.heightM),
                "sillM": float(op.sillHeightM),
                "materialId": op.materialId,
                "count": 0,
                "areaSqm": 0.0,
                "perimM": 0.0,
                "elementIds": [],
            },
        )
        grp["count"] += 1
        grp["areaSqm"] += area
        grp["perimM"] += perim
        grp["elementIds"].append(op.id)

    dec = config.quantityRoundingDecimals
    items: list[QuantityItem] = []

    if door_count > 0 or window_count > 0:
        missing_specs.append(
            f"{level_name}: Opening hardware (hinges, locks, handles) and shutter profile depths "
            "are not geometrically modelled and require schedule specification."
        )

    for idx, (_k, grp) in enumerate(sorted(groups.items()), start=1):
        mat = materials_by_id.get(grp["materialId"])
        mat_name = getattr(mat, "name", grp["materialId"])
        mat_cat = getattr(mat, "category", "timber")
        otype = grp["type"]
        prefix = "DOR" if otype == "door" else ("WIN" if otype == "window" else "OPN")

        items.append(
            QuantityItem(
                quantityId=f"q-{level_id}-{prefix.lower()}-cnt-{idx}",
                itemCode=f"{prefix}-{level_id.upper()}-{idx:02d}",
                description=(
                    f"{otype.title()} {grp['widthM']:.2f}m x {grp['heightM']:.2f}m "
                    f"({mat_name}, {level_name}) — Count"
                ),
                workCategory="doors_windows",
                materialCategory=mat_cat,
                quantity=float(grp["count"]),
                rawQuantity=float(grp["count"]),
                procurementQuantity=float(grp["count"]),
                wastagePct=0.0,
                unit="nos",
                classification="measured",
                calculationMethod="count(hosted_openings grouped by type, WxH, sill, material)",
                elementIds=grp["elementIds"],
                levelIds=[level_id],
                materialId=grp["materialId"],
                assumptions=[
                    "Frame perimeter measured = "
                    f"{round(grp['perimM'], dec):.2f} m total; hardware/ironmongery excluded."
                ],
                ruleId="MR-OPN-001",
            )
        )

        items.append(
            QuantityItem(
                quantityId=f"q-{level_id}-{prefix.lower()}-area-{idx}",
                itemCode=f"{prefix}A-{level_id.upper()}-{idx:02d}",
                description=(
                    f"{otype.title()} {grp['widthM']:.2f}m x {grp['heightM']:.2f}m "
                    f"({level_name}) — Opening Area"
                ),
                workCategory="doors_windows",
                materialCategory=mat_cat,
                quantity=round(grp["areaSqm"], dec),
                rawQuantity=grp["areaSqm"],
                procurementQuantity=round(grp["areaSqm"], dec),
                wastagePct=0.0,
                unit="m2",
                classification="measured",
                calculationMethod="sum(opening.widthM * opening.heightM)",
                elementIds=grp["elementIds"],
                levelIds=[level_id],
                materialId=grp["materialId"],
                assumptions=[
                    "Clear opening area; detailed shutter panel/glass thickness not derived."
                ],
                ruleId="MR-OPN-001",
            )
        )

    return OpeningLevelTakeoff(
        level_id=level_id,
        door_count=door_count,
        window_count=window_count,
        generic_count=generic_count,
        door_area_sqm=door_area,
        window_area_sqm=window_area,
        items=items,
        missing_specs=missing_specs,
    )
