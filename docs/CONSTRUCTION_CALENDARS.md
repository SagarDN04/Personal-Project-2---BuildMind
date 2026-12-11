# Construction Working Calendars (`calendars.py`)

Implemented in [calendars.py](file:///C:/Sagar/Personal%20Project%202/BuildMind/packages/scheduling/buildmind_scheduling/calendars.py).

## Templates & Defaults
- **Default Timezone**: `Asia/Kolkata` (`zoneinfo.ZoneInfo`).
- **Seeded Templates** (`construction_calendars`):
  - `cal-mon-sat`: Standard Mon–Sat (`workingWeekdays = [0,1,2,3,4,5]`, 8h/day, start `09:00`).
  - `cal-mon-fri`: 5-Day Week Mon–Fri (`workingWeekdays = [0,1,2,3,4]`, 8h/day).
  - `cal-continuous`: 7-Day Continuous Operation (`workingWeekdays = [0..6]`).

## Half-Open Interval Convention & O(1) Lookup
- An activity starting at working offset `0` with duration `D = 3` occupies working days `[0, 1, 2]` with half-open finish offset `3.0`, displaying inclusive finish date at working slot `ceil(finish) - 1`. Milestones (`D = 0`) display start date equal to finish date.
- Supported helpers: `is_working_day`, `next_working_day`, `prev_working_day`, `add_working_duration`, `working_duration_between`, `working_day_date_at_offset`, and `working_offset_from_date` (accelerated via `@lru_cache` date lookup table `_build_working_lut` for O(1) resolution across 1,000+ activities).
- **Holidays**: User-configurable holiday dates (`CalendarHoliday`) and exceptions (`CalendarException`). Sample holiday packs are explicitly labelled illustrative templates rather than official Maharashtra gazette schedules.
