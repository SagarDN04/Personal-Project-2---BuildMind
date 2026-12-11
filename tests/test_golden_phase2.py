"""Phase 2 golden fixture tests covering schema, 2D topology/joins, validation, and 3D BIM."""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import pytest

from buildmind.schema import ProjectModel
from buildmind_geometry import (
    approx_equal,
    compute_joined_wall_footprints,
    detect_rooms_for_level,
    generate_3d_geometry,
    validate_project_geometry,
)

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_FILE = ROOT / "packages" / "schema" / "project.schema.json"
SAMPLES = ROOT / "data" / "samples"


def _load(name: str) -> tuple[dict, ProjectModel]:
    raw = json.loads((SAMPLES / name).read_text("utf-8"))
    schema = json.loads(SCHEMA_FILE.read_text("utf-8"))
    jsonschema.validate(instance=raw, schema=schema)
    return raw, ProjectModel.model_validate(raw)


GOLDEN_NAMES = [
    "golden_p2_01_room_with_door.json",
    "golden_p2_02_room_with_window.json",
    "golden_p2_03_multi_opening_wall.json",
    "golden_p2_04_mixed_thickness_corners.json",
    "golden_p2_05_room_with_slab.json",
    "golden_p2_06_columns_rect_circ.json",
    "golden_p2_07_beams_framing.json",
    "golden_p2_08_straight_stair.json",
    "golden_p2_09_custom_materials.json",
    "golden_p2_10_two_storey_bim.json",
    "golden_p2_11_2bhk_kolhapur_bim.json",
]


@pytest.mark.parametrize("fixture_name", GOLDEN_NAMES)
def test_all_11_golden_phase2_fixtures_valid(fixture_name: str) -> None:
    _raw, model = _load(fixture_name)
    report = validate_project_geometry(model)
    assert report.valid, f"{fixture_name} failed validation: {report.issues}"
    g3d = generate_3d_geometry(model)
    assert g3d["revision"] == model.revision
    assert g3d["units"] == "m"


def test_p2_01_door_segments_have_header_no_spandrel() -> None:
    _, m = _load("golden_p2_01_room_with_door.json")
    g3d = generate_3d_geometry(m)
    south_segs = [s for s in g3d["wallSegments"] if s["elementId"] == "r1-s"]
    # 5m wall split around 0.9m door -> left solid, above-door header, right solid
    assert len(south_segs) == 3
    kinds = sorted(s["kind"] for s in south_segs)
    assert kinds == ["header", "solid", "solid"]
    header = next(s for s in south_segs if s["kind"] == "header")
    assert approx_equal(header["baseElevationM"], 2.1, tol=1e-4)
    assert approx_equal(header["topElevationM"], 3.0, tol=1e-4)


def test_p2_02_window_segments_have_spandrel_and_header() -> None:
    _, m = _load("golden_p2_02_room_with_window.json")
    g3d = generate_3d_geometry(m)
    south_segs = [s for s in g3d["wallSegments"] if s["elementId"] == "r2-s"]
    assert len(south_segs) == 4
    kinds = sorted(s["kind"] for s in south_segs)
    assert kinds == ["header", "solid", "solid", "spandrel"]
    spandrel = next(s for s in south_segs if s["kind"] == "spandrel")
    assert approx_equal(spandrel["baseElevationM"], 0.0, tol=1e-4)
    assert approx_equal(spandrel["topElevationM"], 0.9, tol=1e-4)


def test_p2_03_multi_opening_wall_segmentation() -> None:
    _, m = _load("golden_p2_03_multi_opening_wall.json")
    g3d = generate_3d_geometry(m)
    assert len(g3d["openings"]) == 3
    south_segs = [s for s in g3d["wallSegments"] if s["elementId"] == "r3-s"]
    # 4 full-height piers + 1 door header + 2 window spandrels + 2 window headers = 9 segments
    assert len(south_segs) == 9


def test_p2_04_mixed_thickness_joins() -> None:
    _, m = _load("golden_p2_04_mixed_thickness_corners.json")
    joined = compute_joined_wall_footprints(m.elements.walls, "level-ground")
    assert "r4-part" in joined
    assert joined["r4-part"].polygon.is_valid
    assert joined["r4-part"].polygon.area > 0.0


def test_p2_05_room_with_slab_descriptor() -> None:
    _, m = _load("golden_p2_05_room_with_slab.json")
    g3d = generate_3d_geometry(m)
    assert len(g3d["slabs"]) == 1
    slab = g3d["slabs"][0]
    assert approx_equal(slab["topElevationM"], 0.0, tol=1e-4)
    assert approx_equal(slab["bottomElevationM"], -0.15, tol=1e-4)


def test_p2_08_stair_step_count_and_rise() -> None:
    _, m = _load("golden_p2_08_straight_stair.json")
    g3d = generate_3d_geometry(m)
    assert len(g3d["stairs"]) == 1
    st = g3d["stairs"][0]
    assert approx_equal(st["riserHeightM"], 3.0 / 16, tol=1e-4)
    assert len(st["steps"]) == 15
    assert st["landingPolygon"] is not None
    assert approx_equal(st["landingTopM"], 3.0, tol=1e-4)


def test_p2_10_two_storey_and_11_2bhk() -> None:
    _, m10 = _load("golden_p2_10_two_storey_bim.json")
    g10 = generate_3d_geometry(m10)
    assert len(g10["slabs"]) == 2
    assert approx_equal(g10["boundingBox"]["maxZ"], 6.0, tol=1e-4)

    _, m11 = _load("golden_p2_11_2bhk_kolhapur_bim.json")
    rooms = detect_rooms_for_level(m11.elements.walls, m11.elements.rooms, "level-ground")
    assert len(rooms.rooms) == 5
    g11 = generate_3d_geometry(m11)
    assert len(g11["openings"]) == 5
    assert len(g11["columns"]) == 6
    assert len(g11["beams"]) == 1


def test_invalid_phase2_fixtures_fail_validation() -> None:
    _, inv_open = _load("invalid_p2_overlapping_openings.json")
    r_open = validate_project_geometry(inv_open)
    assert not r_open.valid
    assert any(i.code == "OVERLAPPING_OPENINGS" for i in r_open.issues)

    _, inv_stair = _load("invalid_p2_stair_riser.json")
    r_stair = validate_project_geometry(inv_stair)
    assert not r_stair.valid
    assert any(i.code == "INVALID_STAIR_RISER_PROPORTION" for i in r_stair.issues)
