"""SQLAlchemy engine, sessions and the `get_db` dependency."""

from collections.abc import Iterator
from pathlib import Path

from fastapi import Request
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    """Base class for ORM models (added in #3)."""


def make_engine(database_path: Path) -> Engine:
    engine = create_engine(f"sqlite:///{database_path}")

    @event.listens_for(engine, "connect")
    def _enable_foreign_keys(dbapi_connection, _record) -> None:
        # SQLite turns foreign keys off for every new connection; cascade deletes depend on them.
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine


def init_db(engine: Engine, database_path: Path) -> None:
    """Create the database file and any missing tables. Safe to run on every start (decision D2)."""
    database_path.parent.mkdir(parents=True, exist_ok=True)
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
