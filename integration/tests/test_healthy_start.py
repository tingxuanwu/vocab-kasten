"""Scenario 1: `up -d --build --wait` succeeds and both services are running and healthy."""

import stack as st


def test_up_succeeds_and_db_and_app_are_running_and_healthy(stack):
    assert stack.up_returncode == 0

    state = st.services_state()

    assert {service: (row["State"], row["Health"]) for service, row in state.items()} == {
        "db": ("running", "healthy"),
        "app": ("running", "healthy"),
    }
