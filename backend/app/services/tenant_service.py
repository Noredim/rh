from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import system_session, tenant_session
from app.persistence.models.saas import (
    Company,
    Membership,
    MembershipRole,
    Permission,
    Plan,
    Role,
    RolePermission,
    Sector,
    Subscription,
    Tenant,
    TenantBranding,
    TenantSettings,
    Unit,
    User,
)
from app.security.passwords import hash_password
from app.security.rbac import DEFAULT_ROLES, PERMISSIONS
from app.services.audit_service import record_audit_event


@dataclass
class ProvisionTenantInput:
    slug: str
    legal_name: str
    trade_name: str
    cnpj: str
    timezone: str
    responsible_name: str
    responsible_email: str
    admin_password: str | None = None
    plan_code: str = "enterprise"
    status: str = "active"


def ensure_permissions_seeded(session: Session) -> None:
    existing = set(session.execute(select(Permission.code)).scalars().all())
    for code, desc in PERMISSIONS.items():
        if code not in existing:
            session.add(Permission(code=code, description=desc))


def provision_tenant(data: ProvisionTenantInput, actor_user_id: UUID | None = None) -> Tenant:
    """Transactional and idempotent tenant provisioning (MT001)."""
    with system_session(bypass_rls=True) as session:
        ensure_permissions_seeded(session)
        existing = session.execute(select(Tenant).where(Tenant.slug == data.slug)).scalar_one_or_none()
        if existing:
            return existing

        plan = session.execute(select(Plan).where(Plan.code == data.plan_code)).scalar_one_or_none()
        if not plan:
            plan = session.execute(select(Plan)).scalars().first()
            if not plan:
                plan = Plan(code="enterprise", name="Enterprise", max_users=100, max_units=50, max_models=500, max_simulations_per_day=5000)
                session.add(plan)
                session.flush()

        tenant = Tenant(
            slug=data.slug,
            legal_name=data.legal_name,
            trade_name=data.trade_name,
            cnpj=data.cnpj,
            timezone=data.timezone,
            status=data.status,
            responsible_name=data.responsible_name,
            responsible_email=data.responsible_email,
        )
        session.add(tenant)
        session.flush()

        admin_user = session.execute(select(User).where(User.email == data.responsible_email)).scalar_one_or_none()
        if not admin_user:
            admin_user = User(
                email=data.responsible_email,
                full_name=data.responsible_name,
                password_hash=hash_password(data.admin_password or "TrocarSenha@2026!"),
                is_platform_admin=False,
                is_active=True,
            )
            session.add(admin_user)
            session.flush()

        membership = Membership(tenant_id=tenant.id, user_id=admin_user.id, status="active")
        session.add(membership)
        session.flush()
        tenant_id = tenant.id
        membership_id = membership.id
        plan_id = plan.id
        admin_user_id = admin_user.id

    # Seed private tenant-scoped records inside the tenant's own RLS transaction
    with tenant_session(tenant_id) as tsession:
        tsession.add(
            TenantSettings(
                tenant_id=tenant_id,
                default_timezone=data.timezone,
                default_legal_profile_code="CLT_URBAN_GENERAL",
                week_start_day=0,
                allow_overtime_default=False,
                onboarding_completed=False,
            )
        )
        tsession.add(TenantBranding(tenant_id=tenant_id, display_name=data.trade_name, primary_color="#0f4c81"))
        tsession.add(Subscription(tenant_id=tenant_id, plan_id=plan_id, status="active"))

        admin_role_id: UUID | None = None
        for role_code, role_cfg in DEFAULT_ROLES.items():
            role = Role(
                tenant_id=tenant_id,
                code=role_code,
                name=str(role_cfg["name"]),
                description=str(role_cfg["description"]),
                is_system=True,
            )
            tsession.add(role)
            tsession.flush()
            if role_code == "ADMIN_EMPRESA":
                admin_role_id = role.id
            for perm_code in role_cfg["permissions"]:  # type: ignore[attr-defined]
                tsession.add(RolePermission(tenant_id=tenant_id, role_id=role.id, permission_code=perm_code))

        if admin_role_id:
            tsession.add(MembershipRole(tenant_id=tenant_id, membership_id=membership_id, role_id=admin_role_id))

        company = Company(
            tenant_id=tenant_id,
            legal_name=data.legal_name,
            trade_name=data.trade_name,
            cnpj=data.cnpj,
            timezone=data.timezone,
        )
        tsession.add(company)
        tsession.flush()

        unit = Unit(
            tenant_id=tenant_id,
            company_id=company.id,
            code="MATRIZ",
            name="Unidade Matriz",
            timezone=data.timezone,
        )
        tsession.add(unit)
        tsession.flush()

        tsession.add(Sector(tenant_id=tenant_id, unit_id=unit.id, code="GERAL", name="Setor Geral"))
        record_audit_event(
            tsession,
            tenant_id=tenant_id,
            actor_user_id=actor_user_id or admin_user_id,
            action="tenant.provisioned",
            resource_type="tenant",
            resource_id=str(tenant_id),
            details={"slug": data.slug},
        )

    with system_session(bypass_rls=True) as session:
        return session.get(Tenant, tenant_id)  # type: ignore[return-value]
