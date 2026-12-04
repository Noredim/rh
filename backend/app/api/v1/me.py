from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select

from app.core.database import system_session, tenant_session
from app.persistence.models.saas import Membership, MembershipRole, Role, RolePermission, Tenant
from app.security.dependencies import AuthenticatedUser, get_current_user
from app.security.jwt import create_access_token
from app.services.audit_service import record_audit_event

router = APIRouter(prefix="/me", tags=["me"])


class SwitchTenantRequest(BaseModel):
    tenant_id: UUID


@router.get("/tenants")
def list_my_tenants(user: AuthenticatedUser = Depends(get_current_user)) -> list[dict[str, str]]:
    with system_session(bypass_rls=True) as session:
        tenants = session.execute(
            select(Tenant)
            .join(Membership, Membership.tenant_id == Tenant.id)
            .where(Membership.user_id == user.id, Membership.status == "active")
            .order_by(Tenant.trade_name)
        ).scalars().all()
        return [
            {
                "id": str(t.id),
                "slug": t.slug,
                "legal_name": t.legal_name,
                "trade_name": t.trade_name,
                "status": t.status,
                "timezone": t.timezone,
            }
            for t in tenants
        ]


@router.post("/tenant-context")
def switch_tenant_context(
    body: SwitchTenantRequest,
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict[str, object]:
    with system_session(bypass_rls=True) as session:
        tenant = session.get(Tenant, body.tenant_id)
        if not tenant:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Empresa não encontrada.")
        if tenant.status in ("suspended", "closed"):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"Empresa indisponível ({tenant.status}).")
        membership = session.execute(
            select(Membership).where(
                Membership.tenant_id == tenant.id,
                Membership.user_id == user.id,
                Membership.status == "active",
            )
        ).scalar_one_or_none()
        if not membership:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Você não possui vínculo ativo com esta empresa.")

    with tenant_session(tenant.id) as tsession:
        role_codes = tsession.execute(
            select(Role.code)
            .join(MembershipRole, MembershipRole.role_id == Role.id)
            .where(MembershipRole.membership_id == membership.id)
        ).scalars().all()
        perms = tsession.execute(
            select(RolePermission.permission_code)
            .join(MembershipRole, MembershipRole.role_id == RolePermission.role_id)
            .where(MembershipRole.membership_id == membership.id)
        ).scalars().all()
        record_audit_event(
            tsession,
            tenant_id=tenant.id,
            actor_user_id=user.id,
            action="tenant.context_switched",
            resource_type="tenant",
            resource_id=str(tenant.id),
        )

    token = create_access_token(
        user_id=user.id,
        email=user.email,
        is_platform_admin=user.is_platform_admin,
        active_tenant_id=tenant.id,
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "active_tenant": {
            "id": str(tenant.id),
            "slug": tenant.slug,
            "trade_name": tenant.trade_name,
            "status": tenant.status,
        },
        "roles": sorted(set(role_codes)),
        "permissions": sorted(set(perms)),
    }
