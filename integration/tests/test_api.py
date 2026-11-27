"""Scenario 4: the API works through the container, on Postgres."""

from datetime import datetime


def test_create_list_get_review_dashboard_and_delete(api):
    created = api.post("/api/entries", json={"term": "gemütlich", "meaning": "cosy"})
    assert created.status_code == 201
    entry = created.json()
    assert entry["term"] == "gemütlich"
    assert entry["interval_days"] == 1
    assert entry["consecutive_remembered"] == 0

    listed = api.get("/api/entries")
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [entry["id"]]

    fetched = api.get(f"/api/entries/{entry['id']}")
    assert fetched.status_code == 200
    assert fetched.json() == entry

    # openapi.yaml: the first `remembered` review moves the interval from 1 to 3 days.
    reviewed = api.post(f"/api/entries/{entry['id']}/reviews", json={"result": "remembered"})
    assert reviewed.status_code == 200
    assert reviewed.json()["interval_days"] == 3
    assert reviewed.json()["consecutive_remembered"] == 1

    events = api.get("/api/review-events").json()
    assert len(events) == 1
    review_day = datetime.fromisoformat(events[0]["reviewed_at"].replace("Z", "+00:00")).date().isoformat()

    dashboard = api.get("/api/dashboard", params={"timezone": "UTC"})
    assert dashboard.status_code == 200
    stats = dashboard.json()
    assert stats["total_entries"] == 1
    counts = {day["date"]: day["count"] for day in stats["weekly_activity"]}
    # The app uses the real clock. Right after midnight on a Monday the review is in last week.
    reviewed_this_week = 1 if review_day in counts else 0
    assert stats["reviewed_this_week"] == reviewed_this_week
    assert sum(counts.values()) == reviewed_this_week
    if reviewed_this_week:
        assert counts[review_day] == 1

    assert api.delete(f"/api/entries/{entry['id']}").status_code == 204
    assert api.get(f"/api/entries/{entry['id']}").status_code == 404
    assert entry["id"] not in [item["id"] for item in api.get("/api/entries").json()]
