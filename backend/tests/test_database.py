import subprocess
import sys
import traceback
from importlib.util import find_spec

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import URL, text

from app.config import (
    BACKEND_DIR,
    DATABASE_URL_ENV,
    DEFAULT_DATABASE_PATH,
    DEFAULT_DATABASE_URL,
    OLD_DATABASE_PATH_ENV,
    ConfigurationError,
    Settings,
)
from app.database import make_engine
from app.main import create_app
from tests.conftest import ON_SQLITE, TEST_DATABASE_URL_ENV, fingerprint, sqlite_only, sqlite_url

PASSWORD = "s3cret"
# PyMySQL, a MySQL driver: a real SQLAlchemy driver this project never installs.
MISSING_DRIVER_URL = f"mysql+pymysql://vocab:{PASSWORD}@localhost/vocab"


@pytest.fixture
def clean_env(monkeypatch):
    """No database variable set, so each test sets exactly the one it is about."""
    monkeypatch.delenv(DATABASE_URL_ENV, raising=False)
    monkeypatch.delenv(OLD_DATABASE_PATH_ENV, raising=False)
    return monkeypatch


@pytest.fixture
def pymysql_is_not_installed():
    if find_spec("pymysql") is not None:
        pytest.fail("These tests rely on pymysql not being installed; uninstall it or pick another driver")


def startup_error(monkeypatch, value: str) -> ConfigurationError:
    monkeypatch.setenv(DATABASE_URL_ENV, value)
    with pytest.raises(ConfigurationError) as caught:
        create_app()
    return caught.value


def full_traceback(error: BaseException) -> str:
    return "".join(traceback.format_exception(error))


# SQLite setup


@sqlite_only
def test_foreign_keys_are_on_for_every_new_connection(client):
    engine = client.app.state.engine

    with engine.connect() as first, engine.connect() as second:
        assert first is not second
        assert first.connection.dbapi_connection is not second.connection.dbapi_connection
        assert first.execute(text("PRAGMA foreign_keys")).scalar() == 1
        assert second.execute(text("PRAGMA foreign_keys")).scalar() == 1


def test_startup_creates_the_database_file_and_missing_parent_folders(tmp_path):
    database_path = tmp_path / "missing" / "nested" / "vocab.db"

    with TestClient(create_app(Settings(database_url=sqlite_url(database_path)))):
        pass

    assert database_path.is_file()


def test_starting_twice_against_the_same_file_succeeds(tmp_path):
    settings = Settings(database_url=sqlite_url(tmp_path / "vocab.db"))

    for _ in range(2):
        with TestClient(create_app(settings)) as client:
            assert client.get("/openapi.json").status_code == 200


def test_making_an_engine_does_not_create_the_file_or_connect(tmp_path):
    database_path = tmp_path / "missing" / "vocab.db"

    make_engine(sqlite_url(database_path)).dispose()

    assert not database_path.parent.exists()


# Lost connections


@pytest.mark.skipif(
    ON_SQLITE, reason=f"needs a database server that can close a connection; set {TEST_DATABASE_URL_ENV}"
)
def test_a_request_after_the_server_closed_the_pooled_connection_succeeds(client, settings):
    # A first request leaves an open connection in the app's pool.
    assert client.get("/api/entries").status_code == 200

    # The server closes it, as a PostgreSQL restart would. The timeout makes it wait until it's gone.
    killer = make_engine(settings.database_url)
    with killer.connect() as connection:
        closed = connection.execute(
            text(
                "select pg_terminate_backend(pid, 5000) from pg_stat_activity "
                "where datname = current_database() and pid <> pg_backend_pid()"
            )
        ).scalars().all()
    killer.dispose()
    assert closed and all(closed)

    assert client.get("/api/entries").status_code == 200


# Choosing the database


def test_database_url_defaults_to_the_backend_data_folder(clean_env):
    assert Settings.from_env().database_url == DEFAULT_DATABASE_URL
    assert DEFAULT_DATABASE_URL.database == str(BACKEND_DIR / "data" / "vocabkasten.db")
    assert DEFAULT_DATABASE_URL.database == str(DEFAULT_DATABASE_PATH)


def test_database_url_comes_from_environment_and_default_file_is_not_created(clean_env, tmp_path):
    custom = tmp_path / "other.db"
    clean_env.setenv(DATABASE_URL_ENV, f"sqlite:///{custom}")
    assert f"sqlite:///{custom}".startswith("sqlite:////")
    # Compare the whole file, so the test also catches writes when the default database already exists.
    default_before = fingerprint(DEFAULT_DATABASE_PATH)

    with TestClient(create_app()) as client:
        assert client.app.state.engine.url.database == str(custom)

    assert custom.is_file()
    assert fingerprint(DEFAULT_DATABASE_PATH) == default_before


def test_relative_sqlite_path_is_resolved_against_backend_folder(clean_env, tmp_path):
    clean_env.chdir(tmp_path)
    clean_env.setenv(DATABASE_URL_ENV, "sqlite:///data/other.db")

    url = Settings.from_env().database_url

    assert url.database == str(BACKEND_DIR / "data" / "other.db")


def test_relative_sqlite_path_passed_to_settings_is_resolved_against_backend_folder(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    url = Settings(database_url="sqlite:///data/other.db").database_url

    assert url.database == str(BACKEND_DIR / "data" / "other.db")


def test_query_parameters_are_kept_and_passed_to_sqlalchemy(clean_env, tmp_path):
    clean_env.setenv(DATABASE_URL_ENV, f"sqlite:///{tmp_path / 'vocab.db'}?timeout=30")

    with TestClient(create_app()) as client:
        settings_url = client.app.state.settings.database_url
        engine_url = client.app.state.engine.url

    assert settings_url.query == {"timeout": "30"}
    assert engine_url.query == {"timeout": "30"}
    assert (tmp_path / "vocab.db").is_file()


def test_relative_path_with_query_parameters_keeps_them(clean_env, tmp_path):
    clean_env.chdir(tmp_path)
    clean_env.setenv(DATABASE_URL_ENV, "sqlite:///data/other.db?timeout=30")

    url = Settings.from_env().database_url

    assert url.database == str(BACKEND_DIR / "data" / "other.db")
    assert url.query == {"timeout": "30"}


def test_spaces_around_the_database_url_are_ignored(clean_env, tmp_path):
    database_path = tmp_path / "vocab.db"
    clean_env.setenv(DATABASE_URL_ENV, f"  sqlite:///{database_path} \t")

    with TestClient(create_app()):
        pass

    assert Settings.from_env().database_url.database == str(database_path)
    assert database_path.is_file()


# Invalid configuration


def test_unparseable_database_url_fails_with_an_example(clean_env):
    error = startup_error(clean_env, "not a url")

    assert DATABASE_URL_ENV in str(error)
    assert "isn't a valid database URL" in str(error)
    assert "sqlite:///data/vocabkasten.db" in str(error)


def test_odd_database_url_does_not_echo_a_password(clean_env):
    # SQLAlchemy reads this one as a URL without host; either way the password stays hidden.
    error = startup_error(clean_env, f"mysql+pymysql://vocab:{PASSWORD}@")

    assert DATABASE_URL_ENV in str(error)
    assert PASSWORD not in str(error)
    assert PASSWORD not in repr(error)
    assert PASSWORD not in full_traceback(error)


def test_value_that_is_not_a_url_with_a_password_like_part_does_not_echo_it(clean_env):
    error = startup_error(clean_env, f"vocab:{PASSWORD}@ not a url")

    assert "isn't a valid database URL" in str(error)
    assert PASSWORD not in str(error)
    assert PASSWORD not in full_traceback(error)


def test_unknown_dialect_fails_and_names_it(clean_env):
    error = startup_error(clean_env, "nosuchdb://localhost/vocab")

    assert DATABASE_URL_ENV in str(error)
    assert "unknown database dialect 'nosuchdb'" in str(error)


def test_missing_driver_fails_and_names_it(clean_env, pymysql_is_not_installed):
    error = startup_error(clean_env, MISSING_DRIVER_URL)

    assert DATABASE_URL_ENV in str(error)
    assert "'pymysql'" in str(error)
    assert "Supported: SQLite (sqlite:///data/vocabkasten.db) and PostgreSQL (postgresql+psycopg://" in str(error)


def test_missing_driver_error_hides_the_password(clean_env, pymysql_is_not_installed):
    error = startup_error(clean_env, MISSING_DRIVER_URL)

    assert "vocab:***@localhost" in str(error)
    assert PASSWORD not in str(error)
    assert PASSWORD not in repr(error)
    assert PASSWORD not in full_traceback(error)


def test_missing_driver_stops_uvicorn_before_serving_without_printing_the_password(
    tmp_path, pymysql_is_not_installed
):
    # Port 0: if the app ever started, it would bind a free port instead of a real one.
    env = {DATABASE_URL_ENV: MISSING_DRIVER_URL, "PATH": ""}
    result = subprocess.run(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", "0"],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    output = result.stdout + result.stderr

    assert result.returncode != 0
    assert "ConfigurationError" in output
    assert "pymysql" in output
    assert "Application startup complete" not in output
    assert PASSWORD not in output


def test_postgres_url_is_accepted_without_connecting(clean_env):
    # The driver (psycopg) is installed, so the URL passes the startup checks. Nothing connects
    # until the app starts, so no server is needed here.
    clean_env.setenv(DATABASE_URL_ENV, f"postgresql+psycopg://vocab:{PASSWORD}@db.invalid:5432/vocab")

    url = Settings.from_env().database_url

    assert (url.get_backend_name(), url.get_driver_name(), url.host) == ("postgresql", "psycopg", "db.invalid")


def test_unreachable_postgres_fails_at_startup_without_printing_the_password(tmp_path):
    # Port 1 on this machine: nothing listens there, so the connection is refused at once.
    env = {DATABASE_URL_ENV: f"postgresql+psycopg://vocab:{PASSWORD}@127.0.0.1:1/vocab", "PATH": ""}
    result = subprocess.run(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", "0"],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    output = result.stdout + result.stderr

    assert result.returncode != 0
    assert "OperationalError" in output
    assert "Application startup complete" not in output
    assert PASSWORD not in output


@pytest.mark.parametrize("value", ["", "   ", "\t\n"])
def test_empty_database_url_fails_instead_of_using_the_default(clean_env, value):
    error = startup_error(clean_env, value)

    assert DATABASE_URL_ENV in str(error)
    assert "empty" in str(error)


@pytest.mark.parametrize(
    "value", ["sqlite://", "sqlite:///:memory:", "sqlite:///file:vocab?mode=memory&uri=true"]
)
def test_in_memory_sqlite_fails_because_the_app_needs_a_file(clean_env, value):
    error = startup_error(clean_env, value)

    assert DATABASE_URL_ENV in str(error)
    assert "in-memory" in str(error)
    assert "needs a database file" in str(error)


@pytest.mark.parametrize("value", ["sqlite://", "sqlite:///:memory:"])
def test_in_memory_sqlite_is_rejected_when_passed_to_settings_too(value):
    with pytest.raises(ConfigurationError, match="needs a database file"):
        Settings(database_url=value)


@pytest.mark.parametrize("new_url", [None, "sqlite:///data/other.db"])
def test_old_database_path_variable_is_rejected_with_the_equivalent_url(clean_env, tmp_path, new_url):
    old_path = tmp_path / "old.db"
    clean_env.setenv(OLD_DATABASE_PATH_ENV, str(old_path))
    if new_url is not None:
        clean_env.setenv(DATABASE_URL_ENV, new_url)

    with pytest.raises(ConfigurationError) as caught:
        create_app()

    message = str(caught.value)
    assert f"{OLD_DATABASE_PATH_ENV} was replaced by {DATABASE_URL_ENV}" in message
    assert f"sqlite:///{old_path}" in message
    assert not old_path.exists()


# Credentials in the settings


def test_settings_repr_and_str_hide_the_password(tmp_path):
    # SQLite ignores credentials, which lets the test use a URL with a password without a driver.
    url = URL.create("sqlite", username="vocab", password=PASSWORD, database=str(tmp_path / "x.db"))
    settings = Settings(database_url=url)

    assert settings.database_url.password == PASSWORD
    assert PASSWORD not in repr(settings)
    assert PASSWORD not in str(settings)
