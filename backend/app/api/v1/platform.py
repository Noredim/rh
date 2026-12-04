from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import select

from app.core.database import system_session
from app.persistence.models.saas import Plan, Tenant
from app.security.dependencies import AuthenticatedUser, require_platform_admin
from app.services.tenant_service import ProvisionTenantInput, provision_tenant

router = APIRouter(prefix="/platform", tags=["platform-admin"])


class CreateTenantRequest(BaseModel):
    slug: str
    legal_name: str
    trade_name: str
    cnpj: str
    timezone: str = "America/Cuiaba"
    responsible_name: str
    responsible_email: EmailStr
    admin_password: str | None = None
    plan_code: str = "enterprise"


class UpdateTenantStatusRequest(BaseModel):
    status: str


@router.get("/tenants")
def list_tenants(_admin: AuthenticatedUser = Depends(require_platform_admin)) -> list[dict[str, object]]:
    with system_session(bypass_rls=True) as session:
        tenants = session.execute(select(Tenant).order_by(Tenant.created_at.desc())).scalars().all()
        return [
            {
                "id": str(t.id),
                "slug": t.slug,
                "legal_name": t.legal_name,
                "trade_name": t.trade_name,
                "cnpj": t.cnpj,
                "timezone": t.timezone,
                "status": t.status,
                "responsible_email": t.responsible_email,
                "created_at": t.created_at.isoformat(),
            }
            for t in tenants
        ]


@router.post("/tenants", status_code=status.HTTP_201_CREATED)
def create_tenant(
    body: CreateTenantRequest,
    admin: AuthenticatedUser = Depends(require_platform_admin),
) -> dict[str, object]:
    tenant = provision_tenant(
        ProvisionTenantInput(
            slug=body.slug,
            legal_name=body.legal_name,
            trade_name=body.trade_name,
            cnpj=body.cnpj,
            timezone=body.timezone,
            responsible_name=body.responsible_name,
            responsible_email=str(body.responsible_email),
            admin_password=body.admin_password,
            plan_code=body.plan_code,
        ),
        actor_user_id=admin.id,
    )
    return {
        "id": str(tenant.id),
        "slug": tenant.slug,
        "trade_name": tenant.trade_name,
        "status": tenant.status,
    }


@router.patch("/tenants/{tenant_id}/status")
def update_tenant_status(
    tenant_id: UUID,
    body: UpdateTenantStatusRequest,
    _admin: AuthenticatedUser = Depends(require_platform_admin),
) -> dict[str, str]:
    if body.status not in ("trial", "active", "suspended", "closed"):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Status inválido.")
    with system_session(bypass_rls=True) as session:
        tenant = session.get(Tenant, tenant_id)
        if not tenant:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant não encontrado.")
        tenant.status = body.status
        return {"id": str(tenant.id), "status": tenant.status}


@router.get("/plans")
def list_plans(_admin: AuthenticatedUser = Depends(require_platform_admin)) -> list[dict[str, object]]:
    with system_session(bypass_rls=True) as session:
        plans = session.execute(select(Plan)).scalars().all()
        return [
            {
                "id": str(p.id),
                "code": p.code,
                "name": p.name,
                "max_users": p.max_users,
                "max_units": p.max_units,
                "max_models": p.max_models,
                "max_simulations_per_day": p.max_simulations_per_day,
                "modules": p.modules,
            }
            for p in plans
        ]
