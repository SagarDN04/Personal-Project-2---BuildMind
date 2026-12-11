"""Deterministic geometry & BIM validation for BuildMind canonical project models."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from shapely.geometry import Polygon

from buildmind_geometry.constants import (
    LINEAR_TOLERANCE_M,
    MAX_BEAM_DIM_M,
    MAX_COLUMN_DIM_M,
    MAX_COLUMN_HEIGHT_M,
    MAX_OPENING_HEIGHT_M,
    MAX_OPENING_WIDTH_M,
    MAX_RISER_HEIGHT_M,
    MAX_SLAB_THICKNESS_M,
    MAX_STAIR_RISE_M,
    MAX_STAIR_RISER_COUNT,
    MAX_STAIR_WIDTH_M,
    MAX_TREAD_DEPTH_M,
    MAX_WALL_HEIGHT_M,
    MAX_WALL_THICKNESS_M,
    MIN_BEAM_DIM_M,
    MIN_BEAM_LENGTH_M,
    MIN_COLUMN_DIM_M,
    MIN_COLUMN_HEIGHT_M,
    MIN_OPENING_HEIGHT_M,
    MIN_OPENING_WIDTH_M,
    MIN_RISER_HEIGHT_M,
    MIN_ROOM_AREA_SQM,
    MIN_SLAB_AREA_SQM,
    MIN_SLAB_THICKNESS_M,
    MIN_STAIR_RISE_M,
    MIN_STAIR_RISER_COUNT,
    MIN_STAIR_WIDTH_M,
    MIN_TREAD_DEPTH_M,
    MIN_WALL_HEIGHT_M,
    MIN_WALL_LENGTH_M,
    MIN_WALL_THICKNESS_M,
)
from buildmind_geometry.topology import (
    analyze_level_topology,
    compute_joined_wall_footprints,
    distance_2d,
    intervals_overlap,
    is_finite_number,
    segments_are_duplicate,
    wall_endpoints,
)


@dataclass(frozen=True)
class GeometryIssue:
    code: str
    severity: str  # "error" | "warning" | "info"
    message: str
    element_id: str | None = None
    element_type: str | None = None
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "severity": self.severity,
            "message": self.message,
            "elementId": self.element_id,
            "elementType": self.element_type,
            "details": self.details,
        }


@dataclass(frozen=True)
class GeometryValidationReport:
    valid: bool
    issues: list[GeometryIssue] = field(default_factory=list)

    @property
    def errors(self) -> list[GeometryIssue]:
        return [i for i in self.issues if i.severity == "error"]

    @property
    def warnings(self) -> list[GeometryIssue]:
        return [i for i in self.issues if i.severity == "warning"]

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "errorCount": len(self.errors),
            "warningCount": len(self.warnings),
            "issues": [i.to_dict() for i in self.issues],
        }


def _get(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _check_material(
    mat_id: Any,
    material_ids: set[str],
    elem_id: str,
    elem_type: str,
    issues: list[GeometryIssue],
) -> None:
    if not mat_id or (material_ids and str(mat_id) not in material_ids):
        issues.append(
            GeometryIssue(
                "INVALID_MATERIAL_REFERENCE",
                "error",
                f"{elem_type.capitalize()} '{elem_id}' references unknown materialId '{mat_id}'.",
                elem_id,
                elem_type,
                {"materialId": mat_id},
            )
        )


def validate_project_geometry(project: Any) -> GeometryValidationReport:
    """Validate coordinates, bounds, references, joins, openings, slabs, columns, beams, stairs."""
    issues: list[GeometryIssue] = []

    levels = _get(project, "levels", []) or []
    materials = _get(project, "materials", []) or []
    elements = _get(project, "elements", {}) or {}
    walls = _get(elements, "walls", []) or []
    openings = _get(elements, "openings", []) or []
    rooms = _get(elements, "rooms", []) or []
    slabs = _get(elements, "slabs", []) or []
    columns = _get(elements, "columns", []) or []
    beams = _get(elements, "beams", []) or []
    stairs = _get(elements, "stairs", []) or []

    level_map: dict[str, Any] = {}
    for lvl in levels:
        lid = _get(lvl, "id")
        if not lid:
            issues.append(
                GeometryIssue(
                    "MISSING_LEVEL_ID", "error", "Level is missing an id.", element_type="level"
                )
            )
            continue
        if lid in level_map:
            issues.append(
                GeometryIssue(
                    "DUPLICATE_ELEMENT_ID", "error", f"Duplicate level id '{lid}'.", lid, "level"
                )
            )
        level_map[str(lid)] = lvl

    level_ids = set(level_map.keys())
    if not level_ids:
        issues.append(
            GeometryIssue("NO_LEVELS_DEFINED", "error", "Project must define at least one level.")
        )

    material_ids: set[str] = {str(_get(m, "id")) for m in materials if _get(m, "id")}
    seen_ids: set[str] = set(level_ids)
    wall_map: dict[str, Any] = {}
    wall_lengths: dict[str, float] = {}

    # 1. Validate walls
    for idx, wall in enumerate(walls):
        wid = _get(wall, "id")
        if not wid:
            issues.append(
                GeometryIssue(
                    "MISSING_ELEMENT_ID",
                    "error",
                    f"Wall at index {idx} missing id.",
                    element_type="wall",
                )
            )
            continue
        wid = str(wid)
        if wid in seen_ids:
            issues.append(
                GeometryIssue(
                    "DUPLICATE_ELEMENT_ID", "error", f"Duplicate element id '{wid}'.", wid, "wall"
                )
            )
        seen_ids.add(wid)

        level_id = _get(wall, "levelId")
        if level_id not in level_ids:
            issues.append(
                GeometryIssue(
                    "INVALID_LEVEL_REFERENCE",
                    "error",
                    f"Wall '{wid}' references missing levelId '{level_id}'.",
                    wid,
                    "wall",
                    {"levelId": level_id},
                )
            )

        _check_material(_get(wall, "materialId"), material_ids, wid, "wall", issues)

        (sx, sy), (ex, ey) = wall_endpoints(wall)
        thickness = _get(wall, "thicknessM")
        height = _get(wall, "heightM")

        if not all(is_finite_number(v) for v in [sx, sy, ex, ey, thickness, height]):
            issues.append(
                GeometryIssue(
                    "NON_FINITE_COORDINATE",
                    "error",
                    f"Wall '{wid}' contains non-finite coordinate or dimension values.",
                    wid,
                    "wall",
                )
            )
            continue

        length = distance_2d(float(sx), float(sy), float(ex), float(ey))
        if length + LINEAR_TOLERANCE_M < MIN_WALL_LENGTH_M:
            issues.append(
                GeometryIssue(
                    "ZERO_OR_SHORT_WALL",
                    "error",
                    (
                        f"Wall '{wid}' length {length:.4f} m is below minimum "
                        f"{MIN_WALL_LENGTH_M:.2f} m."
                    ),
                    wid,
                    "wall",
                    {"lengthM": round(length, 6)},
                )
            )

        min_t = MIN_WALL_THICKNESS_M - LINEAR_TOLERANCE_M
        if not (min_t <= float(thickness) <= MAX_WALL_THICKNESS_M):
            issues.append(
                GeometryIssue(
                    "INVALID_WALL_THICKNESS",
                    "error",
                    (
                        f"Wall '{wid}' thickness {thickness} m is outside "
                        f"[{MIN_WALL_THICKNESS_M}, {MAX_WALL_THICKNESS_M}] m."
                    ),
                    wid,
                    "wall",
                )
            )

        min_h = MIN_WALL_HEIGHT_M - LINEAR_TOLERANCE_M
        if not (min_h <= float(height) <= MAX_WALL_HEIGHT_M):
            issues.append(
                GeometryIssue(
                    "INVALID_WALL_HEIGHT",
                    "error",
                    (
                        f"Wall '{wid}' height {height} m is outside "
                        f"[{MIN_WALL_HEIGHT_M}, {MAX_WALL_HEIGHT_M}] m."
                    ),
                    wid,
                    "wall",
                )
            )

        wall_map[wid] = wall
        wall_lengths[wid] = length

    # 2. Spatial-indexed duplicate & collinear overlap checks + joined footprints per level
    joined_by_wall: dict[str, Any] = {}
    for lid in level_ids:
        topo = analyze_level_topology(walls, lid)
        joined_by_wall.update(compute_joined_wall_footprints(walls, lid))
        for ov in topo.collinear_overlaps:
            if ov.wall_a_id not in wall_map or ov.wall_b_id not in wall_map:
                continue
            (ax1, ay1), (ax2, ay2) = wall_endpoints(wall_map[ov.wall_a_id])
            (bx1, by1), (bx2, by2) = wall_endpoints(wall_map[ov.wall_b_id])
            if segments_are_duplicate(ax1, ay1, ax2, ay2, bx1, by1, bx2, by2):
                issues.append(
                    GeometryIssue(
                        "DUPLICATE_WALL_GEOMETRY",
                        "error",
                        f"Wall '{ov.wall_b_id}' duplicates existing wall '{ov.wall_a_id}'.",
                        ov.wall_b_id,
                        "wall",
                        {"duplicateOf": ov.wall_a_id},
                    )
                )
            else:
                issues.append(
                    GeometryIssue(
                        "OVERLAPPING_WALL_GEOMETRY",
                        "error",
                        (
                            f"Wall '{ov.wall_b_id}' has collinear overlap "
                            f"({ov.overlap_length_m:.3f} m) with wall '{ov.wall_a_id}'."
                        ),
                        ov.wall_b_id,
                        "wall",
                        {"overlapsWith": ov.wall_a_id, "overlapLengthM": ov.overlap_length_m},
                    )
                )

    # 3. Validate hosted openings
    openings_by_wall: dict[str, list[tuple[str, float, float, float, float]]] = {}
    for idx, opening in enumerate(openings):
        oid = _get(opening, "id")
        if not oid:
            issues.append(
                GeometryIssue(
                    "MISSING_ELEMENT_ID",
                    "error",
                    f"Opening at index {idx} missing id.",
                    element_type="opening",
                )
            )
            continue
        oid = str(oid)
        if oid in seen_ids:
            issues.append(
                GeometryIssue(
                    "DUPLICATE_ELEMENT_ID",
                    "error",
                    f"Duplicate element id '{oid}'.",
                    oid,
                    "opening",
                )
            )
        seen_ids.add(oid)

        level_id = _get(opening, "levelId")
        if level_id not in level_ids:
            issues.append(
                GeometryIssue(
                    "INVALID_LEVEL_REFERENCE",
                    "error",
                    f"Opening '{oid}' references missing levelId '{level_id}'.",
                    oid,
                    "opening",
                )
            )

        _check_material(_get(opening, "materialId"), material_ids, oid, "opening", issues)

        host_wall_id = _get(opening, "hostWallId")
        host_wall = wall_map.get(str(host_wall_id))
        if host_wall is None:
            issues.append(
                GeometryIssue(
                    "INVALID_HOST_WALL_REFERENCE",
                    "error",
                    f"Opening '{oid}' references missing hostWallId '{host_wall_id}'.",
                    oid,
                    "opening",
                )
            )
            continue

        if _get(host_wall, "levelId") != level_id:
            issues.append(
                GeometryIssue(
                    "OPENING_LEVEL_MISMATCH",
                    "error",
                    f"Opening '{oid}' level does not match host wall '{host_wall_id}' level.",
                    oid,
                    "opening",
                )
            )

        offset = _get(opening, "offsetAlongWallM")
        width = _get(opening, "widthM")
        height = _get(opening, "heightM")
        sill = _get(opening, "sillHeightM")
        if not all(is_finite_number(v) for v in [offset, width, height, sill]):
            issues.append(
                GeometryIssue(
                    "NON_FINITE_COORDINATE",
                    "error",
                    f"Opening '{oid}' has non-finite numeric values.",
                    oid,
                    "opening",
                )
            )
            continue

        offset_f, width_f, height_f, sill_f = (
            float(offset),
            float(width),
            float(height),
            float(sill),
        )
        if not (MIN_OPENING_WIDTH_M - LINEAR_TOLERANCE_M <= width_f <= MAX_OPENING_WIDTH_M):
            issues.append(
                GeometryIssue(
                    "INVALID_OPENING_WIDTH",
                    "error",
                    f"Opening '{oid}' width {width_f} m is out of bounds.",
                    oid,
                    "opening",
                )
            )
        if not (MIN_OPENING_HEIGHT_M - LINEAR_TOLERANCE_M <= height_f <= MAX_OPENING_HEIGHT_M):
            issues.append(
                GeometryIssue(
                    "INVALID_OPENING_HEIGHT",
                    "error",
                    f"Opening '{oid}' height {height_f} m is out of bounds.",
                    oid,
                    "opening",
                )
            )
        if sill_f < -LINEAR_TOLERANCE_M:
            issues.append(
                GeometryIssue(
                    "NEGATIVE_SILL_HEIGHT",
                    "error",
                    f"Opening '{oid}' sillHeightM cannot be negative.",
                    oid,
                    "opening",
                )
            )

        wall_len = wall_lengths[str(host_wall_id)]
        wall_ht = float(_get(host_wall, "heightM"))
        if offset_f < -LINEAR_TOLERANCE_M or (offset_f + width_f) > (wall_len + LINEAR_TOLERANCE_M):
            issues.append(
                GeometryIssue(
                    "OPENING_OUTSIDE_HOST_WALL",
                    "error",
                    (
                        f"Opening '{oid}' [{offset_f:.3f}, {offset_f + width_f:.3f}] m "
                        f"exceeds wall '{host_wall_id}' ({wall_len:.3f} m)."
                    ),
                    oid,
                    "opening",
                )
            )
        if (sill_f + height_f) > (wall_ht + LINEAR_TOLERANCE_M):
            issues.append(
                GeometryIssue(
                    "OPENING_EXCEEDS_WALL_HEIGHT",
                    "error",
                    f"Opening '{oid}' top exceeds wall '{host_wall_id}' height ({wall_ht:.3f} m).",
                    oid,
                    "opening",
                )
            )

        # Check conflict with joined wall corner/T-junction thickness zone
        joined = joined_by_wall.get(str(host_wall_id))
        if joined is not None and (
            (joined.start_inset_m > 0 and offset_f + LINEAR_TOLERANCE_M < joined.start_inset_m)
            or (
                joined.end_inset_m > 0
                and (offset_f + width_f) - LINEAR_TOLERANCE_M > (wall_len - joined.end_inset_m)
            )
        ):
            issues.append(
                GeometryIssue(
                    "OPENING_JUNCTION_CONFLICT",
                    "error",
                    (
                        f"Opening '{oid}' encroaches into joined wall corner/T-junction zone "
                        f"on wall '{host_wall_id}'."
                    ),
                    oid,
                    "opening",
                )
            )

        existing = openings_by_wall.setdefault(str(host_wall_id), [])
        for other_id, os_, oe_, o_sill, o_top in existing:
            if intervals_overlap(offset_f, offset_f + width_f, os_, oe_) and intervals_overlap(
                sill_f, sill_f + height_f, o_sill, o_top
            ):
                issues.append(
                    GeometryIssue(
                        "OVERLAPPING_OPENINGS",
                        "error",
                        f"Opening '{oid}' overlaps with '{other_id}' on wall '{host_wall_id}'.",
                        oid,
                        "opening",
                        {"overlappingWith": other_id},
                    )
                )
        existing.append((oid, offset_f, offset_f + width_f, sill_f, sill_f + height_f))

    # 4. Validate room polygons
    for idx, room in enumerate(rooms):
        rid = _get(room, "id")
        if not rid:
            issues.append(
                GeometryIssue(
                    "MISSING_ELEMENT_ID",
                    "error",
                    f"Room at index {idx} missing id.",
                    element_type="room",
                )
            )
            continue
        rid = str(rid)
        if rid in seen_ids:
            issues.append(
                GeometryIssue(
                    "DUPLICATE_ELEMENT_ID", "error", f"Duplicate element id '{rid}'.", rid, "room"
                )
            )
        seen_ids.add(rid)

        level_id = _get(room, "levelId")
        if level_id not in level_ids:
            issues.append(
                GeometryIssue(
                    "INVALID_LEVEL_REFERENCE",
                    "error",
                    f"Room '{rid}' references missing levelId '{level_id}'.",
                    rid,
                    "room",
                )
            )

        boundary = _get(room, "polygon", []) or []
        if len(boundary) < 3:
            issues.append(
                GeometryIssue(
                    "INVALID_ROOM_POLYGON",
                    "error",
                    f"Room '{rid}' polygon must contain at least 3 vertices.",
                    rid,
                    "room",
                )
            )
            continue

        coords: list[tuple[float, float]] = []
        valid_coords = True
        for pt in boundary:
            px, py = _get(pt, "x"), _get(pt, "y")
            if not (is_finite_number(px) and is_finite_number(py)):
                valid_coords = False
                break
            coords.append((float(px), float(py)))

        if not valid_coords:
            issues.append(
                GeometryIssue(
                    "NON_FINITE_COORDINATE",
                    "error",
                    f"Room '{rid}' polygon contains non-finite coordinates.",
                    rid,
                    "room",
                )
            )
            continue

        poly = Polygon(coords)
        if not poly.is_valid or poly.area < MIN_ROOM_AREA_SQM:
            issues.append(
                GeometryIssue(
                    "INVALID_ROOM_POLYGON",
                    "error",
                    (
                        f"Room '{rid}' polygon is self-intersecting or degenerate "
                        f"(area={poly.area:.4f} sqm)."
                    ),
                    rid,
                    "room",
                )
            )

    # 5. Validate slabs (boundary polygon, thickness, duplicates/overlaps)
    slabs_by_level: dict[str, list[tuple[str, float, Polygon]]] = {}
    for idx, slab in enumerate(slabs):
        sid = _get(slab, "id")
        if not sid:
            issues.append(
                GeometryIssue(
                    "MISSING_ELEMENT_ID",
                    "error",
                    f"Slab at index {idx} missing id.",
                    element_type="slab",
                )
            )
            continue
        sid = str(sid)
        if sid in seen_ids:
            issues.append(
                GeometryIssue(
                    "DUPLICATE_ELEMENT_ID", "error", f"Duplicate element id '{sid}'.", sid, "slab"
                )
            )
        seen_ids.add(sid)

        level_id = _get(slab, "levelId")
        if level_id not in level_ids:
            issues.append(
                GeometryIssue(
                    "INVALID_LEVEL_REFERENCE",
                    "error",
                    f"Slab '{sid}' references missing levelId '{level_id}'.",
                    sid,
                    "slab",
                )
            )
        _check_material(_get(slab, "materialId"), material_ids, sid, "slab", issues)

        thickness = _get(slab, "thicknessM", 0.15)
        elev_offset = _get(slab, "elevationOffsetM", 0.0)
        if not (is_finite_number(thickness) and is_finite_number(elev_offset)):
            issues.append(
                GeometryIssue(
                    "NON_FINITE_COORDINATE",
                    "error",
                    f"Slab '{sid}' has non-finite values.",
                    sid,
                    "slab",
                )
            )
            continue
        if not (
            MIN_SLAB_THICKNESS_M - LINEAR_TOLERANCE_M <= float(thickness) <= MAX_SLAB_THICKNESS_M
        ):
            issues.append(
                GeometryIssue(
                    "INVALID_SLAB_THICKNESS",
                    "error",
                    f"Slab '{sid}' thickness {thickness} m is out of bounds.",
                    sid,
                    "slab",
                )
            )

        boundary = _get(slab, "polygon", []) or []
        if len(boundary) < 3:
            issues.append(
                GeometryIssue(
                    "INVALID_SLAB_POLYGON",
                    "error",
                    f"Slab '{sid}' polygon must have at least 3 vertices.",
                    sid,
                    "slab",
                )
            )
            continue
        coords = []
        valid_coords = True
        for pt in boundary:
            px, py = _get(pt, "x"), _get(pt, "y")
            if not (is_finite_number(px) and is_finite_number(py)):
                valid_coords = False
                break
            coords.append((float(px), float(py)))
        if not valid_coords:
            issues.append(
                GeometryIssue(
                    "NON_FINITE_COORDINATE",
                    "error",
                    f"Slab '{sid}' contains non-finite coords.",
                    sid,
                    "slab",
                )
            )
            continue
        poly = Polygon(coords)
        if not poly.is_valid or poly.area < MIN_SLAB_AREA_SQM:
            issues.append(
                GeometryIssue(
                    "INVALID_SLAB_POLYGON",
                    "error",
                    f"Slab '{sid}' polygon is self-intersecting or below minimum area.",
                    sid,
                    "slab",
                )
            )
            continue

        if level_id in level_ids:
            existing_slabs = slabs_by_level.setdefault(str(level_id), [])
            for other_sid, other_off, other_poly in existing_slabs:
                if abs(float(elev_offset) - other_off) <= 0.05:
                    inter_area = poly.intersection(other_poly).area
                    if inter_area > 0.01:
                        issues.append(
                            GeometryIssue(
                                "OVERLAPPING_SLABS",
                                "error",
                                f"Slab '{sid}' overlaps existing slab '{other_sid}' "
                                f"({inter_area:.2f} sqm).",
                                sid,
                                "slab",
                                {"overlapsWith": other_sid},
                            )
                        )
            existing_slabs.append((sid, float(elev_offset), poly))

    # 6. Validate columns
    for idx, col in enumerate(columns):
        cid = _get(col, "id")
        if not cid:
            issues.append(
                GeometryIssue(
                    "MISSING_ELEMENT_ID",
                    "error",
                    f"Column at index {idx} missing id.",
                    element_type="column",
                )
            )
            continue
        cid = str(cid)
        if cid in seen_ids:
            issues.append(
                GeometryIssue(
                    "DUPLICATE_ELEMENT_ID", "error", f"Duplicate element id '{cid}'.", cid, "column"
                )
            )
        seen_ids.add(cid)

        level_id = _get(col, "levelId")
        if level_id not in level_ids:
            issues.append(
                GeometryIssue(
                    "INVALID_LEVEL_REFERENCE",
                    "error",
                    f"Column '{cid}' references missing levelId '{level_id}'.",
                    cid,
                    "column",
                )
            )
        _check_material(_get(col, "materialId"), material_ids, cid, "column", issues)

        pos = _get(col, "position")
        px, py = _get(pos, "x"), _get(pos, "y")
        w_m = _get(col, "widthM", 0.3)
        d_m = _get(col, "depthM", 0.3)
        diam = _get(col, "diameterM")
        h_m = _get(col, "heightM", 3.0)
        rot = _get(col, "rotationDeg", 0.0)
        nums = [px, py, w_m, d_m, h_m, rot] + ([diam] if diam is not None else [])
        if not all(is_finite_number(v) for v in nums):
            issues.append(
                GeometryIssue(
                    "NON_FINITE_COORDINATE",
                    "error",
                    f"Column '{cid}' has non-finite values.",
                    cid,
                    "column",
                )
            )
            continue
        if not (MIN_COLUMN_DIM_M <= float(w_m) <= MAX_COLUMN_DIM_M) or not (
            MIN_COLUMN_DIM_M <= float(d_m) <= MAX_COLUMN_DIM_M
        ):
            issues.append(
                GeometryIssue(
                    "INVALID_COLUMN_DIMENSIONS",
                    "error",
                    f"Column '{cid}' width/depth out of bounds.",
                    cid,
                    "column",
                )
            )
        if diam is not None and not (MIN_COLUMN_DIM_M <= float(diam) <= MAX_COLUMN_DIM_M):
            issues.append(
                GeometryIssue(
                    "INVALID_COLUMN_DIMENSIONS",
                    "error",
                    f"Column '{cid}' diameter out of bounds.",
                    cid,
                    "column",
                )
            )
        if not (MIN_COLUMN_HEIGHT_M <= float(h_m) <= MAX_COLUMN_HEIGHT_M):
            issues.append(
                GeometryIssue(
                    "INVALID_COLUMN_HEIGHT",
                    "error",
                    f"Column '{cid}' height out of bounds.",
                    cid,
                    "column",
                )
            )

    # 7. Validate beams
    for idx, beam in enumerate(beams):
        bid = _get(beam, "id")
        if not bid:
            issues.append(
                GeometryIssue(
                    "MISSING_ELEMENT_ID",
                    "error",
                    f"Beam at index {idx} missing id.",
                    element_type="beam",
                )
            )
            continue
        bid = str(bid)
        if bid in seen_ids:
            issues.append(
                GeometryIssue(
                    "DUPLICATE_ELEMENT_ID", "error", f"Duplicate element id '{bid}'.", bid, "beam"
                )
            )
        seen_ids.add(bid)

        level_id = _get(beam, "levelId")
        if level_id not in level_ids:
            issues.append(
                GeometryIssue(
                    "INVALID_LEVEL_REFERENCE",
                    "error",
                    f"Beam '{bid}' references missing levelId '{level_id}'.",
                    bid,
                    "beam",
                )
            )
        _check_material(_get(beam, "materialId"), material_ids, bid, "beam", issues)

        start = _get(beam, "start")
        end = _get(beam, "end")
        sx, sy, ex, ey = _get(start, "x"), _get(start, "y"), _get(end, "x"), _get(end, "y")
        w_m = _get(beam, "widthM", 0.23)
        d_m = _get(beam, "depthM", 0.45)
        elev = _get(beam, "elevationM", 3.0)
        if not all(is_finite_number(v) for v in [sx, sy, ex, ey, w_m, d_m, elev]):
            issues.append(
                GeometryIssue(
                    "NON_FINITE_COORDINATE",
                    "error",
                    f"Beam '{bid}' has non-finite values.",
                    bid,
                    "beam",
                )
            )
            continue
        blen = distance_2d(float(sx), float(sy), float(ex), float(ey))
        if blen + LINEAR_TOLERANCE_M < MIN_BEAM_LENGTH_M:
            issues.append(
                GeometryIssue(
                    "ZERO_OR_SHORT_BEAM",
                    "error",
                    f"Beam '{bid}' length {blen:.4f} m is too short.",
                    bid,
                    "beam",
                )
            )
        if not (MIN_BEAM_DIM_M <= float(w_m) <= MAX_BEAM_DIM_M) or not (
            MIN_BEAM_DIM_M <= float(d_m) <= MAX_BEAM_DIM_M
        ):
            issues.append(
                GeometryIssue(
                    "INVALID_BEAM_DIMENSIONS",
                    "error",
                    f"Beam '{bid}' width/depth out of bounds.",
                    bid,
                    "beam",
                )
            )
        if float(elev) + LINEAR_TOLERANCE_M < float(d_m):
            issues.append(
                GeometryIssue(
                    "INVALID_BEAM_ELEVATION",
                    "error",
                    f"Beam '{bid}' top elevation ({elev} m) is lower than its depth ({d_m} m).",
                    bid,
                    "beam",
                )
            )

    # 8. Validate preliminary stairs
    for idx, stair in enumerate(stairs):
        stid = _get(stair, "id")
        if not stid:
            issues.append(
                GeometryIssue(
                    "MISSING_ELEMENT_ID",
                    "error",
                    f"Stair at index {idx} missing id.",
                    element_type="stair",
                )
            )
            continue
        stid = str(stid)
        if stid in seen_ids:
            issues.append(
                GeometryIssue(
                    "DUPLICATE_ELEMENT_ID",
                    "error",
                    f"Duplicate element id '{stid}'.",
                    stid,
                    "stair",
                )
            )
        seen_ids.add(stid)

        level_id = _get(stair, "levelId")
        if level_id not in level_ids:
            issues.append(
                GeometryIssue(
                    "INVALID_LEVEL_REFERENCE",
                    "error",
                    f"Stair '{stid}' references missing levelId '{level_id}'.",
                    stid,
                    "stair",
                )
            )
        dest_id = _get(stair, "destinationLevelId")
        if dest_id is not None:
            if dest_id not in level_ids:
                issues.append(
                    GeometryIssue(
                        "INVALID_DESTINATION_LEVEL",
                        "error",
                        f"Stair '{stid}' references missing destinationLevelId '{dest_id}'.",
                        stid,
                        "stair",
                    )
                )
            elif level_id in level_map:
                src_elev = float(_get(level_map[str(level_id)], "elevationM", 0.0))
                dst_elev = float(_get(level_map[str(dest_id)], "elevationM", 0.0))
                if dst_elev <= src_elev + LINEAR_TOLERANCE_M:
                    issues.append(
                        GeometryIssue(
                            "INVALID_DESTINATION_LEVEL",
                            "error",
                            f"Stair '{stid}' destination level elevation must exceed "
                            f"source level elevation.",
                            stid,
                            "stair",
                        )
                    )

        _check_material(_get(stair, "materialId"), material_ids, stid, "stair", issues)

        start = _get(stair, "start")
        sx, sy = _get(start, "x"), _get(start, "y")
        dir_deg = _get(stair, "directionDeg", 0.0)
        w_m = _get(stair, "widthM", 1.0)
        rise_m = _get(stair, "totalRiseM", 3.0)
        risers = _get(stair, "riserCount", 16)
        tread_m = _get(stair, "treadDepthM", 0.25)
        landing_m = _get(stair, "landingLengthM", 0.0)
        if not all(
            is_finite_number(v) for v in [sx, sy, dir_deg, w_m, rise_m, tread_m, landing_m]
        ) or not isinstance(risers, int):
            issues.append(
                GeometryIssue(
                    "NON_FINITE_COORDINATE",
                    "error",
                    f"Stair '{stid}' has invalid numeric fields.",
                    stid,
                    "stair",
                )
            )
            continue

        if not (MIN_STAIR_WIDTH_M <= float(w_m) <= MAX_STAIR_WIDTH_M):
            issues.append(
                GeometryIssue(
                    "INVALID_STAIR_DIMENSIONS",
                    "error",
                    f"Stair '{stid}' width out of bounds.",
                    stid,
                    "stair",
                )
            )
        if not (MIN_STAIR_RISE_M <= float(rise_m) <= MAX_STAIR_RISE_M):
            issues.append(
                GeometryIssue(
                    "INVALID_STAIR_DIMENSIONS",
                    "error",
                    f"Stair '{stid}' total rise out of bounds.",
                    stid,
                    "stair",
                )
            )
        if not (MIN_STAIR_RISER_COUNT <= risers <= MAX_STAIR_RISER_COUNT):
            issues.append(
                GeometryIssue(
                    "INVALID_STAIR_DIMENSIONS",
                    "error",
                    f"Stair '{stid}' riserCount out of bounds.",
                    stid,
                    "stair",
                )
            )
        if not (MIN_TREAD_DEPTH_M <= float(tread_m) <= MAX_TREAD_DEPTH_M):
            issues.append(
                GeometryIssue(
                    "INVALID_STAIR_DIMENSIONS",
                    "error",
                    f"Stair '{stid}' tread depth out of bounds.",
                    stid,
                    "stair",
                )
            )
        riser_h = float(rise_m) / risers
        if not (MIN_RISER_HEIGHT_M <= riser_h <= MAX_RISER_HEIGHT_M):
            issues.append(
                GeometryIssue(
                    "INVALID_STAIR_RISER_PROPORTION",
                    "error",
                    f"Stair '{stid}' computed riser height {riser_h:.3f} m is outside "
                    f"[{MIN_RISER_HEIGHT_M}, {MAX_RISER_HEIGHT_M}] m.",
                    stid,
                    "stair",
                )
            )

    return GeometryValidationReport(
        valid=not any(i.severity == "error" for i in issues),
        issues=issues,
    )
