import uuid
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app.core.database import RuntimeSessionLocal, set_rls_bypass, set_rls_tenant, system_session, tenant_session
from app.main import app
from app.persistence.models.saas import Company, Membership, Tenant, Unit, User
from app.persistence.models.schedule import ScheduleModel
from app.seed import seed_global_catalog, seed_platform_and_demo_tenants
from app.services.tenant_service import ProvisionTenantInput, provision_tenant


@pytest.fixture(scope="module")
def client():
    seed_global_catalog()
    seed_platform_and_demo_tenants()
    return TestClient(app)


def _login(client: TestClient, email: str, password: str, tenant_slug: str | None = None) -> dict:
    payload = {"email": email, "password": password}
    if tenant_slug:
        payload["tenant_slug"] = tenant_slug
    res = client.post("/api/v1/auth/login", json=payload)
    assert res.status_code == 200, res.text
    return res.json()


def test_mtct06_runtime_without_tenant_context_sees_zero_private_rows(client):
    """MTCT06: Runtime query without app.current_tenant_id must fail closed (0 rows)."""
    with RuntimeSessionLocal() as session:
        with session.begin():
            set_rls_bypass(session, False)
            set_rls_tenant(session, None)
            rows = session.execute(select(ScheduleModel)).scalars().all()
            assert rows == []


def test_mtct07_connection_pool_reuse_does_not_leak_tenant(client):
    """MTCT07: Switching tenants across transactions never leaks SET LOCAL context."""
    with system_session(bypass_rls=True) as s:
        alfa = s.execute(select(Tenant).where(Tenant.slug == "empresa-alfa")).scalar_one()
        beta = s.execute(select(Tenant).where(Tenant.slug == "empresa-beta")).scalar_one()

    with tenant_session(alfa.id) as s1:
        names_a = [m.name for m in s1.execute(select(ScheduleModel)).scalars().all()]
        assert "Escala Administrativa 5x2 Alfa" in names_a
        assert "Plantão 12x36 Noturno Beta" not in names_a

    # Now without tenant context, even on pooled connection, must see 0 rows
    with system_session(bypass_rls=False) as s2:
        assert s2.execute(select(ScheduleModel)).scalars().all() == []

    with tenant_session(beta.id) as s3:
        names_b = [m.name for m in s3.execute(select(ScheduleModel)).scalars().all()]
        assert "Plantão 12x36 Noturno Beta" in names_b
        assert "Escala Administrativa 5x2 Alfa" not in names_b


def test_mtct02_mtct03_ct28_cross_tenant_api_isolation(client):
    """MTCT02, MTCT03, CT28: User from Alfa cannot list, read, or mutate Beta's models."""
    login_a = _login(client, "rh@alfa.example.com", "Alfa@2026!", "empresa-alfa")
    login_b = _login(client, "rh@beta.example.com", "Beta@2026!", "empresa-beta")

    headers_a = {"Authorization": f"Bearer {login_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {login_b['access_token']}"}

    models_a = client.get("/api/v1/models", headers=headers_a).json()
    models_b = client.get("/api/v1/models", headers=headers_b).json()

    assert all("Beta" not in m["name"] for m in models_a)
    assert all("Alfa" not in m["name"] for m in models_b)

    beta_model_id = models_b[0]["id"]
    res_cross = client.get(f"/api/v1/models/{beta_model_id}", headers=headers_a)
    assert res_cross.status_code == 404


def test_mtct04_mtct08_switch_tenant_context_and_reject_unauthorized(client):
    """MTCT04 & MTCT08: Multi-tenant user switches between Alfa and Beta; unauthorized tenant rejected."""
    login_c = _login(client, "consultor@warslab.example.com", "Consultor@2026!")
    assert len(login_c["available_tenants"]) == 2
    headers = {"Authorization": f"Bearer {login_c['access_token']}"}

    # Without active tenant selected, private endpoint must deny
    assert client.get("/api/v1/models", headers=headers).status_code == 403

    alfa_id = next(t["id"] for t in login_c["available_tenants"] if t["slug"] == "empresa-alfa")
    beta_id = next(t["id"] for t in login_c["available_tenants"] if t["slug"] == "empresa-beta")

    sw_a = client.post("/api/v1/me/tenant-context", json={"tenant_id": alfa_id}, headers=headers)
    assert sw_a.status_code == 200
    tok_a = sw_a.json()["access_token"]
    assert "models:write" in sw_a.json()["permissions"]

    sw_b = client.post("/api/v1/me/tenant-context", json={"tenant_id": beta_id}, headers=headers)
    assert sw_b.status_code == 200
    tok_b = sw_b.json()["access_token"]
    # In Beta, consultor is AUDITOR (read-only, no models:write)
    assert "models:write" not in sw_b.json()["permissions"]

    models_b = client.get("/api/v1/models", headers={"Authorization": f"Bearer {tok_b}"}).json()
    assert any("Beta" in m["name"] for m in models_b)
    assert not any("Alfa" in m["name"] for m in models_b)

    # Random non-member tenant rejected
    res_fake = client.post("/api/v1/me/tenant-context", json={"tenant_id": str(uuid.uuid4())}, headers=headers)
    assert res_fake.status_code == 404


def test_mtct05_composite_fk_prevents_cross_tenant_unit_company_link(client):
    """MTCT05: Database composite FK (tenant_id, company_id) prevents linking Unit of A to Company of B."""
    with system_session(bypass_rls=True) as s:
        alfa = s.execute(select(Tenant).where(Tenant.slug == "empresa-alfa")).scalar_one()
        beta = s.execute(select(Tenant).where(Tenant.slug == "empresa-beta")).scalar_one()

    with tenant_session(beta.id) as sb:
        beta_company = sb.execute(select(Company)).scalars().first()
        assert beta_company is not None

    with pytest.raises(Exception):
        with tenant_session(alfa.id) as sa:
            sa.add(Unit(tenant_id=alfa.id, company_id=beta_company.id, code="CROSS", name="Cross Leak"))
            sa.flush()


def test_mtct12_copy_public_template_isolated(client):
    """MTCT12: Copying a public template creates an independent private model in the tenant."""
    login_a = _login(client, "rh@alfa.example.com", "Alfa@2026!", "empresa-alfa")
    login_b = _login(client, "rh@beta.example.com", "Beta@2026!", "empresa-beta")

    model_name = f"Copia Privada Alfa 5x2 {uuid.uuid4().hex[:6]}"
    res = client.post(
        "/api/v1/models/from-template",
        json={"template_code": "5X2_ADMIN", "name": model_name, "anchor_date": "2027-01-04"},
        headers={"Authorization": f"Bearer {login_a['access_token']}"},
    )
    assert res.status_code == 201
    models_b = client.get("/api/v1/models", headers={"Authorization": f"Bearer {login_b['access_token']}"}).json()
    assert all(m["name"] != model_name for m in models_b)


def test_mtct13_suspend_tenant_blocks_only_suspended_tenant(client):
    """MTCT13: Suspending tenant A blocks A's operations while B continues working."""
    suffix = uuid.uuid4().hex[:6]
    slug_temp = f"empresa-gama-{suffix}"
    email_temp = f"rh.{suffix}@gama.example.com"
    t_temp = provision_tenant(
        ProvisionTenantInput(
            slug=slug_temp,
            legal_name="Empresa Gama Temp Ltda",
            trade_name="Gama Temp",
            cnpj=f"33.333.333/{suffix[:4]}-33",
            timezone="America/Cuiaba",
            responsible_name="Admin Gama",
            responsible_email=email_temp,
            admin_password="Gama@2026!",
        )
    )
    login_g = _login(client, email_temp, "Gama@2026!", slug_temp)
    admin_login = _login(client, "admin@warslab.example.com", "WarsLab@2026!")

    res_susp = client.patch(
        f"/api/v1/platform/tenants/{t_temp.id}/status",
        json={"status": "suspended"},
        headers={"Authorization": f"Bearer {admin_login['access_token']}"},
    )
    assert res_susp.status_code == 200

    # Gama is now blocked
    res_g = client.get("/api/v1/models", headers={"Authorization": f"Bearer {login_g['access_token']}"})
    assert res_g.status_code == 403

    # Beta still works
    login_b = _login(client, "rh@beta.example.com", "Beta@2026!", "empresa-beta")
    res_b = client.get("/api/v1/models", headers={"Authorization": f"Bearer {login_b['access_token']}"})
    assert res_b.status_code == 200


def test_mtct16_public_simulation_works_without_login(client):
    """MTCT16: Anonymous standalone simulator works without login and without tenant data."""
    res = client.post(
        "/api/v1/simulations/public",
        json={
            "model": {
                "name": "Simulação Pública 5x2",
                "cycle_type": "weekly",
                "anchor_date": "2028-01-03",
                "timezone": "America/Cuiaba",
                "legal_profile_code": "CLT_URBAN_GENERAL",
                "cycle_days": [
                    {
                        "index": i,
                        "day_type": "WORK",
                        "events": [{"type": "WORK", "start": "08:00", "end": "17:00", "end_day_offset": 0, "breaks": [{"start": "12:00", "end": "13:00"}]}],
                    }
                    for i in range(5)
                ]
                + [{"index": 5, "day_type": "REST_WEEKLY", "events": []}, {"index": 6, "day_type": "REST_WEEKLY", "events": []}],
            },
            "period": {"start": "2028-01-03", "end": "2028-01-30"},
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "VÁLIDO NO PERFIL"
    assert len(data["calendar"]) == 28


def test_compare_two_saved_validations_and_rls_isolation(client):
    login_a = _login(client, "rh@alfa.example.com", "Alfa@2026!", "empresa-alfa")
    login_b = _login(client, "rh@beta.example.com", "Beta@2026!", "empresa-beta")
    h_a = {"Authorization": f"Bearer {login_a['access_token']}"}
    h_b = {"Authorization": f"Bearer {login_b['access_token']}"}

    sim_5x2 = client.post(
        "/api/v1/simulations",
        json={
            "model": {
                "name": "Cálculo A 5x2",
                "cycle_type": "weekly",
                "anchor_date": "2027-01-04",
                "timezone": "America/Cuiaba",
                "legal_profile_code": "CLT_URBAN_GENERAL",
                "cycle_days": [
                    {"index": i, "day_type": "WORK", "events": [{"type": "WORK", "start": "08:00", "end": "17:00", "breaks": [{"start": "12:00", "end": "13:00"}]}]}
                    for i in range(5)
                ] + [{"index": 5, "day_type": "REST_WEEKLY", "events": []}, {"index": 6, "day_type": "REST_WEEKLY", "events": []}],
            },
            "period": {"start": "2027-01-04", "end": "2027-01-31"},
            "persist": True,
        },
        headers=h_a,
    )
    assert sim_5x2.status_code == 200
    run_a = sim_5x2.json()["validation_run_id"]

    sim_12x36 = client.post(
        "/api/v1/simulations",
        json={
            "model": {
                "name": "Cálculo B 12x36 Noturno",
                "cycle_type": "continuous",
                "anchor_date": "2027-01-04",
                "timezone": "America/Cuiaba",
                "legal_profile_code": "CLT_URBAN_12X36",
                "has_collective_agreement": True,
                "cycle_days": [
                    {"index": 0, "day_type": "WORK", "events": [{"type": "WORK", "start": "19:00", "end": "07:00", "end_day_offset": 1, "breaks": [{"start": "01:00", "start_day_offset": 1, "end": "02:00", "end_day_offset": 1}]}]},
                    {"index": 1, "day_type": "REST_CYCLE", "events": []},
                ],
            },
            "period": {"start": "2027-01-04", "end": "2027-01-31"},
            "persist": True,
        },
        headers=h_a,
    )
    assert sim_12x36.status_code == 200
    run_b = sim_12x36.json()["validation_run_id"]

    comp = client.get(f"/api/v1/validations/compare?run_a={run_a}&run_b={run_b}", headers=h_a)
    assert comp.status_code == 200
    cdata = comp.json()
    assert cdata["run_a"]["calculation_name"] == "Cálculo A 5x2"
    assert cdata["run_b"]["calculation_name"] == "Cálculo B 12x36 Noturno"
    assert cdata["diff"]["night_equivalent_hours_diff"] > 0

    # Beta cannot compare Alfa's runs
    assert client.get(f"/api/v1/validations/compare?run_a={run_a}&run_b={run_b}", headers=h_b).status_code == 404
