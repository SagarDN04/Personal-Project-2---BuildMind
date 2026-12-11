# BuildMind — AI-Powered Construction Design & Planning Studio

BuildMind is a web-based construction design, BIM modelling, estimation, scheduling, and compliance platform designed with an initial regional focus on **Kolhapur, Maharashtra, India**.

> **Current Phase:** Phase 4 — 4D BIM, Construction Scheduling, CPM, Gantt, Cash Flow & S-Curves (Completed & Verified)

## Implemented Capabilities

- **Phase 0**: Canonical `ProjectModel` (`schemaVersion: "1.0.0"`), synchronized Pydantic/JSON Schema/Zod contracts, centralized `CommandBus`, optimistic concurrency, idempotency, persistent Undo/Redo, human-in-the-loop previews, and PostgreSQL `JSONB` persistence.
- **Phase 1**: Konva 2D CAD Studio with cursor-centered zoom, pan, adaptive grid, priority snapping, continuous wall drawing, typed precision dimensions (`m`, `mm`, `ft-in`), rectangle room batch creation, Shapely wall topology & room detection, multi-level management, and keyboard shortcuts.
- **Phase 2**: Synchronized 2D/3D BIM workspace (`2D | Split | 3D` + `3D View`) with hosted Doors & Windows, `STRtree`-accelerated mitered corners & T-junction butt trims, conceptual Slabs, Columns, Beams, Straight-Flight Stairs, Visual Material Library, React Three Fiber 3D viewer, and PNG export.
- **Phase 3**: Deterministic Shapely-derived Quantity Takeoff (`packages/quantity`, v3.0.0), BOQ Workspace, Regional Kolhapur Demonstration Rate Catalog (`cat-kolhapur-demo`), Decimal/Paise 5D Cost Estimation (`packages/costing`, v3.0.0), Immutable Estimate Revisions, Scenario Comparison, and Exports (`XLSX`, `PDF`, `DXF R2010`, `IFC4`, `JSON`).
- **Phase 4**: Deterministic 4D/5D Scheduling & Project Controls (`packages/scheduling`, v4.0.0) with WBS, Construction Calendars (`Asia/Kolkata`, `O(1)` lookup), Demonstration Productivity Rates, Human-in-the-Loop Activity Generator, `FS/SS/FF/SF` + Cycle Path Rejection CPM Engine, Custom SVG Interactive Gantt & Network Diagram, Resource Demand Conflict Detection, Immutable Schedule Baselines, 4D BIM Timeline Simulation (`Baseline | Current | Actual`), BOQ Cost Allocation, Time-Phased Cash Flow, S-Curves, Earned Value Management (EVM), Append-Only Progress Logs, and 13-Sheet Schedule XLSX/PDF/CSV/JSON Exports.

## Quick Start (Windows PowerShell)

```powershell
# 1. Start PostgreSQL container (if not running) and apply Alembic migrations
.\.venv\Scripts\python.exe -m alembic upgrade head

# 2. Start Backend (Terminal 1)
.\.venv\Scripts\python.exe -m uvicorn buildmind.main:app --app-dir apps/api --host 127.0.0.1 --port 8000

# 3. Start Frontend (Terminal 2)
npm run dev
```

Open http://127.0.0.1:5173 (Studio) and http://127.0.0.1:8000/docs (API docs).
