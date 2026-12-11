"""Versioned deterministic measurement rules for BuildMind Quantity Takeoff."""

from __future__ import annotations

from buildmind_quantity.models import MeasurementRule


def default_measurement_rules() -> dict[str, MeasurementRule]:
    """Return explicitly documented geometric measurement policies (non-fabricated)."""
    return {
        "MR-MAS-001": MeasurementRule(
            ruleId="MR-MAS-001",
            name="Joined Footprint Masonry Volume & Face Policy",
            description=(
                "Calculates gross wall volume from Shapely joined wall footprint area "
                "multiplied by wall height (eliminating L/T-junction overlap), then deducts "
                "hosted opening volumes filtered by hostWallId."
            ),
            category="masonry",
            source="BuildMind Geometric Ownership Policy (Non-IS-Claimed)",
            verificationStatus="geometric_policy",
        ),
        "MR-MAS-002": MeasurementRule(
            ruleId="MR-MAS-002",
            name="Configurable Modular Masonry Unit Count",
            description=(
                "Divides net masonry volume by nominal unit volume including mortar joint: "
                "1 / ((L+j)*(W+j)*(H+j)). Never uses hardcoded fixed unit counts."
            ),
            category="masonry",
            source="BuildMind Parametric Unit Policy (Assumption)",
            verificationStatus="geometric_policy",
        ),
        "MR-OPN-001": MeasurementRule(
            ruleId="MR-OPN-001",
            name="Hosted Opening Count, Area & Perimeter",
            description=(
                "Aggregates door, window, and generic opening counts, clear opening area "
                "(width*height), and 2*(width+height) frame perimeter by type, dimension, and material."
            ),
            category="doors_windows",
            source="BuildMind Opening Descriptor Policy",
            verificationStatus="geometric_policy",
        ),
        "MR-FLR-001": MeasurementRule(
            ruleId="MR-FLR-001",
            name="Clear Internal Room Flooring & Net Skirting Policy",
            description=(
                "Uses clear internal room area (excluding wall footprints, never centerline area) "
                "and deducts intersecting door widths from clear room perimeter for skirting."
            ),
            category="flooring",
            source="BuildMind Clear Internal Floor Area Policy",
            verificationStatus="geometric_policy",
        ),
        "MR-CON-001": MeasurementRule(
            ruleId="MR-CON-001",
            name="3D Member Precedence Concrete Volume Policy",
            description=(
                "Calculates volumes from column, slab, beam, and stair 3D descriptors using "
                "Column > Slab > Beam intersection precedence so overlapping concrete zones "
                "are not double counted. Unmodelled foundations are never assumed."
            ),
            category="concrete",
            source="BuildMind Deterministic 3D Concrete Ownership Policy",
            verificationStatus="geometric_policy",
        ),
        "MR-STR-001": MeasurementRule(
            ruleId="MR-STR-001",
            name="Straight-Flight Stair Concrete Prism Volume",
            description=(
                "Sums stepped prism volumes across (riserCount - 1) treads plus landing slab "
                "directly from deterministic stair descriptors."
            ),
            category="staircase",
            source="BuildMind Straight-Flight Stair Geometry Policy",
            verificationStatus="geometric_policy",
        ),
        "MR-PLS-001": MeasurementRule(
            ruleId="MR-PLS-001",
            name="Exposed Wall Face Plaster & Paint Area Policy",
            description=(
                "Measures internal and external plaster faces from joined effective wall lengths "
                "minus openings above minOpeningDeductionSqm, plus optional ceiling clear areas."
            ),
            category="plastering",
            source="BuildMind Surface Area Measurement Policy",
            verificationStatus="geometric_policy",
        ),
        "MR-PNT-001": MeasurementRule(
            ruleId="MR-PNT-001",
            name="Multi-Coat Paint Area & Parametric Coverage",
            description=(
                "Computes paintable wall & ceiling m² and derives preliminary paint liters as "
                "(area * coats) / paintCoverageSqmPerLiter."
            ),
            category="painting",
            source="User / Manufacturer Coverage Assumption",
            verificationStatus="geometric_policy",
        ),
        "MR-STL-001": MeasurementRule(
            ruleId="MR-STL-001",
            name="Preliminary Concrete-Ratio Steel Allowance",
            description=(
                "Optional non-engineered allowance computed only when enabled: "
                "totalConcreteCum * steelKgPerCumConcrete. Not a structural bar schedule."
            ),
            category="preliminary_steel",
            source="Preliminary Concept Allowance (Requires Structural Design)",
            verificationStatus="geometric_policy",
        ),
        "MR-ALW-001": MeasurementRule(
            ruleId="MR-ALW-001",
            name="Explicit Unmodelled Construction Scope Allowance",
            description="Tracks user-configured allowances separate from geometry-measured quantities.",
            category="allowances",
            source="User-Defined Preliminary Allowance",
            verificationStatus="user_defined",
        ),
    }
