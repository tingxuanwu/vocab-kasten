"""Entry request and response schemas."""

from typing import Annotated

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field

from app.schemas.types import Id, NonNegativeInt


def _blank_to_none(value: str | None) -> str | None:
    # openapi.yaml: an empty or whitespace-only optional field is stored as null.
    # Text with content is kept exactly as submitted, surrounding spaces included.
    if value is None or not value.strip():
        return None
    return value


# strict=True: a number such as 123 is rejected rather than turned into "123".
OptionalText = Annotated[str | None, Field(strict=True), AfterValidator(_blank_to_none)]


class EntryInput(BaseModel):
    """The learner-editable fields, used to create and to replace an entry."""

    # Unknown fields are ignored: the edit form sends the whole loaded entry (openapi.yaml).
    model_config = ConfigDict(extra="ignore")

    # `\S` (Unicode-aware, so a non-breaking space is whitespace) rejects blank terms.
    # The term itself is kept as submitted, without trimming.
    term: Annotated[str, Field(strict=True, pattern=r"\S")]
    meaning: OptionalText = None
    explanation: OptionalText = None
    example_sentence: OptionalText = None
    example_translation: OptionalText = None


class VocabularyEntry(BaseModel):
    """An entry as the API returns it. Every field is always present; empty ones are null."""

    model_config = ConfigDict(from_attributes=True)

    id: Id
    term: str
    meaning: str | None
    explanation: str | None
    example_sentence: str | None
    example_translation: str | None
    created_at: AwareDatetime
    updated_at: AwareDatetime
    next_review_at: AwareDatetime | None
    interval_days: int | None
    consecutive_remembered: NonNegativeInt
