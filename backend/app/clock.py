"""The app's clock. The only place that reads the real current time.

Endpoints get "now" through the `get_now` dependency, so tests can replace it
(`app.dependency_overrides[get_now]`) and control time without patching `datetime`.
"""

from datetime import UTC, datetime


def get_now() -> datetime:
    """The current time as a timezone-aware UTC datetime."""
    return datetime.now(UTC)
