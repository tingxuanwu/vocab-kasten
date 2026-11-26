"""API tests for submitting reviews, the review queue and review events (#7, openapi.yaml `Reviews`)."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

from app.models import ReviewEvent
from app.models import VocabularyEntry as EntryModel
from tests.conftest import CLOCK_START
from tests.test_entries import (
    ENTRY_FIELDS,
    NON_CANONICAL_IDS,
    review_events_of,
    set_stored_schedule,
)

EVENT_FIELDS = {
    "id",
    "vocabulary_entry_id",
    "reviewed_at",
    "result",
    "previous_interval_days",
    "next_interval_days",
}

INCOMPLETE = {"detail": "Incomplete entries cannot be reviewed"}
NOT_FOUND = {"detail": "Entry not found"}
DAY = timedelta(days=1)


def iso(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")


def review(client, entry_id: str, result: str = "remembered"):
    return client.post(f"/api/entries/{entry_id}/reviews", json={"result": result})


def reviewed(client, entry_id: str, result: str = "remembered") -> dict:
    response = review(client, entry_id, result)
    assert response.status_code == 200, response.text
    return response.json()


def get_entry(client, entry_id: str) -> dict:
    response = client.get(f"/api/entries/{entry_id}")
    assert response.status_code == 200
    return response.json()


def schedule_of(entry: dict) -> tuple:
    return (entry["interval_days"], entry["consecutive_remembered"], entry["next_review_at"])


def queue(client) -> list[dict]:
    response = client.get("/api/review-queue")
    assert response.status_code == 200
    return response.json()


def queue_ids(client) -> list[str]:
    return [entry["id"] for entry in queue(client)]


def events(client, **params) -> list[dict]:
    response = client.get("/api/review-events", params=params)
    assert response.status_code == 200
    return response.json()


def event_count(session_factory) -> int:
    with session_factory() as session:
        return session.scalar(select(func.count()).select_from(ReviewEvent))


def set_meaning(db, entry_id: str, meaning: str | None) -> None:
    db.get(EntryModel, int(entry_id)).meaning = meaning
    db.commit()


def put(client, entry_id: str, body: dict) -> dict:
    response = client.put(f"/api/entries/{entry_id}", json=body)
    assert response.status_code == 200, response.text
    return response.json()


@pytest.fixture
def strasse(make_entry):
    """A complete entry with every detail, created at the clock start, so due one day later."""
    return make_entry(
        term="die Straße",
        meaning="the street",
        explanation="Ein Weg für Autos in der Stadt.",
        example_sentence="Die Straße ist gemütlich und ruhig.",
        example_translation="The street is cosy and quiet.",
    )


@pytest.fixture
def incomplete(make_entry):
    """An entry captured without a meaning."""
    return make_entry(term="Äpfel")


# --- Submit a review ---------------------------------------------------------


def test_remembered_one_day_after_creation_returns_the_entry_due_in_three_days(
    client, clock, strasse
):
    clock.advance(days=1)

    response = review(client, strasse["id"], "remembered")

    assert response.status_code == 200
    body = response.json()
    assert set(body) == ENTRY_FIELDS
    assert body["id"] == strasse["id"]
    assert body["term"] == "die Straße"
    assert schedule_of(body) == (3, 1, "2026-01-14T12:00:00Z")
    assert "result" not in body and "reviewed_at" not in body


def test_again_resets_a_long_interval_to_one_day(client, clock, db, strasse):
    set_stored_schedule(db, strasse["id"], 14, 3, CLOCK_START)
    clock.advance(days=2, hours=5)

    response = review(client, strasse["id"], "again")

    assert response.status_code == 200
    assert schedule_of(response.json()) == (1, 0, iso(clock.now + timedelta(hours=24)))


def test_remembered_streak_then_again_then_remembered_follows_the_interval_table(
    client, clock, strasse
):
    got = []
    for result in ["remembered"] * 5 + ["again", "remembered"]:
        clock.advance(days=1)
        body = reviewed(client, strasse["id"], result)
        got.append((body["interval_days"], body["consecutive_remembered"]))
        assert body["next_review_at"] == iso(clock.now + body["interval_days"] * DAY)

    assert got == [(3, 1), (7, 2), (14, 3), (30, 4), (30, 5), (1, 0), (3, 1)]


def test_review_changes_only_the_schedule_and_not_updated_at(client, clock, strasse):
    clock.advance(days=3, minutes=7)

    body = reviewed(client, strasse["id"])

    unchanged = ENTRY_FIELDS - {"interval_days", "consecutive_remembered", "next_review_at"}
    assert {field: body[field] for field in unchanged} == {
        field: strasse[field] for field in unchanged
    }
    assert body["updated_at"] == "2026-01-10T12:00:00Z"
    assert body["created_at"] == "2026-01-10T12:00:00Z"
    assert schedule_of(body) != schedule_of(strasse)


def test_review_response_equals_a_following_get(client, clock, strasse):
    clock.advance(days=1)

    body = reviewed(client, strasse["id"])

    assert get_entry(client, strasse["id"]) == body


def test_each_review_stores_one_event_with_the_previous_and_next_interval(
    client, clock, session_factory, strasse
):
    clock.advance(days=1)

    body = reviewed(client, strasse["id"], "remembered")

    stored = review_events_of(session_factory, strasse["id"])
    assert len(stored) == 1
    _, reviewed_at, result, previous, next_ = stored[0]
    assert (reviewed_at, result, previous, next_) == (clock.now, "remembered", 1, 3)
    # "Now" is read once per request: the event time and the new due date share it.
    assert body["next_review_at"] == iso(reviewed_at + 3 * DAY)
    with session_factory() as session:
        event = session.scalars(select(ReviewEvent)).one()
        assert event.vocabulary_entry_id == int(strasse["id"])


def test_event_previous_interval_is_the_stored_interval_before_the_review(
    client, clock, db, session_factory, strasse
):
    set_stored_schedule(db, strasse["id"], 14, 3, CLOCK_START)
    clock.advance(days=1)

    reviewed(client, strasse["id"], "again")

    [(_, reviewed_at, result, previous, next_)] = review_events_of(session_factory, strasse["id"])
    assert (reviewed_at, result, previous, next_) == (clock.now, "again", 14, 1)


def test_entry_stored_without_a_schedule_can_be_reviewed_and_records_a_null_previous_interval(
    client, clock, db, session_factory, strasse
):
    set_stored_schedule(db, strasse["id"], None, 0, None)

    response = review(client, strasse["id"], "remembered")

    assert response.status_code == 200
    assert schedule_of(response.json()) == (3, 1, iso(clock.now + 3 * DAY))
    [(_, _, result, previous, next_)] = review_events_of(session_factory, strasse["id"])
    assert (result, previous, next_) == ("remembered", None, 3)


def test_not_yet_due_entry_can_be_reviewed(client, clock, make_entry, session_factory):
    entry = make_entry(term="gemütlich", meaning="cosy")
    assert entry["next_review_at"] == "2026-01-11T12:00:00Z"  # due tomorrow

    response = review(client, entry["id"], "remembered")

    assert response.status_code == 200
    assert schedule_of(response.json()) == (3, 1, "2026-01-13T12:00:00Z")
    assert len(review_events_of(session_factory, entry["id"])) == 1


def test_two_reviews_at_the_same_time_are_stored_as_two_reviews(
    client, clock, session_factory, strasse
):
    clock.advance(days=1)

    first = reviewed(client, strasse["id"])
    second = reviewed(client, strasse["id"])

    assert (first["interval_days"], second["interval_days"]) == (3, 7)
    stored = review_events_of(session_factory, strasse["id"])
    assert [(at, previous, next_) for _, at, _, previous, next_ in stored] == [
        (clock.now, 1, 3),
        (clock.now, 3, 7),
    ]


def test_reviewing_one_entry_leaves_other_entries_and_their_events_unchanged(
    client, clock, make_entry, session_factory, strasse
):
    other = make_entry(term="Äpfel", meaning="apples")
    clock.advance(days=1)
    reviewed(client, other["id"], "again")
    other_before = get_entry(client, other["id"])
    other_events = review_events_of(session_factory, other["id"])

    reviewed(client, strasse["id"])
    reviewed(client, strasse["id"], "again")

    assert get_entry(client, other["id"]) == other_before
    assert review_events_of(session_factory, other["id"]) == other_events
    assert len(other_events) == 1
    assert len(review_events_of(session_factory, strasse["id"])) == 2


# --- Submit a review: errors -------------------------------------------------


def assert_unchanged(client, session_factory, entry_id: str, before: dict, events_before: list):
    assert get_entry(client, entry_id) == before
    assert review_events_of(session_factory, entry_id) == events_before


@pytest.mark.parametrize("result", ["again", "remembered"])
def test_incomplete_entry_cannot_be_reviewed(client, clock, session_factory, incomplete, result):
    clock.advance(days=1)

    response = review(client, incomplete["id"], result)

    assert response.status_code == 409
    assert response.json() == INCOMPLETE
    assert_unchanged(client, session_factory, incomplete["id"], incomplete, [])


def test_entry_whose_meaning_was_cleared_after_two_reviews_cannot_be_reviewed_and_keeps_its_events(
    client, clock, session_factory, strasse
):
    clock.advance(days=1)
    reviewed(client, strasse["id"])
    reviewed(client, strasse["id"])
    clock.advance(hours=1)
    cleared = put(client, strasse["id"], {"term": "die Straße"})
    events_before = review_events_of(session_factory, strasse["id"])
    assert len(events_before) == 2

    response = review(client, strasse["id"], "remembered")

    assert response.status_code == 409
    assert response.json() == INCOMPLETE
    assert_unchanged(client, session_factory, strasse["id"], cleared, events_before)


def test_whitespace_only_stored_meaning_cannot_be_reviewed(
    client, clock, db, session_factory, strasse
):
    set_meaning(db, strasse["id"], "   ")
    before = get_entry(client, strasse["id"])
    clock.advance(days=1)

    response = review(client, strasse["id"], "remembered")

    assert response.status_code == 409
    assert response.json() == INCOMPLETE
    assert_unchanged(client, session_factory, strasse["id"], before, [])


@pytest.mark.parametrize(
    "body",
    [{}, {"result": None}, {"result": "maybe"}, {"result": ""}, {"result": "Remembered"},
     {"result": "AGAIN"}, {"result": " again"}, {"result": 1}, {"result": True}],
    ids=["missing", "null", "maybe", "empty", "capitalised", "upper-case", "leading-space",
         "number", "boolean"],
)
def test_invalid_result_is_rejected_with_422(client, clock, session_factory, strasse, body):
    clock.advance(days=1)

    response = client.post(f"/api/entries/{strasse['id']}/reviews", json=body)

    assert response.status_code == 422
    assert [item for item in response.json()["detail"] if item["loc"] == ["body", "result"]]
    assert_unchanged(client, session_factory, strasse["id"], strasse, [])


@pytest.mark.parametrize(
    "kwargs",
    [{}, {"content": "{not json", "headers": {"Content-Type": "application/json"}},
     {"json": [{"result": "remembered"}]}],
    ids=["no-body", "invalid-json", "json-array"],
)
def test_missing_or_malformed_body_is_rejected_with_422(
    client, clock, session_factory, strasse, kwargs
):
    clock.advance(days=1)

    response = client.post(f"/api/entries/{strasse['id']}/reviews", **kwargs)

    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)
    assert_unchanged(client, session_factory, strasse["id"], strasse, [])


def test_review_of_an_unknown_id_returns_404(client, session_factory, strasse):
    response = review(client, "999", "remembered")

    assert response.status_code == 404
    assert response.json() == NOT_FOUND
    assert event_count(session_factory) == 0
    assert get_entry(client, strasse["id"]) == strasse


@NON_CANONICAL_IDS
def test_review_of_a_non_canonical_id_returns_404(client, clock, session_factory, strasse, raw_id):
    # The fixture's entry has ID 1, so a lenient parser would find it for "01" or "+1".
    assert strasse["id"] == "1"
    clock.advance(days=1)

    response = client.post(f"/api/entries/{raw_id}/reviews", json={"result": "remembered"})

    assert response.status_code == 404
    assert response.json() == NOT_FOUND
    assert event_count(session_factory) == 0
    assert get_entry(client, strasse["id"]) == strasse


def test_review_of_a_deleted_entry_returns_404(client, clock, session_factory, strasse):
    assert client.delete(f"/api/entries/{strasse['id']}").status_code == 204
    clock.advance(days=1)

    response = review(client, strasse["id"], "remembered")

    assert response.status_code == 404
    assert response.json() == NOT_FOUND
    assert event_count(session_factory) == 0


def test_invalid_body_is_checked_before_the_entry(client, session_factory, incomplete):
    unknown = client.post("/api/entries/999/reviews", json={"result": "maybe"})
    to_incomplete = client.post(f"/api/entries/{incomplete['id']}/reviews", json={})

    assert unknown.status_code == 422
    assert unknown.json()["detail"][0]["loc"] == ["body", "result"]
    assert to_incomplete.status_code == 422
    assert to_incomplete.json()["detail"][0]["loc"] == ["body", "result"]
    assert event_count(session_factory) == 0
    assert get_entry(client, incomplete["id"]) == incomplete


# --- Submit a review: one transaction ----------------------------------------


def make_review_event_inserts_fail(db) -> None:
    """Add a trigger that rejects every new review event with an IntegrityError saying "test"."""
    if db.get_bind().dialect.name == "postgresql":
        db.execute(
            text(
                "CREATE OR REPLACE FUNCTION fail_insert() RETURNS trigger AS $$ BEGIN "
                "RAISE EXCEPTION 'test' USING ERRCODE = 'integrity_constraint_violation'; "
                "END $$ LANGUAGE plpgsql"
            )
        )
        db.execute(
            text(
                "CREATE TRIGGER fail_review_events BEFORE INSERT ON review_events "
                "FOR EACH ROW EXECUTE FUNCTION fail_insert()"
            )
        )
    else:
        db.execute(
            text(
                "CREATE TRIGGER fail_review_events BEFORE INSERT ON review_events "
                "BEGIN SELECT RAISE(ABORT, 'test'); END"
            )
        )
    db.commit()


def test_failed_event_insert_leaves_the_schedule_unchanged(
    client, clock, db, session_factory, strasse
):
    make_review_event_inserts_fail(db)
    clock.advance(days=1)

    with pytest.raises(IntegrityError, match="test"):
        review(client, strasse["id"], "remembered")

    with session_factory() as session:
        stored = session.get(EntryModel, int(strasse["id"]))
        assert (stored.interval_days, stored.consecutive_remembered, stored.next_review_at) == (
            1,
            0,
            CLOCK_START + DAY,
        )
    assert event_count(session_factory) == 0


def test_failed_event_insert_returns_500_without_a_stack_trace(
    client, clock, db, session_factory, strasse
):
    make_review_event_inserts_fail(db)
    clock.advance(days=1)
    quiet = TestClient(client.app, raise_server_exceptions=False)

    response = quiet.post(f"/api/entries/{strasse['id']}/reviews", json={"result": "again"})

    assert response.status_code == 500
    assert "Traceback" not in response.text
    assert get_entry(client, strasse["id"]) == strasse
    assert event_count(session_factory) == 0


# --- Review queue ------------------------------------------------------------


def test_queue_of_an_empty_database_is_empty(client):
    response = client.get("/api/review-queue")

    assert response.status_code == 200
    assert response.json() == []


def test_queue_holds_exactly_the_due_complete_entries(client, clock, db, make_entry):
    due = make_entry(term="die Straße", meaning="the street")
    no_meaning = make_entry(term="Äpfel")
    unscheduled = make_entry(term="gemütlich", meaning="cosy")
    set_stored_schedule(db, unscheduled["id"], None, 0, None)
    blank = make_entry(term="die Sehnsucht", meaning="longing")
    set_meaning(db, blank["id"], "   ")
    set_stored_schedule(db, blank["id"], 3, 1, CLOCK_START - 5 * DAY)
    clock.advance(days=1)
    not_yet_due = make_entry(term="unterwegs", meaning="on the way")

    response = client.get("/api/review-queue")

    assert response.status_code == 200
    assert response.json() == [get_entry(client, due["id"])]
    assert set(response.json()[0]) == ENTRY_FIELDS
    for excluded in (no_meaning, unscheduled, blank, not_yet_due):
        assert excluded["id"] not in queue_ids(client)


@pytest.mark.parametrize(
    "offset, in_queue",
    [(DAY - timedelta(seconds=1), False), (DAY, True), (DAY + timedelta(seconds=1), True)],
    ids=["one-second-before", "exactly-due", "one-second-after"],
)
def test_queue_includes_an_entry_from_the_moment_it_is_due(
    client, clock, make_entry, offset, in_queue
):
    entry = make_entry(term="die Straße", meaning="the street")
    clock.advance(seconds=offset.total_seconds())

    response = client.get("/api/review-queue")

    assert response.status_code == 200
    assert response.json() == ([get_entry(client, entry["id"])] if in_queue else [])


def test_queue_is_most_overdue_first_then_by_id(client, clock, db, make_entry):
    entries = [make_entry(term=term, meaning="x") for term in
               ["die Straße", "Äpfel", "gemütlich", "unterwegs", "die Sehnsucht"]]
    dates = [CLOCK_START - 1 * DAY, CLOCK_START - 9 * DAY, CLOCK_START - 4 * DAY,
             CLOCK_START - 9 * DAY, CLOCK_START]
    for entry, date in zip(entries, dates):
        set_stored_schedule(db, entry["id"], 3, 1, date)

    response = client.get("/api/review-queue")

    assert response.status_code == 200
    assert [entry["term"] for entry in response.json()] == [
        "Äpfel", "unterwegs", "gemütlich", "die Straße", "die Sehnsucht"
    ]


def test_reviewed_entry_leaves_the_queue_until_its_new_due_date(client, clock, strasse):
    clock.advance(days=1)
    assert queue_ids(client) == [strasse["id"]]

    reviewed(client, strasse["id"], "remembered")

    assert queue(client) == []
    clock.advance(days=3, seconds=-1)
    assert queue(client) == []
    clock.advance(seconds=1)
    assert queue(client) == [get_entry(client, strasse["id"])]


def test_entry_whose_meaning_is_cleared_leaves_the_queue(client, clock, strasse):
    clock.advance(days=1)
    assert queue_ids(client) == [strasse["id"]]

    put(client, strasse["id"], {"term": "die Straße"})

    assert queue(client) == []


def test_deleted_entry_leaves_the_queue(client, clock, strasse):
    clock.advance(days=1)
    assert queue_ids(client) == [strasse["id"]]

    assert client.delete(f"/api/entries/{strasse['id']}").status_code == 204

    assert queue(client) == []


def test_not_yet_due_entry_stays_out_of_the_queue_although_it_can_be_reviewed(
    client, clock, strasse
):
    clock.advance(hours=23)
    assert queue(client) == []

    reviewed(client, strasse["id"], "again")

    assert queue(client) == []


# --- Review events -----------------------------------------------------------


def test_events_of_an_empty_database_are_empty(client):
    response = client.get("/api/review-events")

    assert response.status_code == 200
    assert response.json() == []


def test_event_has_the_six_fields_with_string_ids_and_a_utc_timestamp(client, clock, strasse):
    clock.advance(days=1)
    reviewed(client, strasse["id"], "remembered")

    response = client.get("/api/review-events")

    assert response.status_code == 200
    [event] = response.json()
    assert set(event) == EVENT_FIELDS
    assert isinstance(event["id"], str) and event["id"].isdigit()
    assert event == {
        "id": event["id"],
        "vocabulary_entry_id": strasse["id"],
        "reviewed_at": "2026-01-11T12:00:00Z",
        "result": "remembered",
        "previous_interval_days": 1,
        "next_interval_days": 3,
    }


def test_events_show_the_values_each_submission_stored(client, clock, session_factory, strasse):
    clock.advance(days=1)
    reviewed(client, strasse["id"], "remembered")
    clock.advance(days=2, minutes=30)
    reviewed(client, strasse["id"], "again")

    listed = events(client)

    stored = review_events_of(session_factory, strasse["id"])
    assert [
        (int(e["id"]), e["reviewed_at"], e["result"], e["previous_interval_days"],
         e["next_interval_days"])
        for e in listed
    ] == [(id_, iso(at), result, previous, next_) for id_, at, result, previous, next_ in stored]
    assert [(e["result"], e["previous_interval_days"], e["next_interval_days"]) for e in listed] == [
        ("remembered", 1, 3),
        ("again", 3, 1),
    ]


@pytest.fixture
def reviewed_pair(client, clock, make_entry):
    """Two entries with interleaved reviews, some at the same time. Returns their IDs."""
    first = make_entry(term="die Straße", meaning="the street")
    second = make_entry(term="Äpfel", meaning="apples")
    clock.advance(days=1)
    reviewed(client, second["id"], "remembered")  # event 1, day 1
    reviewed(client, first["id"], "again")  # event 2, day 1, same time as event 1
    clock.advance(days=1)
    reviewed(client, first["id"], "remembered")  # event 3, day 2
    reviewed(client, second["id"], "again")  # event 4, day 2
    return first["id"], second["id"]


def test_events_are_oldest_first_then_in_submission_order(client, reviewed_pair):
    first, second = reviewed_pair

    listed = events(client)

    assert [(e["vocabulary_entry_id"], e["result"]) for e in listed] == [
        (second, "remembered"),
        (first, "again"),
        (first, "remembered"),
        (second, "again"),
    ]
    assert [e["reviewed_at"] for e in listed] == [
        "2026-01-11T12:00:00Z", "2026-01-11T12:00:00Z",
        "2026-01-12T12:00:00Z", "2026-01-12T12:00:00Z",
    ]
    assert [int(e["id"]) for e in listed] == sorted(int(e["id"]) for e in listed)


def test_events_stored_out_of_id_order_are_listed_by_review_time(client, db, strasse):
    for day in (5, 2, 8):
        db.add(ReviewEvent(
            vocabulary_entry_id=int(strasse["id"]),
            reviewed_at=datetime(2026, 1, day, 9, tzinfo=UTC),
            result="remembered",
            previous_interval_days=1,
            next_interval_days=3,
        ))
    db.commit()

    assert [e["reviewed_at"] for e in events(client)] == [
        "2026-01-02T09:00:00Z", "2026-01-05T09:00:00Z", "2026-01-08T09:00:00Z"
    ]


def test_entry_id_filter_returns_only_that_entrys_events_in_order(client, reviewed_pair):
    first, second = reviewed_pair

    response = client.get("/api/review-events", params={"entry_id": first})

    assert response.status_code == 200
    assert [(e["vocabulary_entry_id"], e["result"]) for e in response.json()] == [
        (first, "again"),
        (first, "remembered"),
    ]
    assert [e["result"] for e in events(client, entry_id=second)] == ["remembered", "again"]


def test_unknown_entry_id_returns_no_events(client, reviewed_pair):
    response = client.get("/api/review-events", params={"entry_id": "999"})

    assert response.status_code == 200
    assert response.json() == []


@NON_CANONICAL_IDS
def test_non_canonical_entry_id_returns_no_events(client, reviewed_pair, raw_id):
    # Entry 1 has events, so a lenient parser would return them for "01" or "+1".
    assert reviewed_pair[0] == "1"

    # Sent as written: the percent-encoded values are decoded by the server, as in the path.
    response = client.get(f"/api/review-events?entry_id={raw_id}")

    assert response.status_code == 200
    assert response.json() == []


def test_omitted_entry_id_returns_every_event(client, reviewed_pair):
    response = client.get("/api/review-events")

    assert response.status_code == 200
    assert len(response.json()) == 4


@pytest.mark.parametrize(
    "raw_value, error_type",
    [("", "string_too_short"), ("%20%20", "string_pattern_mismatch"),
     ("%09", "string_pattern_mismatch")],
    ids=["empty", "two-spaces", "tab"],
)
def test_blank_entry_id_is_rejected_with_422(client, reviewed_pair, raw_value, error_type):
    # The fixture stored events, so a wrong 200 with every event would show. The raw query
    # string is sent as written, so the client can't drop the empty value.
    assert len(events(client)) == 4

    response = client.get(f"/api/review-events?entry_id={raw_value}")

    assert response.status_code == 422
    [item] = response.json()["detail"]
    assert item["loc"] == ["query", "entry_id"]
    assert item["type"] == error_type


def test_deleting_an_entry_removes_its_events_from_both_lists(client, reviewed_pair):
    first, second = reviewed_pair
    second_events = events(client, entry_id=second)

    assert client.delete(f"/api/entries/{first}").status_code == 204

    assert events(client, entry_id=first) == []
    assert events(client) == second_events
    assert events(client, entry_id=second) == second_events
    assert len(second_events) == 2


# --- Generated schema --------------------------------------------------------


def test_review_routes_have_the_contract_tag_and_operation_ids(client):
    paths = client.get("/openapi.json").json()["paths"]

    operations = {
        ("post", "/api/entries/{id}/reviews"): "submitReview",
        ("get", "/api/review-queue"): "getReviewQueue",
        ("get", "/api/review-events"): "listReviewEvents",
    }
    for (method, path), operation_id in operations.items():
        assert paths[path][method]["operationId"] == operation_id
        assert paths[path][method]["tags"] == ["Reviews"]


def test_review_parameters_and_responses_in_the_generated_schema(client):
    paths = client.get("/openapi.json").json()["paths"]

    submit = paths["/api/entries/{id}/reviews"]["post"]
    [id_param] = [p for p in submit["parameters"] if p["name"] == "id"]
    assert id_param["in"] == "path"
    assert id_param["schema"]["type"] == "string"
    assert {"200", "404", "409", "422"} <= set(submit["responses"])

    listing = paths["/api/review-events"]["get"]
    [entry_id] = listing["parameters"]
    assert (entry_id["name"], entry_id["in"], entry_id["required"]) == ("entry_id", "query", False)
    # FastAPI writes the optional parameter as anyOf string or null (#12 compares the rest).
    [string_schema] = [s for s in entry_id["schema"]["anyOf"] if s.get("type") == "string"]
    assert (string_schema["minLength"], string_schema["pattern"]) == (1, r"\S")
    assert "422" in listing["responses"]
