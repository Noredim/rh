from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import select

from app.core.database import system_session, tenant_session
from app.persistence.models.saas import (
    AuditEvent,
    Company,
    Membership,
    MembershipRole,
    Role,
    TenantSettings,
    Unit,
    User,
)
from app.security.dependencies import TenantContext, get_tenant_context, require_permission
from app.security.passwords import hash_password
from app.services.audit_service import record_audit_event

router = APIRouter(prefix="/tenant", tags=["tenant-admin"])


class UpdateSettingsRequest(BaseModel):
    default_timezone: str | None = None
    default_legal_profile_code: str | None = None
    week_start_day: int | None = None
    allow_overtime_default: bool | None = None
    onboarding_completed: bool | None = None


class CreateTenantUserRequest(BaseModel):
    email: EmailStr
    full_name: str
    password: str
    role_code: str


class UpdateUserRoleRequest(BaseModel):
    role_code: str


class UpdateUserStatusRequest(BaseModel):
    status: str


@router.get("/settings")
def get_settings(ctx: TenantContext = Depends(get_tenant_context)) -> dict[str, object]:
    with tenant_session(ctx.tenant_id) as session:
        st = session.execute(select(TenantSettings)).scalar_one()
        return {
            "tenant_id": str(ctx.tenant_id),
            "default_timezone": st.default_timezone,
            "default_legal_profile_code": st.default_legal_profile_code,
            "week_start_day": st.week_start_day,
            "allow_overtime_default": st.allow_overtime_default,
            "onboarding_completed": st.onboarding_completed,
        }


@router.put("/settings")
def update_settings(
    body: UpdateSettingsRequest,
    ctx: TenantContext = Depends(require_permission("tenant:manage_settings")),
) -> dict[str, object]:
    with tenant_session(ctx.tenant_id) as session:
        st = session.execute(select(TenantSettings)).scalar_one()
        if body.default_timezone is not None:
            st.default_timezone = body.default_timezone
        if body.default_legal_profile_code is not None:
            st.default_legal_profile_code = body.default_legal_profile_code
        if body.week_start_day is not None:
            st.week_start_day = body.week_start_day
        if body.allow_overtime_default is not None:
            st.allow_overtime_default = body.allow_overtime_default
        if body.onboarding_completed is not None:
            st.onboarding_completed = body.onboarding_completed
        record_audit_event(
            session,
            tenant_id=ctx.tenant_id,
            actor_user_id=ctx.user.id,
            action="tenant.settings_updated",
            resource_type="tenant_settings",
            resource_id=str(st.id),
        )
        return {
            "default_timezone": st.default_timezone,
            "default_legal_profile_code": st.default_legal_profile_code,
            "week_start_day": st.week_start_day,
            "allow_overtime_default": st.allow_overtime_default,
            "onboarding_completed": st.onboarding_completed,
        }


@router.get("/roles")
def list_roles(ctx: TenantContext = Depends(require_permission("tenant:manage_users"))) -> list[dict[str, object]]:
    with tenant_session(ctx.tenant_id) as session:
        roles = session.execute(select(Role).order_by(Role.code)).scalars().all()
        return [{"id": str(r.id), "code": r.code, "name": r.name, "description": r.description} for r in roles]


@router.get("/users")
def list_tenant_users(ctx: TenantContext = Depends(require_permission("tenant:manage_users"))) -> list[dict[str, object]]:
    with system_session(bypass_rls=True) as session:
        rows = session.execute(
            select(Membership, User)
            .join(User, User.id == Membership.user_id)
            .where(Membership.tenant_id == ctx.tenant_id)
        ).all()
    with tenant_session(ctx.tenant_id) as tsession:
        mroles = tsession.execute(select(MembershipRole, Role).join(Role, Role.id == MembershipRole.role_id)).all()
        role_map: dict[UUID, list[str]] = {}
        for mr, r in mroles:
            role_map.setdefault(mr.membership_id, []).append(r.code)
    return [
        {
            "membership_id": str(m.id),
            "user_id": str(u.id),
            "email": u.email,
            "full_name": u.full_name,
            "status": m.status,
            "roles": role_map.get(m.id, []),
        }
        for m, u in rows
    ]


@router.post("/users", status_code=status.HTTP_201_CREATED)
def add_tenant_user(
    body: CreateTenantUserRequest,
    ctx: TenantContext = Depends(require_permission("tenant:manage_users")),
) -> dict[str, object]:
    with tenant_session(ctx.tenant_id) as tsession:
        role = tsession.execute(select(Role).where(Role.code == body.role_code)).scalar_one_or_none()
        if not role:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Papel não encontrado neste tenant.")
        role_id = role.id

    with system_session(bypass_rls=True) as session:
        user = session.execute(select(User).where(User.email == str(body.email).lower())).scalar_one_or_none()
        if not user:
            user = User(
                email=str(body.email).lower(),
                full_name=body.full_name,
                password_hash=hash_password(body.password),
                is_platform_admin=False,
                is_active=True,
            )
            session.add(user)
            session.flush()
        existing_mem = session.execute(
            select(Membership).where(Membership.tenant_id == ctx.tenant_id, Membership.user_id == user.id)
        ).scalar_one_or_none()
        if existing_mem:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Usuário já vinculado a esta empresa.")
        mem = Membership(tenant_id=ctx.tenant_id, user_id=user.id, status="active")
        session.add(mem)
        session.flush()
        mem_id = mem.id
        user_id = user.id

    with tenant_session(ctx.tenant_id) as tsession:
        tsession.add(MembershipRole(tenant_id=ctx.tenant_id, membership_id=mem_id, role_id=role_id))
        record_audit_event(
            tsession,
            tenant_id=ctx.tenant_id,
            actor_user_id=ctx.user.id,
            action="tenant.user_added",
            resource_type="membership",
            resource_id=str(mem_id),
            details={"email": str(body.email), "role_code": body.role_code},
        )
    return {"membership_id": str(mem_id), "user_id": str(user_id), "role_code": body.role_code}


@router.patch("/users/{membership_id}/role")
def update_tenant_user_role(
    membership_id: UUID,
    body: UpdateUserRoleRequest,
    ctx: TenantContext = Depends(require_permission("tenant:manage_users")),
) -> dict[str, object]:
    with system_session(bypass_rls=True) as session:
        mem = session.execute(
            select(Membership).where(Membership.id == membership_id, Membership.tenant_id == ctx.tenant_id)
        ).scalar_one_or_none()
        if not mem:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vínculo não encontrado nesta empresa.")

    with tenant_session(ctx.tenant_id) as tsession:
        role = tsession.execute(select(Role).where(Role.code == body.role_code)).scalar_one_or_none()
        if not role:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Papel não encontrado neste tenant.")
        existing = tsession.execute(
            select(MembershipRole).where(MembershipRole.membership_id == membership_id)
        ).scalars().all()
        for mr in existing:
            tsession.delete(mr)
        tsession.flush()
        tsession.add(MembershipRole(tenant_id=ctx.tenant_id, membership_id=membership_id, role_id=role.id))
        record_audit_event(
            tsession,
            tenant_id=ctx.tenant_id,
            actor_user_id=ctx.user.id,
            action="tenant.user_role_updated",
            resource_type="membership",
            resource_id=str(membership_id),
            details={"role_code": body.role_code},
        )
    return {"membership_id": str(membership_id), "role_code": body.role_code}


@router.patch("/users/{membership_id}/status")
def update_tenant_user_status(
    membership_id: UUID,
    body: UpdateUserStatusRequest,
    ctx: TenantContext = Depends(require_permission("tenant:manage_users")),
) -> dict[str, object]:
    if body.status not in ("active", "inactive"):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Status inválido.")
    with system_session(bypass_rls=True) as session:
        mem = session.execute(
            select(Membership).where(Membership.id == membership_id, Membership.tenant_id == ctx.tenant_id)
        ).scalar_one_or_none()
        if not mem:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vínculo não encontrado nesta empresa.")
        mem.status = body.status
    return {"membership_id": str(membership_id), "status": body.status}


@router.get("/companies")
def list_companies(ctx: TenantContext = Depends(get_tenant_context)) -> list[dict[str, object]]:
    with tenant_session(ctx.tenant_id) as session:
        companies = session.execute(select(Company)).scalars().all()
        units = session.execute(select(Unit)).scalars().all()
        return [
            {
                "id": str(c.id),
                "legal_name": c.legal_name,
                "trade_name": c.trade_name,
                "cnpj": c.cnpj,
                "timezone": c.timezone,
                "units": [{"id": str(u.id), "code": u.code, "name": u.name} for u in units if u.company_id == c.id],
            }
            for c in companies
        ]


@router.get("/audit")
def list_audit_events(ctx: TenantContext = Depends(require_permission("audit:read"))) -> list[dict[str, object]]:
    with tenant_session(ctx.tenant_id) as session:
        events = session.execute(select(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(100)).scalars().all()
        return [
            {
                "id": str(e.id),
                "action": e.action,
                "resource_type": e.resource_type,
                "resource_id": e.resource_id,
                "decision": e.decision,
                "details": e.details,
                "created_at": e.created_at.isoformat(),
            }
            for e in events
        ]
