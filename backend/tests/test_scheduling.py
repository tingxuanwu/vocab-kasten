# Issue #4: the scheduling service. Pure functions with a fixed `now`; no database, no web code.
import ast
import copy
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from app.schemas import EntryInput, ReviewResult
from app.services import scheduling
from app.services.scheduling import (
    IncompleteEntryError,
    ReviewOutcome,
    Schedule,
    is_complete,
    is_due,
    schedule_after_edit,
    schedule_after_review,
    schedule_for_new_entry,
)

T0 = datetime(2026, 1, 10, 12, tzinfo=UTC)
PAST = T0 - timedelta(days=3)
ONE_DAY = timedelta(days=1)
PLUS_ONE = timezone(timedelta(hours=1))
NAIVE = datetime(2026, 1, 10, 12)

BLANK_MEANINGS = [None, "", " ", "   ", "\t\n", " ", "　"]
NON_BLANK_MEANINGS = ["apples", " apples ", "a"]
ZERO_WIDTH_SPACE = "​"

NEW = Schedule(interval_days=1, consecutive_remembered=0, next_review_at=T0 + ONE_DAY)
UNSCHEDULED = Schedule(interval_days=None, consecutive_remembered=0, next_review_at=None)
VALID_INTERVALS = {1, 3, 7, 14, 30}


def review(current: Schedule, result: str, now: datetime = T0, meaning: str = "apples") -> ReviewOutcome:
    return schedule_after_review(meaning, current, result, now)


# --- The module ---------------------------------------------------------------------------


def test_service_imports_no_web_database_or_settings_code():
    source = Path(scheduling.__file__).read_text()
    imported = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module or "")
    forbidden = ("fastapi", "sqlalchemy", "pydantic", "app.models", "app.schemas", "app.database", "app.config")
    assert not [m for m in imported if m.split(".")[0] in forbidden or m.startswith(forbidden)]
    assert imported <= {"dataclasses", "datetime"}


def test_service_never_reads_the_real_clock():
    for path in Path(scheduling.__file__).parent.glob("*.py"):
        source = path.read_text()
        for call in ("datetime.now", "utcnow", "date.today", "time.time"):
            assert call not in source, f"{path.name} uses {call}"


def test_schedule_and_review_outcome_are_frozen():
    with pytest.raises(AttributeError):
        NEW.interval_days = 3  # type: ignore[misc]
    with pytest.raises(AttributeError):
        review(NEW, "remembered").next_interval_days = 7  # type: ignore[misc]


def test_incomplete_entry_error_is_a_value_error():
    assert issubclass(IncompleteEntryError, ValueError)


def test_functions_do_not_change_their_arguments():
    current = Schedule(interval_days=7, consecutive_remembered=2, next_review_at=PAST)
    before = copy.deepcopy(current)
    now = datetime(2026, 1, 10, 13, 30, tzinfo=PLUS_ONE)
    now_before = copy.deepcopy(now)

    schedule_for_new_entry("apples", now)
    schedule_after_edit("apples", None, current, now)
    schedule_after_edit(None, "apples", current, now)
    schedule_after_review("apples", current, "remembered", now)
    schedule_after_review("apples", current, "again", now)
    is_due("apples", current.next_review_at, now)

    assert current == before
    assert now == now_before and now.tzinfo is PLUS_ONE


# --- Complete -----------------------------------------------------------------------------


@pytest.mark.parametrize("meaning", BLANK_MEANINGS)
def test_blank_meaning_is_not_complete(meaning):
    assert is_complete(meaning) is False


@pytest.mark.parametrize("meaning", NON_BLANK_MEANINGS)
def test_meaning_with_content_is_complete(meaning):
    original = meaning
    assert is_complete(meaning) is True
    assert meaning == original


@pytest.mark.parametrize("meaning", BLANK_MEANINGS + NON_BLANK_MEANINGS + [ZERO_WIDTH_SPACE])
def test_is_complete_agrees_with_entry_input(meaning):
    assert is_complete(meaning) == (EntryInput(term="x", meaning=meaning).meaning is not None)


def test_zero_width_space_counts_as_a_meaning():
    assert is_complete(ZERO_WIDTH_SPACE) is True


# --- New entry ----------------------------------------------------------------------------


@pytest.mark.parametrize("meaning", NON_BLANK_MEANINGS)
def test_new_entry_with_a_meaning_is_due_in_one_day(meaning):
    assert schedule_for_new_entry(meaning, T0) == Schedule(1, 0, T0 + ONE_DAY)


@pytest.mark.parametrize("meaning", BLANK_MEANINGS)
def test_new_entry_without_a_meaning_is_unscheduled(meaning):
    assert schedule_for_new_entry(meaning, T0) == UNSCHEDULED


# --- Edit ---------------------------------------------------------------------------------

STALE = Schedule(interval_days=30, consecutive_remembered=5, next_review_at=PAST)
LONG_STREAK = Schedule(interval_days=30, consecutive_remembered=4, next_review_at=PAST)


@pytest.mark.parametrize("old", BLANK_MEANINGS)
def test_adding_a_meaning_starts_a_one_day_schedule(old):
    assert schedule_after_edit(old, "apples", UNSCHEDULED, T0) == Schedule(1, 0, T0 + ONE_DAY)


def test_adding_a_meaning_ignores_a_stale_current_schedule():
    assert schedule_after_edit(None, "apples", STALE, T0) == Schedule(1, 0, T0 + ONE_DAY)


@pytest.mark.parametrize("new", BLANK_MEANINGS)
def test_clearing_the_meaning_clears_the_schedule(new):
    assert schedule_after_edit("apples", new, LONG_STREAK, T0) == UNSCHEDULED


@pytest.mark.parametrize("new", ["apple", " apples ", "apples"])
def test_changing_a_meaning_to_another_meaning_keeps_the_schedule(new):
    # LONG_STREAK is overdue (next_review_at in the past); it stays overdue.
    assert schedule_after_edit("apples", new, LONG_STREAK, T0) is LONG_STREAK


@pytest.mark.parametrize("old, new", [(None, "   "), ("", None), (None, None)])
def test_blank_to_blank_keeps_the_schedule(old, new):
    current = Schedule(None, 0, None)
    assert schedule_after_edit(old, new, current, T0) is current


def test_re_completing_after_a_clear_restarts_the_schedule():
    cleared = schedule_after_edit("apples", None, LONG_STREAK, T0)
    assert cleared == UNSCHEDULED
    later = T0 + timedelta(days=2, hours=3)
    assert schedule_after_edit(None, "apples", cleared, later) == Schedule(1, 0, later + ONE_DAY)


# --- Review -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "count_before, count_after, interval",
    [(0, 1, 3), (1, 2, 7), (2, 3, 14), (3, 4, 30), (4, 5, 30), (29, 30, 30), (100, 101, 30)],
)
def test_remembered_uses_the_interval_for_the_new_count(count_before, count_after, interval):
    current = Schedule(interval_days=30, consecutive_remembered=count_before, next_review_at=T0)
    outcome = review(current, "remembered")
    assert outcome.schedule == Schedule(interval, count_after, T0 + timedelta(days=interval))
    assert outcome.next_interval_days == interval


def test_remembered_interval_is_capped_at_thirty_days_while_the_count_keeps_growing():
    current = NEW
    for expected_count in range(1, 60):
        current = review(current, "remembered").schedule
        assert current.consecutive_remembered == expected_count
        assert current.interval_days <= 30
    assert current.interval_days == 30


def test_five_remembered_in_a_row_from_a_new_entry_give_3_7_14_30_30():
    current, now = NEW, T0 + ONE_DAY
    intervals, counts = [], []
    for _ in range(5):
        current = review(current, "remembered", now=now).schedule
        intervals.append(current.interval_days)
        counts.append(current.consecutive_remembered)
        now = current.next_review_at
    assert intervals == [3, 7, 14, 30, 30]
    assert counts == [1, 2, 3, 4, 5]


@pytest.mark.parametrize("count_before, interval_before", [(0, 1), (1, 3), (4, 30), (12, 30)])
def test_again_resets_to_one_day_whatever_the_count(count_before, interval_before):
    current = Schedule(interval_before, count_before, T0)
    assert review(current, "again").schedule == Schedule(1, 0, T0 + ONE_DAY)


def test_remembered_after_again_after_a_long_streak_starts_over_at_three_days():
    reset = review(Schedule(30, 12, T0), "again").schedule
    later = T0 + ONE_DAY
    assert review(reset, "remembered", now=later).schedule == Schedule(3, 1, later + timedelta(days=3))


@pytest.mark.parametrize("result", ["again", "remembered"])
def test_next_review_at_is_now_plus_the_interval_keeping_seconds_and_microseconds(result):
    now = datetime(2026, 1, 10, 12, 34, 56, 789012, tzinfo=UTC)
    outcome = review(Schedule(7, 2, T0), result, now=now)
    assert outcome.schedule.next_review_at == now + timedelta(days=outcome.schedule.interval_days)
    assert outcome.schedule.next_review_at.second == 56
    assert outcome.schedule.next_review_at.microsecond == 789012


def test_new_entry_next_review_at_keeps_seconds_and_microseconds():
    now = datetime(2026, 1, 10, 12, 34, 56, 789012, tzinfo=UTC)
    assert schedule_for_new_entry("apples", now).next_review_at == now + ONE_DAY
    assert schedule_after_edit(None, "apples", UNSCHEDULED, now).next_review_at == now + ONE_DAY


def test_first_review_of_a_new_entry_reports_previous_interval_one():
    outcome = review(NEW, "remembered", now=T0 + ONE_DAY)
    assert (outcome.previous_interval_days, outcome.next_interval_days) == (1, 3)


def test_remembered_after_thirty_days_reports_previous_and_next_thirty():
    outcome = review(Schedule(30, 4, T0), "remembered")
    assert (outcome.previous_interval_days, outcome.next_interval_days) == (30, 30)


def test_again_after_fourteen_days_reports_previous_fourteen_next_one():
    outcome = review(Schedule(14, 3, T0), "again")
    assert (outcome.previous_interval_days, outcome.next_interval_days) == (14, 1)


@pytest.mark.parametrize("result", ["again", "remembered"])
def test_next_interval_days_equals_the_new_interval(result):
    outcome = review(Schedule(7, 2, T0), result)
    assert outcome.next_interval_days == outcome.schedule.interval_days


@pytest.mark.parametrize("result, expected", [("remembered", Schedule(7, 2, T0 + timedelta(days=7))), ("again", NEW)])
def test_review_with_a_null_stored_interval_schedules_from_the_count(result, expected):
    legacy = Schedule(interval_days=None, consecutive_remembered=1, next_review_at=None)
    outcome = review(legacy, result)
    assert outcome.schedule == expected
    assert outcome.previous_interval_days is None


def test_early_review_reschedules_from_the_review_time():
    completed = schedule_for_new_entry("apples", T0)
    an_hour_later = T0 + timedelta(hours=1)
    assert not is_due("apples", completed.next_review_at, an_hour_later)
    outcome = review(completed, "remembered", now=an_hour_later)
    assert outcome.schedule.next_review_at == an_hour_later + timedelta(days=3)


@pytest.mark.parametrize("meaning", BLANK_MEANINGS)
@pytest.mark.parametrize("result", ["again", "remembered"])
def test_reviewing_an_incomplete_entry_raises_incomplete_entry_error(meaning, result):
    with pytest.raises(IncompleteEntryError):
        schedule_after_review(meaning, NEW, result, T0)


@pytest.mark.parametrize("result", [ReviewResult.again, ReviewResult.remembered])
def test_review_accepts_review_result_members(result):
    assert review(NEW, result) == review(NEW, str(result.value))


@pytest.mark.parametrize("result", ["maybe", "Remembered", "AGAIN", "", " again", None, 1])
def test_unknown_review_result_raises_value_error(result):
    with pytest.raises(ValueError):
        review(NEW, result)


# --- Due ----------------------------------------------------------------------------------


def test_entry_due_exactly_now_is_due():
    assert is_due("apples", T0, T0) is True


def test_entry_due_one_microsecond_later_is_not_due():
    assert is_due("apples", T0 + timedelta(microseconds=1), T0) is False


def test_entry_due_one_microsecond_earlier_is_due():
    assert is_due("apples", T0 - timedelta(microseconds=1), T0) is True


def test_complete_entry_without_next_review_at_is_not_due():
    assert is_due("apples", None, T0) is False


@pytest.mark.parametrize("meaning", BLANK_MEANINGS)
def test_incomplete_entry_is_not_due_even_with_a_past_next_review_at(meaning):
    assert is_due(meaning, PAST, T0) is False


def test_due_compares_instants_not_clock_readings():
    ten_utc = datetime(2026, 1, 10, 10, tzinfo=UTC)
    # 11:00 +01:00 is 10:00 Z: the same instant, so due.
    assert is_due("apples", ten_utc, datetime(2026, 1, 10, 11, tzinfo=PLUS_ONE)) is True
    # 10:59 +01:00 is 09:59 Z: before 10:00 Z, so not due, although 10:59 reads later.
    ten_offset_zero = datetime(2026, 1, 10, 10, tzinfo=timezone(timedelta(0)))
    assert is_due("apples", ten_offset_zero, datetime(2026, 1, 10, 10, 59, tzinfo=PLUS_ONE)) is False


# --- Time zones ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "call",
    [
        lambda now: schedule_for_new_entry("apples", now),
        lambda now: schedule_for_new_entry(None, now),
        lambda now: schedule_after_edit(None, "apples", UNSCHEDULED, now),
        lambda now: schedule_after_edit("apples", "apple", NEW, now),
        lambda now: schedule_after_review("apples", NEW, "remembered", now),
        lambda now: is_due("apples", T0, now),
        lambda now: is_due(None, None, now),
    ],
    ids=["new", "new-blank", "edit-complete", "edit-unchanged", "review", "due", "due-blank"],
)
def test_naive_now_raises_value_error(call):
    with pytest.raises(ValueError):
        call(NAIVE)


@pytest.mark.parametrize("meaning", ["apples", None])
def test_naive_next_review_at_raises_value_error(meaning):
    with pytest.raises(ValueError):
        is_due(meaning, NAIVE, T0)


def test_next_review_at_is_returned_in_utc_when_now_is_in_another_zone():
    now = datetime(2026, 1, 10, 10, 30, tzinfo=PLUS_ONE)
    expected = datetime(2026, 1, 11, 9, 30, tzinfo=UTC)
    results = [
        schedule_for_new_entry("apples", now).next_review_at,
        schedule_after_edit(None, "apples", UNSCHEDULED, now).next_review_at,
        review(Schedule(3, 1, T0), "again", now=now).schedule.next_review_at,
    ]
    for result in results:
        assert result == expected
        assert result.tzinfo is UTC
        assert (result.year, result.month, result.day, result.hour, result.minute) == (2026, 1, 11, 9, 30)


def test_remembered_next_review_at_is_utc_when_now_is_in_another_zone():
    now = datetime(2026, 1, 10, 10, 30, tzinfo=PLUS_ONE)
    result = review(NEW, "remembered", now=now).schedule.next_review_at
    assert result.tzinfo is UTC
    assert result == datetime(2026, 1, 13, 9, 30, tzinfo=UTC)


def test_a_day_is_24_hours_across_the_daylight_saving_change():
    berlin = ZoneInfo("Europe/Berlin")
    now = datetime(2026, 10, 24, 12, tzinfo=berlin)
    assert now.astimezone(UTC) == datetime(2026, 10, 24, 10, tzinfo=UTC)
    result = schedule_for_new_entry("apples", now).next_review_at
    assert result == datetime(2026, 10, 25, 10, tzinfo=UTC)
    assert result.tzinfo is UTC
    assert result.astimezone(berlin).hour == 11


# --- Guarding inputs ----------------------------------------------------------------------


@pytest.mark.parametrize("result", ["again", "remembered"])
def test_negative_stored_count_raises_value_error(result):
    with pytest.raises(ValueError):
        review(Schedule(3, -1, T0), result)


@pytest.mark.parametrize("interval", [0, -1, -30])
@pytest.mark.parametrize("result", ["again", "remembered"])
def test_review_with_a_zero_or_negative_interval_raises_value_error(interval, result):
    with pytest.raises(ValueError):
        review(Schedule(interval, 1, T0), result)


@pytest.mark.parametrize("interval", [0, -1])
@pytest.mark.parametrize("old, new", [("apples", "apple"), (None, "apples"), ("apples", None), (None, "")])
def test_edit_with_a_zero_or_negative_interval_raises_value_error(interval, old, new):
    with pytest.raises(ValueError):
        schedule_after_edit(old, new, Schedule(interval, 1, T0), T0)


def test_long_mixed_sequence_only_returns_the_allowed_intervals():
    pattern = "RRRRRARRAARRRRRRRARARRRRRRRRRRAAARRRRRRRRRRRRRRRRRRRRA"
    current, now = schedule_for_new_entry("apples", T0), T0
    assert current.interval_days in VALID_INTERVALS
    for step, letter in enumerate(pattern):
        now = now + timedelta(days=step % 5, minutes=17)
        outcome = review(current, "remembered" if letter == "R" else "again", now=now)
        current = outcome.schedule
        assert current.interval_days in VALID_INTERVALS, f"step {step}"
        assert outcome.next_interval_days in VALID_INTERVALS
        assert outcome.previous_interval_days in VALID_INTERVALS
        assert current.next_review_at == now + timedelta(days=current.interval_days)
    cleared = schedule_after_edit("apples", "  ", current, now)
    assert cleared.interval_days is None
