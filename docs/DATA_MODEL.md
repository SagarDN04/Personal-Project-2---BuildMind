# Canonical Data Model (`schemaVersion: "1.0.0"`)

Defined in [schema.py](file:///C:/Sagar/Personal%20Project%202/BuildMind/apps/api/buildmind/schema.py), exported to [project.schema.json](file:///C:/Sagar/Personal%20Project%202/BuildMind/packages/schema/project.schema.json), and mirrored in [index.ts](file:///C:/Sagar/Personal%20Project%202/BuildMind/packages/schema/index.ts).

- Internal length unit: SI meters (`m`); display units configurable (`m|cm|mm|ft|in`, `sqm|sqft`, `cum|cuft`).
- Region: `India` / `Maharashtra` / `Kolhapur`, `INR`, `Asia/Kolkata`.
- `elements.rooms` stores wall-derived `RoomElement`s synchronized deterministically by `CommandBus`, with `metadata` explicitly recording `centerlineAreaSqm`, `centerlinePerimeterM`, `clearAreaSqm`, `clearPerimeterM`, `clearPolygon`, and `wallIds`.
- **Phase 2 Canonical BIM Entities** (backward-compatible within `schemaVersion: "1.0.0"`):
  - `OpeningElement`: `offsetAlongWallM` from host `wall.start` to opening start edge, `leafCount` (`1 | 2`), `frameThicknessM`, `swingDirection`, `sillHeightM`, `materialId`.
  - `SlabElement`: closed polygon plate (`source: "manual" | "room_derived"`, `associatedRoomId`, `thicknessM`, `elevationOffsetM`, `materialId`).
  - `ColumnElement`: conceptual `rectangular` or `circular` massing (`position`, `widthM`, `depthM`, `diameterM`, `heightM`, `rotationDeg`, `materialId`).
  - `BeamElement`: conceptual span (`start`, `end`, `widthM`, `depthM`, `elevationM`, `materialId`).
  - `StairElement`: straight-flight stair (`start`, `directionDeg`, `widthM`, `totalRiseM`, `riserCount`, `treadDepthM`, `landingLengthM`, optional `destinationLevelId`).
  - `MaterialDefinition`: visual appearance fields (`colorHex`, `roughness`, `metalness`, `opacity`, `textureHint`) seeded with 9 architectural defaults.
