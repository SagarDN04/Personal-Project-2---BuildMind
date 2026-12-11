"""Deterministic concrete & stair volume takeoff with intersection ownership."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from shapely.affinity import rotate
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

from buildmind_geometry import generate_3d_geometry
from buildmind_quantity.models import MeasurementConfig, QuantityItem


def _col_polygon(col: Any) -> Polygon:
    px, py = float(col.position.x), float(col.position.y)
    if col.shape == "circular":
        r = float(col.diameterM if col.diameterM is not None else col.widthM) * 0.5
        return Point(px, py).buffer(r, resolution=32)
    hw = float(col.widthM) * 0.5
    hd = float(col.depthM) * 0.5
    poly = box(px - hw, py - hd, px + hw, py + hd)
    if abs(float(col.rotationDeg)) > 1e-6:
        poly = rotate(poly, float(col.rotationDeg), origin=(px, py))
    return poly


def _beam_polygon(beam: Any) -> Polygon:
    sx, sy = float(beam.start.x), float(beam.start.y)
    ex, ey = float(beam.end.x), float(beam.end.y)
    dx, dy = ex - sx, ey - sy
    length = math.hypot(dx, dy)
    if length < 1e-5:
        return Polygon()
    ux, uy = dx / length, dy / length
    nx, ny = -uy, ux
    hw = float(beam.widthM) * 0.5
    return Polygon(
        [
            (sx - nx * hw, sy - ny * hw),
            (ex - nx * hw, ey - ny * hw),
            (ex + nx * hw, ey + ny * hw),
            (sx + nx * hw, sy + ny * hw),
        ]
    )


def _z_overlap(a0: float, a1: float, b0: float, b1: float) -> float:
    return max(0.0, min(a1, b1) - max(a0, b0))


@dataclass
class ConcreteLevelTakeoff:
    level_id: str
    slab_area_sqm: float
    slab_volume_cum: float
    column_volume_cum: float
    beam_volume_cum: float
    stair_volume_cum: float
    total_concrete_cum: float
    items: list[QuantityItem]
    unsupported_notes: list[str]


def calculate_concrete_quantities_for_level(
    project: Any,
    geom3d: dict[str, Any] | None,
    materials_by_id: dict[str, Any],
    level_id: str,
    level_name: str,
    level_elev_m: float,
    config: MeasurementConfig,
) -> ConcreteLevelTakeoff:
    """Calculate concrete volumes for slabs, columns, beams, and straight stairs.

    Intersection Precedence: Column > Slab > Beam (prevents double counting at joints).
    """
    dec = config.quantityRoundingDecimals
    wastage = config.concreteWastagePct
    unsupported: list[str] = []

    lvl_cols = [c for c in project.elements.columns if c.levelId == level_id]
    lvl_slabs = [s for s in project.elements.slabs if s.levelId == level_id]
    lvl_beams = [b for b in project.elements.beams if b.levelId == level_id]
    lvl_stairs = [st for st in project.elements.stairs if st.levelId == level_id]

    col_records: list[tuple[Any, Polygon, float, float, float]] = []
    col_vol_total = 0.0
    for col in lvl_cols:
        poly = _col_polygon(col)
        z0 = level_elev_m
        z1 = level_elev_m + float(col.heightM)
        # Exact circle area pi*r^2 vs 32-gon approximation; use exact formula for isolated circle
        if col.shape == "circular":
            r = float(col.diameterM if col.diameterM is not None else col.widthM) * 0.5
            vol = math.pi * r * r * float(col.heightM)
        else:
            vol = float(col.widthM) * float(col.depthM) * float(col.heightM)
        col_vol_total += vol
        col_records.append((col, poly, z0, z1, vol))

    # Slabs: subtract exact 3D intersection with columns
    slab_records: list[tuple[Any, Polygon, float, float, float]] = []
    slab_area_total = 0.0
    slab_vol_total = 0.0
    for slab in lvl_slabs:
        poly = Polygon([(float(p.x), float(p.y)) for p in slab.polygon])
        if not poly.is_valid or poly.is_empty:
            unsupported.append(
                f"Slab '{slab.id}' polygon is invalid and excluded from volume takeoff."
            )
            continue
        top_z = level_elev_m + float(slab.elevationOffsetM)
        bot_z = top_z - float(slab.thicknessM)
        gross_area = float(poly.area)
        gross_vol = gross_area * float(slab.thicknessM)

        deduct_vol = 0.0
        for _c, cpoly, cz0, cz1, _cv in col_records:
            z_ov = _z_overlap(bot_z, top_z, cz0, cz1)
            if z_ov > 1e-6 and poly.intersects(cpoly):
                deduct_vol += float(poly.intersection(cpoly).area) * z_ov

        net_vol = max(0.0, gross_vol - deduct_vol)
        slab_area_total += gross_area
        slab_vol_total += net_vol
        slab_records.append((slab, poly, bot_z, top_z, net_vol))

    # Beams: subtract 3D overlap with columns and slabs
    beam_vol_total = 0.0
    beam_ids: list[str] = []
    for beam in lvl_beams:
        bpoly = _beam_polygon(beam)
        if bpoly.is_empty:
            unsupported.append(
                f"Beam '{beam.id}' has near-zero length and was excluded."
            )
            continue
        top_z = level_elev_m + float(beam.elevationM)
        bot_z = top_z - float(beam.depthM)
        length = math.hypot(beam.end.x - beam.start.x, beam.end.y - beam.start.y)
        gross_vol = length * float(beam.widthM) * float(beam.depthM)

        # Exact vertical slice accumulation across critical z boundaries of intersecting members
        z_cuts = {bot_z, top_z}
        active_cols = [
            (cpoly, cz0, cz1)
            for _c, cpoly, cz0, cz1, _cv in col_records
            if _z_overlap(bot_z, top_z, cz0, cz1) > 1e-6 and bpoly.intersects(cpoly)
        ]
        active_slabs = [
            (spoly, sz0, sz1)
            for _s, spoly, sz0, sz1, _sv in slab_records
            if _z_overlap(bot_z, top_z, sz0, sz1) > 1e-6 and bpoly.intersects(spoly)
        ]
        for _p, z0, z1 in active_cols + active_slabs:
            if bot_z < z0 < top_z:
                z_cuts.add(z0)
            if bot_z < z1 < top_z:
                z_cuts.add(z1)
        sorted_z = sorted(z_cuts)
        deduct_vol = 0.0
        for zi in range(len(sorted_z) - 1):
            zb0, zb1 = sorted_z[zi], sorted_z[zi + 1]
            dz = zb1 - zb0
            if dz <= 1e-6:
                continue
            zmid = 0.5 * (zb0 + zb1)
            blockers = [p for p, a, b in active_cols + active_slabs if a <= zmid <= b]
            if blockers:
                unioned = unary_union(blockers)
                inter_area = float(bpoly.intersection(unioned).area)
                deduct_vol += inter_area * dz

        net_vol = max(0.0, gross_vol - deduct_vol)
        beam_vol_total += net_vol
        beam_ids.append(beam.id)

    # Stairs: pull deterministic stepped prism descriptors from geom3d
    if geom3d is None:
        geom3d = generate_3d_geometry(project)
    stair_vol_total = 0.0
    stair_ids: list[str] = []
    for st_desc in geom3d.get("stairs", []):
        if st_desc.get("levelId") != level_id:
            continue
        st_vol = 0.0
        for step in st_desc.get("steps", []):
            spoly = Polygon([(p["x"], p["y"]) for p in step["polygon"]])
            dz = float(step["topElevationM"]) - float(step["bottomElevationM"])
            st_vol += float(spoly.area) * dz
        landing_poly = st_desc.get("landingPolygon")
        if landing_poly:
            lpoly = Polygon([(p["x"], p["y"]) for p in landing_poly])
            ldz = float(st_desc["landingTopM"]) - float(st_desc["landingBottomM"])
            st_vol += float(lpoly.area) * ldz
        stair_vol_total += st_vol
        stair_ids.append(st_desc["elementId"])

    items: list[QuantityItem] = []

    if slab_vol_total > 1e-6:
        slab_mat = lvl_slabs[0].materialId if lvl_slabs else "mat-rcc-m25"
        items.append(
            QuantityItem(
                quantityId=f"q-{level_id}-conc-slab",
                itemCode=f"CON-SLB-{level_id.upper()}-01",
                description=f"Conceptual RCC Floor/Roof Slabs ({level_name}) — Volume",
                workCategory="concrete",
                materialCategory=getattr(
                    materials_by_id.get(slab_mat), "category", "concrete"
                ),
                quantity=round(slab_vol_total, dec),
                rawQuantity=slab_vol_total,
                procurementQuantity=round(
                    slab_vol_total * (1.0 + wastage / 100.0), dec
                ),
                wastagePct=wastage,
                unit="m3",
                classification="measured",
                calculationMethod="sum(slab.polygon.area * thickness) - column_intersections",
                elementIds=[s.id for s, *_ in slab_records],
                levelIds=[level_id],
                materialId=slab_mat,
                assumptions=[
                    "Column > Slab > Beam intersection precedence applied.",
                    "Conceptual BIM slab thickness only (not structurally engineered).",
                ],
                ruleId="MR-CON-001",
            )
        )

    if col_vol_total > 1e-6:
        col_mat = lvl_cols[0].materialId if lvl_cols else "mat-rcc-m25"
        items.append(
            QuantityItem(
                quantityId=f"q-{level_id}-conc-col",
                itemCode=f"CON-COL-{level_id.upper()}-01",
                description=f"Conceptual Concrete Columns ({level_name}) — Volume",
                workCategory="concrete",
                materialCategory=getattr(
                    materials_by_id.get(col_mat), "category", "concrete"
                ),
                quantity=round(col_vol_total, dec),
                rawQuantity=col_vol_total,
                procurementQuantity=round(col_vol_total * (1.0 + wastage / 100.0), dec),
                wastagePct=wastage,
                unit="m3",
                classification="measured",
                calculationMethod="sum(column cross_section_area * heightM)",
                elementIds=[c.id for c, *_ in col_records],
                levelIds=[level_id],
                materialId=col_mat,
                assumptions=[
                    "Column geometry carries full intersection volume priority.",
                    "Conceptual column sizing only; verify structurally.",
                ],
                ruleId="MR-CON-001",
            )
        )

    if beam_vol_total > 1e-6:
        beam_mat = lvl_beams[0].materialId if lvl_beams else "mat-rcc-m25"
        items.append(
            QuantityItem(
                quantityId=f"q-{level_id}-conc-beam",
                itemCode=f"CON-BEM-{level_id.upper()}-01",
                description=f"Conceptual Concrete Beams ({level_name}) — Volume",
                workCategory="concrete",
                materialCategory=getattr(
                    materials_by_id.get(beam_mat), "category", "concrete"
                ),
                quantity=round(beam_vol_total, dec),
                rawQuantity=beam_vol_total,
                procurementQuantity=round(
                    beam_vol_total * (1.0 + wastage / 100.0), dec
                ),
                wastagePct=wastage,
                unit="m3",
                classification="measured",
                calculationMethod="sum(beam.length * width * depth) - (column_and_slab_overlaps)",
                elementIds=beam_ids,
                levelIds=[level_id],
                materialId=beam_mat,
                assumptions=[
                    "Overlap with columns and slabs subtracted deterministically.",
                    "Conceptual beam sizing only; verify structurally.",
                ],
                ruleId="MR-CON-001",
            )
        )

    if stair_vol_total > 1e-6:
        st_mat = lvl_stairs[0].materialId if lvl_stairs else "mat-rcc-m25"
        items.append(
            QuantityItem(
                quantityId=f"q-{level_id}-conc-stair",
                itemCode=f"STR-{level_id.upper()}-01",
                description=f"Straight-Flight Concrete Staircase ({level_name}) — Step Mass Volume",
                workCategory="staircase",
                materialCategory=getattr(
                    materials_by_id.get(st_mat), "category", "concrete"
                ),
                quantity=round(stair_vol_total, dec),
                rawQuantity=stair_vol_total,
                procurementQuantity=round(
                    stair_vol_total * (1.0 + wastage / 100.0), dec
                ),
                wastagePct=wastage,
                unit="m3",
                classification="derived",
                calculationMethod="sum(step_prism_volume) + landing_volume [straight-flight MVP]",
                elementIds=stair_ids,
                levelIds=[level_id],
                materialId=st_mat,
                assumptions=[
                    "Computed as solid stepped step blocks; waist-slab underside cut not separately modelled."
                ],
                ruleId="MR-STR-001",
            )
        )

    return ConcreteLevelTakeoff(
        level_id=level_id,
        slab_area_sqm=slab_area_total,
        slab_volume_cum=slab_vol_total,
        column_volume_cum=col_vol_total,
        beam_volume_cum=beam_vol_total,
        stair_volume_cum=stair_vol_total,
        total_concrete_cum=slab_vol_total
        + col_vol_total
        + beam_vol_total
        + stair_vol_total,
        items=items,
        unsupported_notes=unsupported,
    )
