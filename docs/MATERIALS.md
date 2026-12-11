# Visual Material Library (`MATERIALS`)

## Overview
BuildMind Phase 2 introduces a canonical `MaterialDefinition` catalog stored per `ProjectModel.materials` and synchronized between 2D, 3D WebGL, PostgreSQL JSONB, Pydantic, and Zod.

> **Important Disclaimer**: Phase 2 material definitions govern **architectural visual appearance only** (`colorHex`, `roughness`, `metalness`, `opacity`, `textureHint`). Visual assignments do not establish verified structural capacity, thermal performance, fire ratings, or construction unit rates. Construction rates and BOQ costing belong to Phase 3.

## Supported Categories
- `masonry` (e.g., Burnt Clay Brick Masonry 230 mm, AAC Block Masonry 150 mm)
- `concrete` (e.g., RCC M25)
- `finish` (e.g., Cement Plaster Finish, Ceramic Tile)
- `timber` (e.g., Seasoned Teak / Flush Timber Door)
- `glazing` (e.g., uPVC Glazed Window — translucent PBR opacity `0.45`)
- `metal` (e.g., Structural Steel Section)
- `stone` (e.g., Kota / Shahabad Stone, custom Kolhapur Laterite Stone)
- `other`

## Commands & Referential Integrity
- `AddMaterial`, `UpdateMaterial`, and `AssignMaterial` pass through `CommandBus` with full Undo/Redo support.
- `validate_project_geometry` enforces `INVALID_MATERIAL_REFERENCE` checks across every wall, opening, slab, column, beam, and stair before committing any transaction.
- `GET /api/v1/projects/{projectId}/materials` exposes the authoritative list for a project.
