# Issue #3: Pydantic schemas for the shapes in openapi.yaml. Most of these need no database;
# the ORM round-trip tests use the `db` fixture because they read real stored values.
import datetime as dt
from datetime import UTC, datetime, timedelta

import pytest
import yaml
from pydantic import BaseModel, ValidationError

from app import schemas
from app.config import BACKEND_DIR
from app.models import ReviewEvent as ReviewEventRow
from app.models import VocabularyEntry as VocabularyEntryRow
from app.schemas import (
    DailyActivity,
    DashboardStats,
    EntryInput,
    ReviewEvent,
    ReviewInput,
    ReviewResult,
    VocabularyEntry,
)

T0 = datetime(2026, 11, 1, 9, 30, tzinfo=UTC)
OPTIONAL_FIELDS = ["meaning", "explanation", "example_sentence", "example_translation"]
OPENAPI = yaml.safe_load((BACKEND_DIR.parent / "openapi.yaml").read_text())["components"]["schemas"]


def error_fields(exc: pytest.ExceptionInfo[ValidationError]) -> set[str]:
    return {err["loc"][0] for err in exc.value.errors()}


def entry_json(**overrides) -> dict:
    values = {
        "id": 42,
        "term": "die Sehnsucht",
        "meaning": None,
        "explanation": None,
        "example_sentence": None,
        "example_translation": None,
        "created_at": T0,
        "updated_at": T0,
        "next_review_at": None,
        "interval_days": None,
        "consecutive_remembered": 0,
    } | overrides
    return values


def week(start=dt.date(2026, 11, 1), days=7) -> list[dict]:
    return [{"date": start + timedelta(days=i), "count": 0} for i in range(days)]


# EntryInput


def test_entry_input_with_only_a_term_is_valid_and_optional_fields_are_null():
    parsed = EntryInput.model_validate({"term": "die Sehnsucht"})

    assert parsed.term == "die Sehnsucht"
    assert [getattr(parsed, f) for f in OPTIONAL_FIELDS] == [None, None, None, None]


@pytest.mark.parametrize(
    "body",
    [{}, {"term": None}, {"term": ""}, {"term": "   "}, {"term": "\t\n"}, {"term": " "}],
    ids=["missing", "null", "empty", "spaces", "tab-newline", "non-breaking-space"],
)
def test_entry_input_rejects_a_missing_or_blank_term(body):
    with pytest.raises(ValidationError) as exc:
        EntryInput.model_validate(body)

    assert error_fields(exc) == {"term"}


@pytest.mark.parametrize("field", ["term", "meaning"])
def test_entry_input_rejects_a_non_string_instead_of_converting_it(field):
    body = {"term": "Äpfel", field: 123}

    with pytest.raises(ValidationError) as exc:
        EntryInput.model_validate(body)

    assert error_fields(exc) == {field}


def test_entry_input_rejects_a_non_string_in_json_too():
    with pytest.raises(ValidationError) as exc:
        EntryInput.model_validate_json('{"term": "Äpfel", "meaning": 123}')

    assert error_fields(exc) == {"meaning"}


@pytest.mark.parametrize("term", ["  der Weg ", "Äpfel", "die Straße", "Feierabend machen"])
def test_entry_input_keeps_the_term_exactly_as_submitted(term):
    assert EntryInput.model_validate({"term": term}).term == term


@pytest.mark.parametrize("field", OPTIONAL_FIELDS)
@pytest.mark.parametrize("value", ["missing", None, "", "   ", "\t\n", " "])
def test_entry_input_turns_a_blank_optional_field_into_null(field, value):
    body = {"term": "Äpfel"}
    if value != "missing":
        body[field] = value

    assert getattr(EntryInput.model_validate(body), field) is None


@pytest.mark.parametrize("field", OPTIONAL_FIELDS)
def test_entry_input_keeps_surrounding_spaces_of_an_optional_field_with_text(field):
    parsed = EntryInput.model_validate({"term": "Äpfel", field: " apples "})

    assert getattr(parsed, field) == " apples "


def test_entry_input_ignores_the_extra_fields_the_edit_form_sends():
    body = {
        "id": "42",
        "term": "gemütlich",
        "meaning": "cosy",
        "explanation": None,
        "example_sentence": "Das Café ist sehr gemütlich.",
        "example_translation": "The café is very cosy.",
        "created_at": "2026-11-01T09:30:00Z",
        "updated_at": "2026-11-01T09:30:00Z",
        "next_review_at": "2026-11-02T09:30:00Z",
        "interval_days": 1,
        "consecutive_remembered": 0,
        "foo": "bar",
    }

    parsed = EntryInput.model_validate(body)

    assert parsed.model_dump() == {
        "term": "gemütlich",
        "meaning": "cosy",
        "explanation": None,
        "example_sentence": "Das Café ist sehr gemütlich.",
        "example_translation": "The café is very cosy.",
    }


def test_entry_input_drops_out_of_range_schedule_values_instead_of_rejecting_them():
    # Issue #21: the response schema rejects these values, but the request schema ignores them.
    body = {
        "term": "gemütlich",
        "meaning": "cosy",
        "interval_days": 0,
        "consecutive_remembered": -1,
    }

    parsed = EntryInput.model_validate(body)

    assert parsed.model_dump() == {
        "term": "gemütlich",
        "meaning": "cosy",
        "explanation": None,
        "example_sentence": None,
        "example_translation": None,
    }


# EntryInput length limits (decided by the user). Literal values, so a changed limit in
# app/schemas fails here instead of silently passing.

LIMITS = {
    "term": 100,
    "meaning": 250,
    "explanation": 1000,
    "example_sentence": 250,
    "example_translation": 250,
}


def body_with(field: str, value: str) -> dict:
    return {"term": "Äpfel"} | {field: value}


@pytest.mark.parametrize("field", LIMITS)
def test_a_value_of_exactly_the_limit_is_accepted_and_reads_back_unchanged(db, session_factory, field):
    value = "ä" * LIMITS[field]
    parsed = EntryInput.model_validate(body_with(field, value))
    row = VocabularyEntryRow(**parsed.model_dump(), created_at=T0, updated_at=T0)
    db.add(row)
    db.commit()

    with session_factory() as fresh:
        assert getattr(fresh.get(VocabularyEntryRow, row.id), field) == value


@pytest.mark.parametrize("field", LIMITS)
def test_a_value_one_character_over_the_limit_is_rejected(field):
    with pytest.raises(ValidationError) as exc:
        EntryInput.model_validate(body_with(field, "a" * (LIMITS[field] + 1)))

    assert error_fields(exc) == {field}


@pytest.mark.parametrize(
    "term, accepted",
    [
        ("ä" * 100, True),  # 200 bytes in UTF-8
        ("ß" * 50 + "Ä" * 51, False),  # 101 characters
        ("\U0001f600" * 100, True),  # one code point each, two UTF-16 units
    ],
    ids=["100-umlauts", "101-german-letters", "100-emoji"],
)
def test_limits_count_characters_not_bytes(term, accepted):
    if accepted:
        assert EntryInput.model_validate({"term": term}).term == term
    else:
        with pytest.raises(ValidationError) as exc:
            EntryInput.model_validate({"term": term})
        assert error_fields(exc) == {"term"}


def test_surrounding_spaces_count_towards_the_term_limit():
    with pytest.raises(ValidationError) as exc:
        EntryInput.model_validate({"term": " " + "a" * 100})

    assert error_fields(exc) == {"term"}


@pytest.mark.parametrize("field", [f for f in LIMITS if f != "term"])
def test_whitespace_only_optional_value_over_the_limit_is_rejected_not_nulled(field):
    with pytest.raises(ValidationError) as exc:
        EntryInput.model_validate(body_with(field, " " * (LIMITS[field] + 1)))

    assert error_fields(exc) == {field}


@pytest.mark.parametrize("field", [f for f in LIMITS if f != "term"])
def test_whitespace_only_optional_value_within_the_limit_still_becomes_null(field):
    assert getattr(EntryInput.model_validate(body_with(field, " " * LIMITS[field])), field) is None


def test_null_and_missing_optional_fields_are_not_affected_by_limits():
    parsed = EntryInput.model_validate({"term": "Äpfel", "meaning": None, "explanation": None})

    assert [getattr(parsed, f) for f in OPTIONAL_FIELDS] == [None, None, None, None]


def test_edit_form_body_is_limited_only_on_the_editable_fields():
    long = "x" * 5000
    body = {
        "id": long,
        "term": "gemütlich",
        "meaning": "cosy",
        "created_at": long,
        "next_review_at": long,
        "foo": long,
    }

    assert EntryInput.model_validate(body).model_dump() == {
        "term": "gemütlich",
        "meaning": "cosy",
        "explanation": None,
        "example_sentence": None,
        "example_translation": None,
    }


def max_length(prop: dict) -> int | None:
    """maxLength of a property, also when Pydantic puts it on the string branch of an anyOf."""
    if "maxLength" in prop:
        return prop["maxLength"]
    found = {max_length(option) for option in prop.get("anyOf", [])} - {None}
    return found.pop() if found else None


def test_openapi_entry_input_declares_the_limits():
    props = OPENAPI["EntryInput"]["properties"]

    assert {f: props[f].get("maxLength") for f in LIMITS} == LIMITS
    assert "before any trimming" in OPENAPI["EntryInput"]["description"]


def test_generated_entry_input_schema_declares_the_limits():
    props = EntryInput.model_json_schema()["properties"]

    assert {f: max_length(props[f]) for f in LIMITS} == LIMITS


# ReviewInput


@pytest.mark.parametrize("result", ["again", "remembered"])
def test_review_input_accepts_both_results(result):
    assert ReviewInput.model_validate({"result": result}).result == ReviewResult(result)


@pytest.mark.parametrize(
    "body",
    [{}, {"result": None}, {"result": "Remembered"}, {"result": "maybe"}, {"result": ""}],
    ids=["missing", "null", "capitalised", "maybe", "empty"],
)
def test_review_input_rejects_anything_else(body):
    with pytest.raises(ValidationError) as exc:
        ReviewInput.model_validate(body)

    assert error_fields(exc) == {"result"}


# Response schemas, built from ORM objects


def test_vocabulary_entry_is_built_from_a_stored_entry(db, session_factory):
    row = VocabularyEntryRow(
        term="die Sehnsucht",
        meaning="longing, yearning",
        created_at=T0,
        updated_at=T0,
        next_review_at=T0 + timedelta(days=1),
        interval_days=1,
    )
    db.add(row)
    db.commit()

    with session_factory() as fresh:
        out = VocabularyEntry.model_validate(fresh.get(VocabularyEntryRow, row.id)).model_dump(mode="json")

    assert out == {
        "id": str(row.id),
        "term": "die Sehnsucht",
        "meaning": "longing, yearning",
        "explanation": None,
        "example_sentence": None,
        "example_translation": None,
        "created_at": "2026-11-01T09:30:00Z",
        "updated_at": "2026-11-01T09:30:00Z",
        "next_review_at": "2026-11-02T09:30:00Z",
        "interval_days": 1,
        "consecutive_remembered": 0,
    }


def test_review_event_is_built_from_a_stored_event(db, session_factory):
    entry = VocabularyEntryRow(term="Äpfel", meaning="apples", created_at=T0, updated_at=T0)
    db.add(entry)
    db.commit()
    row = ReviewEventRow(
        vocabulary_entry_id=entry.id,
        reviewed_at=T0,
        result="remembered",
        previous_interval_days=None,
        next_interval_days=3,
    )
    db.add(row)
    db.commit()

    with session_factory() as fresh:
        out = ReviewEvent.model_validate(fresh.get(ReviewEventRow, row.id)).model_dump(mode="json")

    assert out == {
        "id": str(row.id),
        "vocabulary_entry_id": str(entry.id),
        "reviewed_at": "2026-11-01T09:30:00Z",
        "result": "remembered",
        "previous_interval_days": None,
        "next_interval_days": 3,
    }


def test_ids_serialize_as_strings():
    entry = VocabularyEntry.model_validate(entry_json(id=1)).model_dump(mode="json")
    event = ReviewEvent.model_validate(
        {
            "id": 7,
            "vocabulary_entry_id": 1,
            "reviewed_at": T0,
            "result": "again",
            "previous_interval_days": 3,
            "next_interval_days": 1,
        }
    ).model_dump(mode="json")

    assert entry["id"] == "1"
    assert (event["id"], event["vocabulary_entry_id"]) == ("7", "1")


def test_all_entry_fields_are_present_with_nulls_kept():
    out = VocabularyEntry.model_validate(entry_json()).model_dump(mode="json")

    assert set(out) == set(OPENAPI["VocabularyEntry"]["required"])
    assert out["meaning"] is None and out["next_review_at"] is None and out["interval_days"] is None


def test_response_timestamps_must_have_a_timezone():
    with pytest.raises(ValidationError) as exc:
        VocabularyEntry.model_validate(entry_json(created_at=datetime(2026, 11, 1, 9, 30)))

    assert error_fields(exc) == {"created_at"}


def test_negative_consecutive_remembered_is_rejected():
    with pytest.raises(ValidationError) as exc:
        VocabularyEntry.model_validate(entry_json(consecutive_remembered=-1))

    assert error_fields(exc) == {"consecutive_remembered"}


# Intervals (issue #21): at least 1 day, null only where the field is nullable


def review_event_json(**overrides) -> dict:
    # The first review of a new entry: remembered, from the 1-day interval to 3 days.
    return {
        "id": 7,
        "vocabulary_entry_id": 42,
        "reviewed_at": T0,
        "result": "remembered",
        "previous_interval_days": 1,
        "next_interval_days": 3,
    } | overrides


INTERVAL_FIELDS = [
    (VocabularyEntry, entry_json, "interval_days"),
    (ReviewEvent, review_event_json, "previous_interval_days"),
    (ReviewEvent, review_event_json, "next_interval_days"),
]
INTERVAL_IDS = [field for _, _, field in INTERVAL_FIELDS]


@pytest.mark.parametrize("model, body, field", INTERVAL_FIELDS, ids=INTERVAL_IDS)
def test_an_interval_of_one_day_is_accepted(model, body, field):
    assert getattr(model.model_validate(body(**{field: 1})), field) == 1


@pytest.mark.parametrize("value", [0, -1])
@pytest.mark.parametrize("model, body, field", INTERVAL_FIELDS, ids=INTERVAL_IDS)
def test_a_zero_or_negative_interval_is_rejected(model, body, field, value):
    with pytest.raises(ValidationError) as exc:
        model.model_validate(body(**{field: value}))

    assert error_fields(exc) == {field}


@pytest.mark.parametrize(
    "model, body, field",
    [(VocabularyEntry, entry_json, "interval_days"), (ReviewEvent, review_event_json, "previous_interval_days")],
    ids=["interval_days", "previous_interval_days"],
)
def test_a_null_interval_is_accepted_where_the_field_is_nullable(model, body, field):
    assert getattr(model.model_validate(body(**{field: None})), field) is None


def test_a_null_next_interval_is_rejected():
    with pytest.raises(ValidationError) as exc:
        ReviewEvent.model_validate(review_event_json(next_interval_days=None))

    assert error_fields(exc) == {"next_interval_days"}


@pytest.mark.parametrize(
    "previous, following",
    [(1, 3), (None, 1)],
    ids=["first-review-of-a-new-entry", "no-previous-interval"],
)
def test_realistic_review_events_still_validate(previous, following):
    event = ReviewEvent.model_validate(
        review_event_json(previous_interval_days=previous, next_interval_days=following)
    )

    assert (event.previous_interval_days, event.next_interval_days) == (previous, following)


def test_zero_consecutive_remembered_is_accepted():
    assert VocabularyEntry.model_validate(entry_json(consecutive_remembered=0)).consecutive_remembered == 0


def test_generated_schemas_declare_the_minimum_intervals_and_count():
    entry = VocabularyEntry.model_json_schema()["properties"]
    event = ReviewEvent.model_json_schema()["properties"]

    assert {"minimum": 1, "type": "integer"} in entry["interval_days"]["anyOf"]
    assert {"minimum": 1, "type": "integer"} in event["previous_interval_days"]["anyOf"]
    assert event["next_interval_days"]["minimum"] == 1
    assert entry["consecutive_remembered"]["minimum"] == 0


# Dashboard


def test_dashboard_stats_accepts_seven_days_and_dates_serialize_as_yyyy_mm_dd():
    stats = DashboardStats.model_validate({"total_entries": 5, "reviewed_this_week": 2, "weekly_activity": week()})

    out = stats.model_dump(mode="json")

    assert [d["date"] for d in out["weekly_activity"]] == [f"2026-11-0{i}" for i in range(1, 8)]


@pytest.mark.parametrize("days", [6, 8])
def test_dashboard_stats_rejects_other_than_seven_days(days):
    with pytest.raises(ValidationError) as exc:
        DashboardStats.model_validate({"total_entries": 0, "reviewed_this_week": 0, "weekly_activity": week(days=days)})

    assert error_fields(exc) == {"weekly_activity"}


@pytest.mark.parametrize("field", ["total_entries", "reviewed_this_week"])
def test_dashboard_stats_rejects_negative_counts(field):
    body = {"total_entries": 0, "reviewed_this_week": 0, "weekly_activity": week()} | {field: -1}

    with pytest.raises(ValidationError) as exc:
        DashboardStats.model_validate(body)

    assert error_fields(exc) == {field}


def test_daily_activity_rejects_a_negative_count():
    with pytest.raises(ValidationError) as exc:
        DailyActivity.model_validate({"date": "2026-11-01", "count": -1})

    assert error_fields(exc) == {"count"}


# Matching openapi.yaml

SCHEMA_CLASSES = [EntryInput, ReviewInput, VocabularyEntry, ReviewEvent, DashboardStats, DailyActivity]


def test_schema_classes_are_named_after_the_openapi_components():
    exported = set(schemas.__all__)

    assert exported == {
        "EntryInput",
        "ReviewInput",
        "ReviewResult",
        "VocabularyEntry",
        "ReviewEvent",
        "DashboardStats",
        "DailyActivity",
    }
    assert exported <= set(OPENAPI)
    for name in exported:
        assert getattr(schemas, name).__name__ == name


def test_review_result_values_match_openapi():
    assert [r.value for r in ReviewResult] == OPENAPI["ReviewResult"]["enum"]


def is_nullable(prop: dict) -> bool:
    """True if a JSON Schema property allows null, in either OpenAPI 3.1 or Pydantic style."""
    types = prop.get("type", [])
    if isinstance(types, str):
        types = [types]
    return "null" in types or any(is_nullable(option) for option in prop.get("anyOf", []))


@pytest.mark.parametrize("model", SCHEMA_CLASSES, ids=lambda m: m.__name__)
def test_required_and_nullable_fields_match_openapi(model: type[BaseModel]):
    expected = OPENAPI[model.__name__]
    generated = model.model_json_schema()

    assert set(generated["properties"]) == set(expected["properties"])
    assert set(generated.get("required", [])) == set(expected.get("required", []))
    nullable = {name for name, prop in generated["properties"].items() if is_nullable(prop)}
    expected_nullable = {name for name, prop in expected["properties"].items() if is_nullable(prop)}
    assert nullable == expected_nullable


def minimum(prop: dict) -> int | None:
    """minimum of a property, also when it sits on the integer branch of an anyOf."""
    if "minimum" in prop:
        return prop["minimum"]
    found = {minimum(option) for option in prop.get("anyOf", [])} - {None}
    return found.pop() if found else None


@pytest.mark.parametrize("model", SCHEMA_CLASSES, ids=lambda m: m.__name__)
def test_minimums_match_openapi(model: type[BaseModel]):
    # Issue #21: every `minimum` on either side, so one added or changed on only one side fails.
    expected = {name: minimum(prop) for name, prop in OPENAPI[model.__name__]["properties"].items()}
    generated = {name: minimum(prop) for name, prop in model.model_json_schema()["properties"].items()}

    assert generated == expected
