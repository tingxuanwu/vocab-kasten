"""Fixtures for the integration tests: the compose stack (started once per run) and an API client.

The `stack` fixture removes a leftover test stack, starts a new one and always removes it again with
`down -v --remove-orphans`: after passing, failing and erroring tests and on Ctrl-C. With
VOCABKASTEN_IT_KEEP=1 the stack stays for debugging and the run prints how to remove it.
"""

import os
from collections.abc import Iterator

import httpx
import pytest

import stack as st

_summary_lines: list[str] = []


def keep_stack() -> bool:
    return os.environ.get(st.KEEP_ENV, "").strip() not in ("", "0")


def pytest_report_header() -> list[str]:
    return [
        f"compose project: {st.PROJECT} (app on 127.0.0.1:{st.host_port()}, image {st.TEST_IMAGE}, "
        f"volume {st.TEST_VOLUME})"
    ]


@pytest.fixture(scope="session")
def stack() -> Iterator[st.Stack]:
    try:
        st.check_docker()
    except st.StackError as error:
        # Nothing started yet, and without Docker there is nothing to remove.
        pytest.exit(str(error), returncode=pytest.ExitCode.USAGE_ERROR)
    try:
        started = st.start()
    except st.StackError as error:
        # Before `up` (for example the port is in use): a clear message, no stack trace, nothing to remove.
        pytest.exit(str(error), returncode=pytest.ExitCode.USAGE_ERROR)
    except BaseException:
        # `up` failed or timed out, or Ctrl-C while it ran.
        finish()
        raise
    try:
        yield started
    finally:
        finish()


def finish() -> None:
    """Remove the test stack, or keep it with VOCABKASTEN_IT_KEEP=1 and say how to remove it."""
    if keep_stack():
        _summary_lines.append(f"{st.KEEP_ENV} is set, so the test stack {st.PROJECT} is still running.")
        _summary_lines.append(f"Remove it with: {st.removal_command()}")
        return
    result = st.remove()
    leftovers = st.project_leftovers()
    if result.returncode != 0 or leftovers:
        _summary_lines.append(
            f"Could not fully remove the test stack {st.PROJECT} (exit {result.returncode}, "
            f"left: {leftovers}): {result.stderr.strip()}\nRemove it with: {st.removal_command()}"
        )


def pytest_terminal_summary(terminalreporter) -> None:
    for line in _summary_lines:
        terminalreporter.write_line(line)


@pytest.fixture(scope="session")
def base_url(stack: st.Stack) -> str:
    """The app's URL in the test stack. The port is fixed, so it stays the same across restarts."""
    return stack.base_url


@pytest.fixture
def api(base_url: str) -> Iterator[httpx.Client]:
    """An HTTP client on the app, starting from an empty database: every entry is deleted first."""
    with httpx.Client(base_url=base_url, timeout=10) as client:
        response = client.get("/api/entries")
        assert response.status_code == 200, response.text
        for entry in response.json():
            assert client.delete(f"/api/entries/{entry['id']}").status_code == 204
        yield client


@pytest.fixture
def make_entry(api: httpx.Client):
    def _make_entry(**fields) -> dict:
        response = api.post("/api/entries", json=fields)
        assert response.status_code == 201, response.text
        return response.json()

    return _make_entry
