# Professional Exports Center (`EXPORTER_VERSION = "3.0.0"`)

Implemented in [packages/exporters/buildmind_exporters/](file:///C:/Sagar/Personal%20Project%202/BuildMind/packages/exporters/buildmind_exporters/) and [exports.py](file:///C:/Sagar/Personal%20Project%202/BuildMind/apps/api/buildmind/routers/exports.py).

## Supported Export Formats
All exports serialize from the backend canonical `ProjectModel`, `QuantityAndBOQResponse`, and `CostEstimateResult`, sanitize download filenames (`sanitize_filename`), persist downloadable artifacts in `export_jobs` (`byte_data`), and verify output readability before returning:

1. **Canonical JSON (`json`)**: Authoritative `ProjectModel` JSON snapshot tagged with `schemaVersion` & `revision`.
2. **Excel Workbook (`xlsx` via `openpyxl==3.1.5`)** — [xlsx_exporter.py](file:///C:/Sagar/Personal%20Project%202/BuildMind/packages/exporters/buildmind_exporters/xlsx_exporter.py):
   - Multi-sheet workbook (`Project Summary`, `Quantity Takeoff`, `Bill of Quantities`, `Rate Traceability`, `Cost Estimate`, `Assumptions & Notes`) with formatted headers, Decimal numbers, and live `SUM` formulas, reopened via `openpyxl.load_workbook(..., data_only=False)` to validate structure.
3. **Engineering PDF Report (`pdf` via `reportlab==5.1.3`)** — [pdf_exporter.py](file:///C:/Sagar/Personal%20Project%202/BuildMind/packages/exporters/buildmind_exporters/pdf_exporter.py):
   - Branded multi-section PDF containing cover metadata, executive cost/completeness summary, **vector 2D floor plan schematic** (walls, openings, clear room labels), BOQ & Cost Breakdown table, and statutory/estimation disclaimers. Reopened to check `%PDF-` signature & page count.
4. **AutoCAD DXF (`dxf` via `ezdxf==1.4.5`)**: See [DXF_EXPORT.md](file:///C:/Sagar/Personal%20Project%202/BuildMind/docs/DXF_EXPORT.md).
5. **OpenBIM IFC4 (`ifc` via `ifcopenshell==0.9.0.post1`)**: See [IFC_EXPORT.md](file:///C:/Sagar/Personal%20Project%202/BuildMind/docs/IFC_EXPORT.md).
