"""HTTP checks for runtime meter-history ingestion and readiness."""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.meter_history import meter_history_store


client = TestClient(app)
START = datetime(2026, 1, 1, tzinfo=timezone.utc)


def payload(count: int) -> dict:
    return {
        "site_timezone": "Asia/Kolkata",
        "unit": "kWh",
        "readings": [
            {
                "timestamp": (START + timedelta(hours=index)).isoformat(),
                "electricity_consumption_kwh": 50 + index,
            }
            for index in range(count)
        ],
    }


@pytest.fixture(autouse=True)
def isolate_meter_histories():
    meter_history_store.clear()
    yield
    meter_history_store.clear()


def test_put_and_status_report_patchtst_readiness():
    response = client.put("/api/meter-history/btx-001", json=payload(336))

    assert response.status_code == 200
    assert response.json()["patchtst_ready"] is True
    status = client.get("/api/meter-history/btx-001/status")
    assert status.status_code == 200
    assert status.json()["reading_count"] == 336
    assert status.json()["unit"] == "kWh"


def test_short_history_reports_xgboost_fallback():
    response = client.put("/api/meter-history/btx-001", json=payload(24))

    assert response.status_code == 200
    assert response.json()["patchtst_ready"] is False
    assert response.json()["fallback_model"] == "xgboost"


def test_invalid_cadence_returns_422_without_replacing_history():
    request = payload(3)
    request["readings"][2]["timestamp"] = (START + timedelta(hours=3)).isoformat()

    response = client.put("/api/meter-history/btx-001", json=request)

    assert response.status_code == 422
    assert "exact one-hour cadence" in response.json()["detail"]
    assert client.get("/api/meter-history/btx-001/status").status_code == 404


def test_unknown_building_returns_404():
    response = client.get("/api/meter-history/missing/status")

    assert response.status_code == 404
