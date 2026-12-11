"""Benchmark deterministic validation, topology, and room detection on a 100-wall grid."""

from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))
sys.path.insert(0, str(ROOT / "packages" / "geometry"))

from buildmind.schema import Point2D, WallElement, create_initial_project_model  # noqa: E402
from buildmind_geometry import (  # noqa: E402
    analyze_level_topology,
    detect_rooms_for_level,
    validate_project_geometry,
)


def build_100_wall_project():
    """Build a 7x7 cell building grid = 8x7 + 7x8 = 112 connected walls (49 rooms)."""
    model = create_initial_project_model(name="Benchmark 112-Wall Grid")
    walls: list[WallElement] = []
    idx = 0
    # 8 horizontal rows x 7 segments = 56 walls
    for r in range(8):
        for c in range(7):
            idx += 1
            walls.append(
                WallElement(
                    id=f"w-h-{idx}",
                    levelId="level-ground",
                    start=Point2D(x=c * 4.0, y=r * 4.0),
                    end=Point2D(x=(c + 1) * 4.0, y=r * 4.0),
                    thicknessM=0.23 if r in (0, 7) else 0.15,
                    isExternal=r in (0, 7),
                )
            )
    # 8 vertical cols x 7 segments = 56 walls
    for c in range(8):
        for r in range(7):
            idx += 1
            walls.append(
                WallElement(
                    id=f"w-v-{idx}",
                    levelId="level-ground",
                    start=Point2D(x=c * 4.0, y=r * 4.0),
                    end=Point2D(x=c * 4.0, y=(r + 1) * 4.0),
                    thicknessM=0.23 if c in (0, 7) else 0.15,
                    isExternal=c in (0, 7),
                )
            )
    model = model.model_copy(
        update={"elements": model.elements.model_copy(update={"walls": walls})}
    )
    return model


def main() -> None:
    model = build_100_wall_project()
    wall_count = len(model.elements.walls)

    t0 = time.perf_counter()
    report = validate_project_geometry(model)
    t1 = time.perf_counter()
    topo = analyze_level_topology(model.elements.walls, "level-ground")
    t2 = time.perf_counter()
    rooms = detect_rooms_for_level(model.elements.walls, [], "level-ground")
    t3 = time.perf_counter()

    print(f"Walls: {wall_count} | Valid: {report.valid} | Rooms detected: {len(rooms.rooms)}")
    print(f"Topology nodes: {topo.node_count} | Junctions: {len(topo.junctions)}")
    print(f"validate_project_geometry: {(t1 - t0) * 1000:.2f} ms")
    print(f"analyze_level_topology:    {(t2 - t1) * 1000:.2f} ms")
    print(f"detect_rooms_for_level:    {(t3 - t2) * 1000:.2f} ms")
    print(f"Total pipeline:            {(t3 - t0) * 1000:.2f} ms")


if __name__ == "__main__":
    main()
