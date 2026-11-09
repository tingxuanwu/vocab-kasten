"""API routes, served under /api. One router module per resource (#5 to #8)."""

from fastapi import APIRouter

from app.api import entries, reviews

api_router = APIRouter()
api_router.include_router(entries.router)
api_router.include_router(reviews.router)
