import hashlib
import json
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo

from app.domain.models.schedule import (
    CalendarDay,
    ConcreteBreak,
    ConcreteShift,
    CycleDayDefinition,
    ScheduleModelInput,
)

NIGHT_HOUR_SECONDS = 3150  # 52 minutes 30 seconds = 3150 seconds (CLT art. 73 §1)


def parse_hhmm(value: str) -> time:
    parts = value.strip().split(":")
    if len(parts) != 2:
        raise ValueError(f"Horário inválido: {value}")
    return time(hour=int(parts[0]), minute=int(parts[1]))


def subtract_intervals(
    base_start: datetime,
    base_end: datetime,
    cuts: list[tuple[datetime, datetime]],
) -> list[tuple[datetime, datetime]]:
    """Subtract non-paid break intervals [s, e) from a shift interval [base_start, base_end)."""
    segments: list[tuple[datetime, datetime]] = [(base_start, base_end)]
    for cut_s, cut_e in sorted(cuts, key=lambda x: x[0]):
        next_segments: list[tuple[datetime, datetime]] = []
        for seg_s, seg_e in segments:
            if cut_e <= seg_s or cut_s >= seg_e:
                next_segments.append((seg_s, seg_e))
            else:
                if cut_s > seg_s:
                    next_segments.append((seg_s, cut_s))
                if cut_e < seg_e:
                    next_segments.append((cut_e, seg_e))
        segments = next_segments
    return segments


def compute_night_seconds(
    work_segments: list[tuple[datetime, datetime]],
    tz: ZoneInfo,
) -> int:
    """Compute physical seconds worked between 22:00 and 05:00 local time (CLT art. 73 §2)."""
    total = 0
    for seg_s_utc, seg_e_utc in work_segments:
        if seg_e_utc <= seg_s_utc:
            continue
        start_local = seg_s_utc.astimezone(tz)
        end_local = seg_e_utc.astimezone(tz)
        d = start_local.date() - timedelta(days=1)
        last_d = end_local.date() + timedelta(days=1)
        while d <= last_d:
            n_start = datetime.combine(d, time(22, 0), tzinfo=tz).astimezone(timezone.utc)
            n_end = datetime.combine(d + timedelta(days=1), time(5, 0), tzinfo=tz).astimezone(timezone.utc)
            overlap_s = max(seg_s_utc, n_start)
            overlap_e = min(seg_e_utc, n_end)
            if overlap_e > overlap_s:
                total += int((overlap_e - overlap_s).total_seconds())
            d += timedelta(days=1)
    return total


@dataclass(frozen=True)
class ExpansionResult:
    days: tuple[CalendarDay, ...]
    shifts: tuple[ConcreteShift, ...]
    context_days: tuple[CalendarDay, ...]
    context_shifts: tuple[ConcreteShift, ...]
    input_hash: str


def compute_input_hash(model: ScheduleModelInput, period_start: date, period_end: date, ruleset_version: str) -> str:
    payload = {
        "name": model.name,
        "cycle_type": model.cycle_type,
        "anchor_date": model.anchor_date.isoformat(),
        "timezone": model.timezone,
        "legal_profile_code": model.legal_profile_code,
        "contractual_weekly_minutes": model.contractual_weekly_minutes,
        "allow_overtime": model.allow_overtime,
        "has_collective_agreement": model.has_collective_agreement,
        "collective_break_min_minutes": model.collective_break_min_minutes,
        "sunday_policy": model.sunday_policy,
        "strict_5x2": model.strict_5x2,
        "transition_policy_homologated": model.transition_policy_homologated,
        "compensatory_rest_regime": model.compensatory_rest_regime,
        "period_start": period_start.isoformat(),
        "period_end": period_end.isoformat(),
        "ruleset_version": ruleset_version,
        "cycle_days": [
            {
                "index": cd.index,
                "day_type": cd.day_type,
                "events": [
                    {
                        "event_type": ev.event_type,
                        "start": ev.start,
                        "end": ev.end,
                        "end_day_offset": ev.end_day_offset,
                        "breaks": [
                            {
                                "start": b.start,
                                "end": b.end,
                                "start_day_offset": b.start_day_offset,
                                "end_day_offset": b.end_day_offset,
                                "paid": b.paid,
                            }
                            for b in ev.breaks
                        ],
                    }
                    for ev in cd.events
                ],
            }
            for cd in model.cycle_days
        ],
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def expand_schedule(
    model: ScheduleModelInput,
    period_start: date,
    period_end: date,
    ruleset_version: str = "2026.1",
) -> ExpansionResult:
    if period_end < period_start:
        raise ValueError("Data final não pode ser anterior à data inicial.")
    if not model.cycle_days:
        raise ValueError("O modelo precisa de ao menos 1 dia no ciclo.")

    tz = ZoneInfo(model.timezone)
    cycle_len = len(model.cycle_days)
    ordered_days: tuple[CycleDayDefinition, ...] = tuple(sorted(model.cycle_days, key=lambda c: c.index))

    # Context padding so sequence, inter-shift rest, and Sunday rules at period boundaries are exact
    pad_days = max(14, cycle_len)
    ctx_start = period_start - timedelta(days=pad_days)
    ctx_end = period_end + timedelta(days=pad_days)

    raw_shifts: list[ConcreteShift] = []
    day_records: list[tuple[date, str, bool, list[ConcreteShift]]] = []

    curr = ctx_start
    while curr <= ctx_end:
        offset = (curr - model.anchor_date).days % cycle_len
        cday = ordered_days[offset]
        is_holiday = curr in model.holidays
        day_shifts: list[ConcreteShift] = []

        for idx, ev in enumerate(cday.events):
            if ev.event_type != "WORK":
                continue
            start_t = parse_hhmm(ev.start)
            end_t = parse_hhmm(ev.end)
            start_local = datetime.combine(curr, start_t, tzinfo=tz)
            end_local = datetime.combine(curr + timedelta(days=ev.end_day_offset), end_t, tzinfo=tz)
            if end_local <= start_local:
                raise ValueError(f"Horário de saída deve ser posterior à entrada no dia {offset} do ciclo.")

            start_utc = start_local.astimezone(timezone.utc)
            end_utc = end_local.astimezone(timezone.utc)
            presence_sec = int((end_utc - start_utc).total_seconds())

            concrete_breaks: list[ConcreteBreak] = []
            unpaid_cuts: list[tuple[datetime, datetime]] = []
            total_break_sec = 0
            for br in ev.breaks:
                b_start_local = datetime.combine(curr + timedelta(days=br.start_day_offset), parse_hhmm(br.start), tzinfo=tz)
                b_end_local = datetime.combine(curr + timedelta(days=br.end_day_offset), parse_hhmm(br.end), tzinfo=tz)
                if b_end_local <= b_start_local:
                    raise ValueError(f"Intervalo inválido no dia {offset} do ciclo.")
                b_start_utc = b_start_local.astimezone(timezone.utc)
                b_end_utc = b_end_local.astimezone(timezone.utc)
                if b_start_utc < start_utc or b_end_utc > end_utc:
                    raise ValueError(f"Intervalo fora dos limites da jornada no dia {offset} do ciclo.")
                b_sec = int((b_end_utc - b_start_utc).total_seconds())
                total_break_sec += b_sec
                concrete_breaks.append(ConcreteBreak(start_utc=b_start_utc, end_utc=b_end_utc, duration_seconds=b_sec, paid=br.paid))
                if not br.paid:
                    unpaid_cuts.append((b_start_utc, b_end_utc))

            work_segments = subtract_intervals(start_utc, end_utc, unpaid_cuts)
            effective_sec = sum(int((s_e - s_s).total_seconds()) for s_s, s_e in work_segments)
            night_phys_sec = compute_night_seconds(work_segments, tz)
            night_eq_hours = (Decimal(night_phys_sec) / Decimal(NIGHT_HOUR_SECONDS)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)

            cs = ConcreteShift(
                shift_id=f"{curr.isoformat()}-{idx}",
                local_date=curr,
                start_utc=start_utc,
                end_utc=end_utc,
                presence_seconds=presence_sec,
                effective_work_seconds=effective_sec,
                break_seconds=total_break_sec,
                night_physical_seconds=night_phys_sec,
                night_equivalent_hours=night_eq_hours,
                crosses_midnight=end_local.date() > start_local.date(),
                breaks=tuple(concrete_breaks),
                is_night_shift=night_phys_sec > 0,
            )
            day_shifts.append(cs)
            raw_shifts.append(cs)

        day_records.append((curr, cday.day_type, is_holiday, day_shifts))
        curr += timedelta(days=1)

    # Sort all shifts chronologically and compute inter-shift rest & overlap
    raw_shifts.sort(key=lambda s: (s.start_utc, s.end_utc))
    enriched_by_id: dict[str, ConcreteShift] = {}
    for i, sh in enumerate(raw_shifts):
        if i == 0:
            enriched_by_id[sh.shift_id] = sh
        else:
            prev = raw_shifts[i - 1]
            gap = int((sh.start_utc - prev.end_utc).total_seconds())
            enriched_by_id[sh.shift_id] = ConcreteShift(
                shift_id=sh.shift_id,
                local_date=sh.local_date,
                start_utc=sh.start_utc,
                end_utc=sh.end_utc,
                presence_seconds=sh.presence_seconds,
                effective_work_seconds=sh.effective_work_seconds,
                break_seconds=sh.break_seconds,
                night_physical_seconds=sh.night_physical_seconds,
                night_equivalent_hours=sh.night_equivalent_hours,
                crosses_midnight=sh.crosses_midnight,
                breaks=sh.breaks,
                is_night_shift=sh.is_night_shift,
                rest_before_seconds=gap,
                overlaps_previous=gap < 0,
            )

    context_days: list[CalendarDay] = []
    period_days: list[CalendarDay] = []
    period_shifts: list[ConcreteShift] = []
    context_shifts = tuple(enriched_by_id[s.shift_id] for s in raw_shifts)

    for d_date, d_type, is_hol, d_shifts in day_records:
        eshifts = tuple(enriched_by_id[s.shift_id] for s in d_shifts)
        eff_sec = sum(s.effective_work_seconds for s in eshifts)
        night_sec = sum(s.night_physical_seconds for s in eshifts)
        cday_obj = CalendarDay(
            local_date=d_date,
            weekday=d_date.weekday(),
            day_type=d_type,
            is_sunday=d_date.weekday() == 6,
            is_holiday=is_hol,
            shifts=eshifts,
            effective_work_seconds=eff_sec,
            night_physical_seconds=night_sec,
            has_work=len(eshifts) > 0,
        )
        context_days.append(cday_obj)
        if period_start <= d_date <= period_end:
            period_days.append(cday_obj)
            period_shifts.extend(eshifts)

    return ExpansionResult(
        days=tuple(period_days),
        shifts=tuple(period_shifts),
        context_days=tuple(context_days),
        context_shifts=context_shifts,
        input_hash=compute_input_hash(model, period_start, period_end, ruleset_version),
    )
