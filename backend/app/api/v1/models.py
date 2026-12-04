from datetime import date, timedelta
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.core.database import system_session, tenant_session
from app.persistence.models.legal import PublicTemplate
from app.persistence.models.schedule import ModelVersion, ScheduleModel
from app.security.dependencies import TenantContext, require_permission
from app.services.audit_service import record_audit_event
from app.services.simulation_service import (
    CycleDaySchema,
    InlineModelSchema,
    PeriodSchema,
    SimulationRequest,
    execute_simulation,
)

router = APIRouter(prefix="/models", tags=["models"])


class CreateModelRequest(BaseModel):
    name: str
    description: str = ""
    regime: str = "5x2"
    legal_profile_code: str = "CLT_URBAN_GENERAL"
    timezone: str = "America/Cuiaba"
    cycle_type: str = "weekly"
    anchor_date: date
    contractual_weekly_minutes: int | None = None
    allow_overtime: bool = False
    has_collective_agreement: bool = False
    sunday_policy: str = "general"
    cycle_days: list[CycleDaySchema] = Field(min_length=1)


class CreateVersionRequest(BaseModel):
    cycle_type: str = "weekly"
    anchor_date: date
    contractual_weekly_minutes: int | None = None
    allow_overtime: bool = False
    has_collective_agreement: bool = False
    sunday_policy: str = "general"
    cycle_days: list[CycleDaySchema] = Field(min_length=1)


class CopyTemplateRequest(BaseModel):
    template_code: str
    name: str
    anchor_date: date = date(2027, 1, 4)


@router.get("")
def list_models(ctx: TenantContext = Depends(require_permission("models:read"))) -> list[dict[str, Any]]:
    with tenant_session(ctx.tenant_id) as session:
        models = session.execute(select(ScheduleModel).order_by(ScheduleModel.updated_at.desc())).scalars().all()
        versions = session.execute(select(ModelVersion).order_by(ModelVersion.version_number.desc())).scalars().all()
        ver_by_model: dict[UUID, list[ModelVersion]] = {}
        for v in versions:
            ver_by_model.setdefault(v.model_id, []).append(v)

        return [
            {
                "id": str(m.id),
                "name": m.name,
                "description": m.description,
                "regime": m.regime,
                "legal_profile_code": m.legal_profile_code,
                "timezone": m.timezone,
                "status": m.status,
                "latest_version": (
                    {
                        "id": str(ver_by_model[m.id][0].id),
                        "version_number": ver_by_model[m.id][0].version_number,
                        "status": ver_by_model[m.id][0].status,
                        "cycle_type": ver_by_model[m.id][0].cycle_type,
                        "cycle_length_days": ver_by_model[m.id][0].cycle_length_days,
                        "anchor_date": ver_by_model[m.id][0].anchor_date.isoformat(),
                    }
                    if m.id in ver_by_model
                    else None
                ),
            }
            for m in models
        ]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_model(
    body: CreateModelRequest,
    ctx: TenantContext = Depends(require_permission("models:write")),
) -> dict[str, Any]:
    with tenant_session(ctx.tenant_id) as session:
        existing = session.execute(select(ScheduleModel).where(ScheduleModel.name == body.name)).scalar_one_or_none()
        if existing:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Já existe um modelo com este nome na empresa.")

        model = ScheduleModel(
            tenant_id=ctx.tenant_id,
            name=body.name,
            description=body.description,
            regime=body.regime,
            legal_profile_code=body.legal_profile_code,
            timezone=body.timezone,
            created_by=ctx.user.id,
        )
        session.add(model)
        session.flush()

        ver = ModelVersion(
            tenant_id=ctx.tenant_id,
            model_id=model.id,
            version_number=1,
            cycle_type=body.cycle_type,
            cycle_length_days=len(body.cycle_days),
            anchor_date=body.anchor_date,
            contractual_weekly_minutes=body.contractual_weekly_minutes,
            allow_overtime=body.allow_overtime,
            has_collective_agreement=body.has_collective_agreement,
            sunday_policy=body.sunday_policy,
            status="draft",
            cycle_days_json=[cd.model_dump() for cd in body.cycle_days],
            created_by=ctx.user.id,
        )
        session.add(ver)
        session.flush()

        record_audit_event(
            session,
            tenant_id=ctx.tenant_id,
            actor_user_id=ctx.user.id,
            action="model.created",
            resource_type="schedule_model",
            resource_id=str(model.id),
            details={"name": model.name, "version": 1},
        )
        return {"id": str(model.id), "version_id": str(ver.id), "version_number": 1, "name": model.name}


@router.get("/{model_id}")
def get_model(
    model_id: UUID,
    ctx: TenantContext = Depends(require_permission("models:read")),
) -> dict[str, Any]:
    with tenant_session(ctx.tenant_id) as session:
        model = session.get(ScheduleModel, model_id)
        if not model:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Modelo não encontrado.")
        versions = session.execute(
            select(ModelVersion)
            .where(ModelVersion.model_id == model.id)
            .order_by(ModelVersion.version_number.desc())
        ).scalars().all()
        return {
            "id": str(model.id),
            "name": model.name,
            "description": model.description,
            "regime": model.regime,
            "legal_profile_code": model.legal_profile_code,
            "timezone": model.timezone,
            "status": model.status,
            "versions": [
                {
                    "id": str(v.id),
                    "version_number": v.version_number,
                    "cycle_type": v.cycle_type,
                    "cycle_length_days": v.cycle_length_days,
                    "anchor_date": v.anchor_date.isoformat(),
                    "contractual_weekly_minutes": v.contractual_weekly_minutes,
                    "allow_overtime": v.allow_overtime,
                    "has_collective_agreement": v.has_collective_agreement,
                    "sunday_policy": v.sunday_policy,
                    "status": v.status,
                    "cycle_days": v.cycle_days_json,
                    "created_at": v.created_at.isoformat(),
                }
                for v in versions
            ],
        }


@router.post("/{model_id}/versions", status_code=status.HTTP_201_CREATED)
def create_model_version(
    model_id: UUID,
    body: CreateVersionRequest,
    ctx: TenantContext = Depends(require_permission("models:write")),
) -> dict[str, Any]:
    with tenant_session(ctx.tenant_id) as session:
        model = session.get(ScheduleModel, model_id)
        if not model:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Modelo não encontrado.")
        latest = session.execute(
            select(ModelVersion)
            .where(ModelVersion.model_id == model.id)
            .order_by(ModelVersion.version_number.desc())
        ).scalars().first()
        next_num = (latest.version_number + 1) if latest else 1
        ver = ModelVersion(
            tenant_id=ctx.tenant_id,
            model_id=model.id,
            version_number=next_num,
            cycle_type=body.cycle_type,
            cycle_length_days=len(body.cycle_days),
            anchor_date=body.anchor_date,
            contractual_weekly_minutes=body.contractual_weekly_minutes,
            allow_overtime=body.allow_overtime,
            has_collective_agreement=body.has_collective_agreement,
            sunday_policy=body.sunday_policy,
            status="draft",
            cycle_days_json=[cd.model_dump() for cd in body.cycle_days],
            created_by=ctx.user.id,
        )
        session.add(ver)
        session.flush()
        record_audit_event(
            session,
            tenant_id=ctx.tenant_id,
            actor_user_id=ctx.user.id,
            action="model.version_created",
            resource_type="model_version",
            resource_id=str(ver.id),
            details={"model_id": str(model.id), "version_number": next_num},
        )
        return {"id": str(ver.id), "version_number": next_num, "status": ver.status}


@router.post("/{model_id}/versions/{version_id}/homologate")
def homologate_model_version(
    model_id: UUID,
    version_id: UUID,
    ctx: TenantContext = Depends(require_permission("models:homologate")),
) -> dict[str, Any]:
    with tenant_session(ctx.tenant_id) as session:
        model = session.get(ScheduleModel, model_id)
        ver = session.get(ModelVersion, version_id)
        if not model or not ver or ver.model_id != model.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Versão do modelo não encontrada.")

        sim_req = SimulationRequest(
            model=InlineModelSchema(
                name=model.name,
                cycle_type=ver.cycle_type,
                anchor_date=ver.anchor_date,
                timezone=model.timezone,
                legal_profile_code=model.legal_profile_code,
                contractual_weekly_minutes=ver.contractual_weekly_minutes,
                allow_overtime=ver.allow_overtime,
                has_collective_agreement=ver.has_collective_agreement,
                sunday_policy=ver.sunday_policy,
                cycle_days=[CycleDaySchema(**cd) for cd in ver.cycle_days_json],
            ),
            period=PeriodSchema(start=ver.anchor_date, end=ver.anchor_date + timedelta(days=364)),
        )
        report = execute_simulation(sim_req)
        if report["status"] in ("INVÁLIDO", "INCONCLUSIVO"):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Não é possível homologar versão com status '{report['status']}'. Corrija as pendências antes de homologar.",
            )

        ver.status = "homologated"
        record_audit_event(
            session,
            tenant_id=ctx.tenant_id,
            actor_user_id=ctx.user.id,
            action="model.homologated",
            resource_type="model_version",
            resource_id=str(ver.id),
            details={"validation_status": report["status"]},
        )
        return {"id": str(ver.id), "status": ver.status, "validation_status": report["status"]}


@router.post("/from-template", status_code=status.HTTP_201_CREATED)
def copy_public_template(
    body: CopyTemplateRequest,
    ctx: TenantContext = Depends(require_permission("models:write")),
) -> dict[str, Any]:
    """Copy a read-only global PublicTemplate into an independent private tenant model (MTCT12)."""
    with system_session(bypass_rls=True) as session:
        tpl = session.execute(
            select(PublicTemplate).where(PublicTemplate.code == body.template_code, PublicTemplate.is_active.is_(True))
        ).scalar_one_or_none()
        if not tpl:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template público não encontrado.")

    with tenant_session(ctx.tenant_id) as tsession:
        if tsession.execute(select(ScheduleModel).where(ScheduleModel.name == body.name)).scalar_one_or_none():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Já existe um modelo com este nome na empresa.")
        model = ScheduleModel(
            tenant_id=ctx.tenant_id,
            name=body.name,
            description=tpl.description,
            regime=tpl.code,
            legal_profile_code=tpl.legal_profile_code,
            timezone="America/Cuiaba",
            created_by=ctx.user.id,
        )
        tsession.add(model)
        tsession.flush()
        ver = ModelVersion(
            tenant_id=ctx.tenant_id,
            model_id=model.id,
            version_number=1,
            cycle_type=tpl.cycle_type,
            cycle_length_days=len(tpl.cycle_days_json),
            anchor_date=body.anchor_date,
            status="draft",
            cycle_days_json=tpl.cycle_days_json,
            created_by=ctx.user.id,
        )
        tsession.add(ver)
        tsession.flush()
        return {"id": str(model.id), "version_id": str(ver.id), "name": model.name}
