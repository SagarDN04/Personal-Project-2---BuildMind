"""Deterministic 3D BIM geometry descriptor generator from canonical ProjectModel.

Coordinate convention:
- Canonical: +X East, +Y North, +Z Elevation (SI meters).
- Three.js mapping (handled in viewer3d): +X East, +Y Elevation, -Z North.
"""

from __future__ import annotations

import math
from typing import Any

from buildmind_geometry.constants import GEOMETRY_ENGINE_VERSION, LINEAR_TOLERANCE_M
from buildmind_geometry.topology import (
    compute_joined_wall_footprints,
    wall_endpoints,
)
from buildmind_geometry.validator import validate_project_geometry


def _get(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _rect_along_wall(
    sx: float,
    sy: float,
    ux: float,
    uy: float,
    nx: float,
    ny: float,
    hw: float,
    u0: float,
    u1: float,
) -> list[dict[str, float]]:
    p0x, p0y = sx + ux * u0, sy + uy * u0
    p1x, p1y = sx + ux * u1, sy + uy * u1
    return [
        {"x": round(p0x + nx * hw, 6), "y": round(p0y + ny * hw, 6)},
        {"x": round(p1x + nx * hw, 6), "y": round(p1y + ny * hw, 6)},
        {"x": round(p1x - nx * hw, 6), "y": round(p1y - ny * hw, 6)},
        {"x": round(p0x - nx * hw, 6), "y": round(p0y - ny * hw, 6)},
    ]


def _subtract_vertical_intervals(
    total_start: float, total_end: float, holes: list[tuple[float, float]]
) -> list[tuple[float, float]]:
    """Subtract vertical [sill, top] intervals from [0, wall_height]."""
    intervals = [(total_start, total_end)]
    for h_start, h_end in holes:
        next_intervals: list[tuple[float, float]] = []
        for a, b in intervals:
            if h_end <= a + LINEAR_TOLERANCE_M or h_start >= b - LINEAR_TOLERANCE_M:
                next_intervals.append((a, b))
            else:
                if h_start > a + LINEAR_TOLERANCE_M:
                    next_intervals.append((a, h_start))
                if h_end < b - LINEAR_TOLERANCE_M:
                    next_intervals.append((h_end, b))
        intervals = next_intervals
    return [(round(a, 6), round(b, 6)) for a, b in intervals if (b - a) > LINEAR_TOLERANCE_M]


def generate_3d_geometry(project: Any) -> dict[str, Any]:
    """Generate deterministic, revision-tagged 3D BIM descriptors for all model elements."""
    report = validate_project_geometry(project)
    levels = _get(project, "levels", []) or []
    level_elevs: dict[str, float] = {
        str(_get(lvl, "id")): float(_get(lvl, "elevationM", 0.0))
        for lvl in levels
        if _get(lvl, "id")
    }

    elements = _get(project, "elements", {}) or {}
    walls = _get(elements, "walls", []) or []
    openings = _get(elements, "openings", []) or []
    slabs = _get(elements, "slabs", []) or []
    columns = _get(elements, "columns", []) or []
    beams = _get(elements, "beams", []) or []
    stairs = _get(elements, "stairs", []) or []

    # Group openings by hostWallId
    openings_by_wall: dict[str, list[Any]] = {}
    for op in openings:
        openings_by_wall.setdefault(str(_get(op, "hostWallId")), []).append(op)

    # Joined footprints per level
    joined_by_wall: dict[str, Any] = {}
    for lid in level_elevs:
        joined_by_wall.update(compute_joined_wall_footprints(walls, lid))

    wall_segments: list[dict[str, Any]] = []
    opening_descriptors: list[dict[str, Any]] = []
    slab_descriptors: list[dict[str, Any]] = []
    column_descriptors: list[dict[str, Any]] = []
    beam_descriptors: list[dict[str, Any]] = []
    stair_descriptors: list[dict[str, Any]] = []

    min_x, min_y, min_z = math.inf, math.inf, math.inf
    max_x, max_y, max_z = -math.inf, -math.inf, -math.inf

    def _expand_xy(x: float, y: float) -> None:
        nonlocal min_x, min_y, max_x, max_y
        min_x = min(min_x, x)
        min_y = min(min_y, y)
        max_x = max(max_x, x)
        max_y = max(max_y, y)

    def _expand_z(z0: float, z1: float) -> None:
        nonlocal min_z, max_z
        min_z = min(min_z, z0, z1)
        max_z = max(max_z, z0, z1)

    # 1. Walls and hosted openings (deterministic segmentation around openings)
    for wall in walls:
        wid = str(_get(wall, "id"))
        lid = str(_get(wall, "levelId"))
        base_z = level_elevs.get(lid, 0.0)
        wall_h = float(_get(wall, "heightM", 3.0))
        wall_t = float(_get(wall, "thicknessM", 0.23))
        mat_id = str(_get(wall, "materialId", "mat-brick-masonry"))
        (sx, sy), (ex, ey) = wall_endpoints(wall)
        dx, dy = ex - sx, ey - sy
        wall_len = math.hypot(dx, dy)
        if wall_len <= LINEAR_TOLERANCE_M:
            continue
        ux, uy = dx / wall_len, dy / wall_len
        nx, ny = -uy, ux
        hw = wall_t / 2.0
        angle_rad = math.atan2(dy, dx)

        joined = joined_by_wall.get(wid)
        joined_pts = (
            [
                {"x": round(float(x), 6), "y": round(float(y), 6)}
                for x, y in joined.polygon.exterior.coords[:-1]
            ]
            if joined and not joined.polygon.is_empty
            else _rect_along_wall(sx, sy, ux, uy, nx, ny, hw, 0.0, wall_len)
        )

        wall_openings = sorted(
            openings_by_wall.get(wid, []),
            key=lambda o: float(_get(o, "offsetAlongWallM", 0.0)),
        )

        if not wall_openings:
            for pt in joined_pts:
                _expand_xy(pt["x"], pt["y"])
            _expand_z(base_z, base_z + wall_h)
            wall_segments.append(
                {
                    "elementId": wid,
                    "subId": f"{wid}-solid-0",
                    "levelId": lid,
                    "materialId": mat_id,
                    "footprint": joined_pts,
                    "baseElevationM": round(base_z, 6),
                    "topElevationM": round(base_z + wall_h, 6),
                    "kind": "solid",
                }
            )
            continue

        # Emit opening descriptors and collect horizontal partition points
        cuts: set[float] = {0.0, wall_len}
        op_spans: list[tuple[float, float, float, float]] = []
        for op in wall_openings:
            oid = str(_get(op, "id"))
            off = max(0.0, float(_get(op, "offsetAlongWallM", 0.0)))
            ow = float(_get(op, "widthM", 0.9))
            oh = float(_get(op, "heightM", 2.1))
            sill = float(_get(op, "sillHeightM", 0.0))
            end_off = min(wall_len, off + ow)
            cuts.add(round(off, 6))
            cuts.add(round(end_off, 6))
            op_spans.append((off, end_off, sill, min(wall_h, sill + oh)))

            center_u = off + ow / 2.0
            cx = sx + ux * center_u
            cy = sy + uy * center_u
            opening_descriptors.append(
                {
                    "elementId": oid,
                    "levelId": lid,
                    "hostWallId": wid,
                    "openingType": str(_get(op, "type", "door")),
                    "materialId": str(_get(op, "materialId", "mat-timber-door")),
                    "center": {"x": round(cx, 6), "y": round(cy, 6)},
                    "angleRad": round(angle_rad, 6),
                    "widthM": round(ow, 6),
                    "heightM": round(oh, 6),
                    "sillElevationM": round(base_z + sill, 6),
                    "wallThicknessM": round(wall_t, 6),
                    "leafCount": int(_get(op, "leafCount", 1)),
                    "swingDirection": str(_get(op, "swingDirection", "left_in")),
                    "frameThicknessM": float(_get(op, "frameThicknessM", 0.05)),
                }
            )

        sorted_cuts = sorted(cuts)
        seg_idx = 0
        for k in range(len(sorted_cuts) - 1):
            u0, u1 = sorted_cuts[k], sorted_cuts[k + 1]
            if (u1 - u0) <= LINEAR_TOLERANCE_M:
                continue
            mid_u = (u0 + u1) / 2.0
            active_holes = [
                (sill, top)
                for (o0, o1, sill, top) in op_spans
                if o0 - LINEAR_TOLERANCE_M <= mid_u <= o1 + LINEAR_TOLERANCE_M
            ]
            # Use mitered start/end vertices when solid span touches u=0 or u=wall_len
            if (
                not active_holes
                and len(joined_pts) == 4
                and (abs(u0) <= LINEAR_TOLERANCE_M or abs(u1 - wall_len) <= LINEAR_TOLERANCE_M)
            ):
                base_rect = _rect_along_wall(sx, sy, ux, uy, nx, ny, hw, u0, u1)
                if abs(u0) <= LINEAR_TOLERANCE_M:
                    base_rect[0] = joined_pts[0]
                    base_rect[3] = joined_pts[3]
                if abs(u1 - wall_len) <= LINEAR_TOLERANCE_M:
                    base_rect[1] = joined_pts[1]
                    base_rect[2] = joined_pts[2]
                fp = base_rect
            else:
                fp = _rect_along_wall(sx, sy, ux, uy, nx, ny, hw, u0, u1)

            vert_spans = _subtract_vertical_intervals(0.0, wall_h, active_holes)
            for z0_rel, z1_rel in vert_spans:
                kind = "solid"
                if active_holes:
                    kind = (
                        "spandrel"
                        if z1_rel < wall_h - LINEAR_TOLERANCE_M and z0_rel <= LINEAR_TOLERANCE_M
                        else "header"
                    )
                for pt in fp:
                    _expand_xy(pt["x"], pt["y"])
                _expand_z(base_z + z0_rel, base_z + z1_rel)
                wall_segments.append(
                    {
                        "elementId": wid,
                        "subId": f"{wid}-{kind}-{seg_idx}",
                        "levelId": lid,
                        "materialId": mat_id,
                        "footprint": fp,
                        "baseElevationM": round(base_z + z0_rel, 6),
                        "topElevationM": round(base_z + z1_rel, 6),
                        "kind": kind,
                    }
                )
                seg_idx += 1

    # 2. Slabs
    for slab in slabs:
        sid = str(_get(slab, "id"))
        lid = str(_get(slab, "levelId"))
        base_z = level_elevs.get(lid, 0.0)
        off_z = float(_get(slab, "elevationOffsetM", 0.0))
        thick = float(_get(slab, "thicknessM", 0.15))
        top_z = base_z + off_z
        bot_z = top_z - thick
        pts = [
            {"x": round(float(_get(p, "x")), 6), "y": round(float(_get(p, "y")), 6)}
            for p in (_get(slab, "polygon", []) or [])
        ]
        for pt in pts:
            _expand_xy(pt["x"], pt["y"])
        _expand_z(bot_z, top_z)
        slab_descriptors.append(
            {
                "elementId": sid,
                "levelId": lid,
                "materialId": str(_get(slab, "materialId", "mat-rcc-m25")),
                "polygon": pts,
                "bottomElevationM": round(bot_z, 6),
                "topElevationM": round(top_z, 6),
                "thicknessM": round(thick, 6),
            }
        )

    # 3. Columns
    for col in columns:
        cid = str(_get(col, "id"))
        lid = str(_get(col, "levelId"))
        base_z = level_elevs.get(lid, 0.0)
        h = float(_get(col, "heightM", 3.0))
        pos = _get(col, "position")
        px, py = float(_get(pos, "x")), float(_get(pos, "y"))
        w = float(_get(col, "widthM", 0.30))
        d = float(_get(col, "depthM", 0.30))
        diam = float(_get(col, "diameterM") or w)
        shape = str(_get(col, "shape", "rectangular"))
        half_span = max(w, d, diam) / 2.0
        _expand_xy(px - half_span, py - half_span)
        _expand_xy(px + half_span, py + half_span)
        _expand_z(base_z, base_z + h)
        column_descriptors.append(
            {
                "elementId": cid,
                "levelId": lid,
                "materialId": str(_get(col, "materialId", "mat-rcc-m25")),
                "shape": shape,
                "position": {"x": round(px, 6), "y": round(py, 6)},
                "widthM": round(w, 6),
                "depthM": round(d, 6),
                "diameterM": round(diam, 6),
                "baseElevationM": round(base_z, 6),
                "topElevationM": round(base_z + h, 6),
                "rotationDeg": float(_get(col, "rotationDeg", 0.0)),
            }
        )

    # 4. Beams
    for beam in beams:
        bid = str(_get(beam, "id"))
        lid = str(_get(beam, "levelId"))
        base_z = level_elevs.get(lid, 0.0)
        top_z = base_z + float(_get(beam, "elevationM", 3.0))
        depth = float(_get(beam, "depthM", 0.45))
        bot_z = top_z - depth
        width = float(_get(beam, "widthM", 0.23))
        st = _get(beam, "start")
        en = _get(beam, "end")
        sx, sy, ex, ey = (
            float(_get(st, "x")),
            float(_get(st, "y")),
            float(_get(en, "x")),
            float(_get(en, "y")),
        )
        _expand_xy(sx, sy)
        _expand_xy(ex, ey)
        _expand_z(bot_z, top_z)
        beam_descriptors.append(
            {
                "elementId": bid,
                "levelId": lid,
                "materialId": str(_get(beam, "materialId", "mat-rcc-m25")),
                "start": {"x": round(sx, 6), "y": round(sy, 6)},
                "end": {"x": round(ex, 6), "y": round(ey, 6)},
                "widthM": round(width, 6),
                "depthM": round(depth, 6),
                "bottomElevationM": round(bot_z, 6),
                "topElevationM": round(top_z, 6),
            }
        )

    # 5. Stairs (deterministic straight-flight MVP: N risers -> N - 1 treads + optional landing)
    for stair in stairs:
        stid = str(_get(stair, "id"))
        lid = str(_get(stair, "levelId"))
        base_z = level_elevs.get(lid, 0.0)
        st = _get(stair, "start")
        sx, sy = float(_get(st, "x")), float(_get(st, "y"))
        dir_rad = math.radians(float(_get(stair, "directionDeg", 0.0)))
        ux, uy = math.cos(dir_rad), math.sin(dir_rad)
        nx, ny = -uy, ux
        w = float(_get(stair, "widthM", 1.0))
        hw = w / 2.0
        total_rise = float(_get(stair, "totalRiseM", 3.0))
        risers = int(_get(stair, "riserCount", 16))
        tread_d = float(_get(stair, "treadDepthM", 0.25))
        landing_l = float(_get(stair, "landingLengthM", 0.0))

        riser_h = total_rise / risers
        treads_count = risers - 1
        steps_list: list[dict[str, Any]] = []
        for k in range(treads_count):
            u0 = k * tread_d
            u1 = (k + 1) * tread_d
            fp = _rect_along_wall(sx, sy, ux, uy, nx, ny, hw, u0, u1)
            step_top = base_z + (k + 1) * riser_h
            for pt in fp:
                _expand_xy(pt["x"], pt["y"])
            _expand_z(base_z, step_top)
            steps_list.append(
                {
                    "stepIndex": k,
                    "polygon": fp,
                    "bottomElevationM": round(base_z, 6),
                    "topElevationM": round(step_top, 6),
                }
            )

        landing_poly = None
        landing_bot = None
        landing_top = None
        if landing_l > LINEAR_TOLERANCE_M:
            u0 = treads_count * tread_d
            u1 = u0 + landing_l
            landing_poly = _rect_along_wall(sx, sy, ux, uy, nx, ny, hw, u0, u1)
            landing_top = round(base_z + total_rise, 6)
            landing_bot = round(base_z + total_rise - riser_h, 6)
            for pt in landing_poly:
                _expand_xy(pt["x"], pt["y"])
            _expand_z(landing_bot, landing_top)

        total_run = treads_count * tread_d + landing_l
        stair_descriptors.append(
            {
                "elementId": stid,
                "levelId": lid,
                "materialId": str(_get(stair, "materialId", "mat-rcc-m25")),
                "baseElevationM": round(base_z, 6),
                "totalRiseM": round(total_rise, 6),
                "riserHeightM": round(riser_h, 6),
                "treadDepthM": round(tread_d, 6),
                "totalRunM": round(total_run, 6),
                "widthM": round(w, 6),
                "steps": steps_list,
                "landingPolygon": landing_poly,
                "landingBottomM": landing_bot,
                "landingTopM": landing_top,
            }
        )

    if math.isinf(min_x):
        bbox = {"minX": 0.0, "minY": 0.0, "minZ": 0.0, "maxX": 0.0, "maxY": 0.0, "maxZ": 0.0}
    else:
        bbox = {
            "minX": round(min_x, 4),
            "minY": round(min_y, 4),
            "minZ": round(min_z, 4),
            "maxX": round(max_x, 4),
            "maxY": round(max_y, 4),
            "maxZ": round(max_z, 4),
        }

    return {
        "projectId": str(_get(project, "projectId")),
        "revision": int(_get(project, "revision", 0)),
        "geometryEngineVersion": GEOMETRY_ENGINE_VERSION,
        "coordinateConvention": (
            "canonical(+X East, +Y North, +Z Elevation) -> "
            "threejs(+X East, +Y Elevation, -Z North)"
        ),
        "units": "m",
        "wallSegments": wall_segments,
        "openings": opening_descriptors,
        "slabs": slab_descriptors,
        "columns": column_descriptors,
        "beams": beam_descriptors,
        "stairs": stair_descriptors,
        "boundingBox": bbox,
        "validation": report.to_dict(),
    }
