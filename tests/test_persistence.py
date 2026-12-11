"""Database persistence and restart durability tests."""

from __future__ import annotations

import os
from collections.abc import Generator
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from buildmind.config import ActorContext, Settings, get_current_actor, get_settings
from buildmind.database.session import get_db_session
from buildmind.main import create_app
from buildmind.persistence import Base


def _client_for(db_url: str) -> tuple[TestClient, object]:
    connect_args = {"check_same_thread": False} if db_url.startswith("sqlite") else {}
    engine = create_engine(db_url, pool_pre_ping=True, future=True, connect_args=connect_args)
    if db_url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _fk(conn: object, _rec: object) -> None:
            cur = conn.cursor()  # type: ignore[attr-defined]
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    settings = Settings(APP_ENV="test", APP_DEBUG=False)
    app = create_app(settings_override=settings)

    def _override_db() -> Generator[Session, None, None]:
        session = factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_db_session] = _override_db
    app.dependency_overrides[get_current_actor] = lambda: ActorContext(
        actor_id="restart-tester", role="owner", auth_mode="pytest_override"
    )
    return TestClient(app), engine


def test_project_and_history_survive_backend_restart(tmp_path: Path) -> None:
    db_url = os.environ.get("BUILDMIND_TEST_DATABASE_URL") or f"sqlite:///{tmp_path / 'persist.db'}"

    client1, eng1 = _client_for(db_url)
    with client1:
        pid = client1.post("/api/v1/projects", json={"name": "Restart Test"}).json()["project"][
            "projectId"
        ]
        res = client1.post(
            f"/api/v1/projects/{pid}/commands",
            json={
                "commandId": str(uuid4()),
                "commandType": "AddWall",
                "expectedRevision": 0,
                "payload": {
                    "wallId": "w-survive",
                    "start": {"x": 0, "y": 0},
                    "end": {"x": 5, "y": 0},
                },
            },
        )
        assert res.status_code == 200
    eng1.dispose()  # type: ignore[attr-defined]

    client2, eng2 = _client_for(db_url)
    with client2:
        got = client2.get(f"/api/v1/projects/{pid}")
        assert got.status_code == 200
        assert got.json()["project"]["revision"] == 1
        assert got.json()["project"]["elements"]["walls"][0]["id"] == "w-survive"
        assert got.json()["canUndo"] is True

        undone = client2.post(
            f"/api/v1/projects/{pid}/commands",
            json={
                "commandId": str(uuid4()),
                "commandType": "Undo",
                "expectedRevision": 1,
                "payload": {"steps": 1},
            },
        )
        assert undone.status_code == 200
        assert undone.json()["resultingRevision"] == 2
        assert undone.json()["project"]["elements"]["walls"] == []
    eng2.dispose()  # type: ignore[attr-defined]
