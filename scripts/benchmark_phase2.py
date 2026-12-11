"""Phase 2 deterministic geometry & 3D descriptor benchmark (100+ walls)."""

from __future__ import annotations

import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))
sys.path.insert(0, str(ROOT / "packages" / "geometry"))

from buildmind.schema import (  # noqa: E402
    OpeningElement,
    Point2D,
    ProjectMetadata,
    ProjectModel,
    SlabElement,
    WallElement,
    default_materials,
)
from buildmind_geometry import (  # noqa: E402
    detect_rooms_for_level,
    generate_3d_geometry,
    validate_project_geometry,
)


def run_benchmark(iterations: int = 5) -> None:
    # Build via clean copy since `| {}` is invalid on Pydantic model
    now = datetime.now(UTC)
    cols, rows, cell = 8, 6, 4.0
    walls: list[WallElement] = []
    openings: list[OpeningElement] = []
    idx = 0
    for r in range(rows + 1):
        for c in range(cols):
            idx += 1
            wid = f"wh-{r}-{c}"
            walls.append(
                WallElement(
                    id=wid,
                    levelId="level-ground",
                    start=Point2D(x=c * cell, y=r * cell),
                    end=Point2D(x=(c + 1) * cell, y=r * cell),
                    thicknessM=0.23 if r in (0, rows) else 0.115,
                    isExternal=(r in (0, rows)),
                )
            )
            if idx % 3 == 0:
                is_door = idx % 6 == 0
                openings.append(
                    OpeningElement(
                        id=f"op-{idx}",
                        type="door" if is_door else "window",
                        levelId="level-ground",
                        hostWallId=wid,
                        offsetAlongWallM=1.2,
                        widthM=0.9 if is_door else 1.2,
                        heightM=2.1 if is_door else 1.2,
                        sillHeightM=0.0 if is_door else 0.9,
                        materialId="mat-timber-door" if is_door else "mat-upvc-window",
                    )
                )
    for c in range(cols + 1):
        for r in range(rows):
            walls.append(
                WallElement(
                    id=f"wv-{c}-{r}",
                    levelId="level-ground",
                    start=Point2D(x=c * cell, y=r * cell),
                    end=Point2D(x=c * cell, y=(r + 1) * cell),
                    thicknessM=0.23 if c in (0, cols) else 0.115,
                    isExternal=(c in (0, cols)),
                )
            )
    slab = SlabElement(
        id="slab-bench",
        levelId="level-ground",
        polygon=[
            Point2D(x=0.0, y=0.0),
            Point2D(x=cols * cell, y=0.0),
            Point2D(x=cols * cell, y=rows * cell),
            Point2D(x=0.0, y=rows * cell),
        ],
    )
    proj = ProjectModel(
        projectId=uuid4(),
        createdAt=now,
        updatedAt=now,
        metadata=ProjectMetadata(name="110-Wall Benchmark"),
        levels=[
            {
                "id": "level-ground",
                "name": "Ground Floor",
                "elevationM": 0.0,
                "floorToFloorHeightM": 3.0,
                "orderIndex": 0,
            }
        ],
        materials=default_materials(),
    )
    proj.elements.walls = walls
    proj.elements.openings = openings
    proj.elements.slabs = [slab]

    val_ms: list[float] = []
    room_ms: list[float] = []
    g3d_ms: list[float] = []
    last_segs = 0
    last_rooms = 0

    for _ in range(iterations):
        t0 = time.perf_counter()
        rep = validate_project_geometry(proj)
        t1 = time.perf_counter()
        assert rep.valid
        val_ms.append((t1 - t0) * 1000.0)

        t2 = time.perf_counter()
        rooms = detect_rooms_for_level(proj.elements.walls, proj.elements.rooms, "level-ground")
        t3 = time.perf_counter()
        last_rooms = len(rooms.rooms)
        room_ms.append((t3 - t2) * 1000.0)

        t4 = time.perf_counter()
        g3d = generate_3d_geometry(proj)
        t5 = time.perf_counter()
        last_segs = len(g3d["wallSegments"])
        g3d_ms.append((t5 - t4) * 1000.0)

    print(
        f"Benchmark (walls={len(walls)}, openings={len(openings)}, rooms={last_rooms}, "
        f"wallSegments3D={last_segs}, runs={iterations}):"
    )
    print(f"  validate_project_geometry mean: {statistics.mean(val_ms):.2f} ms")
    print(f"  detect_rooms_for_level    mean: {statistics.mean(room_ms):.2f} ms")
    print(f"  generate_3d_geometry      mean: {statistics.mean(g3d_ms):.2f} ms")


if __name__ == "__main__":
    run_benchmark()
