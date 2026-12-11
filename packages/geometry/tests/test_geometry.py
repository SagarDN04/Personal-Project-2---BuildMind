"""Comprehensive deterministic tests for geometry, topology, room detection, and units."""

from __future__ import annotations

import math

import pytest

from buildmind_geometry import (
    analyze_level_topology,
    approx_equal,
    detect_rooms_for_level,
    distance_2d,
    meters_to_display,
    parse_length_to_meters,
    sqm_to_display,
    validate_project_geometry,
)


def _base(
    walls: list[dict] | None = None,
    openings: list[dict] | None = None,
    rooms: list[dict] | None = None,
) -> dict:
    return {
        "levels": [{"id": "level-ground", "name": "Ground Floor"}],
        "materials": [
            {"id": "mat-brick-masonry", "name": "Brick"},
            {"id": "mat-aac-block", "name": "AAC"},
            {"id": "mat-timber-door", "name": "Door"},
        ],
        "elements": {
            "walls": walls or [],
            "openings": openings or [],
            "rooms": rooms or [],
        },
    }


def _wall(wid: str, x1: float, y1: float, x2: float, y2: float, t: float = 0.23) -> dict:
    return {
        "id": wid,
        "levelId": "level-ground",
        "materialId": "mat-brick-masonry",
        "start": {"x": x1, "y": y1},
        "end": {"x": x2, "y": y2},
        "thicknessM": t,
        "heightM": 3.0,
    }


def test_horizontal_vertical_diagonal_wall_lengths_and_tolerance() -> None:
    assert approx_equal(distance_2d(0.0, 0.0, 5.0, 0.0), 5.0)
    assert approx_equal(distance_2d(0.0, 0.0, 0.0, 4.0), 4.0)
    assert approx_equal(distance_2d(0.0, 0.0, 3.0, 4.0), 5.0)
    assert approx_equal(4.0, 4.0 + 5e-5)
    assert not approx_equal(4.0, 4.0 + 5e-3)


def test_rejects_zero_length_non_finite_duplicate_and_collinear_overlap() -> None:
    r_zero = validate_project_geometry(_base(walls=[_wall("w1", 1, 1, 1, 1)]))
    assert not r_zero.valid and any(i.code == "ZERO_OR_SHORT_WALL" for i in r_zero.errors)

    r_nan = validate_project_geometry(_base(walls=[_wall("w1", math.nan, 0, 4, 0)]))
    assert not r_nan.valid and any(i.code == "NON_FINITE_COORDINATE" for i in r_nan.errors)

    r_dup = validate_project_geometry(
        _base(walls=[_wall("w1", 0, 0, 5, 0), _wall("w2", 5, 0, 0, 0)])
    )
    assert not r_dup.valid and any(i.code == "DUPLICATE_WALL_GEOMETRY" for i in r_dup.errors)

    r_partial_overlap = validate_project_geometry(
        _base(walls=[_wall("w1", 0, 0, 6, 0), _wall("w2", 2, 0, 8, 0)])
    )
    assert not r_partial_overlap.valid and any(
        i.code == "OVERLAPPING_WALL_GEOMETRY" for i in r_partial_overlap.errors
    )


def test_allows_intentional_t_junction_and_crossing_and_reports_topology() -> None:
    walls = [
        _wall("w-base", 0, 0, 6, 0),
        _wall("w-t", 3, 0, 3, 4),
        _wall("w-cross", 1, 2, 5, 2),
    ]
    report = validate_project_geometry(_base(walls=walls))
    assert report.valid

    topo = analyze_level_topology(walls, "level-ground")
    kinds = {j.kind for j in topo.junctions}
    assert "t_junction" in kinds
    assert "crossing" in kinds
    assert len(topo.wall_footprints) == 3


def test_open_boundary_produces_no_rooms_and_marks_unclosed_walls() -> None:
    walls = [
        _wall("w1", 0, 0, 4, 0),
        _wall("w2", 4, 0, 4, 3),
        _wall("w3", 4, 3, 0, 3),
    ]
    res = detect_rooms_for_level(walls, [], "level-ground")
    assert res.rooms == []
    assert set(res.unclosed_wall_ids) == {"w1", "w2", "w3"}


def test_closed_room_two_adjacent_rooms_and_l_shape_areas() -> None:
    # 1. Closed 5m x 4m room with 0.23m walls
    rect_walls = [
        _wall("w1", 0, 0, 5, 0, 0.23),
        _wall("w2", 5, 0, 5, 4, 0.23),
        _wall("w3", 5, 4, 0, 4, 0.23),
        _wall("w4", 0, 4, 0, 0, 0.23),
    ]
    r_rect = detect_rooms_for_level(rect_walls, [], "level-ground")
    assert len(r_rect.rooms) == 1
    room = r_rect.rooms[0]
    assert approx_equal(room.centerline_area_sqm, 20.0, tol=1e-3)
    assert approx_equal(room.centerline_perimeter_m, 18.0, tol=1e-3)
    assert approx_equal(room.clear_area_sqm, 4.77 * 3.77, tol=1e-3)
    assert approx_equal(room.clear_perimeter_m, 2 * (4.77 + 3.77), tol=1e-3)

    # 2. Two adjacent rooms (4x4 and 3x4) sharing interior partition wall
    adj_walls = [
        _wall("w1", 0, 0, 4, 0),
        _wall("w2", 4, 0, 7, 0),
        _wall("w3", 7, 0, 7, 4),
        _wall("w4", 7, 4, 4, 4),
        _wall("w5", 4, 4, 0, 4),
        _wall("w6", 0, 4, 0, 0),
        _wall("w-mid", 4, 0, 4, 4, 0.15),
    ]
    r_adj = detect_rooms_for_level(adj_walls, [], "level-ground")
    assert len(r_adj.rooms) == 2
    areas = sorted(rm.centerline_area_sqm for rm in r_adj.rooms)
    assert approx_equal(areas[0], 12.0, tol=1e-3)
    assert approx_equal(areas[1], 16.0, tol=1e-3)

    # 3. L-shaped room
    l_walls = [
        _wall("w1", 0, 0, 6, 0),
        _wall("w2", 6, 0, 6, 2),
        _wall("w3", 6, 2, 3, 2),
        _wall("w4", 3, 2, 3, 5),
        _wall("w5", 3, 5, 0, 5),
        _wall("w6", 0, 5, 0, 0),
    ]
    r_l = detect_rooms_for_level(l_walls, [], "level-ground")
    assert len(r_l.rooms) == 1
    assert approx_equal(r_l.rooms[0].centerline_area_sqm, 21.0, tol=1e-3)
    assert approx_equal(r_l.rooms[0].centerline_perimeter_m, 22.0, tol=1e-3)


def test_rejects_bowtie_invalid_room_polygon() -> None:
    report = validate_project_geometry(
        _base(
            rooms=[
                {
                    "id": "room-bad",
                    "levelId": "level-ground",
                    "polygon": [
                        {"x": 0, "y": 0},
                        {"x": 4, "y": 4},
                        {"x": 4, "y": 0},
                        {"x": 0, "y": 4},
                    ],
                }
            ]
        )
    )
    assert not report.valid and any(i.code == "INVALID_ROOM_POLYGON" for i in report.errors)


def test_unit_parsing_and_conversions() -> None:
    assert approx_equal(parse_length_to_meters("5 m"), 5.0)
    assert approx_equal(parse_length_to_meters("5000 mm"), 5.0)
    assert approx_equal(parse_length_to_meters("500 cm"), 5.0)
    assert approx_equal(parse_length_to_meters("12 ft"), 12 * 0.3048)
    assert approx_equal(parse_length_to_meters("12 ft 6 in"), 12.5 * 0.3048)
    assert approx_equal(parse_length_to_meters("12' 6\""), 12.5 * 0.3048)
    assert approx_equal(meters_to_display(3.048, "ft"), 10.0)
    assert approx_equal(sqm_to_display(10.0, "sqft"), 107.6391, tol=1e-3)

    for bad in ("", "-5 m", "abc", "5 lightyears"):
        with pytest.raises(ValueError):
            parse_length_to_meters(bad)
