from datetime import date
from decimal import Decimal

from app.domain.payroll.calculator import IndicativePayrollInput, compute_indicative_payroll


def test_rn020_payroll_divisors_across_ec141_phases():
    # Phase 1 (<= 2026-12-15): divisor 220
    r1 = compute_indicative_payroll(IndicativePayrollInput(date(2026, 11, 1), Decimal("2200.00")))
    assert r1.effective_divisor == 220
    assert r1.hourly_rate_brl == Decimal("10.00")

    # Phase 2 (2026-12-16..2027-12-15): divisor 210
    r2 = compute_indicative_payroll(IndicativePayrollInput(date(2027, 5, 1), Decimal("2100.00")))
    assert r2.effective_divisor == 210
    assert r2.hourly_rate_brl == Decimal("10.00")

    # Phase 3 (>= 2027-12-16): divisor 200
    r3 = compute_indicative_payroll(IndicativePayrollInput(date(2028, 1, 1), Decimal("2000.00")))
    assert r3.effective_divisor == 200
    assert r3.hourly_rate_brl == Decimal("10.00")

    # Contractual divisor more favorable (e.g. 180) is preserved
    r4 = compute_indicative_payroll(IndicativePayrollInput(date(2028, 1, 1), Decimal("1800.00"), contractual_divisor=180))
    assert r4.effective_divisor == 180
    assert r4.hourly_rate_brl == Decimal("10.00")


def test_rn017_night_premium_and_overtime_decimal():
    # 3150 physical seconds = 1.0000 equivalent night hour
    res = compute_indicative_payroll(
        IndicativePayrollInput(
            reference_date=date(2028, 1, 1),
            base_salary_brl=Decimal("2000.00"),
            overtime_50_minutes=120,  # 2h * 10 * 1.5 = 30.00
            night_physical_seconds=3150,  # 1h * 10 * 0.20 = 2.00
        )
    )
    assert res.overtime_50_brl == Decimal("30.00")
    assert res.night_equivalent_hours == Decimal("1.0000")
    assert res.night_premium_brl == Decimal("2.00")
    assert res.total_gross_estimated_brl == Decimal("2032.00")
