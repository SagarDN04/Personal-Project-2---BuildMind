# Testing & Benchmark Guide (Phase 4)

- **Backend, Quantity, Costing, Scheduling & Export Pytest (against PostgreSQL `buildmind_test`)**:
  ```powershell
  $env:BUILDMIND_TEST_DATABASE_URL = "postgresql+psycopg://buildmind:buildmind_dev@127.0.0.1:5434/buildmind_test"
  .\.venv\Scripts\python.exe -m pytest -v
  ```
- **Backend Lint (`ruff`)**: `.\.venv\Scripts\python.exe -m ruff check apps/api packages/geometry packages/quantity packages/costing packages/exporters packages/scheduling tests scripts`
- **Frontend & Schema Tests**: `npm test`
- **TypeScript & ESLint**: `npm run typecheck` and `npm run lint`
- **Production Build**: `npm run build`
- **Playwright Real-Browser 2D/3D/4D/5D E2E (with FastAPI on 8000 & Vite on 5173)**: `npm run test:e2e`
- **Benchmarks**:
  - Phase 1 (112 walls): `.\.venv\Scripts\python.exe scripts/benchmark_100_walls.py`
  - Phase 2 (110 walls + openings + slab): `.\.venv\Scripts\python.exe scripts/benchmark_phase2.py`
  - Phase 3 (5 scales — Quantity, Costing, XLSX/PDF/DXF/IFC): `.\.venv\Scripts\python.exe scripts/benchmark_phase3.py`
  - Phase 4 (20–1,000 activities — CPM, Resources, Cash Flow, S-Curve, EVM & Exports): `.\.venv\Scripts\python.exe scripts/benchmark_phase4.py`
