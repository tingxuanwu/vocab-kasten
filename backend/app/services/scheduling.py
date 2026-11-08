"""Spaced-repetition scheduling rules (spec §6.1, §6.2, §6.5, §6.6, §8.3).

Pure functions: no database, web or settings code, and no reading of the real clock. Every
function that needs the current time takes it as `now`, a timezone-aware datetime. Every
`next_review_at` this module computes is in UTC.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

# Interval of a newly completed entry and after "again" (spec §6.6).
FIRST_INTERVAL_DAYS = 1

# Interval after the 1st, 2nd, 3rd, and 4th-or-later consecutive "remembered" (spec §6.6).
# The single source of the interval table; the last value is the cap.
REMEMBERED_INTERVALS_DAYS = (3, 7, 14, 30)

AGAIN = "again"
REMEMBERED = "remembered"
_RESULTS = (AGAIN, REMEMBERED)


class IncompleteEntryError(ValueError):
    """An entry without a meaning was reviewed. Incomplete entries can't be reviewed (spec §6.5)."""


@dataclass(frozen=True)
class Schedule:
    """The scheduling fields of a vocabulary entry."""

    interval_days: int | None
    consecutive_remembered: int
    next_review_at: datetime | None


@dataclass(frozen=True)
class ReviewOutcome:
    """The entry's new schedule plus the interval fields of the review event to store."""

    schedule: Schedule
    previous_interval_days: int | None
    next_interval_days: int


UNSCHEDULED = Schedule(interval_days=None, consecutive_remembered=0, next_review_at=None)


def is_complete(meaning: str | None) -> bool:
    """True if the meaning has content. `str.strip()` decides what is blank, as in `EntryInput`."""
    return meaning is not None and meaning.strip() != ""


def is_due(meaning: str | None, next_review_at: datetime | None, now: datetime) -> bool:
    """True if the entry is complete and `next_review_at` is at or before `now`, compared as instants."""
    _require_aware(now, "now")
    if next_review_at is not None:
        _require_aware(next_review_at, "next_review_at")
    return is_complete(meaning) and next_review_at is not None and next_review_at <= now


def schedule_for_new_entry(meaning: str | None, now: datetime) -> Schedule:
    """The schedule of a newly created entry: due in one day if complete, else unscheduled."""
    _require_aware(now, "now")
    return _first_schedule(now) if is_complete(meaning) else UNSCHEDULED


def schedule_after_edit(
    old_meaning: str | None, new_meaning: str | None, current: Schedule, now: datetime
) -> Schedule:
    """The schedule after the meaning changes from `old_meaning` to `new_meaning` (spec §6.2).

    Becoming complete starts a new schedule, becoming incomplete clears it, and any other
    edit keeps `current` as it is.
    """
    _require_aware(now, "now")
    _require_valid_interval(current.interval_days)
    was_complete, now_complete = is_complete(old_meaning), is_complete(new_meaning)
    if now_complete and not was_complete:
        return _first_schedule(now)
    if was_complete and not now_complete:
        return UNSCHEDULED
    return current


def schedule_after_review(
    meaning: str | None, current: Schedule, result: str, now: datetime
) -> ReviewOutcome:
    """The schedule after a review submitted at `now` with `result` "again" or "remembered" (spec §6.6).

    Raises `IncompleteEntryError` for an entry without a meaning, and `ValueError` for any
    other invalid input.
    """
    if not isinstance(result, str) or result not in _RESULTS:
        raise ValueError(f"result must be one of {_RESULTS}, got {result!r}")
    _require_aware(now, "now")
    if current.consecutive_remembered < 0:
        raise ValueError(
            f"consecutive_remembered must not be negative, got {current.consecutive_remembered}"
        )
    _require_valid_interval(current.interval_days)
    if not is_complete(meaning):
        raise IncompleteEntryError("an entry without a meaning can't be reviewed")

    if result == AGAIN:
        count, interval = 0, FIRST_INTERVAL_DAYS
    else:
        count = current.consecutive_remembered + 1
        interval = REMEMBERED_INTERVALS_DAYS[min(count, len(REMEMBERED_INTERVALS_DAYS)) - 1]
    return ReviewOutcome(
        schedule=Schedule(interval, count, _add_days(now, interval)),
        previous_interval_days=current.interval_days,
        next_interval_days=interval,
    )


def _first_schedule(now: datetime) -> Schedule:
    return Schedule(FIRST_INTERVAL_DAYS, 0, _add_days(now, FIRST_INTERVAL_DAYS))


def _add_days(now: datetime, days: int) -> datetime:
    # Converting to UTC first makes a day exactly 24 hours, even when `now` carries a zone
    # with daylight saving time (aware arithmetic in Python adds wall-clock time).
    return now.astimezone(UTC) + timedelta(days=days)


def _require_aware(value: datetime, name: str) -> None:
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError(f"{name} must be a timezone-aware datetime, got {value!r}")


def _require_valid_interval(interval_days: int | None) -> None:
    if interval_days is not None and interval_days < 1:
        raise ValueError(f"interval_days must be at least 1, got {interval_days}")
