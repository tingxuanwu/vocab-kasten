import pytest

from app.config import CORS_ORIGINS_ENV, Settings, parse_origins
from tests.conftest import ALLOWED_ORIGIN


@pytest.mark.parametrize("method", ["PUT", "DELETE"])
def test_preflight_from_allowed_origin_is_accepted(client, method):
    response = client.options(
        "/api/entries/1",
        headers={
            "Origin": ALLOWED_ORIGIN,
            "Access-Control-Request-Method": method,
            "Access-Control-Request-Headers": "Content-Type",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN
    assert method in response.headers["access-control-allow-methods"]
    assert "content-type" in response.headers["access-control-allow-headers"].lower()


def test_request_from_other_origin_gets_no_allow_origin_header(client):
    response = client.get("/openapi.json", headers={"Origin": "http://evil.example"})

    assert "access-control-allow-origin" not in response.headers


def test_preflight_from_other_origin_gets_no_allow_origin_header(client):
    response = client.options(
        "/api/entries/1",
        headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "DELETE"},
    )

    assert "access-control-allow-origin" not in response.headers


def test_origin_list_ignores_spaces_around_commas():
    assert parse_origins(" http://a.example ,http://b.example,  ") == [
        "http://a.example",
        "http://b.example",
    ]


def test_origins_come_from_environment(monkeypatch):
    monkeypatch.setenv(CORS_ORIGINS_ENV, "http://a.example, http://b.example")

    assert Settings.from_env().cors_origins == ["http://a.example", "http://b.example"]


def test_origins_default_to_frontend_dev_server_when_unset(monkeypatch):
    monkeypatch.delenv(CORS_ORIGINS_ENV, raising=False)

    assert Settings.from_env().cors_origins == ["http://localhost:8080"]
