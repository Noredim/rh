from datetime import date
from typing import Any
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

from app.domain.calendar.engine import expand_schedule
from app.domain.models.schedule import (
    BreakDefinition,
    CycleDayDefinition,
    ScheduleModelInput,
    ShiftEventDefinition,
)
from app.domain.validation.validator import (
    build_acquisition_periods,
    compute_acquisition_reconciliation,
    format_seconds_hms,
    validate_schedule,
)


class BreakSchema(BaseModel):
    start: str
    end: str
    start_day_offset: int = 0
    end_day_offset: int = 0
    paid: bool = False


class ShiftEventSchema(BaseModel):
    type: str = "WORK"
    start: str
    end: str
    end_day_offset: int = 0
    breaks: list[BreakSchema] = Field(default_factory=list)
    notes: str = ""


class CycleDaySchema(BaseModel):
    index: int
    day_type: str = "WORK"
    events: list[ShiftEventSchema] = Field(default_factory=list)


class InlineModelSchema(BaseModel):
    name: str = "Simulação Avulsa"
    cycle_type: str = "weekly"
    anchor_date: date
    timezone: str = "America/Cuiaba"
    legal_profile_code: str = "CLT_URBAN_GENERAL"
    contractual_weekly_minutes: int | None = None
    post_transition_weekly_minutes: int | None = None
    allow_overtime: bool = False
    has_collective_agreement: bool = False
    collective_break_min_minutes: int | None = None
    sunday_policy: str = "general"
    strict_5x2: bool = False
    transition_policy_homologated: bool = True
    compensatory_rest_regime: bool = False
    cycle_days: list[CycleDaySchema]


class PeriodSchema(BaseModel):
    start: date
    end: date


class SimulationRequest(BaseModel):
    model: InlineModelSchema
    period: PeriodSchema
    holidays: list[date] = Field(default_factory=list)
    persist: bool = False
    model_version_id: str | None = None
    panorama_mode: str = "monthly"  # "monthly" | "annual"


def to_domain_model(m: InlineModelSchema, holidays: list[date]) -> ScheduleModelInput:
    return ScheduleModelInput(
        name=m.name,
        cycle_type=m.cycle_type,
        anchor_date=m.anchor_date,
        timezone=m.timezone,
        legal_profile_code=m.legal_profile_code,
        contractual_weekly_minutes=m.contractual_weekly_minutes,
        post_transition_weekly_minutes=m.post_transition_weekly_minutes,
        allow_overtime=m.allow_overtime,
        has_collective_agreement=m.has_collective_agreement,
        collective_break_min_minutes=m.collective_break_min_minutes,
        sunday_policy=m.sunday_policy,
        strict_5x2=m.strict_5x2,
        transition_policy_homologated=m.transition_policy_homologated,
        compensatory_rest_regime=m.compensatory_rest_regime,
        holidays=frozenset(holidays),
        cycle_days=tuple(
            CycleDayDefinition(
                index=cd.index,
                day_type=cd.day_type,
                events=tuple(
                    ShiftEventDefinition(
                        event_type=ev.type,
                        start=ev.start,
                        end=ev.end,
                        end_day_offset=ev.end_day_offset,
                        breaks=tuple(
                            BreakDefinition(
                                start=b.start,
                                end=b.end,
                                start_day_offset=b.start_day_offset,
                                end_day_offset=b.end_day_offset,
                                paid=b.paid,
                            )
                            for b in ev.breaks
                        ),
                        notes=ev.notes,
                    )
                    for ev in cd.events
                ),
            )
            for cd in m.cycle_days
        ),
    )


def execute_simulation(req: SimulationRequest, ruleset_version: str = "2026.1") -> dict[str, Any]:
    domain_model = to_domain_model(req.model, req.holidays)
    tz = ZoneInfo(domain_model.timezone)
    force_annual = req.panorama_mode == "annual"
    acq_periods = build_acquisition_periods(req.period.start, req.period.end, force_annual=force_annual)
    effective_end = acq_periods[-1][1] if (force_annual and acq_periods) else req.period.end
    expansion = expand_schedule(domain_model, req.period.start, effective_end, ruleset_version=ruleset_version)
    report = validate_schedule(domain_model, expansion, req.period.start, effective_end, ruleset_version=ruleset_version)
    reconciliation = compute_acquisition_reconciliation(expansion.days, domain_model, acq_periods)

    s = report.summary
    return {
        "panorama_mode": req.panorama_mode,
        "effective_period_end": effective_end.isoformat(),
        "status": report.status,
        "ruleset_version": report.ruleset_version,
        "legal_profile_code": report.legal_profile_code,
        "input_hash": report.input_hash,
        "totals": {
            "total_work_hours": round(s.total_work_seconds / 3600, 2),
            "total_work_formatted": format_seconds_hms(s.total_work_seconds),
            "total_legal_work_hours": round(s.total_legal_work_seconds / 3600, 2),
            "total_legal_work_formatted": format_seconds_hms(s.total_legal_work_seconds),
            "total_night_physical_hours": round(s.total_night_physical_seconds / 3600, 2),
            "total_night_legal_formatted": format_seconds_hms(round(s.total_night_physical_seconds * 3600 / 3150)),
            "total_night_physical_formatted": format_seconds_hms(s.total_night_physical_seconds),
            "total_night_equivalent_hours": float(s.total_night_equivalent_hours),
            "total_overtime_estimated_hours": round(s.total_overtime_estimated_seconds / 3600, 2),
            "total_rest_days": s.total_rest_days,
            "total_work_days": s.total_work_days,
            "min_inter_shift_rest_hours": round(s.min_inter_shift_rest_seconds / 3600, 2) if s.min_inter_shift_rest_seconds is not None else None,
            "min_inter_shift_rest_formatted": format_seconds_hms(s.min_inter_shift_rest_seconds) if s.min_inter_shift_rest_seconds is not None else None,
            "max_consecutive_work_days": s.max_consecutive_work_days,
            "sundays_worked": s.sundays_worked,
            "sundays_rested": s.sundays_rested,
        },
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
            for f in report.findings
        ],
        "weekly_metrics": [
            {
                "week_start": w.week_start.isoformat(),
                "week_end": w.week_end.isoformat(),
                "work_hours": round(w.work_seconds / 3600, 2),
                "work_formatted": format_seconds_hms(w.work_seconds),
                "rest_days": w.rest_days,
                "weekly_cap_hours": round(w.weekly_cap_minutes / 60, 2),
                "overtime_hours": round(w.overtime_seconds / 3600, 2),
            }
            for w in report.weekly_metrics
        ],
        "monthly_metrics": [
            {
                "year": m.year,
                "month": m.month,
                "days_in_month": m.days_in_month,
                "work_hours": round(m.work_seconds / 3600, 2),
                "work_formatted": format_seconds_hms(m.work_seconds),
                "night_equivalent_hours": float(m.night_equivalent_hours),
                "rest_days": m.rest_days,
                "sundays_worked": m.sundays_worked,
                "sundays_rested": m.sundays_rested,
                "avg_weekly_formatted": format_seconds_hms(m.avg_weekly_seconds),
            }
            for m in report.monthly_metrics
        ],
        "legal_period_metrics": [
            {
                "phase_code": lp.phase_code,
                "period_start": lp.period_start.isoformat(),
                "period_end": lp.period_end.isoformat(),
                "days_count": lp.days_count,
                "work_days": lp.work_days,
                "rest_days": lp.rest_days,
                "work_hours": round(lp.work_seconds / 3600, 2),
                "work_formatted": format_seconds_hms(lp.work_seconds),
                "legal_work_formatted": format_seconds_hms(lp.legal_work_seconds),
                "normal_formatted": format_seconds_hms(lp.normal_seconds),
                "night_physical_formatted": format_seconds_hms(lp.night_physical_seconds),
                "night_legal_formatted": format_seconds_hms(lp.night_legal_seconds),
                "night_equivalent_hours": float(lp.night_equivalent_hours),
                "weekly_cap_hours": lp.weekly_cap_minutes // 60,
                "period_cap_formatted": format_seconds_hms(lp.period_cap_seconds),
                "salary_divisor": lp.salary_divisor,
                "avg_weekly_formatted": format_seconds_hms(lp.avg_weekly_seconds),
                "overtime_estimated_formatted": format_seconds_hms(lp.overtime_estimated_seconds),
            }
            for lp in report.legal_period_metrics
        ],
        "calendar": [
            {
                "date": d.local_date.isoformat(),
                "weekday": d.weekday,
                "day_type": d.day_type,
                "is_sunday": d.is_sunday,
                "is_holiday": d.is_holiday,
                "has_work": d.has_work,
                "effective_work_hours": round(d.effective_work_seconds / 3600, 2),
                "night_physical_hours": round(d.night_physical_seconds / 3600, 2),
                "shifts": [
                    {
                        "shift_id": sh.shift_id,
                        "start_local": sh.start_utc.astimezone(tz).strftime("%H:%M"),
                        "end_local": sh.end_utc.astimezone(tz).strftime("%H:%M"),
                        "crosses_midnight": sh.crosses_midnight,
                        "is_night_shift": sh.is_night_shift,
                        "effective_hours": round(sh.effective_work_seconds / 3600, 2),
                        "break_minutes": round(sh.break_seconds / 60),
                        "rest_before_hours": round(sh.rest_before_seconds / 3600, 2) if sh.rest_before_seconds is not None else None,
                    }
                    for sh in d.shifts
                ],
            }
            for d in expansion.days
        ],
        "annual_reconciliation": {
            "periods_count": reconciliation.periods_count,
            "total_days": reconciliation.total_days,
            "total_work_days": reconciliation.total_work_days,
            "total_rest_days": reconciliation.total_rest_days,
            "total_cap_seconds": reconciliation.total_cap_seconds,
            "total_cap_formatted": format_seconds_hms(reconciliation.total_cap_seconds),
            "total_work_formatted": format_seconds_hms(reconciliation.total_work_seconds),
            "total_legal_work_formatted": format_seconds_hms(reconciliation.total_legal_work_seconds),
            "total_normal_formatted": format_seconds_hms(reconciliation.total_normal_seconds),
            "total_night_physical_formatted": format_seconds_hms(reconciliation.total_night_physical_seconds),
            "total_night_legal_formatted": format_seconds_hms(reconciliation.total_night_legal_seconds),
            "total_positive_seconds": reconciliation.total_positive_seconds,
            "total_positive_formatted": format_seconds_hms(reconciliation.total_positive_seconds),
            "total_negative_seconds": reconciliation.total_negative_seconds,
            "total_negative_formatted": format_seconds_hms(reconciliation.total_negative_seconds),
            "net_balance_seconds": reconciliation.net_balance_seconds,
            "net_balance_formatted": format_seconds_hms(reconciliation.net_balance_seconds),
            "reconciliation_status": reconciliation.reconciliation_status,
            "periods": [
                {
                    "index": p.index,
                    "label": p.label,
                    "period_start": p.period_start.isoformat(),
                    "period_end": p.period_end.isoformat(),
                    "days_count": p.days_count,
                    "work_days": p.work_days,
                    "rest_days": p.rest_days,
                    "work_formatted": format_seconds_hms(p.work_seconds),
                    "normal_formatted": format_seconds_hms(p.normal_seconds),
                    "night_physical_formatted": format_seconds_hms(p.night_physical_seconds),
                    "night_legal_formatted": format_seconds_hms(p.night_legal_seconds),
                    "legal_work_formatted": format_seconds_hms(p.legal_work_seconds),
                    "period_cap_formatted": format_seconds_hms(p.period_cap_seconds),
                    "balance_seconds": p.balance_seconds,
                    "balance_formatted": format_seconds_hms(p.balance_seconds),
                    "positive_formatted": format_seconds_hms(p.positive_seconds),
                    "negative_formatted": format_seconds_hms(p.negative_seconds),
                    "avg_weekly_formatted": format_seconds_hms(p.avg_weekly_seconds),
                    "weekly_cap_label": p.weekly_cap_label,
                }
                for p in reconciliation.periods
            ],
        },
        "assumptions": list(report.assumptions),
    }
