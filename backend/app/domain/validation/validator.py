import calendar
import math
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from app.domain.calendar.engine import ExpansionResult
from app.domain.models.schedule import CalendarDay, ScheduleModelInput
from app.domain.rules.vigencia import crosses_transition, get_phase_for_date

STATUS_VALID = "VÁLIDO NO PERFIL"
STATUS_CONDITIONAL = "CONDICIONAL"
STATUS_INVALID = "INVÁLIDO"
STATUS_INCONCLUSIVE = "INCONCLUSIVO"

HOMOLOGATED_PROFILES = {
    "CLT_URBAN_GENERAL",
    "CLT_URBAN_12X36",
    "CLT_COMMERCE",
    "CLT_PART_TIME",
    "CLT_UNINTERRUPTED_SHIFT",
}


def format_seconds_hms(seconds: int) -> str:
    sign = "-" if seconds < 0 else ""
    s = abs(seconds)
    h = s // 3600
    m = (s % 3600) // 60
    rem = s % 60
    if rem:
        return f"{sign}{h}h{m:02d}m{rem:02d}s"
    return f"{sign}{h}h{m:02d}m"


@dataclass(frozen=True)
class ValidationFinding:
    rule_code: str
    rule_version: str
    legal_basis: str
    occurrence_date: date | None
    limit_value: str
    observed_value: str
    difference_value: str
    severity: str  # blocking | conditional | warning | info
    status_impact: str  # INVÁLIDO | INCONCLUSIVO | CONDICIONAL | VÁLIDO NO PERFIL
    message: str
    suggestion: str


@dataclass(frozen=True)
class WeeklyMetric:
    week_start: date
    week_end: date
    work_seconds: int
    night_physical_seconds: int
    rest_days: int
    weekly_cap_minutes: int
    overtime_seconds: int


@dataclass(frozen=True)
class MonthlyMetric:
    year: int
    month: int
    days_in_month: int
    work_seconds: int
    night_physical_seconds: int
    night_equivalent_hours: Decimal
    rest_days: int
    sundays_worked: int
    sundays_rested: int
    avg_weekly_seconds: int


@dataclass(frozen=True)
class LegalPeriodMetric:
    phase_code: str
    period_start: date
    period_end: date
    days_count: int
    work_days: int
    rest_days: int
    work_seconds: int
    normal_seconds: int
    night_physical_seconds: int
    night_legal_seconds: int
    legal_work_seconds: int
    night_equivalent_hours: Decimal
    weekly_cap_minutes: int
    period_cap_seconds: int
    salary_divisor: int
    avg_weekly_seconds: int
    overtime_estimated_seconds: int


@dataclass(frozen=True)
class AcquisitionPeriodMetric:
    index: int
    label: str
    period_start: date
    period_end: date
    days_count: int
    work_days: int
    rest_days: int
    work_seconds: int
    normal_seconds: int
    night_physical_seconds: int
    night_legal_seconds: int
    legal_work_seconds: int
    period_cap_seconds: int
    balance_seconds: int
    positive_seconds: int
    negative_seconds: int
    avg_weekly_seconds: int
    weekly_cap_label: str


@dataclass(frozen=True)
class AnnualReconciliation:
    periods_count: int
    total_days: int
    total_work_days: int
    total_rest_days: int
    total_cap_seconds: int
    total_work_seconds: int
    total_legal_work_seconds: int
    total_normal_seconds: int
    total_night_physical_seconds: int
    total_night_legal_seconds: int
    total_positive_seconds: int
    total_negative_seconds: int
    net_balance_seconds: int
    reconciliation_status: str
    periods: tuple[AcquisitionPeriodMetric, ...]


@dataclass(frozen=True)
class ValidationSummary:
    total_work_seconds: int
    total_legal_work_seconds: int
    total_night_physical_seconds: int
    total_night_equivalent_hours: Decimal
    total_overtime_estimated_seconds: int
    total_rest_days: int
    total_work_days: int
    min_inter_shift_rest_seconds: int | None
    max_consecutive_work_days: int
    sundays_worked: int
    sundays_rested: int


@dataclass(frozen=True)
class ValidationReport:
    status: str
    ruleset_version: str
    legal_profile_code: str
    input_hash: str
    summary: ValidationSummary
    findings: tuple[ValidationFinding, ...]
    weekly_metrics: tuple[WeeklyMetric, ...]
    monthly_metrics: tuple[MonthlyMetric, ...]
    legal_period_metrics: tuple[LegalPeriodMetric, ...]
    assumptions: tuple[str, ...]


def _resolve_day_phase(
    day_date: date,
    model: ScheduleModelInput,
) -> tuple[str, int, int]:
    """Return (phase_label, effective_weekly_cap_minutes, effective_salary_divisor) for a date."""
    ph = get_phase_for_date(day_date)
    eff_cap_min = ph.weekly_cap_minutes
    eff_divisor = ph.salary_divisor
    if day_date >= date(2026, 12, 16) and model.post_transition_weekly_minutes is not None:
        eff_cap_min = min(eff_cap_min, model.post_transition_weekly_minutes)
        if eff_cap_min <= 2400:
            eff_divisor = 200
    if model.contractual_weekly_minutes is not None:
        eff_cap_min = min(eff_cap_min, model.contractual_weekly_minutes)
    return f"{ph.code} ({eff_cap_min // 60}h/sem)", eff_cap_min, eff_divisor


def _add_months(year: int, month: int, delta: int) -> tuple[int, int]:
    total = (year * 12 + (month - 1)) + delta
    return total // 12, (total % 12) + 1


def _clamp_date(year: int, month: int, day: int) -> date:
    max_d = calendar.monthrange(year, month)[1]
    return date(year, month, min(day, max_d))


def build_acquisition_periods(
    start_date: date,
    end_date: date,
    force_annual: bool = False,
) -> list[tuple[date, date]]:
    """Build consecutive monthly acquisition periods (e.g. 26->25 or 1->30/31)."""
    anchor_day = start_date.day
    periods: list[tuple[date, date]] = []
    target_annual_months = force_annual and (end_date - start_date).days <= 45

    y, m = start_date.year, start_date.month
    idx = 0
    while True:
        cy, cm = _add_months(y, m, idx)
        if anchor_day == 1:
            p_start = date(cy, cm, 1)
            p_end = date(cy, cm, calendar.monthrange(cy, cm)[1])
        else:
            p_start = _clamp_date(cy, cm, anchor_day)
            ny, nm = _add_months(cy, cm, 1)
            p_end = _clamp_date(ny, nm, anchor_day) - timedelta(days=1)

        if target_annual_months:
            periods.append((p_start, p_end))
            if len(periods) >= 12:
                break
        else:
            if p_start > end_date:
                break
            periods.append((p_start, min(p_end, end_date)))
            if p_end >= end_date:
                break
        idx += 1

    return periods


def compute_acquisition_reconciliation(
    days: tuple[CalendarDay, ...],
    model: ScheduleModelInput,
    periods: list[tuple[date, date]],
) -> AnnualReconciliation:
    """Compute month-by-month acquisition metrics and annual positive/negative hour reconciliation."""
    day_map = {d.local_date: d for d in days}
    period_metrics: list[AcquisitionPeriodMetric] = []

    for idx, (p_start, p_end) in enumerate(periods, start=1):
        p_days: list[CalendarDay] = []
        curr = p_start
        while curr <= p_end:
            if curr in day_map:
                p_days.append(day_map[curr])
            curr += timedelta(days=1)

        if not p_days:
            continue

        # Group by phase inside the acquisition period so pro-rata cap is exact across transitions
        cap_buckets: list[tuple[int, int]] = []  # (cap_min, count)
        for d in p_days:
            _, eff_cap_min, _ = _resolve_day_phase(d.local_date, model)
            if not cap_buckets or cap_buckets[-1][0] != eff_cap_min:
                cap_buckets.append((eff_cap_min, 1))
            else:
                cap_buckets[-1] = (eff_cap_min, cap_buckets[-1][1] + 1)

        p_cap_sec = sum(round(c_min * 60 * cnt / 7) for c_min, cnt in cap_buckets)
        distinct_caps = [f"{c_min // 60}h" for c_min, _ in cap_buckets]
        cap_label = f"{'→'.join(distinct_caps)}/sem"

        p_work_sec = sum(d.effective_work_seconds for d in p_days)
        p_night_sec = sum(d.night_physical_seconds for d in p_days)
        p_normal_sec = max(0, p_work_sec - p_night_sec)
        p_night_legal_sec = round(p_night_sec * 3600 / 3150)
        p_legal_work_sec = p_normal_sec + p_night_legal_sec
        p_work_days = sum(1 for d in p_days if d.has_work)
        p_rest_days = sum(1 for d in p_days if not d.has_work)
        p_days_cnt = len(p_days)
        p_avg_weekly = round(p_legal_work_sec * 7 / p_days_cnt) if p_days_cnt else 0
        balance_sec = p_legal_work_sec - p_cap_sec

        period_metrics.append(
            AcquisitionPeriodMetric(
                index=idx,
                label=f"{p_start.strftime('%d/%m/%Y')} a {p_end.strftime('%d/%m/%Y')}",
                period_start=p_start,
                period_end=p_end,
                days_count=p_days_cnt,
                work_days=p_work_days,
                rest_days=p_rest_days,
                work_seconds=p_work_sec,
                normal_seconds=p_normal_sec,
                night_physical_seconds=p_night_sec,
                night_legal_seconds=p_night_legal_sec,
                legal_work_seconds=p_legal_work_sec,
                period_cap_seconds=p_cap_sec,
                balance_seconds=balance_sec,
                positive_seconds=max(0, balance_sec),
                negative_seconds=max(0, -balance_sec),
                avg_weekly_seconds=p_avg_weekly,
                weekly_cap_label=cap_label,
            )
        )

    total_pos = sum(p.positive_seconds for p in period_metrics)
    total_neg = sum(p.negative_seconds for p in period_metrics)
    net_balance = total_pos - total_neg
    if net_balance > 0:
        rec_status = "CREDITO_EXCEDENTE"
    elif net_balance < 0:
        rec_status = "DEBITO_ABAIXO_TETO"
    else:
        rec_status = "EQUILIBRADO"

    return AnnualReconciliation(
        periods_count=len(period_metrics),
        total_days=sum(p.days_count for p in period_metrics),
        total_work_days=sum(p.work_days for p in period_metrics),
        total_rest_days=sum(p.rest_days for p in period_metrics),
        total_cap_seconds=sum(p.period_cap_seconds for p in period_metrics),
        total_work_seconds=sum(p.work_seconds for p in period_metrics),
        total_legal_work_seconds=sum(p.legal_work_seconds for p in period_metrics),
        total_normal_seconds=sum(p.normal_seconds for p in period_metrics),
        total_night_physical_seconds=sum(p.night_physical_seconds for p in period_metrics),
        total_night_legal_seconds=sum(p.night_legal_seconds for p in period_metrics),
        total_positive_seconds=total_pos,
        total_negative_seconds=total_neg,
        net_balance_seconds=net_balance,
        reconciliation_status=rec_status,
        periods=tuple(period_metrics),
    )


def validate_schedule(
    model: ScheduleModelInput,
    expansion: ExpansionResult,
    period_start: date,
    period_end: date,
    ruleset_version: str = "2026.1",
) -> ValidationReport:
    findings: list[ValidationFinding] = []
    assumptions: list[str] = [
        f"Timezone de apuração: {model.timezone}.",
        f"Expansão cíclica a partir da data âncora {model.anchor_date.strftime('%d/%m/%Y')}.",
    ]

    # 1. Profile & Homologation check (CT22, CT29, RN027)
    if not model.legal_profile_code or model.legal_profile_code == "UNSPECIFIED":
        findings.append(
            ValidationFinding(
                rule_code="RN027",
                rule_version=ruleset_version,
                legal_basis="Portaria MTE 2.041/2026 / Princípio da Incerteza",
                occurrence_date=period_start,
                limit_value="Perfil normativo obrigatório",
                observed_value="Não informado",
                difference_value="-",
                severity="blocking",
                status_impact=STATUS_INCONCLUSIVE,
                message="Perfil normativo não informado. Rascunho permitido, mas validação inconclusiva.",
                suggestion="Selecione um perfil normativo homologado (ex.: CLT Urbana Geral ou CLT Urbana 12x36).",
            )
        )
    elif model.legal_profile_code not in HOMOLOGATED_PROFILES:
        findings.append(
            ValidationFinding(
                rule_code="RN027",
                rule_version=ruleset_version,
                legal_basis="CLT / EC 141/2026 — Regimes especiais",
                occurrence_date=period_start,
                limit_value="Perfil homologado",
                observed_value=model.legal_profile_code,
                difference_value="-",
                severity="blocking",
                status_impact=STATUS_INCONCLUSIVE,
                message=f"O perfil '{model.legal_profile_code}' não possui homologação normativa no motor atual.",
                suggestion="Utilize um perfil homologado ou cadastre fundamento normativo específico antes de homologar.",
            )
        )

    is_12x36 = model.legal_profile_code == "CLT_URBAN_12X36"
    if is_12x36:
        assumptions.append("No regime 12x36, dias sem plantão são tratados como descanso de ciclo, não automaticamente como DSR legal.")
        if not model.has_collective_agreement:
            findings.append(
                ValidationFinding(
                    rule_code="RN036B",
                    rule_version=ruleset_version,
                    legal_basis="CLT art. 59-A / EC 141/2026",
                    occurrence_date=period_start,
                    limit_value="Instrumento autorizador (ACT/CCT ou acordo escrito)",
                    observed_value="Não comprovado",
                    difference_value="-",
                    severity="conditional",
                    status_impact=STATUS_CONDITIONAL,
                    message="Escala 12x36 exige comprovação de instrumento autorizador válido conforme CLT art. 59-A.",
                    suggestion="Confirme a existência de ACT/CCT ou acordo individual escrito aplicável ao perfil.",
                )
            )

    # 2. Shift-level checks (RN006, RN007, RN008, RN036A, RN003, RN005)
    min_rest_sec: int | None = None
    daily_normal_sec = 6 * 3600 if model.legal_profile_code == "CLT_UNINTERRUPTED_SHIFT" else 8 * 3600

    for sh in expansion.shifts:
        if sh.overlaps_previous:
            findings.append(
                ValidationFinding(
                    rule_code="RN006",
                    rule_version=ruleset_version,
                    legal_basis="CLT art. 58 / Integridade de jornada",
                    occurrence_date=sh.local_date,
                    limit_value="0h00m de sobreposição",
                    observed_value=f"Sobreposição em {sh.local_date.strftime('%d/%m/%Y')}",
                    difference_value="Conflito",
                    severity="blocking",
                    status_impact=STATUS_INVALID,
                    message="Detectada sobreposição entre jornadas consecutivas.",
                    suggestion="Ajuste os horários de saída e entrada para eliminar sobreposição.",
                )
            )

        if sh.rest_before_seconds is not None and sh.rest_before_seconds >= 0:
            if min_rest_sec is None or sh.rest_before_seconds < min_rest_sec:
                min_rest_sec = sh.rest_before_seconds

            required_rest_sec = 36 * 3600 if is_12x36 else 11 * 3600
            rule_id = "RN036A" if is_12x36 else "RN008"
            basis = "CLT art. 59-A (12x36)" if is_12x36 else "CLT art. 66 (Interjornada 11h)"
            if sh.rest_before_seconds < required_rest_sec:
                deficit = required_rest_sec - sh.rest_before_seconds
                findings.append(
                    ValidationFinding(
                        rule_code=rule_id,
                        rule_version=ruleset_version,
                        legal_basis=basis,
                        occurrence_date=sh.local_date,
                        limit_value=format_seconds_hms(required_rest_sec),
                        observed_value=format_seconds_hms(sh.rest_before_seconds),
                        difference_value=f"-{format_seconds_hms(deficit)}",
                        severity="blocking",
                        status_impact=STATUS_INVALID,
                        message=f"Descanso interjornada insuficiente antes do turno de {sh.local_date.strftime('%d/%m/%Y')}.",
                        suggestion=f"Garanta ao menos {format_seconds_hms(required_rest_sec)} contínuos entre a saída anterior e a nova entrada.",
                    )
                )

        # RN007 Intrajornada
        if sh.effective_work_seconds > 6 * 3600:
            req_break_sec = 60 * 60
            if model.has_collective_agreement and model.collective_break_min_minutes and model.collective_break_min_minutes >= 30:
                req_break_sec = model.collective_break_min_minutes * 60
            if sh.break_seconds < req_break_sec:
                findings.append(
                    ValidationFinding(
                        rule_code="RN007",
                        rule_version=ruleset_version,
                        legal_basis="CLT art. 71 / art. 611-A III",
                        occurrence_date=sh.local_date,
                        limit_value=format_seconds_hms(req_break_sec),
                        observed_value=format_seconds_hms(sh.break_seconds),
                        difference_value=f"-{format_seconds_hms(req_break_sec - sh.break_seconds)}",
                        severity="blocking",
                        status_impact=STATUS_INVALID,
                        message=f"Intervalo intrajornada inferior ao mínimo para jornada > 6h em {sh.local_date.strftime('%d/%m/%Y')}.",
                        suggestion="Configure intervalo mínimo de 1h00 (ou 30min com redução coletiva válida).",
                    )
                )
        elif sh.effective_work_seconds > 4 * 3600:
            if sh.break_seconds < 15 * 60:
                findings.append(
                    ValidationFinding(
                        rule_code="RN007",
                        rule_version=ruleset_version,
                        legal_basis="CLT art. 71 §1º",
                        occurrence_date=sh.local_date,
                        limit_value="0h15m",
                        observed_value=format_seconds_hms(sh.break_seconds),
                        difference_value=f"-{format_seconds_hms(15 * 60 - sh.break_seconds)}",
                        severity="blocking",
                        status_impact=STATUS_INVALID,
                        message=f"Jornada entre 4h e 6h sem intervalo mínimo de 15 minutos em {sh.local_date.strftime('%d/%m/%Y')}.",
                        suggestion="Adicione intervalo intrajornada de pelo menos 15 minutos.",
                    )
                )

        # RN003 / RN005 Daily limit for non-12x36
        if not is_12x36 and sh.effective_work_seconds > daily_normal_sec:
            excess = sh.effective_work_seconds - daily_normal_sec
            if not model.allow_overtime and not model.has_collective_agreement:
                findings.append(
                    ValidationFinding(
                        rule_code="RN003",
                        rule_version=ruleset_version,
                        legal_basis="CLT art. 58 / EC 141/2026",
                        occurrence_date=sh.local_date,
                        limit_value=format_seconds_hms(daily_normal_sec),
                        observed_value=format_seconds_hms(sh.effective_work_seconds),
                        difference_value=f"+{format_seconds_hms(excess)}",
                        severity="blocking",
                        status_impact=STATUS_INVALID,
                        message=f"Excedente diário de {format_seconds_hms(excess)} em {sh.local_date.strftime('%d/%m/%Y')} sem acordo de compensação ou horas extras autorizadas.",
                        suggestion="Reduza a jornada diária para 8h00 ou vincule fundamento válido de compensação.",
                    )
                )
            elif excess > 2 * 3600:
                findings.append(
                    ValidationFinding(
                        rule_code="RN005",
                        rule_version=ruleset_version,
                        legal_basis="CLT art. 59",
                        occurrence_date=sh.local_date,
                        limit_value="2h00m extras/dia",
                        observed_value=format_seconds_hms(excess),
                        difference_value=f"+{format_seconds_hms(excess - 2 * 3600)}",
                        severity="blocking",
                        status_impact=STATUS_INVALID,
                        message=f"Limite máximo de 2h extras diárias ultrapassado em {sh.local_date.strftime('%d/%m/%Y')}.",
                        suggestion="Limite a prorrogação diária a no máximo 2 horas.",
                    )
                )

    # 3. Continuous sequence check across full context (RN011 - CT05, CT18)
    max_consec = 0
    curr_consec = 0
    seq_violation_reported = False
    strict_5x2_reported = False
    for day in expansion.context_days:
        if day.has_work:
            curr_consec += 1
            if curr_consec > max_consec:
                max_consec = curr_consec
            if period_start <= day.local_date <= period_end:
                if not is_12x36 and curr_consec >= 7 and not seq_violation_reported:
                    seq_violation_reported = True
                    findings.append(
                        ValidationFinding(
                            rule_code="RN011",
                            rule_version=ruleset_version,
                            legal_basis="CLT art. 67 / OJ 410 SDI-1 TST",
                            occurrence_date=day.local_date,
                            limit_value="6 dias consecutivos",
                            observed_value=f"{curr_consec} dias consecutivos",
                            difference_value=f"+{curr_consec - 6} dia(s)",
                            severity="blocking",
                            status_impact=STATUS_INVALID,
                            message=f"Sequência de {curr_consec} dias consecutivos de trabalho sem repouso semanal.",
                            suggestion="Reposicione as folgas para garantir repouso após no máximo 6 dias trabalhados.",
                        )
                    )
                if model.strict_5x2 and curr_consec > 5 and not strict_5x2_reported:
                    strict_5x2_reported = True
                    findings.append(
                        ValidationFinding(
                            rule_code="RN011",
                            rule_version=ruleset_version,
                            legal_basis="Modelo estrito 5x2",
                            occurrence_date=day.local_date,
                            limit_value="5 dias consecutivos",
                            observed_value=f"{curr_consec} dias consecutivos",
                            difference_value=f"+{curr_consec - 5} dia(s)",
                            severity="blocking",
                            status_impact=STATUS_INVALID,
                            message="Modelo estrito 5x2 exige repouso após 5 dias de trabalho.",
                            suggestion="Ajuste o ciclo para manter 5 dias de trabalho seguidos de 2 repousos.",
                        )
                    )
        else:
            curr_consec = 0

    # 4. Sunday policy check (RN012 - CT17)
    consec_sundays = 0
    sunday_violation_reported = False
    for day in expansion.context_days:
        if day.is_sunday:
            if day.has_work:
                consec_sundays += 1
                if period_start <= day.local_date <= period_end and not sunday_violation_reported:
                    if model.sunday_policy == "commerce" and consec_sundays > 2:
                        sunday_violation_reported = True
                        findings.append(
                            ValidationFinding(
                                rule_code="RN012",
                                rule_version=ruleset_version,
                                legal_basis="Lei 10.101/2000 art. 6º parágrafo único",
                                occurrence_date=day.local_date,
                                limit_value="Máx. 2 domingos seguidos (1 folga a cada 3 semanas)",
                                observed_value=f"{consec_sundays} domingos consecutivos trabalhados",
                                difference_value=f"+{consec_sundays - 2}",
                                severity="blocking",
                                status_impact=STATUS_INVALID,
                                message="No comércio, o repouso semanal deve coincidir com o domingo ao menos 1 vez a cada 3 semanas.",
                                suggestion="Programe folga dominical respeitando o limite máximo de 2 domingos consecutivos trabalhados.",
                            )
                        )
                    elif model.sunday_policy == "general" and consec_sundays > 3:
                        sunday_violation_reported = True
                        findings.append(
                            ValidationFinding(
                                rule_code="RN012",
                                rule_version=ruleset_version,
                                legal_basis="CLT art. 67 / Portaria MTE 2.041/2026",
                                occurrence_date=day.local_date,
                                limit_value="Preferência de 1 domingo a cada 4 semanas",
                                observed_value=f"{consec_sundays} domingos consecutivos",
                                difference_value=f"+{consec_sundays - 3}",
                                severity="warning",
                                status_impact=STATUS_CONDITIONAL,
                                message="Sequência prolongada de trabalho aos domingos sem folga dominical.",
                                suggestion="Avalie alternância dominical conforme autorização aplicável.",
                            )
                        )
            else:
                consec_sundays = 0

    # 5. Weekly grouping (Monday..Sunday) inside period (RN001, RN004, RN009, RN010)
    weeks_map: dict[date, list[CalendarDay]] = {}
    for day in expansion.days:
        w_start = day.local_date - timedelta(days=day.weekday)
        weeks_map.setdefault(w_start, []).append(day)

    weekly_metrics: list[WeeklyMetric] = []
    total_overtime_est = 0
    weekly_cap_reported = False
    weekly_rest_reported = False
    transition_reported = False

    for w_start in sorted(weeks_map.keys()):
        w_days = weeks_map[w_start]
        w_end = w_start + timedelta(days=6)
        # Only enforce full-week rules on complete 7-day weeks inside period
        is_full_week = len(w_days) == 7

        if crosses_transition(w_start, w_end) and not model.transition_policy_homologated and not transition_reported:
            transition_reported = True
            findings.append(
                ValidationFinding(
                    rule_code="RN001",
                    rule_version=ruleset_version,
                    legal_basis="EC 141/2026 / Portaria MTE 2.041/2026",
                    occurrence_date=w_start,
                    limit_value="Política de transição homologada",
                    observed_value="Semana cruza marco legal sem política homologada",
                    difference_value="-",
                    severity="blocking",
                    status_impact=STATUS_INCONCLUSIVE,
                    message="A semana cruza marco de vigência legal (16/12) sem política de apuração homologada.",
                    suggestion="Configure e homologue a política de transição normativa para o período.",
                )
            )

        phase = get_phase_for_date(w_end)
        eff_cap_min = phase.weekly_cap_minutes
        if model.contractual_weekly_minutes is not None:
            eff_cap_min = min(eff_cap_min, model.contractual_weekly_minutes)

        w_work_sec = sum(d.effective_work_seconds for d in w_days)
        w_night_sec = sum(d.night_physical_seconds for d in w_days)
        w_rest_days = sum(1 for d in w_days if not d.has_work)
        w_overtime = max(0, w_work_sec - eff_cap_min * 60)
        total_overtime_est += w_overtime

        weekly_metrics.append(
            WeeklyMetric(
                week_start=w_start,
                week_end=w_end,
                work_seconds=w_work_sec,
                night_physical_seconds=w_night_sec,
                rest_days=w_rest_days,
                weekly_cap_minutes=eff_cap_min,
                overtime_seconds=w_overtime,
            )
        )

        if is_full_week and not is_12x36:
            if w_work_sec > eff_cap_min * 60 and not model.allow_overtime and not weekly_cap_reported:
                weekly_cap_reported = True
                findings.append(
                    ValidationFinding(
                        rule_code="RN004",
                        rule_version=ruleset_version,
                        legal_basis=f"EC 141/2026 ({phase.code})",
                        occurrence_date=w_start,
                        limit_value=format_seconds_hms(eff_cap_min * 60),
                        observed_value=format_seconds_hms(w_work_sec),
                        difference_value=f"+{format_seconds_hms(w_work_sec - eff_cap_min * 60)}",
                        severity="blocking",
                        status_impact=STATUS_INVALID,
                        message=f"Carga semanal de {format_seconds_hms(w_work_sec)} excede o teto de {format_seconds_hms(eff_cap_min * 60)} na semana de {w_start.strftime('%d/%m/%Y')}.",
                        suggestion="Ajuste a duração dos turnos ou dias trabalhados para respeitar o teto semanal da vigência.",
                    )
                )

            if not model.compensatory_rest_regime and w_rest_days < phase.min_weekly_rests and not weekly_rest_reported:
                weekly_rest_reported = True
                findings.append(
                    ValidationFinding(
                        rule_code="RN009",
                        rule_version=ruleset_version,
                        legal_basis=f"EC 141/2026 / CLT art. 67 ({phase.code})",
                        occurrence_date=w_start,
                        limit_value=f"{phase.min_weekly_rests} repouso(s)/semana",
                        observed_value=f"{w_rest_days} repouso(s)",
                        difference_value=f"-{phase.min_weekly_rests - w_rest_days}",
                        severity="blocking",
                        status_impact=STATUS_INVALID,
                        message=f"Quantidade insuficiente de repousos semanais na semana de {w_start.strftime('%d/%m/%Y')}.",
                        suggestion=f"Garanta ao menos {phase.min_weekly_rests} dia(s) de repouso semanal remunerado.",
                    )
                )

    # 6. Monthly grouping (RN013 compensatory rests, RN036C 12x36 monthly average, CT13, CT15, CT16)
    months_map: dict[tuple[int, int], list[CalendarDay]] = {}
    for day in expansion.days:
        months_map.setdefault((day.local_date.year, day.local_date.month), []).append(day)

    monthly_metrics: list[MonthlyMetric] = []
    comp_rest_reported = False
    avg_12x36_reported = False

    for (yr, mo) in sorted(months_map.keys()):
        m_days = months_map[(yr, mo)]
        days_in_month = calendar.monthrange(yr, mo)[1]
        is_full_month = len(m_days) == days_in_month
        m_work_sec = sum(d.effective_work_seconds for d in m_days)
        m_night_sec = sum(d.night_physical_seconds for d in m_days)
        m_night_legal_sec = round(m_night_sec * 3600 / 3150)
        m_legal_work_sec = max(0, m_work_sec - m_night_sec) + m_night_legal_sec
        m_night_eq = (Decimal(m_night_sec) / Decimal(3150)).quantize(Decimal("0.0001"))
        m_rest_days = sum(1 for d in m_days if not d.has_work)
        m_sun_work = sum(1 for d in m_days if d.is_sunday and d.has_work)
        m_sun_rest = sum(1 for d in m_days if d.is_sunday and not d.has_work)
        avg_weekly_sec = round(m_legal_work_sec * 7 / len(m_days)) if m_days else 0

        monthly_metrics.append(
            MonthlyMetric(
                year=yr,
                month=mo,
                days_in_month=days_in_month,
                work_seconds=m_work_sec,
                night_physical_seconds=m_night_sec,
                night_equivalent_hours=m_night_eq,
                rest_days=m_rest_days,
                sundays_worked=m_sun_work,
                sundays_rested=m_sun_rest,
                avg_weekly_seconds=avg_weekly_sec,
            )
        )

        if is_full_month:
            m_start = date(yr, mo, 1)
            m_end = date(yr, mo, days_in_month)
            if crosses_transition(m_start, m_end) and not model.transition_policy_homologated and not transition_reported:
                transition_reported = True
                findings.append(
                    ValidationFinding(
                        rule_code="RN001",
                        rule_version=ruleset_version,
                        legal_basis="EC 141/2026 / Portaria MTE 2.041/2026",
                        occurrence_date=m_start,
                        limit_value="Política de transição homologada",
                        observed_value="Mês cruza marco legal sem política homologada",
                        difference_value="-",
                        severity="blocking",
                        status_impact=STATUS_INCONCLUSIVE,
                        message="O mês cruza marco de vigência legal sem política de apuração homologada.",
                        suggestion="Homologue a política de rateio/transição antes de aprovar.",
                    )
                )

            if model.compensatory_rest_regime and model.has_collective_agreement and not comp_rest_reported:
                req_rests = math.ceil(2 * days_in_month / 7)
                if m_rest_days < req_rests:
                    comp_rest_reported = True
                    findings.append(
                        ValidationFinding(
                            rule_code="RN013",
                            rule_version=ruleset_version,
                            legal_basis="EC 141/2026 / Regime de compensação de repousos",
                            occurrence_date=m_start,
                            limit_value=f"{req_rests} repousos no mês ({days_in_month} dias)",
                            observed_value=f"{m_rest_days} repousos",
                            difference_value=f"-{req_rests - m_rest_days}",
                            severity="blocking",
                            status_impact=STATUS_INVALID,
                            message=f"Mês {mo:02d}/{yr} com apenas {m_rest_days} repousos; mínimo compensatório é {req_rests}.",
                            suggestion=f"Adicione ao menos {req_rests - m_rest_days} repouso(s) compensatório(s) no mês.",
                        )
                    )

            if is_12x36 and not avg_12x36_reported:
                phase = get_phase_for_date(m_end)
                eff_cap_min = phase.weekly_cap_minutes
                if m_end >= date(2026, 12, 16) and model.post_transition_weekly_minutes is not None:
                    eff_cap_min = min(eff_cap_min, model.post_transition_weekly_minutes)
                cap_sec = eff_cap_min * 60
                if avg_weekly_sec > cap_sec:
                    avg_12x36_reported = True
                    findings.append(
                        ValidationFinding(
                            rule_code="RN036C",
                            rule_version=ruleset_version,
                            legal_basis="Decreto 13.173/2026 art. 3º / Portaria MTE 2.041/2026 art. 8º",
                            occurrence_date=m_start,
                            limit_value=format_seconds_hms(cap_sec),
                            observed_value=format_seconds_hms(avg_weekly_sec),
                            difference_value=f"+{format_seconds_hms(avg_weekly_sec - cap_sec)}",
                            severity="warning" if model.has_collective_agreement else "blocking",
                            status_impact=STATUS_CONDITIONAL if model.has_collective_agreement else STATUS_INVALID,
                            message=f"Média semanal do mês {mo:02d}/{yr} ({format_seconds_hms(avg_weekly_sec)}) supera o teto de {format_seconds_hms(cap_sec)}.",
                            suggestion=(
                                "Opções de ajuste: (1) Conceder 1 folga compensatória/folguista no mês de 31 dias "
                                "(reduzindo de 16 para 15 plantões); (2) Ampliar o intervalo intrajornada usufruído "
                                "conforme ACT/CCT; ou (3) Compensar/remunerar o excedente via banco de horas ou hora extra prevista em ACT/CCT."
                            ),
                        )
                    )

    # 7. Partition into distinct legal-vigência subperiods (e.g. 26/11–15/12 vs 16/12–25/12)
    # Partitioning by day.local_date preserves exact integer seconds without breaking shift totals.
    legal_buckets: list[tuple[str, int, int, list[CalendarDay]]] = []
    for day in expansion.days:
        phase_label, eff_cap_min, eff_divisor = _resolve_day_phase(day.local_date, model)
        if not legal_buckets or legal_buckets[-1][0] != phase_label:
            legal_buckets.append((phase_label, eff_cap_min, eff_divisor, [day]))
        else:
            legal_buckets[-1][3].append(day)

    legal_period_metrics: list[LegalPeriodMetric] = []
    for phase_label, cap_min, divisor, b_days in legal_buckets:
        b_work_sec = sum(d.effective_work_seconds for d in b_days)
        b_night_sec = sum(d.night_physical_seconds for d in b_days)
        b_normal_sec = max(0, b_work_sec - b_night_sec)
        b_night_legal_sec = round(b_night_sec * 3600 / 3150)
        b_legal_work_sec = b_normal_sec + b_night_legal_sec
        b_night_eq = (Decimal(b_night_sec) / Decimal(3150)).quantize(Decimal("0.0001"))
        b_work_days = sum(1 for d in b_days if d.has_work)
        b_rest_days = sum(1 for d in b_days if not d.has_work)
        b_days_cnt = len(b_days)
        b_avg_weekly = round(b_legal_work_sec * 7 / b_days_cnt) if b_days_cnt else 0
        pro_rata_cap_sec = round(cap_min * 60 * b_days_cnt / 7)
        b_overtime = max(0, b_legal_work_sec - pro_rata_cap_sec)
        legal_period_metrics.append(
            LegalPeriodMetric(
                phase_code=phase_label,
                period_start=b_days[0].local_date,
                period_end=b_days[-1].local_date,
                days_count=b_days_cnt,
                work_days=b_work_days,
                rest_days=b_rest_days,
                work_seconds=b_work_sec,
                normal_seconds=b_normal_sec,
                night_physical_seconds=b_night_sec,
                night_legal_seconds=b_night_legal_sec,
                legal_work_seconds=b_legal_work_sec,
                night_equivalent_hours=b_night_eq,
                weekly_cap_minutes=cap_min,
                period_cap_seconds=pro_rata_cap_sec,
                salary_divisor=divisor,
                avg_weekly_seconds=b_avg_weekly,
                overtime_estimated_seconds=b_overtime,
            )
        )

    # Determine overall status
    impacts = {f.status_impact for f in findings}
    if STATUS_INVALID in impacts:
        overall_status = STATUS_INVALID
    elif STATUS_INCONCLUSIVE in impacts:
        overall_status = STATUS_INCONCLUSIVE
    elif STATUS_CONDITIONAL in impacts:
        overall_status = STATUS_CONDITIONAL
    else:
        overall_status = STATUS_VALID

    total_work_sec = sum(d.effective_work_seconds for d in expansion.days)
    total_night_sec = sum(d.night_physical_seconds for d in expansion.days)
    total_night_legal_sec = round(total_night_sec * 3600 / 3150)
    total_legal_work_sec = max(0, total_work_sec - total_night_sec) + total_night_legal_sec
    total_night_eq = (Decimal(total_night_sec) / Decimal(3150)).quantize(Decimal("0.0001"))
    total_rest = sum(1 for d in expansion.days if not d.has_work)
    total_work_days = sum(1 for d in expansion.days if d.has_work)
    sun_worked = sum(1 for d in expansion.days if d.is_sunday and d.has_work)
    sun_rested = sum(1 for d in expansion.days if d.is_sunday and not d.has_work)

    summary = ValidationSummary(
        total_work_seconds=total_work_sec,
        total_legal_work_seconds=total_legal_work_sec,
        total_night_physical_seconds=total_night_sec,
        total_night_equivalent_hours=total_night_eq,
        total_overtime_estimated_seconds=total_overtime_est,
        total_rest_days=total_rest,
        total_work_days=total_work_days,
        min_inter_shift_rest_seconds=min_rest_sec,
        max_consecutive_work_days=max_consec,
        sundays_worked=sun_worked,
        sundays_rested=sun_rested,
    )

    return ValidationReport(
        status=overall_status,
        ruleset_version=ruleset_version,
        legal_profile_code=model.legal_profile_code,
        input_hash=expansion.input_hash,
        summary=summary,
        findings=tuple(findings),
        weekly_metrics=tuple(weekly_metrics),
        monthly_metrics=tuple(monthly_metrics),
        legal_period_metrics=tuple(legal_period_metrics),
        assumptions=tuple(assumptions),
    )
