"""The app's clock. The only place that reads the real current time.

Endpoints get "now" through the `get_now` dependency, so tests can replace it
(`app.dependency_overrides[get_now]`) and control time without patching `datetime`.

Test-only: when `VOCABKASTEN_CLOCK_OFFSET_FILE` is set, `get_now()` adds the whole number of
seconds stored in that file to the real time. The file is read again on every call, so the
end-to-end tests (`e2e/`) can move a running backend's time forward by rewriting it. Only the
E2E setup sets the variable.
"""

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.config import ConfigurationError

CLOCK_OFFSET_FILE_ENV = "VOCABKASTEN_CLOCK_OFFSET_FILE"


def read_offset(path: Path) -> timedelta:
    """The offset stored in `path`. A missing or empty file means no offset."""
    try:
        text = path.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return timedelta(0)
    if not text:
        return timedelta(0)
    # isdigit() rejects signs, decimals and exponents, so only a whole number >= 0 passes.
    if not text.isascii() or not text.isdigit():
        raise ConfigurationError(
            f"{CLOCK_OFFSET_FILE_ENV}={path} must hold a whole number of seconds (0 or more), "
            f"not {text[:40]!r}"
        )
    return timedelta(seconds=int(text))


def get_now() -> datetime:
    """The current time as a timezone-aware UTC datetime."""
    now = datetime.now(UTC)
    offset_file = os.environ.get(CLOCK_OFFSET_FILE_ENV)
    if not offset_file:  # unset, or set to an empty value
        return now
    return now + read_offset(Path(offset_file))
