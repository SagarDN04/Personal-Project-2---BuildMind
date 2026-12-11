"""Deterministic wall, masonry volume, and brick/block count takeoff."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from buildmind_geometry import compute_joined_wall_footprints
from buildmind_quantity.models import MeasurementConfig, QuantityItem


def _r(val: float, dec: int) -> float:
    return round(float(val), dec)


@dataclass
class WallLevelTakeoff:
    level_id: str
    level_name: str
    total_centerline_length_m: float
    total_effective_length_m: float
    footprint_area_sqm: float
    gross_face_area_sqm: float
    net_face_area_sqm: float
    opening_deduction_area_sqm: float
    gross_masonry_volume_cum: float
    net_masonry_volume_cum: float
    wall_face_internal_net_sqm: float
    wall_face_external_net_sqm: float
    brick_count_raw: float
    aac_block_count_raw: float
    items: list[QuantityItem]


def _is_aac_material(material: Any | None) -> bool:
    if not material:
        return False
    hint = str(getattr(material, "textureHint", "") or "").lower()
    name = str(getattr(material, "name", "") or "").lower()
    mid = str(getattr(material, "id", "") or "").lower()
    return "aac" in hint or "aac" in name or "aac" in mid or "block" in name


def _is_concrete_material(material: Any | None) -> bool:
    if not material:
        return False
    return str(getattr(material, "category", "") or "").lower() == "concrete"


def calculate_wall_quantities_for_level(
    walls: list[Any],
    openings: list[Any],
    materials_by_id: dict[str, Any],
    level_id: str,
    level_name: str,
    config: MeasurementConfig,
) -> WallLevelTakeoff:
    """Calculate wall lengths, face areas, footprint-joined volumes, and unit counts."""
    lvl_walls = [w for w in walls if w.levelId == level_id]
    if not lvl_walls:
        return WallLevelTakeoff(
            level_id=level_id,
            level_name=level_name,
            total_centerline_length_m=0.0,
            total_effective_length_m=0.0,
            footprint_area_sqm=0.0,
            gross_face_area_sqm=0.0,
            net_face_area_sqm=0.0,
            opening_deduction_area_sqm=0.0,
            gross_masonry_volume_cum=0.0,
            net_masonry_volume_cum=0.0,
            wall_face_internal_net_sqm=0.0,
            wall_face_external_net_sqm=0.0,
            brick_count_raw=0.0,
            aac_block_count_raw=0.0,
            items=[],
        )

    joined = compute_joined_wall_footprints(lvl_walls, level_id)
    openings_by_wall: dict[str, list[Any]] = {}
    for op in openings:
        openings_by_wall.setdefault(op.hostWallId, []).append(op)

    total_cl_len = 0.0
    total_eff_len = 0.0
    total_fp_area = 0.0
    total_gross_face = 0.0
    total_net_face = 0.0
    total_open_area = 0.0
    total_gross_vol = 0.0
    total_net_vol = 0.0
    total_int_net_face = 0.0
    total_ext_net_face = 0.0

    # Aggregate masonry volumes by materialId + thickness bucket
    grouped_masonry: dict[tuple[str, float], dict[str, Any]] = {}

    for wall in lvl_walls:
        cl_len = math.hypot(wall.end.x - wall.start.x, wall.end.y - wall.start.y)
        total_cl_len += cl_len

        jg = joined.get(wall.id)
        fp_area = (
            float(jg.polygon.area)
            if jg and not jg.polygon.is_empty
            else cl_len * wall.thicknessM
        )
        eff_len = fp_area / wall.thicknessM if wall.thicknessM > 1e-6 else cl_len

        gross_face = eff_len * wall.heightM
        gross_vol = fp_area * wall.heightM

        wall_ops = openings_by_wall.get(wall.id, [])
        open_area_sum = 0.0
        deductible_open_area_sum = 0.0
        for op in wall_ops:
            op_area = float(op.widthM) * float(op.heightM)
            # Clamp individual opening height inside wall height just in case
            open_area_sum += op_area
            if op_area >= config.minOpeningDeductionSqm - 1e-9:
                deductible_open_area_sum += op_area

        net_face = max(0.0, gross_face - open_area_sum)
        open_vol = open_area_sum * wall.thicknessM
        net_vol = max(0.0, gross_vol - open_vol)

        total_fp_area += fp_area
        total_eff_len += eff_len
        total_gross_face += gross_face
        total_net_face += net_face
        total_open_area += open_area_sum
        total_gross_vol += gross_vol
        total_net_vol += net_vol

        # Wall finish surfaces (one side external, one internal if external wall; both internal if partition)
        finish_face = max(
            0.0,
            gross_face
            - (deductible_open_area_sum if config.deductPlasterOpenings else 0.0),
        )
        if wall.isExternal:
            total_ext_net_face += finish_face
            total_int_net_face += finish_face
        else:
            total_int_net_face += 2.0 * finish_face

        mat = materials_by_id.get(wall.materialId)
        key = (wall.materialId, round(float(wall.thicknessM), 3))
        bucket = grouped_masonry.setdefault(
            key,
            {
                "material": mat,
                "materialId": wall.materialId,
                "thicknessM": float(wall.thicknessM),
                "netVolCum": 0.0,
                "grossVolCum": 0.0,
                "netFaceSqm": 0.0,
                "effLenM": 0.0,
                "elementIds": [],
            },
        )
        bucket["netVolCum"] += net_vol
        bucket["grossVolCum"] += gross_vol
        bucket["netFaceSqm"] += net_face
        bucket["effLenM"] += eff_len
        bucket["elementIds"].append(wall.id)

    dec = config.quantityRoundingDecimals
    items: list[QuantityItem] = []
    brick_total = 0.0
    aac_total = 0.0

    nom_brick_vol = (
        (config.clayBrickLengthM + config.mortarJointM)
        * (config.clayBrickWidthM + config.mortarJointM)
        * (config.clayBrickHeightM + config.mortarJointM)
    )
    bricks_per_cum = 1.0 / nom_brick_vol

    nom_aac_vol = (
        (config.aacBlockLengthM + config.mortarJointM)
        * (config.aacBlockWidthM + config.mortarJointM)
        * (config.aacBlockHeightM + config.mortarJointM)
    )
    aac_per_cum = 1.0 / nom_aac_vol

    for idx, (_key, grp) in enumerate(sorted(grouped_masonry.items()), start=1):
        mat = grp["material"]
        mat_name = getattr(mat, "name", grp["materialId"])
        net_vol = grp["netVolCum"]
        is_conc = _is_concrete_material(mat)
        is_aac = _is_aac_material(mat)
        work_cat = "concrete" if is_conc else "masonry"
        wastage = config.concreteWastagePct if is_conc else config.masonryWastagePct
        proc_vol = net_vol * (1.0 + wastage / 100.0)
        thick_mm = int(round(grp["thicknessM"] * 1000))

        items.append(
            QuantityItem(
                quantityId=f"q-{level_id}-wall-vol-{idx}",
                itemCode=f"MAS-{level_id.upper()}-{thick_mm}-{idx:02d}",
                description=(
                    f"{mat_name} Wall Masonry ({thick_mm} mm, {level_name}) — Net Volume"
                ),
                workCategory=work_cat,
                materialCategory=getattr(mat, "category", "masonry"),
                quantity=_r(net_vol, dec),
                rawQuantity=net_vol,
                procurementQuantity=_r(proc_vol, dec),
                wastagePct=wastage,
                unit="m3",
                classification="measured",
                calculationMethod=(
                    "sum(joined_wall_footprint_area * height) - sum(hosted_opening_area * thickness)"
                ),
                elementIds=grp["elementIds"],
                levelIds=[level_id],
                materialId=grp["materialId"],
                assumptions=[
                    "L/T-junction intersections trimmed by Shapely footprint ownership.",
                    f"Wastage allowance: {wastage:.1f}%.",
                ],
                ruleId="MR-MAS-001",
            )
        )

        if not is_conc:
            if is_aac:
                cnt_raw = net_vol * aac_per_cum
                aac_total += cnt_raw
                cnt_proc = cnt_raw * (1.0 + wastage / 100.0)
                items.append(
                    QuantityItem(
                        quantityId=f"q-{level_id}-aac-cnt-{idx}",
                        itemCode=f"BLK-{level_id.upper()}-{thick_mm}-{idx:02d}",
                        description=(
                            f"Preliminary AAC Block Count ({thick_mm} mm, {level_name})"
                        ),
                        workCategory="masonry",
                        materialCategory="masonry",
                        quantity=_r(cnt_raw, 2),
                        rawQuantity=cnt_raw,
                        procurementQuantity=float(math.ceil(cnt_proc)),
                        wastagePct=wastage,
                        unit="nos",
                        classification="assumption",
                        calculationMethod=(
                            f"net_vol / (({config.aacBlockLengthM}+{config.mortarJointM}) * "
                            f"({config.aacBlockWidthM}+{config.mortarJointM}) * "
                            f"({config.aacBlockHeightM}+{config.mortarJointM}))"
                        ),
                        elementIds=grp["elementIds"],
                        levelIds=[level_id],
                        materialId=grp["materialId"],
                        assumptions=[
                            f"AAC module {config.aacBlockLengthM}x{config.aacBlockWidthM}x"
                            f"{config.aacBlockHeightM} m + {config.mortarJointM * 1000:.0f} mm joint.",
                            "Preliminary estimate requiring site mortar/waste verification.",
                        ],
                        ruleId="MR-MAS-002",
                    )
                )
            else:
                cnt_raw = net_vol * bricks_per_cum
                brick_total += cnt_raw
                cnt_proc = cnt_raw * (1.0 + wastage / 100.0)
                items.append(
                    QuantityItem(
                        quantityId=f"q-{level_id}-brk-cnt-{idx}",
                        itemCode=f"BRK-{level_id.upper()}-{thick_mm}-{idx:02d}",
                        description=(
                            f"Preliminary Clay Brick Count ({thick_mm} mm, {level_name})"
                        ),
                        workCategory="masonry",
                        materialCategory="masonry",
                        quantity=_r(cnt_raw, 2),
                        rawQuantity=cnt_raw,
                        procurementQuantity=float(math.ceil(cnt_proc)),
                        wastagePct=wastage,
                        unit="nos",
                        classification="assumption",
                        calculationMethod=(
                            f"net_vol / (({config.clayBrickLengthM}+{config.mortarJointM}) * "
                            f"({config.clayBrickWidthM}+{config.mortarJointM}) * "
                            f"({config.clayBrickHeightM}+{config.mortarJointM}))"
                        ),
                        elementIds=grp["elementIds"],
                        levelIds=[level_id],
                        materialId=grp["materialId"],
                        assumptions=[
                            f"Brick module {config.clayBrickLengthM}x{config.clayBrickWidthM}x"
                            f"{config.clayBrickHeightM} m + {config.mortarJointM * 1000:.0f} mm mortar joint.",
                            f"Computed {bricks_per_cum:.2f} bricks/m³ (configurable).",
                        ],
                        ruleId="MR-MAS-002",
                    )
                )

    return WallLevelTakeoff(
        level_id=level_id,
        level_name=level_name,
        total_centerline_length_m=total_cl_len,
        total_effective_length_m=total_eff_len,
        footprint_area_sqm=total_fp_area,
        gross_face_area_sqm=total_gross_face,
        net_face_area_sqm=total_net_face,
        opening_deduction_area_sqm=total_open_area,
        gross_masonry_volume_cum=total_gross_vol,
        net_masonry_volume_cum=total_net_vol,
        wall_face_internal_net_sqm=total_int_net_face,
        wall_face_external_net_sqm=total_ext_net_face,
        brick_count_raw=brick_total,
        aac_block_count_raw=aac_total,
        items=items,
    )
