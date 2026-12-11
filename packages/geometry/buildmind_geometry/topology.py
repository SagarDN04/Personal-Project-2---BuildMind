"""Tolerance-aware 2D primitives, STRtree topology analysis, and mitered wall joins."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from shapely.geometry import LineString, Point, Polygon
from shapely.strtree import STRtree

from buildmind_geometry.constants import LINEAR_TOLERANCE_M, SNAP_TOLERANCE_M


def is_finite_number(value: Any) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool) and math.isfinite(value)


def approx_equal(a: float, b: float, tol: float = LINEAR_TOLERANCE_M) -> bool:
    return math.isclose(a, b, rel_tol=0.0, abs_tol=tol)


def distance_2d(x1: float, y1: float, x2: float, y2: float) -> float:
    return math.hypot(x2 - x1, y2 - y1)


def points_coincident(
    x1: float, y1: float, x2: float, y2: float, tol: float = LINEAR_TOLERANCE_M
) -> bool:
    return math.hypot(x2 - x1, y2 - y1) <= tol


def segments_are_duplicate(
    ax1: float,
    ay1: float,
    ax2: float,
    ay2: float,
    bx1: float,
    by1: float,
    bx2: float,
    by2: float,
    tol: float = LINEAR_TOLERANCE_M,
) -> bool:
    same = points_coincident(ax1, ay1, bx1, by1, tol) and points_coincident(ax2, ay2, bx2, by2, tol)
    rev = points_coincident(ax1, ay1, bx2, by2, tol) and points_coincident(ax2, ay2, bx1, by1, tol)
    return same or rev


def intervals_overlap(
    start_a: float,
    end_a: float,
    start_b: float,
    end_b: float,
    tol: float = LINEAR_TOLERANCE_M,
) -> bool:
    return (min(end_a, end_b) - max(start_a, start_b)) > tol


def _get(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def wall_endpoints(wall: Any) -> tuple[tuple[float, float], tuple[float, float]]:
    start = _get(wall, "start")
    end = _get(wall, "end")
    return (float(_get(start, "x")), float(_get(start, "y"))), (
        float(_get(end, "x")),
        float(_get(end, "y")),
    )


def wall_footprint_polygon(wall: Any) -> Polygon:
    """Build basic flat-cap rectangular wall footprint polygon from centerline and thicknessM."""
    (sx, sy), (ex, ey) = wall_endpoints(wall)
    thickness = float(_get(wall, "thicknessM", 0.23))
    dx, dy = ex - sx, ey - sy
    length = math.hypot(dx, dy)
    if length <= LINEAR_TOLERANCE_M:
        return Polygon()
    nx, ny = -dy / length, dx / length
    hw = thickness / 2.0
    coords = [
        (sx + nx * hw, sy + ny * hw),
        (ex + nx * hw, ey + ny * hw),
        (ex - nx * hw, ey - ny * hw),
        (sx - nx * hw, sy - ny * hw),
    ]
    return Polygon(coords)


def _intersect_infinite_lines(
    p1: tuple[float, float],
    d1: tuple[float, float],
    p2: tuple[float, float],
    d2: tuple[float, float],
) -> tuple[float, float] | None:
    """Intersect line p1 + t*d1 with line p2 + u*d2."""
    det = d1[0] * (-d2[1]) - d1[1] * (-d2[0])
    if abs(det) < 1e-6:
        return None
    rhs_x = p2[0] - p1[0]
    rhs_y = p2[1] - p1[1]
    t = (rhs_x * (-d2[1]) - rhs_y * (-d2[0])) / det
    return (p1[0] + t * d1[0], p1[1] + t * d1[1])


@dataclass(frozen=True)
class JoinedWallGeometry:
    wall_id: str
    polygon: Polygon
    start_inset_m: float
    end_inset_m: float


def compute_joined_wall_footprints(
    walls: list[Any], level_id: str
) -> dict[str, JoinedWallGeometry]:
    """Compute mitered corner and T-junction trimmed wall footprints on a level.

    - L-corners (2 non-collinear walls meeting at an endpoint within SNAP_TOLERANCE_M):
      Intersects inner and outer offset edges for seamless mitered corners even with mixed
      wall thicknesses (clamped for extreme acute angles < ~14.5 deg).
    - T-junctions (endpoint ending on interior of another wall):
      Trims ending wall face cleanly against host wall's nearest offset face.
    """
    level_walls = [w for w in walls if _get(w, "levelId") == level_id]
    wall_infos: list[dict[str, Any]] = []
    for w in level_walls:
        wid = str(_get(w, "id"))
        (sx, sy), (ex, ey) = wall_endpoints(w)
        if not all(is_finite_number(v) for v in (sx, sy, ex, ey)):
            continue
        dx, dy = ex - sx, ey - sy
        length = math.hypot(dx, dy)
        if length <= LINEAR_TOLERANCE_M:
            continue
        ux, uy = dx / length, dy / length
        nx, ny = -uy, ux
        hw = float(_get(w, "thicknessM", 0.23)) / 2.0
        wall_infos.append(
            {
                "id": wid,
                "wall": w,
                "start": (sx, sy),
                "end": (ex, ey),
                "u": (ux, uy),
                "n": (nx, ny),
                "hw": hw,
                "len": length,
                "line": LineString([(sx, sy), (ex, ey)]),
            }
        )

    results: dict[str, JoinedWallGeometry] = {}
    if not wall_infos:
        return results

    tree = STRtree([info["line"] for info in wall_infos])

    for i, info in enumerate(wall_infos):
        ux, uy = info["u"]
        nx, ny = info["n"]
        hw = info["hw"]
        sx, sy = info["start"]
        ex, ey = info["end"]

        # Default flat-cap vertices: left_start, left_end, right_end, right_start
        ls = (sx + nx * hw, sy + ny * hw)
        le = (ex + nx * hw, ey + ny * hw)
        re = (ex - nx * hw, ey - ny * hw)
        rs = (sx - nx * hw, sy - ny * hw)
        start_inset = 0.0
        end_inset = 0.0

        # Query spatial neighbors within SNAP_TOLERANCE_M + max thickness margin
        cand_indices = tree.query(info["line"].buffer(2.5))

        for end_idx, (pt, out_dir) in (
            (0, ((sx, sy), (ux, uy))),
            (1, ((ex, ey), (-ux, -uy))),
        ):
            # 1. Check endpoint-to-endpoint corner neighbors
            ep_neighbors: list[tuple[dict[str, Any], tuple[float, float]]] = []
            t_host: dict[str, Any] | None = None

            for j in cand_indices:
                if int(j) == i:
                    continue
                other = wall_infos[int(j)]
                if points_coincident(
                    pt[0], pt[1], other["start"][0], other["start"][1], SNAP_TOLERANCE_M
                ):
                    ep_neighbors.append((other, other["u"]))
                elif points_coincident(
                    pt[0], pt[1], other["end"][0], other["end"][1], SNAP_TOLERANCE_M
                ):
                    ep_neighbors.append((other, (-other["u"][0], -other["u"][1])))
                elif other["line"].distance(Point(pt)) <= SNAP_TOLERANCE_M:
                    t_host = other

            if len(ep_neighbors) == 1:
                other, other_out = ep_neighbors[0]
                cross = out_dir[0] * other_out[1] - out_dir[1] * other_out[0]
                if abs(cross) > 0.25:
                    # Miter left & right offset edges independently
                    n_self_left = (nx, ny)
                    # Determine side of other matching self-left vs self-right
                    n_other_a = other["n"]
                    n_other_b = (-other["n"][0], -other["n"][1])

                    # For self-left line, pick normal of other pointing into same half-plane
                    # relative to corner bisector: dot(n_other, other_out) == 0, pick one so both
                    # edges lie on inner or outer side consistently.
                    dot_self_to_other = (
                        n_self_left[0] * other_out[0] + n_self_left[1] * other_out[1]
                    )
                    dot_a_to_self = n_other_a[0] * out_dir[0] + n_other_a[1] * out_dir[1]
                    if (dot_self_to_other >= 0 and dot_a_to_self >= 0) or (
                        dot_self_to_other < 0 and dot_a_to_self < 0
                    ):
                        n_other_for_left = n_other_a
                        n_other_for_right = n_other_b
                    else:
                        n_other_for_left = n_other_b
                        n_other_for_right = n_other_a

                    p_self_l = (pt[0] + nx * hw, pt[1] + ny * hw)
                    p_other_l = (
                        pt[0] + n_other_for_left[0] * other["hw"],
                        pt[1] + n_other_for_left[1] * other["hw"],
                    )
                    m_left = _intersect_infinite_lines(p_self_l, (ux, uy), p_other_l, other["u"])

                    p_self_r = (pt[0] - nx * hw, pt[1] - ny * hw)
                    p_other_r = (
                        pt[0] + n_other_for_right[0] * other["hw"],
                        pt[1] + n_other_for_right[1] * other["hw"],
                    )
                    m_right = _intersect_infinite_lines(p_self_r, (ux, uy), p_other_r, other["u"])

                    if m_left and m_right:
                        max_reach = max(hw, other["hw"]) * 4.0
                        if (
                            distance_2d(pt[0], pt[1], m_left[0], m_left[1]) <= max_reach
                            and distance_2d(pt[0], pt[1], m_right[0], m_right[1]) <= max_reach
                        ):
                            if end_idx == 0:
                                ls, rs = m_left, m_right
                                start_inset = max(0.0, min(other["hw"], info["len"] * 0.25))
                            else:
                                le, re = m_left, m_right
                                end_inset = max(0.0, min(other["hw"], info["len"] * 0.25))
            elif len(ep_neighbors) == 0 and t_host is not None:
                # T-junction butt trim against host wall face
                hn = t_host["n"]
                if hn[0] * out_dir[0] + hn[1] * out_dir[1] < 0:
                    hn = (-hn[0], -hn[1])
                face_pt = (pt[0] + hn[0] * t_host["hw"], pt[1] + hn[1] * t_host["hw"])
                p_self_l = (pt[0] + nx * hw, pt[1] + ny * hw)
                p_self_r = (pt[0] - nx * hw, pt[1] - ny * hw)
                t_left = _intersect_infinite_lines(p_self_l, (ux, uy), face_pt, t_host["u"])
                t_right = _intersect_infinite_lines(p_self_r, (ux, uy), face_pt, t_host["u"])
                if t_left and t_right:
                    d_l = (t_left[0] - pt[0]) * out_dir[0] + (t_left[1] - pt[1]) * out_dir[1]
                    d_r = (t_right[0] - pt[0]) * out_dir[0] + (t_right[1] - pt[1]) * out_dir[1]
                    if 0 <= d_l < info["len"] * 0.8 and 0 <= d_r < info["len"] * 0.8:
                        if end_idx == 0:
                            ls, rs = t_left, t_right
                            start_inset = max(d_l, d_r)
                        else:
                            le, re = t_left, t_right
                            end_inset = max(d_l, d_r)

        poly = Polygon([ls, le, re, rs])
        if not poly.is_valid or poly.area <= 1e-6:
            poly = wall_footprint_polygon(info["wall"])
            start_inset, end_inset = 0.0, 0.0

        results[info["id"]] = JoinedWallGeometry(
            wall_id=info["id"],
            polygon=poly,
            start_inset_m=round(start_inset, 6),
            end_inset_m=round(end_inset, 6),
        )

    return results


@dataclass(frozen=True)
class TopologyJunction:
    kind: str  # "corner" | "t_junction" | "crossing"
    x: float
    y: float
    wall_ids: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "x": round(self.x, 6),
            "y": round(self.y, 6),
            "wallIds": self.wall_ids,
        }


@dataclass(frozen=True)
class CollinearOverlap:
    wall_a_id: str
    wall_b_id: str
    overlap_length_m: float


@dataclass(frozen=True)
class LevelTopology:
    level_id: str
    node_count: int
    junctions: list[TopologyJunction] = field(default_factory=list)
    collinear_overlaps: list[CollinearOverlap] = field(default_factory=list)
    wall_footprints: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "levelId": self.level_id,
            "nodeCount": self.node_count,
            "junctions": [j.to_dict() for j in self.junctions],
            "collinearOverlaps": [
                {
                    "wallAId": o.wall_a_id,
                    "wallBId": o.wall_b_id,
                    "overlapLengthM": round(o.overlap_length_m, 6),
                }
                for o in self.collinear_overlaps
            ],
            "wallFootprints": self.wall_footprints,
        }


def analyze_level_topology(walls: list[Any], level_id: str) -> LevelTopology:
    """Analyze connected endpoints, corners, T-junctions, crossings, and overlaps via STRtree."""
    level_walls = [w for w in walls if _get(w, "levelId") == level_id]
    if not level_walls:
        return LevelTopology(level_id=level_id, node_count=0)

    clusters: list[tuple[float, float, list[str]]] = []
    lines: list[tuple[str, LineString]] = []
    for wall in level_walls:
        wid = str(_get(wall, "id"))
        (sx, sy), (ex, ey) = wall_endpoints(wall)
        if not all(is_finite_number(v) for v in (sx, sy, ex, ey)):
            continue
        line = LineString([(sx, sy), (ex, ey)])
        if line.length <= LINEAR_TOLERANCE_M:
            continue
        lines.append((wid, line))
        for px, py in ((sx, sy), (ex, ey)):
            matched = False
            for cx, cy, wids in clusters:
                if points_coincident(px, py, cx, cy, tol=SNAP_TOLERANCE_M):
                    if wid not in wids:
                        wids.append(wid)
                    matched = True
                    break
            if not matched:
                clusters.append((px, py, [wid]))

    junctions: list[TopologyJunction] = []
    for cx, cy, wids in clusters:
        if len(wids) == 2:
            junctions.append(TopologyJunction(kind="corner", x=cx, y=cy, wall_ids=sorted(wids)))
        elif len(wids) >= 3:
            junctions.append(TopologyJunction(kind="t_junction", x=cx, y=cy, wall_ids=sorted(wids)))

    joined_map = compute_joined_wall_footprints(level_walls, level_id)
    footprints: list[dict[str, Any]] = []
    for wid, _ in lines:
        j = joined_map.get(wid)
        if j and not j.polygon.is_empty:
            footprints.append(
                {
                    "wallId": wid,
                    "polygon": [
                        {"x": round(float(x), 6), "y": round(float(y), 6)}
                        for x, y in j.polygon.exterior.coords[:-1]
                    ],
                }
            )

    overlaps: list[CollinearOverlap] = []
    if len(lines) >= 2:
        tree = STRtree([line for _, line in lines])
        for i, (wid_a, line_a) in enumerate(lines):
            a_pts = (line_a.coords[0], line_a.coords[-1])
            candidates = tree.query(line_a.buffer(SNAP_TOLERANCE_M))
            for idx_b in candidates:
                j = int(idx_b)
                if j <= i:
                    continue
                wid_b, line_b = lines[j]
                b_pts = (line_b.coords[0], line_b.coords[-1])

                inter = line_a.intersection(line_b)
                if not inter.is_empty:
                    if (
                        inter.geom_type in {"LineString", "MultiLineString"}
                        and inter.length > LINEAR_TOLERANCE_M
                    ):
                        overlaps.append(
                            CollinearOverlap(
                                wall_a_id=wid_a,
                                wall_b_id=wid_b,
                                overlap_length_m=float(inter.length),
                            )
                        )
                        continue
                    if inter.geom_type == "Point":
                        ix, iy = float(inter.x), float(inter.y)
                        on_a_end = any(
                            points_coincident(ix, iy, p[0], p[1], SNAP_TOLERANCE_M) for p in a_pts
                        )
                        on_b_end = any(
                            points_coincident(ix, iy, p[0], p[1], SNAP_TOLERANCE_M) for p in b_pts
                        )
                        if on_a_end ^ on_b_end:
                            junctions.append(
                                TopologyJunction(
                                    kind="t_junction", x=ix, y=iy, wall_ids=sorted([wid_a, wid_b])
                                )
                            )
                        elif not on_a_end and not on_b_end:
                            junctions.append(
                                TopologyJunction(
                                    kind="crossing", x=ix, y=iy, wall_ids=sorted([wid_a, wid_b])
                                )
                            )
                        continue

                for end_pt in a_pts:
                    pt = Point(end_pt)
                    if line_b.distance(pt) <= SNAP_TOLERANCE_M and not any(
                        points_coincident(end_pt[0], end_pt[1], bp[0], bp[1], SNAP_TOLERANCE_M)
                        for bp in b_pts
                    ):
                        junctions.append(
                            TopologyJunction(
                                kind="t_junction",
                                x=end_pt[0],
                                y=end_pt[1],
                                wall_ids=sorted([wid_a, wid_b]),
                            )
                        )
                for end_pt in b_pts:
                    pt = Point(end_pt)
                    if line_a.distance(pt) <= SNAP_TOLERANCE_M and not any(
                        points_coincident(end_pt[0], end_pt[1], ap[0], ap[1], SNAP_TOLERANCE_M)
                        for ap in a_pts
                    ):
                        junctions.append(
                            TopologyJunction(
                                kind="t_junction",
                                x=end_pt[0],
                                y=end_pt[1],
                                wall_ids=sorted([wid_a, wid_b]),
                            )
                        )

    return LevelTopology(
        level_id=level_id,
        node_count=len(clusters),
        junctions=junctions,
        collinear_overlaps=overlaps,
        wall_footprints=footprints,
    )
