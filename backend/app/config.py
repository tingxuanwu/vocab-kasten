"""Settings read from environment variables."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError, NoSuchModuleError

BACKEND_DIR = Path(__file__).resolve().parent.parent

DATABASE_URL_ENV = "VOCABKASTEN_DATABASE_URL"
# Replaced by DATABASE_URL_ENV in #19. Still checked, only to reject it with a clear message.
OLD_DATABASE_PATH_ENV = "VOCABKASTEN_DATABASE_PATH"
CORS_ORIGINS_ENV = "VOCABKASTEN_CORS_ORIGINS"
FRONTEND_DIR_ENV = "VOCABKASTEN_FRONTEND_DIR"

DEFAULT_DATABASE_PATH = BACKEND_DIR / "data" / "vocabkasten.db"
DEFAULT_DATABASE_URL = make_url(f"sqlite:///{DEFAULT_DATABASE_PATH}")
DEFAULT_CORS_ORIGINS = ("http://localhost:8080",)

EXAMPLE_DATABASE_URL = "sqlite:///data/vocabkasten.db"
EXAMPLE_POSTGRES_URL = "postgresql+psycopg://user:password@localhost:5432/vocabkasten"
SUPPORTED_DATABASES = f"SQLite ({EXAMPLE_DATABASE_URL}) and PostgreSQL ({EXAMPLE_POSTGRES_URL})"


class ConfigurationError(Exception):
    """The environment holds a setting the app can't start with. Messages never contain passwords."""


def parse_origins(value: str) -> list[str]:
    """Split a comma-separated origin list, ignoring surrounding spaces and empty items."""
    return [origin.strip() for origin in value.split(",") if origin.strip()]


def _masked(url: URL) -> str:
    return url.render_as_string(hide_password=True)


def _resolve_sqlite_url(url: URL) -> URL:
    """Reject in-memory databases and resolve a relative file path against backend/."""
    database = url.database or ""
    is_uri = url.query.get("uri") in ("true", "1")
    path = database.removeprefix("file:") if is_uri else database
    if not path or path == ":memory:" or (is_uri and url.query.get("mode") == "memory"):
        raise ConfigurationError(
            f"{DATABASE_URL_ENV}={_masked(url)} is an in-memory SQLite database. The app needs a "
            f"database file so that data is kept, for example {EXAMPLE_DATABASE_URL}"
        )
    if Path(path).is_absolute():
        return url
    absolute = str(BACKEND_DIR / path)
    return url.set(database=f"file:{absolute}" if is_uri else absolute)


def resolve_database_url(value: str | URL) -> URL:
    """Parse a database URL and check that SQLAlchemy can load its dialect and driver.

    Doesn't connect to the database. Raises ConfigurationError, without the password, if the
    value can't be used.
    """
    if isinstance(value, str):
        value = value.strip()
        if not value:
            raise ConfigurationError(
                f"{DATABASE_URL_ENV} is set but empty. Unset it to use the default database, "
                f"or set a database URL such as {EXAMPLE_DATABASE_URL}"
            )
        try:
            url = make_url(value)
        except ArgumentError:
            # `from None`: SQLAlchemy's own error would put the raw value, password included, in the traceback.
            raise ConfigurationError(
                f"{DATABASE_URL_ENV} isn't a valid database URL. Example: {EXAMPLE_DATABASE_URL}"
            ) from None
    else:
        url = value

    try:
        dialect = url.get_dialect()
    except NoSuchModuleError:
        raise ConfigurationError(
            f"{DATABASE_URL_ENV}={_masked(url)} names the unknown database dialect "
            f"'{url.get_backend_name()}'. Supported: {SUPPORTED_DATABASES}"
        ) from None
    try:
        dialect.import_dbapi()
    except ImportError as error:
        driver = error.name or url.get_driver_name()
        raise ConfigurationError(
            f"{DATABASE_URL_ENV}={_masked(url)} needs the database driver '{driver}', which isn't "
            f"installed. Supported: {SUPPORTED_DATABASES}"
        ) from None

    if dialect.name == "sqlite":
        return _resolve_sqlite_url(url)
    return url


def resolve_frontend_dir(value: str | Path) -> Path:
    """Check a built frontend folder (it must hold index.html) and make a relative path absolute.

    A relative path is resolved against backend/, like a relative SQLite path.
    """
    if isinstance(value, str):
        value = value.strip()
        if not value:
            raise ConfigurationError(
                f"{FRONTEND_DIR_ENV} is set but empty. Unset it to serve only the API, or set it to "
                f"the built frontend, for example ../frontend/dist"
            )
    path = Path(value)
    if not path.is_absolute():
        path = BACKEND_DIR / path
    path = path.resolve()
    if not (path / "index.html").is_file():
        raise ConfigurationError(
            f"{FRONTEND_DIR_ENV}={path} has no index.html. Build the frontend first "
            f"(npm run build in frontend/), or unset {FRONTEND_DIR_ENV} to serve only the API"
        )
    return path


@dataclass(frozen=True)
class Settings:
    # A str is accepted too and resolved like the environment variable. repr() and str() of a URL
    # hide its password, so logging the settings can't leak it.
    database_url: URL = DEFAULT_DATABASE_URL
    cors_origins: list[str] = field(default_factory=lambda: list(DEFAULT_CORS_ORIGINS))
    # The built frontend (frontend/dist/) to serve next to the API, or None to serve only the API.
    # Development leaves it unset, because Vite serves the frontend there.
    frontend_dir: Path | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "database_url", resolve_database_url(self.database_url))
        if self.frontend_dir is not None:
            object.__setattr__(self, "frontend_dir", resolve_frontend_dir(self.frontend_dir))

    @classmethod
    def from_env(cls) -> "Settings":
        old_path = os.environ.get(OLD_DATABASE_PATH_ENV)
        if old_path is not None:
            raise ConfigurationError(
                f"{OLD_DATABASE_PATH_ENV} was replaced by {DATABASE_URL_ENV}. Unset it and set "
                f"{DATABASE_URL_ENV}=sqlite:///{old_path.strip()} instead"
            )
        url = os.environ.get(DATABASE_URL_ENV)
        origins = os.environ.get(CORS_ORIGINS_ENV)
        frontend_dir = os.environ.get(FRONTEND_DIR_ENV)
        return cls(
            database_url=url if url is not None else DEFAULT_DATABASE_URL,
            cors_origins=parse_origins(origins) if origins is not None else list(DEFAULT_CORS_ORIGINS),
            frontend_dir=frontend_dir,
        )
