"""Phase 3 golden numerical, quantity takeoff, Decimal costing, and scenario tests."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from buildmind.schema import (
    BeamElement,
    ColumnElement,
    OpeningElement,
    Point2D,
    ProjectMetadata,
    ProjectModel,
    SlabElement,
    WallElement,
    default_materials,
)
from buildmind_costing import (
    CostAdjustmentsConfig,
    TaxConfiguration,
    apply_scenario_rate_profile,
    calculate_cost_estimate,
    compare_estimates,
    demonstration_kolhapur_rates,
    fmt_inr,
    round_inr,
    scenario_adjustments,
    to_decimal,
    units_are_compatible,
)
from buildmind_geometry import approx_equal, compute_joined_wall_footprints
from buildmind_quantity import MeasurementConfig, calculate_quantities_and_boq
from shapely.ops import unary_union

SAMPLES = Path(__file__).resolve().parents[1] / "data" / "samples"


def _make_project() -> ProjectModel:
    now = datetime.now(UTC)
    return ProjectModel(
        projectId=uuid4(),
        createdAt=now,
        updatedAt=now,
        metadata=ProjectMetadata(name="Golden Numerical Check"),
        levels=[
            {
                "id": "level-ground",
                "name": "Ground Floor",
                "elevationM": 0.0,
                "floorToFloorHeightM": 3.0,
                "orderIndex": 0,
            }
        ],
        materials=default_materials(),
    )


def test_golden_example_1_2_3_7_isolated_wall_openings_and_cost() -> None:
    # Ex 1: 5m x 3m x 0.23m wall -> Gross Face 15.0 m2, Gross Volume 3.45 m3
    proj = _make_project()
    proj.elements.walls.append(
        WallElement(
            id="w1",
            levelId="level-ground",
            start=Point2D(x=0.0, y=0.0),
            end=Point2D(x=5.0, y=0.0),
            thicknessM=0.23,
            heightM=3.0,
        )
    )
    q1 = calculate_quantities_and_boq(proj)
    assert approx_equal(q1.summary.grossWallFaceAreaSqm, 15.0, tol=1e-4)
    assert approx_equal(q1.summary.grossMasonryVolumeCum, 3.45, tol=1e-4)
    assert approx_equal(q1.summary.netMasonryVolumeCum, 3.45, tol=1e-4)

    # Ex 2: Add 0.90m x 2.10m door -> opening 1.89 m2, net face 13.11 m2, net vol 3.0153 m3
    proj.elements.openings.append(
        OpeningElement(
            id="d1",
            type="door",
            levelId="level-ground",
            hostWallId="w1",
            offsetAlongWallM=1.0,
            widthM=0.90,
            heightM=2.10,
            sillHeightM=0.0,
        )
    )
    q2 = calculate_quantities_and_boq(proj)
    assert approx_equal(q2.summary.openingDeductionAreaSqm, 1.89, tol=1e-4)
    assert approx_equal(q2.summary.netWallFaceAreaSqm, 13.11, tol=1e-4)
    assert approx_equal(q2.summary.netMasonryVolumeCum, 3.0153, tol=1e-4)

    # Ex 3: Add 1.20m x 1.20m window -> deduction 3.33 m2, net face 11.67 m2, net vol 2.6841 m3
    proj.elements.openings.append(
        OpeningElement(
            id="win1",
            type="window",
            levelId="level-ground",
            hostWallId="w1",
            offsetAlongWallM=2.8,
            widthM=1.20,
            heightM=1.20,
            sillHeightM=0.90,
            materialId="mat-upvc-window",
        )
    )
    q3 = calculate_quantities_and_boq(proj)
    assert approx_equal(q3.summary.openingDeductionAreaSqm, 3.33, tol=1e-4)
    assert approx_equal(q3.summary.netWallFaceAreaSqm, 11.67, tol=1e-4)
    assert approx_equal(q3.summary.netMasonryVolumeCum, 2.6841, tol=1e-4)

    # Ex 7: 2.6841 m3 * INR 6500.00/m3 = INR 17446.65 unrounded exact Decimal
    line_amt = round_inr(to_decimal(q3.summary.netMasonryVolumeCum) * Decimal("6500.00"))
    assert fmt_inr(line_amt) == "17446.65"


def test_golden_example_4_5_6_slab_column_beam_and_intersection_precedence() -> None:
    proj = _make_project()
    # Ex 4: Slab 5m x 4m x 0.15m -> 20 m2, 3.0 m3
    proj.elements.slabs.append(
        SlabElement(
            id="s1",
            levelId="level-ground",
            polygon=[
                Point2D(x=0.0, y=0.0),
                Point2D(x=5.0, y=0.0),
                Point2D(x=5.0, y=4.0),
                Point2D(x=0.0, y=4.0),
            ],
            thicknessM=0.15,
            elevationOffsetM=0.0,
        )
    )
    q_slab = calculate_quantities_and_boq(proj)
    assert approx_equal(q_slab.summary.slabAreaSqm, 20.0, tol=1e-4)
    assert approx_equal(q_slab.summary.slabConcreteCum, 3.0, tol=1e-4)

    # Ex 5: Isolated Column 0.30 x 0.30 x 3.0 -> 0.27 m3
    proj_col = _make_project()
    proj_col.elements.columns.append(
        ColumnElement(
            id="c1",
            levelId="level-ground",
            position=Point2D(x=1.0, y=1.0),
            shape="rectangular",
            widthM=0.30,
            depthM=0.30,
            heightM=3.0,
        )
    )
    q_col = calculate_quantities_and_boq(proj_col)
    assert approx_equal(q_col.summary.columnConcreteCum, 0.27, tol=1e-4)

    # Ex 6: Isolated Beam 5.0 x 0.23 x 0.45 -> 0.5175 m3
    proj_beam = _make_project()
    proj_beam.elements.beams.append(
        BeamElement(
            id="b1",
            levelId="level-ground",
            start=Point2D(x=0.0, y=0.0),
            end=Point2D(x=5.0, y=0.0),
            widthM=0.23,
            depthM=0.45,
            elevationM=3.0,
        )
    )
    q_beam = calculate_quantities_and_boq(proj_beam)
    assert approx_equal(q_beam.summary.beamConcreteCum, 0.5175, tol=1e-4)

    # Precedence test: Roof slab at elevationOffsetM=3.0 (z in [2.85, 3.0]) intersects
    # column [0.0, 3.0] by exact 0.15m -> slab volume subtracts 0.30 * 0.30 * 0.15 = 0.0135 m3!
    proj_int = _make_project()
    proj_int.elements.slabs.append(
        SlabElement(
            id="s-roof",
            levelId="level-ground",
            polygon=[
                Point2D(x=0.0, y=0.0),
                Point2D(x=5.0, y=0.0),
                Point2D(x=5.0, y=4.0),
                Point2D(x=0.0, y=4.0),
            ],
            thicknessM=0.15,
            elevationOffsetM=3.0,
        )
    )
    proj_int.elements.columns.append(
        ColumnElement(
            id="c-overlap",
            levelId="level-ground",
            position=Point2D(x=2.5, y=2.0),
            shape="rectangular",
            widthM=0.30,
            depthM=0.30,
            heightM=3.0,
        )
    )
    q_both = calculate_quantities_and_boq(proj_int)
    assert approx_equal(q_both.summary.columnConcreteCum, 0.27, tol=1e-4)
    assert approx_equal(q_both.summary.slabConcreteCum, 3.0 - 0.0135, tol=1e-4)
    assert approx_equal(q_both.summary.concreteVolumeCum, 3.0 - 0.0135 + 0.27, tol=1e-4)


def test_joined_wall_ownership_and_configurable_brick_dimensions() -> None:
    raw = json.loads((SAMPLES / "golden_p2_04_mixed_thickness_corners.json").read_text("utf-8"))
    model = ProjectModel.model_validate(raw)

    joined = compute_joined_wall_footprints(model.elements.walls, "level-ground")
    union_area = unary_union([j.polygon for j in joined.values()]).area
    sum_individual_joined = sum(j.polygon.area for j in joined.values())
    # Joined polygons must NOT overlap or double-count corner/T-junction intersections
    assert approx_equal(sum_individual_joined, union_area, tol=1e-3)

    q_std_brick = calculate_quantities_and_boq(model, MeasurementConfig())
    # Larger country brick (0.23x0.11x0.07) produces fewer bricks than modular 190x90x90
    q_big_brick = calculate_quantities_and_boq(
        model,
        MeasurementConfig(clayBrickLengthM=0.23, clayBrickWidthM=0.11, clayBrickHeightM=0.07),
    )
    assert q_std_brick.summary.preliminaryBrickCount > q_big_brick.summary.preliminaryBrickCount
    assert approx_equal(
        q_std_brick.summary.netMasonryVolumeCum, sum_individual_joined * 3.0, tol=1e-3
    )


def test_unit_mismatch_missing_rates_tax_completeness_and_scenarios() -> None:
    raw = json.loads((SAMPLES / "golden_p2_11_2bhk_kolhapur_bim.json").read_text("utf-8"))
    model = ProjectModel.model_validate(raw)

    q_res = calculate_quantities_and_boq(model)
    demo_rates = demonstration_kolhapur_rates()

    # Compatible full pricing (for modelled masonry/concrete/doors/windows/flooring/plaster/paint)
    est_std = calculate_cost_estimate(
        q_res,
        demo_rates,
        adjustments=scenario_adjustments("standard"),
    )
    assert est_std.completeness.status == "complete_for_modelled_scope"
    assert est_std.completeness.unpricedLines == 0
    assert Decimal(est_std.grandTotalInr) > Decimal("0.00")

    # Unit mismatch check: assign m2 window rate to m3 masonry item -> must refuse multiplication!
    first_mas_code = next(b.itemCode for b in q_res.boqLines if b.workCategory == "masonry" and b.unit == "m3")
    est_mismatch = calculate_cost_estimate(
        q_res,
        demo_rates,
        explicit_rate_overrides={first_mas_code: "rate-demo-win-m2"},
    )
    assert est_mismatch.completeness.unitMismatchLines == 1
    assert est_mismatch.completeness.status == "partially_priced"
    assert not units_are_compatible("m3", "m2")

    # Missing rates check: empty catalog -> missing_required_data
    est_empty = calculate_cost_estimate(q_res, [])
    assert est_empty.completeness.status == "missing_required_data"
    assert Decimal(est_empty.grandTotalInr) == Decimal("0.00")

    # Tax comparison: exclusive vs exempt
    adj_exempt = CostAdjustmentsConfig(
        tax=TaxConfiguration(treatment="exempt", defaultTaxRatePct=18.0)
    )
    est_exempt = calculate_cost_estimate(q_res, demo_rates, adjustments=adj_exempt)
    assert Decimal(est_exempt.taxAmountInr) == Decimal("0.00")
    assert Decimal(est_std.grandTotalInr) > Decimal(est_exempt.grandTotalInr)

    # Scenario comparison: Economy < Standard < Premium without modifying geometry
    est_eco = calculate_cost_estimate(
        q_res,
        apply_scenario_rate_profile(demo_rates, "economy"),
        adjustments=scenario_adjustments("economy"),
    )
    est_prem = calculate_cost_estimate(
        q_res,
        apply_scenario_rate_profile(demo_rates, "premium"),
        adjustments=scenario_adjustments("premium"),
    )
    cmp = compare_estimates(est_std, est_eco)
    assert Decimal(cmp.absoluteDiffInr) < Decimal("0.00")
    assert Decimal(est_eco.grandTotalInr) < Decimal(est_std.grandTotalInr) < Decimal(est_prem.grandTotalInr)
