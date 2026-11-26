"""Column types shared by the models."""

from datetime import UTC, datetime

from sqlalchemy import BigInteger, DateTime, Integer
from sqlalchemy.engine import Dialect
from sqlalchemy.types import TypeDecorator


# Primary and foreign keys. 64-bit everywhere, because the API accepts IDs up to 2**63 - 1
# (api/entries.py). SQLite's INTEGER is already 64-bit, and must stay exactly INTEGER for
# AUTOINCREMENT; PostgreSQL's INTEGER is 32-bit, so it gets BIGINT.
ID_TYPE = Integer().with_variant(BigInteger(), "postgresql")


class UTCDateTime(TypeDecorator[datetime]):
    """A timestamp stored as UTC and read back as a timezone-aware UTC `datetime` (spec §8.4).

    SQLite drops timezone information, so values are converted to UTC and stored without an
    offset (TIMESTAMP WITHOUT TIME ZONE on PostgreSQL, the same on both), then marked as UTC again
    when read. A value without timezone information is
    rejected rather than guessed.
    """

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if not isinstance(value, datetime):
            raise TypeError(f"Expected a datetime, got {type(value).__name__}")
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(f"Timestamp {value.isoformat()} has no timezone; pass an aware datetime")
        return value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=UTC)
