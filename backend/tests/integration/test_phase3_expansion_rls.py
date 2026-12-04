import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.seed import seed_global_catalog, seed_platform_and_demo_tenants


@pytest.fixture(scope="module")
def client():
    seed_global_catalog()
    seed_platform_and_demo_tenants()
    return TestClient(app)


def _login(client: TestClient, email: str, password: str, tenant_slug: str | None = None) -> dict[str, str]:
    payload = {"email": email, "password": password}
    if tenant_slug:
        payload["tenant_slug"] = tenant_slug
    res = client.post("/api/v1/auth/login", json=payload)
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_time_bank_and_planned_vs_actual_isolated(client):
    h_a = _login(client, "rh@alfa.example.com", "Alfa@2026!", "empresa-alfa")
    h_b = _login(client, "rh@beta.example.com", "Beta@2026!", "empresa-beta")

    emp_res = client.post(
        "/api/v1/employees",
        json={"registration_number": "TB01", "full_name": "Daniela Banco"},
        headers=h_a,
    )
    if emp_res.status_code == 201:
        emp_id = emp_res.json()["id"]
    else:
        emps = client.get("/api/v1/employees", headers=h_a).json()
        emp_id = next(e["id"] for e in emps if e["registration_number"] == "TB01")

    tb = client.post(
        "/api/v1/time-bank",
        json={"employee_id": emp_id, "entry_date": "2027-06-01", "entry_type": "CREDIT", "minutes": 120},
        headers=h_a,
    )
    assert tb.status_code == 201

    get_a = client.get(f"/api/v1/time-bank/{emp_id}", headers=h_a)
    assert get_a.status_code == 200
    assert get_a.json()["balance_minutes"] >= 120

    # Beta cannot see Alfa's employee time bank
    assert client.get(f"/api/v1/time-bank/{emp_id}", headers=h_b).status_code == 404


def test_mtct17_support_access_grant_and_revoke(client):
    """MTCT17: Exceptional support access grant is audited and revocable."""
    h_admin = _login(client, "admin@warslab.example.com", "WarsLab@2026!")
    tenants = client.get("/api/v1/platform/tenants", headers=h_admin).json()
    alfa_id = next(t["id"] for t in tenants if t["slug"] == "empresa-alfa")

    grant = client.post(
        "/api/v1/platform/support-access",
        json={"tenant_id": alfa_id, "reason": "Investigação de chamado #1042", "duration_minutes": 30},
        headers=h_admin,
    )
    assert grant.status_code == 201
    grant_id = grant.json()["id"]

    rev = client.post(f"/api/v1/platform/support-access/{grant_id}/revoke", headers=h_admin)
    assert rev.status_code == 200
    assert rev.json()["revoked"] is True

    # Audit trail in Alfa recorded both grant and revocation
    h_a = _login(client, "rh@alfa.example.com", "Alfa@2026!", "empresa-alfa")
    audit = client.get("/api/v1/tenant/audit", headers=h_a).json()
    actions = [ev["action"] for ev in audit]
    assert "support_access.granted" in actions
    assert "support_access.revoked" in actions
