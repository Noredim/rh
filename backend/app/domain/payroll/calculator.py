from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from app.domain.rules.vigencia import get_phase_for_date


@dataclass(frozen=True)
class IndicativePayrollInput:
    reference_date: date
    base_salary_brl: Decimal
    contractual_divisor: int | None = None
    overtime_50_minutes: int = 0
    overtime_100_minutes: int = 0
    night_physical_seconds: int = 0
    night_premium_rate: Decimal = Decimal("0.20")


@dataclass(frozen=True)
class IndicativePayrollResult:
    effective_divisor: int
    hourly_rate_brl: Decimal
    overtime_50_brl: Decimal
    overtime_100_brl: Decimal
    night_equivalent_hours: Decimal
    night_premium_brl: Decimal
    total_gross_estimated_brl: Decimal
    disclaimer: str


def _q2(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def compute_indicative_payroll(data: IndicativePayrollInput) -> IndicativePayrollResult:
    """Pure Decimal indicative payroll calculation (RN020, RN017, RF024). Never uses float."""
    if data.base_salary_brl < Decimal("0"):
        raise ValueError("Salário base não pode ser negativo.")

    phase = get_phase_for_date(data.reference_date)
    divisor = phase.salary_divisor
    if data.contractual_divisor is not None and data.contractual_divisor > 0:
        divisor = min(divisor, data.contractual_divisor)

    hourly_rate = data.base_salary_brl / Decimal(divisor)

    ot50_hours = Decimal(data.overtime_50_minutes) / Decimal(60)
    ot50_val = _q2(ot50_hours * hourly_rate * Decimal("1.50"))

    ot100_hours = Decimal(data.overtime_100_minutes) / Decimal(60)
    ot100_val = _q2(ot100_hours * hourly_rate * Decimal("2.00"))

    night_eq_hours = (Decimal(data.night_physical_seconds) / Decimal(3150)).quantize(
        Decimal("0.0001"), rounding=ROUND_HALF_UP
    )
    night_val = _q2(night_eq_hours * hourly_rate * data.night_premium_rate)

    total = _q2(data.base_salary_brl + ot50_val + ot100_val + night_val)

    return IndicativePayrollResult(
        effective_divisor=divisor,
        hourly_rate_brl=_q2(hourly_rate),
        overtime_50_brl=ot50_val,
        overtime_100_brl=ot100_val,
        night_equivalent_hours=night_eq_hours,
        night_premium_brl=night_val,
        total_gross_estimated_brl=total,
        disclaimer="Folha indicativa estimada; não substitui fechamento contábil nem transmissão eSocial.",
    )
