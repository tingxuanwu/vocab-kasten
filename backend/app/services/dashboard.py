"""Dashboard statistics for the current calendar week (spec §6.7, openapi.yaml `getDashboardStats`).

Pure functions: no database, web or settings code, and no reading of the real clock. The
caller passes the review events, `now` (timezone-aware) and the time zone that decides
which calendar day each event falls on.

"This week" is the ISO week, Monday to Sunday, in that zone, that contains today. Only
events whose local date is from Monday to today are counted; days after today are 0.
"""

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

DAYS_IN_WEEK = 7

# A lower bound for narrowing events in SQL: Monday 00:00 local is always less than eight
# days before `now`, whatever the zone. The exact decision is made in `weekly_stats`.
QUERY_LOOKBACK = timedelta(days=8)


@dataclass(frozen=True)
class WeeklyStats:
    """Distinct entries reviewed from Monday to today, and the events per day, Monday first."""

    reviewed_this_week: int
    weekly_activity: list[tuple[date, int]]


def week_dates(now: datetime, zone: ZoneInfo) -> list[date]:
    """The seven dates of the calendar week containing `now`'s date in `zone`, Monday first."""
    today = _local_date(now, zone, "now")
    monday = today - timedelta(days=today.weekday())
    return [monday + timedelta(days=offset) for offset in range(DAYS_IN_WEEK)]


def weekly_stats(
    events: Iterable[tuple[int, datetime]], now: datetime, zone: ZoneInfo
) -> WeeklyStats:
    """Stats from `(vocabulary_entry_id, reviewed_at)` pairs.

    Raises `ValueError` if `now` or a `reviewed_at` has no timezone information.
    """
    dates = week_dates(now, zone)
    monday, today = dates[0], _local_date(now, zone, "now")
    counts: Counter[date] = Counter()
    entries: set[int] = set()
    for entry_id, reviewed_at in events:
        day = _local_date(reviewed_at, zone, "reviewed_at")
        if monday <= day <= today:
            counts[day] += 1
            entries.add(entry_id)
    return WeeklyStats(len(entries), [(day, counts[day]) for day in dates])


def _local_date(value: datetime, zone: ZoneInfo, name: str) -> date:
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError(f"{name} must be a timezone-aware datetime, got {value!r}")
    return value.astimezone(zone).date()
