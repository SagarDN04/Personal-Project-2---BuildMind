# REST API Reference (`/api/v1`)

- **Core / Geometry / 3D / Estimation (Phases 0–3)**: `/health`, `/ready`, `/projects`, `/commands`, `/history`, `/previews`, `/geometry`, `/geometry/3d`, `/materials`, `/quantities`, `/boq`, `/estimates`, `/rate-catalogs`, `/rates`, `/exports`.
- **Phase 4 Global Planning Catalogs**:
  - `GET /api/v1/calendars`, `GET /api/v1/productivity-records`
- **Phase 4 Project Scheduling & Project Controls (`/api/v1/projects/{projectId}/schedules...`)**:
  - `GET /schedules`, `POST /schedules`, `GET /schedules/{scheduleId}` (surfaces `isGeometryStale` & `isEstimateStale`)
  - `POST /schedules/{scheduleId}/commands` (`409 SCHEDULE_REVISION_CONFLICT` on stale revision, `422 DEPENDENCY_CYCLE_DETECTED` with `cyclePath` on cyclic graphs)
  - `POST /schedules/{scheduleId}/generate/preview` & `POST .../generate/approve`
  - `POST /schedules/{scheduleId}/calculate`, `GET /schedules/{scheduleId}/critical-path`
  - `GET /schedules/{scheduleId}/versions`, `POST /schedules/{scheduleId}/baselines`, `POST /schedules/{scheduleId}/compare`, `POST /schedules/{scheduleId}/what-if`
  - `GET /schedules/{scheduleId}/simulation?mode=baseline|current|actual&queryDate=...`
  - `GET /schedules/{scheduleId}/resources`, `GET /schedules/{scheduleId}/cashflow`, `GET /schedules/{scheduleId}/s-curve`, `GET /schedules/{scheduleId}/earned-value`
  - `POST /schedules/{scheduleId}/progress`, `GET /schedules/{scheduleId}/progress`
- **Phase 4 Export Formats (`POST /api/v1/projects/{projectId}/exports`)**: `schedule_xlsx` (13 sheets), `schedule_pdf`, `schedule_csv`, `schedule_json`.

