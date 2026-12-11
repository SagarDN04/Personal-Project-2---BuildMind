# Construction Productivity Rates (`productivity.py`)

Implemented in [productivity.py](file:///C:/Sagar/Personal%20Project%202/BuildMind/packages/scheduling/buildmind_scheduling/productivity.py) and persisted in PostgreSQL table `productivity_records`.

## Duration Estimation Formula
```text
durationDays = ceil(quantity / (outputPerCrewPerDay * crewCount))
```
- Supports `quantity_derived`, `user_entered`, `milestone` (`0` days), `fixed`, and `allowance` duration sources.
- Enforces `quantity >= 0`, `outputPerCrewPerDay > 0`, and `crewCount > 0`.

## Demonstration Dataset Notice
BuildMind seeds `8` residential productivity records (`prod-masonry-brick`, `prod-concrete-col`, `prod-concrete-slab`, `prod-doors-windows`, `prod-plastering`, `prod-flooring`, `prod-painting`, `prod-staircase`), all tagged `verificationStatus = "demonstration"` and `region = "Kolhapur, Maharashtra (Demonstration)"`.
- Linear crew scaling (`output * crewCount`) is an explicit planning assumption that does not hold indefinitely on crowded sites. These values are **not** official Maharashtra PWD or CPWD productivity norms.
