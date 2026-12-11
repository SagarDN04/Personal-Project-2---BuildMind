"""Deterministic Shapely room detection and explicit centerline vs. clear area calculation."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any

from shapely.geometry import LineString, MultiPolygon, Point, Polygon
from shapely.ops import nearest_points, polygonize, unary_union

from buildmind_geometry.constants import (
    LINEAR_TOLERANCE_M,
    MIN_ROOM_AREA_SQM,
    SNAP_TOLERANCE_M,
)
from buildmind_geometry.topology import (
    is_finite_number,
    points_coincident,
    wall_endpoints,
    wall_footprint_polygon,
)


def _get(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


@dataclass(frozen=True)
class DetectedRoom:
    id: str
    level_id: str
    name: str
    room_type: str
    polygon: list[dict[str, float]]  # Centerline boundary polygon
    clear_polygon: list[dict[str, float]]  # Clear internal usable boundary
    centerline_area_sqm: float
    centerline_perimeter_m: float
    clear_area_sqm: float
    clear_perimeter_m: float
    wall_ids: list[str]
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_canonical_room(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "type": "room",
            "levelId": self.level_id,
            "name": self.name,
            "polygon": self.polygon,
            "metadata": {
                **self.metadata,
                "roomType": self.room_type,
                "areaConvention": "centerline_and_clear",
                "centerlineAreaSqm": self.centerline_area_sqm,
                "centerlinePerimeterM": self.centerline_perimeter_m,
                "clearAreaSqm": self.clear_area_sqm,
                "clearPerimeterM": self.clear_perimeter_m,
                "clearPolygon": self.clear_polygon,
                "wallIds": self.wall_ids,
            },
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "levelId": self.level_id,
            "name": self.name,
            "roomType": self.room_type,
            "polygon": self.polygon,
            "clearPolygon": self.clear_polygon,
            "centerlineAreaSqm": self.centerline_area_sqm,
            "centerlinePerimeterM": self.centerline_perimeter_m,
            "clearAreaSqm": self.clear_area_sqm,
            "clearPerimeterM": self.clear_perimeter_m,
            "wallIds": self.wall_ids,
            "metadata": self.metadata,
        }


@dataclass(frozen=True)
class RoomDetectionResult:
    level_id: str
    rooms: list[DetectedRoom] = field(default_factory=list)
    gross_area_sqm: float = 0.0
    unclosed_wall_ids: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "levelId": self.level_id,
            "rooms": [r.to_dict() for r in self.rooms],
            "grossAreaSqm": self.gross_area_sqm,
            "unclosedWallIds": self.unclosed_wall_ids,
        }


def _normalize_endpoints_for_noding(
    wall_lines: list[tuple[str, LineString]],
) -> list[tuple[str, LineString]]:
    """Snap nearby endpoints and T-junction touches within SNAP_TOLERANCE_M before noding."""
    anchors: list[tuple[float, float]] = []
    endpoints_list: list[tuple[str, tuple[float, float], tuple[float, float]]] = []

    for wid, line in wall_lines:
        p0 = (float(line.coords[0][0]), float(line.coords[0][1]))
        p1 = (float(line.coords[-1][0]), float(line.coords[-1][1]))
        snapped_pts: list[tuple[float, float]] = []
        for px, py in (p0, p1):
            found = None
            for ax, ay in anchors:
                if points_coincident(px, py, ax, ay, SNAP_TOLERANCE_M):
                    found = (ax, ay)
                    break
            if found is None:
                anchors.append((px, py))
                found = (px, py)
            snapped_pts.append(found)
        endpoints_list.append((wid, snapped_pts[0], snapped_pts[1]))

    # Snap endpoints that lie within SNAP_TOLERANCE_M of another wall's interior
    base_lines = [(wid, LineString([s, e])) for wid, s, e in endpoints_list]
    adjusted: list[tuple[str, LineString]] = []
    for i, (wid, s, e) in enumerate(endpoints_list):
        new_s, new_e = s, e
        for j, (_, other_line) in enumerate(base_lines):
            if i == j:
                continue
            for idx_pt, pt_xy in ((0, new_s), (1, new_e)):
                p = Point(pt_xy)
                if other_line.distance(p) <= SNAP_TOLERANCE_M:
                    _, proj = nearest_points(p, other_line)
                    proj_xy = (float(proj.x), float(proj.y))
                    if idx_pt == 0:
                        new_s = proj_xy
                    else:
                        new_e = proj_xy
        adjusted.append((wid, LineString([new_s, new_e])))
    return adjusted


def _poly_to_points(poly: Polygon) -> list[dict[str, float]]:
    return [
        {"x": round(float(x), 6), "y": round(float(y), 6)}
        for x, y in poly.exterior.coords[:-1]
    ]


def _existing_room_polygon(room: Any) -> Polygon | None:
    pts = _get(room, "polygon", []) or []
    if len(pts) < 3:
        return None
    coords = [(float(_get(p, "x")), float(_get(p, "y"))) for p in pts]
    poly = Polygon(coords)
    return poly if poly.is_valid and not poly.is_empty else None


def detect_rooms_for_level(
    walls: list[Any],
    existing_rooms: list[Any],
    level_id: str,
) -> RoomDetectionResult:
    """Detect closed room polygons on a level using Shapely unary_union + polygonize."""
    level_walls = [w for w in walls if _get(w, "levelId") == level_id]
    raw_lines: list[tuple[str, LineString]] = []
    footprints: list[Polygon] = []

    for wall in level_walls:
        wid = str(_get(wall, "id"))
        (sx, sy), (ex, ey) = wall_endpoints(wall)
        if not all(is_finite_number(v) for v in (sx, sy, ex, ey)):
            continue
        line = LineString([(sx, sy), (ex, ey)])
        if line.length <= LINEAR_TOLERANCE_M:
            continue
        raw_lines.append((wid, line))
        fp = wall_footprint_polygon(wall)
        if not fp.is_empty and fp.is_valid:
            footprints.append(fp)

    if len(raw_lines) < 3:
        return RoomDetectionResult(
            level_id=level_id,
            rooms=[],
            gross_area_sqm=0.0,
            unclosed_wall_ids=[wid for wid, _ in raw_lines],
        )

    snapped = _normalize_endpoints_for_noding(raw_lines)
    noded = unary_union([line for _, line in snapped])
    raw_polys = [p for p in polygonize(noded) if p.is_valid and p.area >= MIN_ROOM_AREA_SQM]

    # Sort deterministically by centroid (y ascending, x ascending)
    raw_polys.sort(key=lambda p: (round(p.centroid.y, 4), round(p.centroid.x, 4)))

    wall_union = unary_union(footprints).buffer(0) if footprints else Polygon()

    # Track walls participating in any closed boundary
    closed_wall_ids: set[str] = set()
    level_existing = [r for r in existing_rooms if _get(r, "levelId") == level_id]
    used_existing_ids: set[str] = set()
    detected_rooms: list[DetectedRoom] = []

    for idx, poly in enumerate(raw_polys):
        boundary = poly.boundary
        participating_walls: list[str] = []
        for wid, line in snapped:
            shared = boundary.intersection(line)
            if not shared.is_empty and shared.length > LINEAR_TOLERANCE_M:
                participating_walls.append(wid)
                closed_wall_ids.add(wid)

        # Clear internal area = centerline polygon minus wall footprints
        clear_geom = poly.difference(wall_union) if not wall_union.is_empty else poly
        clear_area = round(float(clear_geom.area), 4)
        clear_perim = round(float(clear_geom.length), 4)
        clear_poly_obj: Polygon | None = None
        if isinstance(clear_geom, Polygon) and not clear_geom.is_empty:
            clear_poly_obj = clear_geom
        elif isinstance(clear_geom, MultiPolygon) and len(clear_geom.geoms) > 0:
            clear_poly_obj = max(clear_geom.geoms, key=lambda g: g.area)

        # Match existing room metadata via highest IoU (>= 0.5) or centroid containment
        matched_room = None
        best_iou = 0.0
        for er in level_existing:
            eid = str(_get(er, "id"))
            if eid in used_existing_ids:
                continue
            epoly = _existing_room_polygon(er)
            if epoly is None:
                continue
            union_area = poly.union(epoly).area
            iou = (poly.intersection(epoly).area / union_area) if union_area > 0 else 0.0
            if iou >= 0.5 and iou > best_iou:
                best_iou = iou
                matched_room = er

        if matched_room is None:
            for er in level_existing:
                eid = str(_get(er, "id"))
                if eid in used_existing_ids:
                    continue
                epoly = _existing_room_polygon(er)
                if epoly is not None and poly.contains(epoly.centroid):
                    matched_room = er
                    break

        if matched_room is not None:
            room_id = str(_get(matched_room, "id"))
            used_existing_ids.add(room_id)
            room_name = str(_get(matched_room, "name", f"Room {idx + 1}"))
            meta = dict(_get(matched_room, "metadata", {}) or {})
            room_type = str(meta.get("roomType", "custom"))
        else:
            cx_str = f"{level_id}:{poly.centroid.x:.3f}:{poly.centroid.y:.3f}:{poly.area:.3f}"
            digest = hashlib.sha1(cx_str.encode("utf-8")).hexdigest()[:10]
            room_id = f"room-{digest}"
            room_name = f"Room {idx + 1}"
            room_type = "custom"
            meta = {}

        # Remove derived fields from custom metadata copy so they refresh cleanly
        for derived_key in (
            "areaConvention",
            "centerlineAreaSqm",
            "centerlinePerimeterM",
            "clearAreaSqm",
            "clearPerimeterM",
            "clearPolygon",
            "wallIds",
            "roomType",
        ):
            meta.pop(derived_key, None)

        detected_rooms.append(
            DetectedRoom(
                id=room_id,
                level_id=level_id,
                name=room_name,
                room_type=room_type,
                polygon=_poly_to_points(poly),
                clear_polygon=_poly_to_points(clear_poly_obj) if clear_poly_obj else [],
                centerline_area_sqm=round(float(poly.area), 4),
                centerline_perimeter_m=round(float(poly.length), 4),
                clear_area_sqm=clear_area,
                clear_perimeter_m=clear_perim,
                wall_ids=sorted(participating_walls),
                metadata=meta,
            )
        )

    gross_area = 0.0
    if raw_polys:
        gross_geom = (
            unary_union([*raw_polys, wall_union])
            if not wall_union.is_empty
            else unary_union(raw_polys)
        )
        gross_area = round(float(gross_geom.area), 4)

    unclosed = [wid for wid, _ in snapped if wid not in closed_wall_ids]
    return RoomDetectionResult(
        level_id=level_id,
        rooms=detected_rooms,
        gross_area_sqm=gross_area,
        unclosed_wall_ids=unclosed,
    )
