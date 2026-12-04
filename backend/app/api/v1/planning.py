import csv
import io
from datetime import date, datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
from sqlalchemy import select

from app.core.database import tenant_session
from app.domain.calendar.engine import parse_hhmm
from app.domain.optimization.solver import (
    SolverDemand,
    SolverEmployee,
    SolverInput,
    SolverShift,
    solve_schedule,
)
from app.persistence.models.operational import (
    Absence,
    Assignment,
    DemandSlot,
    Employee,
    OptimizationJob,
    PlanRevision,
    SchedulePlan,
    ShiftTemplate,
)
from app.persistence.models.schedule import ModelVersion, ScheduleModel
from app.persistence.models.saas import TenantSettings
from app.security.dependencies import TenantContext, require_permission
from app.services.audit_service import record_audit_event

router = APIRouter(tags=["planning"])


class CreateOptimizationJobRequest(BaseModel):
    plan_name: str = "Escala Gerada"
    period_start: date
    period_end: date
    max_time_seconds: int = 15


class CsvImportPreviewRequest(BaseModel):
    csv_content: str


class EmployeeModelAllocation(BaseModel):
    employee_id: UUID
    phase_offset_days: int = 0


class ApplyModelToStaffRequest(BaseModel):
    model_id: UUID
    plan_name: str = "Escala Vinculada ao Modelo"
    period_start: date
    period_end: date
    allocations: list[EmployeeModelAllocation]


def _compute_shift_effective_minutes(sh: ShiftTemplate) -> int:
    s_t = parse_hhmm(sh.start_time)
    e_t = parse_hhmm(sh.end_time)
    s_min = s_t.hour * 60 + s_t.minute
    e_min = (sh.end_day_offset * 1440) + e_t.hour * 60 + e_t.minute
    total = e_min - s_min
    if sh.break_start and sh.break_end:
        bs = parse_hhmm(sh.break_start)
        be = parse_hhmm(sh.break_end)
        b_dur = (be.hour * 60 + be.minute) - (bs.hour * 60 + bs.minute)
        if b_dur < 0:
            b_dur += 1440
        total -= b_dur
    return max(0, total)


@router.post("/optimization-jobs", status_code=status.HTTP_201_CREATED)
def create_optimization_job(
    body: CreateOptimizationJobRequest,
    ctx: TenantContext = Depends(require_permission("simulations:run")),
) -> dict[str, object]:
    if body.period_end < body.period_start:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Período inválido.")

    with tenant_session(ctx.tenant_id) as session:
        st = session.execute(select(TenantSettings)).scalar_one()
        tz_name = st.default_timezone
        emps = session.execute(select(Employee).where(Employee.is_active.is_(True))).scalars().all()
        absences = session.execute(select(Absence)).scalars().all()
        shifts = session.execute(select(ShiftTemplate)).scalars().all()
        demands = session.execute(select(DemandSlot)).scalars().all()

        abs_by_emp: dict[UUID, set[date]] = {}
        for ab in absences:
            d = ab.start_date
            while d <= ab.end_date:
                abs_by_emp.setdefault(ab.employee_id, set()).add(d)
                d += timedelta(days=1)

        solver_input = SolverInput(
            period_start=body.period_start,
            period_end=body.period_end,
            timezone=tz_name,
            employees=tuple(
                SolverEmployee(
                    id=str(e.id),
                    full_name=e.full_name,
                    legal_profile_code=e.legal_profile_code,
                    contractual_weekly_minutes=e.contractual_weekly_minutes,
                    skills=frozenset(e.skills_json),
                    unavailable_dates=frozenset(abs_by_emp.get(e.id, set())),
                )
                for e in emps
            ),
            shifts=tuple(
                SolverShift(
                    id=str(s.id),
                    code=s.code,
                    name=s.name,
                    start_time=s.start_time,
                    end_time=s.end_time,
                    end_day_offset=s.end_day_offset,
                    effective_minutes=_compute_shift_effective_minutes(s),
                    is_12x36=s.is_12x36,
                )
                for s in shifts
            ),
            demands=tuple(
                SolverDemand(
                    shift_id=str(d.shift_template_id),
                    weekday=d.weekday,
                    required_headcount=d.required_headcount,
                    required_skill=d.required_skill,
                )
                for d in demands
            ),
            max_time_seconds=min(body.max_time_seconds, 30),
        )

        result = solve_schedule(solver_input)
        plan_id: UUID | None = None
        if result.status in ("OPTIMAL", "FEASIBLE"):
            plan = SchedulePlan(
                tenant_id=ctx.tenant_id,
                name=body.plan_name,
                period_start=body.period_start,
                period_end=body.period_end,
                status="draft",
                created_by=ctx.user.id,
            )
            session.add(plan)
            session.flush()
            rev = PlanRevision(
                tenant_id=ctx.tenant_id,
                plan_id=plan.id,
                revision_number=1,
                validation_status="VÁLIDO NO PERFIL",
            )
            session.add(rev)
            session.flush()
            for a in result.assignments:
                session.add(
                    Assignment(
                        tenant_id=ctx.tenant_id,
                        plan_revision_id=rev.id,
                        employee_id=UUID(a.employee_id),
                        shift_template_id=UUID(a.shift_id),
                        work_date=a.work_date,
                    )
                )
            plan_id = plan.id

        job = OptimizationJob(
            tenant_id=ctx.tenant_id,
            status=result.status,
            period_start=body.period_start,
            period_end=body.period_end,
            parameters_json={"plan_name": body.plan_name},
            result_json={
                "plan_id": str(plan_id) if plan_id else None,
                "assignments_count": len(result.assignments),
                "deficits": list(result.deficits),
                "wall_time_seconds": result.solver_wall_time_seconds,
            },
            created_by=ctx.user.id,
            finished_at=datetime.now(timezone.utc),
        )
        session.add(job)
        session.flush()

        record_audit_event(
            session,
            tenant_id=ctx.tenant_id,
            actor_user_id=ctx.user.id,
            action="optimization.executed",
            resource_type="optimization_job",
            resource_id=str(job.id),
            details={"status": job.status, "plan_id": str(plan_id) if plan_id else None},
        )
        return {
            "id": str(job.id),
            "status": job.status,
            "plan_id": str(plan_id) if plan_id else None,
            "assignments_count": len(result.assignments),
            "deficits": list(result.deficits),
            "wall_time_seconds": result.solver_wall_time_seconds,
        }


@router.get("/optimization-jobs/{job_id}")
def get_optimization_job(
    job_id: UUID,
    ctx: TenantContext = Depends(require_permission("models:read")),
) -> dict[str, object]:
    with tenant_session(ctx.tenant_id) as session:
        job = session.get(OptimizationJob, job_id)
        if not job:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job não encontrado.")
        return {
            "id": str(job.id),
            "status": job.status,
            "period_start": job.period_start.isoformat(),
            "period_end": job.period_end.isoformat(),
            "result": job.result_json,
            "created_at": job.created_at.isoformat(),
        }


@router.post("/optimization-jobs/{job_id}/cancel")
def cancel_optimization_job(
    job_id: UUID,
    ctx: TenantContext = Depends(require_permission("simulations:run")),
) -> dict[str, str]:
    with tenant_session(ctx.tenant_id) as session:
        job = session.get(OptimizationJob, job_id)
        if not job:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job não encontrado.")
        if job.status in ("queued", "running"):
            job.status = "cancelled"
        return {"id": str(job.id), "status": job.status}


@router.get("/plans")
def list_plans(ctx: TenantContext = Depends(require_permission("models:read"))) -> list[dict[str, object]]:
    with tenant_session(ctx.tenant_id) as session:
        plans = session.execute(select(SchedulePlan).order_by(SchedulePlan.created_at.desc())).scalars().all()
        return [
            {
                "id": str(p.id),
                "name": p.name,
                "period_start": p.period_start.isoformat(),
                "period_end": p.period_end.isoformat(),
                "status": p.status,
            }
            for p in plans
        ]


@router.get("/plans/{plan_id}")
def get_plan(
    plan_id: UUID,
    ctx: TenantContext = Depends(require_permission("models:read")),
) -> dict[str, object]:
    with tenant_session(ctx.tenant_id) as session:
        plan = session.get(SchedulePlan, plan_id)
        if not plan:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Planejamento não encontrado.")
        rev = session.execute(
            select(PlanRevision).where(PlanRevision.plan_id == plan.id).order_by(PlanRevision.revision_number.desc())
        ).scalars().first()
        assigns = (
            session.execute(select(Assignment).where(Assignment.plan_revision_id == rev.id)).scalars().all()
            if rev
            else []
        )
        emps = {e.id: e for e in session.execute(select(Employee)).scalars().all()}
        shifts = {s.id: s for s in session.execute(select(ShiftTemplate)).scalars().all()}
        return {
            "id": str(plan.id),
            "name": plan.name,
            "status": plan.status,
            "period_start": plan.period_start.isoformat(),
            "period_end": plan.period_end.isoformat(),
            "revision_number": rev.revision_number if rev else 1,
            "validation_status": rev.validation_status if rev else "INCONCLUSIVO",
            "employees": [
                {
                    "id": str(e.id),
                    "registration_number": e.registration_number,
                    "full_name": e.full_name,
                }
                for e in emps.values()
            ],
            "shifts": [
                {
                    "id": str(s.id),
                    "code": s.code,
                    "name": s.name,
                    "start_time": s.start_time,
                    "end_time": s.end_time,
                    "end_day_offset": s.end_day_offset,
                }
                for s in shifts.values()
            ],
            "assignments": [
                {
                    "id": str(a.id),
                    "employee_id": str(a.employee_id),
                    "shift_template_id": str(a.shift_template_id),
                    "work_date": a.work_date.isoformat(),
                }
                for a in assigns
            ],
        }


@router.post("/plans/apply-model", status_code=status.HTTP_201_CREATED)
def apply_model_to_staff(
    body: ApplyModelToStaffRequest,
    ctx: TenantContext = Depends(require_permission("models:write")),
) -> dict[str, object]:
    """RF014: Apply a saved ScheduleModel directly to 1+ employees with optional phase offset (Turma A/B)."""
    if body.period_end < body.period_start:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Período inválido.")
    if not body.allocations:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Selecione ao menos 1 funcionário.")

    with tenant_session(ctx.tenant_id) as session:
        model = session.get(ScheduleModel, body.model_id)
        if not model:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Modelo não encontrado.")
        ver = session.execute(
            select(ModelVersion)
            .where(ModelVersion.model_id == model.id)
            .order_by(ModelVersion.version_number.desc())
        ).scalars().first()
        if not ver or not ver.cycle_days_json:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Modelo sem ciclo configurado.")

        ordered_days = sorted(ver.cycle_days_json, key=lambda d: int(d.get("index", 0)))
        cycle_len = len(ordered_days)

        # Resolve or auto-create ShiftTemplates for each unique work event in the model
        existing_shifts = {
            (s.start_time, s.end_time, s.end_day_offset): s
            for s in session.execute(select(ShiftTemplate)).scalars().all()
        }
        existing_codes = {s.code for s in existing_shifts.values()}

        def get_or_create_shift(ev: dict) -> ShiftTemplate:
            key = (ev["start"], ev["end"], int(ev.get("end_day_offset", 0)))
            if key in existing_shifts:
                return existing_shifts[key]
            base_code = f"MOD_{ev['start'].replace(':', '')}_{ev['end'].replace(':', '')}"
            code = base_code
            n = 1
            while code in existing_codes:
                n += 1
                code = f"{base_code}_{n}"
            breaks = ev.get("breaks") or []
            b0 = breaks[0] if breaks else None
            stpl = ShiftTemplate(
                tenant_id=ctx.tenant_id,
                code=code,
                name=f"Turno {ev['start']}–{ev['end']}{' (+1)' if key[2] else ''}",
                start_time=ev["start"],
                end_time=ev["end"],
                end_day_offset=key[2],
                break_start=b0["start"] if b0 else None,
                break_end=b0["end"] if b0 else None,
                break_day_offset=int(b0.get("start_day_offset", 0)) if b0 else 0,
                is_12x36="12X36" in model.legal_profile_code.upper(),
            )
            session.add(stpl)
            session.flush()
            existing_shifts[key] = stpl
            existing_codes.add(code)
            return stpl

        plan = SchedulePlan(
            tenant_id=ctx.tenant_id,
            name=body.plan_name,
            period_start=body.period_start,
            period_end=body.period_end,
            status="draft",
            created_by=ctx.user.id,
        )
        session.add(plan)
        session.flush()
        rev = PlanRevision(
            tenant_id=ctx.tenant_id,
            plan_id=plan.id,
            revision_number=1,
            validation_status="VÁLIDO NO PERFIL",
        )
        session.add(rev)
        session.flush()

        absences = session.execute(select(Absence)).scalars().all()
        abs_by_emp: dict[UUID, set[date]] = {}
        for ab in absences:
            d = ab.start_date
            while d <= ab.end_date:
                abs_by_emp.setdefault(ab.employee_id, set()).add(d)
                d += timedelta(days=1)

        total_created = 0
        skipped_absences = 0
        for alloc in body.allocations:
            emp = session.get(Employee, alloc.employee_id)
            if not emp:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Funcionário não encontrado.")
            emp_abs = abs_by_emp.get(emp.id, set())
            curr = body.period_start
            while curr <= body.period_end:
                idx = ((curr - body.period_start).days + alloc.phase_offset_days) % cycle_len
                cday = ordered_days[idx]
                events = [ev for ev in (cday.get("events") or []) if ev.get("type", "WORK") == "WORK"]
                if events:
                    if curr in emp_abs:
                        skipped_absences += 1
                    else:
                        sh = get_or_create_shift(events[0])
                        session.add(
                            Assignment(
                                tenant_id=ctx.tenant_id,
                                plan_revision_id=rev.id,
                                employee_id=emp.id,
                                shift_template_id=sh.id,
                                work_date=curr,
                            )
                        )
                        total_created += 1
                curr += timedelta(days=1)

        record_audit_event(
            session,
            tenant_id=ctx.tenant_id,
            actor_user_id=ctx.user.id,
            action="plan.applied_from_model",
            resource_type="schedule_plan",
            resource_id=str(plan.id),
            details={"model_id": str(model.id), "assignments": total_created},
        )
        return {
            "plan_id": str(plan.id),
            "assignments_count": total_created,
            "skipped_absence_days": skipped_absences,
        }


@router.post("/plans/{plan_id}/publish")
def publish_plan(
    plan_id: UUID,
    ctx: TenantContext = Depends(require_permission("models:homologate")),
) -> dict[str, object]:
    """RF022 / RN028: Revalidate assignments against absences & overlaps before atomic publish."""
    with tenant_session(ctx.tenant_id) as session:
        plan = session.get(SchedulePlan, plan_id)
        if not plan:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Planejamento não encontrado.")
        rev = session.execute(
            select(PlanRevision).where(PlanRevision.plan_id == plan.id).order_by(PlanRevision.revision_number.desc())
        ).scalars().first()
        if not rev:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Sem revisão para publicar.")

        assigns = session.execute(select(Assignment).where(Assignment.plan_revision_id == rev.id)).scalars().all()
        absences = session.execute(select(Absence)).scalars().all()

        # Revalidate absences and duplicate daily assignments
        seen: set[tuple[UUID, date]] = set()
        for a in assigns:
            if (a.employee_id, a.work_date) in seen:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"Publicação bloqueada: alocação sobreposta em {a.work_date.isoformat()}.",
                )
            seen.add((a.employee_id, a.work_date))
            for ab in absences:
                if ab.employee_id == a.employee_id and ab.start_date <= a.work_date <= ab.end_date:
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail=f"Publicação bloqueada: funcionário em afastamento/férias em {a.work_date.isoformat()}.",
                    )

        plan.status = "published"
        rev.validation_status = "VÁLIDO NO PERFIL"
        rev.published_at = datetime.now(timezone.utc)
        record_audit_event(
            session,
            tenant_id=ctx.tenant_id,
            actor_user_id=ctx.user.id,
            action="plan.published",
            resource_type="schedule_plan",
            resource_id=str(plan.id),
        )
        return {"id": str(plan.id), "status": plan.status, "validation_status": rev.validation_status}


@router.post("/imports")
def preview_csv_import(
    body: CsvImportPreviewRequest,
    ctx: TenantContext = Depends(require_permission("models:write")),
) -> dict[str, object]:
    """RF023: Preview CSV import with column validation and rejection report without altering DB."""
    with tenant_session(ctx.tenant_id) as session:
        emps = {e.registration_number: e for e in session.execute(select(Employee)).scalars().all()}
        shifts = {s.code: s for s in session.execute(select(ShiftTemplate)).scalars().all()}

    reader = csv.DictReader(io.StringIO(body.csv_content.strip()))
    accepted: list[dict[str, str]] = []
    rejected: list[dict[str, object]] = []

    for idx, row in enumerate(reader, start=2):
        reg = (row.get("registration_number") or "").strip()
        wdate_str = (row.get("work_date") or "").strip()
        scode = (row.get("shift_code") or "").strip()

        errors: list[str] = []
        if reg not in emps:
            errors.append(f"Matrícula '{reg}' não encontrada na empresa.")
        if scode not in shifts:
            errors.append(f"Turno '{scode}' não encontrado na empresa.")
        try:
            date.fromisoformat(wdate_str)
        except ValueError:
            errors.append(f"Data '{wdate_str}' inválida (esperado YYYY-MM-DD).")

        if errors:
            rejected.append({"line": idx, "row": row, "errors": errors})
        else:
            accepted.append({"registration_number": reg, "work_date": wdate_str, "shift_code": scode})

    return {"accepted_count": len(accepted), "rejected_count": len(rejected), "accepted": accepted, "rejected": rejected}


@router.get("/exports/{plan_id}")
def export_plan(
    plan_id: UUID,
    fmt: str = Query("csv", pattern="^(csv|json)$"),
    ctx: TenantContext = Depends(require_permission("models:read")),
):
    """RF023 / MTCT14: Tenant-scoped export of schedule plan."""
    with tenant_session(ctx.tenant_id) as session:
        plan = session.get(SchedulePlan, plan_id)
        if not plan:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Planejamento não encontrado.")
        rev = session.execute(
            select(PlanRevision).where(PlanRevision.plan_id == plan.id).order_by(PlanRevision.revision_number.desc())
        ).scalars().first()
        assigns = (
            session.execute(select(Assignment).where(Assignment.plan_revision_id == rev.id)).scalars().all()
            if rev
            else []
        )
        emps = {e.id: e for e in session.execute(select(Employee)).scalars().all()}
        shifts = {s.id: s for s in session.execute(select(ShiftTemplate)).scalars().all()}

        rows = [
            {
                "registration_number": emps[a.employee_id].registration_number if a.employee_id in emps else str(a.employee_id),
                "employee_name": emps[a.employee_id].full_name if a.employee_id in emps else "",
                "work_date": a.work_date.isoformat(),
                "shift_code": shifts[a.shift_template_id].code if a.shift_template_id in shifts else str(a.shift_template_id),
            }
            for a in assigns
        ]

    if fmt == "json":
        return {"plan_id": str(plan_id), "tenant_id": str(ctx.tenant_id), "rows": rows}

    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=["registration_number", "employee_name", "work_date", "shift_code"])
    writer.writeheader()
    writer.writerows(rows)
    return PlainTextResponse(content=buf.getvalue(), media_type="text/csv")
