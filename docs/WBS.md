# Work Breakdown Structure (WBS)

Implemented in [wbs.py](file:///C:/Sagar/Personal%20Project%202/BuildMind/packages/scheduling/buildmind_scheduling/wbs.py).

## Features
- Default 8-group residential WBS (`1 Project Planning`, `2 Site Prep/Foundation [Unmodelled]`, `3 Structural Frame/Slabs/Staircase`, `4 Masonry`, `5 Doors & Windows`, `6 MEP [Allowance]`, `7 Finishes`, `8 Handover`) explicitly tagging `scopeClassification` as `measured`, `user_defined`, or `allowance`.
- `AddWBS`, `UpdateWBS`, and `DeleteWBS` commands enforce `validate_wbs_tree` (unique IDs, existing parents, and strict acyclicity) and reject deletion while child nodes or activities remain linked.
- `rollup_wbs_metrics` computes hierarchical earliest start, latest finish, summed allocated paise cost, and cost-weighted progress per WBS node without double-counting summary tasks.
