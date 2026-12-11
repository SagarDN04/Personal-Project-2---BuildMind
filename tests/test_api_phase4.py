"""Phase 4 PostgreSQL integration tests: planning API, cycles, baselines, progress, EVM, 4D & exports."""

from __future__ import annotations

import io
import json
from uuid import uuid4

from fastapi.testclient import TestClient
from openpyxl import load_workbook

from buildmind.main import create_app


def test_phase4_end_to_end_postgresql_workflow(client: TestClient) -> None:
    # 1. Create Project, Room, Door, Slab & Column via central CommandBus
    p_resp = client.post("/api/v1/projects", json={"name": "Phase4 4D Villa"})
    assert p_resp.status_code == 201
    proj = p_resp.json()["project"]
    pid = proj["projectId"]
    rev = proj["revision"]

    cmds = [
        {"commandId": str(uuid4()), "commandType": "AddWall", "expectedRevision": 0, "payload": {"wallId": "w1", "levelId": "level-ground", "start": {"x": 0, "y": 0}, "end": {"x": 4, "y": 0}, "thicknessM": 0.23, "heightM": 3.0}},
        {"commandId": str(uuid4()), "commandType": "AddWall", "expectedRevision": 1, "payload": {"wallId": "w2", "levelId": "level-ground", "start": {"x": 4, "y": 0}, "end": {"x": 4, "y": 3}, "thicknessM": 0.23, "heightM": 3.0}},
        {"commandId": str(uuid4()), "commandType": "AddWall", "expectedRevision": 2, "payload": {"wallId": "w3", "levelId": "level-ground", "start": {"x": 4, "y": 3}, "end": {"x": 0, "y": 3}, "thicknessM": 0.23, "heightM": 3.0}},
        {"commandId": str(uuid4()), "commandType": "AddWall", "expectedRevision": 3, "payload": {"wallId": "w4", "levelId": "level-ground", "start": {"x": 0, "y": 3}, "end": {"x": 0, "y": 0}, "thicknessM": 0.23, "heightM": 3.0}},
        {"commandId": str(uuid4()), "commandType": "AddSlab", "expectedRevision": 4, "payload": {"slabId": "sl1", "levelId": "level-ground", "polygon": [{"x": 0, "y": 0}, {"x": 4, "y": 0}, {"x": 4, "y": 3}, {"x": 0, "y": 3}], "thicknessM": 0.15}},
    ]
    for c in cmds:
        r = client.post(f"/api/v1/projects/{pid}/commands", json=c)
        assert r.status_code == 200, r.text
        rev = r.json()["project"]["revision"]

    # 2. Quantities + Save Immutable Phase 3 Estimate v1
    q_r = client.post(f"/api/v1/projects/{pid}/quantities/calculate", json={"forceRecalculate": True})
    assert q_r.status_code == 200
    est_r = client.post(
        f"/api/v1/projects/{pid}/estimates",
        json={"save": True, "notes": "Baseline 5D Estimate", "expectedRevision": rev},
    )
    assert est_r.status_code == 200
    est = est_r.json()
    est_id = est["estimateId"]

    # 3. Calendars & Productivity
    cals = client.get("/api/v1/calendars").json()
    prods = client.get("/api/v1/productivity-records").json()
    assert len(cals) >= 3 and len(prods) >= 6

    # 4. Create Schedule -> Generate Preview -> Approve
    s_cr = client.post(
        f"/api/v1/projects/{pid}/schedules",
        json={"name": "Villa Construction Plan", "startDate": "2026-03-02", "calendarId": "cal-mon-sat", "sourceEstimateVersionId": est_id},
    )
    assert s_cr.status_code == 201
    sid = s_cr.json()["schedule"]["scheduleId"]
    s_rev = s_cr.json()["schedule"]["revision"]

    prev_r = client.post(
        f"/api/v1/projects/{pid}/schedules/{sid}/generate/preview",
        json={"includeNonModelledTemplates": True, "estimateVersionId": est_id},
    )
    assert prev_r.status_code == 200
    preview = prev_r.json()
    assert len(preview["activities"]) >= 6

    app_r = client.post(
        f"/api/v1/projects/{pid}/schedules/{sid}/generate/approve",
        json={"expectedRevision": s_rev, "preview": preview},
    )
    assert app_r.status_code == 200
    s_rev = app_r.json()["schedule"]["revision"]
    base_finish = app_r.json()["cpm"]["calculatedFinishDate"]

    # 5. Save Immutable Baseline v1
    b_r = client.post(
        f"/api/v1/projects/{pid}/schedules/{sid}/baselines",
        json={"snapshotKind": "baseline", "notes": "Approved Construction Baseline"},
    )
    assert b_r.status_code == 201
    b_ver = b_r.json()
    assert b_ver["scheduleVersion"] == 1

    # 6. Cycle rejection + Stale revision conflict
    cyc_r = client.post(
        f"/api/v1/projects/{pid}/schedules/{sid}/commands",
        json={
            "commandType": "AddDependency",
            "expectedRevision": s_rev,
            "payload": {
                "predecessorActivityId": "act-handover-ms",
                "successorActivityId": "act-start-ms",
                "relationshipType": "FS",
                "lagDays": 0,
            },
        },
    )
    assert cyc_r.status_code == 422
    assert cyc_r.json()["error"]["code"] == "DEPENDENCY_CYCLE_DETECTED"
    assert len(cyc_r.json()["error"]["details"]["cyclePath"]) >= 3

    stale_r = client.post(
        f"/api/v1/projects/{pid}/schedules/{sid}/commands",
        json={
            "commandType": "UpdateActivity",
            "expectedRevision": s_rev - 1,
            "payload": {"activityId": "act-level-ground-masonry", "durationDays": 12},
        },
    )
    assert stale_r.status_code == 409

    # 7. Extend Masonry duration (+6 days), check Baseline v1 remains untouched via Compare
    upd_r = client.post(
        f"/api/v1/projects/{pid}/schedules/{sid}/commands",
        json={
            "commandType": "UpdateActivity",
            "expectedRevision": s_rev,
            "payload": {"activityId": "act-level-ground-masonry", "durationDays": 12},
        },
    )
    assert upd_r.status_code == 200
    s_rev = upd_r.json()["schedule"]["revision"]

    cmp_r = client.post(
        f"/api/v1/projects/{pid}/schedules/{sid}/compare",
        json={"baselineVersionId": b_ver["versionId"]},
    )
    assert cmp_r.status_code == 200
    assert cmp_r.json()["baselineFinishDate"] == base_finish
    assert cmp_r.json()["durationDeltaDays"] > 0

    # 8. What-If Preview (non-mutating)
    wi_r = client.post(
        f"/api/v1/projects/{pid}/schedules/{sid}/what-if",
        json={"crewMultiplier": 2.0},
    )
    assert wi_r.status_code == 200
    assert wi_r.json()["comparison"]["durationDeltaDays"] <= 0

    # 9. Record Progress -> Verify EVM, S-Curve, Resources, Cashflow & 4D Simulation
    prg_r = client.post(
        f"/api/v1/projects/{pid}/schedules/{sid}/progress",
        json={
            "activityId": "act-level-ground-masonry",
            "statusDate": "2026-03-10",
            "actualStart": "2026-03-08",
            "physicalPercentComplete": 50.0,
            "actualCostInr": "25000.00",
            "status": "in_progress",
            "notes": "Half masonry complete",
        },
    )
    assert prg_r.status_code == 201

    evm = client.get(f"/api/v1/projects/{pid}/schedules/{sid}/earned-value").json()
    assert evm["hasActualData"] is True
    assert float(evm["acInr"]) == 25000.0
    assert evm["cpi"] is not None

    sc = client.get(f"/api/v1/projects/{pid}/schedules/{sid}/s-curve").json()
    assert sc["hasActualProgressData"] is True
    assert sc["hasBaselineData"] is True

    cf = client.get(f"/api/v1/projects/{pid}/schedules/{sid}/cashflow").json()
    assert cf["allocatedBudgetPaise"] + cf["unallocatedBudgetPaise"] == est["grandTotalPaise"]

    res_rep = client.get(f"/api/v1/projects/{pid}/schedules/{sid}/resources").json()
    assert res_rep["resourceLeveled"] is False

    sim_cur = client.get(f"/api/v1/projects/{pid}/schedules/{sid}/simulation?queryDate=2026-03-10&mode=current").json()
    sim_act = client.get(f"/api/v1/projects/{pid}/schedules/{sid}/simulation?queryDate=2026-03-10&mode=actual").json()
    assert "w1" in sim_cur["elementStatuses"]
    assert sim_act["hasActualProgress"] is True

    # 10. Generate & Validate Real Schedule Exports (XLSX 13 sheets, PDF, CSV, JSON)
    ex_x = client.post(
        f"/api/v1/projects/{pid}/exports",
        json={"exportFormat": "schedule_xlsx", "scheduleId": sid},
    )
    assert ex_x.status_code == 200
    dl_x = client.get(f"/api/v1/projects/{pid}/exports/{ex_x.json()['exportId']}/download")
    wb = load_workbook(io.BytesIO(dl_x.content), data_only=False)
    assert len(wb.sheetnames) == 13
    assert "Critical Path" in wb.sheetnames and "EVM" in wb.sheetnames

    ex_p = client.post(
        f"/api/v1/projects/{pid}/exports",
        json={"exportFormat": "schedule_pdf", "scheduleId": sid},
    )
    assert ex_p.status_code == 200
    dl_p = client.get(f"/api/v1/projects/{pid}/exports/{ex_p.json()['exportId']}/download")
    assert dl_p.content.startswith(b"%PDF-")

    ex_c = client.post(
        f"/api/v1/projects/{pid}/exports",
        json={"exportFormat": "schedule_csv", "scheduleId": sid},
    )
    assert ex_c.status_code == 200
    dl_c = client.get(f"/api/v1/projects/{pid}/exports/{ex_c.json()['exportId']}/download")
    assert "earlyStartDate,earlyFinishDate" in dl_c.content.decode("utf-8")

    ex_j = client.post(
        f"/api/v1/projects/{pid}/exports",
        json={"exportFormat": "schedule_json", "scheduleId": sid},
    )
    assert ex_j.status_code == 200
    dl_j = client.get(f"/api/v1/projects/{pid}/exports/{ex_j.json()['exportId']}/download")
    parsed_j = json.loads(dl_j.content.decode("utf-8"))
    assert parsed_j["schedule"]["scheduleId"] == sid

    # 11. Model geometry edit marks schedule as stale without mutating schedule
    w5 = client.post(
        f"/api/v1/projects/{pid}/commands",
        json={
            "commandId": str(uuid4()),
            "commandType": "AddWall",
            "expectedRevision": rev,
            "payload": {"wallId": "w5", "levelId": "level-ground", "start": {"x": 6, "y": 0}, "end": {"x": 9, "y": 0}, "thicknessM": 0.23, "heightM": 3.0},
        },
    )
    assert w5.status_code == 200
    s_check = client.get(f"/api/v1/projects/{pid}/schedules/{sid}").json()
    assert s_check["isGeometryStale"] is True


_ = create_app
