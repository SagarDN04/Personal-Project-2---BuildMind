# Append-Only Construction Progress Tracking

Implemented in [planning_repo.py](file:///C:/Sagar/Personal%20Project%202/BuildMind/apps/api/buildmind/repositories/planning_repo.py), [scheduling.py](file:///C:/Sagar/Personal%20Project%202/BuildMind/apps/api/buildmind/routers/scheduling.py), and [ProgressTrackingPage.tsx](file:///C:/Sagar/Personal%20Project%202/BuildMind/apps/web/src/pages/ProgressTrackingPage.tsx).

## Rules & Validation
- Every site progress submission (`POST /api/v1/projects/{projectId}/schedules/{scheduleId}/progress`) inserts an immutable, timestamped row into `progress_records` rather than overwriting previous status reports.
- Validates `0 <= physicalPercentComplete <= 100`, `actualCostInr >= 0`, valid `activityId`, and `actualFinish >= actualStart` when both are provided.
- Supports `not_started`, `in_progress`, `completed`, and `on_hold` states while computing `isDelayed` independently (`statusDate > earlyFinishDate` while not completed), so an activity can be simultaneously `in_progress` and `delayed`.
