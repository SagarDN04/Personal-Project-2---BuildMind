"""Phase 3 multi-scale Quantity, Costing, and Export (XLSX, PDF, DXF, IFC) benchmark."""

from __future__ import annotations

import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))
sys.path.insert(0, str(ROOT / "packages" / "geometry"))
sys.path.insert(0, str(ROOT / "packages" / "quantity"))
sys.path.insert(0, str(ROOT / "packages" / "costing"))
sys.path.insert(0, str(ROOT / "packages" / "exporters"))

from buildmind.schema import (  # noqa: E402
    OpeningElement,
    Point2D,
    ProjectMetadata,
    ProjectModel,
    SlabElement,
    WallElement,
    default_materials,
)
from buildmind_costing import calculate_cost_estimate, demonstration_kolhapur_rates  # noqa: E402
from buildmind_exporters import export_dxf, export_ifc, export_pdf, export_xlsx  # noqa: E402
from buildmind_quantity import calculate_quantities_and_boq  # noqa: E402

SAMPLES = ROOT / "data" / "samples"


def _single_wall() -> ProjectModel:
    now = datetime.now(UTC)
    m = ProjectModel(
        projectId=uuid4(),
        createdAt=now,
        updatedAt=now,
        metadata=ProjectMetadata(name="Single Wall"),
        levels=[{"id": "level-ground", "name": "Ground Floor", "elevationM": 0.0, "floorToFloorHeightM": 3.0, "orderIndex": 0}],
        materials=default_materials(),
    )
    m.elements.walls = [
        WallElement(id="w1", levelId="level-ground", start=Point2D(x=0, y=0), end=Point2D(x=5, y=0))
    ]
    return m


def _110_wall_model() -> ProjectModel:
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
    m = ProjectModel(
        projectId=uuid4(),
        createdAt=now,
        updatedAt=now,
        metadata=ProjectMetadata(name="110-Wall Benchmark"),
        levels=[{"id": "level-ground", "name": "Ground Floor", "elevationM": 0.0, "floorToFloorHeightM": 3.0, "orderIndex": 0}],
        materials=default_materials(),
    )
    m.elements.walls = walls
    m.elements.openings = openings
    m.elements.slabs = [
        SlabElement(
            id="slab-b",
            levelId="level-ground",
            polygon=[Point2D(x=0, y=0), Point2D(x=cols * cell, y=0), Point2D(x=cols * cell, y=rows * cell), Point2D(x=0, y=rows * cell)],
        )
    ]
    return m


def _bench_one(label: str, model: ProjectModel) -> None:
    rates = demonstration_kolhapur_rates()
    t0 = time.perf_counter()
    qty = calculate_quantities_and_boq(model)
    t1 = time.perf_counter()
    est = calculate_cost_estimate(qty, rates)
    t2 = time.perf_counter()
    a_xlsx = export_xlsx(model, qty, est, rates)
    a_pdf = export_pdf(model, qty, est, rates)
    a_dxf = export_dxf(model)
    a_ifc = export_ifc(model)

    print(
        f"{label:22s} | walls={len(model.elements.walls):3d} | "
        f"qty={(t1-t0)*1000:6.1f} ms | cost={(t2-t1)*1000:5.1f} ms | "
        f"xlsx={a_xlsx.generation_ms:4d} ms | pdf={a_pdf.generation_ms:4d} ms | "
        f"dxf={a_dxf.generation_ms:4d} ms | ifc={a_ifc.generation_ms:4d} ms"
    )


def main() -> None:
    _bench_one("1. Single Wall", _single_wall())
    _bench_one(
        "2. Single Room",
        ProjectModel.model_validate(json.loads((SAMPLES / "golden_p2_01_room_with_door.json").read_text("utf-8"))),
    )
    _bench_one(
        "3. Single-Storey 2BHK",
        ProjectModel.model_validate(json.loads((SAMPLES / "golden_p2_11_2bhk_kolhapur_bim.json").read_text("utf-8"))),
    )
    _bench_one(
        "4. Two-Storey BIM",
        ProjectModel.model_validate(json.loads((SAMPLES / "golden_p2_10_two_storey_bim.json").read_text("utf-8"))),
    )
    _bench_one("5. 110-Wall + 18 Open", _110_wall_model())


if __name__ == "__main__":
    main()
