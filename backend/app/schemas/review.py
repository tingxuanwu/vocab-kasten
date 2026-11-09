"""Review request and response schemas."""

from enum import StrEnum

from pydantic import AwareDatetime, BaseModel, ConfigDict

from app.schemas.types import Id, PositiveDays


class ReviewResult(StrEnum):
    again = "again"
    remembered = "remembered"


class ReviewInput(BaseModel):
    result: ReviewResult


class ReviewEvent(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: Id
    vocabulary_entry_id: Id
    reviewed_at: AwareDatetime
    result: ReviewResult
    previous_interval_days: PositiveDays | None
    next_interval_days: PositiveDays
