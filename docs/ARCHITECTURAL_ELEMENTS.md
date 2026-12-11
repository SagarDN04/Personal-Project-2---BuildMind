# Phase 2 Architectural Elements & Commands

## Hosted Openings (`OpeningElement` — Doors, Windows, Generic Openings)
- **Canonical Reference**: Hosted on a wall (`hostWallId`), where `offsetAlongWallM` is measured along the wall centerline from `wall.start` to the **start edge** of the opening (`[offsetAlongWallM, offsetAlongWallM + widthM]`).
- **Door Features**: Single-leaf (`leafCount: 1`) or double-leaf (`leafCount: 2`), swing modes (`left_in`, `left_out`, `right_in`, `right_out`, `sliding`, `none`), configurable presets (`0.75 m`, `0.90 m`, `1.00 m`, `1.20 m`, default `2.10 m` height). Rendered with wall gap cut, swing arcs in 2D, and jamb/head/open leaf geometry in 3D.
- **Window Features**: Editable width (`0.60 m`, `0.90 m`, `1.20 m`, `1.50 m` presets), height, and `sillHeightM`. Rendered with double glazing lines in 2D and perimeter frame + mullion + translucent glazing in 3D.
- **2D+3D Overlap Validation**: `validator.py` verifies both horizontal extent overlap along `hostWallId` AND vertical interval overlap `[sillHeightM, sillHeightM + heightM]` (permitting stacked clerestory windows above lower windows while rejecting physical collisions).
- **Commands**: `AddOpening`, `UpdateOpening`, and `DeleteElement` (plus cascading removal when deleting a host wall with `cascadeHostedOpenings=true`).

## Conceptual Floor Slabs (`SlabElement`)
- Polygon plates created via interactive multi-point **Slab** drawing tool (`AddSlab` with `source="manual"`) or one-click **"Generate Room Slab"** on any detected closed room (`source="room_derived"`, `associatedRoomId`).
- Supports editable `thicknessM`, `elevationOffsetM`, material assignment (`UpdateSlab`), and non-overlap checks.
- **Disclaimer**: Slab thickness is a conceptual BIM massing parameter, not a structural slab design.

## Conceptual Columns (`ColumnElement`) & Beams (`BeamElement`)
- **Columns**: Rectangular (`widthM × depthM`, rotated `rotationDeg`) or circular (`diameterM`), vertical height, host level elevation.
- **Beams**: Start-to-end span, `widthM`, `depthM`, top elevation (`elevationM`), rendered as overhead dashed projections in 2D and 3D prisms.
- **Disclaimer**: Conceptual architectural massing only — no reinforcement, load-path analysis, or structural safety certification.

## Preliminary Straight-Flight Staircase (`StairElement` MVP)
- Interactive 2-click placement (start point + flight direction angle), configurable `widthM`, `totalRiseM`, `riserCount`, `treadDepthM`, optional `landingLengthM`, and optional `destinationLevelId`.
- **Deterministic Step Rule**: Validates riser proportion (`0.08 m <= totalRiseM / riserCount <= 0.30 m`) and constructs `riserCount - 1` treads (avoiding off-by-one geometry).
- Complex L-shaped, U-shaped, helical, and spiral stairs are deferred with explicit notice.
