from dataclasses import dataclass
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select

from app.core.database import system_session, tenant_session
from app.core.logging import tenant_id_ctx, user_id_ctx
from app.persistence.models.saas import Membership, MembershipRole, RolePermission, Tenant, User
from app.security.jwt import decode_access_token

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedUser:
    id: UUID
    email: str
    full_name: str
    is_platform_admin: bool
    active_tenant_id: UUID | None


@dataclass(frozen=True)
class TenantContext:
    tenant_id: UUID
    tenant_slug: str
    tenant_name: str
    tenant_status: str
    user: AuthenticatedUser
    membership_id: UUID
    permissions: frozenset[str]


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> AuthenticatedUser:
    if credentials is None or not credentials.credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Autenticação obrigatória.")
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = UUID(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token inválido ou expirado.") from exc

    with system_session(bypass_rls=True) as session:
        user = session.get(User, user_id)
        if not user or not user.is_active:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuário inativo ou não encontrado.")
        raw_tid = payload.get("active_tenant_id")
        active_tid = UUID(raw_tid) if raw_tid else None
        user_id_ctx.set(str(user.id))
        if active_tid:
            tenant_id_ctx.set(str(active_tid))
        return AuthenticatedUser(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            is_platform_admin=user.is_platform_admin,
            active_tenant_id=active_tid,
        )


def require_platform_admin(user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
    if not user.is_platform_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acesso restrito ao administrador da plataforma.")
    return user


def get_tenant_context(user: AuthenticatedUser = Depends(get_current_user)) -> TenantContext:
    if user.active_tenant_id is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Nenhuma empresa ativa selecionada no contexto.")

    with system_session(bypass_rls=True) as session:
        tenant = session.get(Tenant, user.active_tenant_id)
        if not tenant:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Empresa não encontrada.")
        if tenant.status in ("suspended", "closed"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Empresa com acesso bloqueado (status: {tenant.status}).",
            )
        membership = session.execute(
            select(Membership).where(
                Membership.tenant_id == tenant.id,
                Membership.user_id == user.id,
                Membership.status == "active",
            )
        ).scalar_one_or_none()
        if not membership:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Vínculo com a empresa inexistente ou revogado.")

    # Load permissions strictly inside tenant RLS session
    with tenant_session(tenant.id) as tsession:
        perms = tsession.execute(
            select(RolePermission.permission_code)
            .join(MembershipRole, MembershipRole.role_id == RolePermission.role_id)
            .where(MembershipRole.membership_id == membership.id)
        ).scalars().all()

    return TenantContext(
        tenant_id=tenant.id,
        tenant_slug=tenant.slug,
        tenant_name=tenant.trade_name,
        tenant_status=tenant.status,
        user=user,
        membership_id=membership.id,
        permissions=frozenset(perms),
    )


def require_permission(permission_code: str):
    def _checker(ctx: TenantContext = Depends(get_tenant_context)) -> TenantContext:
        if permission_code not in ctx.permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permissão insuficiente: {permission_code}.",
            )
        return ctx

    return _checker


def require_any_permission(*permission_codes: str):
    def _checker(ctx: TenantContext = Depends(get_tenant_context)) -> TenantContext:
        if not any(code in ctx.permissions for code in permission_codes):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permissão insuficiente: {' ou '.join(permission_codes)}.",
            )
        return ctx

    return _checker
