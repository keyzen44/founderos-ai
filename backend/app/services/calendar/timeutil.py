"""Time-zone, wall-clock and recurrence helpers shared by calendar and tasks.

Rules:
- Everything is stored and compared in UTC.
- Users type wall-clock times in an IANA zone; those are converted to UTC here.
- Recurrence steps on the wall clock of the item's zone, so a 09:00 meeting stays
  at 09:00 local time across daylight-saving changes.
"""

import calendar as _calendar
import datetime as dt
from typing import Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.core.errors import ValidationError
from app.core.time import as_utc

UTC = dt.timezone.utc
LOCAL_FORMAT = "%Y-%m-%dT%H:%M"
# Upper bound on expansion steps; guards against pathological series.
MAX_ITERATIONS = 3000


def zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValidationError(
            "Choose a valid time zone.", details=[{"field": "timezone", "message": "Unknown time zone."}]
        )


def parse_local(value: str, tz_name: str, field: str) -> dt.datetime:
    """Parse a wall-clock string (or an ISO string with an offset) into aware UTC."""
    try:
        parsed = dt.datetime.fromisoformat(value.strip())
    except (ValueError, AttributeError):
        raise ValidationError(
            "Enter a valid date and time.",
            details=[{"field": field, "message": "Use the format YYYY-MM-DDTHH:MM."}],
        )
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=zone(tz_name))
    return parsed.astimezone(UTC)


def local_naive(value: dt.datetime, tz_name: str) -> dt.datetime:
    """Wall-clock time (no tzinfo) of a stored UTC instant in ``tz_name``."""
    return as_utc(value).astimezone(zone(tz_name)).replace(tzinfo=None)


def to_local_wall(value: dt.datetime, tz_name: str) -> str:
    return local_naive(value, tz_name).strftime(LOCAL_FORMAT)


def wall_to_utc(naive: dt.datetime, tz_name: str) -> dt.datetime:
    return naive.replace(tzinfo=zone(tz_name)).astimezone(UTC)


def local_day_bounds(now: dt.datetime, tz_name: str) -> tuple[dt.datetime, dt.datetime]:
    """UTC bounds [start, end) of the local calendar day containing ``now``."""
    local = as_utc(now).astimezone(zone(tz_name))
    start = dt.datetime(local.year, local.month, local.day, tzinfo=zone(tz_name))
    end = start + dt.timedelta(days=1)
    return start.astimezone(UTC), end.astimezone(UTC)


def add_months(value: dt.datetime, months: int) -> dt.datetime:
    """Add calendar months, clamping the day (31 Jan + 1 month = 28/29 Feb)."""
    index = value.month - 1 + months
    year = value.year + index // 12
    month = index % 12 + 1
    day = min(value.day, _calendar.monthrange(year, month)[1])
    return value.replace(year=year, month=month, day=day)


def step_local(first: dt.datetime, recurrence: str, index: int) -> dt.datetime:
    """The ``index``-th wall-clock occurrence of a series (index 0 is the first)."""
    if recurrence == "daily":
        return first + dt.timedelta(days=index)
    if recurrence == "weekly":
        return first + dt.timedelta(weeks=index)
    if recurrence == "monthly":
        return add_months(first, index)
    raise ValueError(f"Unsupported recurrence: {recurrence}")


def occurrences(
    starts_at: dt.datetime,
    ends_at: dt.datetime,
    tz_name: str,
    recurrence: str,
    until: Optional[dt.date],
    win_start: dt.datetime,
    win_end: dt.datetime,
) -> list[tuple[dt.datetime, dt.datetime]]:
    """All occurrences (UTC start, UTC end) that overlap the window [win_start, win_end)."""
    starts_at, ends_at = as_utc(starts_at), as_utc(ends_at)
    win_start, win_end = as_utc(win_start), as_utc(win_end)
    duration = ends_at - starts_at

    if recurrence == "none":
        return [(starts_at, ends_at)] if starts_at < win_end and ends_at > win_start else []

    first = local_naive(starts_at, tz_name)
    if recurrence == "daily":
        period = dt.timedelta(days=1)
    elif recurrence == "weekly":
        period = dt.timedelta(weeks=1)
    else:
        period = None

    # Skip straight to the first candidate; a margin of one step covers rounding.
    first_index = 0
    if period is not None:
        first_index = max(0, int((win_start - starts_at) // period) - 1)

    out: list[tuple[dt.datetime, dt.datetime]] = []
    for index in range(first_index, first_index + MAX_ITERATIONS):
        local = step_local(first, recurrence, index)
        if until is not None and local.date() > until:
            break
        occ_start = wall_to_utc(local, tz_name)
        if occ_start >= win_end:
            break
        occ_end = occ_start + duration
        if occ_end > win_start:
            out.append((occ_start, occ_end))
    return out
