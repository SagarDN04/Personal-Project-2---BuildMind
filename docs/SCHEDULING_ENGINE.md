# BuildMind Deterministic Scheduling Engine (`SCHEDULING_ENGINE_VERSION = "4.0.0"`)

Implemented in [packages/scheduling/buildmind_scheduling/](file:///C:/Sagar/Personal%20Project%202/BuildMind/packages/scheduling/buildmind_scheduling/__init__.py).

## Core Principles
- **Canonical Isolation**: The scheduling domain (`PlanningSchedule`) is a distinct, revision-tracked planning model referencing immutable canonical `ProjectModel` revisions, `QuantityRun` IDs, and immutable `EstimateVersion` IDs (`sourceProjectRevision`, `sourceQuantityRunId`, `sourceEstimateVersionId`). It never mutates BIM geometry directly.
- **Transactional Command Boundary**: All schedule edits (`AddWBS`, `AddActivity`, `UpdateActivity`, `AddDependency`, `UpdateCalendar`, `AllocateCost`, `UpdatePaymentTerms`, etc.) execute through [planning_service.py](file:///C:/Sagar/Personal%20Project%202/BuildMind/apps/api/buildmind/services/planning_service.py) with `expectedRevision` optimistic concurrency (`409 SCHEDULE_REVISION_CONFLICT`) and full pre-commit CPM + cost allocation validation.
- **Human-in-the-Loop Activity Generation**: [activity_generator.py](file:///C:/Sagar/Personal%20Project%202/BuildMind/packages/scheduling/buildmind_scheduling/activity_generator.py) generates a reviewable `GeneratedSchedulePreview` linking BIM element IDs and BOQ items, explicitly flagging unmodelled templates (site prep, excavation, foundation, MEP) separately from measured BIM elements. Re-approving merges without duplicating existing activities.

## Disclaimer
Construction schedules are preliminary planning outputs depending on resource mobilization, procurement, site conditions, curing, and statutory approvals. They are **not** resource-leveled unless explicitly stated and require professional project controls review.
