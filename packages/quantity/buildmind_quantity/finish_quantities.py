"""Deterministic plastering and painting takeoff from wall faces & room ceilings."""

from __future__ import annotations

from dataclasses import dataclass

from buildmind_quantity.models import MeasurementConfig, QuantityItem


@dataclass
class FinishLevelTakeoff:
    level_id: str
    plaster_area_sqm: float
    ceiling_area_sqm: float
    paint_area_sqm: float
    paint_liters_raw: float
    items: list[QuantityItem]


def calculate_finishes_for_level(
    level_id: str,
    level_name: str,
    internal_wall_face_sqm: float,
    external_wall_face_sqm: float,
    clear_ceiling_area_sqm: float,
    wall_ids: list[str],
    config: MeasurementConfig,
) -> FinishLevelTakeoff:
    dec = config.quantityRoundingDecimals
    ceiling_area = (
        clear_ceiling_area_sqm if config.includeCeilingFinishWithRooms else 0.0
    )
    plaster_wall_area = internal_wall_face_sqm + external_wall_face_sqm
    total_plaster_area = plaster_wall_area + ceiling_area

    items: list[QuantityItem] = []

    if internal_wall_face_sqm > 1e-6:
        proc = internal_wall_face_sqm * (1.0 + config.plasterWastagePct / 100.0)
        items.append(
            QuantityItem(
                quantityId=f"q-{level_id}-plaster-int",
                itemCode=f"PLS-INT-{level_id.upper()}-01",
                description=f"Internal Wall Cement Plaster ({level_name})",
                workCategory="plastering",
                materialCategory="finish",
                quantity=round(internal_wall_face_sqm, dec),
                rawQuantity=internal_wall_face_sqm,
                procurementQuantity=round(proc, dec),
                wastagePct=config.plasterWastagePct,
                unit="m2",
                classification="measured",
                calculationMethod=(
                    "1 face * external_walls + 2 faces * internal_walls - openings"
                    if config.deductPlasterOpenings
                    else "1 face * external_walls + 2 faces * internal_walls"
                ),
                elementIds=wall_ids,
                levelIds=[level_id],
                materialId="mat-cement-plaster",
                assumptions=[
                    f"Min opening deduction threshold: {config.minOpeningDeductionSqm:.2f} m2.",
                    "Reveals/jambs not separately added unless configured.",
                ],
                ruleId="MR-PLS-001",
            )
        )

    if external_wall_face_sqm > 1e-6:
        proc = external_wall_face_sqm * (1.0 + config.plasterWastagePct / 100.0)
        items.append(
            QuantityItem(
                quantityId=f"q-{level_id}-plaster-ext",
                itemCode=f"PLS-EXT-{level_id.upper()}-01",
                description=f"External Wall Cement Plaster ({level_name})",
                workCategory="plastering",
                materialCategory="finish",
                quantity=round(external_wall_face_sqm, dec),
                rawQuantity=external_wall_face_sqm,
                procurementQuantity=round(proc, dec),
                wastagePct=config.plasterWastagePct,
                unit="m2",
                classification="measured",
                calculationMethod="1 exterior face * joined_effective_external_walls - openings",
                elementIds=wall_ids,
                levelIds=[level_id],
                materialId="mat-cement-plaster",
                assumptions=["External face only; decorative bands excluded."],
                ruleId="MR-PLS-001",
            )
        )

    if ceiling_area > 1e-6:
        proc = ceiling_area * (1.0 + config.plasterWastagePct / 100.0)
        items.append(
            QuantityItem(
                quantityId=f"q-{level_id}-plaster-ceil",
                itemCode=f"PLS-CLG-{level_id.upper()}-01",
                description=f"Ceiling Plaster / Putty Base ({level_name})",
                workCategory="plastering",
                materialCategory="finish",
                quantity=round(ceiling_area, dec),
                rawQuantity=ceiling_area,
                procurementQuantity=round(proc, dec),
                wastagePct=config.plasterWastagePct,
                unit="m2",
                classification="derived",
                calculationMethod="sum(detected_room.clear_area_sqm)",
                elementIds=[],
                levelIds=[level_id],
                materialId="mat-cement-plaster",
                assumptions=["Derived from clear internal room area."],
                ruleId="MR-PLS-001",
            )
        )

    paint_area = total_plaster_area
    paint_liters_raw = (
        (paint_area * config.paintCoats) / config.paintCoverageSqmPerLiter
        if config.paintCoverageSqmPerLiter > 0
        else 0.0
    )

    if paint_area > 1e-6:
        proc_area = paint_area * (1.0 + config.paintWastagePct / 100.0)
        items.append(
            QuantityItem(
                quantityId=f"q-{level_id}-paint-area",
                itemCode=f"PNT-AREA-{level_id.upper()}-01",
                description=f"Wall & Ceiling Painting ({config.paintCoats} coats, {level_name})",
                workCategory="painting",
                materialCategory="finish",
                quantity=round(paint_area, dec),
                rawQuantity=paint_area,
                procurementQuantity=round(proc_area, dec),
                wastagePct=config.paintWastagePct,
                unit="m2",
                classification="derived",
                calculationMethod="internal_wall_faces + external_wall_faces + ceiling_clear_area",
                elementIds=wall_ids,
                levelIds=[level_id],
                materialId="mat-cement-plaster",
                assumptions=[f"{config.paintCoats} coats assumed."],
                ruleId="MR-PNT-001",
            )
        )

        proc_liters = paint_liters_raw * (1.0 + config.paintWastagePct / 100.0)
        items.append(
            QuantityItem(
                quantityId=f"q-{level_id}-paint-liters",
                itemCode=f"PNT-LTR-{level_id.upper()}-01",
                description=f"Preliminary Paint Material Requirement ({level_name})",
                workCategory="painting",
                materialCategory="finish",
                quantity=round(paint_liters_raw, 2),
                rawQuantity=paint_liters_raw,
                procurementQuantity=round(proc_liters, 2),
                wastagePct=config.paintWastagePct,
                unit="L",
                classification="assumption",
                calculationMethod=(
                    f"(paint_area * {config.paintCoats}) / {config.paintCoverageSqmPerLiter}"
                ),
                elementIds=wall_ids,
                levelIds=[level_id],
                materialId="mat-cement-plaster",
                assumptions=[
                    f"Assumed coverage {config.paintCoverageSqmPerLiter:.1f} m2/L per coat "
                    "across user/manufacturer settings."
                ],
                ruleId="MR-PNT-001",
            )
        )

    return FinishLevelTakeoff(
        level_id=level_id,
        plaster_area_sqm=total_plaster_area,
        ceiling_area_sqm=ceiling_area,
        paint_area_sqm=paint_area,
        paint_liters_raw=paint_liters_raw,
        items=items,
    )
