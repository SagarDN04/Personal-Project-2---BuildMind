"""Main deterministic quantity takeoff & BOQ engine."""

from __future__ import annotations

from typing import Any

from buildmind_geometry import GEOMETRY_ENGINE_VERSION, generate_3d_geometry
from buildmind_quantity.concrete_quantities import (
    calculate_concrete_quantities_for_level,
)
from buildmind_quantity.finish_quantities import calculate_finishes_for_level
from buildmind_quantity.measurement_rules import default_measurement_rules
from buildmind_quantity.models import (
    BOQLineItem,
    MeasurementConfig,
    QuantityAndBOQResponse,
    QuantityItem,
    QuantitySummary,
)
from buildmind_quantity.opening_quantities import calculate_opening_quantities_for_level
from buildmind_quantity.room_quantities import calculate_room_flooring_for_level
from buildmind_quantity.wall_quantities import calculate_wall_quantities_for_level


def calculate_quantities_and_boq(
    project: Any,
    config: MeasurementConfig | None = None,
    *,
    geom3d: dict[str, Any] | None = None,
) -> QuantityAndBOQResponse:
    """Compute full building quantity takeoff and structured BOQ lines from canonical geometry."""
    cfg = config or MeasurementConfig()
    rules = default_measurement_rules()
    materials_by_id = {m.id: m for m in (project.materials or [])}
    if geom3d is None:
        geom3d = generate_3d_geometry(project)

    dec = cfg.quantityRoundingDecimals
    all_items: list[QuantityItem] = []
    boq_lines: list[BOQLineItem] = []
    missing_specs: list[str] = []
    unsupported_items: list[str] = []

    summary = QuantitySummary()
    serial = 0

    def _emit_boq(item: QuantityItem, level_id: str, level_name: str) -> None:
        nonlocal serial
        serial += 1
        override_qty = cfg.manualOverrides.get(item.itemCode)
        is_override = override_qty is not None
        billable = (
            float(override_qty)
            if override_qty is not None
            else item.procurementQuantity
        )
        boq_lines.append(
            BOQLineItem(
                boqLineId=f"boq-{serial:04d}-{item.itemCode.lower()}",
                serialNo=serial,
                itemCode=item.itemCode,
                description=item.description,
                workCategory=item.workCategory,
                materialCategory=item.materialCategory,
                measuredQuantity=item.quantity,
                billableQuantity=round(billable, dec),
                unit=item.unit,
                levelId=level_id,
                levelName=level_name,
                elementIds=item.elementIds,
                materialId=item.materialId,
                measurementRuleId=item.ruleId,
                calculationMethod=item.calculationMethod,
                classification="user_entered" if is_override else item.classification,
                assumptions=item.assumptions,
                wastagePct=item.wastagePct,
                isManualOverride=is_override,
                rateStatus="unpriced",
            )
        )

    for lvl in project.levels:
        lid = lvl.id
        lname = lvl.name

        wall_res = calculate_wall_quantities_for_level(
            project.elements.walls,
            project.elements.openings,
            materials_by_id,
            lid,
            lname,
            cfg,
        )
        open_res = calculate_opening_quantities_for_level(
            project.elements.openings,
            materials_by_id,
            lid,
            lname,
            cfg,
        )
        room_res = calculate_room_flooring_for_level(
            project.elements.walls,
            project.elements.rooms,
            project.elements.openings,
            project.elements.slabs,
            lid,
            lname,
            cfg,
        )
        conc_res = calculate_concrete_quantities_for_level(
            project,
            geom3d,
            materials_by_id,
            lid,
            lname,
            float(lvl.elevationM),
            cfg,
        )
        wall_ids = [w.id for w in project.elements.walls if w.levelId == lid]
        fin_res = calculate_finishes_for_level(
            lid,
            lname,
            wall_res.wall_face_internal_net_sqm,
            wall_res.wall_face_external_net_sqm,
            room_res.clear_area_sqm,
            wall_ids,
            cfg,
        )

        # Update summary metrics accurately
        summary.totalWallLengthM += wall_res.total_centerline_length_m
        summary.wallFootprintAreaSqm += wall_res.footprint_area_sqm
        summary.grossWallFaceAreaSqm += wall_res.gross_face_area_sqm
        summary.netWallFaceAreaSqm += wall_res.net_face_area_sqm
        summary.openingDeductionAreaSqm += wall_res.opening_deduction_area_sqm
        summary.grossMasonryVolumeCum += wall_res.gross_masonry_volume_cum
        summary.netMasonryVolumeCum += wall_res.net_masonry_volume_cum
        summary.preliminaryBrickCount += wall_res.brick_count_raw
        summary.preliminaryAacBlockCount += wall_res.aac_block_count_raw

        summary.doorCount += open_res.door_count
        summary.windowCount += open_res.window_count
        summary.genericOpeningCount += open_res.generic_count
        summary.doorAreaSqm += open_res.door_area_sqm
        summary.windowAreaSqm += open_res.window_area_sqm

        summary.clearFloorAreaSqm += room_res.clear_area_sqm
        summary.centerlineFloorAreaSqm += room_res.centerline_area_sqm
        summary.grossFloorAreaSqm += room_res.gross_area_sqm
        summary.skirtingLengthM += room_res.net_skirting_length_m
        summary.preliminaryTileCount += room_res.tile_count_raw

        summary.slabAreaSqm += conc_res.slab_area_sqm
        summary.slabConcreteCum += conc_res.slab_volume_cum
        summary.columnConcreteCum += conc_res.column_volume_cum
        summary.beamConcreteCum += conc_res.beam_volume_cum
        summary.stairConcreteCum += conc_res.stair_volume_cum
        summary.concreteVolumeCum += conc_res.total_concrete_cum

        summary.plasterAreaSqm += fin_res.plaster_area_sqm
        summary.ceilingAreaSqm += fin_res.ceiling_area_sqm
        summary.paintAreaSqm += fin_res.paint_area_sqm
        summary.paintLiters += fin_res.paint_liters_raw

        level_items = (
            wall_res.items
            + conc_res.items
            + open_res.items
            + room_res.items
            + fin_res.items
        )
        all_items.extend(level_items)
        for qitem in level_items:
            _emit_boq(qitem, lid, lname)

        missing_specs.extend(open_res.missing_specs)
        unsupported_items.extend(conc_res.unsupported_notes)

    # Optional Preliminary Steel Allowance (strictly disabled by default until explicitly enabled)
    if cfg.includePreliminarySteelAllowance and summary.concreteVolumeCum > 1e-6:
        steel_kg = summary.concreteVolumeCum * cfg.steelKgPerCumConcrete
        summary.preliminarySteelKg = steel_kg
        st_item = QuantityItem(
            quantityId="q-bldg-prelim-steel",
            itemCode="STL-ALLOW-01",
            description=(
                f"Preliminary Reinforcement Steel Allowance "
                f"({cfg.steelKgPerCumConcrete:.1f} kg/m3 of concrete)"
            ),
            workCategory="preliminary_steel",
            materialCategory="metal",
            quantity=round(steel_kg, 2),
            rawQuantity=steel_kg,
            procurementQuantity=round(steel_kg, 2),
            wastagePct=0.0,
            unit="kg",
            classification="allowance",
            calculationMethod="total_concrete_volume_cum * steelKgPerCumConcrete",
            elementIds=[],
            levelIds=[lvl.id for lvl in project.levels],
            materialId="mat-structural-steel",
            assumptions=[
                "ALLOWANCE ONLY — Not a bar bending schedule or structural reinforcement design.",
                "Requires licensed structural engineer verification.",
            ],
            ruleId="MR-STL-001",
        )
        all_items.append(st_item)
        _emit_boq(st_item, "building", "Entire Building")

    # Explicit User-Defined Allowances
    for idx, alw in enumerate(cfg.optionalAllowances, start=1):
        if not alw.enabled:
            continue
        alw_item = QuantityItem(
            quantityId=f"q-alw-{alw.allowanceId}",
            itemCode=f"ALW-USR-{idx:02d}",
            description=f"{alw.name} [Preliminary Allowance]",
            workCategory=alw.workCategory,
            materialCategory="other",
            quantity=round(alw.quantity, dec),
            rawQuantity=alw.quantity,
            procurementQuantity=round(alw.quantity, dec),
            wastagePct=0.0,
            unit=alw.unit,
            classification="allowance",
            calculationMethod=alw.basisDescription,
            elementIds=[],
            levelIds=["building"],
            materialId=None,
            assumptions=[alw.source, "Excluded from geometry-measured scope."],
            ruleId="MR-ALW-001",
        )
        all_items.append(alw_item)
        _emit_boq(alw_item, "building", "Entire Building")

    # Round summary fields cleanly at API boundary
    summary.totalWallLengthM = round(summary.totalWallLengthM, dec)
    summary.wallFootprintAreaSqm = round(summary.wallFootprintAreaSqm, dec)
    summary.grossWallFaceAreaSqm = round(summary.grossWallFaceAreaSqm, dec)
    summary.netWallFaceAreaSqm = round(summary.netWallFaceAreaSqm, dec)
    summary.openingDeductionAreaSqm = round(summary.openingDeductionAreaSqm, dec)
    summary.grossMasonryVolumeCum = round(summary.grossMasonryVolumeCum, dec)
    summary.netMasonryVolumeCum = round(summary.netMasonryVolumeCum, dec)
    summary.clearFloorAreaSqm = round(summary.clearFloorAreaSqm, dec)
    summary.centerlineFloorAreaSqm = round(summary.centerlineFloorAreaSqm, dec)
    summary.grossFloorAreaSqm = round(summary.grossFloorAreaSqm, dec)
    summary.slabAreaSqm = round(summary.slabAreaSqm, dec)
    summary.ceilingAreaSqm = round(summary.ceilingAreaSqm, dec)
    summary.skirtingLengthM = round(summary.skirtingLengthM, dec)
    summary.plasterAreaSqm = round(summary.plasterAreaSqm, dec)
    summary.paintAreaSqm = round(summary.paintAreaSqm, dec)
    summary.paintLiters = round(summary.paintLiters, 2)
    summary.concreteVolumeCum = round(summary.concreteVolumeCum, dec)
    summary.slabConcreteCum = round(summary.slabConcreteCum, dec)
    summary.columnConcreteCum = round(summary.columnConcreteCum, dec)
    summary.beamConcreteCum = round(summary.beamConcreteCum, dec)
    summary.stairConcreteCum = round(summary.stairConcreteCum, dec)
    summary.doorAreaSqm = round(summary.doorAreaSqm, dec)
    summary.windowAreaSqm = round(summary.windowAreaSqm, dec)
    summary.preliminaryBrickCount = round(summary.preliminaryBrickCount, 2)
    summary.preliminaryAacBlockCount = round(summary.preliminaryAacBlockCount, 2)
    summary.preliminaryTileCount = round(summary.preliminaryTileCount, 2)
    summary.preliminarySteelKg = round(summary.preliminarySteelKg, 2)

    if (
        any(project.elements.walls)
        or any(project.elements.columns)
        or any(project.elements.slabs)
    ):
        missing_specs.append(
            "Foundations, substructure plinth beams, MEP (electrical/plumbing), and roof "
            "waterproofing are unmodelled in BIM and excluded unless added as explicit allowances."
        )

    used_rule_ids = {item.ruleId for item in all_items}
    rules_applied = [r for rid, r in rules.items() if rid in used_rule_ids]

    return QuantityAndBOQResponse(
        projectId=str(project.projectId),
        projectRevision=int(project.revision),
        schemaVersion=project.schemaVersion,
        geometryEngineVersion=GEOMETRY_ENGINE_VERSION,
        measurementConfigVersion=cfg.configVersion,
        summary=summary,
        rulesApplied=rules_applied,
        quantityItems=all_items,
        boqLines=boq_lines,
        missingSpecifications=missing_specs,
        unsupportedItems=unsupported_items,
    )
