"""CAD DXF R2010 exporter in canonical SI meters via ezdxf with reopen verification."""

from __future__ import annotations

import io
import math
import time
from typing import Any

import ezdxf

from buildmind_exporters.common import ExportArtifact, sanitize_filename
from buildmind_geometry import detect_rooms_for_level, wall_footprint_polygon

SUPPORTED_LAYERS = {
    "WALLS": 7,
    "DOORS": 30,
    "WINDOWS": 4,
    "ROOMS": 3,
    "SLABS": 8,
    "COLUMNS": 2,
    "BEAMS": 6,
    "STAIRS": 5,
    "DIMENSIONS": 1,
    "ANNOTATIONS": 7,
}


def export_dxf(project: Any, level_id: str | None = None) -> ExportArtifact:
    """Export architectural plan linework in model-space SI meters (R2010)."""
    t0 = time.perf_counter()
    doc = ezdxf.new(dxfversion="R2010")
    doc.header["$INSUNITS"] = 6  # Meters
    doc.units = ezdxf.units.M

    for layer_name, color_idx in SUPPORTED_LAYERS.items():
        if layer_name not in doc.layers:
            doc.layers.add(layer_name, color=color_idx)

    msp = doc.modelspace()
    target_level = (
        next((lvl for lvl in project.levels if lvl.id == level_id), project.levels[0])
        if project.levels
        else None
    )
    if target_level is None:
        raise ValueError("Project has no levels to export.")

    tid = target_level.id
    walls = [w for w in project.elements.walls if w.levelId == tid]
    openings = [o for o in project.elements.openings if o.levelId == tid]
    slabs = [s for s in project.elements.slabs if s.levelId == tid]
    columns = [c for c in project.elements.columns if c.levelId == tid]
    beams = [b for b in project.elements.beams if b.levelId == tid]
    stairs = [st for st in project.elements.stairs if st.levelId == tid]

    # Slabs
    for slab in slabs:
        pts = [(float(p.x), float(p.y)) for p in slab.polygon]
        if len(pts) >= 3:
            msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": "SLABS"})

    # Walls (footprints + centerlines + length labels)
    wall_by_id = {w.id: w for w in walls}
    for w in walls:
        fp = wall_footprint_polygon(w)
        coords = list(fp.exterior.coords)[:-1]
        msp.add_lwpolyline(coords, close=True, dxfattribs={"layer": "WALLS"})
        length = math.hypot(
            float(w.end.x) - float(w.start.x), float(w.end.y) - float(w.start.y)
        )
        mx = 0.5 * (float(w.start.x) + float(w.end.x))
        my = 0.5 * (float(w.start.y) + float(w.end.y))
        msp.add_text(
            f"{length:.2f}m",
            height=0.14,
            dxfattribs={"layer": "DIMENSIONS", "insert": (mx, my + 0.15)},
        )

    # Doors & Windows
    for op in openings:
        host = wall_by_id.get(op.hostWallId)
        if not host:
            continue
        dx = float(host.end.x) - float(host.start.x)
        dy = float(host.end.y) - float(host.start.y)
        wlen = math.hypot(dx, dy)
        if wlen < 1e-6:
            continue
        ux, uy = dx / wlen, dy / wlen
        s_x = float(host.start.x) + ux * float(op.offsetAlongWallM)
        s_y = float(host.start.y) + uy * float(op.offsetAlongWallM)
        e_x = s_x + ux * float(op.widthM)
        e_y = s_y + uy * float(op.widthM)
        layer = "DOORS" if op.type == "door" else "WINDOWS"
        msp.add_line((s_x, s_y), (e_x, e_y), dxfattribs={"layer": layer})
        if op.type == "door":
            wall_ang_deg = math.degrees(math.atan2(uy, ux))
            msp.add_arc(
                center=(s_x, s_y),
                radius=float(op.widthM),
                start_angle=wall_ang_deg,
                end_angle=wall_ang_deg + 90.0,
                dxfattribs={"layer": "DOORS"},
            )

    # Columns
    for col in columns:
        px, py = float(col.position.x), float(col.position.y)
        if col.shape == "circular":
            r = float(col.diameterM if col.diameterM is not None else col.widthM) * 0.5
            msp.add_circle((px, py), radius=r, dxfattribs={"layer": "COLUMNS"})
        else:
            hw, hd = float(col.widthM) * 0.5, float(col.depthM) * 0.5
            rad = math.radians(float(col.rotationDeg))
            cos_a, sin_a = math.cos(rad), math.sin(rad)
            pts = [
                (px + lx * cos_a - ly * sin_a, py + lx * sin_a + ly * cos_a)
                for lx, ly in [(-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd)]
            ]
            msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": "COLUMNS"})

    # Beams
    for beam in beams:
        msp.add_line(
            (float(beam.start.x), float(beam.start.y)),
            (float(beam.end.x), float(beam.end.y)),
            dxfattribs={"layer": "BEAMS"},
        )

    # Stairs
    for stair in stairs:
        rad = math.radians(float(stair.directionDeg))
        ux, uy = math.cos(rad), math.sin(rad)
        nx, ny = -uy, ux
        hw = float(stair.widthM) * 0.5
        sx, sy = float(stair.start.x), float(stair.start.y)
        total_run = max(
            0.25, (stair.riserCount - 1) * float(stair.treadDepthM)
        ) + float(stair.landingLengthM)
        box_pts = [
            (sx - nx * hw, sy - ny * hw),
            (sx + ux * total_run - nx * hw, sy + uy * total_run - ny * hw),
            (sx + ux * total_run + nx * hw, sy + uy * total_run + ny * hw),
            (sx + nx * hw, sy + ny * hw),
        ]
        msp.add_lwpolyline(box_pts, close=True, dxfattribs={"layer": "STAIRS"})
        for step_idx in range(1, stair.riserCount):
            dist = step_idx * float(stair.treadDepthM)
            msp.add_line(
                (sx + ux * dist - nx * hw, sy + uy * dist - ny * hw),
                (sx + ux * dist + nx * hw, sy + uy * dist + ny * hw),
                dxfattribs={"layer": "STAIRS"},
            )

    def _xy(p: object) -> tuple[float, float]:
        if isinstance(p, dict):
            return (float(p["x"]), float(p["y"]))
        return (float(p.x), float(p.y))  # type: ignore[attr-defined]

    # Rooms & Clear Area Annotations
    rooms_res = detect_rooms_for_level(walls, project.elements.rooms, tid)
    for rm in rooms_res.rooms:
        if rm.polygon:
            pts = [_xy(p) for p in rm.polygon]
            cx = sum(pt[0] for pt in pts) / len(pts)
            cy = sum(pt[1] for pt in pts) / len(pts)
            clear_pts = (
                [_xy(p) for p in rm.clear_polygon]
                if len(rm.clear_polygon) >= 3
                else pts
            )
            msp.add_lwpolyline(
                clear_pts,
                close=True,
                dxfattribs={"layer": "ROOMS"},
            )
            msp.add_text(
                f"{rm.name} ({rm.clear_area_sqm:.2f} m2)",
                height=0.18,
                dxfattribs={"layer": "ROOMS", "insert": (cx, cy)},
            )

    msp.add_text(
        f"BuildMind CAD Export | {project.metadata.name} | Rev {project.revision} | {target_level.name} | Units: Meters",
        height=0.22,
        dxfattribs={"layer": "ANNOTATIONS", "insert": (0.0, -0.8)},
    )

    sbuf = io.StringIO()
    doc.write(sbuf)
    dxf_str = sbuf.getvalue()
    raw = dxf_str.encode("utf-8")

    # Reopen via ezdxf to validate readable DXF integrity
    check_doc = ezdxf.read(io.StringIO(dxf_str))
    entity_count = len(list(check_doc.modelspace()))

    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    return ExportArtifact(
        file_name=sanitize_filename(
            project.metadata.name, project.revision, f"plan-{tid}", "dxf"
        ),
        mime_type="application/dxf",
        export_format="dxf",
        data=raw,
        generation_ms=elapsed_ms,
        metadata={
            "dxfVersion": "R2010",
            "units": "meters",
            "levelId": tid,
            "entityCount": entity_count,
            "layers": list(SUPPORTED_LAYERS.keys()),
        },
    )
