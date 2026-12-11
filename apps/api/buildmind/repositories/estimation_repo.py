"""PostgreSQL repositories for Phase 3 estimation, rate catalogs, quantity runs, and exports."""

from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from buildmind.config import BuildMindError
from buildmind.models.orm import (
    ConstructionRateORM,
    EstimateVersionORM,
    ExportJobORM,
    MaterialSpecificationORM,
    MeasurementConfigurationORM,
    QuantityRunORM,
    RateCatalogORM,
)
from buildmind_costing import (
    ConstructionRateRecord,
    CostEstimateResult,
    MaterialSpecification,
    default_material_specifications,
    demonstration_kolhapur_rates,
    fmt_inr,
    to_decimal,
    to_paise,
)
from buildmind_quantity import MeasurementConfig, QuantityAndBOQResponse


class EstimationRepository:
    """Repository handling immutable rate versions, quantity runs, estimates, and exports."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def ensure_seeded_defaults(self) -> None:
        """Idempotently seed material specs & clearly labelled demonstration rate catalog."""
        existing_specs = self.session.scalar(
            select(func.count(MaterialSpecificationORM.spec_id))
        )
        if not existing_specs:
            for spec in default_material_specifications():
                self.session.add(
                    MaterialSpecificationORM(
                        spec_id=spec.specId,
                        material_id=spec.materialId,
                        name=spec.name,
                        category=spec.category,
                        unit=spec.unit,
                        spec_json=spec.model_dump(mode="json"),
                        verification_status=spec.verificationStatus,
                    )
                )

        demo_cat = self.session.get(RateCatalogORM, "cat-kolhapur-demo")
        if demo_cat is None:
            self.session.add(
                RateCatalogORM(
                    catalog_id="cat-kolhapur-demo",
                    name="Kolhapur Construction Rates [DEMONSTRATION DATASET ONLY]",
                    region_city="Kolhapur",
                    region_state="Maharashtra",
                    region_country="India",
                    currency="INR",
                    active_version=1,
                    is_demonstration=True,
                )
            )
            self.session.flush()
            for r in demonstration_kolhapur_rates():
                self.session.add(self._rate_to_orm(r))
        self.session.flush()

    @staticmethod
    def _rate_to_orm(r: ConstructionRateRecord) -> ConstructionRateORM:
        return ConstructionRateORM(
            rate_id=r.rateId,
            catalog_id=r.catalogId,
            catalog_version=r.catalogVersion,
            rate_version=r.rateVersion,
            supersedes_rate_id=r.supersedesRateId,
            item_code=r.itemCode,
            description=r.description,
            work_category=r.workCategory,
            material_category=r.materialCategory,
            unit=r.unit,
            rate_amount_inr=to_decimal(r.rateAmountInr),
            rate_paise=r.ratePaise,
            city=r.city,
            state=r.state,
            country=r.country,
            rate_kind=r.rateKind,
            source_type=r.sourceType,
            source_name=r.sourceName,
            source_url=r.sourceUrl,
            publication_date=r.publicationDate,
            effective_date=r.effectiveDate,
            retrieval_date=r.retrievalDate,
            verification_status=r.verificationStatus,
            record_json=r.model_dump(mode="json"),
            active=r.active,
        )

    def list_material_specs(self) -> list[MaterialSpecification]:
        self.ensure_seeded_defaults()
        rows = list(
            self.session.scalars(
                select(MaterialSpecificationORM).order_by(MaterialSpecificationORM.name)
            )
        )
        return [MaterialSpecification.model_validate(r.spec_json) for r in rows]

    def list_rate_catalogs(self) -> list[dict[str, Any]]:
        self.ensure_seeded_defaults()
        rows = list(
            self.session.scalars(
                select(RateCatalogORM).order_by(RateCatalogORM.created_at)
            )
        )
        return [
            {
                "catalogId": r.catalog_id,
                "name": r.name,
                "city": r.region_city,
                "state": r.region_state,
                "country": r.region_country,
                "currency": r.currency,
                "activeVersion": r.active_version,
                "isDemonstration": r.is_demonstration,
                "createdAt": r.created_at.isoformat(),
            }
            for r in rows
        ]

    def create_rate_catalog(
        self,
        *,
        catalog_id: str | None,
        name: str,
        city: str = "Kolhapur",
        state: str = "Maharashtra",
        country: str = "India",
        is_demonstration: bool = False,
    ) -> dict[str, Any]:
        cid = catalog_id or f"cat-{str(uuid4())[:8]}"
        if self.session.get(RateCatalogORM, cid) is not None:
            raise BuildMindError(
                "DUPLICATE_CATALOG",
                f"Rate catalog '{cid}' already exists.",
                status_code=409,
            )
        row = RateCatalogORM(
            catalog_id=cid,
            name=name,
            region_city=city,
            region_state=state,
            region_country=country,
            currency="INR",
            active_version=1,
            is_demonstration=is_demonstration,
        )
        self.session.add(row)
        self.session.flush()
        return {
            "catalogId": row.catalog_id,
            "name": row.name,
            "city": row.region_city,
            "state": row.region_state,
            "country": row.region_country,
            "currency": row.currency,
            "activeVersion": row.active_version,
            "isDemonstration": row.is_demonstration,
            "createdAt": row.created_at.isoformat(),
        }

    def list_rates(
        self,
        *,
        catalog_id: str | None = None,
        work_category: str | None = None,
        city: str | None = None,
        include_inactive: bool = False,
    ) -> list[ConstructionRateRecord]:
        self.ensure_seeded_defaults()
        stmt = select(ConstructionRateORM)
        if catalog_id:
            stmt = stmt.where(ConstructionRateORM.catalog_id == catalog_id)
        if work_category:
            stmt = stmt.where(ConstructionRateORM.work_category == work_category)
        if city:
            stmt = stmt.where(ConstructionRateORM.city == city)
        if not include_inactive:
            stmt = stmt.where(ConstructionRateORM.active.is_(True))
        stmt = stmt.order_by(
            ConstructionRateORM.item_code, ConstructionRateORM.rate_version.desc()
        )
        rows = list(self.session.scalars(stmt))
        return [ConstructionRateRecord.model_validate(r.record_json) for r in rows]

    def create_or_version_rate(self, payload: dict[str, Any]) -> ConstructionRateRecord:
        self.ensure_seeded_defaults()
        catalog_id = str(payload.get("catalogId") or "cat-kolhapur-demo")
        cat = self.session.get(RateCatalogORM, catalog_id)
        if cat is None:
            raise BuildMindError(
                "CATALOG_NOT_FOUND",
                f"Catalog '{catalog_id}' not found.",
                status_code=404,
            )

        item_code = str(payload["itemCode"]).strip()
        existing_rows = list(
            self.session.scalars(
                select(ConstructionRateORM)
                .where(
                    ConstructionRateORM.catalog_id == catalog_id,
                    ConstructionRateORM.item_code == item_code,
                )
                .order_by(ConstructionRateORM.rate_version.desc())
            )
        )

        next_ver = 1
        supersedes_id: str | None = None
        if existing_rows:
            latest = existing_rows[0]
            next_ver = latest.rate_version + 1
            supersedes_id = latest.rate_id
            for prev in existing_rows:
                if prev.active:
                    prev.active = False
                    rec = dict(prev.record_json)
                    rec["active"] = False
                    prev.record_json = rec

        amt_dec = to_decimal(payload["rateAmountInr"])
        if amt_dec <= 0:
            raise BuildMindError(
                "INVALID_RATE", "Rate amount must be positive.", status_code=422
            )

        record = ConstructionRateRecord(
            rateId=f"rate-{item_code.lower()}-v{next_ver}-{str(uuid4())[:6]}",
            catalogId=catalog_id,
            catalogVersion=cat.active_version + (1 if existing_rows else 0),
            rateVersion=next_ver,
            supersedesRateId=supersedes_id,
            itemCode=item_code,
            description=str(payload["description"]),
            workCategory=str(payload["workCategory"]),
            materialCategory=str(payload.get("materialCategory") or "other"),
            unit=str(payload["unit"]),
            rateAmountInr=fmt_inr(amt_dec),
            ratePaise=to_paise(amt_dec),
            city=str(payload.get("city") or cat.region_city),
            state=str(payload.get("state") or cat.region_state),
            country=str(payload.get("country") or cat.region_country),
            rateKind=payload.get("rateKind") or "user_defined",
            sourceType=payload.get("sourceType") or "user_entered",
            sourceName=str(payload.get("sourceName") or "User-Entered Rate"),
            sourceUrl=payload.get("sourceUrl"),
            publicationDate=payload.get("publicationDate"),
            effectiveDate=payload.get("effectiveDate"),
            retrievalDate=payload.get("retrievalDate"),
            verificationStatus=payload.get("verificationStatus") or "user_verified",
            includesMaterial=bool(payload.get("includesMaterial", True)),
            includesLabour=bool(payload.get("includesLabour", True)),
            includesEquipment=bool(payload.get("includesEquipment", False)),
            includesTransport=bool(payload.get("includesTransport", False)),
            includesTax=bool(payload.get("includesTax", False)),
            includesOverhead=bool(payload.get("includesOverhead", False)),
            applicableAssumptions=list(payload.get("applicableAssumptions") or []),
            active=True,
        )
        if existing_rows:
            cat.active_version += 1
        self.session.add(self._rate_to_orm(record))
        self.session.flush()
        return record

    def get_measurement_config(self, project_id: UUID) -> MeasurementConfig:
        row = self.session.scalar(
            select(MeasurementConfigurationORM).where(
                MeasurementConfigurationORM.project_id == project_id
            )
        )
        if row is None:
            return MeasurementConfig()
        return MeasurementConfig.model_validate(row.config_json)

    def save_measurement_config(
        self, project_id: UUID, cfg: MeasurementConfig
    ) -> MeasurementConfig:
        row = self.session.scalar(
            select(MeasurementConfigurationORM).where(
                MeasurementConfigurationORM.project_id == project_id
            )
        )
        if row is None:
            row = MeasurementConfigurationORM(
                project_id=project_id,
                config_version=cfg.configVersion,
                config_json=cfg.model_dump(mode="json"),
            )
            self.session.add(row)
        else:
            row.config_version = cfg.configVersion
            row.config_json = cfg.model_dump(mode="json")
        self.session.flush()
        return cfg

    def get_cached_quantity_run(
        self, project_id: UUID, revision: int, config_version: str
    ) -> QuantityAndBOQResponse | None:
        row = self.session.scalar(
            select(QuantityRunORM)
            .where(
                QuantityRunORM.project_id == project_id,
                QuantityRunORM.project_revision == revision,
                QuantityRunORM.measurement_config_version == config_version,
            )
            .order_by(QuantityRunORM.created_at.desc())
        )
        if row is None:
            return None
        return QuantityAndBOQResponse.model_validate(row.result_json)

    def save_quantity_run(
        self, project_id: UUID, res: QuantityAndBOQResponse
    ) -> QuantityRunORM:
        row = QuantityRunORM(
            run_id=res.runId,
            project_id=project_id,
            project_revision=res.projectRevision,
            geometry_engine_version=res.geometryEngineVersion,
            quantity_engine_version=res.quantityEngineVersion,
            measurement_config_version=res.measurementConfigVersion,
            summary_json=res.summary.model_dump(mode="json"),
            result_json=res.model_dump(mode="json"),
        )
        self.session.add(row)
        self.session.flush()
        return row

    def list_estimates(self, project_id: UUID) -> list[dict[str, Any]]:
        rows = list(
            self.session.scalars(
                select(EstimateVersionORM)
                .where(EstimateVersionORM.project_id == project_id)
                .order_by(EstimateVersionORM.estimate_version.desc())
            )
        )
        return [
            {
                "estimateId": r.estimate_id,
                "projectId": str(r.project_id),
                "projectRevision": r.project_revision,
                "estimateVersion": r.estimate_version,
                "quantityRunId": r.quantity_run_id,
                "rateCatalogId": r.rate_catalog_id,
                "rateCatalogVersion": r.rate_catalog_version,
                "scenario": r.scenario,
                "completenessStatus": r.completeness_status,
                "grandTotalInr": fmt_inr(to_decimal(r.grand_total_inr)),
                "grandTotalPaise": r.grand_total_paise,
                "notes": r.notes,
                "createdBy": r.created_by,
                "createdAt": r.created_at.isoformat(),
                "result": r.result_json,
            }
            for r in rows
        ]

    def get_estimate(self, project_id: UUID, estimate_id: str) -> CostEstimateResult:
        row = self.session.scalar(
            select(EstimateVersionORM).where(
                EstimateVersionORM.project_id == project_id,
                EstimateVersionORM.estimate_id == estimate_id,
            )
        )
        if row is None:
            raise BuildMindError(
                "ESTIMATE_NOT_FOUND",
                f"Estimate '{estimate_id}' not found.",
                status_code=404,
            )
        return CostEstimateResult.model_validate(row.result_json)

    def next_estimate_version(self, project_id: UUID) -> int:
        max_ver = self.session.scalar(
            select(func.max(EstimateVersionORM.estimate_version)).where(
                EstimateVersionORM.project_id == project_id
            )
        )
        return int(max_ver or 0) + 1

    def save_estimate(
        self,
        *,
        project_id: UUID,
        estimate: CostEstimateResult,
        notes: str,
        actor_id: str,
    ) -> EstimateVersionORM:
        row = EstimateVersionORM(
            estimate_id=estimate.estimateId,
            project_id=project_id,
            project_revision=estimate.projectRevision,
            estimate_version=estimate.estimateVersion,
            quantity_run_id=estimate.quantityRunId,
            rate_catalog_id=estimate.rateCatalogId,
            rate_catalog_version=estimate.rateCatalogVersion,
            scenario=estimate.scenario,
            completeness_status=estimate.completeness.status,
            grand_total_inr=to_decimal(estimate.grandTotalInr),
            grand_total_paise=estimate.grandTotalPaise,
            result_json=estimate.model_dump(mode="json"),
            notes=notes,
            created_by=actor_id,
        )
        self.session.add(row)
        self.session.flush()
        return row

    def save_export_job(
        self,
        *,
        project_id: UUID,
        project_revision: int,
        estimate_id: str | None,
        export_format: str,
        file_name: str,
        mime_type: str,
        data: bytes,
        generation_ms: int,
        metadata: dict[str, Any],
        actor_id: str,
    ) -> ExportJobORM:
        job = ExportJobORM(
            export_id=str(uuid4()),
            project_id=project_id,
            project_revision=project_revision,
            estimate_id=estimate_id,
            export_format=export_format,
            status="completed",
            file_name=file_name,
            mime_type=mime_type,
            byte_size=len(data),
            generation_ms=generation_ms,
            artifact_bytes=data,
            metadata_json=metadata,
            created_by=actor_id,
        )
        self.session.add(job)
        self.session.flush()
        return job

    def list_export_jobs(self, project_id: UUID) -> list[dict[str, Any]]:
        rows = list(
            self.session.scalars(
                select(ExportJobORM)
                .where(ExportJobORM.project_id == project_id)
                .order_by(ExportJobORM.created_at.desc())
            )
        )
        return [self._export_summary(r) for r in rows]

    def get_export_job(self, project_id: UUID, export_id: str) -> ExportJobORM:
        row = self.session.scalar(
            select(ExportJobORM).where(
                ExportJobORM.project_id == project_id,
                ExportJobORM.export_id == export_id,
            )
        )
        if row is None:
            raise BuildMindError(
                "EXPORT_NOT_FOUND", f"Export '{export_id}' not found.", status_code=404
            )
        return row

    @staticmethod
    def _export_summary(r: ExportJobORM) -> dict[str, Any]:
        return {
            "exportId": r.export_id,
            "projectId": str(r.project_id),
            "projectRevision": r.project_revision,
            "estimateId": r.estimate_id,
            "exportFormat": r.export_format,
            "status": r.status,
            "fileName": r.file_name,
            "mimeType": r.mime_type,
            "byteSize": r.byte_size,
            "generationMs": r.generation_ms,
            "metadata": r.metadata_json,
            "errorMessage": r.error_message,
            "createdAt": r.created_at.isoformat(),
        }
