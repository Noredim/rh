from datetime import date, timedelta
from decimal import Decimal

from app.domain.calendar.engine import expand_schedule
from app.domain.models.schedule import (
    BreakDefinition,
    CycleDayDefinition,
    ScheduleModelInput,
    ShiftEventDefinition,
)
from app.domain.validation.validator import (
    STATUS_CONDITIONAL,
    STATUS_INCONCLUSIVE,
    STATUS_INVALID,
    STATUS_VALID,
    validate_schedule,
)


def _work_day(idx: int, start: str, end: str, end_offset: int = 0, breaks=()) -> CycleDayDefinition:
    return CycleDayDefinition(
        index=idx,
        day_type="WORK",
        events=(ShiftEventDefinition(event_type="WORK", start=start, end=end, end_day_offset=end_offset, breaks=breaks),),
    )


def _rest_day(idx: int, day_type: str = "REST_WEEKLY") -> CycleDayDefinition:
    return CycleDayDefinition(index=idx, day_type=day_type, events=())


def test_ct01_5x2_40h_valid():
    br = (BreakDefinition(start="12:00", end="13:00"),)
    days = tuple(_work_day(i, "08:00", "17:00", 0, br) for i in range(5)) + (_rest_day(5), _rest_day(6))
    model = ScheduleModelInput(
        name="CT01 5x2",
        cycle_type="weekly",
        anchor_date=date(2028, 1, 3),  # Monday
        timezone="America/Cuiaba",
        legal_profile_code="CLT_URBAN_GENERAL",
        contractual_weekly_minutes=40 * 60,
        cycle_days=days,
    )
    exp = expand_schedule(model, date(2028, 1, 3), date(2028, 1, 30))
    rep = validate_schedule(model, exp, date(2028, 1, 3), date(2028, 1, 30))
    assert rep.status == STATUS_VALID
    assert rep.weekly_metrics[0].work_seconds == 40 * 3600
    assert rep.weekly_metrics[0].rest_days == 2
    assert rep.weekly_metrics[0].overtime_seconds == 0


def test_ct02_42h_in_5x8h24_without_agreement_invalid():
    br = (BreakDefinition(start="12:00", end="13:00"),)
    days = tuple(_work_day(i, "08:00", "17:24", 0, br) for i in range(5)) + (_rest_day(5), _rest_day(6))
    model = ScheduleModelInput(
        name="CT02 42h sem acordo",
        cycle_type="weekly",
        anchor_date=date(2027, 3, 1),
        timezone="America/Cuiaba",
        legal_profile_code="CLT_URBAN_GENERAL",
        has_collective_agreement=False,
        cycle_days=days,
    )
    exp = expand_schedule(model, date(2027, 3, 1), date(2027, 3, 28))
    rep = validate_schedule(model, exp, date(2027, 3, 1), date(2027, 3, 28))
    assert rep.status == STATUS_INVALID
    assert any(f.rule_code == "RN003" for f in rep.findings)


def test_ct03_42h_with_agreement_before_2027_12_16_valid():
    br = (BreakDefinition(start="12:00", end="13:00"),)
    days = tuple(_work_day(i, "08:00", "17:24", 0, br) for i in range(5)) + (_rest_day(5), _rest_day(6))
    model = ScheduleModelInput(
        name="CT03 42h com acordo 2027",
        cycle_type="weekly",
        anchor_date=date(2027, 3, 1),
        timezone="America/Cuiaba",
        legal_profile_code="CLT_URBAN_GENERAL",
        has_collective_agreement=True,
        cycle_days=days,
    )
    exp = expand_schedule(model, date(2027, 3, 1), date(2027, 3, 28))
    rep = validate_schedule(model, exp, date(2027, 3, 1), date(2027, 3, 28))
    assert rep.status == STATUS_VALID


def test_ct04_42h_after_2027_12_16_invalid():
    br = (BreakDefinition(start="12:00", end="13:00"),)
    days = tuple(_work_day(i, "08:00", "17:24", 0, br) for i in range(5)) + (_rest_day(5), _rest_day(6))
    model = ScheduleModelInput(
        name="CT04 42h após 16/12/2027",
        cycle_type="weekly",
        anchor_date=date(2028, 1, 3),
        timezone="America/Cuiaba",
        legal_profile_code="CLT_URBAN_GENERAL",
        has_collective_agreement=True,
        allow_overtime=False,
        cycle_days=days,
    )
    exp = expand_schedule(model, date(2028, 1, 3), date(2028, 1, 30))
    rep = validate_schedule(model, exp, date(2028, 1, 3), date(2028, 1, 30))
    assert rep.status == STATUS_INVALID
    assert any(f.rule_code == "RN004" for f in rep.findings)


def test_ct05_10_consecutive_days_blocked():
    br = (BreakDefinition(start="12:00", end="13:00"),)
    # 14-day cycle: 2 rests, 10 work, 2 rests -> 10 consecutive days
    days = (
        _rest_day(0),
        _rest_day(1),
        *(_work_day(i, "08:00", "16:00", 0, br) for i in range(2, 12)),
        _rest_day(12),
        _rest_day(13),
    )
    model = ScheduleModelInput(
        name="CT05 10 dias seguidos",
        cycle_type="custom",
        anchor_date=date(2027, 2, 1),
        timezone="America/Cuiaba",
        legal_profile_code="CLT_URBAN_GENERAL",
        cycle_days=days,
    )
    exp = expand_schedule(model, date(2027, 2, 1), date(2027, 2, 28))
    rep = validate_schedule(model, exp, date(2027, 2, 1), date(2027, 2, 28))
    assert rep.status == STATUS_INVALID
    assert rep.summary.max_consecutive_work_days == 10
    assert any(f.rule_code == "RN011" for f in rep.findings)


def test_ct06_interjornada_9h_violated():
    # Day 0: 13:00-22:00 (1h break), Day 1: 07:00-16:00 -> 9h rest (violation of 2h)
    br_evening = (BreakDefinition(start="17:00", end="18:00"),)
    br_morning = (BreakDefinition(start="11:00", end="12:00"),)
    days = (
        _work_day(0, "13:00", "22:00", 0, br_evening),
        _work_day(1, "07:00", "16:00", 0, br_morning),
        _rest_day(2),
        _rest_day(3),
    )
    model = ScheduleModelInput(
        name="CT06 Interjornada 9h",
        cycle_type="custom",
        anchor_date=date(2027, 3, 1),
        timezone="America/Cuiaba",
        legal_profile_code="CLT_URBAN_GENERAL",
        cycle_days=days,
    )
    exp = expand_schedule(model, date(2027, 3, 1), date(2027, 3, 14))
    rep = validate_schedule(model, exp, date(2027, 3, 1), date(2027, 3, 14))
    assert rep.status == STATUS_INVALID
    assert rep.summary.min_inter_shift_rest_seconds == 9 * 3600
    assert any(f.rule_code == "RN008" for f in rep.findings)


def test_ct07_friday_17h_to_monday_08h_is_63h_rest():
    br = (BreakDefinition(start="12:00", end="13:00"),)
    days = tuple(_work_day(i, "08:00", "17:00", 0, br) for i in range(5)) + (_rest_day(5), _rest_day(6))
    model = ScheduleModelInput(
        name="CT07 63h",
        cycle_type="weekly",
        anchor_date=date(2027, 3, 1),  # Monday
        timezone="America/Cuiaba",
        legal_profile_code="CLT_URBAN_GENERAL",
        cycle_days=days,
    )
    exp = expand_schedule(model, date(2027, 3, 1), date(2027, 3, 14))
    monday_second_week = [s for s in exp.shifts if s.local_date == date(2027, 3, 8)][0]
    assert monday_second_week.rest_before_seconds == 63 * 3600


def test_ct08_shift_gt_6h_with_20min_break_blocked():
    br = (BreakDefinition(start="12:00", end="12:20"),)
    days = tuple(_work_day(i, "08:00", "16:20", 0, br) for i in range(5)) + (_rest_day(5), _rest_day(6))
    model = ScheduleModelInput(
        name="CT08 Pausa 20m",
        cycle_type="weekly",
        anchor_date=date(2027, 3, 1),
        timezone="America/Cuiaba",
        legal_profile_code="CLT_URBAN_GENERAL",
        cycle_days=days,
    )
    exp = expand_schedule(model, date(2027, 3, 1), date(2027, 3, 14))
    rep = validate_schedule(model, exp, date(2027, 3, 1), date(2027, 3, 14))
    assert rep.status == STATUS_INVALID
    assert any(f.rule_code == "RN007" for f in rep.findings)


def test_ct09_shift_5h_without_break_blocked():
    days = tuple(_work_day(i, "08:00", "13:00", 0, ()) for i in range(5)) + (_rest_day(5), _rest_day(6))
    model = ScheduleModelInput(
        name="CT09 5h sem pausa",
        cycle_type="weekly",
        anchor_date=date(2027, 3, 1),
        timezone="America/Cuiaba",
        legal_profile_code="CLT_URBAN_GENERAL",
        cycle_days=days,
    )
    exp = expand_schedule(model, date(2027, 3, 1), date(2027, 3, 14))
    rep = validate_schedule(model, exp, date(2027, 3, 1), date(2027, 3, 14))
    assert rep.status == STATUS_INVALID
    assert any(f.rule_code == "RN007" for f in rep.findings)


def test_ct10_ct11_12x36_night_and_36h_real_rest():
    br = (BreakDefinition(start="00:00", start_day_offset=1, end="01:00", end_day_offset=1),)
    days = (_work_day(0, "19:00", "07:00", 1, br), _rest_day(1, "REST_CYCLE"))
    model = ScheduleModelInput(
        name="CT11 12x36 Noturno",
        cycle_type="continuous",
        anchor_date=date(2027, 4, 1),
        timezone="America/Cuiaba",
        legal_profile_code="CLT_URBAN_12X36",
        has_collective_agreement=True,
        cycle_days=days,
    )
    exp = expand_schedule(model, date(2027, 4, 1), date(2027, 4, 30))
    rep = validate_schedule(model, exp, date(2027, 4, 1), date(2027, 4, 30))
    assert rep.summary.min_inter_shift_rest_seconds == 36 * 3600
    assert rep.summary.total_night_physical_seconds > 0
    assert rep.summary.total_night_equivalent_hours > Decimal("0")
    assert not any(f.rule_code == "RN036A" for f in rep.findings)


def test_ct12_12x36_1h_before_allowed_blocked():
    # Cycle of 2 days: day 0 07:00-19:00, day 1 rest, day 2 06:00-18:00 (35h rest instead of 36h)
    br1 = (BreakDefinition(start="12:00", end="13:00"),)
    br2 = (BreakDefinition(start="11:00", end="12:00"),)
    days = (
        _work_day(0, "07:00", "19:00", 0, br1),
        _rest_day(1, "REST_CYCLE"),
        _work_day(2, "06:00", "18:00", 0, br2),
        _rest_day(3, "REST_CYCLE"),
    )
    model = ScheduleModelInput(
        name="CT12 12x36 35h",
        cycle_type="custom",
        anchor_date=date(2027, 4, 1),
        timezone="America/Cuiaba",
        legal_profile_code="CLT_URBAN_12X36",
        has_collective_agreement=True,
        cycle_days=days,
    )
    exp = expand_schedule(model, date(2027, 4, 1), date(2027, 4, 15))
    rep = validate_schedule(model, exp, date(2027, 4, 1), date(2027, 4, 15))
    assert rep.status == STATUS_INVALID
    assert any(f.rule_code == "RN036A" for f in rep.findings)


def test_ct13_12x36_16_shifts_in_31_day_month_43h21m17s():
    # 16 shifts of 12h effective (paid break or no unpaid break) in Jan 2027 (31 days) -> 192h * 7 / 31 = 43h21m17s
    days = (_work_day(0, "07:00", "19:00", 0, (BreakDefinition(start="12:00", end="13:00", paid=True),)), _rest_day(1, "REST_CYCLE"))
    model = ScheduleModelInput(
        name="CT13 192h",
        cycle_type="continuous",
        anchor_date=date(2027, 1, 1),
        timezone="America/Cuiaba",
        legal_profile_code="CLT_URBAN_12X36",
        has_collective_agreement=False,
        cycle_days=days,
    )
    exp = expand_schedule(model, date(2027, 1, 1), date(2027, 1, 31))
    rep = validate_schedule(model, exp, date(2027, 1, 1), date(2027, 1, 31))
    assert rep.monthly_metrics[0].work_seconds == 192 * 3600
    assert rep.monthly_metrics[0].avg_weekly_seconds == 156077  # 43h21m17s
    assert any(f.rule_code == "RN036C" for f in rep.findings)
    assert any(f.rule_code == "RN036B" for f in rep.findings)


def test_ct14_transition_without_homologated_policy_inconclusive():
    br = (BreakDefinition(start="12:00", end="13:00"),)
    days = tuple(_work_day(i, "08:00", "17:00", 0, br) for i in range(5)) + (_rest_day(5), _rest_day(6))
    model = ScheduleModelInput(
        name="CT14 Transição",
        cycle_type="weekly",
        anchor_date=date(2027, 12, 13),
        timezone="America/Cuiaba",
        legal_profile_code="CLT_URBAN_GENERAL",
        transition_policy_homologated=False,
        cycle_days=days,
    )
    exp = expand_schedule(model, date(2027, 12, 13), date(2027, 12, 19))
    rep = validate_schedule(model, exp, date(2027, 12, 13), date(2027, 12, 19))
    assert rep.status == STATUS_INCONCLUSIVE


def test_ct15_ct16_compensatory_rest_february_28_and_leap_29():
    br = (BreakDefinition(start="12:00", end="13:00"),)
    # 7 rests in 28-day cycle (21 work + 7 rest, spaced as 3 work + 1 rest x 7 = 28 days)
    days = []
    for i in range(28):
        if i % 4 == 3:
            days.append(_rest_day(i))
        else:
            days.append(_work_day(i, "08:00", "16:00", 0, br))
    model = ScheduleModelInput(
        name="CT15 Fev 28",
        cycle_type="custom",
        anchor_date=date(2027, 2, 1),
        timezone="America/Cuiaba",
        legal_profile_code="CLT_URBAN_GENERAL",
        has_collective_agreement=True,
        compensatory_rest_regime=True,
        cycle_days=tuple(days),
    )
    exp = expand_schedule(model, date(2027, 2, 1), date(2027, 2, 28))
    rep = validate_schedule(model, exp, date(2027, 2, 1), date(2027, 2, 28))
    assert rep.status == STATUS_INVALID
    assert any(f.rule_code == "RN013" for f in rep.findings)

    # Leap year Feb 2028 (29 days) with 8 rests -> blocked (minimum 9)
    days29 = []
    for i in range(29):
        if i in (3, 7, 11, 15, 19, 22, 25, 28):
            days29.append(_rest_day(i))
        else:
            days29.append(_work_day(i, "08:00", "16:00", 0, br))
    model29 = ScheduleModelInput(
        name="CT16 Fev 29",
        cycle_type="custom",
        anchor_date=date(2028, 2, 1),
        timezone="America/Cuiaba",
        legal_profile_code="CLT_URBAN_GENERAL",
        has_collective_agreement=True,
        compensatory_rest_regime=True,
        cycle_days=tuple(days29),
    )
    exp29 = expand_schedule(model29, date(2028, 2, 1), date(2028, 2, 29))
    rep29 = validate_schedule(model29, exp29, date(2028, 2, 1), date(2028, 2, 29))
    assert rep29.status == STATUS_INVALID
    assert any(f.rule_code == "RN013" for f in rep29.findings)


def test_ct17_commerce_sunday_limit_blocked():
    br = (BreakDefinition(start="12:00", end="13:00"),)
    # Rest only on Mondays (index 0, 1) -> every Sunday worked!
    days = (_rest_day(0), _rest_day(1)) + tuple(_work_day(i, "08:00", "17:00", 0, br) for i in range(2, 7))
    model = ScheduleModelInput(
        name="CT17 Comércio Domingos",
        cycle_type="weekly",
        anchor_date=date(2027, 3, 1),  # Monday
        timezone="America/Cuiaba",
        legal_profile_code="CLT_COMMERCE",
        sunday_policy="commerce",
        cycle_days=days,
    )
    exp = expand_schedule(model, date(2027, 3, 1), date(2027, 3, 31))
    rep = validate_schedule(model, exp, date(2027, 3, 1), date(2027, 3, 31))
    assert rep.status == STATUS_INVALID
    assert any(f.rule_code == "RN012" for f in rep.findings)


def test_ct18_year_boundary_preserves_sequence():
    br = (BreakDefinition(start="12:00", end="13:00"),)
    # 14-day cycle: 2 rests, 10 work, 2 rests starting Dec 25, 2027 -> crosses Dec 31 / Jan 1
    days = (
        _rest_day(0),
        _rest_day(1),
        *(_work_day(i, "08:00", "16:00", 0, br) for i in range(2, 12)),
        _rest_day(12),
        _rest_day(13),
    )
    model = ScheduleModelInput(
        name="CT18 Virada Ano",
        cycle_type="custom",
        anchor_date=date(2027, 12, 25),
        timezone="America/Cuiaba",
        legal_profile_code="CLT_URBAN_GENERAL",
        cycle_days=days,
    )
    exp = expand_schedule(model, date(2027, 12, 25), date(2028, 1, 10))
    rep = validate_schedule(model, exp, date(2027, 12, 25), date(2028, 1, 10))
    assert rep.summary.max_consecutive_work_days == 10
    assert rep.status == STATUS_INVALID


def test_ct22_ct29_ct30_inconclusive_and_deterministic():
    br = (BreakDefinition(start="12:00", end="13:00"),)
    days = tuple(_work_day(i, "08:00", "17:00", 0, br) for i in range(5)) + (_rest_day(5), _rest_day(6))
    m_unspec = ScheduleModelInput(
        name="CT22 Sem Perfil",
        cycle_type="weekly",
        anchor_date=date(2027, 3, 1),
        timezone="America/Cuiaba",
        legal_profile_code="",
        cycle_days=days,
    )
    exp1 = expand_schedule(m_unspec, date(2027, 3, 1), date(2027, 3, 31))
    rep1 = validate_schedule(m_unspec, exp1, date(2027, 3, 1), date(2027, 3, 31))
    assert rep1.status == STATUS_INCONCLUSIVE

    m_24x72 = ScheduleModelInput(
        name="CT29 24x72",
        cycle_type="custom",
        anchor_date=date(2027, 3, 1),
        timezone="America/Cuiaba",
        legal_profile_code="SPECIAL_24X72_UNHOMOLOGATED",
        cycle_days=days,
    )
    exp2 = expand_schedule(m_24x72, date(2027, 3, 1), date(2027, 3, 31))
    rep2 = validate_schedule(m_24x72, exp2, date(2027, 3, 1), date(2027, 3, 31))
    assert rep2.status == STATUS_INCONCLUSIVE

    # CT30 Determinism
    exp3 = expand_schedule(m_24x72, date(2027, 3, 1), date(2027, 3, 31))
    rep3 = validate_schedule(m_24x72, exp3, date(2027, 3, 1), date(2027, 3, 31))
    assert rep2.input_hash == rep3.input_hash
    assert rep2.summary == rep3.summary
    assert rep2.findings == rep3.findings


def test_legal_period_split_26_11_to_25_12_2026_12x36_exact_sum():
    """Cutoff 26/11..25/12/2026 crossing 15/12->16/12 legal transition preserves exact seconds without breaking values."""
    br = (BreakDefinition(start="01:00", start_day_offset=1, end="02:00", end_day_offset=1),)
    days = (_work_day(0, "19:00", "07:00", 1, br), _rest_day(1, "REST_CYCLE"))
    model = ScheduleModelInput(
        name="12x36 Virada Legislação",
        cycle_type="continuous",
        anchor_date=date(2026, 11, 26),
        timezone="America/Cuiaba",
        legal_profile_code="CLT_URBAN_12X36",
        has_collective_agreement=True,
        post_transition_weekly_minutes=40 * 60,
        cycle_days=days,
    )
    exp = expand_schedule(model, date(2026, 11, 26), date(2026, 12, 25))
    rep = validate_schedule(model, exp, date(2026, 11, 26), date(2026, 12, 25))

    assert len(rep.legal_period_metrics) == 2
    p1, p2 = rep.legal_period_metrics

    assert p1.period_start == date(2026, 11, 26)
    assert p1.period_end == date(2026, 12, 15)
    assert p1.days_count == 20
    assert p1.weekly_cap_minutes == 44 * 60
    assert p1.salary_divisor == 220

    assert p2.period_start == date(2026, 12, 16)
    assert p2.period_end == date(2026, 12, 25)
    assert p2.days_count == 10
    assert p2.weekly_cap_minutes == 40 * 60
    assert p2.salary_divisor == 200

    # Exact conservation invariant: no broken or lost seconds across transition
    assert p1.work_seconds + p2.work_seconds == rep.summary.total_work_seconds
    assert p1.night_physical_seconds + p2.night_physical_seconds == rep.summary.total_night_physical_seconds
    assert p1.work_days + p2.work_days == rep.summary.total_work_days


def test_night_ficta_weekly_average_26_12_to_25_01_12x36():
    """Night 12x36 (19:00-07:00+1, 1h break): weekly average & overtime MUST be computed over 8/7 ficta legal hours."""
    br = (BreakDefinition(start="01:00", start_day_offset=1, end="02:00", end_day_offset=1),)
    days = (_work_day(0, "19:00", "07:00", 1, br), _rest_day(1, "REST_CYCLE"))
    model = ScheduleModelInput(
        name="12x36 Noturno Ficta",
        cycle_type="continuous",
        anchor_date=date(2026, 12, 26),
        timezone="America/Cuiaba",
        legal_profile_code="CLT_URBAN_12X36",
        has_collective_agreement=True,
        cycle_days=days,
    )
    exp = expand_schedule(model, date(2026, 12, 26), date(2027, 1, 25))
    rep = validate_schedule(model, exp, date(2026, 12, 26), date(2027, 1, 25))

    assert len(rep.legal_period_metrics) == 1
    p = rep.legal_period_metrics[0]
    assert p.work_seconds == 176 * 3600
    assert p.night_physical_seconds == 96 * 3600
    assert p.night_legal_seconds == round(96 * 3600 * 3600 / 3150)  # 109h42m51s
    assert p.legal_work_seconds == 80 * 3600 + p.night_legal_seconds  # 189h42m51s
    # Weekly average with ficta (42h50m19s) exceeds 42h/week cap!
    assert p.avg_weekly_seconds > 42 * 3600
    assert p.overtime_estimated_seconds > 0


def test_annual_acquisition_projection_26_to_25_and_reconciliation():
    """Annual projection from 26/12/2026..25/01/2027 generates 12 acquisition periods and reconciles +/- hours."""
    from app.domain.validation.validator import (
        build_acquisition_periods,
        compute_acquisition_reconciliation,
    )

    periods = build_acquisition_periods(date(2026, 12, 26), date(2027, 1, 25), force_annual=True)
    assert len(periods) == 12
    assert periods[0] == (date(2026, 12, 26), date(2027, 1, 25))
    assert periods[2] == (date(2027, 2, 26), date(2027, 3, 25))
    assert periods[-1] == (date(2027, 11, 26), date(2027, 12, 25))

    br = (BreakDefinition(start="01:00", start_day_offset=1, end="02:00", end_day_offset=1),)
    days = (_work_day(0, "19:00", "07:00", 1, br), _rest_day(1, "REST_CYCLE"))
    model = ScheduleModelInput(
        name="12x36 Anual",
        cycle_type="continuous",
        anchor_date=date(2026, 12, 26),
        timezone="America/Cuiaba",
        legal_profile_code="CLT_URBAN_12X36",
        has_collective_agreement=True,
        cycle_days=days,
    )
    exp = expand_schedule(model, periods[0][0], periods[-1][1])
    rec = compute_acquisition_reconciliation(exp.days, model, periods)

    assert rec.periods_count == 12
    assert rec.total_days == 365
    # Alternating 16-shift (positive) and 15-shift (negative) months must both appear in 12x36
    assert rec.total_positive_seconds > 0
    assert rec.total_negative_seconds > 0
    assert rec.net_balance_seconds == rec.total_positive_seconds - rec.total_negative_seconds
    assert rec.net_balance_seconds == rec.total_legal_work_seconds - rec.total_cap_seconds


def test_execute_simulation_annual_panorama_returns_12_periods():
    from app.services.simulation_service import (
        BreakSchema,
        CycleDaySchema,
        InlineModelSchema,
        PeriodSchema,
        ShiftEventSchema,
        SimulationRequest,
        execute_simulation,
    )

    req = SimulationRequest(
        model=InlineModelSchema(
            name="12x36 Anual API",
            cycle_type="continuous",
            anchor_date=date(2026, 12, 26),
            timezone="America/Cuiaba",
            legal_profile_code="CLT_URBAN_12X36",
            has_collective_agreement=True,
            cycle_days=[
                CycleDaySchema(
                    index=0,
                    day_type="WORK",
                    events=[
                        ShiftEventSchema(
                            start="19:00",
                            end="07:00",
                            end_day_offset=1,
                            breaks=[BreakSchema(start="01:00", end="02:00", start_day_offset=1, end_day_offset=1)],
                        )
                    ],
                ),
                CycleDaySchema(index=1, day_type="REST_CYCLE", events=[]),
            ],
        ),
        period=PeriodSchema(start=date(2026, 12, 26), end=date(2027, 1, 25)),
        panorama_mode="annual",
    )
    res = execute_simulation(req)
    assert res["panorama_mode"] == "annual"
    assert res["effective_period_end"] == "2027-12-25"
    assert res["annual_reconciliation"]["periods_count"] == 12
    assert len(res["annual_reconciliation"]["periods"]) == 12
