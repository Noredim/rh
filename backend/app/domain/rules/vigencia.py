from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class LegalPhase:
    code: str
    weekly_cap_minutes: int
    min_weekly_rests: int
    salary_divisor: int
    effective_from: date
    effective_to: date | None


PHASES: tuple[LegalPhase, ...] = (
    LegalPhase(
        code="EC141_FASE_1_44H",
        weekly_cap_minutes=44 * 60,
        min_weekly_rests=1,
        salary_divisor=220,
        effective_from=date(1988, 10, 5),
        effective_to=date(2026, 12, 15),
    ),
    LegalPhase(
        code="EC141_FASE_2_42H",
        weekly_cap_minutes=42 * 60,
        min_weekly_rests=2,
        salary_divisor=210,
        effective_from=date(2026, 12, 16),
        effective_to=date(2027, 12, 15),
    ),
    LegalPhase(
        code="EC141_FASE_3_40H",
        weekly_cap_minutes=40 * 60,
        min_weekly_rests=2,
        salary_divisor=200,
        effective_from=date(2027, 12, 16),
        effective_to=None,
    ),
)

TRANSITION_DATES: tuple[date, ...] = (date(2026, 12, 16), date(2027, 12, 16))


def get_phase_for_date(target_date: date) -> LegalPhase:
    for phase in PHASES:
        if target_date >= phase.effective_from and (phase.effective_to is None or target_date <= phase.effective_to):
            return phase
    return PHASES[-1]


def crosses_transition(start_date: date, end_date: date) -> bool:
    return any(start_date < td <= end_date for td in TRANSITION_DATES)
