"""Scenario 3: page URLs get index.html; missing files and unknown API paths are 404s."""

import httpx


def test_page_urls_get_index_html(base_url, make_entry):
    entry = make_entry(term="die Brücke", meaning="bridge")
    index = httpx.get(f"{base_url}/")

    for path in ("/review", f"/vocabulary/{entry['id']}"):
        response = httpx.get(f"{base_url}{path}")
        assert response.status_code == 200, path
        assert response.text == index.text, path


def test_a_missing_file_is_404(base_url):
    assert httpx.get(f"{base_url}/missing.png").status_code == 404


def test_an_unknown_api_path_is_a_json_404(base_url):
    response = httpx.get(f"{base_url}/api/nope")

    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/json")
    assert "detail" in response.json()
