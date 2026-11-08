"""Vocabulary entries: create, get, list and search (openapi.yaml `/entries`)."""

import re
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clock import get_now
from app.database import get_db
from app.models import VocabularyEntry as EntryModel
from app.schemas.entry import EntryInput, VocabularyEntry
from app.services.scheduling import schedule_for_new_entry

router = APIRouter(prefix="/entries", tags=["Entries"])

DbSession = Annotated[Session, Depends(get_db)]
Now = Annotated[datetime, Depends(get_now)]

# Canonical decimal form of a stored ID: ASCII digits only (`[0-9]`, not `\d`, which also
# matches other scripts' digits), no sign, no leading zero, no spaces.
_CANONICAL_ID = re.compile(r"[1-9][0-9]*")
_MAX_ID = 2**63 - 1  # largest 64-bit signed integer

NOT_FOUND = "Entry not found"


def _to_response(entry: EntryModel) -> VocabularyEntry:
    return VocabularyEntry.model_validate(entry)


def _parse_id(entry_id: str) -> int | None:
    """The integer key for a canonical ID, or None if no entry can have this ID."""
    if not _CANONICAL_ID.fullmatch(entry_id):
        return None
    value = int(entry_id)
    return value if value <= _MAX_ID else None


def _matches(entry: EntryModel, needle: str) -> bool:
    # Python's str.lower() folds non-ASCII letters (Ä, ẞ), unlike SQLite's LOWER() and LIKE,
    # and a plain substring test treats % and _ literally. lower(), not casefold(), so ß != ss.
    return needle in entry.term.lower() or (
        entry.meaning is not None and needle in entry.meaning.lower()
    )


@router.post(
    "",
    response_model=VocabularyEntry,
    status_code=status.HTTP_201_CREATED,
    operation_id="createEntry",
    summary="Create an entry",
)
def create_entry(body: EntryInput, db: DbSession, now: Now) -> VocabularyEntry:
    schedule = schedule_for_new_entry(body.meaning, now)
    entry = EntryModel(
        term=body.term,
        meaning=body.meaning,
        explanation=body.explanation,
        example_sentence=body.example_sentence,
        example_translation=body.example_translation,
        created_at=now,
        updated_at=now,
        next_review_at=schedule.next_review_at,
        interval_days=schedule.interval_days,
        consecutive_remembered=schedule.consecutive_remembered,
    )
    db.add(entry)
    db.commit()
    return _to_response(entry)


@router.get(
    "",
    response_model=list[VocabularyEntry],
    operation_id="listEntries",
    summary="List or search entries",
)
def list_entries(db: DbSession, search: str | None = None) -> list[VocabularyEntry]:
    entries = db.scalars(
        select(EntryModel).order_by(EntryModel.created_at.desc(), EntryModel.id.desc())
    ).all()
    needle = (search or "").strip().lower()
    if needle:
        entries = [entry for entry in entries if _matches(entry, needle)]
    return [_to_response(entry) for entry in entries]


@router.get(
    "/{id}",
    response_model=VocabularyEntry,
    operation_id="getEntry",
    summary="Get one entry",
    responses={404: {"description": "No entry has this ID"}},
)
def get_entry(id: str, db: DbSession) -> VocabularyEntry:
    key = _parse_id(id)
    entry = db.get(EntryModel, key) if key is not None else None
    if entry is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
    return _to_response(entry)
