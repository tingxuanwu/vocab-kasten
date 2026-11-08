from app.config import DEFAULT_DATABASE_PATH


def test_generated_openapi_schema_is_served(client):
    response = client.get("/openapi.json")

    assert response.status_code == 200
    assert response.json()["info"]["title"] == "VocabKasten API"


def test_api_documentation_page_is_served(client):
    response = client.get("/docs")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]


def test_unknown_api_route_returns_json_404(client):
    response = client.get("/api/does-not-exist")

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/json"
    assert response.json() == {"detail": "Not Found"}


def test_module_level_app_does_not_use_the_development_database_during_tests():
    from app.main import app

    assert app.state.settings.database_path != DEFAULT_DATABASE_PATH
