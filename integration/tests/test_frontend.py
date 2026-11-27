"""Scenario 2: the image serves the built frontend with the right cache headers."""

from html.parser import HTMLParser

import httpx


class ScriptSources(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.sources: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        src = dict(attrs).get("src")
        if tag == "script" and src:
            self.sources.append(src)


def test_index_html_is_served_and_revalidated(base_url):
    response = httpx.get(f"{base_url}/")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert response.headers["cache-control"] == "no-cache"
    assert '<div id="root">' in response.text


def test_a_linked_asset_is_served_and_cached_for_a_year(base_url):
    parser = ScriptSources()
    parser.feed(httpx.get(f"{base_url}/").text)
    assets = [src for src in parser.sources if src.startswith("/assets/")]
    assert assets, f"index.html links no script under /assets/: {parser.sources}"

    response = httpx.get(f"{base_url}{assets[0]}")

    assert response.status_code == 200
    assert response.headers["cache-control"] == "public, max-age=31536000, immutable"
