"""Golden fixture verification across all 7 Phase 1 architectural projects."""

from __future__ import annotations

import json
from pathlib import Path

from buildmind.schema import ProjectModel
from buildmind_geometry import (
    analyze_level_topology,
    approx_equal,
    detect_rooms_for_level,
    validate_project_geometry,
)

SAMPLES = Path(__file__).resolve().parents[1] / "data" / "samples"


def _load(name: str) -> ProjectModel:
    return ProjectModel.model_validate(json.loads((SAMPLES / name).read_text("utf-8")))


def test_golden_01_rect_5x4() -> None:
    m = _load("golden_01_rect_5x4.json")
    assert validate_project_geometry(m).valid
    res = detect_rooms_for_level(m.elements.walls, m.elements.rooms, "level-ground")
    assert len(res.rooms) == 1
    assert approx_equal(res.rooms[0].centerline_area_sqm, 20.0, tol=1e-3)
    assert approx_equal(res.rooms[0].centerline_perimeter_m, 18.0, tol=1e-3)
    assert approx_equal(res.rooms[0].clear_area_sqm, 17.9829, tol=1e-3)


def test_golden_02_two_adjacent_rooms() -> None:
    m = _load("golden_02_two_adjacent_rooms.json")
    assert validate_project_geometry(m).valid
    res = detect_rooms_for_level(m.elements.walls, m.elements.rooms, "level-ground")
    assert len(res.rooms) == 2
    assert approx_equal(sum(r.centerline_area_sqm for r in res.rooms), 28.0, tol=1e-3)


def test_golden_03_l_shaped_room() -> None:
    m = _load("golden_03_l_shaped_room.json")
    assert validate_project_geometry(m).valid
    res = detect_rooms_for_level(m.elements.walls, m.elements.rooms, "level-ground")
    assert len(res.rooms) == 1
    assert approx_equal(res.rooms[0].centerline_area_sqm, 21.0, tol=1e-3)
    assert approx_equal(res.rooms[0].centerline_perimeter_m, 22.0, tol=1e-3)


def test_golden_04_t_junction() -> None:
    m = _load("golden_04_t_junction.json")
    assert validate_project_geometry(m).valid
    topo = analyze_level_topology(m.elements.walls, "level-ground")
    assert any(j.kind == "t_junction" for j in topo.junctions)
    res = detect_rooms_for_level(m.elements.walls, m.elements.rooms, "level-ground")
    assert len(res.rooms) == 2
    assert all(approx_equal(r.centerline_area_sqm, 12.0, tol=1e-3) for r in res.rooms)


def test_golden_05_diagonal_wall() -> None:
    m = _load("golden_05_diagonal_wall.json")
    assert validate_project_geometry(m).valid
    res = detect_rooms_for_level(m.elements.walls, m.elements.rooms, "level-ground")
    assert len(res.rooms) == 1
    assert approx_equal(res.rooms[0].centerline_area_sqm, 6.0, tol=1e-3)
    assert approx_equal(res.rooms[0].centerline_perimeter_m, 12.0, tol=1e-3)


def test_golden_06_2bhk_preliminary() -> None:
    m = _load("golden_06_2bhk_preliminary.json")
    assert validate_project_geometry(m).valid
    res = detect_rooms_for_level(m.elements.walls, m.elements.rooms, "level-ground")
    assert len(res.rooms) == 5
    assert approx_equal(sum(r.centerline_area_sqm for r in res.rooms), 72.0, tol=1e-3)


def test_golden_07_two_level_building() -> None:
    m = _load("golden_07_two_level_building.json")
    assert validate_project_geometry(m).valid
    gf = detect_rooms_for_level(m.elements.walls, m.elements.rooms, "level-ground")
    ff = detect_rooms_for_level(m.elements.walls, m.elements.rooms, "level-first")
    assert len(gf.rooms) == 1 and approx_equal(gf.rooms[0].centerline_area_sqm, 20.0, tol=1e-3)
    assert len(ff.rooms) == 1 and approx_equal(ff.rooms[0].centerline_area_sqm, 15.0, tol=1e-3)
