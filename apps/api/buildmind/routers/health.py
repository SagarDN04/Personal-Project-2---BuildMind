"""Health and database readiness endpoints."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from buildmind.config import Settings, get_settings
from buildmind.database.session import check_database_health, get_db_session

router = APIRouter(tags=["health"])


class DatabaseHealth(BaseModel):
    connected: bool
    detail: str
    dialect: str


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    environment: str
    database: DatabaseHealth
    timestamp: datetime


@router.get("/health", response_model=HealthResponse)
def get_health(
    session: Session = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> HealthResponse:
    connected, detail = check_database_health(session)
    dialect = session.bind.dialect.name if session.bind is not None else "unknown"
    return HealthResponse(
        status="ok" if connected else "degraded",
        service=settings.app_name,
        version="0.1.0-phase0",
        environment=settings.app_env,
        database=DatabaseHealth(connected=connected, detail=detail, dialect=dialect),
        timestamp=datetime.now(UTC),
    )


@router.get("/ready", response_model=HealthResponse)
def get_ready(
    session: Session = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> HealthResponse | JSONResponse:
    connected, detail = check_database_health(session)
    dialect = session.bind.dialect.name if session.bind is not None else "unknown"
    payload = HealthResponse(
        status="ready" if connected else "not_ready",
        service=settings.app_name,
        version="0.1.0-phase0",
        environment=settings.app_env,
        database=DatabaseHealth(connected=connected, detail=detail, dialect=dialect),
        timestamp=datetime.now(UTC),
    )
    if not connected:
        return JSONResponse(status_code=503, content=payload.model_dump(mode="json"))
    return payload
