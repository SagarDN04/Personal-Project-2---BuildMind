"""Construction productivity rates (clearly labelled demonstration dataset) and duration formula."""

from __future__ import annotations

import math

from buildmind_scheduling.models import ProductivityRecord


def default_productivity_records() -> list[ProductivityRecord]:
    """Return clearly labelled illustrative productivity rates for residential planning."""
    return [
        ProductivityRecord(
            productivityId="prod-masonry-brick",
            activityCategory="masonry",
            name="Brick / Block Masonry",
            quantityUnit="m3",
            outputPerCrewPerDay=2.0,
            crewComposition="1 Mason + 2 Helpers",
            verificationStatus="demonstration",
        ),
        ProductivityRecord(
            productivityId="prod-concrete-col",
            activityCategory="concrete_column",
            name="RCC Column Formwork & Concrete",
            quantityUnit="m3",
            outputPerCrewPerDay=1.8,
            crewComposition="1 Carpenter + 1 Mason + 3 Helpers",
            verificationStatus="demonstration",
        ),
        ProductivityRecord(
            productivityId="prod-concrete-slab",
            activityCategory="concrete_slab",
            name="RCC Slab / Beam Shuttering & Concrete",
            quantityUnit="m3",
            outputPerCrewPerDay=4.5,
            crewComposition="2 Carpenters + 1 Mason + 4 Helpers",
            verificationStatus="demonstration",
        ),
        ProductivityRecord(
            productivityId="prod-doors-windows",
            activityCategory="doors_windows",
            name="Door & Window Frame / Shutter Installation",
            quantityUnit="nos",
            outputPerCrewPerDay=3.0,
            crewComposition="1 Carpenter + 1 Helper",
            verificationStatus="demonstration",
        ),
        ProductivityRecord(
            productivityId="prod-plastering",
            activityCategory="plastering",
            name="Internal & External Cement Plastering",
            quantityUnit="m2",
            outputPerCrewPerDay=18.0,
            crewComposition="1 Mason + 1 Helper",
            verificationStatus="demonstration",
        ),
        ProductivityRecord(
            productivityId="prod-flooring",
            activityCategory="flooring",
            name="Ceramic Tile Flooring & Skirting",
            quantityUnit="m2",
            outputPerCrewPerDay=16.0,
            crewComposition="1 Tile Fitter + 1 Helper",
            verificationStatus="demonstration",
        ),
        ProductivityRecord(
            productivityId="prod-painting",
            activityCategory="painting",
            name="2-Coat Interior Primer & Paint",
            quantityUnit="m2",
            outputPerCrewPerDay=45.0,
            crewComposition="2 Painters",
            verificationStatus="demonstration",
        ),
        ProductivityRecord(
            productivityId="prod-staircase",
            activityCategory="staircase",
            name="RCC Straight-Flight Staircase Construction",
            quantityUnit="m3",
            outputPerCrewPerDay=1.5,
            crewComposition="1 Carpenter + 1 Mason + 3 Helpers",
            verificationStatus="demonstration",
        ),
    ]


def compute_duration_from_productivity(
    quantity: float,
    output_per_crew_per_day: float,
    crew_count: float = 1.0,
    *,
    min_days: float = 1.0,
) -> float:
    """
    Deterministic planning duration formula:
      duration = quantity / (output_per_crew_per_day * crew_count)
    Rounded up to integer working days >= min_days (0 returns 0 if min_days=0).
    """
    if quantity < 0 or not math.isfinite(quantity):
        raise ValueError("Quantity must be finite and non-negative.")
    if output_per_crew_per_day <= 0 or not math.isfinite(output_per_crew_per_day):
        raise ValueError("Productivity outputPerCrewPerDay must be > 0.")
    if crew_count <= 0 or not math.isfinite(crew_count):
        raise ValueError("Effective crewCount must be > 0.")
    if quantity == 0.0:
        return min_days
    raw = quantity / (output_per_crew_per_day * crew_count)
    return float(max(min_days, math.ceil(raw - 1e-9)))
