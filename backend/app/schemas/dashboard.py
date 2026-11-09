"""Dashboard response schemas. The values are derived in #8; these classes only carry them."""

import datetime as dt
from typing import Annotated

from pydantic import BaseModel, Field

from app.schemas.types import NonNegativeInt


class DailyActivity(BaseModel):
    date: dt.date
    count: NonNegativeInt


class DashboardStats(BaseModel):
    total_entries: NonNegativeInt
    reviewed_this_week: NonNegativeInt
    # Exactly seven days, Monday to Sunday (openapi.yaml).
    weekly_activity: Annotated[list[DailyActivity], Field(min_length=7, max_length=7)]
