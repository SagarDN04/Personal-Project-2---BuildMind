"""REST API integration tests covering health, ready, commands, geometry, and previews."""

from __future__ import annotations

from uuid import uuid4

from fastapi.testclient import TestClient


def test_health_ready_project_crud_history_and_geometry_endpoints(client: TestClient) -> None:
    assert client.get("/api/v1/health").status_code == 200
    ready = client.get("/api/v1/ready")
    assert ready.status_code == 200
    assert ready.json()["database"]["connected"] is True

    created = client.post("/api/v1/projects", json={"name": "Kolhapur API Project"})
    assert created.status_code == 201
    pid = created.json()["project"]["projectId"]

    listed = client.get("/api/v1/projects")
    assert listed.status_code == 200
    assert any(p["projectId"] == pid for p in listed.json())

    # Batch create 4-wall 5x4m room
    batch = client.post(
        f"/api/v1/projects/{pid}/commands",
        json={
            "commandId": str(uuid4()),
            "commandType": "BatchCommand",
            "expectedRevision": 0,
            "payload": {
                "commands": [
                    {
                        "commandType": "AddWall",
                        "payload": {"start": {"x": 0, "y": 0}, "end": {"x": 5, "y": 0}},
                    },
                    {
                        "commandType": "AddWall",
                        "payload": {"start": {"x": 5, "y": 0}, "end": {"x": 5, "y": 4}},
                    },
                    {
                        "commandType": "AddWall",
                        "payload": {"start": {"x": 5, "y": 4}, "end": {"x": 0, "y": 4}},
                    },
                    {
                        "commandType": "AddWall",
                        "payload": {"start": {"x": 0, "y": 4}, "end": {"x": 0, "y": 0}},
                    },
                ]
            },
        },
    )
    assert batch.status_code == 200
    assert batch.json()["resultingRevision"] == 1

    geo = client.get(f"/api/v1/projects/{pid}/geometry")
    assert geo.status_code == 200
    g_data = geo.json()
    assert g_data["revision"] == 1
    assert g_data["validation"]["valid"] is True
    assert len(g_data["levels"][0]["roomDetection"]["rooms"]) == 1
    assert g_data["levels"][0]["roomDetection"]["rooms"][0]["centerlineAreaSqm"] == 20.0

    val_resp = client.post(f"/api/v1/projects/{pid}/geometry/validate")
    assert val_resp.status_code == 200
    assert val_resp.json()["valid"] is True

    rooms_resp = client.post(f"/api/v1/projects/{pid}/rooms/detect")
    assert rooms_resp.status_code == 200
    assert rooms_resp.json()["revision"] == 1

    history = client.get(f"/api/v1/projects/{pid}/history")
    assert history.status_code == 200
    assert len(history.json()) == 1


def test_preview_without_mutation_approval_rejection_and_stale(client: TestClient) -> None:
    pid = client.post("/api/v1/projects", json={"name": "Preview API Test"}).json()["project"][
        "projectId"
    ]

    p_resp = client.post(
        f"/api/v1/projects/{pid}/previews",
        json={
            "commandType": "AddWall",
            "baseRevision": 0,
            "source": "ai_proposal",
            "payload": {"wallId": "w-prev", "start": {"x": 0, "y": 0}, "end": {"x": 5, "y": 0}},
        },
    )
    assert p_resp.status_code == 201
    p1 = p_resp.json()
    assert client.get(f"/api/v1/projects/{pid}").json()["project"]["revision"] == 0

    p2 = client.post(
        f"/api/v1/projects/{pid}/previews",
        json={
            "commandType": "AddWall",
            "baseRevision": 0,
            "payload": {"wallId": "w-stale", "start": {"x": 0, "y": 3}, "end": {"x": 5, "y": 3}},
        },
    ).json()

    del_resp = client.delete(f"/api/v1/projects/{pid}/previews/{p2['previewId']}")
    assert del_resp.status_code == 200
    assert del_resp.json()["status"] == "rejected"

    p3 = client.post(
        f"/api/v1/projects/{pid}/previews",
        json={
            "commandType": "AddWall",
            "baseRevision": 0,
            "payload": {"wallId": "w-stale2", "start": {"x": 0, "y": 4}, "end": {"x": 5, "y": 4}},
        },
    ).json()

    app_resp = client.post(
        f"/api/v1/projects/{pid}/previews/{p1['previewId']}/approve",
        json={"expectedBaseRevision": 0, "proposalHash": p1["proposalHash"]},
    )
    assert app_resp.status_code == 200
    assert app_resp.json()["execution"]["resultingRevision"] == 1

    stale_resp = client.post(
        f"/api/v1/projects/{pid}/previews/{p3['previewId']}/approve",
        json={"expectedBaseRevision": 0, "proposalHash": p3["proposalHash"]},
    )
    assert stale_resp.status_code == 409
    assert stale_resp.json()["error"]["code"] == "REVISION_CONFLICT"
