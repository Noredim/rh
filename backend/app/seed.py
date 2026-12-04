import logging
from datetime import date

from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import system_session, tenant_session
from app.core.logging import configure_logging
from app.persistence.models.legal import (
    LegalProfile,
    LegalSource,
    PublicTemplate,
    RuleDefinition,
    RuleSetVersion,
)
from app.persistence.models.saas import Membership, MembershipRole, Plan, Role, RolePermission, User
from app.persistence.models.schedule import ModelVersion, ScheduleModel
from app.security.passwords import hash_password
from app.security.rbac import DEFAULT_ROLES
from app.services.tenant_service import ProvisionTenantInput, ensure_permissions_seeded, provision_tenant

logger = logging.getLogger(__name__)


def seed_global_catalog() -> None:
    with system_session(bypass_rls=True) as session:
        ensure_permissions_seeded(session)

        # Plans
        plans_data = [
            {
                "code": "starter",
                "name": "Starter",
                "max_users": 10,
                "max_units": 3,
                "max_models": 25,
                "max_simulations_per_day": 200,
                "modules": {"calculator": True, "library": True, "audit": True},
            },
            {
                "code": "enterprise",
                "name": "Enterprise",
                "max_users": 250,
                "max_units": 100,
                "max_models": 1000,
                "max_simulations_per_day": 10000,
                "modules": {"calculator": True, "library": True, "audit": True, "optimization_phase2": True},
            },
        ]
        for p in plans_data:
            if not session.execute(select(Plan).where(Plan.code == p["code"])).scalar_one_or_none():
                session.add(Plan(**p))

        # Legal Sources
        sources = [
            ("EC_141_2026", "Emenda Constitucional nº 141/2026", "EC 141/2026, arts. 1º a 10", date(2026, 6, 1)),
            ("DEC_13173_2026", "Decreto nº 13.173/2026", "Decreto 13.173/2026, arts. 2º a 5º", date(2026, 9, 1)),
            ("PORT_MTE_2041_2026", "Portaria MTE nº 2.041/2026 (retificada)", "Portaria MTE 2.041/2026, arts. 2º a 18", date(2026, 10, 1)),
            ("CLT", "Consolidação das Leis do Trabalho", "Decreto-Lei nº 5.452/1943, arts. 58, 59, 59-A, 66, 67, 71, 73, 386, 611-A", date(1943, 5, 1)),
        ]
        for code, title, citation, pub in sources:
            if not session.execute(select(LegalSource).where(LegalSource.code == code)).scalar_one_or_none():
                session.add(LegalSource(code=code, title=title, citation=citation, published_at=pub))

        # Legal Profiles
        profiles = [
            ("CLT_URBAN_GENERAL", "CLT Urbana Geral", "general", "Regime geral urbano com teto progressivo (44h/42h/40h) e repousos semanais.", True, {"inter_shift_min_hours": 11, "max_consecutive_days": 6}),
            ("CLT_URBAN_12X36", "CLT Urbana 12x36", "12x36", "Escala 12x36 condicionada a instrumento autorizador (CLT art. 59-A) e 36h reais de descanso.", True, {"inter_shift_min_hours": 36, "requires_authorization": True}),
            ("CLT_COMMERCE", "CLT Comércio", "commerce", "Regime de comércio com exigência de repouso dominical a cada 3 semanas.", True, {"sunday_max_interval_weeks": 3}),
            ("CLT_PART_TIME", "CLT Tempo Parcial (Art. 58-A)", "part_time", "Regime de tempo parcial sujeito a limites específicos do art. 58-A CLT.", True, {"max_weekly_hours": 30}),
            ("CLT_UNINTERRUPTED_SHIFT", "Turnos Ininterruptos de Revezamento", "uninterrupted", "Jornada padrão de 6h diárias (CF art. 7º XIV), salvo negociação coletiva.", True, {"daily_limit_hours": 6}),
            ("SPECIAL_24X72_UNHOMOLOGATED", "Plantão Especial 24x72 (Não Homologado)", "special", "Perfil especial sem homologação normativa geral no MVP.", False, {}),
        ]
        for code, name, rtype, desc, homol, params in profiles:
            if not session.execute(select(LegalProfile).where(LegalProfile.code == code)).scalar_one_or_none():
                session.add(LegalProfile(code=code, name=name, regime_type=rtype, description=desc, is_homologated=homol, default_params=params))

        # RuleSetVersion
        rsv = session.execute(select(RuleSetVersion).where(RuleSetVersion.code == "BR_WORK_RULES", RuleSetVersion.version == "2026.1")).scalar_one_or_none()
        if not rsv:
            rsv = RuleSetVersion(
                code="BR_WORK_RULES",
                version="2026.1",
                effective_from=date(2026, 1, 1),
                approval_status="homologated",
                notes="Catálogo inicial Fase 1 com vigências progressivas EC 141/2026.",
            )
            session.add(rsv)
            session.flush()

            rules = [
                ("RN001", "Vigência normativa por data", "EC 141/2026 / Portaria MTE 2.041/2026", ["CLT_URBAN_GENERAL", "CLT_URBAN_12X36", "CLT_COMMERCE"], {"phases": ["44h<=2026-12-15", "42h<=2027-12-15", "40h>=2027-12-16"]}, "blocking"),
                ("RN003", "Jornada normal diária (8h)", "CLT art. 58 / EC 141/2026", ["CLT_URBAN_GENERAL", "CLT_COMMERCE"], {"daily_normal_minutes": 480}, "blocking"),
                ("RN004", "Teto semanal por fase", "EC 141/2026 / Decreto 13.173/2026", ["CLT_URBAN_GENERAL", "CLT_COMMERCE"], {"weekly_caps": {"phase1": 2640, "phase2": 2520, "phase3": 2400}}, "blocking"),
                ("RN007", "Intervalo intrajornada", "CLT art. 71", ["CLT_URBAN_GENERAL", "CLT_URBAN_12X36", "CLT_COMMERCE"], {"gt_4h_min": 15, "gt_6h_min": 60, "collective_min": 30}, "blocking"),
                ("RN008", "Descanso interjornada (11h)", "CLT art. 66", ["CLT_URBAN_GENERAL", "CLT_COMMERCE"], {"min_rest_minutes": 660}, "blocking"),
                ("RN009", "Repouso semanal remunerado", "EC 141/2026 / CLT art. 67", ["CLT_URBAN_GENERAL", "CLT_COMMERCE"], {"min_rests_phase1": 1, "min_rests_phase2_plus": 2}, "blocking"),
                ("RN010", "Descanso cumulativo (35h / 59h)", "CLT arts. 66 e 67 / EC 141/2026", ["CLT_URBAN_GENERAL", "CLT_COMMERCE"], {"single_rest_minutes": 2100, "double_rest_minutes": 3540}, "blocking"),
                ("RN011", "Sequência máxima de dias trabalhados", "CLT art. 67 / OJ 410 TST", ["CLT_URBAN_GENERAL", "CLT_COMMERCE"], {"max_consecutive_work_days": 6}, "blocking"),
                ("RN012", "Política de domingos", "Lei 10.101/2000 / CLT art. 386", ["CLT_URBAN_GENERAL", "CLT_COMMERCE"], {"commerce_max_weeks": 3, "general_pref_weeks": 4}, "warning"),
                ("RN017", "Trabalho noturno urbano (22h–05h, 52m30s)", "CLT art. 73", ["CLT_URBAN_GENERAL", "CLT_URBAN_12X36"], {"night_start": "22:00", "night_end": "05:00", "reduced_hour_seconds": 3150}, "info"),
                ("RN036A", "Descanso real de 36h no 12x36", "CLT art. 59-A", ["CLT_URBAN_12X36"], {"min_rest_minutes": 2160}, "blocking"),
                ("RN036B", "Instrumento autorizador 12x36", "CLT art. 59-A / EC 141/2026", ["CLT_URBAN_12X36"], {"requires_collective_agreement": True}, "conditional"),
                ("RN036C", "Média mensal no 12x36", "Decreto 13.173/2026 art. 3 / Portaria 2.041/2026 art. 8", ["CLT_URBAN_12X36"], {"check_monthly_average": True}, "warning"),
            ]
            for rcode, rname, basis, profs, params, sev in rules:
                session.add(
                    RuleDefinition(
                        rule_set_version_id=rsv.id,
                        rule_code=rcode,
                        name=rname,
                        legal_basis=basis,
                        applicable_profiles=profs,
                        parameters=params,
                        approval_status="homologated",
                        severity=sev,
                    )
                )

        # Public Templates
        templates = [
            (
                "5X2_ADMIN",
                "5x2 Administrativo (08:00–17:00)",
                "Segunda a sexta, 8h/dia com 1h de intervalo (40h semanais).",
                "weekly",
                "CLT_URBAN_GENERAL",
                [
                    {"index": 0, "day_type": "WORK", "events": [{"type": "WORK", "start": "08:00", "end": "17:00", "end_day_offset": 0, "breaks": [{"start": "12:00", "start_day_offset": 0, "end": "13:00", "end_day_offset": 0}]}]},
                    {"index": 1, "day_type": "WORK", "events": [{"type": "WORK", "start": "08:00", "end": "17:00", "end_day_offset": 0, "breaks": [{"start": "12:00", "start_day_offset": 0, "end": "13:00", "end_day_offset": 0}]}]},
                    {"index": 2, "day_type": "WORK", "events": [{"type": "WORK", "start": "08:00", "end": "17:00", "end_day_offset": 0, "breaks": [{"start": "12:00", "start_day_offset": 0, "end": "13:00", "end_day_offset": 0}]}]},
                    {"index": 3, "day_type": "WORK", "events": [{"type": "WORK", "start": "08:00", "end": "17:00", "end_day_offset": 0, "breaks": [{"start": "12:00", "start_day_offset": 0, "end": "13:00", "end_day_offset": 0}]}]},
                    {"index": 4, "day_type": "WORK", "events": [{"type": "WORK", "start": "08:00", "end": "17:00", "end_day_offset": 0, "breaks": [{"start": "12:00", "start_day_offset": 0, "end": "13:00", "end_day_offset": 0}]}]},
                    {"index": 5, "day_type": "REST_WEEKLY", "events": []},
                    {"index": 6, "day_type": "REST_WEEKLY", "events": []},
                ],
            ),
            (
                "12X36_DIURNO",
                "12x36 Diurno (07:00–19:00)",
                "Plantão diurno de 12h com 1h de intervalo e 36h de descanso.",
                "continuous",
                "CLT_URBAN_12X36",
                [
                    {"index": 0, "day_type": "WORK", "events": [{"type": "WORK", "start": "07:00", "end": "19:00", "end_day_offset": 0, "breaks": [{"start": "12:00", "start_day_offset": 0, "end": "13:00", "end_day_offset": 0}]}]},
                    {"index": 1, "day_type": "REST_CYCLE", "events": []},
                ],
            ),
            (
                "12X36_NOTURNO",
                "12x36 Noturno (19:00–07:00+1)",
                "Plantão noturno atravessando meia-noite com 1h de intervalo e 36h de descanso.",
                "continuous",
                "CLT_URBAN_12X36",
                [
                    {"index": 0, "day_type": "WORK", "events": [{"type": "WORK", "start": "19:00", "end": "07:00", "end_day_offset": 1, "breaks": [{"start": "00:00", "start_day_offset": 1, "end": "01:00", "end_day_offset": 1}]}]},
                    {"index": 1, "day_type": "REST_CYCLE", "events": []},
                ],
            ),
            (
                "6X1_COMERCIO",
                "6x1 Comércio (Legado / Simulação)",
                "6 dias de trabalho e 1 repouso; útil para comparar transição normativa.",
                "weekly",
                "CLT_COMMERCE",
                [
                    {"index": 0, "day_type": "WORK", "events": [{"type": "WORK", "start": "08:00", "end": "16:20", "end_day_offset": 0, "breaks": [{"start": "12:00", "start_day_offset": 0, "end": "13:00", "end_day_offset": 0}]}]},
                    {"index": 1, "day_type": "WORK", "events": [{"type": "WORK", "start": "08:00", "end": "16:20", "end_day_offset": 0, "breaks": [{"start": "12:00", "start_day_offset": 0, "end": "13:00", "end_day_offset": 0}]}]},
                    {"index": 2, "day_type": "WORK", "events": [{"type": "WORK", "start": "08:00", "end": "16:20", "end_day_offset": 0, "breaks": [{"start": "12:00", "start_day_offset": 0, "end": "13:00", "end_day_offset": 0}]}]},
                    {"index": 3, "day_type": "WORK", "events": [{"type": "WORK", "start": "08:00", "end": "16:20", "end_day_offset": 0, "breaks": [{"start": "12:00", "start_day_offset": 0, "end": "13:00", "end_day_offset": 0}]}]},
                    {"index": 4, "day_type": "WORK", "events": [{"type": "WORK", "start": "08:00", "end": "16:20", "end_day_offset": 0, "breaks": [{"start": "12:00", "start_day_offset": 0, "end": "13:00", "end_day_offset": 0}]}]},
                    {"index": 5, "day_type": "WORK", "events": [{"type": "WORK", "start": "08:00", "end": "16:20", "end_day_offset": 0, "breaks": [{"start": "12:00", "start_day_offset": 0, "end": "13:00", "end_day_offset": 0}]}]},
                    {"index": 6, "day_type": "REST_WEEKLY", "events": []},
                ],
            ),
        ]
        for code, name, desc, ctype, prof, cdays in templates:
            if not session.execute(select(PublicTemplate).where(PublicTemplate.code == code)).scalar_one_or_none():
                session.add(
                    PublicTemplate(
                        code=code,
                        name=name,
                        description=desc,
                        cycle_type=ctype,
                        legal_profile_code=prof,
                        cycle_days_json=cdays,
                    )
                )


def seed_platform_and_demo_tenants() -> None:
    settings = get_settings()
    with system_session(bypass_rls=True) as session:
        admin = session.execute(select(User).where(User.email == settings.platform_admin_email)).scalar_one_or_none()
        if not admin:
            session.add(
                User(
                    email=settings.platform_admin_email,
                    full_name="Administrador da Plataforma Wars Lab",
                    password_hash=hash_password(settings.platform_admin_password),
                    is_platform_admin=True,
                    is_active=True,
                )
            )
        master = session.execute(select(User).where(User.email == settings.master_admin_email.lower())).scalar_one_or_none()
        if not master:
            session.add(
                User(
                    email=settings.master_admin_email.lower(),
                    full_name="Ricardo Noredim (Master Admin)",
                    password_hash=hash_password(settings.master_admin_password),
                    is_platform_admin=True,
                    is_active=True,
                )
            )
        else:
            master.password_hash = hash_password(settings.master_admin_password)
            master.is_platform_admin = True
            master.is_active = True

    # Tenant 1: Empresa Alfa Logística Ltda
    alfa = provision_tenant(
        ProvisionTenantInput(
            slug="empresa-alfa",
            legal_name="Empresa Alfa Logística Ltda",
            trade_name="Alfa Logística",
            cnpj="11.111.111/0001-11",
            timezone="America/Cuiaba",
            responsible_name="Mariana Silva (RH Alfa)",
            responsible_email="rh@alfa.example.com",
            admin_password="Alfa@2026!",
            plan_code="enterprise",
        )
    )

    # Tenant 2: Empresa Beta Saúde S.A.
    beta = provision_tenant(
        ProvisionTenantInput(
            slug="empresa-beta",
            legal_name="Empresa Beta Saúde S.A.",
            trade_name="Beta Saúde",
            cnpj="22.222.222/0001-22",
            timezone="America/Sao_Paulo",
            responsible_name="Carlos Souza (RH Beta)",
            responsible_email="rh@beta.example.com",
            admin_password="Beta@2026!",
            plan_code="enterprise",
        )
    )

    # Multi-tenant user (consultor) linked to both Alfa and Beta
    with system_session(bypass_rls=True) as session:
        consultor = session.execute(select(User).where(User.email == "consultor@warslab.example.com")).scalar_one_or_none()
        if not consultor:
            consultor = User(
                email="consultor@warslab.example.com",
                full_name="Consultor Multi-Empresa",
                password_hash=hash_password("Consultor@2026!"),
                is_platform_admin=False,
                is_active=True,
            )
            session.add(consultor)
            session.flush()

        consultor_memberships: list[tuple[object, object, str]] = []
        for tid, role_code in [(alfa.id, "RH_DP"), (beta.id, "AUDITOR")]:
            mem = session.execute(select(Membership).where(Membership.tenant_id == tid, Membership.user_id == consultor.id)).scalar_one_or_none()
            if not mem:
                mem = Membership(tenant_id=tid, user_id=consultor.id, status="active")
                session.add(mem)
                session.flush()
                consultor_memberships.append((tid, mem.id, role_code))

    for tid, mem_id, role_code in consultor_memberships:
        with tenant_session(tid) as tsession:
            role = tsession.execute(select(Role).where(Role.code == role_code)).scalar_one()
            tsession.add(MembershipRole(tenant_id=tid, membership_id=mem_id, role_id=role.id))

    # Ensure new DEFAULT_ROLES (e.g. APENAS_CALCULADORA) exist on already-provisioned tenants
    for tid in (alfa.id, beta.id):
        with tenant_session(tid) as tsession:
            for r_code, r_cfg in DEFAULT_ROLES.items():
                role_obj = tsession.execute(select(Role).where(Role.code == r_code)).scalar_one_or_none()
                if not role_obj:
                    role_obj = Role(
                        tenant_id=tid,
                        code=r_code,
                        name=str(r_cfg["name"]),
                        description=str(r_cfg["description"]),
                        is_system=True,
                    )
                    tsession.add(role_obj)
                    tsession.flush()
                existing_perms = set(
                    tsession.execute(
                        select(RolePermission.permission_code).where(RolePermission.role_id == role_obj.id)
                    )
                    .scalars()
                    .all()
                )
                for perm_code in r_cfg["permissions"]:  # type: ignore[attr-defined]
                    if perm_code not in existing_perms:
                        tsession.add(RolePermission(tenant_id=tid, role_id=role_obj.id, permission_code=perm_code))

    # Demo user with APENAS_CALCULADORA role on Alfa
    calc_mem_id = None
    with system_session(bypass_rls=True) as session:
        calc_user = session.execute(select(User).where(User.email == "calculadora@alfa.example.com")).scalar_one_or_none()
        if not calc_user:
            calc_user = User(
                email="calculadora@alfa.example.com",
                full_name="Usuário Apenas Calculadora",
                password_hash=hash_password("Calc@2026!"),
                is_platform_admin=False,
                is_active=True,
            )
            session.add(calc_user)
            session.flush()
        mem = session.execute(
            select(Membership).where(Membership.tenant_id == alfa.id, Membership.user_id == calc_user.id)
        ).scalar_one_or_none()
        if not mem:
            mem = Membership(tenant_id=alfa.id, user_id=calc_user.id, status="active")
            session.add(mem)
            session.flush()
            calc_mem_id = mem.id

    if calc_mem_id is not None:
        with tenant_session(alfa.id) as tsession:
            calc_role = tsession.execute(select(Role).where(Role.code == "APENAS_CALCULADORA")).scalar_one()
            tsession.add(MembershipRole(tenant_id=alfa.id, membership_id=calc_mem_id, role_id=calc_role.id))

    # Ensure master admin also has ADMIN_EMPRESA membership on Alfa so /empresa is immediately available
    master_mem_id = None
    with system_session(bypass_rls=True) as session:
        master_user = session.execute(select(User).where(User.email == settings.master_admin_email.lower())).scalar_one()
        mem = session.execute(
            select(Membership).where(Membership.tenant_id == alfa.id, Membership.user_id == master_user.id)
        ).scalar_one_or_none()
        if not mem:
            mem = Membership(tenant_id=alfa.id, user_id=master_user.id, status="active")
            session.add(mem)
            session.flush()
            master_mem_id = mem.id

    if master_mem_id is not None:
        with tenant_session(alfa.id) as tsession:
            adm_role = tsession.execute(select(Role).where(Role.code == "ADMIN_EMPRESA")).scalar_one()
            tsession.add(MembershipRole(tenant_id=alfa.id, membership_id=master_mem_id, role_id=adm_role.id))

    # Seed sample models in each tenant (isolated!)
    with tenant_session(alfa.id) as tsession:
        if not tsession.execute(select(ScheduleModel).where(ScheduleModel.name == "Escala Administrativa 5x2 Alfa")).scalar_one_or_none():
            m = ScheduleModel(
                tenant_id=alfa.id,
                name="Escala Administrativa 5x2 Alfa",
                description="Modelo padrão administrativo 08:00-17:00 seg-sex.",
                regime="5x2",
                legal_profile_code="CLT_URBAN_GENERAL",
                timezone="America/Cuiaba",
            )
            tsession.add(m)
            tsession.flush()
            tsession.add(
                ModelVersion(
                    tenant_id=alfa.id,
                    model_id=m.id,
                    version_number=1,
                    cycle_type="weekly",
                    cycle_length_days=7,
                    anchor_date=date(2027, 1, 4),
                    contractual_weekly_minutes=2400,
                    status="homologated",
                    cycle_days_json=[
                        {"index": i, "day_type": "WORK", "events": [{"type": "WORK", "start": "08:00", "end": "17:00", "end_day_offset": 0, "breaks": [{"start": "12:00", "start_day_offset": 0, "end": "13:00", "end_day_offset": 0}]}]}
                        for i in range(5)
                    ] + [{"index": 5, "day_type": "REST_WEEKLY", "events": []}, {"index": 6, "day_type": "REST_WEEKLY", "events": []}],
                )
            )

    with tenant_session(beta.id) as tsession:
        if not tsession.execute(select(ScheduleModel).where(ScheduleModel.name == "Plantão 12x36 Noturno Beta")).scalar_one_or_none():
            m = ScheduleModel(
                tenant_id=beta.id,
                name="Plantão 12x36 Noturno Beta",
                description="Plantão hospitalar noturno 19:00-07:00+1.",
                regime="12x36",
                legal_profile_code="CLT_URBAN_12X36",
                timezone="America/Sao_Paulo",
            )
            tsession.add(m)
            tsession.flush()
            tsession.add(
                ModelVersion(
                    tenant_id=beta.id,
                    model_id=m.id,
                    version_number=1,
                    cycle_type="continuous",
                    cycle_length_days=2,
                    anchor_date=date(2027, 1, 1),
                    has_collective_agreement=True,
                    status="homologated",
                    cycle_days_json=[
                        {"index": 0, "day_type": "WORK", "events": [{"type": "WORK", "start": "19:00", "end": "07:00", "end_day_offset": 1, "breaks": [{"start": "00:00", "start_day_offset": 1, "end": "01:00", "end_day_offset": 1}]}]},
                        {"index": 1, "day_type": "REST_CYCLE", "events": []},
                    ],
                )
            )


def run_seed() -> None:
    settings = get_settings()
    if not settings.run_seed:
        logger.info("RUN_SEED=false, skipping seed")
        return
    seed_global_catalog()
    seed_platform_and_demo_tenants()
    logger.info("Seed completed successfully")


if __name__ == "__main__":
    configure_logging()
    run_seed()
