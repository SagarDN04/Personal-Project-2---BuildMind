# BOQ-to-Activity Cost Allocation (`cost_allocation.py`)

Implemented in [cost_allocation.py](file:///C:/Sagar/Personal%20Project%202/BuildMind/packages/scheduling/buildmind_scheduling/cost_allocation.py).

## Financial Reconciliation Rules
- Links schedule activities to Phase 3 immutable `EstimateVersion` BOQ items (`CostAllocationRecord`) in fixed-precision `Decimal` / integer **paise**.
- **Anti-Double-Counting Guards**:
  - Forbids assigning costs to `summary` tasks (`SUMMARY_COST_ALLOCATION_FORBIDDEN`).
  - Forbids duplicate `(activityId, boqItemId)` allocations (`DUPLICATE_COST_ALLOCATION`).
  - Rejects allocations exceeding a BOQ line's priced budget (`ALLOCATION_EXCEEDS_BOQ_BUDGET`) or quantity (`ALLOCATION_EXCEEDS_BOQ_QUANTITY`), or allocations from unpriced BOQ items (`UNPRICED_BOQ_ALLOCATION`).
- **Budget Visibility**: Always preserves and displays `allocatedBudgetPaise + unallocatedBudgetPaise == estimateTotalPaise` so unscheduled contingencies, unpriced gaps, or overhead remain explicit.
