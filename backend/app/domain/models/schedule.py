from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal


@dataclass(frozen=True)
class BreakDefinition:
    start: str
    end: str
    start_day_offset: int = 0
    end_day_offset: int = 0
    paid: bool = False


@dataclass(frozen=True)
class ShiftEventDefinition:
    event_type: str  # WORK, REST_WEEKLY, REST_CYCLE, COMPENSATORY, HOLIDAY, ABSENCE
    start: str
    end: str
    end_day_offset: int = 0
    breaks: tuple[BreakDefinition, ...] = ()
    notes: str = ""


@dataclass(frozen=True)
class CycleDayDefinition:
    index: int
    day_type: str  # WORK, REST_WEEKLY, REST_CYCLE, COMPENSATORY, HOLIDAY, ABSENCE
    events: tuple[ShiftEventDefinition, ...] = ()


@dataclass(frozen=True)
class ScheduleModelInput:
    name: str
    cycle_type: str
    anchor_date: date
    timezone: str
    legal_profile_code: str
    cycle_days: tuple[CycleDayDefinition, ...]
    contractual_weekly_minutes: int | None = None
    post_transition_weekly_minutes: int | None = None
    allow_overtime: bool = False
    has_collective_agreement: bool = False
    collective_break_min_minutes: int | None = None
    sunday_policy: str = "general"  # general | commerce | art386
    strict_5x2: bool = False
    transition_policy_homologated: bool = True
    compensatory_rest_regime: bool = False
    holidays: frozenset[date] = field(default_factory=frozenset)


@dataclass(frozen=True)
class ConcreteBreak:
    start_utc: datetime
    end_utc: datetime
    duration_seconds: int
    paid: bool


@dataclass(frozen=True)
class ConcreteShift:
    shift_id: str
    local_date: date
    start_utc: datetime
    end_utc: datetime
    presence_seconds: int
    effective_work_seconds: int
    break_seconds: int
    night_physical_seconds: int
    night_equivalent_hours: Decimal
    crosses_midnight: bool
    breaks: tuple[ConcreteBreak, ...]
    is_night_shift: bool
    rest_before_seconds: int | None = None
    overlaps_previous: bool = False


@dataclass(frozen=True)
class CalendarDay:
    local_date: date
    weekday: int  # 0=Monday .. 6=Sunday
    day_type: str
    is_sunday: bool
    is_holiday: bool
    shifts: tuple[ConcreteShift, ...]
    effective_work_seconds: int
    night_physical_seconds: int
    has_work: bool
