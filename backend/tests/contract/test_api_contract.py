"""Public endpoint contract checks for the reorganized application."""

from fastapi.testclient import TestClient

from app.main import app
from app.api.routes.planning import RETIRED_PLANNING_DETAIL
from app.ml.btx import loader


client = TestClient(app)


EXPECTED_PATHS = {
    "/health",
    "/weather",
    "/predict",
    "/api/energy-price",
    "/api/meter-history/{building_id}",
    "/api/meter-history/{building_id}/status",
    "/api/forecast/live",
    "/api/forecast/monthly",
    "/api/weather/current",
    "/api/weather/monthly",
    "/api/weather/solar",
    "/api/solar/predict",
    "/api/solar/hourly",
    "/api/solar/monthly-impact",
}


def test_public_paths_are_preserved():
    paths = set(app.openapi()["paths"])

    assert EXPECTED_PATHS <= paths


def test_original_http_methods_are_preserved():
    paths = app.openapi()["paths"]

    assert "get" in paths["/health"]
    assert "get" in paths["/weather"]
    assert "get" in paths["/api/energy-price"]
    assert "put" in paths["/api/meter-history/{building_id}"]
    assert "get" in paths["/api/meter-history/{building_id}/status"]
    assert "post" in paths["/predict"]
    assert "post" in paths["/api/forecast/live"]
    assert "post" in paths["/api/forecast/monthly"]
    assert "post" in paths["/api/solar/predict"]
    assert "get" in paths["/api/weather/current"]
    assert "get" in paths["/api/weather/monthly"]
    assert "get" in paths["/api/weather/solar"]
    assert "post" in paths["/api/solar/hourly"]
    assert "post" in paths["/api/solar/monthly-impact"]


def test_retired_planning_route_is_explicitly_deprecated():
    operation = app.openapi()["paths"]["/predict"]["post"]

    assert operation["deprecated"] is True
    assert "410" in operation["responses"]


def test_retired_planning_route_returns_gone_without_model_inference():
    response = client.post(
        "/predict",
        json={
            "lat": 51.5074,
            "lng": -0.1278,
            "sqm": 4500,
            "numberoffloors": 6,
            "yearbuilt": 1990,
            "primaryspaceusage": "Office",
            "sub_primaryspaceusage": "Administrative",
        },
    )

    assert response.status_code == 410
    assert response.json() == {"detail": RETIRED_PLANNING_DETAIL}


def test_health_reports_validated_btx_runtime_capability():
    response = client.get("/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["model_version"] == "btx-v3"
    assert payload["runtime_status"] == "fusion_ready"
    assert payload["package_validated"] is True
    assert payload["patchtst_artifacts_validated"] is True
    assert payload["patchtst_ready"] is True
    assert payload["patchtst_loaded"] is (loader.patchtst_model is not None)
    assert payload["patchtst_activation_blockers"] == []
