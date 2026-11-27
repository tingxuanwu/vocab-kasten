"""Scenario 9: the app recovers after Postgres restarts, from the very first request."""

import httpx

import stack as st


def test_the_first_request_after_a_postgres_restart_succeeds(api, make_entry, base_url):
    entry = make_entry(term="der Neuanfang", meaning="fresh start")
    app_started = st.started_at("app")

    st.compose_ok("restart", "db")
    st.wait_healthy("db")

    try:
        # Right after db is healthy. The app's own health check doesn't run in between
        # (docker-compose.test.yaml), so this is the first request since the restart.
        first = httpx.get(f"{base_url}/api/entries", timeout=10)
        assert first.status_code == 200, f"first request after the db restart: {first.status_code} {first.text}"
        assert [item["id"] for item in first.json()] == [entry["id"]]

        created = httpx.post(f"{base_url}/api/entries", json={"term": "danach"}, timeout=10)
        assert created.status_code == 201, created.text

        assert st.started_at("app") == app_started, "the app container was restarted"
    finally:
        st.wait_healthy("db", "app")
