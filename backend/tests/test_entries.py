"""API tests for creating, getting, listing, searching, updating and deleting entries (#5, #6, openapi.yaml `/entries`)."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.clock import get_now
from app.models import ReviewEvent
from app.models import VocabularyEntry as EntryModel
from app.schemas.entry import MAX_LENGTHS
from app.services.scheduling import is_due

ENTRY_FIELDS = {
    "id",
    "term",
    "meaning",
    "explanation",
    "example_sentence",
    "example_translation",
    "created_at",
    "updated_at",
    "next_review_at",
    "interval_days",
    "consecutive_remembered",
}

NOW = "2026-01-10T12:00:00Z"  # the clock fixture's start time
NBSP = "\u00a0"


# IDs no entry can have. Shared by the GET, PUT and DELETE tests (#5, #6).
NON_CANONICAL_IDS = pytest.mark.parametrize(
    "raw_id",
    ["abc", "0", "-1", "1.0", "01", "+1", "1_0", "%201", "١", "99999999999999999999",
     "9223372036854775808", "1%20", "%EF%BC%91"],
    ids=["letters", "zero", "negative", "decimal", "leading-zero", "plus", "underscore",
         "leading-space", "arabic-indic-one", "too-large", "int64-max-plus-one",
         "trailing-space", "fullwidth-one"],
)


def parse(timestamp: str) -> datetime:
    return datetime.fromisoformat(timestamp)


def list_entries(client, **params) -> list[dict]:
    response = client.get("/api/entries", params=params)
    assert response.status_code == 200
    return response.json()


def terms(entries: list[dict]) -> list[str]:
    return [entry["term"] for entry in entries]


def search(client, value: str) -> list[str]:
    return terms(list_entries(client, search=value))


def assert_nothing_stored(client) -> None:
    assert list_entries(client) == []


def field_errors(response, field: str) -> list[dict]:
    detail = response.json()["detail"]
    assert isinstance(detail, list)
    return [item for item in detail if item["loc"] == ["body", field]]


# --- The clock ---------------------------------------------------------------


def test_real_clock_returns_the_current_time_in_utc():
    now = get_now()

    assert now.tzinfo is UTC
    assert abs(now - datetime.now(UTC)) < timedelta(seconds=5)


def test_clock_fixture_starts_at_a_fixed_utc_time(clock):
    assert clock.now == datetime(2026, 1, 10, 12, tzinfo=UTC)
    assert clock.now.tzinfo is not None


@pytest.mark.parametrize(
    "delta, expected",
    [
        ({"days": 2}, datetime(2026, 1, 12, 12, tzinfo=UTC)),
        ({"hours": 3}, datetime(2026, 1, 10, 15, tzinfo=UTC)),
        ({"minutes": 90}, datetime(2026, 1, 10, 13, 30, tzinfo=UTC)),
        ({"seconds": 1}, datetime(2026, 1, 10, 12, 0, 1, tzinfo=UTC)),
        ({"days": 1, "hours": 1}, datetime(2026, 1, 11, 13, tzinfo=UTC)),
    ],
)
def test_clock_fixture_advances_like_a_timedelta(clock, delta, expected):
    assert clock.advance(**delta) == expected
    assert clock.now == expected


def test_created_at_follows_the_clock_fixture(client, clock, make_entry):
    first = make_entry(term="die Sehnsucht")
    clock.advance(hours=1)
    second = make_entry(term="gemütlich")

    assert first["created_at"] == NOW
    assert second["created_at"] == "2026-01-10T13:00:00Z"
    assert parse(second["created_at"]) - parse(first["created_at"]) == timedelta(hours=1)


# --- Create ------------------------------------------------------------------


def test_quick_capture_returns_an_unscheduled_entry_with_every_field(client):
    response = client.post("/api/entries", json={"term": "die Sehnsucht"})

    assert response.status_code == 201
    body = response.json()
    assert set(body) == ENTRY_FIELDS
    assert body == {
        "id": body["id"],
        "term": "die Sehnsucht",
        "meaning": None,
        "explanation": None,
        "example_sentence": None,
        "example_translation": None,
        "created_at": NOW,
        "updated_at": NOW,
        "next_review_at": None,
        "interval_days": None,
        "consecutive_remembered": 0,
    }


def test_created_entry_id_is_a_string_of_decimal_digits(client):
    response = client.post("/api/entries", json={"term": "die Sehnsucht"})

    assert response.status_code == 201
    entry_id = response.json()["id"]
    assert isinstance(entry_id, str)
    assert entry_id.isascii() and entry_id.isdigit()
    assert entry_id == "1"


def test_created_and_updated_at_are_the_clock_time_with_a_timezone(client, clock):
    clock.advance(minutes=5, seconds=7)

    response = client.post("/api/entries", json={"term": "die Straße"})

    assert response.status_code == 201
    body = response.json()
    assert body["created_at"] == body["updated_at"] == "2026-01-10T12:05:07Z"
    assert parse(body["created_at"]) == clock.now
    assert parse(body["created_at"]).tzinfo is not None


def test_entry_with_a_meaning_is_due_one_day_after_creation(client):
    response = client.post("/api/entries", json={"term": "gemütlich", "meaning": "cosy"})

    assert response.status_code == 201
    body = response.json()
    assert body["interval_days"] == 1
    assert body["consecutive_remembered"] == 0
    assert body["next_review_at"] == "2026-01-11T12:00:00Z"
    assert parse(body["next_review_at"]) - parse(body["created_at"]) == timedelta(hours=24)


@pytest.mark.parametrize("meaning", ["", "   ", NBSP, None], ids=["empty", "spaces", "nbsp", "null"])
def test_blank_meaning_is_stored_as_null_and_leaves_the_entry_unscheduled(client, meaning):
    response = client.post("/api/entries", json={"term": "Feierabend machen", "meaning": meaning})

    assert response.status_code == 201
    body = response.json()
    assert body["meaning"] is None
    assert body["next_review_at"] is None
    assert body["interval_days"] is None
    assert body["consecutive_remembered"] == 0


def test_term_and_meaning_are_kept_exactly_as_submitted(client):
    response = client.post("/api/entries", json={"term": "  der Weg ", "meaning": " apples "})

    assert response.status_code == 201
    body = response.json()
    assert body["term"] == "  der Weg "
    assert body["meaning"] == " apples "


@pytest.mark.parametrize("field", ["explanation", "example_sentence", "example_translation"])
@pytest.mark.parametrize("blank", ["", "   ", "\t", NBSP], ids=["empty", "spaces", "tab", "nbsp"])
def test_blank_optional_details_are_stored_as_null(client, field, blank):
    response = client.post("/api/entries", json={"term": "unterwegs", field: blank})

    assert response.status_code == 201
    assert response.json()[field] is None


def test_filled_optional_details_are_kept_exactly_as_submitted(client):
    details = {
        "explanation": " Ein Gefühl von Wärme. ",
        "example_sentence": "Das Café ist sehr gemütlich.  ",
        "example_translation": "  The café is very cosy.",
    }

    response = client.post("/api/entries", json={"term": "gemütlich", **details})

    assert response.status_code == 201
    body = response.json()
    assert {field: body[field] for field in details} == details


def test_openapi_example_is_returned_unchanged(client):
    example = {
        "term": "gemütlich",
        "meaning": "cosy, comfortable",
        "example_sentence": "Das Café ist sehr gemütlich.",
        "example_translation": "The café is very cosy.",
    }

    response = client.post("/api/entries", json=example)

    assert response.status_code == 201
    body = response.json()
    assert {field: body[field] for field in example} == example
    assert body["explanation"] is None


def test_same_term_twice_creates_two_entries(client, make_entry):
    first = make_entry(term="Äpfel")
    second = make_entry(term="Äpfel")

    assert first["id"] != second["id"]
    assert terms(list_entries(client)) == ["Äpfel", "Äpfel"]


def test_server_managed_fields_in_the_body_are_ignored(client):
    response = client.post(
        "/api/entries",
        json={
            "term": "die Schadenfreude",
            "id": "999",
            "created_at": "2000-01-01T00:00:00Z",
            "updated_at": "2000-01-01T00:00:00Z",
            "interval_days": 30,
            "next_review_at": "2000-01-02T00:00:00Z",
            "consecutive_remembered": 5,
            "favourite": True,
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert set(body) == ENTRY_FIELDS
    assert body["id"] == "1"
    assert body["created_at"] == body["updated_at"] == NOW
    assert body["interval_days"] is None
    assert body["next_review_at"] is None
    assert body["consecutive_remembered"] == 0


def test_created_entry_matches_get_and_list(client, make_entry):
    make_entry(term="die Sehnsucht")
    created = make_entry(
        term="gemütlich",
        meaning="cosy, comfortable",
        example_sentence="Das Café ist sehr gemütlich.",
    )

    fetched = client.get(f"/api/entries/{created['id']}")

    assert fetched.status_code == 200
    assert fetched.json() == created
    listed = [entry for entry in list_entries(client) if entry["id"] == created["id"]]
    assert listed == [created]


def test_created_entry_is_stored_in_the_database(client, make_entry, db):
    created = make_entry(term="die Straße", meaning="the street")

    stored = db.scalars(select(EntryModel)).one()

    assert str(stored.id) == created["id"]
    assert stored.term == "die Straße"
    assert stored.created_at == datetime(2026, 1, 10, 12, tzinfo=UTC)
    assert stored.next_review_at == datetime(2026, 1, 11, 12, tzinfo=UTC)


def test_client_schedule_is_ignored_when_creating_an_entry_with_a_meaning(client, clock):
    clock.advance(hours=3)

    response = client.post(
        "/api/entries",
        json={
            "term": "gemütlich",
            "meaning": "cosy",
            "id": "999",
            "created_at": "2000-01-01T00:00:00Z",
            "interval_days": 30,
            "next_review_at": "2000-01-02T00:00:00Z",
            "consecutive_remembered": 5,
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["id"] == "1"
    assert body["created_at"] == body["updated_at"] == "2026-01-10T15:00:00Z"
    assert body["interval_days"] == 1
    assert body["consecutive_remembered"] == 0
    assert body["next_review_at"] == "2026-01-11T15:00:00Z"
    assert client.get("/api/entries/1").json() == body
    assert client.get("/api/entries/999").status_code == 404


def test_html_in_a_created_term_is_stored_and_returned_literally(client):
    term = "<img src=x onerror=alert(1)>"

    response = client.post("/api/entries", json={"term": term})

    assert response.status_code == 201
    assert response.json()["term"] == term
    assert client.get(f"/api/entries/{response.json()['id']}").json()["term"] == term
    found = client.get("/api/entries?search=%3Cimg")
    assert found.status_code == 200
    assert terms(found.json()) == [term]


def test_tab_only_meaning_is_stored_as_null_and_leaves_the_entry_unscheduled(client):
    response = client.post("/api/entries", json={"term": "die Sehnsucht", "meaning": "\t"})

    assert response.status_code == 201
    body = response.json()
    assert body["meaning"] is None
    assert (body["interval_days"], body["consecutive_remembered"], body["next_review_at"]) == (
        None,
        0,
        None,
    )


# --- Create: validation errors -----------------------------------------------


@pytest.mark.parametrize(
    "body",
    [{}, {"term": ""}, {"term": "   "}, {"term": " "}, {"term": NBSP}, {"term": None}],
    ids=["missing", "empty", "spaces", "one-space", "nbsp", "null"],
)
def test_missing_or_blank_term_is_rejected(client, body):
    response = client.post("/api/entries", json={**body, "meaning": "something"})

    assert response.status_code == 422
    errors = field_errors(response, "term")
    assert len(errors) == 1
    assert errors[0]["msg"]
    assert errors[0]["type"]
    assert_nothing_stored(client)


@pytest.mark.parametrize("field", ["term", "meaning"])
@pytest.mark.parametrize("value", [123, True, ["a"]], ids=["number", "bool", "list"])
def test_non_string_term_or_meaning_is_rejected(client, field, value):
    body = {"term": "die Sehnsucht", field: value}

    response = client.post("/api/entries", json=body)

    assert response.status_code == 422
    assert field_errors(response, field)
    assert_nothing_stored(client)


@pytest.mark.parametrize(
    "content",
    [b"", b"{not json", b'["die Sehnsucht"]', b'"die Sehnsucht"'],
    ids=["no-body", "invalid-json", "array", "string"],
)
def test_malformed_body_is_rejected_with_422(client, content):
    response = client.post(
        "/api/entries", content=content, headers={"Content-Type": "application/json"}
    )

    assert response.status_code == 422
    detail = response.json()["detail"]
    assert isinstance(detail, list) and detail
    assert all(item["loc"][0] == "body" for item in detail)
    assert_nothing_stored(client)


def test_request_without_a_body_or_content_type_is_rejected_with_422(client):
    response = client.post("/api/entries")

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body"]
    assert_nothing_stored(client)


@pytest.mark.parametrize("field", list(MAX_LENGTHS))
def test_value_at_the_length_limit_is_stored_unchanged(client, field):
    value = "ä" * (MAX_LENGTHS[field] - 1) + "x"
    body = {"term": "die Sehnsucht", field: value}

    response = client.post("/api/entries", json=body)

    assert response.status_code == 201
    assert response.json()[field] == value
    fetched = client.get(f"/api/entries/{response.json()['id']}")
    assert fetched.json()[field] == value


@pytest.mark.parametrize("field", list(MAX_LENGTHS))
def test_value_one_character_over_the_limit_is_rejected(client, field):
    body = {"term": "die Sehnsucht", field: "x" * (MAX_LENGTHS[field] + 1)}

    response = client.post("/api/entries", json=body)

    assert response.status_code == 422
    errors = field_errors(response, field)
    assert [error["type"] for error in errors] == ["string_too_long"]
    assert_nothing_stored(client)


def test_length_limits_match_the_issue():
    assert MAX_LENGTHS == {
        "term": 100,
        "meaning": 250,
        "explanation": 1000,
        "example_sentence": 250,
        "example_translation": 250,
    }


def test_term_length_counts_characters_not_bytes(client):
    term = "ä" * 100  # 200 bytes in UTF-8

    response = client.post("/api/entries", json={"term": term})

    assert response.status_code == 201
    assert response.json()["term"] == term


def test_term_of_101_umlauts_is_rejected_as_too_long(client):
    response = client.post("/api/entries", json={"term": "ä" * 101})

    assert response.status_code == 422
    assert [error["type"] for error in field_errors(response, "term")] == ["string_too_long"]
    assert_nothing_stored(client)



# --- Get ---------------------------------------------------------------------


def test_get_returns_the_requested_entry_among_others(client, make_entry):
    make_entry(term="die Sehnsucht")
    wanted = make_entry(term="die Straße", meaning="the street")
    make_entry(term="Äpfel")

    response = client.get(f"/api/entries/{wanted['id']}")

    assert response.status_code == 200
    assert response.json() == wanted


def test_get_unknown_id_returns_404(client, make_entry):
    make_entry(term="die Sehnsucht")

    response = client.get("/api/entries/999")

    assert response.status_code == 404
    assert response.json() == {"detail": "Entry not found"}


@NON_CANONICAL_IDS
def test_non_canonical_id_returns_404(client, make_entry, raw_id):
    stored = make_entry(term="die Sehnsucht")
    assert stored["id"] == "1"

    response = client.get(f"/api/entries/{raw_id}")

    assert response.status_code == 404
    assert response.json() == {"detail": "Entry not found"}


def test_largest_64_bit_id_is_looked_up_without_error(client, make_entry):
    make_entry(term="die Sehnsucht")

    response = client.get("/api/entries/9223372036854775807")

    assert response.status_code == 404
    assert response.json() == {"detail": "Entry not found"}


def test_entry_id_path_parameter_is_a_string_in_the_generated_schema(client):
    schema = client.get("/openapi.json").json()

    parameters = schema["paths"]["/api/entries/{id}"]["get"]["parameters"]

    assert [(p["name"], p["in"], p["schema"]["type"]) for p in parameters] == [
        ("id", "path", "string")
    ]


# --- List --------------------------------------------------------------------


def test_list_of_an_empty_database_is_empty(client):
    response = client.get("/api/entries")

    assert response.status_code == 200
    assert response.json() == []


def test_list_contains_complete_and_incomplete_entries(client, make_entry):
    incomplete = make_entry(term="die Schadenfreude")
    complete = make_entry(term="gemütlich", meaning="cosy")

    entries = list_entries(client)

    assert {entry["id"] for entry in entries} == {incomplete["id"], complete["id"]}


def test_list_is_newest_first_by_created_at(client, clock, make_entry):
    make_entry(term="die Sehnsucht")
    clock.advance(days=1)
    make_entry(term="gemütlich")
    clock.advance(minutes=1)
    make_entry(term="die Straße")

    assert terms(list_entries(client)) == ["die Straße", "gemütlich", "die Sehnsucht"]


def test_entries_created_at_the_same_time_are_listed_last_created_first(client, make_entry):
    ids = [make_entry(term=term)["id"] for term in ["Äpfel", "die Straße", "der Weg"]]

    first = list_entries(client)
    second = list_entries(client)

    assert [entry["id"] for entry in first] == list(reversed(ids))
    assert terms(first) == ["der Weg", "die Straße", "Äpfel"]
    assert second == first


def test_ids_order_numerically_not_as_text(client, make_entry):
    # 10 entries at the same time: as text "9" > "10", as numbers 10 comes first.
    for number in range(1, 11):
        make_entry(term=f"Wort {number}")

    assert [entry["id"] for entry in list_entries(client)][:2] == ["10", "9"]


def test_list_items_have_the_same_fields_as_get(client, make_entry):
    make_entry(term="die Sehnsucht")
    make_entry(term="gemütlich", meaning="cosy")

    entries = list_entries(client)

    for entry in entries:
        assert set(entry) == ENTRY_FIELDS
        assert client.get(f"/api/entries/{entry['id']}").json() == entry


# --- Search ------------------------------------------------------------------


@pytest.fixture
def collection(clock, make_entry):
    """Five entries, created one minute apart, so newest first is the reverse of this order."""
    entries = []
    for fields in [
        {"term": "die Sehnsucht", "meaning": "longing"},
        {"term": "der Weg"},
        {"term": "Äpfel", "meaning": "apples"},
        {"term": "die Straße", "meaning": "the street"},
        {"term": "Wasser", "meaning": "water", "example_sentence": "Ich trinke Wasser."},
    ]:
        entries.append(make_entry(**fields))
        clock.advance(minutes=1)
    return entries


@pytest.mark.parametrize("value", ["", "  ", "\t", " \t "], ids=["empty", "spaces", "tab", "mixed"])
def test_blank_search_returns_every_entry_in_list_order(client, collection, value):
    assert list_entries(client, search=value) == list_entries(client)
    assert len(list_entries(client)) == 5


def test_blank_search_in_the_raw_query_string_returns_every_entry(client, collection):
    for query in ["?search=", "?search=%20%20", "?search=%09"]:
        response = client.get(f"/api/entries{query}")
        assert response.status_code == 200
        assert response.json() == list_entries(client)


def test_search_finds_a_substring_of_the_term(client, collection):
    assert search(client, "weg") == ["der Weg"]


def test_search_finds_a_substring_of_the_meaning(client, collection):
    assert search(client, "apple") == ["Äpfel"]


def test_search_ignores_case(client, collection):
    assert search(client, "SEHN") == ["die Sehnsucht"]


@pytest.mark.parametrize("value", ["ÄPFEL", "äpfel", "Äpfel", "äPfEl"])
def test_search_ignores_case_for_umlauts(client, collection, value):
    assert search(client, value) == ["Äpfel"]


@pytest.mark.parametrize("value", ["STRAßE", "STRAẞE", "straße"], ids=["small-sharp-s", "capital-sharp-s", "lower"])
def test_search_finds_sharp_s_in_any_case(client, collection, value):
    assert search(client, value) == ["die Straße"]


def test_search_does_not_treat_sharp_s_as_ss(client, collection):
    assert search(client, "strasse") == []
    assert search(client, "ß") == ["die Straße"]  # not "Wasser"


def test_search_ignores_surrounding_whitespace(client, collection):
    response = client.get("/api/entries?search=%20der%20Weg%20")

    assert response.status_code == 200
    assert terms(response.json()) == ["der Weg"]


def test_search_counts_inner_spaces(client, collection):
    assert search(client, "r W") == ["der Weg"]
    assert search(client, "derWeg") == []


def test_search_finds_incomplete_entries_by_term(client, collection):
    assert search(client, "Weg") == ["der Weg"]
    assert list_entries(client, search="Weg")[0]["meaning"] is None


def test_search_skips_null_meanings_without_error(client, collection):
    # "der Weg" has no meaning; "none" mustn't match a null turned into text.
    assert search(client, "none") == []
    assert search(client, "e") == ["Wasser", "die Straße", "Äpfel", "der Weg", "die Sehnsucht"]


@pytest.mark.parametrize(
    "field, word",
    [("explanation", "Gefühl"), ("example_sentence", "trinke"), ("example_translation", "drink")],
)
def test_search_does_not_look_in_details(client, make_entry, field, word):
    make_entry(term="Wasser", meaning="water", **{field: f"Ich {word} es."})

    assert search(client, word) == []


def test_percent_and_underscore_match_literally(client, make_entry):
    for term in ["100%", "a_b", "ab"]:
        make_entry(term=term)

    assert search(client, "%") == ["100%"]
    assert search(client, "_") == ["a_b"]
    assert terms(client.get("/api/entries?search=%25").json()) == ["100%"]


def test_backslash_and_quote_match_literally(client, make_entry):
    for term in ["C:\\Weg", "l'eau", "Wasser"]:
        make_entry(term=term)

    assert search(client, "\\") == ["C:\\Weg"]
    assert search(client, "'") == ["l'eau"]
    response = client.get("/api/entries?search=%5C")
    assert response.status_code == 200
    assert terms(response.json()) == ["C:\\Weg"]


def test_search_results_are_newest_first(client, collection):
    assert search(client, "die") == ["die Straße", "die Sehnsucht"]


def test_search_results_with_the_same_created_at_are_last_created_first(client, make_entry):
    for term in ["die Sehnsucht", "die Straße", "der Weg"]:
        make_entry(term=term)

    assert search(client, "die") == ["die Straße", "die Sehnsucht"]


def test_search_without_matches_returns_an_empty_list(client, collection):
    response = client.get("/api/entries", params={"search": "Fahrrad"})

    assert response.status_code == 200
    assert response.json() == []


def test_unknown_query_parameter_is_ignored(client, collection):
    response = client.get("/api/entries", params={"q": "Weg"})

    assert response.status_code == 200
    assert response.json() == list_entries(client)
    assert len(response.json()) == 5


# --- Update ------------------------------------------------------------------
#
# PUT /api/entries/{id} replaces the editable fields (#6). Stored schedules and review
# events are set up through `db`, since the API alone can't produce them before #7.

SCHEDULE_FIELDS = ("interval_days", "consecutive_remembered", "next_review_at")
OVERDUE = datetime(2026, 1, 1, 8, 30, tzinfo=UTC)  # before the clock fixture's start


def iso(moment: datetime) -> str:
    """A timestamp as the API returns it."""
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def put(client, entry_id: str, body):
    return client.put(f"/api/entries/{entry_id}", json=body)


def schedule_of(entry: dict) -> tuple:
    return tuple(entry[field] for field in SCHEDULE_FIELDS)


def assert_schedule_matches_meaning(entry: dict) -> None:
    """Invariant: an entry has no meaning exactly when it has no schedule."""
    assert (entry["meaning"] is None) == (entry["next_review_at"] is None), entry
    assert (entry["meaning"] is None) == (entry["interval_days"] is None), entry


def set_stored_schedule(
    db, entry_id: str, interval_days: int | None, count: int, next_review_at: datetime | None
) -> None:
    stored = db.get(EntryModel, int(entry_id))
    stored.interval_days = interval_days
    stored.consecutive_remembered = count
    stored.next_review_at = next_review_at
    db.commit()


def add_review_events(db, entry_id: str, count: int) -> None:
    for day in range(count):
        db.add(
            ReviewEvent(
                vocabulary_entry_id=int(entry_id),
                reviewed_at=datetime(2026, 1, 2 + day, 9, tzinfo=UTC),
                result="remembered",
                previous_interval_days=1,
                next_interval_days=3,
            )
        )
    db.commit()


def review_events_of(session_factory, entry_id: str) -> list[tuple]:
    """The entry's review events as stored, read through a new session."""
    with session_factory() as session:
        events = session.scalars(
            select(ReviewEvent)
            .where(ReviewEvent.vocabulary_entry_id == int(entry_id))
            .order_by(ReviewEvent.id)
        ).all()
        return [
            (e.id, e.reviewed_at, e.result, e.previous_interval_days, e.next_interval_days)
            for e in events
        ]


@pytest.fixture
def complete_entry(make_entry):
    """An entry with a meaning and every detail filled in."""
    return make_entry(
        term="gemütlich",
        meaning="cosy",
        explanation="Warm und angenehm.",
        example_sentence="Das Café ist sehr gemütlich.",
        example_translation="The café is very cosy.",
    )


def test_update_replaces_the_editable_fields(client, complete_entry):
    body = {
        "term": "die Straße",
        "meaning": "the street",
        "explanation": "Ein Weg für Autos.",
        "example_sentence": "Die Straße ist groß.",
        "example_translation": "The street is wide.",
    }

    response = put(client, complete_entry["id"], body)

    assert response.status_code == 200
    updated = response.json()
    assert set(updated) == ENTRY_FIELDS
    assert {field: updated[field] for field in body} == body
    assert client.get(f"/api/entries/{complete_entry['id']}").json() == updated


def test_update_is_a_full_replacement(client, complete_entry):
    response = put(client, complete_entry["id"], {"term": "gemütlich", "meaning": "cosy"})

    assert response.status_code == 200
    updated = response.json()
    assert updated["explanation"] is None
    assert updated["example_sentence"] is None
    assert updated["example_translation"] is None
    assert client.get(f"/api/entries/{complete_entry['id']}").json() == updated


def test_optional_fields_sent_as_null_become_null(client, complete_entry):
    response = put(
        client,
        complete_entry["id"],
        {
            "term": "gemütlich",
            "meaning": "cosy",
            "explanation": None,
            "example_sentence": None,
            "example_translation": None,
        },
    )

    assert response.status_code == 200
    updated = response.json()
    assert (updated["explanation"], updated["example_sentence"], updated["example_translation"]) == (
        None,
        None,
        None,
    )


def test_omitting_the_meaning_makes_the_entry_incomplete(client, complete_entry):
    response = put(client, complete_entry["id"], {"term": "gemütlich"})

    assert response.status_code == 200
    updated = response.json()
    assert updated["meaning"] is None
    assert schedule_of(updated) == (None, 0, None)
    assert_schedule_matches_meaning(updated)


def test_updated_text_is_stored_exactly_as_sent(client, make_entry):
    entry = make_entry(term="Weg")
    body = {
        "term": "  der Weg ",
        "meaning": " apples ",
        "explanation": "  gemütlich  ",
        "example_sentence": "Das Café ist sehr gemütlich.",
        "example_translation": " gemütlich ",
    }

    response = put(client, entry["id"], body)

    assert response.status_code == 200
    updated = response.json()
    assert {field: updated[field] for field in body} == body
    assert client.get(f"/api/entries/{entry['id']}").json() == updated


@pytest.mark.parametrize("blank", ["", "   ", "\t", NBSP], ids=["empty", "spaces", "tab", "nbsp"])
def test_blank_meaning_in_an_update_is_returned_as_null(client, complete_entry, blank):
    response = put(client, complete_entry["id"], {"term": "gemütlich", "meaning": blank})

    assert response.status_code == 200
    assert response.json()["meaning"] is None
    assert client.get(f"/api/entries/{complete_entry['id']}").json()["meaning"] is None


@pytest.mark.parametrize("field", ["explanation", "example_sentence", "example_translation"])
@pytest.mark.parametrize("blank", ["", "   ", "\t", NBSP], ids=["empty", "spaces", "tab", "nbsp"])
def test_blank_details_in_an_update_are_returned_as_null(client, complete_entry, field, blank):
    response = put(client, complete_entry["id"], {"term": "gemütlich", "meaning": "cosy", field: blank})

    assert response.status_code == 200
    assert response.json()[field] is None
    assert client.get(f"/api/entries/{complete_entry['id']}").json()[field] is None


def test_html_in_an_updated_term_is_stored_and_returned_literally(client, make_entry):
    entry = make_entry(term="die Sehnsucht")
    term = "<img src=x onerror=alert(1)>"

    response = put(client, entry["id"], {"term": term})

    assert response.status_code == 200
    assert response.json()["term"] == term
    assert client.get(f"/api/entries/{entry['id']}").json()["term"] == term


def test_update_sets_updated_at_to_the_clock_and_keeps_id_and_created_at(
    client, clock, make_entry
):
    entry = make_entry(term="die Sehnsucht")
    clock.advance(hours=2)

    response = put(client, entry["id"], {"term": "die Sehnsucht", "meaning": "longing"})

    assert response.status_code == 200
    updated = response.json()
    assert updated["id"] == entry["id"]
    assert updated["created_at"] == "2026-01-10T12:00:00Z"
    assert updated["updated_at"] == "2026-01-10T14:00:00Z"


def test_update_with_the_same_values_still_moves_updated_at(client, clock, complete_entry):
    clock.advance(minutes=30)
    same = {field: complete_entry[field] for field in MAX_LENGTHS}

    response = put(client, complete_entry["id"], same)

    assert response.status_code == 200
    updated = response.json()
    assert updated["updated_at"] == "2026-01-10T12:30:00Z"
    assert updated == {**complete_entry, "updated_at": "2026-01-10T12:30:00Z"}


def test_update_response_matches_get_and_list(client, make_entry):
    make_entry(term="Äpfel")
    entry = make_entry(term="die Straße")
    make_entry(term="Wasser")

    response = put(client, entry["id"], {"term": "die Straße", "meaning": "the street"})

    assert response.status_code == 200
    updated = response.json()
    assert client.get(f"/api/entries/{entry['id']}").json() == updated
    assert [item for item in list_entries(client) if item["id"] == entry["id"]] == [updated]


def test_update_changes_no_other_entry(client, clock, make_entry):
    first = make_entry(term="Äpfel", meaning="apples")
    target = make_entry(term="die Straße")
    third = make_entry(term="Wasser", meaning="water")
    clock.advance(hours=1)

    response = put(client, target["id"], {"term": "die Straße", "meaning": "the street"})

    assert response.status_code == 200
    assert client.get(f"/api/entries/{first['id']}").json() == first
    assert client.get(f"/api/entries/{third['id']}").json() == third


def test_update_does_not_change_the_list_order(client, clock, make_entry):
    make_entry(term="A")
    clock.advance(minutes=1)
    make_entry(term="B")
    assert terms(list_entries(client)) == ["B", "A"]
    clock.advance(minutes=1)

    response = put(client, "1", {"term": "A", "meaning": "changed"})

    assert response.status_code == 200
    assert terms(list_entries(client)) == ["B", "A"]


def test_search_finds_the_updated_meaning(client, make_entry):
    entry = make_entry(term="Äpfel", meaning="apples")

    response = put(client, entry["id"], {"term": "Äpfel", "meaning": "pears"})

    assert response.status_code == 200
    assert search(client, "pears") == ["Äpfel"]
    assert search(client, "apples") == []


# --- Update: fields the server owns ------------------------------------------

CLIENT_OWNED_LOOKING_FIELDS = {
    "id": "999",
    "created_at": "2000-01-01T00:00:00Z",
    "updated_at": "2000-01-01T00:00:00Z",
    "interval_days": 30,
    "next_review_at": "2000-01-02T00:00:00Z",
    "consecutive_remembered": 5,
    "favourite": True,
}


def test_the_loaded_entry_can_be_sent_back_as_the_update_body(client, complete_entry):
    loaded = client.get(f"/api/entries/{complete_entry['id']}").json()
    loaded["meaning"] = "comfortable"

    response = put(client, complete_entry["id"], loaded)

    assert response.status_code == 200
    assert response.json()["meaning"] == "comfortable"
    assert client.get(f"/api/entries/{complete_entry['id']}").json()["meaning"] == "comfortable"


def test_server_owned_fields_are_ignored_when_a_meaning_is_added(client, clock, make_entry):
    entry = make_entry(term="die Sehnsucht")
    clock.advance(hours=1)

    response = put(
        client,
        entry["id"],
        {"term": "die Sehnsucht", "meaning": "longing", **CLIENT_OWNED_LOOKING_FIELDS},
    )

    assert response.status_code == 200
    updated = response.json()
    assert set(updated) == ENTRY_FIELDS
    assert updated["id"] == entry["id"]
    assert updated["created_at"] == NOW
    assert updated["updated_at"] == "2026-01-10T13:00:00Z"
    assert schedule_of(updated) == (1, 0, "2026-01-11T13:00:00Z")
    assert client.get(f"/api/entries/{entry['id']}").json() == updated
    assert client.get("/api/entries/999").status_code == 404


def test_server_owned_fields_are_ignored_when_the_meaning_changes(
    client, clock, complete_entry, db
):
    set_stored_schedule(db, complete_entry["id"], 14, 3, OVERDUE)
    clock.advance(hours=1)

    response = put(
        client,
        complete_entry["id"],
        {"term": "gemütlich", "meaning": "comfortable", **CLIENT_OWNED_LOOKING_FIELDS},
    )

    assert response.status_code == 200
    updated = response.json()
    assert updated["id"] == complete_entry["id"]
    assert updated["created_at"] == NOW
    assert updated["updated_at"] == "2026-01-10T13:00:00Z"
    assert schedule_of(updated) == (14, 3, iso(OVERDUE))


@pytest.mark.parametrize(
    "extra",
    [{"interval_days": "abc"}, {"consecutive_remembered": -1}, {"interval_days": 0}],
    ids=["interval-not-a-number", "negative-count", "zero-interval"],
)
def test_ignored_fields_are_not_type_checked(client, complete_entry, extra):
    response = put(client, complete_entry["id"], {"term": "gemütlich", "meaning": "cosy", **extra})

    assert response.status_code == 200
    assert schedule_of(response.json()) == schedule_of(complete_entry)


def test_the_entry_in_the_path_is_updated_not_the_one_in_the_body(client, make_entry):
    first = make_entry(term="Äpfel")
    second = make_entry(term="die Straße")

    response = put(client, first["id"], {"id": second["id"], "term": "Birnen"})

    assert response.status_code == 200
    assert response.json()["id"] == first["id"]
    assert response.json()["term"] == "Birnen"
    assert client.get(f"/api/entries/{second['id']}").json() == second


def test_a_body_id_does_not_create_an_entry(client, make_entry):
    entry = make_entry(term="Äpfel")

    response = put(client, entry["id"], {"id": "999", "term": "Birnen"})

    assert response.status_code == 200
    assert client.get("/api/entries/999").status_code == 404
    assert [item["id"] for item in list_entries(client)] == [entry["id"]]


# --- Update: scheduling ------------------------------------------------------


def test_adding_a_meaning_schedules_the_entry_one_day_after_the_update(
    client, clock, make_entry
):
    entry = make_entry(term="die Sehnsucht")
    clock.advance(hours=1)

    response = put(client, entry["id"], {"term": "die Sehnsucht", "meaning": "longing"})

    assert response.status_code == 200
    updated = response.json()
    assert schedule_of(updated) == (1, 0, "2026-01-11T13:00:00Z")
    assert parse(updated["next_review_at"]) - parse(updated["updated_at"]) == timedelta(days=1)
    assert parse(updated["next_review_at"]) != parse(updated["created_at"]) + timedelta(days=1)
    assert_schedule_matches_meaning(updated)


@pytest.mark.parametrize(
    "blank", [None, "", "   ", "\t", NBSP], ids=["null", "empty", "spaces", "tab", "nbsp"]
)
def test_clearing_the_meaning_unschedules_the_entry(client, clock, complete_entry, db, blank):
    set_stored_schedule(db, complete_entry["id"], 7, 2, OVERDUE)

    response = put(client, complete_entry["id"], {"term": "gemütlich", "meaning": blank})

    assert response.status_code == 200
    updated = response.json()
    assert updated["meaning"] is None
    assert schedule_of(updated) == (None, 0, None)
    assert not is_due(updated["meaning"], updated["next_review_at"], clock.now)
    assert_schedule_matches_meaning(updated)


@pytest.mark.parametrize("new_meaning", ["pears", " apples "], ids=["different", "padded"])
def test_changing_a_meaning_keeps_the_stored_schedule(client, clock, make_entry, db, new_meaning):
    entry = make_entry(term="Äpfel", meaning="apples")
    set_stored_schedule(db, entry["id"], 30, 4, OVERDUE)
    clock.advance(days=2)

    response = put(client, entry["id"], {"term": "Äpfel", "meaning": new_meaning})

    assert response.status_code == 200
    updated = response.json()
    assert updated["meaning"] == new_meaning
    assert schedule_of(updated) == (30, 4, iso(OVERDUE))
    assert_schedule_matches_meaning(updated)


@pytest.mark.parametrize(
    "field, value",
    [
        ("term", "ungemütlich"),
        ("explanation", "Angenehm warm."),
        ("example_sentence", "Die Küche ist gemütlich."),
        ("example_translation", "The kitchen is cosy."),
    ],
)
def test_editing_anything_but_the_meaning_keeps_the_schedule(
    client, clock, complete_entry, db, field, value
):
    set_stored_schedule(db, complete_entry["id"], 14, 3, OVERDUE)
    clock.advance(hours=5)
    body = {name: complete_entry[name] for name in MAX_LENGTHS}

    response = put(client, complete_entry["id"], {**body, field: value})

    assert response.status_code == 200
    updated = response.json()
    assert updated[field] == value
    assert schedule_of(updated) == (14, 3, iso(OVERDUE))
    assert_schedule_matches_meaning(updated)


def test_a_blank_meaning_on_an_incomplete_entry_keeps_it_unscheduled(client, clock, make_entry):
    entry = make_entry(term="die Sehnsucht")
    clock.advance(days=1)

    response = put(client, entry["id"], {"term": "die Sehnsucht", "meaning": "   "})

    assert response.status_code == 200
    updated = response.json()
    assert updated["meaning"] is None
    assert schedule_of(updated) == (None, 0, None)
    assert_schedule_matches_meaning(updated)


def test_clearing_and_re_adding_the_meaning_starts_a_new_schedule(
    client, clock, complete_entry, db
):
    set_stored_schedule(db, complete_entry["id"], 30, 4, OVERDUE)

    cleared = put(client, complete_entry["id"], {"term": "gemütlich", "meaning": None})
    assert cleared.status_code == 200
    assert schedule_of(cleared.json()) == (None, 0, None)
    assert_schedule_matches_meaning(cleared.json())
    clock.advance(days=3)

    readded = put(client, complete_entry["id"], {"term": "gemütlich", "meaning": "cosy"})

    assert readded.status_code == 200
    assert schedule_of(readded.json()) == (1, 0, "2026-01-14T12:00:00Z")
    assert_schedule_matches_meaning(readded.json())


def test_a_complete_entry_stored_without_a_schedule_keeps_it_on_a_meaning_change(
    client, make_entry, db
):
    # Data the API can't produce (as from before the scheduling rules). The contract says
    # "Unchanged" for non-blank to non-blank, and the endpoint doesn't repair stored values.
    entry = make_entry(term="Äpfel", meaning="apples")
    set_stored_schedule(db, entry["id"], None, 0, None)

    response = put(client, entry["id"], {"term": "Äpfel", "meaning": "pears"})

    assert response.status_code == 200
    assert response.json()["meaning"] == "pears"
    assert schedule_of(response.json()) == (None, 0, None)


def test_a_complete_entry_stored_without_a_schedule_is_scheduled_after_clear_and_re_add(
    client, clock, make_entry, db
):
    entry = make_entry(term="Äpfel", meaning="apples")
    set_stored_schedule(db, entry["id"], None, 0, None)

    cleared = put(client, entry["id"], {"term": "Äpfel"})
    assert cleared.status_code == 200
    clock.advance(hours=6)
    readded = put(client, entry["id"], {"term": "Äpfel", "meaning": "apples"})

    assert readded.status_code == 200
    assert schedule_of(readded.json()) == (1, 0, "2026-01-11T18:00:00Z")
    assert_schedule_matches_meaning(readded.json())


@pytest.mark.parametrize("new_meaning", ["comfortable", None], ids=["changed", "cleared"])
def test_update_keeps_the_review_events(client, complete_entry, db, session_factory, new_meaning):
    add_review_events(db, complete_entry["id"], 2)
    before = review_events_of(session_factory, complete_entry["id"])
    assert len(before) == 2

    response = put(client, complete_entry["id"], {"term": "gemütlich", "meaning": new_meaning})

    assert response.status_code == 200
    assert review_events_of(session_factory, complete_entry["id"]) == before


def test_update_is_saved_in_the_database(client, clock, make_entry, session_factory):
    entry = make_entry(term="die Sehnsucht")
    clock.advance(hours=1)

    response = put(client, entry["id"], {"term": "die Sehnsucht", "meaning": "longing"})

    assert response.status_code == 200
    with session_factory() as session:
        stored = session.get(EntryModel, int(entry["id"]))
        assert stored.meaning == "longing"
        assert stored.updated_at == datetime(2026, 1, 10, 13, tzinfo=UTC)
        assert stored.next_review_at == datetime(2026, 1, 11, 13, tzinfo=UTC)
        assert stored.interval_days == 1


# --- Update: validation and errors -------------------------------------------


@pytest.fixture
def stored_entry(clock, make_entry, db):
    """Entry 1 with a schedule set through `db`, and the clock moved on, so any change shows."""
    entry = make_entry(term="gemütlich", meaning="cosy", explanation="Warm und angenehm.")
    set_stored_schedule(db, entry["id"], 7, 2, OVERDUE)
    clock.advance(hours=1)
    return {**entry, "interval_days": 7, "consecutive_remembered": 2, "next_review_at": iso(OVERDUE)}


def assert_unchanged(client, entry: dict) -> None:
    response = client.get(f"/api/entries/{entry['id']}")
    assert response.status_code == 200
    assert response.json() == entry


def test_stored_entry_fixture_matches_get(client, stored_entry):
    assert_unchanged(client, stored_entry)


@pytest.mark.parametrize(
    "body",
    [{}, {"term": None}, {"term": ""}, {"term": "   "}, {"term": " "}],
    ids=["missing", "null", "empty", "spaces", "one-space"],
)
def test_update_with_a_missing_or_blank_term_is_rejected(client, stored_entry, body):
    response = put(client, stored_entry["id"], {**body, "meaning": "cosy"})

    assert response.status_code == 422
    errors = field_errors(response, "term")
    assert len(errors) == 1
    assert errors[0]["msg"]
    assert_unchanged(client, stored_entry)


@pytest.mark.parametrize("field", ["term", "meaning"])
@pytest.mark.parametrize("value", [123, True, ["a"]], ids=["number", "bool", "list"])
def test_update_with_a_non_string_term_or_meaning_is_rejected(client, stored_entry, field, value):
    response = put(client, stored_entry["id"], {"term": "gemütlich", field: value})

    assert response.status_code == 422
    assert field_errors(response, field)
    assert_unchanged(client, stored_entry)


@pytest.mark.parametrize(
    "content",
    [b"", b"{not json", b'["gem\xc3\xbctlich"]'],
    ids=["no-body", "invalid-json", "array"],
)
def test_update_with_a_malformed_body_is_rejected_with_422(client, stored_entry, content):
    response = client.put(
        f"/api/entries/{stored_entry['id']}",
        content=content,
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 422
    detail = response.json()["detail"]
    assert isinstance(detail, list) and detail
    assert all(item["loc"][0] == "body" for item in detail)
    assert_unchanged(client, stored_entry)


def test_update_without_a_body_or_content_type_is_rejected_with_422(client, stored_entry):
    response = client.put(f"/api/entries/{stored_entry['id']}")

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body"]
    assert_unchanged(client, stored_entry)


@pytest.mark.parametrize("field", list(MAX_LENGTHS))
def test_update_at_the_length_limit_is_stored_unchanged(client, stored_entry, field):
    value = "ß" * (MAX_LENGTHS[field] - 1) + "x"

    response = put(client, stored_entry["id"], {"term": "gemütlich", "meaning": "cosy", field: value})

    assert response.status_code == 200
    assert response.json()[field] == value
    assert client.get(f"/api/entries/{stored_entry['id']}").json()[field] == value


@pytest.mark.parametrize("field", list(MAX_LENGTHS))
def test_update_one_character_over_the_limit_is_rejected(client, stored_entry, field):
    value = "x" * (MAX_LENGTHS[field] + 1)

    response = put(client, stored_entry["id"], {"term": "gemütlich", "meaning": "cosy", field: value})

    assert response.status_code == 422
    assert [error["type"] for error in field_errors(response, field)] == ["string_too_long"]
    assert_unchanged(client, stored_entry)


def test_update_term_length_counts_characters_not_bytes(client, stored_entry):
    accepted = put(client, stored_entry["id"], {"term": "ä" * 100})
    assert accepted.status_code == 200
    assert accepted.json()["term"] == "ä" * 100
    stored = accepted.json()

    rejected = put(client, stored_entry["id"], {"term": "ä" * 101})

    assert rejected.status_code == 422
    assert [error["type"] for error in field_errors(rejected, "term")] == ["string_too_long"]
    assert_unchanged(client, stored)


def test_update_of_an_unknown_id_returns_404_and_creates_nothing(client, stored_entry):
    response = put(client, "999", {"term": "die Sehnsucht", "meaning": "longing"})

    assert response.status_code == 404
    assert response.json() == {"detail": "Entry not found"}
    assert list_entries(client) == [stored_entry]


@NON_CANONICAL_IDS
def test_update_of_a_non_canonical_id_returns_404(client, stored_entry, raw_id):
    assert stored_entry["id"] == "1"

    response = client.put(f"/api/entries/{raw_id}", json={"term": "die Sehnsucht"})

    assert response.status_code == 404
    assert response.json() == {"detail": "Entry not found"}
    assert list_entries(client) == [stored_entry]


def test_invalid_body_to_an_unknown_id_returns_422_not_404(client, stored_entry):
    # FastAPI validates the body before the endpoint looks up the entry.
    response = put(client, "999", {"term": ""})

    assert response.status_code == 422
    assert field_errors(response, "term")
    assert list_entries(client) == [stored_entry]


def test_update_of_a_deleted_entry_returns_404(client, make_entry):
    entry = make_entry(term="die Sehnsucht")
    assert client.delete(f"/api/entries/{entry['id']}").status_code == 204

    response = put(client, entry["id"], {"term": "die Sehnsucht", "meaning": "longing"})

    assert response.status_code == 404
    assert response.json() == {"detail": "Entry not found"}
    assert list_entries(client) == []


# --- Delete ------------------------------------------------------------------


def test_delete_returns_204_with_an_empty_body(client, make_entry):
    entry = make_entry(term="die Sehnsucht")

    response = client.delete(f"/api/entries/{entry['id']}")

    assert response.status_code == 204
    assert response.content == b""


def test_deleted_entry_is_gone_and_the_others_are_unchanged(client, clock, make_entry):
    first = make_entry(term="Äpfel", meaning="apples")
    clock.advance(minutes=1)
    target = make_entry(term="die Straße", meaning="the street")
    clock.advance(minutes=1)
    third = make_entry(term="Wasser")

    response = client.delete(f"/api/entries/{target['id']}")

    assert response.status_code == 204
    fetched = client.get(f"/api/entries/{target['id']}")
    assert fetched.status_code == 404
    assert fetched.json() == {"detail": "Entry not found"}
    assert list_entries(client) == [third, first]


def test_deleting_the_same_entry_twice_returns_404(client, make_entry):
    entry = make_entry(term="die Sehnsucht")
    assert client.delete(f"/api/entries/{entry['id']}").status_code == 204

    response = client.delete(f"/api/entries/{entry['id']}")

    assert response.status_code == 404
    assert response.json() == {"detail": "Entry not found"}


def test_delete_of_an_unknown_id_returns_404(client, make_entry):
    entry = make_entry(term="die Sehnsucht")

    response = client.delete("/api/entries/999")

    assert response.status_code == 404
    assert response.json() == {"detail": "Entry not found"}
    assert list_entries(client) == [entry]


@NON_CANONICAL_IDS
def test_delete_of_a_non_canonical_id_returns_404(client, make_entry, raw_id):
    entry = make_entry(term="die Sehnsucht")
    assert entry["id"] == "1"

    response = client.delete(f"/api/entries/{raw_id}")

    assert response.status_code == 404
    assert response.json() == {"detail": "Entry not found"}
    assert client.get("/api/entries/1").json() == entry


def test_the_id_of_a_deleted_entry_is_not_reused(client, make_entry):
    make_entry(term="Äpfel")
    second = make_entry(term="die Straße")
    assert second["id"] == "2"
    assert client.delete("/api/entries/2").status_code == 204

    created = make_entry(term="Wasser")

    assert created["id"] == "3"


def test_deleting_an_entry_deletes_its_review_events(client, make_entry, db, session_factory):
    deleted = make_entry(term="Äpfel", meaning="apples")
    kept = make_entry(term="die Straße", meaning="the street")
    add_review_events(db, deleted["id"], 3)
    add_review_events(db, kept["id"], 2)
    kept_events = review_events_of(session_factory, kept["id"])
    assert len(review_events_of(session_factory, deleted["id"])) == 3
    assert len(kept_events) == 2

    response = client.delete(f"/api/entries/{deleted['id']}")

    assert response.status_code == 204
    with session_factory() as session:
        remaining = session.scalars(
            select(ReviewEvent).where(ReviewEvent.vocabulary_entry_id == int(deleted["id"]))
        ).all()
        assert remaining == []
    assert review_events_of(session_factory, kept["id"]) == kept_events
    assert client.get(f"/api/entries/{kept['id']}").json() == kept


def test_deleting_an_entry_without_review_events(client, make_entry, session_factory):
    entry = make_entry(term="die Sehnsucht")

    response = client.delete(f"/api/entries/{entry['id']}")

    assert response.status_code == 204
    assert client.get(f"/api/entries/{entry['id']}").status_code == 404
    with session_factory() as session:
        assert session.get(EntryModel, int(entry["id"])) is None


# --- Update and delete: generated schema -------------------------------------


@pytest.mark.parametrize(
    "method, operation_id", [("put", "updateEntry"), ("delete", "deleteEntry")]
)
def test_update_and_delete_have_the_contract_operation_ids(client, method, operation_id):
    schema = client.get("/openapi.json").json()

    operation = schema["paths"]["/api/entries/{id}"][method]

    assert operation["operationId"] == operation_id
    assert [(p["name"], p["in"], p["schema"]["type"]) for p in operation["parameters"]] == [
        ("id", "path", "string")
    ]


def test_delete_is_declared_as_204_without_a_body(client):
    schema = client.get("/openapi.json").json()

    responses = schema["paths"]["/api/entries/{id}"]["delete"]["responses"]

    assert "204" in responses
    assert "content" not in responses["204"]
    assert "200" not in responses
