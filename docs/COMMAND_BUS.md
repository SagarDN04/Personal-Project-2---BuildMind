# Centralized Command Bus & Planning Command Boundary

## Canonical BIM Command Bus ([bus.py](file:///C:/Sagar/Personal%20Project%202/BuildMind/apps/api/buildmind/bus.py))
Every authoritative geometric/model mutation passes through `CommandBus`:
- Walls (`AddWall`, `MoveWall`, `UpdateWallProperties`), Openings (`AddOpening`, `UpdateOpening`), Slabs/Columns/Beams/Stairs, Materials, Levels/Rooms, `DeleteElement`, `BatchCommand`, `Undo`, `Redo`.

## Phase 4 Transactional Planning Service ([planning_service.py](file:///C:/Sagar/Personal%20Project%202/BuildMind/apps/api/buildmind/services/planning_service.py))
Schedule mutations pass through `execute_schedule_command` using PostgreSQL `FOR UPDATE` row locking and `expectedRevision` checks (`409 SCHEDULE_REVISION_CONFLICT`):
- WBS: `AddWBS`, `UpdateWBS`, `DeleteWBS` (acyclic tree verification)
- Activities & Dependencies: `AddActivity`, `UpdateActivity`, `DuplicateActivity`, `DeleteActivity`, `AddDependency`, `DeleteDependency` (with pre-commit DAG cycle rejection & `cyclePath`)
- Calendars, Resources, Cost & Settings: `UpdateCalendar`, `AssignResource`, `AllocateCost`, `RemoveCostAllocation`, `UpdatePaymentTerms`, `UpdateScheduleSettings`, `LinkEstimateVersion`
- Never mutates canonical BIM geometry from Gantt or planning actions.
