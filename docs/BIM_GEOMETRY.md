# Deterministic BIM Geometry & 3D Descriptor Engine

## Coordinate Mapping & Precision Policy
- Internal lengths, coordinates, elevations, offsets, thicknesses, and heights are validated as finite SI meters (`LINEAR_TOLERANCE_M = 1e-4`, `SNAP_TOLERANCE_M = 1e-3`).
- `packages/geometry/buildmind_geometry/bim3d.py` (`GEOMETRY_ENGINE_VERSION = "2.0.0"`) generates revision-tagged 3D descriptors (`Geometry3DResponse`) from the canonical `ProjectModel`.

## Wall Joins & Footprint Generation
- `topology.py` uses `shapely.STRtree` spatial indexing to accelerate neighbor queries and duplicate/overlap checks across levels.
- **L-Corner Miter Joins**: When two walls share an endpoint, inner and outer offset edge lines are intersected analytically (bounded to avoid extreme miter spikes at shallow acute angles), eliminating visual corner gaps and polygon overlap across mixed wall thicknesses (e.g., 230 mm exterior + 115 mm partition walls).
- **T-Junction Butt Trims**: An abutting wall terminating on an interior segment of a continuous host wall is trimmed cleanly to the host wall's nearest face, preventing overlapping wall footprint area from distorting 3D geometry or future Phase 3 BOQ calculations.
- **Validation Safeguard**: Openings placed near wall junctions check clear joined inset intervals (`OPENING_JUNCTION_CONFLICT`) so openings cannot collide with perpendicular abutting walls.

## Deterministic Rectangular Opening Segmentation
- Instead of runtime Three.js CSG booleans (which can introduce non-manifold sliver triangles), rectangular wall openings are segmented deterministically along each wall's axis `[0, L]`:
  - Full-height **`solid`** wall segments between openings.
  - Below-sill **`spandrel`** wall segments (`[baseZ, baseZ + sillHeightM]`) whenever `sillHeightM > LINEAR_TOLERANCE_M`.
  - Above-lintel **`header`** wall segments (`[baseZ + sillHeightM + heightM, baseZ + wallHeightM]`) whenever the opening top lies below the wall top.
- For joined multi-segment walls (`solid` / `spandrel` / `header`), each sub-interval uses wall centerline framing cleanly matched against mitered wall end caps.

## Slabs, Columns, Beams & Stairs Descriptors
- **Slabs**: Vertical extrusion `[elevationM + elevationOffsetM - thicknessM, elevationM + elevationOffsetM]` for conceptual floor/roof plates; overlaps at matching elevations (`<= 0.05 m`) exceeding `0.01 m²` are rejected (`OVERLAPPING_SLABS`).
- **Columns & Beams**: Vertical column cylinders/rotated boxes and horizontal 3D beams defined in canonical meters relative to host level elevation.
- **Straight-Flight Stairs**: Off-by-one invariant strictly enforced: `N` risers yield `riserHeightM = totalRiseM / riserCount` and `N - 1` horizontal treads (`stepIndex` `0 .. riserCount - 2`), rising monotonically to `(riserCount - 1) * riserHeightM`, followed by an optional landing polygon reaching `totalRiseM`.
