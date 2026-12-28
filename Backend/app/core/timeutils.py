"""Time rules: store UTC, compute "today" in the gym's own timezone."""

import calendar
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def gym_zone(tz_name: str | None) -> ZoneInfo:
    """The gym's zone, or India time for anything that isn't a known zone name. ZoneInfo
    raises ValueError for keys like "../x" or ones with a NUL, and OSError for some odd
    ones (" " on Windows), not only ZoneInfoNotFoundError."""
    try:
        return ZoneInfo(tz_name or "Asia/Kolkata")
    except (ZoneInfoNotFoundError, ValueError, OSError):
        return ZoneInfo("Asia/Kolkata")


def utcnow() -> datetime:
    return datetime.now(UTC)


def gym_today(tz_name: str | None, now: datetime | None = None) -> date:
    return (now or utcnow()).astimezone(gym_zone(tz_name)).date()


def gym_date(tz_name: str | None, at: datetime) -> date:
    """The gym's calendar day of a stored moment (SQLite hands UTC times back without a zone)."""
    return (at if at.tzinfo else at.replace(tzinfo=UTC)).astimezone(gym_zone(tz_name)).date()


def gym_day_bounds_utc(tz_name: str | None, day: date) -> tuple[datetime, datetime]:
    """UTC start and end of a calendar day in the gym's timezone."""
    zone = gym_zone(tz_name)
    start = datetime.combine(day, time.min, tzinfo=zone)
    end = start + timedelta(days=1)
    return start.astimezone(UTC), end.astimezone(UTC)


def add_months(day: date, months: int) -> date:
    """Calendar-month arithmetic: Jan 31 + 1 month = Feb 28/29."""
    month_index = day.month - 1 + months
    year = day.year + month_index // 12
    month = month_index % 12 + 1
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(day.day, last_day))


def membership_expiry(start: date, months: int) -> date:
    """A membership covers whole calendar months: starts Jan 15, 1 month -> last day Feb 14."""
    return add_months(start, months) - timedelta(days=1)


def week_start(day: date) -> date:
    """Monday of the ISO week the day falls in."""
    return day - timedelta(days=day.weekday())
