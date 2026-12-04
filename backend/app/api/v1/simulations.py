from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import tenant_session
from app.core.redis import get_redis_client, public_cache_key
from app.persistence.models.schedule import Finding, ValidationRun
from app.security.dependencies import TenantContext, require_any_permission, require_permission
from app.services.audit_service import record_audit_event
from app.services.simulation_service import SimulationRequest, execute_simulation

router = APIRouter(tags=["simulations"])


def _enforce_public_rate_limit(request: Request) -> None:
    settings = get_settings()
    client_ip = request.client.host if request.client else "unknown"
    key = public_cache_key("ratelimit", client_ip)
    try:
        r = get_redis_client()
        count = r.incr(key)
        if count == 1:
            r.expire(key, 60)
        if count > settings.public_sim_rate_limit_per_min:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Limite de simulações públicas por minuto excedido. Aguarde um instante.",
            )
    except HTTPException:
        raise
    except Exception:
        # Fail open for rate-limit if Redis is temporarily unreachable in unit tests
        pass


@router.post("/simulations/public")
def run_public_simulation(body: SimulationRequest, request: Request) -> dict[str, object]:
    """Anonymous standalone simulation (RF001, MTCT16): no employee_id, no tenant DB access."""
    _enforce_public_rate_limit(request)
    if (body.period.end - body.period.start).days > 740:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Simulação pública limitada a no máximo 740 dias por execução.",
        )
    try:
        return execute_simulation(body)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.post("/simulations")
def run_tenant_simulation(
    body: SimulationRequest,
    ctx: TenantContext = Depends(require_permission("simulations:run")),
) -> dict[str, object]:
    if (body.period.end - body.period.start).days > 740:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Período de simulação não pode exceder 740 dias.",
        )
    try:
        result = execute_simulation(body)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    if body.persist:
        with tenant_session(ctx.tenant_id) as session:
            mv_id = UUID(body.model_version_id) if body.model_version_id else None
            summary_payload = dict(result["totals"])  # type: ignore[arg-type]
            summary_payload["calculation_name"] = body.model.name
            first_work_ev = next(
                (ev for cd in body.model.cycle_days for ev in cd.events if ev.type == "WORK"),
                None,
            )
            if first_work_ev:
                first_br = first_work_ev.breaks[0] if first_work_ev.breaks else None
                summary_payload["shift_summary"] = {
                    "start": first_work_ev.start,
                    "end": first_work_ev.end,
                    "end_day_offset": first_work_ev.end_day_offset,
                    "break_start": first_br.start if first_br else "",
                    "break_end": first_br.end if first_br else "",
                }
            rec = result.get("annual_reconciliation")
            if isinstance(rec, dict):
                summary_payload["reconciliation"] = {
                    "periods_count": rec.get("periods_count", 0),
                    "total_days": rec.get("total_days", 0),
                    "total_cap_seconds": rec.get("total_cap_seconds", 0),
                    "total_cap_formatted": rec.get("total_cap_formatted", "0h00m"),
                    "total_positive_seconds": rec.get("total_positive_seconds", 0),
                    "total_positive_formatted": rec.get("total_positive_formatted", "0h00m"),
                    "total_negative_seconds": rec.get("total_negative_seconds", 0),
                    "total_negative_formatted": rec.get("total_negative_formatted", "0h00m"),
                    "net_balance_seconds": rec.get("net_balance_seconds", 0),
                    "net_balance_formatted": rec.get("net_balance_formatted", "0h00m"),
                    "reconciliation_status": rec.get("reconciliation_status", "EQUILIBRADO"),
                }
            vrun = ValidationRun(
                tenant_id=ctx.tenant_id,
                model_version_id=mv_id,
                input_hash=str(result["input_hash"]),
                period_start=body.period.start,
                period_end=body.period.end,
                legal_profile_code=str(result["legal_profile_code"]),
                rule_set_version=str(result["ruleset_version"]),
                status=str(result["status"]),
                summary_json=summary_payload,
                assumptions_json=result["assumptions"],  # type: ignore[arg-type]
                created_by=ctx.user.id,
            )
            session.add(vrun)
            session.flush()
            for f in result["findings"]:  # type: ignore[attr-defined]
                from datetime import date
                occ = date.fromisoformat(f["occurrence_date"]) if f["occurrence_date"] else None
                session.add(
                    Finding(
                        tenant_id=ctx.tenant_id,
                        validation_run_id=vrun.id,
                        rule_code=f["rule_code"],
                        rule_version=f["rule_version"],
                        legal_basis=f["legal_basis"],
                        occurrence_date=occ,
                        limit_value=f["limit_value"],
                        observed_value=f["observed_value"],
                        difference_value=f["difference_value"],
                        severity=f["severity"],
                        status_impact=f["status_impact"],
                        message=f["message"],
                        suggestion=f["suggestion"],
                    )
                )
            record_audit_event(
                session,
                tenant_id=ctx.tenant_id,
                actor_user_id=ctx.user.id,
                action="simulation.persisted",
                resource_type="validation_run",
                resource_id=str(vrun.id),
                details={"status": vrun.status, "input_hash": vrun.input_hash},
            )
            result["validation_run_id"] = str(vrun.id)

    return result


@router.get("/validations")
def list_validation_runs(
    ctx: TenantContext = Depends(require_any_permission("models:read", "simulations:read")),
) -> list[dict[str, object]]:
    with tenant_session(ctx.tenant_id) as session:
        runs = session.execute(select(ValidationRun).order_by(ValidationRun.created_at.desc()).limit(50)).scalars().all()
        return [
            {
                "id": str(r.id),
                "calculation_name": r.summary_json.get("calculation_name") or f"Simulação {r.period_start.isoformat()}",
                "status": r.status,
                "period_start": r.period_start.isoformat(),
                "period_end": r.period_end.isoformat(),
                "legal_profile_code": r.legal_profile_code,
                "rule_set_version": r.rule_set_version,
                "totals": r.summary_json,
                "created_at": r.created_at.isoformat(),
            }
            for r in runs
        ]


@router.get("/validations/compare")
def compare_validation_runs(
    run_a: UUID = Query(...),
    run_b: UUID = Query(...),
    ctx: TenantContext = Depends(require_any_permission("models:read", "simulations:read")),
) -> dict[str, object]:
    """Compare two saved validation runs (cálculos) strictly within the tenant's RLS context."""
    with tenant_session(ctx.tenant_id) as session:
        a = session.get(ValidationRun, run_a)
        b = session.get(ValidationRun, run_b)
        if not a or not b:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Um ou ambos os cálculos não foram encontrados.")
        findings_a = session.execute(select(Finding).where(Finding.validation_run_id == a.id)).scalars().all()
        findings_b = session.execute(select(Finding).where(Finding.validation_run_id == b.id)).scalars().all()

        ta = a.summary_json or {}
        tb = b.summary_json or {}

        def _num(d: dict, key: str) -> float:
            val = d.get(key)
            return float(val) if isinstance(val, (int, float)) else 0.0

        from app.domain.validation.validator import format_seconds_hms

        rec_a = ta.get("reconciliation") if isinstance(ta.get("reconciliation"), dict) else {}
        rec_b = tb.get("reconciliation") if isinstance(tb.get("reconciliation"), dict) else {}

        def _sec(d: dict, key: str) -> int:
            val = d.get(key)
            return int(val) if isinstance(val, (int, float)) else 0

        cap_diff_sec = _sec(rec_b, "total_cap_seconds") - _sec(rec_a, "total_cap_seconds")
        pos_diff_sec = _sec(rec_b, "total_positive_seconds") - _sec(rec_a, "total_positive_seconds")
        neg_diff_sec = _sec(rec_b, "total_negative_seconds") - _sec(rec_a, "total_negative_seconds")
        net_diff_sec = _sec(rec_b, "net_balance_seconds") - _sec(rec_a, "net_balance_seconds")

        diff = {
            "work_hours_diff": round(_num(tb, "total_work_hours") - _num(ta, "total_work_hours"), 2),
            "legal_work_hours_diff": round(
                _num(tb, "total_legal_work_hours") - _num(ta, "total_legal_work_hours"), 2
            ),
            "night_equivalent_hours_diff": round(
                _num(tb, "total_night_equivalent_hours") - _num(ta, "total_night_equivalent_hours"), 2
            ),
            "overtime_hours_diff": round(
                _num(tb, "total_overtime_estimated_hours") - _num(ta, "total_overtime_estimated_hours"), 2
            ),
            "work_days_diff": int(_num(tb, "total_work_days") - _num(ta, "total_work_days")),
            "rest_days_diff": int(_num(tb, "total_rest_days") - _num(ta, "total_rest_days")),
            "max_consecutive_days_diff": int(
                _num(tb, "max_consecutive_work_days") - _num(ta, "max_consecutive_work_days")
            ),
            "sundays_worked_diff": int(_num(tb, "sundays_worked") - _num(ta, "sundays_worked")),
            "findings_count_diff": len(findings_b) - len(findings_a),
            "cap_diff_seconds": cap_diff_sec,
            "cap_diff_formatted": format_seconds_hms(cap_diff_sec),
            "positive_diff_seconds": pos_diff_sec,
            "positive_diff_formatted": format_seconds_hms(pos_diff_sec),
            "negative_diff_seconds": neg_diff_sec,
            "negative_diff_formatted": format_seconds_hms(neg_diff_sec),
            "net_balance_diff_seconds": net_diff_sec,
            "net_balance_diff_formatted": format_seconds_hms(net_diff_sec),
        }

        def _serialize(r: ValidationRun, flist: list[Finding]) -> dict[str, object]:
            return {
                "id": str(r.id),
                "calculation_name": (r.summary_json or {}).get("calculation_name") or f"Simulação {r.period_start.isoformat()}",
                "status": r.status,
                "period_start": r.period_start.isoformat(),
                "period_end": r.period_end.isoformat(),
                "legal_profile_code": r.legal_profile_code,
                "totals": r.summary_json,
                "reconciliation": (r.summary_json or {}).get("reconciliation"),
                "shift_summary": (r.summary_json or {}).get("shift_summary"),
                "findings_count": len(flist),
                "findings": [
                    {
                        "rule_code": f.rule_code,
                        "message": f.message,
                        "status_impact": f.status_impact,
                        "suggestion": f.suggestion,
                        "legal_basis": f.legal_basis,
                    }
                    for f in flist
                ],
                "created_at": r.created_at.isoformat(),
            }

        return {"run_a": _serialize(a, findings_a), "run_b": _serialize(b, findings_b), "diff": diff}


@router.get("/validations/{validation_id}")
def get_validation_run(
    validation_id: UUID,
    ctx: TenantContext = Depends(require_any_permission("models:read", "simulations:read")),
) -> dict[str, object]:
    with tenant_session(ctx.tenant_id) as session:
        vrun = session.get(ValidationRun, validation_id)
        if not vrun:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Validação não encontrada.")
        findings = session.execute(select(Finding).where(Finding.validation_run_id == vrun.id)).scalars().all()
        return {
            "id": str(vrun.id),
            "status": vrun.status,
            "input_hash": vrun.input_hash,
            "period_start": vrun.period_start.isoformat(),
            "period_end": vrun.period_end.isoformat(),
            "legal_profile_code": vrun.legal_profile_code,
            "rule_set_version": vrun.rule_set_version,
            "totals": vrun.summary_json,
            "assumptions": vrun.assumptions_json,
            "findings": [
                {
                    "rule_code": f.rule_code,
                    "rule_version": f.rule_version,
                    "legal_basis": f.legal_basis,
                    "occurrence_date": f.occurrence_date.isoformat() if f.occurrence_date else None,
                    "limit_value": f.limit_value,
                    "observed_value": f.observed_value,
                    "difference_value": f.difference_value,
                    "severity": f.severity,
                    "status_impact": f.status_impact,
                    "message": f.message,
                    "suggestion": f.suggestion,
                }
                for f in findings
            ],
            "created_at": vrun.created_at.isoformat(),
        }
