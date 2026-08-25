"""Regression checks for the existing physics-based solar calculator."""

from app.api.routes.solar import solar_hourly, solar_monthly_impact, solar_predict
from app.schemas.solar import (
    SolarHourlyRequest,
    SolarMonthlyImpactRequest,
    SolarPredictRequest,
)


def test_solar_prediction_preserves_response_shape():
    response = solar_predict(
        SolarPredictRequest(
            sqm=1000,
            numberoffloors=2,
            ghi_kwh_per_m2=4.5,
            air_temperature=25,
            wind_speed=3,
            tariff_per_kwh=0.2,
        )
    )

    assert response.n_panels > 0
    assert response.monthly_solar_kwh > 0
    assert abs(response.annual_solar_kwh - response.monthly_solar_kwh * 12) < 1
    assert response.area_source == "auto (rooftop formula)"
    assert response.roof_area_m2 == 500.0
    assert response.usable_roof_m2 == 243.8
    assert response.solar_area_used_m2 == 243.8
    assert response.n_panels == 143
    assert response.dni_dhi_estimated is True
    assert response.calculation_version == "planning-pv-v2"


def test_hourly_solar_uses_hourly_irradiance_without_monthly_multiplier():
    response = solar_hourly(
        SolarHourlyRequest(
            sqm=4500,
            numberoffloors=6,
            ghi_kwh_per_m2=0.7,
            dni_kwh_per_m2=0.8,
            dhi_kwh_per_m2=0.1,
            air_temperature=24,
            wind_speed=4,
            demand_kwh=140,
            tariff_per_kwh=0.2,
            irradiance_source="open_meteo_hourly_forecast",
        )
    )

    assert 0 < response.solar_kwh < 140
    assert response.net_grid_kwh == round(140 - response.solar_kwh, 2)
    assert response.dni_dhi_estimated is False
    assert response.irradiance_source == "open_meteo_hourly_forecast"


def test_monthly_solar_impact_uses_all_30_demand_days():
    weather = {
        "ghi_kwh_per_m2": 4.5,
        "dni_kwh_per_m2": 5.0,
        "dhi_kwh_per_m2": 1.0,
        "air_temperature": 25,
        "wind_speed": 3,
    }
    response = solar_monthly_impact(
        SolarMonthlyImpactRequest(
            sqm=4500,
            numberoffloors=6,
            tariff_per_kwh=0.2,
            daily_weather=[weather] * 30,
            daily_demand_kwh=[1000] * 30,
            irradiance_source="open_meteo_hourly_forecast",
        )
    )

    assert len(response.daily_solar_kwh) == 30
    assert response.total_solar_kwh == round(sum(response.daily_solar_kwh), 1)
    assert response.total_net_grid == round(sum(response.daily_net_grid), 1)
    assert response.dni_dhi_estimated is False
