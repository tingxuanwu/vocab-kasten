"""Scenario 6: entries survive a restart of the app container."""

import httpx

import stack as st


def test_an_entry_survives_restarting_the_app(api, make_entry, base_url):
    entry = make_entry(term="die Geduld", meaning="patience")
    started_before = st.started_at("app")

    st.compose_ok("restart", "app")
    st.wait_healthy("app")

    assert st.started_at("app") != started_before
    response = httpx.get(f"{base_url}/api/entries/{entry['id']}")
    assert response.status_code == 200
    assert response.json()["term"] == "die Geduld"
