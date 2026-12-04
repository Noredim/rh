from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import select

from app.core.database import system_session, tenant_session
from app.persistence.models.saas import Membership, MembershipRole, Role, RolePermission, Tenant, User
from app.security.dependencies import AuthenticatedUser, get_current_user
from app.security.jwt import create_access_token
from app.security.passwords import verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    tenant_slug: str | None = None


class TenantSummary(BaseModel):
    id: str
    slug: str
    trade_name: str
    status: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    email: str
    full_name: str
    is_platform_admin: bool
    active_tenant: TenantSummary | None
    available_tenants: list[TenantSummary]
    roles: list[str] = []
    permissions: list[str] = []


@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest) -> LoginResponse:
    with system_session(bypass_rls=True) as session:
        user = session.execute(select(User).where(User.email == body.email.lower())).scalar_one_or_none()
        if not user or not user.is_active or not verify_password(body.password, user.password_hash):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Credenciais inválidas.")

        rows = session.execute(
            select(Tenant)
            .join(Membership, Membership.tenant_id == Tenant.id)
            .where(Membership.user_id == user.id, Membership.status == "active")
            .order_by(Tenant.trade_name)
        ).scalars().all()

        available = [
            TenantSummary(id=str(t.id), slug=t.slug, trade_name=t.trade_name, status=t.status)
            for t in rows
        ]

        active_tenant: TenantSummary | None = None
        if body.tenant_slug:
            matched = next((t for t in available if t.slug == body.tenant_slug), None)
            if not matched:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Sem vínculo ativo com a empresa informada.")
            if matched.status in ("suspended", "closed"):
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Empresa suspensa ou encerrada.")
            active_tenant = matched
        elif len(available) == 1 and available[0].status in ("active", "trial"):
            active_tenant = available[0]

        from uuid import UUID

        active_tid = UUID(active_tenant.id) if active_tenant else None
        roles_list: list[str] = []
        perms_list: list[str] = []
        if active_tid is not None:
            mem = session.execute(
                select(Membership).where(
                    Membership.tenant_id == active_tid,
                    Membership.user_id == user.id,
                    Membership.status == "active",
                )
            ).scalar_one_or_none()
            if mem:
                with tenant_session(active_tid) as tsession:
                    roles_list = sorted(
                        set(
                            tsession.execute(
                                select(Role.code)
                                .join(MembershipRole, MembershipRole.role_id == Role.id)
                                .where(MembershipRole.membership_id == mem.id)
                            )
                            .scalars()
                            .all()
                        )
                    )
                    perms_list = sorted(
                        set(
                            tsession.execute(
                                select(RolePermission.permission_code)
                                .join(MembershipRole, MembershipRole.role_id == RolePermission.role_id)
                                .where(MembershipRole.membership_id == mem.id)
                            )
                            .scalars()
                            .all()
                        )
                    )

        token = create_access_token(
            user_id=user.id,
            email=user.email,
            is_platform_admin=user.is_platform_admin,
            active_tenant_id=active_tid,
        )
        return LoginResponse(
            access_token=token,
            user_id=str(user.id),
            email=user.email,
            full_name=user.full_name,
            is_platform_admin=user.is_platform_admin,
            active_tenant=active_tenant,
            available_tenants=available,
            roles=roles_list,
            permissions=perms_list,
        )


@router.get("/me")
def me(user: AuthenticatedUser = Depends(get_current_user)) -> dict[str, object]:
    return {
        "user_id": str(user.id),
        "email": user.email,
        "full_name": user.full_name,
        "is_platform_admin": user.is_platform_admin,
        "active_tenant_id": str(user.active_tenant_id) if user.active_tenant_id else None,
    }
