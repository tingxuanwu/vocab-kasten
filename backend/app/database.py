"""SQLAlchemy engine, sessions and the `get_db` dependency."""

from collections.abc import Iterator
from pathlib import Path

from fastapi import Request
from sqlalchemy import URL, Engine, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    """Base class for ORM models (added in #3)."""


def make_engine(database_url: URL | str) -> Engine:
    """An engine for any dialect SQLAlchemy can load. Doesn't connect yet."""
    # pool_pre_ping: test each pooled connection before use, so one closed by a database restart is replaced, not a 500.
    engine = create_engine(database_url, pool_pre_ping=True)
    if engine.dialect.name == "sqlite":
        _enable_sqlite_foreign_keys(engine)
    return engine


def _enable_sqlite_foreign_keys(engine: Engine) -> None:
    @event.listens_for(engine, "connect")
    def _enable_foreign_keys(dbapi_connection, _record) -> None:
        # SQLite turns foreign keys off for every new connection; cascade deletes depend on them.
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def _sqlite_file_path(url: URL) -> Path | None:
    """The file of a SQLite URL, or None for an in-memory database."""
    database = url.database or ""
    if url.query.get("uri") in ("true", "1"):
        if url.query.get("mode") == "memory":
            return None
        database = database.removeprefix("file:")
    if not database or database == ":memory:":
        return None
    return Path(database)


def init_db(engine: Engine) -> None:
    """Create the database (for SQLite, the file and its folder) and any missing tables.

    Safe to run on every start (decision D2). This is the app's first connection to the database.
    """
    if engine.dialect.name == "sqlite":
        path = _sqlite_file_path(engine.url)
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(engine)


def get_db(request: Request) -> Iterator[Session]:
    """One session per request, from the app's own engine. Tests can override this dependency."""
    session: Session = request.app.state.session_factory()
    try:
        yield session
    finally:
        session.close()


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
