# 5D Cost Estimation Engine (`COST_ENGINE_VERSION = "3.0.0"`)

Implemented in [packages/costing/buildmind_costing/](file:///C:/Sagar/Personal%20Project%202/BuildMind/packages/costing/buildmind_costing/estimate_engine.py).

## Fixed-Precision Financial Arithmetic (`decimal_utils.py`)
- All INR currency totals and unit rate multiplications use Python `decimal.Decimal` (`ROUND_HALF_UP`, 2 decimal places) and integer **paise** (`1 INR = 100 paise`).
- Binary floating-point `float` arithmetic is strictly prohibited for monetary sums, overhead, contractor profit, contingency, tax, and cost-per-area division.

## Rate Matching & Strict Unit Validation (`rate_matching.py`)
- **Explicit Override Precedence**: User-assigned rate IDs per BOQ `itemCode` override default matching; otherwise matches active catalog rates by `(itemCode / workCategory, unit)`.
- **Unit Mismatch Protection**: Assigning a rate whose `unit` differs from the BOQ line's `unit` (e.g., `m2` vs. `m3`) raises `RATE_UNIT_MISMATCH` (`HTTP 422`) instead of multiplying incompatible units.
- **Unpriced Item Honesty**: Items lacking a compatible rate stay `rateStatus = "missing_rate"` with `lineTotalInr = null` (`0.00` only via missing-count gap tracking — never disguised as zero-cost complete scope!).

## Adjustments, Tax & Completeness
Supports configurable `overheadPct`, `contractorProfitPct`, `contingencyPct`, `escalationPct`, `transportationPct`, explicit `tax.treatment` (`exclusive | inclusive | exempt`), and three explicit cost-per-area denominators (`clear_floor_area`, `gross_floor_area`, `slab_area`).

Every estimate reports deterministic `completeness.status`:
- `complete_for_modelled_scope` (all priced, 0 missing/unverified gaps)
- `partially_priced` / `missing_required_data` / `requires_professional_review` (when unpriced items or demonstration-only rates exist).
