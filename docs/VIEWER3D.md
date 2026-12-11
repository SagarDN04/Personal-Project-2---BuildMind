# BuildMind 3D BIM Viewer (`apps/web/src/viewer3d`)

## Architecture & Authoritative Synchronization
- The 3D viewer renders strictly derived meshes generated from canonical revision-tagged descriptors (`GET /api/v1/projects/{projectId}/geometry/3d`).
- **Non-negotiable invariant**: Orbiting, panning, zooming, camera projection changes, floor isolation, section planes, and PNG screenshot exports NEVER mutate canonical building geometry. All model edits dispatch typed commands through `CommandBus` (`POST /api/v1/projects/{projectId}/commands`).
- Clicking any 3D mesh sets `selectedElement` in Zustand using stable canonical IDs (`wall`, `opening`, `slab`, `column`, `beam`, `stair`), immediately highlighting the corresponding entity in the 2D Konva canvas and opening its editor in the Properties panel.

## Coordinate Convention
- **Canonical BuildMind Coordinates (meters)**: `+X = East`, `+Y = North`, `+Z = Elevation (Up)`.
- **Three.js Scene Coordinates (right-handed, meters)**: `+X = East`, `+Y = Elevation (Up)`, `-Z = North` (`threePos = [x_can, z_can, -y_can]`).
- Extruded polygons (`THREE.Shape` in canonical XY) are rotated rigidly around local X by `-Math.PI / 2` (`det = +1`) and translated to `baseElevationM`, preserving outward face winding and vertex normals.

## Rendering & Navigation Features
- **Workspace Modes**: `2D`, `3D`, and synchronized `Split` workspace + dedicated `3D View` navigation route.
- **Cameras & Presets**: Perspective (`PerspectiveCamera`) and Orthographic (`OrthographicCamera`) switching, `OrbitControls` with damping, plus `Isometric`, `Top`, `Front`, `Side`, and `Fit` presets computed from canonical bounding boxes.
- **Walkthrough Navigation**: Toggleable `Walk` mode enabling `WASD`/Arrow horizontal exploration at camera height; `Escape` exits cleanly back to `OrbitControls`.
- **Floor Visibility**: `All Floors`, `Active Floor Only`, `Ghost Inactive Floors` (translucent inactive levels), plus individual floor visibility toggles.
- **Inspection Controls**: Wireframe mode, X-Ray walls, toggleable sun directional shadow map, dynamic hardware `THREE.Plane` Section Cut along horizontal `Z`, East `X`, or North `Y` axes, and Canvas-sprite offline room labels.
- **Resource Disposal & PNG Export**: `BufferGeometry` and `CanvasTexture` instances are explicitly `.dispose()`d on geometry updates/unmount. PNG export forces an on-demand `gl.render(scene, camera)` with `preserveDrawingBuffer: true` and downloads `<project>-rev<N>-3d.png`.
- **WebGL Resilience**: Wrapped in `WebGLErrorBoundary` so browsers without WebGL fail gracefully without crashing the 2D CAD workspace.
