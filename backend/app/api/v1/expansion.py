from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.core.database import system_session, tenant_session
from app.domain.payroll.calculator import IndicativePayrollInput, compute_indicative_payroll
from app.persistence.models.operational import (
    Assignment,
    Employee,
    TimeBankLedger,
    TimeRecord,
)
from app.persistence.models.saas import SupportAccessGrant, Tenant
from app.security.dependencies import (
    AuthenticatedUser,
    TenantContext,
    require_permission,
    require_platform_admin,
)
from app.services.audit_service import record_audit_event

router = APIRouter(tags=["expansion"])


class CreateTimeBankEntryRequest(BaseModel):
    employee_id: UUID
    entry_date: date
    entry_type: str = Field(pattern="^(CREDIT|DEBIT|EXPIRATION)$")
    minutes: int = Field(gt=0)
    agreement_code: str = ""
    expires_at: date | None = None
    notes: str = ""


class CreateTimeRecordRequest(BaseModel):
    employee_id: UUID
    work_date: date
    clock_in: str
    clock_out: str
    effective_minutes: int = Field(ge=0)
    night_minutes: int = Field(ge=0, default=0)


class PayrollEstimateRequest(BaseModel):
    reference_date: date
    base_salary_brl: Decimal
    contractual_divisor: int | None = None
    overtime_50_minutes: int = Field(ge=0, default=0)
    overtime_100_minutes: int = Field(ge=0, default=0)
    night_physical_seconds: int = Field(ge=0, default=0)


class SupportGrantRequest(BaseModel):
    tenant_id: UUID
    reason: str = Field(min_length=5)
    duration_minutes: int = Field(ge=5, le=240, default=30)


@router.get("/time-bank/{employee_id}")
def get_employee_time_bank(
    employee_id: UUID,
    ctx: TenantContext = Depends(require_permission("models:read")),
) -> dict[str, object]:
    with tenant_session(ctx.tenant_id) as session:
        emp = session.get(Employee, employee_id)
        if not emp:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Funcionário não encontrado.")
        entries = session.execute(
            select(TimeBankLedger)
            .where(TimeBankLedger.employee_id == employee_id)
            .order_by(TimeBankLedger.entry_date.desc())
        ).scalars().all()
        balance_min = 0
        for e in entries:
            if e.entry_type == "CREDIT":
                balance_min += e.minutes
            else:
                balance_min -= e.minutes
        return {
            "employee_id": str(employee_id),
            "balance_minutes": balance_min,
            "balance_hours": round(balance_min / 60, 2),
            "entries": [
                {
                    "id": str(e.id),
                    "entry_date": e.entry_date.isoformat(),
                    "entry_type": e.entry_type,
                    "minutes": e.minutes,
                    "agreement_code": e.agreement_code,
                    "expires_at": e.expires_at.isoformat() if e.expires_at else None,
                    "notes": e.notes,
                }
                for e in entries
            ],
        }


@router.post("/time-bank", status_code=status.HTTP_201_CREATED)
def add_time_bank_entry(
    body: CreateTimeBankEntryRequest,
    ctx: TenantContext = Depends(require_permission("models:write")),
) -> dict[str, object]:
    with tenant_session(ctx.tenant_id) as session:
        emp = session.get(Employee, body.employee_id)
        if not emp:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Funcionário não encontrado.")
        entry = TimeBankLedger(
            tenant_id=ctx.tenant_id,
            employee_id=body.employee_id,
            entry_date=body.entry_date,
            entry_type=body.entry_type,
            minutes=body.minutes,
            agreement_code=body.agreement_code,
            expires_at=body.expires_at,
            notes=body.notes,
        )
        session.add(entry)
        session.flush()
        record_audit_event(
            session,
            tenant_id=ctx.tenant_id,
            actor_user_id=ctx.user.id,
            action="time_bank.entry_created",
            resource_type="time_bank_ledger",
            resource_id=str(entry.id),
            details={"entry_type": body.entry_type, "minutes": body.minutes},
        )
        return {"id": str(entry.id), "entry_type": entry.entry_type, "minutes": entry.minutes}


@router.get("/time-records")
def list_time_records(ctx: TenantContext = Depends(require_permission("models:read"))) -> list[dict[str, object]]:
    with tenant_session(ctx.tenant_id) as session:
        rows = session.execute(select(TimeRecord).order_by(TimeRecord.work_date.desc())).scalars().all()
        return [
            {
                "id": str(r.id),
                "employee_id": str(r.employee_id),
                "work_date": r.work_date.isoformat(),
                "clock_in": r.clock_in,
                "clock_out": r.clock_out,
                "effective_minutes": r.effective_minutes,
                "night_minutes": r.night_minutes,
            }
            for r in rows
        ]


@router.post("/time-records", status_code=status.HTTP_201_CREATED)
def create_time_record(
    body: CreateTimeRecordRequest,
    ctx: TenantContext = Depends(require_permission("models:write")),
) -> dict[str, object]:
    with tenant_session(ctx.tenant_id) as session:
        emp = session.get(Employee, body.employee_id)
        if not emp:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Funcionário não encontrado.")
        rec = TimeRecord(
            tenant_id=ctx.tenant_id,
            employee_id=body.employee_id,
            work_date=body.work_date,
            clock_in=body.clock_in,
            clock_out=body.clock_out,
            effective_minutes=body.effective_minutes,
            night_minutes=body.night_minutes,
        )
        session.add(rec)
        session.flush()
        return {"id": str(rec.id), "effective_minutes": rec.effective_minutes}


@router.post("/payroll/estimate")
def estimate_payroll(
    body: PayrollEstimateRequest,
    _ctx: TenantContext = Depends(require_permission("models:read")),
) -> dict[str, object]:
    res = compute_indicative_payroll(
        IndicativePayrollInput(
            reference_date=body.reference_date,
            base_salary_brl=body.base_salary_brl,
            contractual_divisor=body.contractual_divisor,
            overtime_50_minutes=body.overtime_50_minutes,
            overtime_100_minutes=body.overtime_100_minutes,
            night_physical_seconds=body.night_physical_seconds,
        )
    )
    return {
        "effective_divisor": res.effective_divisor,
        "hourly_rate_brl": str(res.hourly_rate_brl),
        "overtime_50_brl": str(res.overtime_50_brl),
        "overtime_100_brl": str(res.overtime_100_brl),
        "night_equivalent_hours": str(res.night_equivalent_hours),
        "night_premium_brl": str(res.night_premium_brl),
        "total_gross_estimated_brl": str(res.total_gross_estimated_brl),
        "disclaimer": res.disclaimer,
    }


@router.get("/reports/planned-vs-actual")
def planned_vs_actual_report(
    ctx: TenantContext = Depends(require_permission("models:read")),
) -> dict[str, object]:
    """RF024: Compare planned assignments vs actual time records and time bank."""
    with tenant_session(ctx.tenant_id) as session:
        assigns = session.execute(select(Assignment)).scalars().all()
        records = session.execute(select(TimeRecord)).scalars().all()
        ledgers = session.execute(select(TimeBankLedger)).scalars().all()

        planned_days = len(assigns)
        actual_days = len(records)
        actual_minutes = sum(r.effective_minutes for r in records)
        actual_night_minutes = sum(r.night_minutes for r in records)
        bank_balance = sum(e.minutes if e.entry_type == "CREDIT" else -e.minutes for e in ledgers)

        return {
            "planned_shifts_count": planned_days,
            "actual_records_count": actual_days,
            "actual_effective_hours": round(actual_minutes / 60, 2),
            "actual_night_hours": round(actual_night_minutes / 60, 2),
            "time_bank_net_minutes": bank_balance,
            "deviation_shifts": actual_days - planned_days,
        }


@router.post("/platform/support-access", status_code=status.HTTP_201_CREATED)
def grant_support_access(
    body: SupportGrantRequest,
    admin: AuthenticatedUser = Depends(require_platform_admin),
) -> dict[str, object]:
    """MT017 / MTCT17: Audited, temporary, justified support access grant."""
    with system_session(bypass_rls=True) as session:
        tenant = session.get(Tenant, body.tenant_id)
        if not tenant:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant não encontrado.")
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=body.duration_minutes)
        grant = SupportAccessGrant(
            tenant_id=body.tenant_id,
            support_user_id=admin.id,
            reason=body.reason,
            expires_at=expires_at,
        )
        session.add(grant)
        session.flush()
        grant_id = grant.id

    with tenant_session(body.tenant_id) as tsession:
        record_audit_event(
            tsession,
            tenant_id=body.tenant_id,
            actor_user_id=admin.id,
            action="support_access.granted",
            resource_type="support_access_grant",
            resource_id=str(grant_id),
            details={"reason": body.reason, "expires_at": expires_at.isoformat()},
        )
    return {"id": str(grant_id), "tenant_id": str(body.tenant_id), "expires_at": expires_at.isoformat()}


@router.post("/platform/support-access/{grant_id}/revoke")
def revoke_support_access(
    grant_id: UUID,
    admin: AuthenticatedUser = Depends(require_platform_admin),
) -> dict[str, object]:
    with system_session(bypass_rls=True) as session:
        grant = session.get(SupportAccessGrant, grant_id)
        if not grant:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Concessão não encontrada.")
        grant.revoked_at = datetime.now(timezone.utc)
        tid = grant.tenant_id

    with tenant_session(tid) as tsession:
        record_audit_event(
            tsession,
            tenant_id=tid,
            actor_user_id=admin.id,
            action="support_access.revoked",
            resource_type="support_access_grant",
            resource_id=str(grant_id),
        )
    return {"id": str(grant_id), "revoked": True}
