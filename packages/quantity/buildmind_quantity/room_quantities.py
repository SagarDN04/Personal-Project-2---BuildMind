"""Deterministic flooring, room clear area, skirting, and tile quantities."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from buildmind_geometry import detect_rooms_for_level
from buildmind_quantity.models import MeasurementConfig, QuantityItem


@dataclass
class RoomFloorLevelTakeoff:
    level_id: str
    clear_area_sqm: float
    centerline_area_sqm: float
    gross_area_sqm: float
    clear_perimeter_m: float
    net_skirting_length_m: float
    skirting_area_sqm: float
    tile_count_raw: float
    items: list[QuantityItem]


def calculate_room_flooring_for_level(
    walls: list[Any],
    rooms: list[Any],
    openings: list[Any],
    slabs: list[Any],
    level_id: str,
    level_name: str,
    config: MeasurementConfig,
) -> RoomFloorLevelTakeoff:
    """Measure clear usable floor area, net skirting, and parametric tile counts."""
    det = detect_rooms_for_level(walls, rooms, level_id)
    lvl_openings = [o for o in openings if o.levelId == level_id and o.type == "door"]
    dec = config.quantityRoundingDecimals

    clear_area_sum = 0.0
    centerline_area_sum = 0.0
    clear_perim_sum = 0.0
    skirting_len_sum = 0.0
    room_ids: list[str] = []

    doors_by_wall: dict[str, list[Any]] = {}
    for d in lvl_openings:
        doors_by_wall.setdefault(d.hostWallId, []).append(d)

    for room in det.rooms:
        room_ids.append(room.id)
        clear_area_sum += room.clear_area_sqm
        centerline_area_sum += room.centerline_area_sqm
        clear_perim_sum += room.clear_perimeter_m

        door_deduct = 0.0
        if config.deductDoorsFromSkirting:
            for wid in room.wall_ids:
                for d in doors_by_wall.get(wid, []):
                    # Internal partition doors bound two rooms once each per room perimeter
                    door_deduct += float(d.widthM)
        net_skirt = max(0.0, room.clear_perimeter_m - door_deduct)
        skirting_len_sum += net_skirt

    # Fallback when slab exists without closed wall room boundary: report slab area separately
    # Clear flooring quantity only uses detected clear room area (never centerline area!).
    items: list[QuantityItem] = []
    skirting_area_sum = skirting_len_sum * config.skirtingHeightM
    tile_area = config.flooringTileWidthM * config.flooringTileLengthM
    tile_count_raw = (clear_area_sum / tile_area) if tile_area > 1e-6 else 0.0

    if clear_area_sum > 1e-6:
        wastage = config.flooringWastagePct
        proc_area = clear_area_sum * (1.0 + wastage / 100.0)
        items.append(
            QuantityItem(
                quantityId=f"q-{level_id}-floor-clear",
                itemCode=f"FLR-{level_id.upper()}-01",
                description=f"Clear Internal Floor Finish Area ({level_name})",
                workCategory="flooring",
                materialCategory="finish",
                quantity=round(clear_area_sum, dec),
                rawQuantity=clear_area_sum,
                procurementQuantity=round(proc_area, dec),
                wastagePct=wastage,
                unit="m2",
                classification="measured",
                calculationMethod="sum(room.clear_area_sqm) [excludes wall footprints]",
                elementIds=room_ids,
                levelIds=[level_id],
                materialId="mat-ceramic-tile",
                assumptions=[
                    f"Centerline-bounded area is {round(centerline_area_sum, dec):.2f} m2 (not used for flooring).",
                    f"Flooring wastage allowance: {wastage:.1f}%.",
                ],
                ruleId="MR-FLR-001",
            )
        )

        proc_tiles = tile_count_raw * (1.0 + wastage / 100.0)
        items.append(
            QuantityItem(
                quantityId=f"q-{level_id}-tile-cnt",
                itemCode=f"TIL-{level_id.upper()}-01",
                description=(
                    f"Preliminary Floor Tile Count ({config.flooringTileWidthM:.2f}m x "
                    f"{config.flooringTileLengthM:.2f}m, {level_name})"
                ),
                workCategory="flooring",
                materialCategory="finish",
                quantity=round(tile_count_raw, 2),
                rawQuantity=tile_count_raw,
                procurementQuantity=float(math.ceil(proc_tiles)),
                wastagePct=wastage,
                unit="nos",
                classification="assumption",
                calculationMethod=(
                    f"clear_floor_area / ({config.flooringTileWidthM} * {config.flooringTileLengthM})"
                ),
                elementIds=room_ids,
                levelIds=[level_id],
                materialId="mat-ceramic-tile",
                assumptions=[
                    f"Configurable tile size {config.flooringTileWidthM * 1000:.0f}x"
                    f"{config.flooringTileLengthM * 1000:.0f} mm + {wastage:.1f}% wastage."
                ],
                ruleId="MR-FLR-001",
            )
        )

        if config.skirtingHeightM > 0.0 and skirting_len_sum > 1e-6:
            proc_skirt = skirting_len_sum * (1.0 + wastage / 100.0)
            items.append(
                QuantityItem(
                    quantityId=f"q-{level_id}-skirting",
                    itemCode=f"SKT-{level_id.upper()}-01",
                    description=(
                        f"Preliminary Wall Skirting ({config.skirtingHeightM * 1000:.0f} mm height, "
                        f"{level_name})"
                    ),
                    workCategory="flooring",
                    materialCategory="finish",
                    quantity=round(skirting_len_sum, dec),
                    rawQuantity=skirting_len_sum,
                    procurementQuantity=round(proc_skirt, dec),
                    wastagePct=wastage,
                    unit="m",
                    classification="derived",
                    calculationMethod=(
                        "sum(room.clear_perimeter_m - host_door_widths)"
                        if config.deductDoorsFromSkirting
                        else "sum(room.clear_perimeter_m)"
                    ),
                    elementIds=room_ids,
                    levelIds=[level_id],
                    materialId="mat-ceramic-tile",
                    assumptions=[
                        f"Skirting height {config.skirtingHeightM * 1000:.0f} mm; "
                        f"door deductions enabled={config.deductDoorsFromSkirting}."
                    ],
                    ruleId="MR-FLR-001",
                )
            )
    elif any(s.levelId == level_id for s in slabs):
        # Slab modelled without closed rooms -> note clearly rather than silently substituting centerline
        pass

    return RoomFloorLevelTakeoff(
        level_id=level_id,
        clear_area_sqm=clear_area_sum,
        centerline_area_sqm=centerline_area_sum,
        gross_area_sqm=det.gross_area_sqm,
        clear_perimeter_m=clear_perim_sum,
        net_skirting_length_m=skirting_len_sum,
        skirting_area_sqm=skirting_area_sum,
        tile_count_raw=tile_count_raw,
        items=items,
    )
