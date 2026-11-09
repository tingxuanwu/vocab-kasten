"""Entry request and response schemas."""

from typing import Annotated

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field

from app.schemas.types import Id, NonNegativeInt, PositiveDays
from app.services.scheduling import is_complete


def _blank_to_none(value: str | None) -> str | None:
    # openapi.yaml: an empty or whitespace-only optional field is stored as null.
    # Text with content is kept exactly as submitted, surrounding spaces included. Uses the
    # scheduling service's blank check, so a stored meaning and "complete" can't disagree.
    if not is_complete(value):
        return None
    return value


# Maximum length of each editable field, in Unicode code points (Python `len()`). The single
# source for these limits; openapi.yaml repeats them as `maxLength`.
MAX_LENGTHS = {
    "term": 100,
    "meaning": 250,
    "explanation": 1000,
    "example_sentence": 250,
    "example_translation": 250,
}


def _optional_text(field: str):
    # strict=True: a number such as 123 is rejected rather than turned into "123".
    # max_length is checked on the raw value, before the AfterValidator turns blanks into
    # null, so 251 spaces are rejected rather than stored as null.
    return Annotated[
        str | None,
        Field(strict=True, max_length=MAX_LENGTHS[field]),
        AfterValidator(_blank_to_none),
    ]


class EntryInput(BaseModel):
    """The learner-editable fields, used to create and to replace an entry."""

    # Unknown fields are ignored: the edit form sends the whole loaded entry (openapi.yaml).
    model_config = ConfigDict(extra="ignore")

    # `\S` (Unicode-aware, so a non-breaking space is whitespace) rejects blank terms.
    # The term itself is kept as submitted, without trimming, and its spaces count to the limit.
    term: Annotated[str, Field(strict=True, pattern=r"\S", max_length=MAX_LENGTHS["term"])]
    meaning: _optional_text("meaning") = None
    explanation: _optional_text("explanation") = None
    example_sentence: _optional_text("example_sentence") = None
    example_translation: _optional_text("example_translation") = None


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
    interval_days: PositiveDays | None
    consecutive_remembered: NonNegativeInt
