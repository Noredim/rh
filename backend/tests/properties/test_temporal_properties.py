from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from hypothesis import given, strategies as st

from app.domain.calendar.engine import compute_night_seconds, expand_schedule, subtract_intervals
from app.domain.models.schedule import (
    BreakDefinition,
    CycleDayDefinition,
    ScheduleModelInput,
    ShiftEventDefinition,
)


@given(
    shift_hours=st.integers(min_value=2, max_value=14),
    break_offset_min=st.integers(min_value=30, max_value=90),
    break_dur_min=st.integers(min_value=15, max_value=60),
)
def test_segment_sum_preserved_after_break_subtraction(shift_hours: int, break_offset_min: int, break_dur_min: int):
    start = datetime(2027, 5, 10, 19, 0, tzinfo=timezone.utc)
    end = start + timedelta(hours=shift_hours)
    b_start = start + timedelta(minutes=break_offset_min)
    b_end = b_start + timedelta(minutes=break_dur_min)
    if b_end >= end:
        return

    segs = subtract_intervals(start, end, [(b_start, b_end)])
    total_work = sum(int((e - s).total_seconds()) for s, e in segs)
    expected = int((end - start).total_seconds()) - int((b_end - b_start).total_seconds())
    assert total_work == expected


@given(
    start_hour=st.integers(min_value=0, max_value=23),
    duration_hours=st.integers(min_value=1, max_value=12),
)
def test_night_seconds_never_exceed_work_seconds(start_hour: int, duration_hours: int):
    tz = ZoneInfo("America/Cuiaba")
    s_utc = datetime(2027, 6, 15, start_hour, 0, tzinfo=tz).astimezone(timezone.utc)
    e_utc = s_utc + timedelta(hours=duration_hours)
    night_sec = compute_night_seconds([(s_utc, e_utc)], tz)
    assert 0 <= night_sec <= duration_hours * 3600


@given(cycles_shift=st.integers(min_value=-5, max_value=5))
def test_anchor_equivalence_across_full_cycles(cycles_shift: int):
    br = (BreakDefinition(start="12:00", end="13:00"),)
    days = tuple(
        CycleDayDefinition(
            index=i,
            day_type="WORK" if i < 5 else "REST_WEEKLY",
            events=(ShiftEventDefinition(event_type="WORK", start="08:00", end="17:00", breaks=br),) if i < 5 else (),
        )
        for i in range(7)
    )
    base_anchor = date(2027, 1, 4)
    shifted_anchor = base_anchor + timedelta(days=7 * cycles_shift)

    m1 = ScheduleModelInput("A", "weekly", base_anchor, "America/Cuiaba", "CLT_URBAN_GENERAL", days)
    m2 = ScheduleModelInput("A", "weekly", shifted_anchor, "America/Cuiaba", "CLT_URBAN_GENERAL", days)

    e1 = expand_schedule(m1, date(2027, 3, 1), date(2027, 3, 31))
    e2 = expand_schedule(m2, date(2027, 3, 1), date(2027, 3, 31))
    assert [(d.local_date, d.effective_work_seconds) for d in e1.days] == [
        (d.local_date, d.effective_work_seconds) for d in e2.days
    ]
