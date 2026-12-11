"""Phase 3 PostgreSQL integration tests: Quantities, BOQ, Rate versioning, Immutable Estimates & Real Exports."""

from __future__ import annotations

import io
from decimal import Decimal
from uuid import uuid4

import ezdxf
import ifcopenshell
import openpyxl
from fastapi.testclient import TestClient


def _setup_bim_project(client: TestClient) -> tuple[str, int, str]:
    resp = client.post("/api/v1/projects", json={"name": "Phase3 BIM & Exports Test"})
    assert resp.status_code == 201
    proj = resp.json()["project"]
    pid = proj["projectId"]
    rev = proj["revision"]

    batch = client.post(
        f"/api/v1/projects/{pid}/commands",
        json={
            "commandId": str(uuid4()),
            "commandType": "BatchCommand",
            "expectedRevision": rev,
            "payload": {
                "commands": [
                    {"commandType": "AddWall", "payload": {"wallId": "w-s", "start": {"x": 0, "y": 0}, "end": {"x": 5, "y": 0}}},
                    {"commandType": "AddWall", "payload": {"wallId": "w-e", "start": {"x": 5, "y": 0}, "end": {"x": 5, "y": 4}}},
                    {"commandType": "AddWall", "payload": {"wallId": "w-n", "start": {"x": 5, "y": 4}, "end": {"x": 0, "y": 4}}},
                    {"commandType": "AddWall", "payload": {"wallId": "w-w", "start": {"x": 0, "y": 4}, "end": {"x": 0, "y": 0}}},
                    {
                        "commandType": "AddOpening",
                        "payload": {
                            "openingId": "d-1",
                            "openingType": "door",
                            "hostWallId": "w-s",
                            "offsetAlongWallM": 1.0,
                            "widthM": 0.9,
                            "heightM": 2.1,
                        },
                    },
                    {
                        "commandType": "AddOpening",
                        "payload": {
                            "openingId": "win-1",
                            "openingType": "window",
                            "hostWallId": "w-s",
                            "offsetAlongWallM": 2.6,
                            "widthM": 1.2,
                            "heightM": 1.2,
                            "sillHeightM": 0.9,
                            "materialId": "mat-upvc-window",
                        },
                    },
                    {
                        "commandType": "AddSlab",
                        "payload": {
                            "slabId": "slab-1",
                            "polygon": [{"x": 0, "y": 0}, {"x": 5, "y": 0}, {"x": 5, "y": 4}, {"x": 0, "y": 4}],
                            "thicknessM": 0.15,
                        },
                    },
                    {
                        "commandType": "AddColumn",
                        "payload": {
                            "columnId": "col-1",
                            "position": {"x": 0, "y": 0},
                            "widthM": 0.3,
                            "depthM": 0.3,
                        },
                    },
                    {
                        "commandType": "AddBeam",
                        "payload": {
                            "beamId": "beam-1",
                            "start": {"x": 0, "y": 0},
                            "end": {"x": 5, "y": 0},
                        },
                    },
                    {
                        "commandType": "AddStair",
                        "payload": {
                            "stairId": "stair-1",
                            "start": {"x": 1.0, "y": 1.5},
                            "riserCount": 16,
                            "totalRiseM": 3.0,
                        },
                    },
                ]
            },
        },
    )
    assert batch.status_code == 200
    rev = batch.json()["resultingRevision"]
    return pid, rev, "w-e"


def test_phase3_quantities_rate_versioning_immutable_estimates_and_exports(client: TestClient) -> None:
    pid, rev, east_wall_id = _setup_bim_project(client)

    # 1. Quantities & BOQ
    q_resp = client.get(f"/api/v1/projects/{pid}/quantities")
    assert q_resp.status_code == 200
    q_data = q_resp.json()
    assert q_data["projectRevision"] == rev
    assert q_data["summary"]["doorCount"] == 1
    assert q_data["summary"]["windowCount"] == 1
    assert q_data["summary"]["clearFloorAreaSqm"] > 17.0

    # Enable preliminary steel allowance cleanly via POST /quantities/calculate
    q_steel = client.post(
        f"/api/v1/projects/{pid}/quantities/calculate",
        json={"config": {"includePreliminarySteelAllowance": True, "steelKgPerCumConcrete": 90.0}},
    )
    assert q_steel.status_code == 200
    assert q_steel.json()["summary"]["preliminarySteelKg"] > 0

    boq_resp = client.get(f"/api/v1/projects/{pid}/boq")
    assert boq_resp.status_code == 200
    assert len(boq_resp.json()["boqLines"]) >= 8

    # 2. Catalog, Materials, CSV import & Immutable Rate Versioning
    assert len(client.get("/api/v1/materials").json()) >= 8
    assert any(c["isDemonstration"] for c in client.get("/api/v1/rate-catalogs").json())

    r1 = client.post(
        "/api/v1/rates",
        json={
            "catalogId": "cat-kolhapur-demo",
            "itemCode": "USER-TEST-MAS",
            "description": "User Verified Masonry Rate",
            "workCategory": "masonry",
            "unit": "m3",
            "rateAmountInr": "7000.00",
        },
    )
    assert r1.status_code == 200
    assert r1.json()["rateVersion"] == 1

    r2 = client.post(
        "/api/v1/rates",
        json={
            "catalogId": "cat-kolhapur-demo",
            "itemCode": "USER-TEST-MAS",
            "description": "Updated User Masonry Rate",
            "workCategory": "masonry",
            "unit": "m3",
            "rateAmountInr": "7500.00",
        },
    )
    assert r2.status_code == 200
    assert r2.json()["rateVersion"] == 2
    assert r2.json()["supersedesRateId"] == r1.json()["rateId"]

    all_vers = client.get("/api/v1/rates?includeInactive=true").json()
    assert len([x for x in all_vers if x["itemCode"] == "USER-TEST-MAS"]) == 2

    # CSV import preview rejects invalid row without discarding valid row
    prev_csv = client.post(
        "/api/v1/rates/import/preview",
        json={
            "catalogId": "cat-kolhapur-demo",
            "csvText": (
                "itemCode,description,workCategory,unit,rateAmountInr\n"
                "CSV-GOOD,Good Rate,concrete,m3,6500\n"
                "CSV-BAD,Negative Rate,concrete,m3,-100\n"
            ),
        },
    )
    assert prev_csv.status_code == 200
    assert len(prev_csv.json()["validRows"]) == 1
    assert len(prev_csv.json()["errors"]) == 1

    # 3. Save Estimate v1 at rev, mutate wall geometry -> verify live cost changes & v1 immutable
    est_v1_resp = client.post(
        f"/api/v1/projects/{pid}/estimates",
        json={"save": True, "notes": "Baseline at rev 1", "scenario": "standard"},
    )
    assert est_v1_resp.status_code == 200
    est_v1 = est_v1_resp.json()
    assert est_v1["estimateVersion"] == 1
    v1_total = Decimal(est_v1["grandTotalInr"])

    # Extend closed room cleanly from 5x4 -> 8x4 via atomic BatchCommand
    mv = client.post(
        f"/api/v1/projects/{pid}/commands",
        json={
            "commandId": str(uuid4()),
            "commandType": "BatchCommand",
            "expectedRevision": rev,
            "payload": {
                "commands": [
                    {"commandType": "MoveWall", "payload": {"wallId": "w-s", "start": {"x": 0, "y": 0}, "end": {"x": 8, "y": 0}}},
                    {"commandType": "MoveWall", "payload": {"wallId": east_wall_id, "start": {"x": 8, "y": 0}, "end": {"x": 8, "y": 4}}},
                    {"commandType": "MoveWall", "payload": {"wallId": "w-n", "start": {"x": 8, "y": 4}, "end": {"x": 0, "y": 4}}},
                ]
            },
        },
    )
    assert mv.status_code == 200
    new_rev = mv.json()["resultingRevision"]

    # Live preview at new revision increases cost, while saved v1 remains immutable & flagged stale
    est_live = client.post(f"/api/v1/projects/{pid}/estimates", json={"save": False}).json()
    assert est_live["projectRevision"] == new_rev
    assert Decimal(est_live["grandTotalInr"]) > v1_total

    saved_list = client.get(f"/api/v1/projects/{pid}/estimates").json()
    assert len(saved_list) == 1
    assert saved_list[0]["grandTotalInr"] == est_v1["grandTotalInr"]
    assert saved_list[0]["isStaleRevision"] is True

    # Scenario comparison endpoint
    cmp = client.post(
        f"/api/v1/projects/{pid}/estimates/compare",
        json={"baselineScenario": "standard", "targetScenario": "economy"},
    )
    assert cmp.status_code == 200
    assert Decimal(cmp.json()["absoluteDiffInr"]) < Decimal("0.00")

    # 4. Generate & Reopen-Validate ALL 5 Real Export Deliverables
    # XLSX
    ex_xlsx = client.post(f"/api/v1/projects/{pid}/exports", json={"exportFormat": "xlsx"})
    assert ex_xlsx.status_code == 200
    xlsx_bytes = client.get(
        f"/api/v1/projects/{pid}/exports/{ex_xlsx.json()['exportId']}/download"
    ).content
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes), data_only=False)
    assert "Bill of Quantities" in wb.sheetnames
    assert "Project Summary" in wb.sheetnames

    # PDF
    ex_pdf = client.post(f"/api/v1/projects/{pid}/exports", json={"exportFormat": "pdf"})
    assert ex_pdf.status_code == 200
    pdf_bytes = client.get(
        f"/api/v1/projects/{pid}/exports/{ex_pdf.json()['exportId']}/download"
    ).content
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 1500

    # DXF
    ex_dxf = client.post(f"/api/v1/projects/{pid}/exports", json={"exportFormat": "dxf"})
    assert ex_dxf.status_code == 200
    dxf_bytes = client.get(
        f"/api/v1/projects/{pid}/exports/{ex_dxf.json()['exportId']}/download"
    ).content
    doc = ezdxf.read(io.StringIO(dxf_bytes.decode("utf-8")))
    assert "WALLS" in doc.layers
    assert "DOORS" in doc.layers
    assert len(list(doc.modelspace())) >= 10

    # IFC4
    ex_ifc = client.post(f"/api/v1/projects/{pid}/exports", json={"exportFormat": "ifc"})
    assert ex_ifc.status_code == 200
    ifc_bytes = client.get(
        f"/api/v1/projects/{pid}/exports/{ex_ifc.json()['exportId']}/download"
    ).content
    ifc_model = ifcopenshell.file.from_string(ifc_bytes.decode("utf-8"))
    assert ifc_model.schema == "IFC4"
    assert len(ifc_model.by_type("IfcWall")) == 4
    assert len(ifc_model.by_type("IfcDoor")) == 1
    assert len(ifc_model.by_type("IfcWindow")) == 1
    assert len(ifc_model.by_type("IfcSlab")) == 1
    assert len(ifc_model.by_type("IfcColumn")) == 1
    assert len(ifc_model.by_type("IfcBeam")) == 1
    assert len(ifc_model.by_type("IfcStair")) == 1

    # Native JSON
    ex_json = client.post(f"/api/v1/projects/{pid}/exports", json={"exportFormat": "json"})
    assert ex_json.status_code == 200
    json_dl = client.get(
        f"/api/v1/projects/{pid}/exports/{ex_json.json()['exportId']}/download"
    )
    assert json_dl.status_code == 200
    assert json_dl.json()["projectId"] == pid
