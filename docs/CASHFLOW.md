# Time-Phased Expenditure & Cash-Flow Forecast (`cashflow.py`)

Implemented in [cashflow.py](file:///C:/Sagar/Personal%20Project%202/BuildMind/packages/scheduling/buildmind_scheduling/cashflow.py) and [CashFlowSCurvePage.tsx](file:///C:/Sagar/Personal%20Project%202/BuildMind/apps/web/src/pages/CashFlowSCurvePage.tsx).

## Time-Phased Expenditure
- Distributes every activity's allocated cost across its CPM early working dates according to `costProfile` (`uniform`, `front_loaded`, `back_loaded`, `milestone_end`).
- Integer paise rounding places exact residual paise onto the final working slot so `sum(daily_expenditure) == allocatedBudgetPaise` to the exact paisa.

## Contractual Payment Terms
- When `paymentTerms.configured == false`, the report explicitly labels itself **`Planned Expenditure Forecast (Contractual Payment Terms Not Configured)`** with zero assumed payment timing.
- When configured (`owner | contractor` perspective, `advancePct`, `billingIntervalDays`, `paymentLagDays`, `retentionPct`, `retentionReleaseAtEnd`), computes expected payment outflows, cumulative payments, net cash flow, and peak funding requirement across `daily | weekly | monthly` periods.
