"""Phase 2 geometry, topology joins, validation, and 3D BIM descriptor tests."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from buildmind.schema import (
    BeamElement,
    ColumnElement,
    OpeningElement,
    Point2D,
    ProjectMetadata,
    ProjectModel,
    SlabElement,
    StairElement,
    WallElement,
    default_materials,
)
from buildmind_geometry import (
    approx_equal,
    compute_joined_wall_footprints,
    generate_3d_geometry,
    validate_project_geometry,
)


def _empty_project() -> ProjectModel:
    now = datetime.now(UTC)
    return ProjectModel(
        projectId=uuid4(),
        createdAt=now,
        updatedAt=now,
        metadata=ProjectMetadata(name="Phase2 Geo Test"),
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
        materials=default_materials(),
    )


def test_mitered_l_corner_and_t_junction_footprints_eliminate_overlap() -> None:
    w_s = WallElement(
        id="w-s",
        levelId="level-ground",
        start=Point2D(x=0.0, y=0.0),
        end=Point2D(x=6.0, y=0.0),
        thicknessM=0.23,
    )
    w_e = WallElement(
        id="w-e",
        levelId="level-ground",
        start=Point2D(x=6.0, y=0.0),
        end=Point2D(x=6.0, y=4.0),
        thicknessM=0.23,
    )
    w_mid = WallElement(
        id="w-mid",
        levelId="level-ground",
        start=Point2D(x=3.0, y=0.0),
        end=Point2D(x=3.0, y=4.0),
        thicknessM=0.115,
        isExternal=False,
    )
    joined = compute_joined_wall_footprints([w_s, w_e, w_mid], "level-ground")
    assert set(joined.keys()) == {"w-s", "w-e", "w-mid"}

    # Mitered L-corner between w-s and w-e should have negligible mutual overlap
    inter_le = joined["w-s"].polygon.intersection(joined["w-e"].polygon).area
    assert inter_le < 1e-4

    # T-junction butt trim on w-mid should start at y >= 0.115 - tol (face of 230mm wall)
    inter_t = joined["w-mid"].polygon.intersection(joined["w-s"].polygon).area
    assert inter_t < 1e-4


def test_opening_vertical_non_overlap_vs_horizontal_overlap() -> None:
    proj = _empty_project()
    proj.elements.walls.append(
        WallElement(
            id="w1",
            levelId="level-ground",
            start=Point2D(x=0.0, y=0.0),
            end=Point2D(x=5.0, y=0.0),
            heightM=3.5,
        )
    )
    # Transom / clerestory window vertically above a lower window should be VALID
    proj.elements.openings.extend(
        [
            OpeningElement(
                id="op-low",
                type="window",
                levelId="level-ground",
                hostWallId="w1",
                offsetAlongWallM=1.5,
                widthM=1.2,
                heightM=1.0,
                sillHeightM=0.9,
                materialId="mat-upvc-window",
            ),
            OpeningElement(
                id="op-high",
                type="window",
                levelId="level-ground",
                hostWallId="w1",
                offsetAlongWallM=1.5,
                widthM=1.2,
                heightM=0.6,
                sillHeightM=2.2,
                materialId="mat-upvc-window",
            ),
        ]
    )
    assert validate_project_geometry(proj).valid

    # Move upper window down to overlap vertically -> MUST fail
    proj.elements.openings[1].sillHeightM = 1.5
    rep = validate_project_geometry(proj)
    assert not rep.valid
    assert any(i.code == "OVERLAPPING_OPENINGS" for i in rep.issues)


def test_overlapping_slabs_and_invalid_column_beam_stair_caught() -> None:
    proj = _empty_project()
    rect = [Point2D(x=0, y=0), Point2D(x=4, y=0), Point2D(x=4, y=4), Point2D(x=0, y=4)]
    proj.elements.slabs = [
        SlabElement(id="s1", levelId="level-ground", polygon=rect),
        SlabElement(id="s2", levelId="level-ground", polygon=rect),
    ]
    proj.elements.columns = [
        ColumnElement(
            id="c-zero-diam",
            levelId="level-ground",
            position=Point2D(x=1, y=1),
            shape="circular",
            diameterM=None,
        )
    ]
    proj.elements.beams = [
        BeamElement(
            id="b-zero",
            levelId="level-ground",
            start=Point2D(x=2, y=2),
            end=Point2D(x=2.01, y=2),
        )
    ]
    proj.elements.stairs = [
        StairElement(
            id="st-bad-dest",
            levelId="level-first",
            destinationLevelId="level-ground",
            start=Point2D(x=1, y=1),
        )
    ]
    rep = validate_project_geometry(proj)
    codes = {i.code for i in rep.issues}
    assert "OVERLAPPING_SLABS" in codes
    assert "ZERO_OR_SHORT_BEAM" in codes
    assert "INVALID_DESTINATION_LEVEL" in codes


def test_3d_stair_no_off_by_one_and_coordinate_mapping() -> None:
    proj = _empty_project()
    proj.elements.stairs.append(
        StairElement(
            id="st1",
            levelId="level-ground",
            start=Point2D(x=0.0, y=0.0),
            directionDeg=90.0,
            widthM=1.2,
            totalRiseM=3.0,
            riserCount=15,
            treadDepthM=0.25,
            landingLengthM=0.0,
        )
    )
    g3d = generate_3d_geometry(proj)
    st = g3d["stairs"][0]
    assert len(st["steps"]) == 14
    assert approx_equal(st["riserHeightM"], 0.2, tol=1e-5)
    assert approx_equal(st["steps"][-1]["topElevationM"], 2.8, tol=1e-5)
    assert approx_equal(st["totalRunM"], 14 * 0.25, tol=1e-5)
