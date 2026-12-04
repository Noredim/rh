from datetime import date

from app.domain.optimization.solver import (
    SolverDemand,
    SolverEmployee,
    SolverInput,
    SolverShift,
    solve_schedule,
)


def test_ct20_vacation_employee_receives_no_assignments():
    emp1 = SolverEmployee("e1", "João", "CLT_URBAN_GENERAL", 2400, unavailable_dates=frozenset({date(2027, 5, 3), date(2027, 5, 4)}))
    emp2 = SolverEmployee("e2", "Maria", "CLT_URBAN_GENERAL", 2400)
    sh = SolverShift("s1", "T1", "Manhã", "08:00", "17:00", 0, 480)
    dem = SolverDemand("s1", None, 1)

    res = solve_schedule(
        SolverInput(
            period_start=date(2027, 5, 3),
            period_end=date(2027, 5, 5),
            timezone="America/Cuiaba",
            employees=(emp1, emp2),
            shifts=(sh,),
            demands=(dem,),
        )
    )
    assert res.status in ("OPTIMAL", "FEASIBLE")
    e1_dates = {a.work_date for a in res.assignments if a.employee_id == "e1"}
    assert date(2027, 5, 3) not in e1_dates
    assert date(2027, 5, 4) not in e1_dates


def test_ct21_insufficient_staff_returns_infeasible_with_deficits():
    emp1 = SolverEmployee("e1", "João", "CLT_URBAN_GENERAL", 2400)
    sh = SolverShift("s1", "T1", "Manhã", "08:00", "17:00", 0, 480)
    dem = SolverDemand("s1", None, 2)  # Needs 2, only 1 employee exists

    res = solve_schedule(
        SolverInput(
            period_start=date(2027, 5, 3),
            period_end=date(2027, 5, 5),
            timezone="America/Cuiaba",
            employees=(emp1,),
            shifts=(sh,),
            demands=(dem,),
        )
    )
    assert res.status == "INFEASIBLE"
    assert len(res.assignments) == 0
    assert len(res.deficits) > 0


def test_ct24_night_to_day_switch_without_11h_rest_blocked():
    # Night shift ends 06:00+1; Day shift starts 08:00 -> only 2h rest!
    emp1 = SolverEmployee("e1", "João", "CLT_URBAN_GENERAL", 2400)
    sh_night = SolverShift("sn", "NOITE", "Noturno", "22:00", "06:00", 1, 480)
    sh_day = SolverShift("sd", "DIA", "Diurno", "08:00", "16:00", 0, 480)
    dem_night = SolverDemand("sn", 0, 1)  # Monday night
    dem_day = SolverDemand("sd", 1, 1)    # Tuesday morning -> impossible with 1 employee!

    res = solve_schedule(
        SolverInput(
            period_start=date(2027, 5, 3),  # Monday
            period_end=date(2027, 5, 4),    # Tuesday
            timezone="America/Cuiaba",
            employees=(emp1,),
            shifts=(sh_night, sh_day),
            demands=(dem_night, dem_day),
        )
    )
    assert res.status == "INFEASIBLE"
