"""Fast unit check for the health response without an HTTP test client."""

from app.api.routes.health import health


def test_health_reports_loaded_model():
    response = health()

    assert response["status"] == "ok"
    assert response["model_loaded"] is True
    assert response["version"] == "1.0.0"
