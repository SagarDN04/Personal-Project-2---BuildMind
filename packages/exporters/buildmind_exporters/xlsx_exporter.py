"""Multi-sheet Excel (XLSX) exporter powered by openpyxl with self-validation."""

from __future__ import annotations

import io
import time
from decimal import Decimal
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

from buildmind_costing.models import ConstructionRateRecord, CostEstimateResult
from buildmind_exporters.common import (
    EXPORTER_VERSION,
    ExportArtifact,
    sanitize_filename,
)
from buildmind_quantity.models import QuantityAndBOQResponse


def _style_header(ws: Any, row_idx: int, col_count: int) -> None:
    fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    font = Font(bold=True, color="FFFFFF", size=10)
    for col in range(1, col_count + 1):
        cell = ws.cell(row=row_idx, column=col)
        cell.fill = fill
        cell.font = font
        cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)


def _auto_fit_columns(ws: Any) -> None:
    for col_cells in ws.columns:
        max_len = 12
        col_letter = col_cells[0].column_letter
        for cell in col_cells:
            val = str(cell.value or "")
            if not val.startswith("="):
                max_len = max(max_len, min(48, len(val) + 3))
        ws.column_dimensions[col_letter].width = max_len


def export_xlsx(
    project: Any,
    takeoff: QuantityAndBOQResponse,
    estimate: CostEstimateResult,
    rates: list[ConstructionRateRecord],
) -> ExportArtifact:
    t0 = time.perf_counter()
    wb = openpyxl.Workbook()

    # 1. Project Summary
    ws_sum = wb.active
    ws_sum.title = "Project Summary"
    ws_sum.page_setup.orientation = ws_sum.ORIENTATION_LANDSCAPE
    summary_rows = [
        (
            "BuildMind Export Format",
            "Multi-Sheet Construction BOQ & 5D Estimate (XLSX)",
        ),
        ("Exporter Version", EXPORTER_VERSION),
        ("Project Name", project.metadata.name),
        ("Project ID", str(project.projectId)),
        ("Project Revision", project.revision),
        ("Schema Version", project.schemaVersion),
        ("Estimate Version", estimate.estimateVersion),
        ("Estimate Completeness", estimate.completeness.status),
        ("Rate Catalog", f"{estimate.rateCatalogId} (v{estimate.rateCatalogVersion})"),
        ("Scenario", estimate.scenario),
        (
            "Location",
            f"{project.region.city}, {project.region.state}, {project.region.country}",
        ),
        ("Currency", "INR"),
        ("Known Base Subtotal (INR)", float(Decimal(estimate.knownSubtotalInr))),
        ("Overhead (INR)", float(Decimal(estimate.overheadAmountInr))),
        ("Contractor Profit (INR)", float(Decimal(estimate.profitAmountInr))),
        ("Contingency (INR)", float(Decimal(estimate.contingencyAmountInr))),
        ("Tax (INR)", float(Decimal(estimate.taxAmountInr))),
        ("Grand Total (INR)", float(Decimal(estimate.grandTotalInr))),
        ("Area Denominator Kind", estimate.areaDenominatorKind),
        ("Area Denominator (m2)", estimate.areaDenominatorSqm),
        (
            "Cost / m2 (INR)",
            float(Decimal(estimate.costPerSqmInr)) if estimate.costPerSqmInr else "N/A",
        ),
        (
            "Cost / sq.ft (INR)",
            float(Decimal(estimate.costPerSqftInr))
            if estimate.costPerSqftInr
            else "N/A",
        ),
    ]
    ws_sum.append(["Field", "Value"])
    _style_header(ws_sum, 1, 2)
    for k, v in summary_rows:
        ws_sum.append([k, v])
        if isinstance(v, float) and "INR" in k:
            ws_sum.cell(row=ws_sum.max_row, column=2).number_format = '"₹"#,##0.00'
    ws_sum.freeze_panes = "A2"
    _auto_fit_columns(ws_sum)

    # 2. Bill of Quantities
    ws_boq = wb.create_sheet("Bill of Quantities")
    ws_boq.page_setup.orientation = ws_boq.ORIENTATION_LANDSCAPE
    boq_headers = [
        "Sr No",
        "Item Code",
        "Description",
        "Work Category",
        "Floor",
        "Measured Qty",
        "Billable Qty",
        "Unit",
        "Rate Status",
        "Unit Rate (INR)",
        "Amount Formula (INR)",
        "Authoritative Amount (INR)",
        "Rule ID",
    ]
    ws_boq.append(boq_headers)
    _style_header(ws_boq, 1, len(boq_headers))
    for idx, line in enumerate(estimate.lineItems, start=1):
        r_idx = idx + 1
        unit_rate_val = (
            float(Decimal(line.rateAmountInr)) if line.rateAmountInr else 0.0
        )
        auth_amt_val = float(Decimal(line.lineAmountInr))
        formula = f"=ROUND(G{r_idx}*J{r_idx},2)" if line.rateStatus == "priced" else 0.0
        ws_boq.append(
            [
                idx,
                line.itemCode,
                line.description,
                line.workCategory,
                line.levelName,
                line.measuredQuantity,
                line.billableQuantity,
                line.unit,
                line.rateStatus,
                unit_rate_val if line.rateAmountInr else None,
                formula,
                auth_amt_val,
                line.classification,
            ]
        )
        ws_boq.cell(row=r_idx, column=6).number_format = "0.0000"
        ws_boq.cell(row=r_idx, column=7).number_format = "0.0000"
        ws_boq.cell(row=r_idx, column=10).number_format = '"₹"#,##0.00'
        ws_boq.cell(row=r_idx, column=11).number_format = '"₹"#,##0.00'
        ws_boq.cell(row=r_idx, column=12).number_format = '"₹"#,##0.00'
    ws_boq.freeze_panes = "A2"
    ws_boq.auto_filter.ref = f"A1:M{max(2, len(estimate.lineItems) + 1)}"
    _auto_fit_columns(ws_boq)

    # 3. Quantity Takeoff
    ws_qty = wb.create_sheet("Quantity Takeoff")
    q_headers = [
        "Item Code",
        "Description",
        "Work Category",
        "Measured Qty",
        "Procurement Qty (w/ Wastage)",
        "Wastage %",
        "Unit",
        "Classification",
        "Rule ID",
        "Calculation Method",
    ]
    ws_qty.append(q_headers)
    _style_header(ws_qty, 1, len(q_headers))
    for q in takeoff.quantityItems:
        ws_qty.append(
            [
                q.itemCode,
                q.description,
                q.workCategory,
                q.quantity,
                q.procurementQuantity,
                q.wastagePct,
                q.unit,
                q.classification,
                q.ruleId,
                q.calculationMethod,
            ]
        )
    ws_qty.freeze_panes = "A2"
    _auto_fit_columns(ws_qty)

    # 4. Material Rates
    ws_rates = wb.create_sheet("Material Rates")
    r_headers = [
        "Rate ID",
        "Item Code",
        "Description",
        "Category",
        "Unit",
        "Rate (INR)",
        "Kind",
        "Verification",
        "Source Name",
        "Region",
    ]
    ws_rates.append(r_headers)
    _style_header(ws_rates, 1, len(r_headers))
    for r in rates:
        ws_rates.append(
            [
                r.rateId,
                r.itemCode,
                r.description,
                r.workCategory,
                r.unit,
                float(Decimal(r.rateAmountInr)),
                r.rateKind,
                r.verificationStatus,
                r.sourceName,
                f"{r.city}, {r.state}",
            ]
        )
        ws_rates.cell(row=ws_rates.max_row, column=6).number_format = '"₹"#,##0.00'
    ws_rates.freeze_panes = "A2"
    _auto_fit_columns(ws_rates)

    # 5. Floor-wise Summary
    ws_flr = wb.create_sheet("Floor-wise Summary")
    ws_flr.append(["Floor Name", "Known Cost (INR)"])
    _style_header(ws_flr, 1, 2)
    for fname, val in estimate.floorBreakdown.items():
        ws_flr.append([fname, float(Decimal(val))])
        ws_flr.cell(row=ws_flr.max_row, column=2).number_format = '"₹"#,##0.00'
    _auto_fit_columns(ws_flr)

    # 6. Cost Breakdown
    ws_cost = wb.create_sheet("Cost Breakdown")
    ws_cost.append(["Work Category", "Known Cost (INR)"])
    _style_header(ws_cost, 1, 2)
    for cat, val in estimate.categoryBreakdown.items():
        ws_cost.append([cat, float(Decimal(val))])
        ws_cost.cell(row=ws_cost.max_row, column=2).number_format = '"₹"#,##0.00'
    ws_cost.append([])
    ws_cost.append(["Material Cost Only", float(Decimal(estimate.materialCostInr))])
    ws_cost.append(["Labour Cost Only", float(Decimal(estimate.labourCostInr))])
    ws_cost.append(
        ["Composite Work Cost", float(Decimal(estimate.compositeWorkCostInr))]
    )
    ws_cost.append(["Tax Amount", float(Decimal(estimate.taxAmountInr))])
    ws_cost.append(["Grand Total (INR)", float(Decimal(estimate.grandTotalInr))])
    _auto_fit_columns(ws_cost)

    # 7. Assumptions & Disclaimers
    ws_ass = wb.create_sheet("Assumptions")
    ws_ass.append(["Type", "Statement"])
    _style_header(ws_ass, 1, 2)
    for a in estimate.assumptions:
        ws_ass.append(["Assumption", a])
    for m in estimate.completeness.missingScopeNotes:
        ws_ass.append(["Missing Scope", m])
    for d in estimate.disclaimers:
        ws_ass.append(["Disclaimer", d])
    _auto_fit_columns(ws_ass)

    # 8. Rate Sources
    ws_src = wb.create_sheet("Rate Sources")
    ws_src.append(
        [
            "Rate ID",
            "Item Code",
            "Source Type",
            "Source Name",
            "Verification Status",
            "Effective Date",
        ]
    )
    _style_header(ws_src, 1, 6)
    used_set = set(estimate.selectedRateIds)
    for r in rates:
        if r.rateId in used_set:
            ws_src.append(
                [
                    r.rateId,
                    r.itemCode,
                    r.sourceType,
                    r.sourceName,
                    r.verificationStatus,
                    r.effectiveDate or "N/A",
                ]
            )
    _auto_fit_columns(ws_src)

    buf = io.BytesIO()
    wb.save(buf)
    raw = buf.getvalue()

    # Reopen via openpyxl to validate serialized workbook integrity
    check_wb = openpyxl.load_workbook(io.BytesIO(raw), data_only=False)
    if "Bill of Quantities" not in check_wb.sheetnames:
        raise RuntimeError(
            "Exported XLSX validation failed: missing Bill of Quantities sheet."
        )

    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    return ExportArtifact(
        file_name=sanitize_filename(
            project.metadata.name, project.revision, "boq-estimate", "xlsx"
        ),
        mime_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        export_format="xlsx",
        data=raw,
        generation_ms=elapsed_ms,
        metadata={"sheets": check_wb.sheetnames, "boqLines": len(estimate.lineItems)},
    )
