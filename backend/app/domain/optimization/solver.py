from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from ortools.sat.python import cp_model

from app.domain.calendar.engine import parse_hhmm
from app.domain.rules.vigencia import get_phase_for_date


@dataclass(frozen=True)
class SolverEmployee:
    id: str
    full_name: str
    legal_profile_code: str
    contractual_weekly_minutes: int
    skills: frozenset[str] = field(default_factory=frozenset)
    unavailable_dates: frozenset[date] = field(default_factory=frozenset)


@dataclass(frozen=True)
class SolverShift:
    id: str
    code: str
    name: str
    start_time: str
    end_time: str
    end_day_offset: int
    effective_minutes: int
    is_12x36: bool = False


@dataclass(frozen=True)
class SolverDemand:
    shift_id: str
    weekday: int | None  # 0..6 or None for all days
    required_headcount: int
    required_skill: str | None = None


@dataclass(frozen=True)
class SolverInput:
    period_start: date
    period_end: date
    timezone: str
    employees: tuple[SolverEmployee, ...]
    shifts: tuple[SolverShift, ...]
    demands: tuple[SolverDemand, ...]
    max_time_seconds: int = 15


@dataclass(frozen=True)
class SolverAssignment:
    employee_id: str
    shift_id: str
    work_date: date


@dataclass(frozen=True)
class SolverResult:
    status: str  # OPTIMAL | FEASIBLE | INFEASIBLE | UNKNOWN
    assignments: tuple[SolverAssignment, ...]
    deficits: tuple[str, ...]
    solver_wall_time_seconds: float


def _shift_interval_utc(d: date, sh: SolverShift, tz: ZoneInfo) -> tuple[datetime, datetime]:
    s_dt = datetime.combine(d, parse_hhmm(sh.start_time), tzinfo=tz)
    e_dt = datetime.combine(d + timedelta(days=sh.end_day_offset), parse_hhmm(sh.end_time), tzinfo=tz)
    return s_dt.astimezone(ZoneInfo("UTC")), e_dt.astimezone(ZoneInfo("UTC"))


def solve_schedule(data: SolverInput) -> SolverResult:
    days: list[date] = []
    curr = data.period_start
    while curr <= data.period_end:
        days.append(curr)
        curr += timedelta(days=1)

    if not days or not data.employees or not data.shifts or not data.demands:
        return SolverResult(
            status="INFEASIBLE",
            assignments=(),
            deficits=("Dados insuficientes: cadastre funcionários, turnos e demandas antes de gerar.",),
            solver_wall_time_seconds=0.0,
        )

    tz = ZoneInfo(data.timezone)
    cp = cp_model.CpModel()

    num_e = len(data.employees)
    num_d = len(days)
    num_s = len(data.shifts)

    # Binary decision variables x[e, d, s]
    x = {}
    for e_idx in range(num_e):
        for d_idx in range(num_d):
            for s_idx in range(num_s):
                x[(e_idx, d_idx, s_idx)] = cp.NewBoolVar(f"x_{e_idx}_{d_idx}_{s_idx}")

    # Hard Constraint 1: At most 1 shift per day per employee (RN006)
    # Hard Constraint 2: Unavailable / vacation dates blocked (CT20)
    for e_idx, emp in enumerate(data.employees):
        for d_idx, d in enumerate(days):
            if d in emp.unavailable_dates:
                for s_idx in range(num_s):
                    cp.Add(x[(e_idx, d_idx, s_idx)] == 0)
            else:
                cp.Add(sum(x[(e_idx, d_idx, s_idx)] for s_idx in range(num_s)) <= 1)

    # Hard Constraint 3: Inter-shift rest (11h general, 36h for 12x36) (RN008 / RN036A / CT24)
    for e_idx, emp in enumerate(data.employees):
        for d_idx in range(num_d):
            for s1_idx, s1 in enumerate(data.shifts):
                _, s1_end = _shift_interval_utc(days[d_idx], s1, tz)
                for offset in (1, 2):
                    if d_idx + offset >= num_d:
                        continue
                    for s2_idx, s2 in enumerate(data.shifts):
                        s2_start, _ = _shift_interval_utc(days[d_idx + offset], s2, tz)
                        rest_sec = int((s2_start - s1_end).total_seconds())
                        req_sec = 36 * 3600 if (s1.is_12x36 or s2.is_12x36 or emp.legal_profile_code == "CLT_URBAN_12X36") else 11 * 3600
                        if rest_sec < req_sec:
                            cp.Add(x[(e_idx, d_idx, s1_idx)] + x[(e_idx, d_idx + offset, s2_idx)] <= 1)

    # Hard Constraint 4: Max 6 consecutive work days (RN011)
    if num_d >= 7:
        for e_idx in range(num_e):
            for start_d in range(num_d - 6):
                cp.Add(
                    sum(
                        x[(e_idx, start_d + k, s_idx)]
                        for k in range(7)
                        for s_idx in range(num_s)
                    )
                    <= 6
                )

    # Hard Constraint 5: Weekly cap per Monday..Sunday week (RN004)
    weeks_indices: dict[date, list[int]] = {}
    for d_idx, d in enumerate(days):
        w_start = d - timedelta(days=d.weekday())
        weeks_indices.setdefault(w_start, []).append(d_idx)

    for e_idx, emp in enumerate(data.employees):
        for w_start, d_indices in weeks_indices.items():
            phase = get_phase_for_date(w_start + timedelta(days=6))
            cap_min = min(phase.weekly_cap_minutes, emp.contractual_weekly_minutes)
            cp.Add(
                sum(
                    x[(e_idx, d_idx, s_idx)] * data.shifts[s_idx].effective_minutes
                    for d_idx in d_indices
                    for s_idx in range(num_s)
                )
                <= cap_min
            )

    # Hard Constraint 6: Minimum demand coverage (RF020 / CT21)
    shift_idx_by_id = {s.id: idx for idx, s in enumerate(data.shifts)}
    potential_deficits: list[str] = []
    for d_idx, d in enumerate(days):
        for dem in data.demands:
            if dem.weekday is not None and dem.weekday != d.weekday():
                continue
            s_idx = shift_idx_by_id.get(dem.shift_id)
            if s_idx is None:
                continue
            eligible_e = [
                e_idx
                for e_idx, emp in enumerate(data.employees)
                if d not in emp.unavailable_dates
                and (not dem.required_skill or dem.required_skill in emp.skills)
            ]
            if len(eligible_e) < dem.required_headcount:
                potential_deficits.append(
                    f"Déficit em {d.strftime('%d/%m/%Y')} ({data.shifts[s_idx].name}): "
                    f"exigidos {dem.required_headcount}, disponíveis {len(eligible_e)}."
                )
            cp.Add(sum(x[(e_idx, d_idx, s_idx)] for e_idx in eligible_e) >= dem.required_headcount)

    # Objective: balance workload (minimize max shifts per employee + total shifts)
    max_shifts = cp.NewIntVar(0, num_d, "max_shifts")
    for e_idx in range(num_e):
        cp.Add(sum(x[(e_idx, d_idx, s_idx)] for d_idx in range(num_d) for s_idx in range(num_s)) <= max_shifts)
    total_shifts = sum(x[(e_idx, d_idx, s_idx)] for e_idx in range(num_e) for d_idx in range(num_d) for s_idx in range(num_s))
    cp.Minimize(max_shifts * 100 + total_shifts)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = float(data.max_time_seconds)
    status_code = solver.Solve(cp)

    status_map = {
        cp_model.OPTIMAL: "OPTIMAL",
        cp_model.FEASIBLE: "FEASIBLE",
        cp_model.INFEASIBLE: "INFEASIBLE",
        cp_model.UNKNOWN: "UNKNOWN",
        cp_model.MODEL_INVALID: "INFEASIBLE",
    }
    status_str = status_map.get(status_code, "UNKNOWN")

    if status_str in ("OPTIMAL", "FEASIBLE"):
        result_assignments: list[SolverAssignment] = []
        for e_idx, emp in enumerate(data.employees):
            for d_idx, d in enumerate(days):
                for s_idx, sh in enumerate(data.shifts):
                    if solver.Value(x[(e_idx, d_idx, s_idx)]) == 1:
                        result_assignments.append(
                            SolverAssignment(employee_id=emp.id, shift_id=sh.id, work_date=d)
                        )
        return SolverResult(
            status=status_str,
            assignments=tuple(result_assignments),
            deficits=(),
            solver_wall_time_seconds=round(solver.WallTime(), 3),
        )

    if not potential_deficits:
        potential_deficits.append(
            "Não foi possível satisfazer simultaneamente a cobertura mínima e os limites de descanso/jornada com o efetivo atual."
        )
    return SolverResult(
        status=status_str,
        assignments=(),
        deficits=tuple(potential_deficits[:20]),
        solver_wall_time_seconds=round(solver.WallTime(), 3),
    )
