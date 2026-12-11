"""Phase 2 command bus, API router, material, and Undo/Redo integration tests."""

from __future__ import annotations

from uuid import uuid4

from fastapi.testclient import TestClient


def _create_project(client: TestClient, name: str = "Phase 2 API Project") -> dict:
    resp = client.post(
        "/api/v1/projects",
        json={"name": name},
    )
    assert resp.status_code == 201
    return resp.json()["project"]


def _exec(
    client: TestClient,
    project_id: str,
    rev: int,
    cmd_type: str,
    payload: dict,
) -> tuple[int, dict]:
    resp = client.post(
        f"/api/v1/projects/{project_id}/commands",
        json={
            "commandId": str(uuid4()),
            "commandType": cmd_type,
            "payload": payload,
            "expectedRevision": rev,
            "source": "api_client",
        },
    )
    return resp.status_code, resp.json()


def test_phase2_commands_lifecycle_and_3d_geometry_endpoint(client: TestClient) -> None:
    proj = _create_project(client)
    pid = proj["projectId"]
    rev = proj["revision"]

    # Add a 6m wall
    code, res = _exec(
        client,
        pid,
        rev,
        "AddWall",
        {
            "wallId": "wall-main",
            "levelId": "level-ground",
            "start": {"x": 0.0, "y": 0.0},
            "end": {"x": 6.0, "y": 0.0},
            "thicknessM": 0.23,
            "heightM": 3.0,
        },
    )
    assert code == 200
    rev = res["resultingRevision"]

    # Add hosted door + window, then UpdateOpening
    code, res = _exec(
        client,
        pid,
        rev,
        "AddOpening",
        {
            "openingId": "door-1",
            "openingType": "door",
            "levelId": "level-ground",
            "hostWallId": "wall-main",
            "offsetAlongWallM": 1.0,
            "widthM": 0.9,
            "heightM": 2.1,
            "sillHeightM": 0.0,
            "swingDirection": "left_in",
            "leafCount": 1,
        },
    )
    assert code == 200
    rev = res["resultingRevision"]

    code, res = _exec(
        client,
        pid,
        rev,
        "UpdateOpening",
        {"openingId": "door-1", "widthM": 1.2, "leafCount": 2, "swingDirection": "right_out"},
    )
    assert code == 200
    rev = res["resultingRevision"]
    assert res["project"]["elements"]["openings"][0]["leafCount"] == 2

    # Add Slab, Column, Beam, Stair
    code, res = _exec(
        client,
        pid,
        rev,
        "AddSlab",
        {
            "slabId": "slab-1",
            "levelId": "level-ground",
            "polygon": [{"x": 0, "y": 0}, {"x": 6, "y": 0}, {"x": 6, "y": 4}, {"x": 0, "y": 4}],
            "thicknessM": 0.15,
        },
    )
    assert code == 200
    rev = res["resultingRevision"]

    code, res = _exec(
        client,
        pid,
        rev,
        "AddColumn",
        {
            "columnId": "col-1",
            "levelId": "level-ground",
            "position": {"x": 0.0, "y": 0.0},
            "shape": "circular",
            "diameterM": 0.35,
            "heightM": 3.0,
        },
    )
    assert code == 200
    rev = res["resultingRevision"]

    code, res = _exec(
        client,
        pid,
        rev,
        "AddBeam",
        {
            "beamId": "beam-1",
            "levelId": "level-ground",
            "start": {"x": 0.0, "y": 0.0},
            "end": {"x": 6.0, "y": 0.0},
            "widthM": 0.23,
            "depthM": 0.45,
            "elevationM": 3.0,
        },
    )
    assert code == 200
    rev = res["resultingRevision"]

    code, res = _exec(
        client,
        pid,
        rev,
        "AddStair",
        {
            "stairId": "stair-1",
            "levelId": "level-ground",
            "start": {"x": 1.0, "y": 1.0},
            "directionDeg": 0.0,
            "widthM": 1.0,
            "totalRiseM": 3.0,
            "riserCount": 16,
            "treadDepthM": 0.25,
        },
    )
    assert code == 200
    rev = res["resultingRevision"]

    # Add custom material and assign to column
    code, res = _exec(
        client,
        pid,
        rev,
        "AddMaterial",
        {
            "materialId": "mat-laterite",
            "name": "Kolhapur Laterite",
            "category": "stone",
            "colorHex": "#9a3412",
            "roughness": 0.85,
        },
    )
    assert code == 200
    rev = res["resultingRevision"]

    code, res = _exec(
        client,
        pid,
        rev,
        "AssignMaterial",
        {"elementId": "col-1", "elementType": "column", "materialId": "mat-laterite"},
    )
    assert code == 200
    rev = res["resultingRevision"]
    assert res["project"]["elements"]["columns"][0]["materialId"] == "mat-laterite"

    # Verify /materials endpoint
    mat_resp = client.get(f"/api/v1/projects/{pid}/materials")
    assert mat_resp.status_code == 200
    assert any(m["id"] == "mat-laterite" for m in mat_resp.json())

    # Verify /geometry/3d endpoint
    g3d_resp = client.get(f"/api/v1/projects/{pid}/geometry/3d")
    assert g3d_resp.status_code == 200
    g3d = g3d_resp.json()
    assert g3d["revision"] == rev
    assert len(g3d["wallSegments"]) == 3
    assert len(g3d["openings"]) == 1
    assert len(g3d["slabs"]) == 1
    assert len(g3d["columns"]) == 1
    assert len(g3d["beams"]) == 1
    assert len(g3d["stairs"]) == 1

    # Undo AssignMaterial and Redo
    code, undo_res = _exec(client, pid, rev, "Undo", {"steps": 1})
    assert code == 200
    assert undo_res["resultingRevision"] > rev
    assert undo_res["project"]["elements"]["columns"][0]["materialId"] == "mat-rcc-m25"
    rev = undo_res["resultingRevision"]

    code, redo_res = _exec(client, pid, rev, "Redo", {"steps": 1})
    assert code == 200
    assert redo_res["project"]["elements"]["columns"][0]["materialId"] == "mat-laterite"


def test_atomic_rollback_on_overlapping_slab_or_populated_delete_level(
    client: TestClient,
) -> None:
    proj = _create_project(client)
    pid = proj["projectId"]
    rev = proj["revision"]

    poly = [{"x": 0, "y": 0}, {"x": 4, "y": 0}, {"x": 4, "y": 4}, {"x": 0, "y": 4}]
    code, res = _exec(client, pid, rev, "AddSlab", {"slabId": "s1", "polygon": poly})
    assert code == 200
    rev = res["resultingRevision"]

    # Second identical slab must fail validation & NOT mutate project
    bad_code, _ = _exec(client, pid, rev, "AddSlab", {"slabId": "s2", "polygon": poly})
    assert bad_code == 422

    # Populated level cannot be deleted
    code, res = _exec(
        client,
        pid,
        rev,
        "AddLevel",
        {"levelId": "level-first", "name": "First", "elevationM": 3.0},
    )
    assert code == 200
    rev = res["resultingRevision"]
    code, _ = _exec(
        client,
        pid,
        rev,
        "AddColumn",
        {"levelId": "level-first", "position": {"x": 1, "y": 1}},
    )
    assert code == 200
    rev += 1

    del_bad_code, _ = _exec(client, pid, rev, "DeleteLevel", {"levelId": "level-first"})
    assert del_bad_code == 422

    # Current authoritative revision must match rev
    fetched = client.get(f"/api/v1/projects/{pid}").json()["project"]
    assert fetched["revision"] == rev
    assert len(fetched["elements"]["slabs"]) == 1
