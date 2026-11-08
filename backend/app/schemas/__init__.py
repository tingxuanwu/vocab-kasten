"""Pydantic schemas: the only API shapes (spec §9). Class names match the `openapi.yaml` components."""

from app.schemas.dashboard import DailyActivity, DashboardStats
from app.schemas.entry import EntryInput, VocabularyEntry
from app.schemas.review import ReviewEvent, ReviewInput, ReviewResult

__all__ = [
    "DailyActivity",
    "DashboardStats",
    "EntryInput",
    "ReviewEvent",
    "ReviewInput",
    "ReviewResult",
    "VocabularyEntry",
]
