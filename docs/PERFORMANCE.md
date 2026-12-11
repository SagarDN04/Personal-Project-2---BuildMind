# BuildMind Performance Benchmark Report (Phases 3 & 4)

## Phase 4 Multi-Scale Scheduling Benchmark (`scripts/benchmark_phase4.py`, 2026-12-11)
- **Optimization**: `O(1)` working-calendar date LUT (`_build_working_lut`) + `O(N+E)` graph validation replaced day-by-day iteration, achieving **>250x speedup** at 1,000 activities (`9,856.83 ms` → `35.73 ms`).

| Activities | CPM + Calendar | Resource Demand | Cash Flow | S-Curve + EVM | Schedule XLSX + PDF |
|---:|---:|---:|---:|---:|---:|
| 20 | 5.90 ms | 0.45 ms | 0.63 ms | 0.92 ms | 101.7 ms |
| 100 | 3.86 ms | 1.93 ms | 2.46 ms | 3.97 ms | 156.7 ms |
| 500 | 17.25 ms | 9.87 ms | 11.96 ms | 19.16 ms | skipped |
| 1,000 | 35.73 ms | 62.89 ms | 24.74 ms | 40.01 ms | skipped |

## Frontend Code-Splitting (`npm run build`, Vite `7.3.8`)
- Initial entry bundle: **`304.63 kB`** (`dist/assets/index-MdWVqGWt.js`, gzip `85.28 kB`).
- Heavy 3D/Charting/Planning workspaces stay isolated in lazy chunks (`Viewer3DCanvas` `854.74 kB`, `BarChart` `396.21 kB`, `DesignStudioPage` `390.02 kB`, `ConstructionPlanningPage` `21.14 kB`, `CashFlowSCurvePage` `18.06 kB`, `GanttWorkspacePage` `16.54 kB`, `Simulation4DPage` `9.23 kB`, `ProgressTrackingPage` `8.13 kB`). Three.js is not loaded on non-3D planning/BOQ routes.
