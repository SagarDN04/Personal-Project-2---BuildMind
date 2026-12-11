# 2D Architectural CAD Editor Architecture (`apps/web`)

Implemented in [DesignStudioPage.tsx](file:///C:/Sagar/Personal%20Project%202/BuildMind/apps/web/src/pages/DesignStudioPage.tsx), [StudioCanvas.tsx](file:///C:/Sagar/Personal%20Project%202/BuildMind/apps/web/src/editor2d/StudioCanvas.tsx), [openingHelpers.ts](file:///C:/Sagar/Personal%20Project%202/BuildMind/apps/web/src/editor2d/openingHelpers.ts), [coords.ts](file:///C:/Sagar/Personal%20Project%202/BuildMind/apps/web/src/editor2d/coords.ts), and [snapping.ts](file:///C:/Sagar/Personal%20Project%202/BuildMind/apps/web/src/editor2d/snapping.ts).

## Phase 2 Additions

- **Interactive BIM Tools**: Hosted Door (`D`) and Window (`N`) wall-projection placement with swing arcs and double-glazing lines, multi-point Slab Polygon (`L`) + room-derived slab generator, rectangular/circular Column (`C`), Beam (`B`), and Straight-Flight Staircase (`T`) tools.
- **Joined Wall Polygons & Sync Selection**: Walls display mitered corner & T-junction footprints derived from `geometry3d`; clicking any element in 2D highlights it synchronously in the 3D BIM viewer and opens its properties editor.

## Canvas & Coordinate Transforms

- **Konva.js + react-konva**: Multi-layer `<Stage>` separating adaptive grid/plot boundaries, inactive level ghosts + rooms + walls + drag handles, and transient drawing/snap previews.
- **Screen <-> World Mapping**: World `(x, y)` in meters (`+Y` up) maps to Konva pixels (`+Y` down) via `worldToScreen` and `screenToWorld`.
- **Pan & Zoom**: Cursor-centered mouse wheel zoom (`zoomAroundScreenPoint`), middle-mouse or `Space` drag panning, and `Zoom to Fit`.

## Snapping Engine

- Screen-space tolerance (`snapTolerancePx`, default `14 px`) converts to world-space meters (`tolerancePx / pixelsPerMeter`) on every pointer move.
- Deterministic priority order: `endpoint` > `intersection` > `midpoint` > `grid`.

## Interaction & Persistence Rules

- All live previews, ortho locking (`Shift` or Ortho toggle), and drag deltas run purely in transient client state at interactive frame rates — **no backend requests occur on pointer movement**.
- Finalized actions dispatch typed commands (`AddWall`, `MoveWall`, `UpdateWallProperties`, `DeleteElement`, `BatchCommand`, `AddLevel`, `UpdateLevel`, `DeleteLevel`, `UpdateRoomMetadata`, `UpdateProjectSettings`, `Undo`, `Redo`) through `CommandBus`.
- Frontend displays `Saved • rev N` only after PostgreSQL persistence is confirmed by the API.
