# Issue #48: the backend serves the built frontend when VOCABKASTEN_FRONTEND_DIR is set.
# A small fake build stands in for frontend/dist/, so these tests don't need npm.
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import BACKEND_DIR, FRONTEND_DIR_ENV, ConfigurationError, Settings
from app.main import create_app

INDEX_HTML = '<!doctype html><html><head><script src="/assets/index-a1b2c3.js"></script></head><body><div id="root"></div></body></html>'
SCRIPT = "console.log('app');"
SECRET = "outside the frontend folder"


@pytest.fixture
def frontend_dir(tmp_path: Path) -> Path:
    """A fake build: index.html, one hashed asset and the files from public/."""
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text(INDEX_HTML)
    (dist / "assets" / "index-a1b2c3.js").write_text(SCRIPT)
    (dist / "favicon.ico").write_bytes(b"\x00\x00\x01\x00icon")
    (dist / "robots.txt").write_text("User-agent: *\n")
    # A file next to the build, which must never be reachable through it.
    (tmp_path / "secret.txt").write_text(SECRET)
    return dist


@pytest.fixture
def app_client(settings: Settings, frontend_dir: Path):
    app = create_app(Settings(database_url=settings.database_url, frontend_dir=frontend_dir))
    with TestClient(app) as test_client:
        yield test_client


def assert_is_index(response) -> None:
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert response.text == INDEX_HTML
    assert response.headers["cache-control"] == "no-cache"


# Pages


def test_root_serves_index_html(app_client):
    assert_is_index(app_client.get("/"))


@pytest.mark.parametrize("path", ["/vocabulary", "/review", "/vocabulary/3", "/vocabulary/3/"])
def test_page_urls_serve_index_html_so_the_frontend_router_shows_the_page(app_client, path):
    assert_is_index(app_client.get(path))


def test_index_html_by_name_is_served_without_long_caching(app_client):
    assert_is_index(app_client.get("/index.html"))


def test_unknown_page_url_serves_index_html_with_200_and_the_frontend_shows_its_404(app_client):
    assert_is_index(app_client.get("/does-not-exist/deeper"))


def test_head_request_for_a_page_works(app_client):
    response = app_client.head("/review")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")


def test_writing_to_a_page_url_is_not_allowed(app_client):
    response = app_client.post("/review")

    assert response.status_code == 405


# Files


def test_hashed_asset_is_served_and_cached_for_a_year(app_client):
    response = app_client.get("/assets/index-a1b2c3.js")

    assert response.status_code == 200
    assert response.text == SCRIPT
    assert "javascript" in response.headers["content-type"]
    assert response.headers["cache-control"] == "public, max-age=31536000, immutable"


@pytest.mark.parametrize("path", ["/favicon.ico", "/robots.txt"])
def test_files_from_public_are_served(app_client, frontend_dir, path):
    response = app_client.get(path)

    assert response.status_code == 200
    assert response.content == (frontend_dir / path.lstrip("/")).read_bytes()


@pytest.mark.parametrize("path", ["/assets/index-old999.js", "/assets/style.css", "/missing.png"])
def test_missing_file_is_a_404_not_the_index_page(app_client, path):
    # A stale asset answered with HTML would break the page with a confusing script error.
    response = app_client.get(path)

    assert response.status_code == 404
    assert response.text != INDEX_HTML


@pytest.mark.parametrize("path", ["/..%2Fsecret.txt", "/assets/..%2F..%2Fsecret.txt", "/%2e%2e/secret.txt"])
def test_files_outside_the_frontend_folder_are_not_served(app_client, path):
    response = app_client.get(path)

    assert SECRET not in response.text


# The API is unchanged


def test_api_still_answers_next_to_the_frontend(app_client):
    response = app_client.get("/api/entries")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"


def test_api_docs_still_answer_next_to_the_frontend(app_client):
    assert app_client.get("/openapi.json").json()["info"]["title"] == "VocabKasten API"
    assert app_client.get("/docs").status_code == 200


@pytest.mark.parametrize("method", ["get", "post", "put", "delete"])
@pytest.mark.parametrize("path", ["/api", "/api/does-not-exist", "/api/entries/1/unknown"])
def test_unknown_api_path_is_a_json_404_not_the_index_page(app_client, method, path):
    response = app_client.request(method.upper(), path)

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/json"
    assert response.json() == {"detail": "Not Found"}


def test_wrong_method_on_an_api_route_is_still_405(app_client):
    assert app_client.patch("/api/entries").status_code == 405


def test_without_a_frontend_folder_only_the_api_is_served(client):
    # The `client` fixture has no frontend_dir, as in development, where Vite serves the frontend.
    assert client.get("/").status_code == 404
    assert client.get("/review").status_code == 404
    assert client.get("/api/entries").status_code == 200


# Configuration


@pytest.fixture
def clean_env(monkeypatch):
    monkeypatch.delenv(FRONTEND_DIR_ENV, raising=False)
    return monkeypatch


def test_frontend_dir_is_unset_by_default(clean_env):
    assert Settings.from_env().frontend_dir is None


def test_frontend_dir_comes_from_the_environment(clean_env, frontend_dir):
    clean_env.setenv(FRONTEND_DIR_ENV, f"  {frontend_dir}  ")

    assert Settings.from_env().frontend_dir == frontend_dir.resolve()


def test_relative_frontend_dir_is_resolved_against_the_backend_folder(clean_env, frontend_dir):
    relative = Path("..") / Path(*[".."] * len(BACKEND_DIR.parts)) / frontend_dir.relative_to("/")
    clean_env.setenv(FRONTEND_DIR_ENV, str(relative))

    assert Settings.from_env().frontend_dir == frontend_dir.resolve()


def test_empty_frontend_dir_fails_at_startup(clean_env):
    clean_env.setenv(FRONTEND_DIR_ENV, " ")

    with pytest.raises(ConfigurationError, match="set but empty"):
        create_app()


def test_frontend_dir_without_index_html_fails_at_startup_and_says_to_build(clean_env, tmp_path):
    clean_env.setenv(FRONTEND_DIR_ENV, str(tmp_path))

    with pytest.raises(ConfigurationError, match="has no index.html. Build the frontend first"):
        create_app()


def test_missing_frontend_dir_fails_at_startup(clean_env, tmp_path):
    clean_env.setenv(FRONTEND_DIR_ENV, str(tmp_path / "not-built"))

    with pytest.raises(ConfigurationError, match="has no index.html"):
        create_app()
