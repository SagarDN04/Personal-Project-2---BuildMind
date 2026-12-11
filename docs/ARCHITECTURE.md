# BuildMind Architecture

Modular monolith separating:
- `apps/web`: React + TypeScript + Vite (code-split lazy workspaces: `Dashboard`, `Projects`, `2D Studio` [2D/Split/3D], `3D View`, `Quantities`, `BOQ`, `Rates`, `Costing`, `Planning`, `Gantt` + CPM Network, `4D Sim` reusing Three.js geometry, `Progress` + EVM, `Cash Flow` + S-Curves, `Exports`, `Settings`, `Dev Console`)
- `apps/api`: FastAPI + SQLAlchemy 2.0 + Alembic + PostgreSQL `JSONB` (versioned `/api/v1` REST API)
- `packages/geometry`: Deterministic Shapely validation (`STRtree`), mitered/butt wall joins, room polygonizer & 3D descriptors (`2.0.0`)
- `packages/quantity`: Deterministic quantity takeoff & BOQ generator (`3.0.0`)
- `packages/costing`: Fixed-precision `Decimal` / paise 5D costing, versioned rate catalogs & scenarios (`3.0.0`)
- `packages/scheduling`: Deterministic WBS, Calendars, `FS/SS/FF/SF` CPM, Resources, Cost Allocation, Cash Flow, S-Curves, EVM & 4D Simulation (`4.0.0`)
- `packages/exporters`: Real multi-sheet `.xlsx` (estimate + 13-sheet schedule), vector `.pdf`, `.dxf` R2010, `.ifc` IFC4, `.csv`, `.json` (`3.0.0`)
- `packages/schema`: Synchronized Zod schemas + exported `project.schema.json`

Canonical building geometry passes exclusively through `CommandBus` (`bus.py`), while scheduling mutations pass through `PlanningService` (`planning_service.py`), preserving strict separation and immutable historical snapshots (`estimate_versions`, `schedule_versions`).
