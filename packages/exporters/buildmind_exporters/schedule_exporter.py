"""Phase 4 planning exports: 13-sheet XLSX, vector Gantt PDF, structured CSV & JSON."""

from __future__ import annotations

import csv
import io
import json
import time
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from reportlab.graphics.shapes import Drawing, Line, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from buildmind_exporters.common import EXPORTER_VERSION, ExportArtifact, sanitize_filename
from buildmind_scheduling import (
    CPMCalculationResult,
    CashFlowReport,
    EarnedValueReport,
    PlanningSchedule,
    ResourceDemandReport,
    SCurveReport,
    rollup_wbs_metrics,
)


def _style_header(ws: Any, headers: list[str]) -> None:
    fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    font = Font(color="FFFFFF", bold=True)
    ws.append(headers)
    for cell in ws[1]:
        cell.fill = fill
        cell.font = font


def export_schedule_xlsx(
    project_name: str,
    project_revision: int,
    schedule: PlanningSchedule,
    cpm: CPMCalculationResult,
    resources: ResourceDemandReport,
    cashflow: CashFlowReport,
    scurve: SCurveReport,
    evm: EarnedValueReport,
) -> ExportArtifact:
    """Export comprehensive 13-sheet scheduling, cash-flow, S-curve & EVM XLSX workbook."""
    t0 = time.perf_counter()
    wb = Workbook()

    # 1. Schedule Summary
    ws1 = wb.active
    ws1.title = "Schedule Summary"
    _style_header(ws1, ["Field", "Value"])
    summary_rows = [
        ("Project", project_name),
        ("Project Revision", project_revision),
        ("Schedule Name", schedule.name),
        ("Schedule ID", schedule.scheduleId),
        ("Schedule Version / Revision", f"v{schedule.scheduleVersion} / rev {schedule.revision}"),
        ("Start Date", cpm.projectStartDate),
        ("Calculated Finish Date", cpm.calculatedFinishDate),
        ("Total Working Duration (days)", cpm.totalWorkingDurationDays),
        ("Total Elapsed Calendar Days", cpm.totalElapsedCalendarDays),
        ("Timezone", schedule.timezone),
        ("Default Calendar", schedule.calendarId),
        ("Critical Activities Count", len(cpm.criticalActivityIds)),
        ("Milestones Count", cpm.milestonesCount),
        ("Resource Leveled", "No (CPM Early Dates Only)"),
        ("Engine Version", cpm.engineVersion),
    ]
    for k, v in summary_rows:
        ws1.append([k, v])

    # 2. WBS
    ws2 = wb.create_sheet("WBS")
    _style_header(
        ws2,
        ["WBS Code", "Name", "Scope", "Start", "Finish", "Allocated INR", "Progress %"],
    )
    wbs_metrics = rollup_wbs_metrics(schedule.wbsNodes, cpm.activities)
    for w in sorted(schedule.wbsNodes, key=lambda x: x.sortOrder):
        m = wbs_metrics.get(w.wbsId, {})
        ws2.append(
            [
                w.code,
                w.name,
                w.scopeClassification,
                m.get("startDate") or "",
                m.get("finishDate") or "",
                float(str(m.get("allocatedCostInr") or "0.00")),
                float(m.get("percentComplete") or 0.0),
            ]
        )

    # 3. Activities
    ws3 = wb.create_sheet("Activities")
    _style_header(
        ws3,
        [
            "Code",
            "Name",
            "Type",
            "WBS",
            "Calendar",
            "Duration (d)",
            "ES",
            "EF",
            "LS",
            "LF",
            "Total Float",
            "Free Float",
            "Critical",
            "Allocated Cost INR",
            "Progress %",
        ],
    )
    for r in cpm.activities:
        ws3.append(
            [
                r.code,
                r.name,
                r.activityType,
                r.wbsId,
                r.calendarId,
                r.durationDays,
                r.earlyStartDate,
                r.earlyFinishDate,
                r.lateStartDate,
                r.lateFinishDate,
                r.totalFloatDays,
                r.freeFloatDays,
                "YES" if r.isCritical else "NO",
                float(r.allocatedCostInr),
                r.physicalPercentComplete,
            ]
        )

    # 4. Dependencies
    ws4 = wb.create_sheet("Dependencies")
    _style_header(ws4, ["Predecessor", "Successor", "Type", "Lag (days)", "Lag Calendar Policy"])
    for d in schedule.dependencies:
        ws4.append(
            [
                d.predecessorActivityId,
                d.successorActivityId,
                d.relationshipType,
                d.lagDays,
                d.lagCalendarPolicy,
            ]
        )

    # 5. Critical Path
    ws5 = wb.create_sheet("Critical Path")
    _style_header(ws5, ["Path #", "Sequence"])
    for idx, path in enumerate(cpm.criticalPaths, start=1):
        ws5.append([idx, " -> ".join(path)])

    # 6. Calendars
    ws6 = wb.create_sheet("Calendars")
    _style_header(ws6, ["Calendar ID", "Name", "Version", "Timezone", "Working Weekdays", "Holidays Count"])
    for c in schedule.calendars:
        ws6.append(
            [
                c.calendarId,
                c.name,
                c.calendarVersion,
                c.timezone,
                ",".join(str(x) for x in c.workingWeekdays),
                len(c.holidays),
            ]
        )

    # 7. Resource Demand
    ws7 = wb.create_sheet("Resource Demand")
    _style_header(ws7, ["Resource ID", "Name", "Kind", "Max Units/Day", "Peak Demand", "Over-Allocated Days"])
    for s in resources.summaries:
        ws7.append(
            [
                s.resourceId,
                s.name,
                s.kind,
                s.maxUnitsPerDay,
                s.peakDemandUnits,
                s.overAllocatedDaysCount,
            ]
        )

    # 8. Cost Allocations
    ws8 = wb.create_sheet("Cost Allocations")
    _style_header(ws8, ["Allocation ID", "Activity ID", "Item Code", "Method", "Percentage", "Amount INR"])
    for alc in schedule.costAllocations:
        ws8.append(
            [
                alc.allocationId,
                alc.activityId,
                alc.itemCode,
                alc.allocationMethod,
                alc.allocationPercentage,
                float(alc.allocatedAmountInr),
            ]
        )

    # 9. Planned Expenditure
    ws9 = wb.create_sheet("Planned Expenditure")
    _style_header(ws9, ["Period", "Planned Expenditure INR", "Cumulative Expenditure INR"])
    for p in cashflow.periods:
        ws9.append([p.label, float(p.plannedExpenditureInr), float(p.cumulativeExpenditureInr)])

    # 10. Cash Flow
    ws10 = wb.create_sheet("Cash Flow")
    _style_header(
        ws10,
        ["Period", "Expenditure INR", "Expected Payment INR", "Cumulative Payment INR", "Net Cash INR"],
    )
    for p in cashflow.periods:
        ws10.append(
            [
                p.label,
                float(p.plannedExpenditureInr),
                float(p.expectedPaymentInr),
                float(p.cumulativePaymentInr),
                float(p.netCashInr),
            ]
        )

    # 11. S-Curve Data
    ws11 = wb.create_sheet("S-Curve Data")
    _style_header(
        ws11,
        ["Period", "Baseline Planned INR", "Current Planned INR", "Earned Value INR", "Actual Cost INR", "Physical %"],
    )
    for pt in scurve.points:
        ws11.append(
            [
                pt.label,
                float(pt.baselinePlannedInr) if pt.baselinePlannedInr is not None else "",
                float(pt.currentPlannedInr),
                float(pt.earnedValueInr) if pt.earnedValueInr is not None else "",
                float(pt.actualCostInr) if pt.actualCostInr is not None else "",
                pt.physicalProgressPct if pt.physicalProgressPct is not None else "",
            ]
        )

    # 12. EVM
    ws12 = wb.create_sheet("EVM")
    _style_header(ws12, ["Metric", "Value", "Notes"])
    for k, v, note in [
        ("Status Date", evm.statusDate, ""),
        ("BAC (INR)", float(evm.bacInr), "Budget at Completion"),
        ("PV (INR)", float(evm.pvInr), "Planned Value"),
        ("EV (INR)", float(evm.evInr), "Earned Value"),
        ("AC (INR)", float(evm.acInr), "Actual Cost"),
        ("CV (INR)", float(evm.cvInr), "Cost Variance (EV - AC)"),
        ("SV (INR)", float(evm.svInr), "Schedule Variance (EV - PV)"),
        ("CPI", evm.cpi if evm.cpi is not None else "Unavailable", "EV / AC"),
        ("SPI", evm.spi if evm.spi is not None else "Unavailable", "EV / PV"),
        ("EAC (INR)", float(evm.eacInr) if evm.eacInr is not None else "Unavailable", "Assumes constant CPI"),
        ("ETC (INR)", float(evm.etcInr) if evm.etcInr is not None else "Unavailable", "EAC - AC"),
        ("VAC (INR)", float(evm.vacInr) if evm.vacInr is not None else "Unavailable", "BAC - EAC"),
    ]:
        ws12.append([k, v, note])

    # 13. Assumptions
    ws13 = wb.create_sheet("Assumptions")
    _style_header(ws13, ["Category", "Statement & Disclaimer"])
    for a in cpm.assumptions + cashflow.disclaimers + evm.assumptions:
        ws13.append(["Planning Disclaimer", a])

    buf = io.BytesIO()
    wb.save(buf)
    raw = buf.getvalue()

    # Self-validate reopened workbook
    chk = load_workbook(io.BytesIO(raw), data_only=False)
    sheet_names = list(chk.sheetnames)
    elapsed_ms = int((time.perf_counter() - t0) * 1000)

    return ExportArtifact(
        file_name=sanitize_filename(project_name, project_revision, "schedule", "xlsx"),
        mime_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        export_format="schedule_xlsx",
        data=raw,
        generation_ms=elapsed_ms,
        metadata={"sheets": sheet_names, "sheetCount": len(sheet_names), "exporterVersion": EXPORTER_VERSION},
    )


def export_schedule_pdf(
    project_name: str,
    project_revision: int,
    schedule: PlanningSchedule,
    cpm: CPMCalculationResult,
    cashflow: CashFlowReport,
    evm: EarnedValueReport,
    resources: ResourceDemandReport,
) -> ExportArtifact:
    """Export landscape PDF planning report with vector Gantt schematic, EVM, cash flow & disclaimers."""
    t0 = time.perf_counter()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), topMargin=28, bottomMargin=28)
    styles = getSampleStyleSheet()
    story: list[Any] = [
        Paragraph(f"<b>BuildMind 4D/5D Construction Planning Report — {project_name}</b>", styles["Title"]),
        Paragraph(
            f"Schedule: {schedule.name} (v{schedule.scheduleVersion}, rev {schedule.revision}) | "
            f"Model Rev {project_revision} | Start {cpm.projectStartDate} | Finish {cpm.calculatedFinishDate} | "
            f"Duration: {cpm.totalWorkingDurationDays} working days",
            styles["Normal"],
        ),
        Spacer(1, 8),
    ]

    # Vector Gantt Chart Drawing (top 18 non-summary activities)
    acts = [a for a in cpm.activities if a.activityType != "summary"][:18]
    max_off = max(1.0, cpm.totalWorkingDurationDays)
    dw = 740
    row_h = 14
    dh = max(60, 24 + len(acts) * row_h)
    drawing = Drawing(dw, dh)
    label_w = 190
    bar_area = dw - label_w - 20
    drawing.add(Line(label_w, 8, label_w, dh - 6, strokeColor=colors.grey))
    for i, a in enumerate(acts):
        y = dh - 20 - i * row_h
        drawing.add(String(4, y + 3, f"{a.code} {a.name[:22]}", fontSize=7, fillColor=colors.black))
        x0 = label_w + (a.earlyStartOffset / max_off) * bar_area
        bw = max(4.0, ((a.earlyFinishOffset - a.earlyStartOffset) / max_off) * bar_area)
        fill_c = colors.crimson if a.isCritical else colors.steelblue
        if a.activityType == "milestone":
            drawing.add(Rect(x0 - 3, y + 3, 6, 6, fillColor=colors.darkgoldenrod, strokeColor=colors.black))
        else:
            drawing.add(Rect(x0, y + 2, bw, 8, fillColor=fill_c, strokeColor=None))
    story.append(Paragraph("<b>Vector CPM Gantt Summary (Red = Critical Path, Blue = Non-Critical)</b>", styles["Heading3"]))
    story.append(drawing)
    story.append(Spacer(1, 8))

    # Activities Table
    tbl_data = [["Code", "Activity", "Dur(d)", "Early Start", "Early Finish", "TF(d)", "Crit", "Budget (INR)"]]
    for a in cpm.activities[:30]:
        tbl_data.append(
            [
                a.code,
                a.name[:34],
                f"{a.durationDays:.1f}",
                a.earlyStartDate,
                a.earlyFinishDate,
                f"{a.totalFloatDays:.1f}",
                "CRIT" if a.isCritical else "",
                a.allocatedCostInr,
            ]
        )
    tbl = Table(tbl_data, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.grey),
            ]
        )
    )
    story.append(tbl)
    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            f"<b>EVM Summary (Status {evm.statusDate}):</b> BAC={evm.bacInr} | PV={evm.pvInr} | EV={evm.evInr} | "
            f"AC={evm.acInr} | CPI={evm.cpi or 'N/A'} | SPI={evm.spi or 'N/A'} | Unallocated={cashflow.unallocatedBudgetInr}",
            styles["Normal"],
        )
    )
    story.append(
        Paragraph(
            f"<b>Resource Notice:</b> {resources.notice} Over-allocated resource-days: {len(resources.overAllocationDates)}.",
            styles["Normal"],
        )
    )
    story.append(
        Paragraph(
            "<i>Disclaimer: Preliminary planning schedule using illustrative demonstration productivity rates. Not resource-leveled; requires professional engineering review.</i>",
            styles["Normal"],
        )
    )

    doc.build(story)
    raw = buf.getvalue()
    if not raw.startswith(b"%PDF-"):
        raise ValueError("Generated PDF missing %PDF- header.")
    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    return ExportArtifact(
        file_name=sanitize_filename(project_name, project_revision, "schedule", "pdf"),
        mime_type="application/pdf",
        export_format="schedule_pdf",
        data=raw,
        generation_ms=elapsed_ms,
        metadata={"activityCount": len(cpm.activities), "exporterVersion": EXPORTER_VERSION},
    )


def export_schedule_csv(
    project_name: str, project_revision: int, cpm: CPMCalculationResult
) -> ExportArtifact:
    t0 = time.perf_counter()
    sbuf = io.StringIO()
    writer = csv.writer(sbuf)
    writer.writerow(
        ["code", "name", "type", "wbsId", "calendarId", "durationDays", "earlyStartDate", "earlyFinishDate", "lateStartDate", "lateFinishDate", "totalFloatDays", "freeFloatDays", "isCritical", "allocatedCostInr", "physicalPercentComplete"]
    )
    for r in cpm.activities:
        writer.writerow(
            [r.code, r.name, r.activityType, r.wbsId, r.calendarId, r.durationDays, r.earlyStartDate, r.earlyFinishDate, r.lateStartDate, r.lateFinishDate, r.totalFloatDays, r.freeFloatDays, r.isCritical, r.allocatedCostInr, r.physicalPercentComplete]
        )
    raw = sbuf.getvalue().encode("utf-8")
    return ExportArtifact(
        file_name=sanitize_filename(project_name, project_revision, "schedule", "csv"),
        mime_type="text/csv",
        export_format="schedule_csv",
        data=raw,
        generation_ms=int((time.perf_counter() - t0) * 1000),
        metadata={"rowCount": len(cpm.activities)},
    )


def export_schedule_json(
    project_name: str,
    project_revision: int,
    schedule: PlanningSchedule,
    cpm: CPMCalculationResult,
) -> ExportArtifact:
    t0 = time.perf_counter()
    payload = {
        "schedule": schedule.model_dump(mode="json"),
        "cpm": cpm.model_dump(mode="json"),
        "exporterVersion": EXPORTER_VERSION,
    }
    raw = json.dumps(payload, indent=2).encode("utf-8")
    return ExportArtifact(
        file_name=sanitize_filename(project_name, project_revision, "schedule", "json"),
        mime_type="application/json",
        export_format="schedule_json",
        data=raw,
        generation_ms=int((time.perf_counter() - t0) * 1000),
        metadata={"scheduleId": schedule.scheduleId, "scheduleVersion": schedule.scheduleVersion},
    )
