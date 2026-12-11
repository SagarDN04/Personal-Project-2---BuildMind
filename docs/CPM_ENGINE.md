# Critical Path Method (CPM) & Graph Validation Engine

Implemented in [graph_validation.py](file:///C:/Sagar/Personal%20Project%202/BuildMind/packages/scheduling/buildmind_scheduling/graph_validation.py) and [cpm.py](file:///C:/Sagar/Personal%20Project%202/BuildMind/packages/scheduling/buildmind_scheduling/cpm.py).

## Graph Validation & Precedence Relationships
- Validates unique activity IDs, existing WBS & activity references, forbids self-loops & duplicate edges, and runs Kahn topological sorting with DFS cycle path extraction (`DEPENDENCY_CYCLE_DETECTED`, e.g., `MS-99 -> ... -> MS-00`).
- Supports **Finish-to-Start (`FS`)**, **Start-to-Start (`SS`)**, **Finish-to-Finish (`FF`)**, and **Start-to-Finish (`SF`)**, positive lags, optional negative leads (`allowNegativeLag`), and date-bridged multi-calendar edges (`Mon-Fri` → `Mon-Sat`). Ambiguous mixed-calendar `SF` or negative-lag edges across different calendars are explicitly rejected (`UNSUPPORTED_MIXED_CALENDAR_LAG`).

## Forward/Backward Pass, Float & Driving Critical Path
- Supports schedule constraints: `asap`, `snet`, `fnlt`, `mso`, `mfo`, plus project `targetFinishDate` producing deterministic negative float (`negativeFloatDays`) and `CONSTRAINT_CONFLICT` diagnostics.
- Computes `Early Start (ES)`, `Early Finish (EF)`, `Late Start (LS)`, `Late Finish (LF)`, `Total Float (LS - ES)`, and `Free Float`.
- **Actual Driving Network Verification**: Rather than naively marking every zero-float activity critical, `calculate_cpm_schedule` traces driving edges where `abs(edge_ES - ES(v)) <= 1e-6`, `abs(TF(u) - TF(v)) <= 1e-4`, and `TF <= min(0, min_tf) + 1e-6` backward from critical terminal nodes, extracting exact parallel `criticalPaths`.
