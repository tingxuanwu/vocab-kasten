"""A German word or phrase the learner collects (spec §8.1)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.types import ID_TYPE, UTCDateTime

if TYPE_CHECKING:
    from app.models.review_event import ReviewEvent


class VocabularyEntry(Base):
    __tablename__ = "vocabulary_entries"
    __table_args__ = (
        # The database itself rejects impossible schedules, also for raw SQL (#21). Which
        # intervals are allowed (1, 3, 7, 14, 30) is a scheduling rule, kept in app/services.
        CheckConstraint(
            "interval_days IS NULL OR interval_days >= 1",
            name="ck_vocabulary_entries_interval_days_positive",
        ),
        CheckConstraint(
            "consecutive_remembered >= 0",
            name="ck_vocabulary_entries_consecutive_remembered_non_negative",
        ),
        # AUTOINCREMENT, so the ID of a deleted entry is never handed out again.
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True)
    # Length limits are enforced once, in app/schemas (EntryInput); the columns stay plain Text.
    term: Mapped[str] = mapped_column(Text, nullable=False)
    meaning: Mapped[str | None] = mapped_column(Text)
    explanation: Mapped[str | None] = mapped_column(Text)
    example_sentence: Mapped[str | None] = mapped_column(Text)
    example_translation: Mapped[str | None] = mapped_column(Text)
    # No defaults: the caller sets the timestamps, so tests can control "now".
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    # Scheduling values are only stored here; the rules for them live in #4.
    next_review_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    interval_days: Mapped[int | None] = mapped_column(Integer)
    consecutive_remembered: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )

    # Deleting an entry deletes its review events (spec §6.3). The database does it through
    # ON DELETE CASCADE; passive_deletes lets it, instead of loading the events first. Events
    # already in the session are deleted by the ORM cascade, never set to a null entry ID.
    review_events: Mapped[list[ReviewEvent]] = relationship(
        back_populates="vocabulary_entry",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ReviewEvent.reviewed_at",
    )
