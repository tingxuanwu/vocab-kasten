import hashlib
import os
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

# Safety net, set before anything imports app.main: the module-level `app` must never
# point at the development database while tests run. The replaced variable is removed, since
# startup rejects it, so a developer who still has it set can run the tests.
os.environ["VOCABKASTEN_DATABASE_URL"] = f"sqlite:///{Path(tempfile.mkdtemp()) / 'import-guard.db'}"
os.environ.pop("VOCABKASTEN_DATABASE_PATH", None)

# Optional: run the database tests against another database, such as PostgreSQL (#50). Unset, every
# test gets its own temporary SQLite file. Set, the tests that use the `settings`, `client` or `db`
# fixtures run on this database instead, and every table in it is dropped before each test, so it
# must be a database for tests only: its name has to end in "_test". Tests about SQLite itself
# (its file, PRAGMAs, table SQL) are skipped.
TEST_DATABASE_URL_ENV = "VOCABKASTEN_TEST_DATABASE_URL"
TEST_DATABASE_URL = os.environ.get(TEST_DATABASE_URL_ENV, "").strip() or None

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from sqlalchemy.orm import Session, sessionmaker  # noqa: E402

from sqlalchemy import make_url  # noqa: E402

from app import models  # noqa: E402, F401  (registers the tables, so drop_all knows them)
from app.clock import get_now  # noqa: E402
from app.config import DEFAULT_DATABASE_PATH, Settings  # noqa: E402
from app.database import Base, init_db, make_engine, make_session_factory  # noqa: E402
from app.main import create_app  # noqa: E402

ALLOWED_ORIGIN = "http://localhost:8080"

CLOCK_START = datetime(2026, 1, 10, 12, 0, 0, tzinfo=UTC)


def fingerprint(path: Path) -> tuple | None:
    """What a file looks like on disk: None if missing, else size, modification time and content hash."""
    if not path.exists():
        return None
    stat = path.stat()
    return (stat.st_size, stat.st_mtime_ns, hashlib.sha256(path.read_bytes()).hexdigest())


@pytest.fixture(scope="session", autouse=True)
def development_database_is_untouched():
    """Fail the run if any test created or changed the development database or its folder."""
    folder_existed = DEFAULT_DATABASE_PATH.parent.exists()
    before = fingerprint(DEFAULT_DATABASE_PATH)
    yield
    assert fingerprint(DEFAULT_DATABASE_PATH) == before, (
        f"Tests created or changed the development database {DEFAULT_DATABASE_PATH}"
    )
    assert DEFAULT_DATABASE_PATH.parent.exists() == folder_existed, (
        f"Tests created the development database folder {DEFAULT_DATABASE_PATH.parent}"
    )


def sqlite_url(path: Path) -> str:
    return f"sqlite:///{path}"


def pytest_configure(config: pytest.Config) -> None:
    if TEST_DATABASE_URL is None:
        return
    name = make_url(TEST_DATABASE_URL).database or ""
    if not name.endswith("_test"):
        pytest.exit(
            f"{TEST_DATABASE_URL_ENV} names the database '{name}'. The tests drop every table in it, "
            f"so its name must end in '_test', for example vocabkasten_test",
            returncode=4,
        )


def pytest_report_header() -> str:
    if TEST_DATABASE_URL is None:
        return "database: a temporary SQLite file per test"
    return f"database: {make_url(TEST_DATABASE_URL).render_as_string(hide_password=True)} ({TEST_DATABASE_URL_ENV})"


ON_SQLITE = TEST_DATABASE_URL is None
# The database's own error text differs: SQLite says "CHECK constraint failed: <name>", PostgreSQL
# 'violates check constraint "<name>"'. Tests match either.
CHECK_VIOLATION = "CHECK constraint failed|violates check constraint"
FOREIGN_KEY_VIOLATION = "FOREIGN KEY constraint failed|violates foreign key constraint"
sqlite_only = pytest.mark.skipif(not ON_SQLITE, reason=f"about SQLite itself; {TEST_DATABASE_URL_ENV} is set")


@pytest.fixture
def database_path(tmp_path: Path) -> Path:
    """The test's temporary SQLite file, for tests that open it directly with sqlite3."""
    if not ON_SQLITE:
        pytest.skip(f"opens the SQLite file directly; {TEST_DATABASE_URL_ENV} is set")
    return tmp_path / "test.db"


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    if ON_SQLITE:
        return Settings(database_url=sqlite_url(tmp_path / "test.db"), cors_origins=[ALLOWED_ORIGIN])
    # Start every test from an empty database, as a new SQLite file would.
    engine = make_engine(TEST_DATABASE_URL)
    Base.metadata.drop_all(engine)
    engine.dispose()
    return Settings(database_url=TEST_DATABASE_URL, cors_origins=[ALLOWED_ORIGIN])


class Clock:
    """A controllable clock for tests. `now` stays fixed until `advance` moves it forward."""

    def __init__(self, start: datetime = CLOCK_START) -> None:
        self.now = start

    def advance(self, **delta: float) -> datetime:
        """Move forward by a `timedelta(**delta)`, for example `advance(days=1, hours=2)`."""
        step = timedelta(**delta)
        if step < timedelta(0):
            raise ValueError("The clock only moves forward")
        self.now += step
        return self.now

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def clock() -> Clock:
    """Starts at 2026-01-10T12:00:00Z. The `client` fixture's app reads its time from here."""
    return Clock()


@pytest.fixture
def client(settings: Settings, clock: Clock):
    app = create_app(settings)
    # Every endpoint reads "now" through get_now, so no API test sees the real clock.
    app.dependency_overrides[get_now] = clock
    # The context manager runs the app's startup, so the temporary database is created.
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def make_entry(client: TestClient):
    """Create an entry through POST /api/entries and return the response JSON."""

    def _make_entry(**fields) -> dict:
        response = client.post("/api/entries", json=fields)
        assert response.status_code == 201, response.text
        return response.json()

    return _make_entry


@pytest.fixture
def session_factory(settings: Settings):
    """Sessions on the test's temporary database, with the tables created as on app startup."""
    engine = make_engine(settings.database_url)
    init_db(engine)
    yield make_session_factory(engine)
    engine.dispose()


@pytest.fixture
def db(session_factory: sessionmaker[Session]):
    """A session on the test's temporary database. Open another from `session_factory` to read back."""
    with session_factory() as session:
        yield session
