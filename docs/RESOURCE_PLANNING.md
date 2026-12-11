# Resource & Crew Demand Planning (`resource_analysis.py`)

Implemented in [resource_analysis.py](file:///C:/Sagar/Personal%20Project%202/BuildMind/packages/scheduling/buildmind_scheduling/resource_analysis.py).

## Capabilities
- Aggregates daily labour crew and equipment demand across CPM early-date working days `[earlyStartDate, earlyFinishDate]` respecting each activity's assigned working calendar.
- Reports `peakDemandUnits`, `totalAssignedUnitsDays`, and exact calendar dates where `demandUnits > maxUnitsPerDay` (`overAllocationDates`) in `ResourceDemandReport`.
- **Important Notice**: CPM schedules set `resourceLeveled = false` and explicitly state in UI and exported XLSX/PDF reports that resource conflicts are detected without claiming automatic resource-constrained leveling (advanced resource optimization is reserved for Phase 6).
