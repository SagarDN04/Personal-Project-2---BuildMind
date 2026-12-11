"""Multi-page Construction Estimate & BOQ PDF exporter via ReportLab."""

from __future__ import annotations

import io
import time
from typing import Any

from reportlab.graphics.shapes import Drawing, Line as GLine, String as GString
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from buildmind_costing.models import ConstructionRateRecord, CostEstimateResult
from buildmind_exporters.common import (
    EXPORTER_VERSION,
    ExportArtifact,
    sanitize_filename,
)
from buildmind_quantity.models import QuantityAndBOQResponse


def _build_vector_plan_drawing(project: Any) -> Drawing:
    """Create a scaled vector wall outline drawing directly from canonical meters."""
    width_pt, height_pt = 460.0, 180.0
    d = Drawing(width_pt, height_pt)
    walls = [w for w in project.elements.walls if w.levelId == project.levels[0].id]
    if not walls:
        d.add(GString(14, 90, "No walls on base level for vector preview.", fontSize=9))
        return d

    xs = [float(w.start.x) for w in walls] + [float(w.end.x) for w in walls]
    ys = [float(w.start.y) for w in walls] + [float(w.end.y) for w in walls]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    span_x = max(1.0, max_x - min_x)
    span_y = max(1.0, max_y - min_y)
    scale = min((width_pt - 40) / span_x, (height_pt - 36) / span_y)
    off_x = 20.0
    off_y = 20.0

    for w in walls:
        x1 = off_x + (float(w.start.x) - min_x) * scale
        y1 = off_y + (float(w.start.y) - min_y) * scale
        x2 = off_x + (float(w.end.x) - min_x) * scale
        y2 = off_y + (float(w.end.y) - min_y) * scale
        d.add(
            GLine(
                x1,
                y1,
                x2,
                y2,
                strokeColor=colors.HexColor("#0f172a"),
                strokeWidth=max(1.5, float(w.thicknessM) * scale),
            )
        )

    d.add(
        GString(
            12,
            height_pt - 12,
            f"Canonical 2D Plan Vector Preview ({project.levels[0].name}) — Units: meters",
            fontSize=8,
            fillColor=colors.HexColor("#334155"),
        )
    )
    return d


def _add_page_number(canvas_obj: Any, doc: Any) -> None:
    canvas_obj.saveState()
    canvas_obj.setFont("Helvetica", 8)
    canvas_obj.setFillColor(colors.grey)
    canvas_obj.drawRightString(
        doc.pagesize[0] - 28,
        18,
        f"BuildMind 5D BIM Report • Page {doc.page}",
    )
    canvas_obj.restoreState()


def export_pdf(
    project: Any,
    takeoff: QuantityAndBOQResponse,
    estimate: CostEstimateResult,
    rates: list[ConstructionRateRecord],
) -> ExportArtifact:
    t0 = time.perf_counter()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=landscape(A4),
        leftMargin=28,
        rightMargin=28,
        topMargin=28,
        bottomMargin=34,
        title=f"BuildMind Estimate Report - {project.metadata.name}",
    )

    styles = getSampleStyleSheet()
    title_style = styles["Title"]
    h2_style = styles["Heading2"]
    body_style = styles["BodyText"]
    small_style = ParagraphStyle(
        "SmallBody",
        parent=body_style,
        fontSize=8,
        leading=10,
        textColor=colors.HexColor("#334155"),
    )

    story: list[Any] = [
        Paragraph(
            "BuildMind — Preliminary 5D Construction Estimate & BOQ Report",
            title_style,
        ),
        Paragraph(
            f"Project: <b>{project.metadata.name}</b> | Revision: <b>{project.revision}</b> | "
            f"Estimate v{estimate.estimateVersion} ({estimate.scenario.upper()}) | "
            f"Region: {project.region.city}, {project.region.state}",
            body_style,
        ),
        Paragraph(
            f"Project ID: {project.projectId} | Exporter v{EXPORTER_VERSION} | Completeness: <b>{estimate.completeness.status}</b>",
            small_style,
        ),
        Spacer(1, 10),
        _build_vector_plan_drawing(project),
        Spacer(1, 10),
        Paragraph("1. Executive Financial & Quantity Summary", h2_style),
    ]

    summary_data = [
        ["Metric", "Value", "Financial Summary", "Amount (INR)"],
        [
            "Clear Floor Area",
            f"{takeoff.summary.clearFloorAreaSqm:.2f} m2",
            "Known Base Subtotal",
            f"INR {estimate.knownSubtotalInr}",
        ],
        [
            "Net Masonry Volume",
            f"{takeoff.summary.netMasonryVolumeCum:.3f} m3",
            "Overhead + Profit",
            f"INR {estimate.overheadAmountInr} + {estimate.profitAmountInr}",
        ],
        [
            "Concrete Volume (Modelled)",
            f"{takeoff.summary.concreteVolumeCum:.3f} m3",
            "Contingency + Escalation",
            f"INR {estimate.contingencyAmountInr} + {estimate.escalationAmountInr}",
        ],
        [
            "Plaster / Paint Area",
            f"{takeoff.summary.plasterAreaSqm:.2f} m2",
            "Tax Amount",
            f"INR {estimate.taxAmountInr}",
        ],
        [
            "Doors / Windows",
            f"{takeoff.summary.doorCount} / {takeoff.summary.windowCount}",
            "Grand Total Estimate",
            f"INR {estimate.grandTotalInr}",
        ],
    ]
    t_sum = Table(summary_data, colWidths=[160, 140, 180, 180])
    t_sum.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.whitesmoke, colors.white]),
            ]
        )
    )
    story.append(t_sum)
    story.append(Spacer(1, 12))

    # 2. Bill of Quantities table with repeated headers
    story.append(Paragraph("2. Bill of Quantities (BOQ)", h2_style))
    boq_rows: list[list[Any]] = [
        [
            "Sr",
            "Item Code",
            "Description",
            "Floor",
            "Measured",
            "Billable",
            "Unit",
            "Rate (INR)",
            "Amount (INR)",
            "Status",
        ]
    ]
    for i, ln in enumerate(estimate.lineItems, start=1):
        boq_rows.append(
            [
                str(i),
                ln.itemCode,
                Paragraph(ln.description, small_style),
                ln.levelName,
                f"{ln.measuredQuantity:.3f}",
                f"{ln.billableQuantity:.3f}",
                ln.unit,
                ln.rateAmountInr or "-",
                ln.lineAmountInr,
                ln.rateStatus,
            ]
        )

    t_boq = Table(
        boq_rows,
        colWidths=[24, 78, 225, 72, 54, 54, 34, 62, 72, 62],
        repeatRows=1,
    )
    t_boq.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(t_boq)
    story.append(Spacer(1, 12))

    # 3. Rate Sources, Missing Scope & Professional Disclaimers
    story.append(
        Paragraph(
            "3. Rate Traceability, Missing Scope & Professional Disclaimers", h2_style
        )
    )
    used_ids = set(estimate.selectedRateIds)
    for r in rates:
        if r.rateId in used_ids:
            story.append(
                Paragraph(
                    f"• <b>{r.itemCode}</b>: {r.sourceName} [{r.verificationStatus}] — INR {r.rateAmountInr}/{r.unit}",
                    small_style,
                )
            )
    for note in estimate.completeness.missingScopeNotes:
        story.append(Paragraph(f"• Missing Scope: {note}", small_style))
    for disc in estimate.disclaimers:
        story.append(Paragraph(f"• <b>Disclaimer</b>: {disc}", small_style))

    doc.build(story, onFirstPage=_add_page_number, onLaterPages=_add_page_number)
    raw = buf.getvalue()
    if not raw.startswith(b"%PDF-"):
        raise RuntimeError("Generated PDF artifact failed header validation.")

    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    return ExportArtifact(
        file_name=sanitize_filename(
            project.metadata.name, project.revision, "estimate-report", "pdf"
        ),
        mime_type="application/pdf",
        export_format="pdf",
        data=raw,
        generation_ms=elapsed_ms,
        metadata={"pages_approx": 1 + len(estimate.lineItems) // 18},
    )
