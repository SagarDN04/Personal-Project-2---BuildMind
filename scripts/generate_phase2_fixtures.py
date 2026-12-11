"""Generate deterministic Phase 2 golden BIM fixtures and intentional invalid fixtures."""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))
sys.path.insert(0, str(ROOT / "packages" / "geometry"))

from buildmind.schema import ProjectModel, default_materials  # noqa: E402
from buildmind_geometry import validate_project_geometry  # noqa: E402

SAMPLES = ROOT / "data" / "samples"


def _base_project(
    suffix: str,
    name: str,
    description: str,
    levels: list[dict[str, Any]] | None = None,
    materials: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    now = datetime(2026, 12, 10, 12, 0, 0, tzinfo=UTC).isoformat()
    mats = materials if materials is not None else [m.model_dump() for m in default_materials()]
    lvls = levels or [
        {
            "id": "level-ground",
            "name": "Ground Floor",
            "elevationM": 0.0,
            "floorToFloorHeightM": 3.0,
            "orderIndex": 0,
        }
    ]
    return {
        "schemaVersion": "1.0.0",
        "revision": 1,
        "projectId": f"22222222-2222-4222-8222-222222222{suffix}",
        "createdAt": now,
        "updatedAt": now,
        "metadata": {
            "name": name,
            "description": description,
            "buildingType": "residential",
            "clientName": "BuildMind QA",
            "author": "BuildMind Phase 2",
        },
        "units": {
            "internalLengthUnit": "m",
            "lengthDisplayUnit": "m",
            "areaDisplayUnit": "sqm",
            "volumeDisplayUnit": "cum",
        },
        "region": {
            "country": "India",
            "state": "Maharashtra",
            "city": "Kolhapur",
            "currency": "INR",
            "timezone": "Asia/Kolkata",
        },
        "site": {
            "plotWidthM": 12.0,
            "plotDepthM": 15.0,
            "northAngleDeg": 0.0,
            "coordinateSystem": "local_cartesian_meters",
        },
        "levels": lvls,
        "materials": mats,
        "elements": {
            "walls": [],
            "openings": [],
            "rooms": [],
            "columns": [],
            "beams": [],
            "slabs": [],
            "stairs": [],
            "roofs": [],
            "dimensions": [],
            "annotations": [],
            "draftingEntities": [],
        },
        "planningParams": {
            "targetBudgetInrPaise": None,
            "estimateScenario": "standard",
        },
        "extensions": {},
    }


def _wall(
    wid: str,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    *,
    level_id: str = "level-ground",
    thickness_m: float = 0.23,
    height_m: float = 3.0,
    material_id: str = "mat-brick-masonry",
    is_external: bool = True,
) -> dict[str, Any]:
    return {
        "id": wid,
        "type": "wall",
        "levelId": level_id,
        "start": {"x": x1, "y": y1},
        "end": {"x": x2, "y": y2},
        "thicknessM": thickness_m,
        "heightM": height_m,
        "materialId": material_id,
        "isExternal": is_external,
        "locked": False,
        "metadata": {},
    }


def _rect_room_walls(
    prefix: str,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    *,
    level_id: str = "level-ground",
    thickness_m: float = 0.23,
) -> list[dict[str, Any]]:
    return [
        _wall(f"{prefix}-s", x0, y0, x1, y0, level_id=level_id, thickness_m=thickness_m),
        _wall(f"{prefix}-e", x1, y0, x1, y1, level_id=level_id, thickness_m=thickness_m),
        _wall(f"{prefix}-n", x1, y1, x0, y1, level_id=level_id, thickness_m=thickness_m),
        _wall(f"{prefix}-w", x0, y1, x0, y0, level_id=level_id, thickness_m=thickness_m),
    ]


def build_fixtures() -> dict[str, tuple[dict[str, Any], bool]]:
    out: dict[str, tuple[dict[str, Any], bool]] = {}

    # 01: Room with door
    f1 = _base_project("001", "P2 Golden 01 Room with Door", "5x4m room hosting a 0.9x2.1m door.")
    f1["elements"]["walls"] = _rect_room_walls("r1", 0, 0, 5, 4)
    f1["elements"]["openings"] = [
        {
            "id": "door-main",
            "type": "door",
            "levelId": "level-ground",
            "hostWallId": "r1-s",
            "offsetAlongWallM": 1.5,
            "widthM": 0.9,
            "heightM": 2.1,
            "sillHeightM": 0.0,
            "swingDirection": "left_in",
            "leafCount": 1,
            "frameThicknessM": 0.05,
            "materialId": "mat-timber-door",
            "metadata": {},
        }
    ]
    out["golden_p2_01_room_with_door.json"] = (f1, True)

    # 02: Room with window
    f2 = _base_project(
        "002", "P2 Golden 02 Room with Window", "5x4m room hosting a 1.2x1.2m window."
    )
    f2["elements"]["walls"] = _rect_room_walls("r2", 0, 0, 5, 4)
    f2["elements"]["openings"] = [
        {
            "id": "win-front",
            "type": "window",
            "levelId": "level-ground",
            "hostWallId": "r2-s",
            "offsetAlongWallM": 1.8,
            "widthM": 1.2,
            "heightM": 1.2,
            "sillHeightM": 0.9,
            "swingDirection": "none",
            "leafCount": 1,
            "frameThicknessM": 0.05,
            "materialId": "mat-upvc-window",
            "metadata": {},
        }
    ]
    out["golden_p2_02_room_with_window.json"] = (f2, True)

    # 03: Multi-opening wall
    f3 = _base_project(
        "003", "P2 Golden 03 Multi-Opening Wall", "8m wall hosting door and two windows."
    )
    f3["elements"]["walls"] = _rect_room_walls("r3", 0, 0, 8, 4)
    f3["elements"]["openings"] = [
        {
            "id": "door-1",
            "type": "door",
            "levelId": "level-ground",
            "hostWallId": "r3-s",
            "offsetAlongWallM": 0.8,
            "widthM": 1.0,
            "heightM": 2.1,
            "sillHeightM": 0.0,
            "swingDirection": "right_in",
            "leafCount": 2,
            "frameThicknessM": 0.05,
            "materialId": "mat-timber-door",
            "metadata": {},
        },
        {
            "id": "win-1",
            "type": "window",
            "levelId": "level-ground",
            "hostWallId": "r3-s",
            "offsetAlongWallM": 2.6,
            "widthM": 1.2,
            "heightM": 1.2,
            "sillHeightM": 0.9,
            "swingDirection": "none",
            "leafCount": 1,
            "frameThicknessM": 0.05,
            "materialId": "mat-upvc-window",
            "metadata": {},
        },
        {
            "id": "win-2",
            "type": "window",
            "levelId": "level-ground",
            "hostWallId": "r3-s",
            "offsetAlongWallM": 5.2,
            "widthM": 1.2,
            "heightM": 1.2,
            "sillHeightM": 0.9,
            "swingDirection": "none",
            "leafCount": 1,
            "frameThicknessM": 0.05,
            "materialId": "mat-upvc-window",
            "metadata": {},
        },
    ]
    out["golden_p2_03_multi_opening_wall.json"] = (f3, True)

    # 04: Mixed thickness corners & T-junction
    f4 = _base_project(
        "004",
        "P2 Golden 04 Mixed Thickness Corners",
        "230mm external shell with 115mm internal partition T-junction.",
    )
    f4["elements"]["walls"] = [
        *_rect_room_walls("r4", 0, 0, 7, 4, thickness_m=0.23),
        _wall("r4-part", 3.5, 0.0, 3.5, 4.0, thickness_m=0.115, is_external=False),
    ]
    out["golden_p2_04_mixed_thickness_corners.json"] = (f4, True)

    # 05: Room with slab
    f5 = _base_project("005", "P2 Golden 05 Room with Slab", "5x4m room with 0.15m floor slab.")
    f5["elements"]["walls"] = _rect_room_walls("r5", 0, 0, 5, 4)
    f5["elements"]["slabs"] = [
        {
            "id": "slab-gf",
            "type": "slab",
            "levelId": "level-ground",
            "polygon": [
                {"x": 0.0, "y": 0.0},
                {"x": 5.0, "y": 0.0},
                {"x": 5.0, "y": 4.0},
                {"x": 0.0, "y": 4.0},
            ],
            "thicknessM": 0.15,
            "elevationOffsetM": 0.0,
            "materialId": "mat-rcc-m25",
            "source": "room_derived",
            "associatedRoomId": None,
            "metadata": {},
        }
    ]
    out["golden_p2_05_room_with_slab.json"] = (f5, True)

    # 06: Rectangular and circular columns
    f6 = _base_project(
        "006",
        "P2 Golden 06 Conceptual Columns",
        "Rectangular rotated column and circular column.",
    )
    f6["elements"]["columns"] = [
        {
            "id": "col-rect",
            "type": "column",
            "levelId": "level-ground",
            "position": {"x": 1.0, "y": 1.0},
            "shape": "rectangular",
            "widthM": 0.30,
            "depthM": 0.45,
            "diameterM": None,
            "heightM": 3.0,
            "rotationDeg": 30.0,
            "materialId": "mat-rcc-m25",
            "metadata": {},
        },
        {
            "id": "col-circ",
            "type": "column",
            "levelId": "level-ground",
            "position": {"x": 5.0, "y": 1.0},
            "shape": "circular",
            "widthM": 0.40,
            "depthM": 0.40,
            "diameterM": 0.40,
            "heightM": 3.0,
            "rotationDeg": 0.0,
            "materialId": "mat-rcc-m25",
            "metadata": {},
        },
    ]
    out["golden_p2_06_columns_rect_circ.json"] = (f6, True)

    # 07: Conceptual beams
    f7 = _base_project("007", "P2 Golden 07 Conceptual Beams", "Two orthogonal beams at elev 3.0m.")
    f7["elements"]["beams"] = [
        {
            "id": "beam-1",
            "type": "beam",
            "levelId": "level-ground",
            "start": {"x": 0.0, "y": 0.0},
            "end": {"x": 5.0, "y": 0.0},
            "widthM": 0.23,
            "depthM": 0.45,
            "elevationM": 3.0,
            "materialId": "mat-rcc-m25",
            "metadata": {},
        },
        {
            "id": "beam-2",
            "type": "beam",
            "levelId": "level-ground",
            "start": {"x": 5.0, "y": 0.0},
            "end": {"x": 5.0, "y": 4.0},
            "widthM": 0.23,
            "depthM": 0.45,
            "elevationM": 3.0,
            "materialId": "mat-rcc-m25",
            "metadata": {},
        },
    ]
    out["golden_p2_07_beams_framing.json"] = (f7, True)

    # 08: Straight flight staircase
    f8 = _base_project(
        "008", "P2 Golden 08 Straight Stair", "16-riser straight stair with landing."
    )
    f8["elements"]["stairs"] = [
        {
            "id": "stair-main",
            "type": "stair",
            "levelId": "level-ground",
            "destinationLevelId": None,
            "start": {"x": 1.0, "y": 1.0},
            "directionDeg": 0.0,
            "widthM": 1.0,
            "totalRiseM": 3.0,
            "riserCount": 16,
            "treadDepthM": 0.25,
            "landingLengthM": 1.0,
            "materialId": "mat-rcc-m25",
            "metadata": {},
        }
    ]
    out["golden_p2_08_straight_stair.json"] = (f8, True)

    # 09: Custom visual materials
    mats = [m.model_dump() for m in default_materials()]
    mats.append(
        {
            "id": "mat-custom-laterite",
            "name": "Kolhapur Laterite Stone",
            "category": "stone",
            "defaultThicknessM": 0.30,
            "colorHex": "#8b3a2b",
            "roughness": 0.88,
            "metalness": 0.02,
            "opacity": 1.0,
            "textureHint": "laterite",
            "metadata": {},
        }
    )
    f9 = _base_project(
        "009",
        "P2 Golden 09 Custom Materials",
        "Project using custom laterite stone material.",
        materials=mats,
    )
    f9["elements"]["walls"] = [
        _wall("w-lat", 0.0, 0.0, 4.0, 0.0, thickness_m=0.30, material_id="mat-custom-laterite")
    ]
    out["golden_p2_09_custom_materials.json"] = (f9, True)

    # 10: Two-storey BIM building
    f10 = _base_project(
        "010",
        "P2 Golden 10 Two-Storey BIM",
        "Two storeys with slabs, openings, columns, beams, and connecting stair.",
        levels=[
            {
                "id": "level-ground",
                "name": "Ground Floor",
                "elevationM": 0.0,
                "floorToFloorHeightM": 3.0,
                "orderIndex": 0,
            },
            {
                "id": "level-first",
                "name": "First Floor",
                "elevationM": 3.0,
                "floorToFloorHeightM": 3.0,
                "orderIndex": 1,
            },
        ],
    )
    f10["elements"]["walls"] = [
        *_rect_room_walls("gf", 0, 0, 6, 5, level_id="level-ground"),
        *_rect_room_walls("ff", 0, 0, 6, 4, level_id="level-first"),
    ]
    f10["elements"]["openings"] = [
        {
            "id": "gf-door",
            "type": "door",
            "levelId": "level-ground",
            "hostWallId": "gf-s",
            "offsetAlongWallM": 1.2,
            "widthM": 1.0,
            "heightM": 2.1,
            "sillHeightM": 0.0,
            "swingDirection": "left_in",
            "leafCount": 1,
            "frameThicknessM": 0.05,
            "materialId": "mat-timber-door",
            "metadata": {},
        },
        {
            "id": "ff-win",
            "type": "window",
            "levelId": "level-first",
            "hostWallId": "ff-s",
            "offsetAlongWallM": 2.0,
            "widthM": 1.5,
            "heightM": 1.2,
            "sillHeightM": 0.9,
            "swingDirection": "none",
            "leafCount": 1,
            "frameThicknessM": 0.05,
            "materialId": "mat-upvc-window",
            "metadata": {},
        },
    ]
    f10["elements"]["slabs"] = [
        {
            "id": "slab-gf",
            "type": "slab",
            "levelId": "level-ground",
            "polygon": [{"x": 0, "y": 0}, {"x": 6, "y": 0}, {"x": 6, "y": 5}, {"x": 0, "y": 5}],
            "thicknessM": 0.15,
            "elevationOffsetM": 0.0,
            "materialId": "mat-rcc-m25",
            "source": "room_derived",
            "associatedRoomId": None,
            "metadata": {},
        },
        {
            "id": "slab-ff",
            "type": "slab",
            "levelId": "level-first",
            "polygon": [{"x": 0, "y": 0}, {"x": 6, "y": 0}, {"x": 6, "y": 4}, {"x": 0, "y": 4}],
            "thicknessM": 0.15,
            "elevationOffsetM": 0.0,
            "materialId": "mat-rcc-m25",
            "source": "room_derived",
            "associatedRoomId": None,
            "metadata": {},
        },
    ]
    f10["elements"]["stairs"] = [
        {
            "id": "stair-gf-ff",
            "type": "stair",
            "levelId": "level-ground",
            "destinationLevelId": "level-first",
            "start": {"x": 1.0, "y": 2.5},
            "directionDeg": 0.0,
            "widthM": 1.0,
            "totalRiseM": 3.0,
            "riserCount": 16,
            "treadDepthM": 0.25,
            "landingLengthM": 0.0,
            "materialId": "mat-rcc-m25",
            "metadata": {},
        }
    ]
    out["golden_p2_10_two_storey_bim.json"] = (f10, True)

    # 11: Full Preliminary 2BHK Kolhapur BIM
    f11 = _base_project(
        "011",
        "P2 Golden 11 2BHK Kolhapur BIM",
        "Preliminary 2BHK floor plan with doors, windows, slab, columns, beams.",
    )
    f11["elements"]["walls"] = [
        *_rect_room_walls("ext", 0.0, 0.0, 9.0, 8.0, thickness_m=0.23),
        _wall("int-mid-v", 4.5, 0.0, 4.5, 8.0, thickness_m=0.115, is_external=False),
        _wall("int-left-h", 0.0, 4.0, 4.5, 4.0, thickness_m=0.115, is_external=False),
        _wall("int-right-h", 4.5, 4.0, 9.0, 4.0, thickness_m=0.115, is_external=False),
        _wall("int-bath-v", 6.5, 4.0, 6.5, 8.0, thickness_m=0.115, is_external=False),
    ]
    f11["elements"]["openings"] = [
        {
            "id": "d-main",
            "type": "door",
            "levelId": "level-ground",
            "hostWallId": "ext-s",
            "offsetAlongWallM": 1.5,
            "widthM": 1.0,
            "heightM": 2.1,
            "sillHeightM": 0.0,
            "swingDirection": "left_in",
            "leafCount": 1,
            "frameThicknessM": 0.05,
            "materialId": "mat-timber-door",
            "metadata": {},
        },
        {
            "id": "d-bed1",
            "type": "door",
            "levelId": "level-ground",
            "hostWallId": "int-left-h",
            "offsetAlongWallM": 1.0,
            "widthM": 0.9,
            "heightM": 2.1,
            "sillHeightM": 0.0,
            "swingDirection": "left_in",
            "leafCount": 1,
            "frameThicknessM": 0.05,
            "materialId": "mat-timber-door",
            "metadata": {},
        },
        {
            "id": "d-bed2",
            "type": "door",
            "levelId": "level-ground",
            "hostWallId": "int-right-h",
            "offsetAlongWallM": 0.8,
            "widthM": 0.9,
            "heightM": 2.1,
            "sillHeightM": 0.0,
            "swingDirection": "right_in",
            "leafCount": 1,
            "frameThicknessM": 0.05,
            "materialId": "mat-timber-door",
            "metadata": {},
        },
        {
            "id": "w-liv",
            "type": "window",
            "levelId": "level-ground",
            "hostWallId": "ext-w",
            "offsetAlongWallM": 1.2,
            "widthM": 1.5,
            "heightM": 1.2,
            "sillHeightM": 0.9,
            "swingDirection": "none",
            "leafCount": 1,
            "frameThicknessM": 0.05,
            "materialId": "mat-upvc-window",
            "metadata": {},
        },
        {
            "id": "w-kit",
            "type": "window",
            "levelId": "level-ground",
            "hostWallId": "ext-e",
            "offsetAlongWallM": 1.2,
            "widthM": 1.2,
            "heightM": 1.2,
            "sillHeightM": 0.9,
            "swingDirection": "none",
            "leafCount": 1,
            "frameThicknessM": 0.05,
            "materialId": "mat-upvc-window",
            "metadata": {},
        },
    ]
    f11["elements"]["slabs"] = [
        {
            "id": "slab-2bhk",
            "type": "slab",
            "levelId": "level-ground",
            "polygon": [{"x": 0, "y": 0}, {"x": 9, "y": 0}, {"x": 9, "y": 8}, {"x": 0, "y": 8}],
            "thicknessM": 0.15,
            "elevationOffsetM": 0.0,
            "materialId": "mat-rcc-m25",
            "source": "room_derived",
            "associatedRoomId": None,
            "metadata": {},
        }
    ]
    f11["elements"]["columns"] = [
        {
            "id": f"c-{i}",
            "type": "column",
            "levelId": "level-ground",
            "position": {"x": cx, "y": cy},
            "shape": "rectangular",
            "widthM": 0.23,
            "depthM": 0.30,
            "diameterM": None,
            "heightM": 3.0,
            "rotationDeg": 0.0,
            "materialId": "mat-rcc-m25",
            "metadata": {},
        }
        for i, (cx, cy) in enumerate(
            [(0.0, 0.0), (4.5, 0.0), (9.0, 0.0), (0.0, 8.0), (4.5, 8.0), (9.0, 8.0)], start=1
        )
    ]
    f11["elements"]["beams"] = [
        {
            "id": "b-ridge",
            "type": "beam",
            "levelId": "level-ground",
            "start": {"x": 4.5, "y": 0.0},
            "end": {"x": 4.5, "y": 8.0},
            "widthM": 0.23,
            "depthM": 0.45,
            "elevationM": 3.0,
            "materialId": "mat-rcc-m25",
            "metadata": {},
        }
    ]
    out["golden_p2_11_2bhk_kolhapur_bim.json"] = (f11, True)

    # Negative Fixture 1: Overlapping openings
    inv1 = _base_project("901", "Invalid Overlapping Openings", "Intentional invalid geometry.")
    inv1["elements"]["walls"] = [_wall("w-inv", 0, 0, 5, 0)]
    inv1["elements"]["openings"] = [
        {
            "id": "o1",
            "type": "door",
            "levelId": "level-ground",
            "hostWallId": "w-inv",
            "offsetAlongWallM": 1.0,
            "widthM": 1.0,
            "heightM": 2.1,
            "sillHeightM": 0.0,
            "swingDirection": "left_in",
            "leafCount": 1,
            "frameThicknessM": 0.05,
            "materialId": "mat-timber-door",
            "metadata": {},
        },
        {
            "id": "o2",
            "type": "window",
            "levelId": "level-ground",
            "hostWallId": "w-inv",
            "offsetAlongWallM": 1.5,
            "widthM": 1.2,
            "heightM": 1.2,
            "sillHeightM": 0.9,
            "swingDirection": "none",
            "leafCount": 1,
            "frameThicknessM": 0.05,
            "materialId": "mat-upvc-window",
            "metadata": {},
        },
    ]
    out["invalid_p2_overlapping_openings.json"] = (inv1, False)

    # Negative Fixture 2: Invalid stair riser height (> 0.30m)
    inv2 = _base_project("902", "Invalid Stair Riser", "Intentional steep stair riser failure.")
    inv2["elements"]["stairs"] = [
        {
            "id": "st-bad",
            "type": "stair",
            "levelId": "level-ground",
            "destinationLevelId": None,
            "start": {"x": 0.0, "y": 0.0},
            "directionDeg": 0.0,
            "widthM": 1.0,
            "totalRiseM": 3.0,
            "riserCount": 5,
            "treadDepthM": 0.25,
            "landingLengthM": 0.0,
            "materialId": "mat-rcc-m25",
            "metadata": {},
        }
    ]
    out["invalid_p2_stair_riser.json"] = (inv2, False)

    return out


def main() -> None:
    SAMPLES.mkdir(parents=True, exist_ok=True)
    fixtures = build_fixtures()
    for fname, (payload, expected_valid) in fixtures.items():
        model = ProjectModel.model_validate(payload)
        report = validate_project_geometry(model)
        if report.valid != expected_valid:
            raise AssertionError(
                f"{fname}: expected valid={expected_valid}, got {report.valid}: {report.issues}"
            )
        target = SAMPLES / fname
        target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {target.relative_to(ROOT)} (valid={report.valid})")


if __name__ == "__main__":
    main()
