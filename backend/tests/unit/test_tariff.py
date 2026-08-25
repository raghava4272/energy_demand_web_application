from app.services.tariff import get_energy_price


class FakeResponse:
    def __init__(self, timezone_name):
        self.timezone_name = timezone_name

    def raise_for_status(self):
        return None

    def json(self):
        return {"timezone": self.timezone_name}


def test_tariff_uses_location_zone_but_is_not_labelled_live(monkeypatch):
    monkeypatch.setattr(
        "app.services.tariff.requests.get",
        lambda *_args, **_kwargs: FakeResponse("Europe/London"),
    )
    result = get_energy_price(51.5074, -0.1278)

    assert result["tariff_per_kwh"] == 0.29
    assert result["zone"] == "GB"
    assert result["source"] == "regional_estimate"
    assert result["is_live"] is False
    assert result["as_of_year"] == 2024


def test_tariff_failure_returns_explicit_default_estimate(monkeypatch):
    def fail(*_args, **_kwargs):
        raise RuntimeError("offline")

    monkeypatch.setattr("app.services.tariff.requests.get", fail)
    result = get_energy_price(0, 0)

    assert result["tariff_per_kwh"] == 0.12
    assert result["source"] == "default_estimate"
    assert result["zone_source"] is None

