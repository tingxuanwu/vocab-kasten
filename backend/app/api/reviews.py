"""Reviews: submit a review, the review queue and review events (openapi.yaml `Reviews` tag)."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from app.api.entries import DbSession, Now, _get_or_404, _parse_id, _to_response
from app.models import ReviewEvent as EventModel
from app.models import VocabularyEntry as EntryModel
from app.schemas.entry import VocabularyEntry
from app.schemas.review import ReviewEvent, ReviewInput
from app.services.scheduling import IncompleteEntryError, Schedule, is_due, schedule_after_review

router = APIRouter(tags=["Reviews"])

INCOMPLETE = "Incomplete entries cannot be reviewed"


@router.post(
    "/entries/{id}/reviews",
    response_model=VocabularyEntry,
    operation_id="submitReview",
    summary="Submit a review outcome",
    responses={
        404: {"description": "No entry has this ID"},
        409: {"description": "The entry is incomplete (no meaning), so it cannot be reviewed"},
    },
)
def submit_review(id: str, body: ReviewInput, db: DbSession, now: Now) -> VocabularyEntry:
    entry = _get_or_404(db, id)
    # Computed before anything on the entry changes: if the service raises, nothing is
    # modified or committed. Any ValueError other than IncompleteEntryError fails the request.
    try:
        outcome = schedule_after_review(
            entry.meaning,
            Schedule(entry.interval_days, entry.consecutive_remembered, entry.next_review_at),
            body.result.value,
            now,
        )
    except IncompleteEntryError:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=INCOMPLETE) from None
    # Only the schedule changes. updated_at records the learner's last edit, not reviews.
    entry.interval_days = outcome.schedule.interval_days
    entry.consecutive_remembered = outcome.schedule.consecutive_remembered
    entry.next_review_at = outcome.schedule.next_review_at
    db.add(
        EventModel(
            vocabulary_entry_id=entry.id,
            reviewed_at=now,
            result=body.result.value,
            previous_interval_days=outcome.previous_interval_days,
            next_interval_days=outcome.next_interval_days,
        )
    )
    # One commit for the new schedule and the event: if either fails, neither is saved.
    db.commit()
    return _to_response(entry)


@router.get(
    "/review-queue",
    response_model=list[VocabularyEntry],
    operation_id="getReviewQueue",
    summary="Get entries due for review",
)
def get_review_queue(db: DbSession, now: Now) -> list[VocabularyEntry]:
    # SQL narrows the candidates by date; is_due decides, so completeness uses the
    # scheduling service's blank check. Equal dates are ordered by ID for a stable order.
    candidates = db.scalars(
        select(EntryModel)
        .where(EntryModel.next_review_at.is_not(None), EntryModel.next_review_at <= now)
        .order_by(EntryModel.next_review_at, EntryModel.id)
    ).all()
    return [
        _to_response(entry)
        for entry in candidates
        if is_due(entry.meaning, entry.next_review_at, now)
    ]


@router.get(
    "/review-events",
    response_model=list[ReviewEvent],
    operation_id="listReviewEvents",
    summary="List review events",
)
def list_review_events(
    db: DbSession,
    # Optional with no empty-string default, so a present but blank value can be rejected
    # (fail closed, 422) instead of being read as "no filter".
    entry_id: Annotated[str | None, Query(min_length=1, pattern=r"\S")] = None,
) -> list[ReviewEvent]:
    # Omitted means every event. An ID no entry can have means no events, never a 422.
    query = select(EventModel).order_by(EventModel.reviewed_at, EventModel.id)
    if entry_id is not None:
        key = _parse_id(entry_id)
        if key is None:
            return []
        query = query.where(EventModel.vocabulary_entry_id == key)
    return [ReviewEvent.model_validate(event) for event in db.scalars(query).all()]
