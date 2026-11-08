import hashlib
import os
import tempfile
from pathlib import Path

# Safety net, set before anything imports app.main: the module-level `app` must never
# point at the development database while tests run. The replaced variable is removed, since
# startup rejects it, so a developer who still has it set can run the tests.
os.environ["VOCABKASTEN_DATABASE_URL"] = f"sqlite:///{Path(tempfile.mkdtemp()) / 'import-guard.db'}"
os.environ.pop("VOCABKASTEN_DATABASE_PATH", None)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from sqlalchemy.orm import Session, sessionmaker  # noqa: E402

from app.config import DEFAULT_DATABASE_PATH, Settings  # noqa: E402
from app.database import init_db, make_engine, make_session_factory  # noqa: E402
from app.main import create_app  # noqa: E402

ALLOWED_ORIGIN = "http://localhost:8080"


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


@pytest.fixture
def database_path(tmp_path: Path) -> Path:
    """The test's temporary SQLite file, for tests that open it directly with sqlite3."""
    return tmp_path / "test.db"


@pytest.fixture
def settings(database_path: Path) -> Settings:
    return Settings(database_url=sqlite_url(database_path), cors_origins=[ALLOWED_ORIGIN])


@pytest.fixture
def client(settings: Settings):
    # The context manager runs the app's startup, so the temporary database is created.
    with TestClient(create_app(settings)) as test_client:
        yield test_client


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
