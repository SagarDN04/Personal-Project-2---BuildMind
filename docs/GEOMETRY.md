# Deterministic Geometry, Topology, and Room Detection

Implemented in [packages/geometry](file:///C:/Sagar/Personal%20Project%202/BuildMind/packages/geometry/buildmind_geometry/__init__.py) using **Shapely 2.0.7**.

## Coordinate Convention & Tolerances

- **Internal Coordinate System**: Local Cartesian `(x, y)` in **SI meters** (`+X` East/Right, `+Y` North/Up). Elevation is defined per building `Level.elevationM`.
- **Linear Tolerance (`LINEAR_TOLERANCE_M`)**: `1e-4 m` (`0.1 mm`) for strict equality, segment duplication, and overlap checks.
- **Snap Clustering Tolerance (`SNAP_TOLERANCE_M`)**: `1e-3 m` (`1.0 mm`) for endpoint clustering and T-junction noding during room detection.
- **Bounds**: Wall length `>= 0.05 m`, thickness `[0.05, 2.0] m`, height `[0.5, 20.0] m`, room area `>= 0.25 m²`.

## Wall Topology & Footprints

- **Centerlines & Joined Footprints**: Walls are stored canonically by centerline `start` -> `end` and `thicknessM`. Phase 2 upgrades footprint generation in [topology.py](file:///C:/Sagar/Personal%20Project%202/BuildMind/packages/geometry/buildmind_geometry/topology.py) with `STRtree`-indexed mitered L-corner joins and T-junction butt trims, eliminating unintended overlap across mixed wall thicknesses (see [BIM_GEOMETRY.md](file:///C:/Sagar/Personal%20Project%202/BuildMind/docs/BIM_GEOMETRY.md)).
- **Opening, Slab, Column, Beam & Stair Rules**: See [ARCHITECTURAL_ELEMENTS.md](file:///C:/Sagar/Personal%20Project%202/BuildMind/docs/ARCHITECTURAL_ELEMENTS.md) and [bim3d.py](file:///C:/Sagar/Personal%20Project%202/BuildMind/packages/geometry/buildmind_geometry/bim3d.py) (`GEOMETRY_ENGINE_VERSION = "2.0.0"`).
- **Intentional Intersections vs. Overlaps**: Single-point T-junctions and crossings (`Point` intersections) are valid architectural topology; 1D collinear segment overlaps (`LineString` length `> 1e-4 m`) are rejected with `OVERLAPPING_WALL_GEOMETRY` or `DUPLICATE_WALL_GEOMETRY`.

## Automatic Room Detection & Area Convention

1. Collect walls for the target `levelId`, snap endpoints/T-junction touches within `1e-3 m`, node via `shapely.ops.unary_union`, and extract minimal elementary faces via `shapely.ops.polygonize`.
2. **Centerline-Bounded Area & Perimeter**: Area and perimeter of the centerline polygon.
3. **Clear Internal Floor Area & Perimeter**: Computed deterministically by subtracting the level's unioned wall footprints from the centerline polygon (`centerline_poly.difference(wall_footprints_union)`). Centerline area is **never** labeled as clear usable area.
4. **Gross Area**: Area of `unary_union([centerline_polygons, wall_footprints_union])`.
5. **Metadata Preservation**: Existing `RoomElement` IDs, names, and metadata are preserved across topology edits via IoU (`>= 0.5`) or centroid containment; unclosed wall loops produce no false rooms and report `unclosedWallIds`.
