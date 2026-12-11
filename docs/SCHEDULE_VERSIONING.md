# Schedule Baselines, Versioning & What-If Analysis

Implemented in [planning_repo.py](file:///C:/Sagar/Personal%20Project%202/BuildMind/apps/api/buildmind/repositories/planning_repo.py), [comparisons.py](file:///C:/Sagar/Personal%20Project%202/BuildMind/packages/scheduling/buildmind_scheduling/comparisons.py), and PostgreSQL table `schedule_versions`.

## Baseline Immutability & Stale Detection
- Saving a baseline (`POST /api/v1/projects/{projectId}/schedules/{scheduleId}/baselines`) freezes a complete `schedule_json` + `cpm_result_json` snapshot (`schedule_version` 1, 2, ...). Subsequent duration edits, calendar changes, or progress updates never overwrite saved baselines.
- Whenever the canonical BIM `ProjectModel.revision` or saved `EstimateVersion` advances past `sourceProjectRevision` / `sourceEstimateVersionId`, `listSchedules` and `getSchedule` flag `isGeometryStale = true` / `isEstimateStale = true` cleanly for user-reviewed regeneration.

## Baseline Comparison & What-If Scenarios
- `compare_schedules` calculates `durationDeltaDays`, `finishCalendarDeltaDays`, `criticalPathChanged`, and per-activity deltas (`unchanged | modified | added | removed`).
- `evaluate_what_if_scenario` previews crew multipliers, activity delays, start date shifts, or calendar switches on an isolated copy without mutating saved schedules or building geometry.
