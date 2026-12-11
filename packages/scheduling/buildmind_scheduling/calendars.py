"""Deterministic working calendars with Asia/Kolkata timezone and half-open intervals."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo

from buildmind_scheduling.models import CalendarHoliday, ConstructionCalendar

DEFAULT_TZ = "Asia/Kolkata"


def default_calendars() -> list[ConstructionCalendar]:
    """Return standard construction calendar templates."""
    return [
        ConstructionCalendar(
            calendarId="cal-mon-sat",
            name="Standard Mon-Sat (8h/day, Asia/Kolkata)",
            calendarVersion=1,
            timezone=DEFAULT_TZ,
            workingWeekdays=[0, 1, 2, 3, 4, 5],
            hoursPerDay=8.0,
            workStartHour=9,
            templateKind="mon_sat",
            assumptions="Monday-Saturday working days; Sunday off; half-open [start, finish) working-day slots.",
        ),
        ConstructionCalendar(
            calendarId="cal-mon-fri",
            name="5-Day Week Mon-Fri (8h/day, Asia/Kolkata)",
            calendarVersion=1,
            timezone=DEFAULT_TZ,
            workingWeekdays=[0, 1, 2, 3, 4],
            hoursPerDay=8.0,
            workStartHour=9,
            templateKind="mon_fri",
            assumptions="Monday-Friday working days; Sat/Sun off; half-open [start, finish) working-day slots.",
        ),
        ConstructionCalendar(
            calendarId="cal-continuous",
            name="Continuous 7-Day Operation (Golden / Explicit Shift)",
            calendarVersion=1,
            timezone=DEFAULT_TZ,
            workingWeekdays=[0, 1, 2, 3, 4, 5, 6],
            hoursPerDay=8.0,
            workStartHour=8,
            templateKind="continuous",
            assumptions="7-day continuous operation when explicitly authorized; half-open intervals.",
        ),
    ]


def parse_iso_date(value: str) -> date:
    return date.fromisoformat(value[:10])


def format_iso_date(d: date) -> str:
    return d.isoformat()


def to_tz_datetime(d: date, hour: int = 9, tz_name: str = DEFAULT_TZ) -> datetime:
    return datetime(d.year, d.month, d.day, hour, 0, 0, tzinfo=ZoneInfo(tz_name))


def _holiday_dates(cal: ConstructionCalendar) -> set[str]:
    return {h.date[:10] for h in cal.holidays}


def _exception_map(cal: ConstructionCalendar) -> dict[str, bool]:
    return {ex.date[:10]: ex.isWorking for ex in cal.exceptions}


def is_working_day(cal: ConstructionCalendar, d: date) -> bool:
    """Return True if calendar date `d` is a working day."""
    key = d.isoformat()
    exc = _exception_map(cal)
    if key in exc:
        return exc[key]
    if key in _holiday_dates(cal):
        return False
    return d.weekday() in cal.workingWeekdays


def next_working_day(cal: ConstructionCalendar, d: date) -> date:
    """Return `d` if working, otherwise the earliest subsequent working date."""
    cur = d
    for _ in range(3660):
        if is_working_day(cal, cur):
            return cur
        cur += timedelta(days=1)
    raise ValueError(f"Calendar '{cal.calendarId}' has no working days within 10 years.")


def prev_working_day(cal: ConstructionCalendar, d: date) -> date:
    """Return `d` if working, otherwise the latest preceding working date."""
    cur = d
    for _ in range(3660):
        if is_working_day(cal, cur):
            return cur
        cur -= timedelta(days=1)
    raise ValueError(f"Calendar '{cal.calendarId}' has no working days within 10 preceding years.")


def _cal_cache_key(cal: ConstructionCalendar) -> tuple[object, ...]:
    return (
        cal.calendarId,
        cal.calendarVersion,
        tuple(cal.workingWeekdays),
        tuple(sorted(h.date[:10] for h in cal.holidays)),
        tuple(sorted((ex.date[:10], ex.isWorking) for ex in cal.exceptions)),
    )


@lru_cache(maxsize=64)
def _build_working_lut(
    cal_key: tuple[object, ...], origin_date: date
) -> tuple[date, list[date], list[date], dict[date, int]]:
    weekdays = set(cal_key[2])  # type: ignore[arg-type]
    holidays = set(cal_key[3])  # type: ignore[arg-type]
    exceptions = dict(cal_key[4])  # type: ignore[arg-type]

    def _works(d: date) -> bool:
        k = d.isoformat()
        if k in exceptions:
            return bool(exceptions[k])
        if k in holidays:
            return False
        return d.weekday() in weekdays

    anchor = origin_date
    for _ in range(3660):
        if _works(anchor):
            break
        anchor += timedelta(days=1)

    fwd: list[date] = [anchor]
    d_to_off: dict[date, int] = {anchor: 0}
    cur = anchor
    for _ in range(4200):
        cur += timedelta(days=1)
        if _works(cur):
            d_to_off[cur] = len(fwd)
            fwd.append(cur)

    bwd: list[date] = [anchor]
    cur = anchor
    for _ in range(400):
        cur -= timedelta(days=1)
        if _works(cur):
            d_to_off[cur] = -len(bwd)
            bwd.append(cur)

    return (anchor, fwd, bwd, d_to_off)


def working_day_date_at_offset(
    cal: ConstructionCalendar, origin_date: date, working_offset: float
) -> date:
    """
    O(1) lookup mapping half-open working-day offset to calendar date.
    """
    anchor, fwd, bwd, _ = _build_working_lut(_cal_cache_key(cal), origin_date)
    steps = int(round(working_offset))
    if 0 <= steps < len(fwd):
        return fwd[steps]
    if steps < 0 and -steps < len(bwd):
        return bwd[-steps]
    # Fallback beyond LUT horizon
    cur = anchor
    if steps >= 0:
        done = 0
        while done < steps:
            cur += timedelta(days=1)
            if is_working_day(cal, cur):
                done += 1
        return cur
    done = 0
    while done > steps:
        cur -= timedelta(days=1)
        if is_working_day(cal, cur):
            done -= 1
    return cur


def working_finish_display_date(
    cal: ConstructionCalendar,
    origin_date: date,
    start_offset: float,
    finish_offset: float,
) -> date:
    """
    Inclusive last working calendar day occupied by [start_offset, finish_offset).
    For 0-duration milestones, returns start working day.
    """
    dur = finish_offset - start_offset
    if dur <= 1e-6:
        return working_day_date_at_offset(cal, origin_date, start_offset)
    last_slot = max(start_offset, finish_offset - 1.0)
    return working_day_date_at_offset(cal, origin_date, last_slot)


def working_offset_from_date(
    cal: ConstructionCalendar, origin_date: date, target_date: date
) -> float:
    """O(1) lookup returning signed working days from `next_working_day(origin_date)` to `target_date`."""
    anchor, _, _, d_to_off = _build_working_lut(_cal_cache_key(cal), origin_date)
    if target_date in d_to_off:
        return float(d_to_off[target_date])
    eff = next_working_day(cal, target_date)
    if eff in d_to_off:
        return float(d_to_off[eff])
    count = 0
    cur = anchor
    if target_date > anchor:
        while cur < target_date:
            if is_working_day(cal, cur):
                count += 1
            cur += timedelta(days=1)
        return float(count)
    while cur > target_date:
        cur -= timedelta(days=1)
        if is_working_day(cal, cur):
            count -= 1
    return float(count)


def add_working_duration(
    cal: ConstructionCalendar, start_date: date, working_days: float
) -> tuple[date, date]:
    """
    Given a proposed start date and working duration >= 0:
    returns (effective_start_date, inclusive_finish_date).
    """
    eff_start = next_working_day(cal, start_date)
    if working_days <= 1e-6:
        return (eff_start, eff_start)
    # 1 working day starting on Monday finishes Monday evening (inclusive Mon).
    slots_to_advance = max(0, int(round(working_days)) - 1)
    cur = eff_start
    advanced = 0
    while advanced < slots_to_advance:
        cur += timedelta(days=1)
        if is_working_day(cal, cur):
            advanced += 1
    return (eff_start, cur)


def working_duration_between(
    cal: ConstructionCalendar, start_date: date, end_date_inclusive: date
) -> int:
    """Count working days in inclusive [start_date, end_date_inclusive]."""
    if end_date_inclusive < start_date:
        return 0
    cnt = 0
    cur = start_date
    while cur <= end_date_inclusive:
        if is_working_day(cal, cur):
            cnt += 1
        cur += timedelta(days=1)
    return cnt


def calendar_map(
    calendars: list[ConstructionCalendar],
) -> dict[str, ConstructionCalendar]:
    by_id = {c.calendarId: c for c in default_calendars()}
    for c in calendars:
        by_id[c.calendarId] = c
    return by_id


def sample_indian_holiday_pack(year: int = 2026) -> list[CalendarHoliday]:
    """User-importable sample template holidays (explicitly source-tagged; not official statutory gazette)."""
    return [
        CalendarHoliday(
            date=f"{year}-01-26",
            name="Republic Day (Illustrative Template)",
            source="BuildMind Illustrative Template (verify local gazette)",
            year=year,
        ),
        CalendarHoliday(
            date=f"{year}-08-15",
            name="Independence Day (Illustrative Template)",
            source="BuildMind Illustrative Template (verify local gazette)",
            year=year,
        ),
        CalendarHoliday(
            date=f"{year}-10-02",
            name="Gandhi Jayanti (Illustrative Template)",
            source="BuildMind Illustrative Template (verify local gazette)",
            year=year,
        ),
    ]
