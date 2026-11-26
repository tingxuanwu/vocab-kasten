# Issue #3: SQLAlchemy models for vocabulary entries and review events, against a real
# temporary SQLite database (the `db` and `session_factory` fixtures in conftest.py).
import sqlite3
from contextlib import closing
import subprocess
import sys
import warnings
from datetime import UTC, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event as sa_event
from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import IntegrityError, StatementError

from app.config import BACKEND_DIR, Settings
from app.main import create_app
from app.models import ReviewEvent, VocabularyEntry
from tests.conftest import CHECK_VIOLATION, FOREIGN_KEY_VIOLATION, sqlite_url

T0 = datetime(2026, 11, 1, 9, 30, tzinfo=UTC)

ENTRY_COLUMNS = {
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
REVIEW_EVENT_COLUMNS = {
    "id",
    "vocabulary_entry_id",
    "reviewed_at",
    "result",
    "previous_interval_days",
    "next_interval_days",
}


def make_entry(db, **overrides) -> VocabularyEntry:
    values = {"term": "die Sehnsucht", "created_at": T0, "updated_at": T0} | overrides
    entry = VocabularyEntry(**values)
    db.add(entry)
    db.commit()
    return entry


def make_event(db, entry: VocabularyEntry, **overrides) -> ReviewEvent:
    values = {
        "vocabulary_entry_id": entry.id,
        "reviewed_at": T0,
        "result": "remembered",
        "previous_interval_days": 1,
        "next_interval_days": 3,
    } | overrides
    event = ReviewEvent(**values)
    db.add(event)
    db.commit()
    return event


def table_names(database_path) -> set[str]:
    with sqlite3.connect(database_path) as conn:
        rows = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    # sqlite_sequence is SQLite's own bookkeeping table for AUTOINCREMENT keys.
    return {name for (name,) in rows} - {"sqlite_sequence"}


def event_count(db, entry_id: int | None = None) -> int:
    query = select(func.count()).select_from(ReviewEvent)
    if entry_id is not None:
        query = query.where(ReviewEvent.vocabulary_entry_id == entry_id)
    return db.scalar(query)


# Tables and startup


def test_starting_the_app_on_a_new_file_creates_exactly_the_two_tables(settings, database_path):
    with TestClient(create_app(settings)):
        pass

    assert table_names(database_path) == {"vocabulary_entries", "review_events"}


def test_app_startup_creates_the_tables_without_the_test_importing_the_models(tmp_path):
    # A fresh interpreter that imports only app.main, so the models can't be loaded by a test.
    database_path = tmp_path / "fresh.db"
    script = (
        "import sys\n"
        "from fastapi.testclient import TestClient\n"
        "from app.config import Settings\n"
        "from app.main import create_app\n"
        "with TestClient(create_app(Settings(database_url='sqlite:///' + sys.argv[1]))):\n"
        "    pass\n"
    )
    env = {"VOCABKASTEN_DATABASE_URL": sqlite_url(tmp_path / "import-guard.db"), "PATH": ""}
    subprocess.run(
        [sys.executable, "-c", script, str(database_path)], cwd=BACKEND_DIR, env=env, check=True
    )

    assert table_names(database_path) == {"vocabulary_entries", "review_events"}


def test_a_database_file_without_tables_gets_both_tables_on_the_next_start(tmp_path):
    # What the #2 skeleton left behind: a valid SQLite file with no tables.
    database_path = tmp_path / "skeleton.db"
    sqlite3.connect(database_path).close()
    database_path.touch()
    assert table_names(database_path) == set()

    with TestClient(create_app(Settings(database_url=sqlite_url(database_path)))):
        pass

    assert table_names(database_path) == {"vocabulary_entries", "review_events"}


def test_an_entry_saved_before_a_restart_is_still_there_after_it(settings):
    with TestClient(create_app(settings)) as client:
        with client.app.state.session_factory() as session:
            make_entry(session, term="Feierabend machen")

    with TestClient(create_app(settings)) as client:
        with client.app.state.session_factory() as session:
            terms = session.scalars(select(VocabularyEntry.term)).all()

    assert terms == ["Feierabend machen"]


def test_vocabulary_entries_has_the_spec_columns(db):
    columns = {c["name"] for c in inspect(db.get_bind()).get_columns("vocabulary_entries")}

    assert columns == ENTRY_COLUMNS


def test_review_events_has_the_spec_columns(db):
    columns = {c["name"] for c in inspect(db.get_bind()).get_columns("review_events")}

    assert columns == REVIEW_EVENT_COLUMNS


@pytest.mark.parametrize("missing", ["term", "created_at", "updated_at"])
def test_saving_an_entry_without_a_required_field_fails(db, missing):
    values = {"term": "die Sehnsucht", "created_at": T0, "updated_at": T0}
    del values[missing]
    db.add(VocabularyEntry(**values))

    with pytest.raises(IntegrityError):
        db.commit()


def test_new_entry_without_consecutive_remembered_stores_zero_and_allows_nulls(db, session_factory):
    entry = make_entry(db)

    with session_factory() as fresh:
        stored = fresh.get(VocabularyEntry, entry.id)

    assert stored.consecutive_remembered == 0
    assert stored.meaning is None
    assert stored.explanation is None
    assert stored.example_sentence is None
    assert stored.example_translation is None
    assert stored.next_review_at is None
    assert stored.interval_days is None


@pytest.mark.parametrize("missing", ["vocabulary_entry_id", "reviewed_at", "result", "next_interval_days"])
def test_saving_a_review_event_without_a_required_field_fails(db, missing):
    entry = make_entry(db)
    values = {
        "vocabulary_entry_id": entry.id,
        "reviewed_at": T0,
        "result": "again",
        "next_interval_days": 1,
    }
    del values[missing]
    db.add(ReviewEvent(**values))

    with pytest.raises(IntegrityError):
        db.commit()


def test_review_event_previous_interval_can_be_null(db, session_factory):
    event = make_event(db, make_entry(db), previous_interval_days=None)

    with session_factory() as fresh:
        assert fresh.get(ReviewEvent, event.id).previous_interval_days is None


@pytest.mark.parametrize("result", ["again", "remembered"])
def test_review_event_accepts_both_results(db, result):
    event = make_event(db, make_entry(db), result=result)

    assert db.scalar(select(ReviewEvent.result).where(ReviewEvent.id == event.id)) == result


@pytest.mark.parametrize("result", ["maybe", "Remembered", ""])
def test_review_event_with_another_result_is_rejected_by_the_orm(db, result):
    entry = make_entry(db)
    db.add(ReviewEvent(vocabulary_entry_id=entry.id, reviewed_at=T0, result=result, next_interval_days=1))

    with pytest.raises(IntegrityError):
        db.commit()


@pytest.mark.parametrize("result", ["maybe", "Remembered"])
def test_review_event_with_another_result_is_rejected_by_the_database(db, result):
    # Raw SQL bypasses SQLAlchemy and Pydantic, so only a database constraint can stop it.
    entry = make_entry(db)

    with pytest.raises(IntegrityError, match=CHECK_VIOLATION):
        db.execute(
            text(
                "INSERT INTO review_events (vocabulary_entry_id, reviewed_at, result, next_interval_days) "
                "VALUES (:entry_id, '2026-11-01 09:30:00', :result, 1)"
            ),
            {"entry_id": entry.id, "result": result},
        )


def test_entries_get_different_ids_and_a_deleted_id_is_not_reused(db):
    first = make_entry(db, term="Äpfel")
    newest = make_entry(db, term="die Straße")
    assert first.id != newest.id

    deleted_id = newest.id
    db.delete(newest)
    db.commit()
    replacement = make_entry(db, term="der Weg")

    assert replacement.id > deleted_id


# Relationships and cascade


def test_review_event_for_an_unknown_entry_fails_and_stores_nothing(db):
    db.add(ReviewEvent(vocabulary_entry_id=999, reviewed_at=T0, result="again", next_interval_days=1))

    with pytest.raises(IntegrityError, match=FOREIGN_KEY_VIOLATION):
        db.commit()
    db.rollback()

    assert event_count(db) == 0


def test_deleting_an_entry_with_raw_sql_deletes_its_review_events(db):
    entry = make_entry(db)
    make_event(db, entry)
    make_event(db, entry, result="again", next_interval_days=1)
    entry_id = entry.id
    db.expunge_all()

    db.execute(text("DELETE FROM vocabulary_entries WHERE id = :id"), {"id": entry_id})
    db.commit()

    assert event_count(db, entry_id) == 0


def test_orm_delete_removes_review_events_that_are_loaded(db):
    entry = make_entry(db)
    make_event(db, entry)
    assert len(entry.review_events) == 1

    db.delete(entry)
    db.commit()

    assert event_count(db) == 0


def test_orm_delete_removes_review_events_that_are_not_loaded(db, session_factory):
    entry = make_entry(db)
    make_event(db, entry)
    make_event(db, entry, result="again")

    with session_factory() as fresh:
        stored = fresh.get(VocabularyEntry, entry.id)
        assert "review_events" not in stored.__dict__
        fresh.delete(stored)
        fresh.commit()

    assert event_count(db) == 0


def test_orm_delete_never_sets_the_entry_id_to_null(db, session_factory):
    # NOT NULL would turn an UPDATE ... SET vocabulary_entry_id = NULL into an error,
    # so recording the statements is the direct check that the ORM deletes instead.
    entry = make_entry(db)
    make_event(db, entry)
    statements: list[str] = []

    engine = db.get_bind()

    def record(_conn, _cursor, statement, *_args):
        statements.append(statement)

    sa_event.listen(engine, "before_cursor_execute", record)
    try:
        for loaded in (True, False):
            target = make_entry(db, term=f"loaded={loaded}")
            make_event(db, target)
            with session_factory() as session:
                stored = session.get(VocabularyEntry, target.id)
                if loaded:
                    stored.review_events  # noqa: B018 (loads the collection)
                session.delete(stored)
                session.commit()
    finally:
        sa_event.remove(engine, "before_cursor_execute", record)

    assert not [s for s in statements if s.lstrip().upper().startswith("UPDATE REVIEW_EVENTS")]


def test_deleting_one_entry_leaves_other_entries_review_events_untouched(db):
    kept = make_entry(db, term="gemütlich")
    kept_event = make_event(db, kept)
    removed = make_entry(db, term="unterwegs")
    make_event(db, removed)

    db.delete(removed)
    db.commit()

    assert db.scalars(select(ReviewEvent.id)).all() == [kept_event.id]


# Text


@pytest.mark.parametrize("term", ["Äpfel", "die Straße", "Feierabend machen", "  der Weg "])
def test_text_reads_back_exactly_as_written(db, session_factory, term):
    entry = make_entry(db, term=term, meaning=term)

    with session_factory() as fresh:
        stored = fresh.get(VocabularyEntry, entry.id)

    assert (stored.term, stored.meaning) == (term, term)


# Timestamps


def test_timestamps_read_back_in_a_new_session_are_utc_aware(db, session_factory):
    entry = make_entry(db, next_review_at=T0 + timedelta(days=1))
    event = make_event(db, entry)

    with session_factory() as fresh:
        stored_entry = fresh.get(VocabularyEntry, entry.id)
        stored_event = fresh.get(ReviewEvent, event.id)

    for value in (
        stored_entry.created_at,
        stored_entry.updated_at,
        stored_entry.next_review_at,
        stored_event.reviewed_at,
    ):
        assert value.utcoffset() == timedelta(0)
    assert stored_entry.created_at == T0


def test_timestamp_in_another_zone_is_stored_as_the_same_instant_in_utc(db, session_factory):
    berlin_winter = timezone(timedelta(hours=1))
    entry = make_entry(db, created_at=datetime(2026, 11, 1, 10, 30, tzinfo=berlin_winter))

    with session_factory() as fresh:
        stored = fresh.get(VocabularyEntry, entry.id)
        raw = fresh.scalar(text("SELECT created_at FROM vocabulary_entries WHERE id = :id"), {"id": entry.id})

    assert stored.created_at == datetime(2026, 11, 1, 9, 30, tzinfo=UTC)
    assert stored.created_at.tzinfo is UTC
    # Stored without an offset. SQLite returns the raw value as text, PostgreSQL as a naive datetime.
    assert str(raw).startswith("2026-11-01 09:30:00")


def test_saving_a_timestamp_without_timezone_raises(db):
    db.add(VocabularyEntry(term="Äpfel", created_at=datetime(2026, 11, 1, 9, 30), updated_at=T0))

    with pytest.raises(StatementError, match="no timezone"):
        db.commit()


# Interval and count checks (issue #21). Raw SQL bypasses SQLAlchemy and Pydantic, so these
# prove the database itself rejects the values.

CHECK_NAMES = {
    "vocabulary_entries": {
        "ck_vocabulary_entries_interval_days_positive",
        "ck_vocabulary_entries_consecutive_remembered_non_negative",
    },
    "review_events": {
        "ck_review_events_previous_interval_days_positive",
        "ck_review_events_next_interval_days_positive",
    },
}


def table_sql(database_path) -> dict[str, str]:
    with closing(sqlite3.connect(database_path)) as conn:
        rows = conn.execute(
            "SELECT name, sql FROM sqlite_master WHERE type = 'table' AND name != 'sqlite_sequence'"
        ).fetchall()
    return dict(rows)


def insert_entry_sql(db, interval_days=None, consecutive_remembered=0):
    db.execute(
        text(
            "INSERT INTO vocabulary_entries (term, created_at, updated_at, interval_days, consecutive_remembered) "
            "VALUES ('Äpfel', '2026-11-01 09:30:00', '2026-11-01 09:30:00', :interval, :count)"
        ),
        {"interval": interval_days, "count": consecutive_remembered},
    )


def insert_event_sql(db, entry_id, previous_interval_days=1, next_interval_days=3):
    db.execute(
        text(
            "INSERT INTO review_events "
            "(vocabulary_entry_id, reviewed_at, result, previous_interval_days, next_interval_days) "
            "VALUES (:entry_id, '2026-11-01 09:30:00', 'remembered', :previous, :next)"
        ),
        {"entry_id": entry_id, "previous": previous_interval_days, "next": next_interval_days},
    )


def entry_count(db) -> int:
    return db.scalar(select(func.count()).select_from(VocabularyEntry))


def test_each_check_constraint_is_in_the_table_sql_on_a_new_database(settings, database_path):
    with TestClient(create_app(settings)):
        pass

    sql = table_sql(database_path)

    for table, names in CHECK_NAMES.items():
        for name in names:
            assert f"CONSTRAINT {name} CHECK" in sql[table]
    assert "CONSTRAINT review_result CHECK" in sql["review_events"]
    assert "next_interval_days INTEGER NOT NULL" in sql["review_events"]


@pytest.mark.parametrize(
    "column, value",
    [("interval_days", 0), ("interval_days", -1), ("consecutive_remembered", -1)],
)
def test_zero_or_negative_entry_schedule_is_rejected_by_the_database(db, column, value):
    with pytest.raises(IntegrityError, match=CHECK_VIOLATION):
        insert_entry_sql(db, **{column: value})
    db.rollback()

    assert entry_count(db) == 0


@pytest.mark.parametrize("value", [0, -1])
@pytest.mark.parametrize("column", ["previous_interval_days", "next_interval_days"])
def test_zero_or_negative_review_interval_is_rejected_by_the_database(db, column, value):
    entry = make_entry(db)

    with pytest.raises(IntegrityError, match=CHECK_VIOLATION):
        insert_event_sql(db, entry.id, **{column: value})
    db.rollback()

    assert event_count(db) == 0


def test_raw_update_to_a_zero_interval_is_rejected_and_the_value_is_kept(db, session_factory):
    entry = make_entry(db, meaning="apples", interval_days=7)

    with pytest.raises(IntegrityError, match=CHECK_VIOLATION):
        db.execute(text("UPDATE vocabulary_entries SET interval_days = 0 WHERE id = :id"), {"id": entry.id})
    db.rollback()

    with session_factory() as fresh:
        assert fresh.get(VocabularyEntry, entry.id).interval_days == 7


def test_raw_update_to_a_negative_count_is_rejected_and_the_value_is_kept(db, session_factory):
    entry = make_entry(db, meaning="apples", interval_days=7, consecutive_remembered=2)

    with pytest.raises(IntegrityError, match=CHECK_VIOLATION):
        db.execute(
            text("UPDATE vocabulary_entries SET consecutive_remembered = -1 WHERE id = :id"),
            {"id": entry.id},
        )
    db.rollback()

    with session_factory() as fresh:
        assert fresh.get(VocabularyEntry, entry.id).consecutive_remembered == 2


@pytest.mark.parametrize("column", ["previous_interval_days", "next_interval_days"])
def test_raw_update_to_a_zero_review_interval_is_rejected_and_the_value_is_kept(
    db, session_factory, column
):
    entry = make_entry(db, meaning="apples", interval_days=7)
    event = make_event(db, entry, previous_interval_days=3, next_interval_days=7)

    with pytest.raises(IntegrityError, match=CHECK_VIOLATION):
        db.execute(text(f"UPDATE review_events SET {column} = 0 WHERE id = :id"), {"id": event.id})
    db.rollback()

    with session_factory() as fresh:
        stored = fresh.get(ReviewEvent, event.id)
        assert (stored.previous_interval_days, stored.next_interval_days) == (3, 7)


def test_zero_interval_saved_through_the_orm_is_rejected_and_not_stored(db):
    db.add(VocabularyEntry(term="Äpfel", created_at=T0, updated_at=T0, interval_days=0))

    with pytest.raises(IntegrityError, match=CHECK_VIOLATION):
        db.commit()
    db.rollback()

    assert entry_count(db) == 0


@pytest.mark.parametrize("column", ["previous_interval_days", "next_interval_days"])
def test_zero_review_interval_saved_through_the_orm_is_rejected_and_not_stored(db, column):
    entry = make_entry(db, meaning="apples", interval_days=1)
    values = {"previous_interval_days": 1, "next_interval_days": 3} | {column: 0}
    db.add(
        ReviewEvent(vocabulary_entry_id=entry.id, reviewed_at=T0, result="remembered", **values)
    )

    with pytest.raises(IntegrityError, match=CHECK_VIOLATION):
        db.commit()
    db.rollback()

    assert event_count(db) == 0


def test_the_smallest_allowed_values_are_stored_and_read_back(db, session_factory):
    entry = make_entry(db, meaning="apples", interval_days=1, consecutive_remembered=0)
    event = make_event(db, entry, previous_interval_days=1, next_interval_days=1)

    with session_factory() as fresh:
        stored_entry = fresh.get(VocabularyEntry, entry.id)
        stored_event = fresh.get(ReviewEvent, event.id)

    assert (stored_entry.interval_days, stored_entry.consecutive_remembered) == (1, 0)
    assert (stored_event.previous_interval_days, stored_event.next_interval_days) == (1, 1)


def test_raw_insert_without_consecutive_remembered_gets_zero_and_passes_its_check(db):
    db.execute(
        text(
            "INSERT INTO vocabulary_entries (term, created_at, updated_at) "
            "VALUES ('Äpfel', '2026-11-01 09:30:00', '2026-11-01 09:30:00')"
        )
    )
    db.commit()

    assert db.scalar(select(VocabularyEntry.consecutive_remembered)) == 0


# The tables exactly as `create_all` made them before issue #21, without the interval checks.
OLD_TABLES_SQL = [
    "CREATE TABLE vocabulary_entries (\n"
    "\tid INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, \n"
    "\tterm TEXT NOT NULL, \n"
    "\tmeaning TEXT, \n"
    "\texplanation TEXT, \n"
    "\texample_sentence TEXT, \n"
    "\texample_translation TEXT, \n"
    "\tcreated_at DATETIME NOT NULL, \n"
    "\tupdated_at DATETIME NOT NULL, \n"
    "\tnext_review_at DATETIME, \n"
    "\tinterval_days INTEGER, \n"
    "\tconsecutive_remembered INTEGER DEFAULT '0' NOT NULL\n"
    ")",
    "CREATE TABLE review_events (\n"
    "\tid INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, \n"
    "\tvocabulary_entry_id INTEGER NOT NULL, \n"
    "\treviewed_at DATETIME NOT NULL, \n"
    "\tresult VARCHAR(10) NOT NULL, \n"
    "\tprevious_interval_days INTEGER, \n"
    "\tnext_interval_days INTEGER NOT NULL, \n"
    "\tFOREIGN KEY(vocabulary_entry_id) REFERENCES vocabulary_entries (id) ON DELETE CASCADE, \n"
    "\tCONSTRAINT review_result CHECK (result IN ('again', 'remembered'))\n"
    ")",
    "CREATE INDEX ix_review_events_vocabulary_entry_id ON review_events (vocabulary_entry_id)",
]


def test_a_database_file_with_the_old_tables_starts_and_is_left_unchanged(tmp_path):
    database_path = tmp_path / "before-21.db"
    with closing(sqlite3.connect(database_path)) as conn, conn:
        for statement in OLD_TABLES_SQL:
            conn.execute(statement)
        conn.execute(
            "INSERT INTO vocabulary_entries "
            "(term, meaning, created_at, updated_at, next_review_at, interval_days, consecutive_remembered) "
            "VALUES ('gemütlich', 'cosy', '2026-11-01 09:30:00.000000', '2026-11-01 09:30:00.000000', "
            "'2026-11-02 09:30:00.000000', 1, 0)"
        )
    before = table_sql(database_path)

    # Any warning during startup fails the test; create_all must skip the existing tables quietly.
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with TestClient(create_app(Settings(database_url=sqlite_url(database_path)))) as client:
            with client.app.state.session_factory() as session:
                stored = session.scalars(select(VocabularyEntry)).one()

    assert table_sql(database_path) == before
    assert "ck_" not in "".join(before.values())
    assert (stored.term, stored.meaning, stored.interval_days, stored.consecutive_remembered) == (
        "gemütlich",
        "cosy",
        1,
        0,
    )
    assert stored.next_review_at == T0 + timedelta(days=1)
