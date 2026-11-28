"""The interactive documentation (/docs, /redoc) loads scripts from other sites, so a service only
serves it when it is asked to; /openapi.json, which the gateway reads, is always there."""

from emissions_service.main import app_from_env, create_app
from fastapi.testclient import TestClient


def test_by_default_there_is_no_interactive_documentation_but_there_is_the_openapi_document(
    client,
):
    assert client.get("/docs").status_code == 404
    assert client.get("/redoc").status_code == 404
    assert "/pollutants" in client.get("/openapi.json").json()["paths"]


def test_the_interactive_documentation_can_be_switched_on(engine):
    client = TestClient(create_app(engine, docs=True))

    assert client.get("/docs").status_code == 200
    assert client.get("/redoc").status_code == 200


def test_the_environment_switches_the_documentation_on(engine, monkeypatch):
    monkeypatch.setenv("DOCS_ENABLED", "true")

    assert TestClient(app_from_env()).get("/docs").status_code == 200


def test_without_the_variable_the_documentation_stays_off(engine, monkeypatch):
    monkeypatch.delenv("DOCS_ENABLED", raising=False)

    assert TestClient(app_from_env()).get("/docs").status_code == 404
