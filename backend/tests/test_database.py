from fastapi.testclient import TestClient
from sqlalchemy import text

from app.config import BACKEND_DIR, DATABASE_PATH_ENV, DEFAULT_DATABASE_PATH, Settings
from app.main import create_app
from tests.conftest import fingerprint


def test_foreign_keys_are_on_for_every_new_connection(client):
    engine = client.app.state.engine

    with engine.connect() as first, engine.connect() as second:
        assert first is not second
        assert first.connection.dbapi_connection is not second.connection.dbapi_connection
        assert first.execute(text("PRAGMA foreign_keys")).scalar() == 1
        assert second.execute(text("PRAGMA foreign_keys")).scalar() == 1


def test_startup_creates_the_database_file_and_missing_parent_folders(tmp_path):
    database_path = tmp_path / "missing" / "nested" / "vocab.db"

    with TestClient(create_app(Settings(database_path=database_path))):
        pass

    assert database_path.is_file()


def test_starting_twice_against_the_same_file_succeeds(tmp_path):
    settings = Settings(database_path=tmp_path / "vocab.db")

    for _ in range(2):
        with TestClient(create_app(settings)) as client:
            assert client.get("/openapi.json").status_code == 200


def test_database_path_defaults_to_backend_data_folder(monkeypatch):
    monkeypatch.delenv(DATABASE_PATH_ENV, raising=False)

    assert Settings.from_env().database_path == BACKEND_DIR / "data" / "vocabkasten.db"
    assert Settings.from_env().database_path == DEFAULT_DATABASE_PATH


def test_database_path_comes_from_environment_and_default_file_is_not_created(monkeypatch, tmp_path):
    custom = tmp_path / "custom.db"
    monkeypatch.setenv(DATABASE_PATH_ENV, str(custom))
    # Compare the whole file, so the test also catches writes when the default database already exists.
    default_before = fingerprint(DEFAULT_DATABASE_PATH)

    with TestClient(create_app()):
        pass

    assert custom.is_file()
    assert fingerprint(DEFAULT_DATABASE_PATH) == default_before


def test_relative_database_path_is_resolved_against_backend_folder(monkeypatch):
    monkeypatch.setenv(DATABASE_PATH_ENV, "data/other.db")

    assert Settings.from_env().database_path == BACKEND_DIR / "data" / "other.db"
