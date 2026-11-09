"""Dashboard stats: the calendar-week service and GET /api/dashboard (#8, openapi.yaml `Dashboard`).

The clock fixture starts at 2026-01-10T12:00:00Z, a Saturday, in the week Monday 2026-01-05
to Sunday 2026-01-11.
"""

import os
import subprocess
import sys
import textwrap
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import text

from app.models import ReviewEvent
from app.services.dashboard import week_dates, weekly_stats
from tests.conftest import CLOCK_START
from tests.test_reviews import put, reviewed, strasse  # noqa: F401 (strasse is a fixture)

UTC_ZONE = ZoneInfo("UTC")
BERLIN = ZoneInfo("Europe/Berlin")

FIRST_WEEK = [f"2026-01-{day:02d}" for day in range(5, 12)]
SECOND_WEEK = [f"2026-01-{day:02d}" for day in range(12, 19)]


def at(text_value: str) -> datetime:
    return datetime.fromisoformat(text_value.replace("Z", "+00:00"))


def stats(client, **params) -> dict:
    response = client.get("/api/dashboard", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def dates_of(body: dict) -> list[str]:
    return [day["date"] for day in body["weekly_activity"]]


def counts_of(body: dict) -> dict[str, int]:
    return {day["date"]: day["count"] for day in body["weekly_activity"]}


def add_event(db, entry_id: str, reviewed_at: str, result: str = "remembered") -> None:
    """Store a review event at an exact time, bypassing the API (like `add_review_events`)."""
    db.add(
        ReviewEvent(
            vocabulary_entry_id=int(entry_id),
            reviewed_at=at(reviewed_at),
            result=result,
            previous_interval_days=1,
            next_interval_days=3 if result == "remembered" else 1,
        )
    )
    db.commit()


def advance_to(clock, moment: str) -> None:
    """Move the clock forward to an exact time, through `clock.advance`."""
    clock.advance(seconds=(at(moment) - clock.now).total_seconds())


def delete(client, entry_id: str) -> None:
    assert client.delete(f"/api/entries/{entry_id}").status_code == 204


@pytest.fixture
def words(make_entry):
    """Two complete entries and one captured without a meaning."""
    return (
        make_entry(term="die Straße", meaning="the street"),
        make_entry(term="Feierabend machen", meaning="to finish work for the day"),
        make_entry(term="Äpfel"),
    )


# --- Service: calendar week, no database ---------------------------------------


def test_week_is_monday_to_sunday_around_a_saturday():
    expected = [date(2026, 1, 5) + timedelta(days=i) for i in range(7)]

    assert week_dates(CLOCK_START, UTC_ZONE) == expected


@pytest.mark.parametrize(
    ("now", "first"),
    [
        ("2026-01-11T23:59:59Z", date(2026, 1, 5)),  # Sunday, last moment of the week
        ("2026-01-12T00:00:00Z", date(2026, 1, 12)),  # Monday, first moment of the next week
    ],
)
def test_week_rolls_over_at_monday_midnight(now, first):
    assert week_dates(at(now), UTC_ZONE)[0] == first


def test_service_counts_distinct_entries_and_every_event_per_day():
    events = [
        (1, at("2026-01-06T08:00:00Z")),
        (1, at("2026-01-06T09:00:00Z")),
        (1, at("2026-01-06T09:00:00Z")),
        (2, at("2026-01-06T10:00:00Z")),
        (2, at("2026-01-08T10:00:00Z")),
    ]

    result = weekly_stats(events, CLOCK_START, UTC_ZONE)

    assert result.reviewed_this_week == 2
    assert dict(result.weekly_activity)[date(2026, 1, 6)] == 4
    assert dict(result.weekly_activity)[date(2026, 1, 8)] == 1
    assert sum(count for _, count in result.weekly_activity) == 5


def test_service_ignores_events_before_monday_and_after_today():
    events = [
        (1, at("2026-01-04T23:59:59Z")),  # Sunday of the previous week
        (2, at("2026-01-11T09:00:00Z")),  # tomorrow
        (3, at("2026-01-10T20:00:00Z")),  # later today
    ]

    result = weekly_stats(events, CLOCK_START, UTC_ZONE)

    assert result.reviewed_this_week == 1
    assert [count for _, count in result.weekly_activity] == [0, 0, 0, 0, 0, 1, 0]


def test_service_assigns_events_to_local_dates():
    event = [(1, at("2026-01-09T23:30:00Z"))]

    assert dict(weekly_stats(event, CLOCK_START, BERLIN).weekly_activity)[date(2026, 1, 10)] == 1
    assert dict(weekly_stats(event, CLOCK_START, UTC_ZONE).weekly_activity)[date(2026, 1, 9)] == 1


def test_service_rejects_now_without_timezone_information():
    with pytest.raises(ValueError, match="now"):
        weekly_stats([], datetime(2026, 1, 10, 12), UTC_ZONE)
    with pytest.raises(ValueError, match="now"):
        week_dates(datetime(2026, 1, 10, 12), UTC_ZONE)


def test_service_rejects_an_event_without_timezone_information():
    with pytest.raises(ValueError, match="reviewed_at"):
        weekly_stats([(1, datetime(2026, 1, 9, 12))], CLOCK_START, UTC_ZONE)


# --- Route and shape -----------------------------------------------------------


def test_dashboard_has_exactly_the_three_fields_and_date_count_items(client, words):
    body = stats(client)

    assert set(body) == {"total_entries", "reviewed_this_week", "weekly_activity"}
    for item in body["weekly_activity"]:
        assert set(item) == {"date", "count"}
        assert date.fromisoformat(item["date"]).isoformat() == item["date"]
        assert isinstance(item["count"], int)


def test_dashboard_route_in_the_generated_schema(client):
    operation = client.get("/openapi.json").json()["paths"]["/api/dashboard"]["get"]

    assert operation["tags"] == ["Dashboard"]
    assert operation["operationId"] == "getDashboardStats"
    [parameter] = operation["parameters"]
    assert parameter["name"] == "timezone"
    assert parameter["in"] == "query"
    assert parameter["required"] is False
    assert parameter["schema"]["type"] == "string"
    assert parameter["schema"]["default"] == "UTC"
    assert operation["responses"]["200"]["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/DashboardStats"
    }
    assert operation["responses"]["422"]["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/HTTPValidationError"
    }


def test_empty_database_returns_zeros_for_the_current_week(client):
    assert stats(client) == {
        "total_entries": 0,
        "reviewed_this_week": 0,
        "weekly_activity": [{"date": day, "count": 0} for day in FIRST_WEEK],
    }


# --- Total ---------------------------------------------------------------------


def test_total_counts_complete_and_incomplete_entries(client, words):
    assert stats(client)["total_entries"] == 3


def test_total_includes_never_reviewed_entries_and_entries_from_earlier_weeks(
    client, clock, make_entry, strasse
):
    clock.advance(days=10)  # Tuesday 2026-01-20, a later week than strasse's creation
    make_entry(term="Äpfel")

    body = stats(client)

    assert body["total_entries"] == 2
    assert body["reviewed_this_week"] == 0


def test_deleting_an_entry_lowers_the_total_by_one(client, words):
    delete(client, words[0]["id"])

    assert stats(client)["total_entries"] == 2


# --- Reviewed this week and daily activity -------------------------------------


def test_word_reviewed_three_times_counts_once_but_each_review_counts_on_its_day(
    client, clock, words
):
    street, after_work, _ = words
    for _ in range(3):
        reviewed(client, street["id"])
    reviewed(client, after_work["id"], "again")

    body = stats(client)

    assert body["reviewed_this_week"] == 2
    assert counts_of(body)["2026-01-10"] == 4


def test_word_reviewed_on_three_days_counts_once_and_once_on_each_day(client, db, strasse):
    for moment in ("2026-01-05T08:00:00Z", "2026-01-07T19:00:00Z", "2026-01-10T07:00:00Z"):
        add_event(db, strasse["id"], moment)

    body = stats(client)

    assert body["reviewed_this_week"] == 1
    assert counts_of(body) == {
        day: 1 if day in ("2026-01-05", "2026-01-07", "2026-01-10") else 0 for day in FIRST_WEEK
    }


def test_again_and_remembered_both_count(client, db, words):
    add_event(db, words[0]["id"], "2026-01-08T10:00:00Z", "again")
    add_event(db, words[1]["id"], "2026-01-08T11:00:00Z", "remembered")

    body = stats(client)

    assert body["reviewed_this_week"] == 2
    assert counts_of(body)["2026-01-08"] == 2


def test_two_events_at_the_same_time_count_as_two(client, strasse):
    reviewed(client, strasse["id"], "remembered")
    reviewed(client, strasse["id"], "again")

    body = stats(client)

    assert counts_of(body)["2026-01-10"] == 2
    assert body["reviewed_this_week"] == 1


def test_entry_that_lost_its_meaning_still_counts_its_reviews_and_in_the_total(
    client, clock, strasse
):
    reviewed(client, strasse["id"])
    put(client, strasse["id"], {"term": "die Straße"})  # meaning cleared, now incomplete

    body = stats(client)

    assert body["total_entries"] == 1
    assert body["reviewed_this_week"] == 1
    assert counts_of(body)["2026-01-10"] == 1


def test_deleted_entry_events_no_longer_count(client, words):
    street, after_work, _ = words
    reviewed(client, street["id"])
    reviewed(client, street["id"])
    reviewed(client, after_work["id"])

    delete(client, street["id"])
    body = stats(client)

    assert body["reviewed_this_week"] == 1
    assert counts_of(body)["2026-01-10"] == 1


def test_reviewed_this_week_never_exceeds_the_total(client, clock, words):
    street, after_work, _ = words
    reviewed(client, street["id"])
    reviewed(client, after_work["id"])
    put(client, after_work["id"], {"term": "Feierabend machen"})  # now incomplete
    before = stats(client)
    assert before["reviewed_this_week"] <= before["total_entries"]
    assert before["reviewed_this_week"] == 2

    delete(client, street["id"])
    after = stats(client)

    assert after["reviewed_this_week"] <= after["total_entries"]
    assert (after["reviewed_this_week"], after["total_entries"]) == (1, 2)


def test_daily_counts_sum_to_the_counted_events(client, db, words):
    street, after_work, _ = words
    add_event(db, street["id"], "2026-01-04T23:59:59Z")  # previous week, not counted
    add_event(db, street["id"], "2026-01-05T00:00:00Z")
    add_event(db, street["id"], "2026-01-09T12:00:00Z")
    add_event(db, after_work["id"], "2026-01-09T12:00:00Z")
    add_event(db, after_work["id"], "2026-01-10T11:00:00Z")
    add_event(db, after_work["id"], "2026-01-11T09:00:00Z")  # tomorrow, not counted

    body = stats(client)

    assert sum(counts_of(body).values()) == 4
    assert body["reviewed_this_week"] == 2


def test_reviewed_this_week_is_zero_exactly_when_every_count_is_zero(client, clock, db, strasse):
    add_event(db, strasse["id"], "2026-01-02T09:00:00Z")  # previous week only
    empty = stats(client)
    assert empty["reviewed_this_week"] == 0
    assert set(counts_of(empty).values()) == {0}

    reviewed(client, strasse["id"])
    busy = stats(client)

    assert busy["reviewed_this_week"] > 0
    assert any(counts_of(busy).values())


def database_snapshot(session_factory) -> dict:
    with session_factory() as session:
        tables = [
            row[0]
            for row in session.execute(
                text("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")
            )
        ]
        return {
            table: session.execute(text(f'SELECT * FROM "{table}" ORDER BY 1')).all()
            for table in tables
        }


def test_dashboard_is_repeatable_and_stores_nothing(client, session_factory, words):
    reviewed(client, words[0]["id"])
    before = database_snapshot(session_factory)

    first = stats(client)
    second = stats(client, timezone="Europe/Berlin")
    third = stats(client)

    assert first == third
    assert second["total_entries"] == first["total_entries"]
    assert database_snapshot(session_factory) == before


# --- Week boundaries (UTC) -----------------------------------------------------


@pytest.mark.parametrize("advance", [timedelta(0), timedelta(days=1), timedelta(days=2, hours=13)])
def test_week_is_seven_consecutive_dates_from_monday_to_sunday_containing_today(
    client, clock, advance
):
    clock.advance(seconds=advance.total_seconds())
    days = [date.fromisoformat(day) for day in dates_of(stats(client))]

    assert days[0].weekday() == 0
    assert days[-1].weekday() == 6
    assert days == [days[0] + timedelta(days=i) for i in range(7)]
    assert clock.now.date() in days


def test_first_moment_of_monday_counts_and_the_last_moment_of_sunday_before_does_not(
    client, db, strasse
):
    add_event(db, strasse["id"], "2026-01-05T00:00:00Z")
    add_event(db, strasse["id"], "2026-01-04T23:59:59Z")

    body = stats(client)

    assert counts_of(body)["2026-01-05"] == 1
    assert sum(counts_of(body).values()) == 1


def test_the_calendar_week_not_elapsed_time_decides(client, clock, db, strasse):
    add_event(db, strasse["id"], "2026-01-11T12:00:00Z")  # last Sunday, 24 hours before now
    clock.advance(days=2)  # Monday 2026-01-12T12:00:00Z

    body = stats(client)

    assert body["reviewed_this_week"] == 0
    assert set(counts_of(body).values()) == {0}


def test_event_later_today_counts_and_an_event_tomorrow_does_not(client, db, words):
    add_event(db, words[0]["id"], "2026-01-10T20:00:00Z")
    add_event(db, words[1]["id"], "2026-01-11T09:00:00Z")

    body = stats(client)

    assert counts_of(body)["2026-01-10"] == 1
    assert counts_of(body)["2026-01-11"] == 0
    assert body["reviewed_this_week"] == 1


def test_on_sunday_today_is_the_last_day(client, clock):
    clock.advance(days=1)  # Sunday 2026-01-11T12:00:00Z

    days = dates_of(stats(client))

    assert days == FIRST_WEEK
    assert days[-1] == "2026-01-11"


def test_on_monday_today_is_the_first_day_and_later_days_are_zero(client, clock, strasse):
    clock.advance(days=2)  # Monday 2026-01-12T12:00:00Z
    reviewed(client, strasse["id"])

    body = stats(client)

    assert dates_of(body) == SECOND_WEEK
    assert body["weekly_activity"][0] == {"date": "2026-01-12", "count": 1}
    assert [day["count"] for day in body["weekly_activity"][1:]] == [0] * 6


def test_both_values_reset_when_the_week_rolls_over_on_monday(client, clock, db, words):
    street, after_work, _ = words
    add_event(db, street["id"], "2026-01-05T09:00:00Z")
    add_event(db, after_work["id"], "2026-01-07T09:00:00Z")
    add_event(db, street["id"], "2026-01-10T09:00:00Z")

    clock.advance(days=1, hours=11, minutes=59, seconds=59)  # 2026-01-11T23:59:59Z
    sunday = stats(client)
    assert sunday["reviewed_this_week"] == 2
    assert sum(counts_of(sunday).values()) == 3

    clock.advance(seconds=1)  # 2026-01-12T00:00:00Z
    monday = stats(client)

    assert monday["reviewed_this_week"] == 0
    assert dates_of(monday) == SECOND_WEEK
    assert set(counts_of(monday).values()) == {0}
    assert monday["total_entries"] == sunday["total_entries"] == 3


# --- Time zones ----------------------------------------------------------------


def test_event_near_midnight_falls_on_the_local_date(client, db, strasse):
    add_event(db, strasse["id"], "2026-01-09T23:30:00Z")

    assert counts_of(stats(client, timezone="Europe/Berlin"))["2026-01-10"] == 1
    assert counts_of(stats(client))["2026-01-09"] == 1
    assert counts_of(stats(client, timezone="UTC"))["2026-01-09"] == 1


def test_berlin_week_starts_at_monday_midnight_local_time(client, db, strasse):
    add_event(db, strasse["id"], "2026-01-04T23:00:00Z")  # Monday 00:00 in Berlin
    add_event(db, strasse["id"], "2026-01-04T22:59:59Z")  # Sunday 23:59:59 in Berlin

    body = stats(client, timezone="Europe/Berlin")

    assert counts_of(body)["2026-01-05"] == 1
    assert sum(counts_of(body).values()) == 1


def test_time_zone_puts_today_in_a_different_week(client, clock, db, strasse):
    add_event(db, strasse["id"], "2026-01-12T01:00:00Z")
    clock.advance(days=1, hours=15, minutes=30)  # 2026-01-12T03:30:00Z

    new_york = stats(client, timezone="America/New_York")  # Sunday 22:30
    berlin = stats(client, timezone="Europe/Berlin")  # Monday 04:30

    assert dates_of(new_york) == FIRST_WEEK
    assert dates_of(berlin) == SECOND_WEEK
    assert counts_of(new_york)["2026-01-11"] == 1
    assert counts_of(berlin)["2026-01-12"] == 1
    assert new_york["reviewed_this_week"] == berlin["reviewed_this_week"] == 1


def test_week_with_the_spring_daylight_saving_change(client, clock, db, words):
    street, after_work, _ = words
    add_event(db, street["id"], "2026-03-22T23:00:00Z")  # Monday 00:00 CET
    add_event(db, street["id"], "2026-03-22T22:59:59Z")  # Sunday 23:59:59 CET, week before
    add_event(db, after_work["id"], "2026-03-29T21:59:00Z")  # Sunday 23:59 CEST
    advance_to(clock, "2026-03-29T21:30:00Z")  # Sunday 23:30 CEST

    body = stats(client, timezone="Europe/Berlin")

    assert dates_of(body) == [f"2026-03-{day}" for day in range(23, 30)]
    assert counts_of(body)["2026-03-23"] == 1
    assert counts_of(body)["2026-03-29"] == 1
    assert sum(counts_of(body).values()) == 2


def test_week_with_the_autumn_daylight_saving_change(client, clock, db, words):
    street, after_work, _ = words
    add_event(db, street["id"], "2026-10-18T22:00:00Z")  # Monday 00:00 CEST
    add_event(db, street["id"], "2026-10-18T21:59:59Z")  # Sunday 23:59:59 CEST, week before
    add_event(db, after_work["id"], "2026-10-24T22:30:00Z")  # Sunday 00:30 CEST
    add_event(db, after_work["id"], "2026-10-25T22:30:00Z")  # Sunday 23:30 CET
    advance_to(clock, "2026-10-25T22:30:00Z")  # Sunday 23:30 CET

    body = stats(client, timezone="Europe/Berlin")

    assert dates_of(body) == [f"2026-10-{day}" for day in range(19, 26)]
    assert len(set(dates_of(body))) == 7
    assert counts_of(body)["2026-10-19"] == 1
    assert counts_of(body)["2026-10-25"] == 2
    assert sum(counts_of(body).values()) == 3


def test_monday_after_the_spring_change_starts_a_full_week(client, clock):
    advance_to(clock, "2026-03-30T10:00:00Z")

    days = dates_of(stats(client, timezone="Europe/Berlin"))

    assert days == ["2026-03-30", "2026-03-31"] + [f"2026-04-0{day}" for day in range(1, 6)]


@pytest.mark.parametrize(
    "value",
    ["Mars/Olympus", "europe/berlin", "../etc/passwd", "+01:00", "", " "],
)
def test_invalid_time_zone_is_rejected_with_422_on_the_query_parameter(client, value):
    response = client.get("/api/dashboard", params={"timezone": value})

    assert response.status_code == 422
    detail = response.json()["detail"]
    assert isinstance(detail, list)
    assert detail[0]["loc"] == ["query", "timezone"]


def test_blank_time_zone_in_the_raw_query_string_is_rejected(client):
    for query in ("timezone=", "timezone=%20"):
        response = client.get(f"/api/dashboard?{query}")
        assert response.status_code == 422, query
        assert response.json()["detail"][0]["loc"] == ["query", "timezone"]


@pytest.mark.parametrize("value", ["UTC", "Europe/Berlin", "America/New_York"])
def test_known_time_zones_are_accepted(client, value):
    assert client.get("/api/dashboard", params={"timezone": value}).status_code == 200


# --- Time zone data (tzdata) ---------------------------------------------------


TZDATA_CHECK = textwrap.dedent(
    """
    import os, zoneinfo
    from datetime import datetime
    assert all(not os.listdir(path) for path in zoneinfo.TZPATH), zoneinfo.TZPATH
    berlin = zoneinfo.ZoneInfo("Europe/Berlin")
    moment = datetime.fromisoformat("2026-01-09T23:30:00+00:00")
    assert moment.astimezone(berlin).date().isoformat() == "2026-01-10"
    assert "Europe/Berlin" in zoneinfo.available_timezones()
    print(zoneinfo.TZPATH)
    """
)


@pytest.mark.parametrize("use_empty_directory", [True, False])
def test_time_zones_work_from_the_tzdata_package_without_system_data(tmp_path, use_empty_directory):
    empty = tmp_path / "no-zoneinfo"
    empty.mkdir()
    tzpath = str(empty) if use_empty_directory else ""
    env = {**os.environ, "PYTHONTZPATH": tzpath}

    result = subprocess.run(
        [sys.executable, "-c", TZDATA_CHECK], env=env, capture_output=True, text=True, check=False
    )

    assert result.returncode == 0, result.stderr
    # TZPATH holds only the empty directory, or nothing at all, so no system data is read.
    expected = f"({str(empty)!r},)" if use_empty_directory else "()"
    assert result.stdout.strip() == expected
