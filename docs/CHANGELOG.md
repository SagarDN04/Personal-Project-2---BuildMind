# Changelog

## [0.5.0-phase4] - 2026-12-11

### Added
- **Deterministic 4D/5D Scheduling Package** (`packages/scheduling/buildmind_scheduling/`, `SCHEDULING_ENGINE_VERSION = "4.0.0"`): Added typed Pydantic models (`PlanningSchedule`, `WBSNode`, `ScheduleActivity`, `ActivityDependency`, `ConstructionCalendar`, `ProductivityRecord`, `CostAllocationRecord`, `ProgressRecord`, `PaymentTermsConfig`), `O(1)` cached working-calendar date engine (`Asia/Kolkata`, Mon–Sat/Mon–Fri/Continuous + holidays), demonstration productivity records, preview-before-approve BIM/BOQ activity generator, `FS/SS/FF/SF` + DFS cycle-path CPM engine with driving critical path tracing, resource over-allocation detector, Decimal/paise BOQ cost reconciliation, `daily/weekly/monthly` time-phased expenditure & contractual cash flow, missing-data-honest S-curves, exact EVM (`BAC/PV/EV/AC/CV/SV/CPI/SPI/EAC/ETC/VAC`), What-If scenario evaluator, and 4D timeline state engine (`baseline | current | actual`).
- **PostgreSQL & REST API Extensions**: Alembic migration `20261211_0003` (`21` total tables), transactional `PlanningRepository` + `PlanningService`, `routers/scheduling.py` (18 planning/analytics/progress endpoints), and 13-sheet `schedule_xlsx` / vector-Gantt `schedule_pdf` / `schedule_csv` / `schedule_json` deliverables (`schedule_exporter.py`).
- **Frontend 4D BIM & Project Controls UI** (`apps/web`): Added synchronized Zod schemas & `HttpBuildMindApi` client, code-split lazy pages (`ConstructionPlanningPage`, `GanttWorkspacePage`, `Simulation4DPage` reusing cached Three.js `Viewer3DCanvas` meshes, `ProgressTrackingPage`, `CashFlowSCurvePage`), custom SVG `InteractiveGanttAndNetwork` (Gantt + CPM Network Diagram toggle), compact single-row `TopNav`, fixed-height studio contextual bar, and global notification banners.
- **Fixtures, Tests, Benchmarks & Documentation**: Added `data/samples/golden_p4_2storey_plan.json`, Golden CPM/EVM/4D/API tests (`test_scheduling_phase4.py`, `test_api_phase4.py`), `apps/web/tests/phase4.test.tsx`, `scripts/benchmark_phase4.py` (`1,000` activities CPM in `35.73 ms`), Playwright E2E spec (`phase4_planning_4d_evm.spec.ts`), 14 new Phase 4 docs, and updated all existing docs.

## [0.4.0-phase3] - 2026-12-11
- Added `packages/quantity`, `packages/costing`, `packages/exporters` (`xlsx`, `pdf`, `dxf`, `ifc`, `json`), migration `20261211_0002`, and 5D estimation UI.

## [0.3.0-phase2] - 2026-12-10
- Added `SlabElement`, `ColumnElement`, `BeamElement`, `StairElement`, `STRtree` mitered/butt wall joins, `bim3d.py`, and React Three Fiber 3D BIM viewer.

## [0.2.0-phase1] - 2026-12-10
- Added Konva 2D CAD Studio, priority snapping, typed measurements, automatic room detection, and floor management.

## [0.1.0-phase0] - 2026-12-10
- Initial Phase 0 foundation, PostgreSQL JSONB persistence, Alembic `20261210_0001`, `CommandBus`, and Verification Console.
