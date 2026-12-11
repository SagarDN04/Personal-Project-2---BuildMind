# Earned Value Management (`earned_value.py`)

Implemented in [earned_value.py](file:///C:/Sagar/Personal%20Project%202/BuildMind/packages/scheduling/buildmind_scheduling/earned_value.py).

## Formulas (Decimal & Integer Paise)
- `BAC`: Budget at Completion (total allocated schedule budget)
- `PV`: Cumulative planned expenditure on or before `statusDate`
- `EV`: `sum(activity_allocated_budget * physicalPercentComplete / 100)`
- `AC`: `sum(recorded actualCostPaise)`
- `CV = EV - AC`, `SV = EV - PV`
- `CPI = EV / AC` (`null` if `AC == 0`), `SPI = EV / PV` (`null` if `PV == 0`)
- `EAC = BAC / CPI`, `ETC = EAC - AC`, `VAC = BAC - EAC` (**explicitly assumes constant CPI continues**)

## Golden Verification (`test_golden_evm_section_31_and_zero_denominators`)
Tested against independent benchmark (`BAC = ₹10,00,000`, `PV = ₹4,00,000`, `EV = ₹3,50,000`, `AC = ₹4,20,000`):
- `CV = -70000.00`, `SV = -50000.00`, `CPI = 0.833333`, `SPI = 0.875`, `EAC = 1200000.00`, `ETC = 780000.00`, `VAC = -200000.00`.
- Zero denominators (`AC = 0` or `PV = 0`) return `null` rather than artificial zero or Infinity.
