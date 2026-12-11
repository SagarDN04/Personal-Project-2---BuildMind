# Cumulative S-Curve Engine (`s_curves.py`)

Implemented in [s_curves.py](file:///C:/Sagar/Personal%20Project%202/BuildMind/packages/scheduling/buildmind_scheduling/s_curves.py).

## Series & Missing-Data Honesty
- Computes `daily`, `weekly`, and `monthly` cumulative INR time-series:
  - `currentPlannedInr` (Cumulative PV on current schedule)
  - `baselinePlannedInr` (Cumulative PV on saved baseline when present, else `null`)
  - `earnedValueInr` & `actualCostInr` (Cumulative recorded EV and AC up to latest reported `statusDate`)
  - `physicalProgressPct` & `costWeightedProgressPct` (tracked separately so cost-weighted progress is never conflated with physical unit completion)
- **Zero Fabrication Rule**: Periods beyond the latest recorded progress `statusDate` leave `earnedValueInr` and `actualCostInr` as `null` (`hasActualProgressData = false` when zero progress exists).
