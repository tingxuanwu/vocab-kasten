"""Scenario 8: the app's main process runs as uid 1000, not root."""

import stack as st


def test_the_app_main_process_runs_as_uid_1000(stack):
    status = st.compose_ok("exec", "-T", "app", "cat", "/proc/1/status")
    uid_line = next(line for line in status.splitlines() if line.startswith("Uid:"))

    # Real, effective, saved and filesystem uid.
    assert uid_line.split()[1:] == ["1000"] * 4
