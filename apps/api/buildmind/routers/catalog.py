"""Global material specification, regional rate catalog, and CSV import endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from buildmind.config import ActorContext, get_current_actor
from buildmind.database.session import get_db_session
from buildmind.repositories.estimation_repo import EstimationRepository
from buildmind_costing import (
    ConstructionRateRecord,
    MaterialSpecification,
    RateKind,
    RateSourceType,
    RateVerificationStatus,
    parse_rate_csv_preview,
)

router = APIRouter(tags=["catalog"])


class StrictCatModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CreateCatalogRequest(StrictCatModel):
    catalogId: str | None = Field(default=None, min_length=2, max_length=64)
    name: str = Field(..., min_length=2, max_length=200)
    city: str = "Kolhapur"
    state: str = "Maharashtra"
    country: str = "India"
    isDemonstration: bool = False


class CreateOrVersionRateRequest(StrictCatModel):
    catalogId: str = "cat-kolhapur-demo"
    itemCode: str = Field(..., min_length=2, max_length=64)
    description: str = Field(..., min_length=2, max_length=400)
    workCategory: str = Field(..., min_length=2, max_length=64)
    materialCategory: str = "other"
    unit: str = Field(..., min_length=1, max_length=24)
    rateAmountInr: str | float | int
    city: str | None = None
    state: str | None = None
    country: str | None = None
    rateKind: RateKind = "user_defined"
    sourceType: RateSourceType = "user_entered"
    sourceName: str = "User-Entered Rate"
    sourceUrl: str | None = None
    publicationDate: str | None = None
    effectiveDate: str | None = None
    verificationStatus: RateVerificationStatus = "user_verified"
    includesMaterial: bool = True
    includesLabour: bool = True
    includesEquipment: bool = False
    includesTransport: bool = False
    includesTax: bool = False
    includesOverhead: bool = False
    applicableAssumptions: list[str] = Field(default_factory=list)


class CsvImportRequest(StrictCatModel):
    catalogId: str = "cat-kolhapur-demo"
    csvText: str = Field(..., min_length=5)


@router.get("/materials", response_model=list[MaterialSpecification])
def list_material_specifications(
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> list[MaterialSpecification]:
    _ = actor
    repo = EstimationRepository(session)
    res = repo.list_material_specs()
    session.commit()
    return res


@router.get("/rate-catalogs", response_model=list[dict[str, Any]])
def list_rate_catalogs(
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> list[dict[str, Any]]:
    _ = actor
    repo = EstimationRepository(session)
    res = repo.list_rate_catalogs()
    session.commit()
    return res


@router.post("/rate-catalogs", response_model=dict[str, Any])
def create_rate_catalog(
    body: CreateCatalogRequest,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> dict[str, Any]:
    _ = actor
    repo = EstimationRepository(session)
    created = repo.create_rate_catalog(
        catalog_id=body.catalogId,
        name=body.name,
        city=body.city,
        state=body.state,
        country=body.country,
        is_demonstration=body.isDemonstration,
    )
    session.commit()
    return created


@router.get("/rates", response_model=list[ConstructionRateRecord])
def list_rates(
    catalogId: str | None = Query(default=None),
    workCategory: str | None = Query(default=None),
    city: str | None = Query(default=None),
    includeInactive: bool = Query(default=False),
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> list[ConstructionRateRecord]:
    _ = actor
    repo = EstimationRepository(session)
    res = repo.list_rates(
        catalog_id=catalogId,
        work_category=workCategory,
        city=city,
        include_inactive=includeInactive,
    )
    session.commit()
    return res


@router.post("/rates", response_model=ConstructionRateRecord)
def create_or_version_rate(
    body: CreateOrVersionRateRequest,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> ConstructionRateRecord:
    _ = actor
    repo = EstimationRepository(session)
    rec = repo.create_or_version_rate(body.model_dump())
    session.commit()
    return rec


@router.post("/rates/import/preview", response_model=dict[str, Any])
def preview_csv_rate_import(
    body: CsvImportRequest,
    actor: ActorContext = Depends(get_current_actor),
) -> dict[str, Any]:
    _ = actor
    return parse_rate_csv_preview(body.csvText)


@router.post("/rates/import/commit", response_model=dict[str, Any])
def commit_csv_rate_import(
    body: CsvImportRequest,
    session: Session = Depends(get_db_session),
    actor: ActorContext = Depends(get_current_actor),
) -> dict[str, Any]:
    _ = actor
    parsed = parse_rate_csv_preview(body.csvText)
    repo = EstimationRepository(session)
    committed: list[ConstructionRateRecord] = []
    for row in parsed["validRows"]:
        committed.append(
            repo.create_or_version_rate({**row, "catalogId": body.catalogId})
        )
    session.commit()
    return {
        "importedCount": len(committed),
        "errorCount": len(parsed["errors"]),
        "errors": parsed["errors"],
        "rates": [r.model_dump(mode="json") for r in committed],
    }
