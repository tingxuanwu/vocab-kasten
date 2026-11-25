# Issue #43 (T14): the test-only clock offset that the end-to-end tests use to move time.
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from app import clock as clock_module
from app.clock import CLOCK_OFFSET_FILE_ENV, get_now
from app.config import ConfigurationError

REAL_NOW = datetime(2026, 3, 1, 9, 30, 0, tzinfo=UTC)


class FrozenDatetime(datetime):
    """`datetime` with `now` fixed at REAL_NOW, so offsets can be compared exactly."""

    @classmethod
    def now(cls, tz=None):
        return REAL_NOW.astimezone(tz) if tz else REAL_NOW.replace(tzinfo=None)


@pytest.fixture
def frozen_real_time(monkeypatch: pytest.MonkeyPatch) -> datetime:
    monkeypatch.setattr(clock_module, "datetime", FrozenDatetime)
    return REAL_NOW


@pytest.fixture
def offset_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The offset file path, with the variable pointing to it. The file isn't created."""
    path = tmp_path / "clock-offset"
    monkeypatch.setenv(CLOCK_OFFSET_FILE_ENV, str(path))
    return path


def test_without_the_variable_returns_the_real_utc_time(monkeypatch: pytest.MonkeyPatch, frozen_real_time):
    monkeypatch.delenv(CLOCK_OFFSET_FILE_ENV, raising=False)

    now = get_now()

    assert now == frozen_real_time
    assert now.tzinfo == UTC


def test_without_the_variable_uses_the_real_clock(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv(CLOCK_OFFSET_FILE_ENV, raising=False)

    before = datetime.now(UTC)
    now = get_now()
    after = datetime.now(UTC)

    assert before <= now <= after


def test_an_empty_variable_counts_as_unset(monkeypatch: pytest.MonkeyPatch, frozen_real_time):
    monkeypatch.setenv(CLOCK_OFFSET_FILE_ENV, "")

    assert get_now() == frozen_real_time


def test_offset_zero_returns_the_real_time(offset_file: Path, frozen_real_time):
    offset_file.write_text("0")

    assert get_now() == frozen_real_time


def test_positive_offset_moves_the_time_forward_by_that_many_seconds(offset_file: Path, frozen_real_time):
    offset_file.write_text("90000\n")

    now = get_now()

    assert now == frozen_real_time + timedelta(hours=25)
    assert now.tzinfo == UTC


def test_the_file_is_read_again_on_every_call(offset_file: Path, frozen_real_time):
    offset_file.write_text("60")
    first = get_now()
    offset_file.write_text("3600")
    second = get_now()
    offset_file.write_text("0")
    third = get_now()

    assert first == frozen_real_time + timedelta(seconds=60)
    assert second == frozen_real_time + timedelta(hours=1)
    assert third == frozen_real_time


def test_a_missing_file_means_no_offset(offset_file: Path, frozen_real_time):
    assert not offset_file.exists()

    assert get_now() == frozen_real_time


@pytest.mark.parametrize("content", ["", "  \n"])
def test_an_empty_file_means_no_offset(offset_file: Path, frozen_real_time, content: str):
    offset_file.write_text(content)

    assert get_now() == frozen_real_time


@pytest.mark.parametrize("content", ["abc", "1.5", "-60", "+60", "1e3", "60s", "6 0", "٣"])
def test_content_that_is_not_a_whole_non_negative_number_raises_naming_the_variable(
    offset_file: Path, content: str
):
    offset_file.write_text(content)

    with pytest.raises(ConfigurationError, match=CLOCK_OFFSET_FILE_ENV):
        get_now()


def test_the_api_reads_time_through_the_offset(
    offset_file: Path, frozen_real_time, settings
):
    """Without a dependency override, an endpoint's "now" includes the offset."""
    from fastapi.testclient import TestClient

    from app.main import create_app

    offset_file.write_text(str(25 * 3600))
    with TestClient(create_app(settings)) as client:
        created = client.post("/api/entries", json={"term": "die Uhr", "meaning": "the clock"})

    assert created.status_code == 201
    next_review_at = datetime.fromisoformat(created.json()["next_review_at"].replace("Z", "+00:00"))
    assert next_review_at == frozen_real_time + timedelta(hours=25) + timedelta(days=1)
