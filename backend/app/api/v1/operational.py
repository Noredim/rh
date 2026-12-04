import math
from datetime import date, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.core.database import tenant_session
from app.persistence.models.operational import (
    Absence,
    CollectiveAgreement,
    DemandSlot,
    Employee,
    ShiftTemplate,
)
from app.security.dependencies import TenantContext, require_permission
from app.services.audit_service import record_audit_event

router = APIRouter(tags=["operational"])


class CreateEmployeeRequest(BaseModel):
    registration_number: str
    full_name: str
    role_title: str = "Operador"
    legal_profile_code: str = "CLT_URBAN_GENERAL"
    contractual_weekly_minutes: int = 2400
    unit_id: UUID | None = None
    sector_id: UUID | None = None
    skills: list[str] = Field(default_factory=list)


class CreateAbsenceRequest(BaseModel):
    absence_type: str = "VACATION"
    start_date: date
    end_date: date
    notes: str = ""


class CreateShiftRequest(BaseModel):
    code: str
    name: str
    start_time: str
    end_time: str
    end_day_offset: int = 0
    break_start: str | None = None
    break_end: str | None = None
    break_day_offset: int = 0
    is_12x36: bool = False


class CreateDemandRequest(BaseModel):
    shift_template_id: UUID
    unit_id: UUID | None = None
    weekday: int | None = None
    required_headcount: int = Field(ge=1, default=1)
    required_skill: str | None = None


class CreateAgreementRequest(BaseModel):
    code: str
    title: str
    union_name: str = ""
    valid_from: date
    valid_to: date
    allows_12x36: bool = False
    allows_overtime_comp: bool = False
    min_break_minutes: int = 60
    is_approved: bool = True


class StaffingEstimateRequest(BaseModel):
    posts_per_day: int = Field(ge=1)
    operation_days_per_week: int = Field(ge=1, le=7, default=7)
    regime_type: str = Field(default="5x2", pattern="^(5x2|6x1|12x36|custom)$")
    coverage_mode: str = Field(default="single_shift", pattern="^(single_shift|24h)$")
    work_days_per_employee_week: float | None = Field(default=None, ge=1.0, le=6.0)
    absenteeism_margin_percent: float = Field(ge=0.0, le=50.0, default=10.0)


@router.get("/employees")
def list_employees(ctx: TenantContext = Depends(require_permission("models:read"))) -> list[dict[str, object]]:
    with tenant_session(ctx.tenant_id) as session:
        rows = session.execute(select(Employee).order_by(Employee.registration_number)).scalars().all()
        return [
            {
                "id": str(e.id),
                "registration_number": e.registration_number,
                "full_name": e.full_name,
                "role_title": e.role_title,
                "legal_profile_code": e.legal_profile_code,
                "contractual_weekly_minutes": e.contractual_weekly_minutes,
                "skills": e.skills_json,
                "is_active": e.is_active,
            }
            for e in rows
        ]


@router.post("/employees", status_code=status.HTTP_201_CREATED)
def create_employee(
    body: CreateEmployeeRequest,
    ctx: TenantContext = Depends(require_permission("models:write")),
) -> dict[str, object]:
    with tenant_session(ctx.tenant_id) as session:
        dup = session.execute(
            select(Employee).where(Employee.registration_number == body.registration_number)
        ).scalar_one_or_none()
        if dup:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Matrícula já cadastrada nesta empresa.")
        emp = Employee(
            tenant_id=ctx.tenant_id,
            registration_number=body.registration_number,
            full_name=body.full_name,
            role_title=body.role_title,
            legal_profile_code=body.legal_profile_code,
            contractual_weekly_minutes=body.contractual_weekly_minutes,
            unit_id=body.unit_id,
            sector_id=body.sector_id,
            skills_json=body.skills,
        )
        session.add(emp)
        session.flush()
        record_audit_event(
            session,
            tenant_id=ctx.tenant_id,
            actor_user_id=ctx.user.id,
            action="employee.created",
            resource_type="employee",
            resource_id=str(emp.id),
        )
        return {"id": str(emp.id), "registration_number": emp.registration_number, "full_name": emp.full_name}


@router.get("/employees/{employee_id}/absences")
def list_employee_absences(
    employee_id: UUID,
    ctx: TenantContext = Depends(require_permission("models:read")),
) -> list[dict[str, object]]:
    with tenant_session(ctx.tenant_id) as session:
        rows = session.execute(select(Absence).where(Absence.employee_id == employee_id)).scalars().all()
        return [
            {
                "id": str(a.id),
                "absence_type": a.absence_type,
                "start_date": a.start_date.isoformat(),
                "end_date": a.end_date.isoformat(),
                "notes": a.notes,
            }
            for a in rows
        ]


@router.post("/employees/{employee_id}/absences", status_code=status.HTTP_201_CREATED)
def create_employee_absence(
    employee_id: UUID,
    body: CreateAbsenceRequest,
    ctx: TenantContext = Depends(require_permission("models:write")),
) -> dict[str, object]:
    if body.end_date < body.start_date:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Data final anterior à inicial.")
    with tenant_session(ctx.tenant_id) as session:
        emp = session.get(Employee, employee_id)
        if not emp:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Funcionário não encontrado.")
        ab = Absence(
            tenant_id=ctx.tenant_id,
            employee_id=employee_id,
            absence_type=body.absence_type,
            start_date=body.start_date,
            end_date=body.end_date,
            notes=body.notes,
        )
        session.add(ab)
        session.flush()

        warnings: list[str] = []
        if body.absence_type == "VACATION":
            # CLT art. 134 §3: vacation cannot start within 2 days preceding DSR (Sunday) or holiday
            d1 = body.start_date + timedelta(days=1)
            d2 = body.start_date + timedelta(days=2)
            if body.start_date.weekday() == 6 or d1.weekday() == 6 or d2.weekday() == 6:
                warnings.append("Alerta CLT art. 134 §3º: início das férias no período de 2 dias que antecedem o domingo/DSR.")

        return {"id": str(ab.id), "warnings": warnings}


@router.get("/shifts")
def list_shifts(ctx: TenantContext = Depends(require_permission("models:read"))) -> list[dict[str, object]]:
    with tenant_session(ctx.tenant_id) as session:
        rows = session.execute(select(ShiftTemplate).order_by(ShiftTemplate.code)).scalars().all()
        return [
            {
                "id": str(s.id),
                "code": s.code,
                "name": s.name,
                "start_time": s.start_time,
                "end_time": s.end_time,
                "end_day_offset": s.end_day_offset,
                "break_start": s.break_start,
                "break_end": s.break_end,
                "is_12x36": s.is_12x36,
            }
            for s in rows
        ]


@router.post("/shifts", status_code=status.HTTP_201_CREATED)
def create_shift(
    body: CreateShiftRequest,
    ctx: TenantContext = Depends(require_permission("models:write")),
) -> dict[str, object]:
    with tenant_session(ctx.tenant_id) as session:
        dup = session.execute(select(ShiftTemplate).where(ShiftTemplate.code == body.code)).scalar_one_or_none()
        if dup:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Código de turno já existe.")
        sh = ShiftTemplate(
            tenant_id=ctx.tenant_id,
            code=body.code,
            name=body.name,
            start_time=body.start_time,
            end_time=body.end_time,
            end_day_offset=body.end_day_offset,
            break_start=body.break_start,
            break_end=body.break_end,
            break_day_offset=body.break_day_offset,
            is_12x36=body.is_12x36,
        )
        session.add(sh)
        session.flush()
        return {"id": str(sh.id), "code": sh.code, "name": sh.name}


@router.get("/demand")
def list_demand(ctx: TenantContext = Depends(require_permission("models:read"))) -> list[dict[str, object]]:
    with tenant_session(ctx.tenant_id) as session:
        rows = session.execute(select(DemandSlot)).scalars().all()
        return [
            {
                "id": str(d.id),
                "shift_template_id": str(d.shift_template_id),
                "unit_id": str(d.unit_id) if d.unit_id else None,
                "weekday": d.weekday,
                "required_headcount": d.required_headcount,
                "required_skill": d.required_skill,
            }
            for d in rows
        ]


@router.post("/demand", status_code=status.HTTP_201_CREATED)
def create_demand(
    body: CreateDemandRequest,
    ctx: TenantContext = Depends(require_permission("models:write")),
) -> dict[str, object]:
    with tenant_session(ctx.tenant_id) as session:
        shift = session.get(ShiftTemplate, body.shift_template_id)
        if not shift:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Turno não encontrado neste tenant.")
        slot = DemandSlot(
            tenant_id=ctx.tenant_id,
            unit_id=body.unit_id,
            shift_template_id=body.shift_template_id,
            weekday=body.weekday,
            required_headcount=body.required_headcount,
            required_skill=body.required_skill,
        )
        session.add(slot)
        session.flush()
        return {"id": str(slot.id), "required_headcount": slot.required_headcount}


@router.get("/agreements")
def list_agreements(ctx: TenantContext = Depends(require_permission("models:read"))) -> list[dict[str, object]]:
    with tenant_session(ctx.tenant_id) as session:
        rows = session.execute(select(CollectiveAgreement).order_by(CollectiveAgreement.valid_to.desc())).scalars().all()
        today = date.today()
        return [
            {
                "id": str(a.id),
                "code": a.code,
                "title": a.title,
                "union_name": a.union_name,
                "valid_from": a.valid_from.isoformat(),
                "valid_to": a.valid_to.isoformat(),
                "is_expired": a.valid_to < today,
                "allows_12x36": a.allows_12x36,
                "allows_overtime_comp": a.allows_overtime_comp,
                "is_approved": a.is_approved,
            }
            for a in rows
        ]


@router.post("/agreements", status_code=status.HTTP_201_CREATED)
def create_agreement(
    body: CreateAgreementRequest,
    ctx: TenantContext = Depends(require_permission("models:write")),
) -> dict[str, object]:
    with tenant_session(ctx.tenant_id) as session:
        ag = CollectiveAgreement(
            tenant_id=ctx.tenant_id,
            code=body.code,
            title=body.title,
            union_name=body.union_name,
            valid_from=body.valid_from,
            valid_to=body.valid_to,
            allows_12x36=body.allows_12x36,
            allows_overtime_comp=body.allows_overtime_comp,
            min_break_minutes=body.min_break_minutes,
            is_approved=body.is_approved,
        )
        session.add(ag)
        session.flush()
        return {"id": str(ag.id), "code": ag.code}


@router.post("/staffing/estimate")
def estimate_staffing(
    body: StaffingEstimateRequest,
    _ctx: TenantContext = Depends(require_permission("models:read")),
) -> dict[str, object]:
    """RF013: Intuitive staffing estimate supporting 5x2, 6x1, 12x36, and 24h coverage."""
    regime_map = {"5x2": 5.0, "6x1": 6.0, "12x36": 3.5}
    if body.regime_type == "custom":
        emp_days = body.work_days_per_employee_week or 5.0
    else:
        emp_days = body.work_days_per_employee_week or regime_map[body.regime_type]

    turns_per_post = 2 if body.coverage_mode == "24h" else 1
    effective_posts = body.posts_per_day * turns_per_post
    weekly_post_days = effective_posts * body.operation_days_per_week
    theoretical_exact = weekly_post_days / emp_days
    theoretical_ceil = math.ceil(theoretical_exact)
    with_margin = math.ceil(theoretical_exact * (1.0 + body.absenteeism_margin_percent / 100.0))

    explanation = ""
    if body.regime_type == "12x36":
        if body.coverage_mode == "24h":
            explanation = (
                f"Para {body.posts_per_day} posto(s) 24h (Dia + Noite) em 12x36, cada posto precisa de 4 pessoas "
                f"(2 de dia + 2 de noite em turmas alternadas). Mínimo teórico: {theoretical_ceil} pessoas."
            )
        else:
            explanation = (
                f"Para {body.posts_per_day} posto(s) de 12h em 12x36, cada posto precisa de 2 pessoas "
                f"(Turma A dia sim, Turma B dia não — média de 3,5 plantões/semana). Mínimo teórico: {theoretical_ceil} pessoas."
            )
    else:
        explanation = (
            f"Regime {body.regime_type} ({emp_days} jornadas/semana por pessoa) para {effective_posts} turno(s)/dia "
            f"em {body.operation_days_per_week} dias/semana."
        )

    premises = [
        explanation,
        f"{effective_posts} turno(s)/dia × {body.operation_days_per_week} dias/semana = {weekly_post_days} jornadas semanais necessárias.",
        "O mínimo teórico NÃO constitui prova de viabilidade legal: folgas dominicais, interjornadas e qualificações devem ser validados pelo solver CP-SAT.",
    ]
    if body.regime_type == "12x36":
        premises.append(
            "Atenção 12x36: em meses de 31 dias (16 plantões), a média semanal pode superar o teto legal, exigindo folguista ou acordo coletivo (RN036C)."
        )

    return {
        "regime_type": body.regime_type,
        "coverage_mode": body.coverage_mode,
        "weekly_post_days": weekly_post_days,
        "theoretical_exact": round(theoretical_exact, 2),
        "theoretical_minimum_headcount": theoretical_ceil,
        "recommended_with_absenteeism_margin": with_margin,
        "absenteeism_margin_percent": body.absenteeism_margin_percent,
        "explanation": explanation,
        "premises": premises,
    }
