"""API tests for creating, getting, listing and searching entries (#5, openapi.yaml `/entries`)."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.clock import get_now
from app.models import VocabularyEntry as EntryModel
from app.schemas.entry import MAX_LENGTHS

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


@pytest.mark.parametrize(
    "raw_id",
    ["abc", "0", "-1", "1.0", "01", "+1", "1_0", "%201", "١", "99999999999999999999",
     "9223372036854775808", "1%20", "%EF%BC%91"],
    ids=["letters", "zero", "negative", "decimal", "leading-zero", "plus", "underscore",
         "leading-space", "arabic-indic-one", "too-large", "int64-max-plus-one",
         "trailing-space", "fullwidth-one"],
)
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
