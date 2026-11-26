"""One submitted review outcome for an entry (spec §8.2)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Enum, ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.types import ID_TYPE, UTCDateTime

if TYPE_CHECKING:
    from app.models.vocabulary_entry import VocabularyEntry

REVIEW_RESULTS = ("again", "remembered")


class ReviewEvent(Base):
    __tablename__ = "review_events"
    __table_args__ = (
        CheckConstraint(
            "previous_interval_days IS NULL OR previous_interval_days >= 1",
            name="ck_review_events_previous_interval_days_positive",
        ),
        CheckConstraint(
            "next_interval_days >= 1",
            name="ck_review_events_next_interval_days_positive",
        ),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True)
    vocabulary_entry_id: Mapped[int] = mapped_column(
        ID_TYPE,
        ForeignKey("vocabulary_entries.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    reviewed_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    # A non-native enum is a VARCHAR with a CHECK constraint, so the database itself
    # rejects any other value, on SQLite and elsewhere.
    result: Mapped[str] = mapped_column(
        Enum(*REVIEW_RESULTS, name="review_result", native_enum=False, create_constraint=True),
        nullable=False,
    )
    previous_interval_days: Mapped[int | None] = mapped_column(Integer)
    next_interval_days: Mapped[int] = mapped_column(Integer, nullable=False)

    vocabulary_entry: Mapped[VocabularyEntry] = relationship(back_populates="review_events")
