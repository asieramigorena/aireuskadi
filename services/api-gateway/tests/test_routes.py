"""What the gateway publishes: an explicit list of routes of the emissions service."""

import pytest

ROUTES = [
    ("/api/v1/pollutants", "/pollutants"),
    ("/api/v1/facilities/points?pollutant=NOX&year=2023", "/facilities/points"),
    ("/api/v1/facilities/years", "/facilities/years"),
    ("/api/v1/facilities/editions", "/facilities/editions"),
    ("/api/v1/facilities/pollutants", "/facilities/pollutants"),
    ("/api/v1/facilities/12", "/facilities/12"),
    ("/api/v1/units?level=municipality&pollutant=NOX&year=2023", "/units"),
    ("/api/v1/units/boundaries?level=municipality", "/units/boundaries"),
    ("/api/v1/inventory?pollutant=NOX&classification=SNAP&from=1990&to=2024", "/inventory"),
]  # the card of a unit (/units/<code>) is put together from two services: test_unit_card_composition.py


@pytest.mark.parametrize(("public", "internal"), ROUTES)
def test_each_published_route_is_asked_to_the_emissions_service_and_its_answer_comes_back(
    client, emissions, public, internal
):
    emissions.respond(body=b'{"answer": 42}')

    response = client.get(public)

    assert response.status_code == 200
    assert response.json() == {"answer": 42}
    (sent,) = emissions.requests
    assert sent.url.path == internal
    assert sent.method == "GET"


def test_the_boundaries_take_only_the_level(client, emissions):
    client.get("/api/v1/units/boundaries?level=district&pollutant=NOX&year=2023")

    (sent,) = emissions.requests
    assert dict(sent.url.params) == {"level": "district"}


def test_the_parameters_of_a_route_travel_to_the_emissions_service(client, emissions):
    client.get("/api/v1/units?level=district&pollutant=NOX&year=2023")

    (sent,) = emissions.requests
    assert dict(sent.url.params) == {"level": "district", "pollutant": "NOX", "year": "2023"}


@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/health",
        "/api/v1/openapi.json",
        "/api/v1/docs",
        "/api/v1/inventory/",
        "/api/v1/pollutants/",
        "/api/v1/units/",
        "/api/v1/units/01036/extra",
        "/api/v1/units/boundaries/",
        "/api/v1/facilities/points/",
        "/pollutants",
        "/units/01036",
        "/api/v2/units",
        "/",
        # The routes of the air quality service.
        "/api/v1/stations/",
        "/api/v1/stations/7",
        "/api/v1/stations/7/measurements/",
        "/api/v1/stations/7/other",
        "/api/v1/stations/latest/extra",
        "/api/v1/units/48020/exposure/",
        "/api/v1/units/48020/measurements",
        "/api/v1/stations/..%2Fhealth/measurements",
        "/stations",
        "/units/48020/exposure",
        "/api/v1/air-quality/stations",
    ],
)
def test_anything_that_is_not_in_the_list_is_a_404_and_never_reaches_a_service(
    client, emissions, air_quality, path
):
    response = client.get(path, follow_redirects=False)

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    assert emissions.requests == []
    assert air_quality.requests == []


@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
def test_only_get_is_published(client, emissions, method):
    response = getattr(client, method)("/api/v1/units?level=municipality&pollutant=NOX&year=1")

    assert response.status_code == 405
    assert response.headers["content-type"] == "application/problem+json"
    assert emissions.requests == []


def test_a_path_with_a_trailing_slash_is_a_404_not_a_redirect_that_repeats_the_host(
    client, emissions
):
    # A redirect would send the browser to whatever the Host header says, and behind the compose
    # it would give away the internal name and port of the service.
    response = client.get(
        "/api/v1/pollutants/", headers={"host": "evil.example:99"}, follow_redirects=False
    )

    assert response.status_code == 404
    assert "location" not in response.headers
