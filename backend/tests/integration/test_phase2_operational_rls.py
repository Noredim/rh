import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.seed import seed_global_catalog, seed_platform_and_demo_tenants


@pytest.fixture(scope="module")
def client():
    seed_global_catalog()
    seed_platform_and_demo_tenants()
    return TestClient(app)


def _login(client: TestClient, email: str, password: str, tenant_slug: str) -> dict[str, str]:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password, "tenant_slug": tenant_slug})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_mtct01_both_tenants_can_register_matricula_001(client):
    """MTCT01: Alfa and Beta can both have an employee with registration_number '001'."""
    h_a = _login(client, "rh@alfa.example.com", "Alfa@2026!", "empresa-alfa")
    h_b = _login(client, "rh@beta.example.com", "Beta@2026!", "empresa-beta")

    r_a = client.post("/api/v1/employees", json={"registration_number": "001", "full_name": "Ana Alfa"}, headers=h_a)
    assert r_a.status_code in (201, 409)

    r_b = client.post("/api/v1/employees", json={"registration_number": "001", "full_name": "Bruno Beta"}, headers=h_b)
    assert r_b.status_code in (201, 409)

    emps_a = client.get("/api/v1/employees", headers=h_a).json()
    emps_b = client.get("/api/v1/employees", headers=h_b).json()
    assert any(e["full_name"] == "Ana Alfa" for e in emps_a)
    assert not any(e["full_name"] == "Bruno Beta" for e in emps_a)
    assert any(e["full_name"] == "Bruno Beta" for e in emps_b)


def test_mtct09_mtct14_solver_publish_export_isolated(client):
    """MTCT09 & MTCT14: Optimization job, publish, and export in Alfa are invisible to Beta."""
    h_a = _login(client, "rh@alfa.example.com", "Alfa@2026!", "empresa-alfa")
    h_b = _login(client, "rh@beta.example.com", "Beta@2026!", "empresa-beta")

    # Ensure Alfa has 2 employees, 1 shift, 1 demand
    client.post("/api/v1/employees", json={"registration_number": "002", "full_name": "Carlos Alfa"}, headers=h_a)
    s_res = client.post(
        "/api/v1/shifts",
        json={
            "code": "ADM_M",
            "name": "Administrativo Manhã",
            "start_time": "08:00",
            "end_time": "17:00",
            "break_start": "12:00",
            "break_end": "13:00",
        },
        headers=h_a,
    )
    if s_res.status_code == 201:
        shift_id = s_res.json()["id"]
        client.post("/api/v1/demand", json={"shift_template_id": shift_id, "required_headcount": 1}, headers=h_a)

    opt = client.post(
        "/api/v1/optimization-jobs",
        json={"plan_name": "Escala Alfa Maio", "period_start": "2027-05-03", "period_end": "2027-05-07"},
        headers=h_a,
    )
    assert opt.status_code == 201, opt.text
    opt_data = opt.json()
    assert opt_data["status"] in ("OPTIMAL", "FEASIBLE")
    plan_id = opt_data["plan_id"]

    # Publish atomically
    pub = client.post(f"/api/v1/plans/{plan_id}/publish", headers=h_a)
    assert pub.status_code == 200
    assert pub.json()["status"] == "published"

    # Export CSV in Alfa succeeds
    exp_a = client.get(f"/api/v1/exports/{plan_id}?fmt=csv", headers=h_a)
    assert exp_a.status_code == 200
    assert "registration_number" in exp_a.text
    assert "Bruno Beta" not in exp_a.text

    # Beta cannot access Alfa's optimization job, plan, or export
    assert client.get(f"/api/v1/optimization-jobs/{opt_data['id']}", headers=h_b).status_code == 404
    assert client.get(f"/api/v1/plans/{plan_id}", headers=h_b).status_code == 404
    assert client.get(f"/api/v1/exports/{plan_id}?fmt=csv", headers=h_b).status_code == 404


def test_rf013_staffing_and_rf023_csv_import_preview(client):
    h_a = _login(client, "rh@alfa.example.com", "Alfa@2026!", "empresa-alfa")
    est = client.post(
        "/api/v1/staffing/estimate",
        json={"posts_per_day": 10, "operation_days_per_week": 7, "work_days_per_employee_week": 5, "absenteeism_margin_percent": 10},
        headers=h_a,
    )
    assert est.status_code == 200
    assert est.json()["theoretical_minimum_headcount"] == 14

    imp = client.post(
        "/api/v1/imports",
        json={"csv_content": "registration_number,work_date,shift_code\n001,2027-05-03,ADM_M\n999,bad-date,UNKNOWN\n"},
        headers=h_a,
    )
    assert imp.status_code == 200
    assert imp.json()["accepted_count"] == 1
    assert imp.json()["rejected_count"] == 1


def test_rf013_smart_staffing_12x36_single_and_24h(client):
    h_a = _login(client, "rh@alfa.example.com", "Alfa@2026!", "empresa-alfa")

    r_12h = client.post(
        "/api/v1/staffing/estimate",
        json={"posts_per_day": 2, "operation_days_per_week": 7, "regime_type": "12x36", "coverage_mode": "single_shift"},
        headers=h_a,
    )
    assert r_12h.status_code == 200
    assert r_12h.json()["theoretical_minimum_headcount"] == 4

    r_24h = client.post(
        "/api/v1/staffing/estimate",
        json={"posts_per_day": 2, "operation_days_per_week": 7, "regime_type": "12x36", "coverage_mode": "24h"},
        headers=h_a,
    )
    assert r_24h.status_code == 200
    assert r_24h.json()["theoretical_minimum_headcount"] == 8


def test_rf014_apply_model_to_staff_with_vacation_skip_and_rls(client):
    h_a = _login(client, "rh@alfa.example.com", "Alfa@2026!", "empresa-alfa")
    h_b = _login(client, "rh@beta.example.com", "Beta@2026!", "empresa-beta")

    models_a = client.get("/api/v1/models", headers=h_a).json()
    model_id = models_a[0]["id"]

    emp_res = client.post(
        "/api/v1/employees",
        json={"registration_number": "RF14", "full_name": "Eduardo Modelo"},
        headers=h_a,
    )
    if emp_res.status_code == 201:
        emp_id = emp_res.json()["id"]
    else:
        emps = client.get("/api/v1/employees", headers=h_a).json()
        emp_id = next(e["id"] for e in emps if e["registration_number"] == "RF14")

    # Add 2-day vacation (Monday + Tuesday)
    ab_res = client.post(
        f"/api/v1/employees/{emp_id}/absences",
        json={"absence_type": "VACATION", "start_date": "2027-07-05", "end_date": "2027-07-06"},
        headers=h_a,
    )
    assert ab_res.status_code == 201

    apply_res = client.post(
        "/api/v1/plans/apply-model",
        json={
            "model_id": model_id,
            "plan_name": "Escala Direta RF014",
            "period_start": "2027-07-05",
            "period_end": "2027-07-11",
            "allocations": [{"employee_id": emp_id, "phase_offset_days": 0}],
        },
        headers=h_a,
    )
    assert apply_res.status_code == 201, apply_res.text
    data = apply_res.json()
    assert data["skipped_absence_days"] == 2
    assert data["assignments_count"] == 3  # Wed, Thu, Fri

    # Alfa sees matrix data; Beta gets 404
    det_a = client.get(f"/api/v1/plans/{data['plan_id']}", headers=h_a)
    assert det_a.status_code == 200
    assert len(det_a.json()["employees"]) >= 1
    assert client.get(f"/api/v1/plans/{data['plan_id']}", headers=h_b).status_code == 404
