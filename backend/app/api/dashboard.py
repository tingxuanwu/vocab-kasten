"""Dashboard statistics, derived on every request (openapi.yaml `Dashboard` tag, spec §6.7)."""

from functools import cache
from typing import Annotated
from zoneinfo import ZoneInfo, available_timezones

from fastapi import APIRouter, Query
from pydantic import AfterValidator
from sqlalchemy import func, select

from app.api.entries import DbSession, Now
from app.models import ReviewEvent as EventModel
from app.models import VocabularyEntry as EntryModel
from app.schemas.dashboard import DailyActivity, DashboardStats
from app.services.dashboard import QUERY_LOOKBACK, weekly_stats

router = APIRouter(tags=["Dashboard"])


@cache
def _time_zone_names() -> frozenset[str]:
    # From the tzdata package when the system has no time zone data. Exact matching, so
    # wrong case (`europe/berlin`) is rejected even on case-insensitive file systems, and
    # paths or offsets never reach ZoneInfo.
    return frozenset(available_timezones())


def _check_time_zone(name: str) -> str:
    if name not in _time_zone_names():
        raise ValueError("Unknown IANA time zone")
    return name


TimeZoneName = Annotated[str, AfterValidator(_check_time_zone)]


@router.get(
    "/dashboard",
    response_model=DashboardStats,
    operation_id="getDashboardStats",
    summary="Get dashboard statistics",
    responses={
        422: {
            "description": "The time zone is not a known IANA time zone",
            "content": {
                "application/json": {
                    "schema": {"$ref": "#/components/schemas/HTTPValidationError"}
                }
            },
        }
    },
)
def get_dashboard_stats(
    db: DbSession,
    now: Now,
    timezone: Annotated[TimeZoneName, Query()] = "UTC",
) -> DashboardStats:
    zone = ZoneInfo(timezone)
    total = db.scalar(select(func.count()).select_from(EntryModel))
    # SQL narrows the events with a generous lower bound; the service decides by local date.
    events = db.execute(
        select(EventModel.vocabulary_entry_id, EventModel.reviewed_at).where(
            EventModel.reviewed_at >= now - QUERY_LOOKBACK
        )
    ).all()
    stats = weekly_stats(((row[0], row[1]) for row in events), now, zone)
    return DashboardStats(
        total_entries=total,
        reviewed_this_week=stats.reviewed_this_week,
        weekly_activity=[
            DailyActivity(date=day, count=count) for day, count in stats.weekly_activity
        ],
    )
