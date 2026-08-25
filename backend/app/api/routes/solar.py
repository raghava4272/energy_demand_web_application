"""Authoritative solar planning routes."""

from fastapi import APIRouter, HTTPException

from ...schemas.solar import (
    SolarHourlyRequest,
    SolarHourlyResponse,
    SolarMonthlyImpactRequest,
    SolarMonthlyImpactResponse,
    SolarPredictRequest,
    SolarPredictResponse,
)
from ...services.solar import calculate_planning_solar


router = APIRouter(prefix="/api/solar", tags=["solar"])


@router.post("/predict", response_model=SolarPredictResponse)
def solar_predict(req: SolarPredictRequest):
    """Return a monthly planning estimate from representative daily weather."""

    try:
        result = calculate_planning_solar(
            sqm=req.sqm,
            numberoffloors=req.numberoffloors,
            custom_solar_area_m2=req.custom_solar_area_m2,
            ghi_kwh_per_m2=req.ghi_kwh_per_m2,
            dni_kwh_per_m2=req.dni_kwh_per_m2,
            dhi_kwh_per_m2=req.dhi_kwh_per_m2,
            air_temperature=req.air_temperature,
            wind_speed_mps=req.wind_speed,
            period_multiplier=30,
            irradiance_hours=13,
        )
        monthly_kwh = result.pop("period_solar_kwh")
        annual_kwh = monthly_kwh * 12
        coverage = None
        if req.monthly_demand_kwh and req.monthly_demand_kwh > 0:
            coverage = round(monthly_kwh / req.monthly_demand_kwh * 100, 1)
        return SolarPredictResponse(
            **result,
            monthly_solar_kwh=round(monthly_kwh, 1),
            annual_solar_kwh=round(annual_kwh, 1),
            monthly_demand_kwh=req.monthly_demand_kwh,
            solar_coverage_pct=coverage,
            monthly_cost_saving=round(monthly_kwh * req.tariff_per_kwh, 2),
            annual_cost_saving=round(annual_kwh * req.tariff_per_kwh, 2),
            irradiance_source=req.irradiance_source,
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/hourly", response_model=SolarHourlyResponse)
def solar_hourly(req: SolarHourlyRequest):
    """Calculate target-hour generation and grid impact from hourly radiation."""

    try:
        result = calculate_planning_solar(
            sqm=req.sqm,
            numberoffloors=req.numberoffloors,
            ghi_kwh_per_m2=req.ghi_kwh_per_m2,
            dni_kwh_per_m2=req.dni_kwh_per_m2,
            dhi_kwh_per_m2=req.dhi_kwh_per_m2,
            air_temperature=req.air_temperature,
            wind_speed_mps=req.wind_speed,
            period_multiplier=1,
            irradiance_hours=1,
        )
        solar_kwh = result["period_solar_kwh"]
        net_grid = max(req.demand_kwh - solar_kwh, 0.0)
        return SolarHourlyResponse(
            solar_kwh=round(solar_kwh, 2),
            efficiency_pct=result["effective_efficiency_pct"],
            cell_temperature_c=result["cell_temperature_c"],
            n_panels=result["n_panels"],
            roof_area_m2=result["roof_area_m2"],
            net_grid_kwh=round(net_grid, 2),
            net_grid_cost=round(net_grid * req.tariff_per_kwh, 2),
            solar_savings=round(solar_kwh * req.tariff_per_kwh, 2),
            solar_offset_pct=round(
                solar_kwh / req.demand_kwh * 100 if req.demand_kwh > 0 else 0,
                1,
            ),
            irradiance_source=req.irradiance_source,
            dni_dhi_estimated=result["dni_dhi_estimated"],
            calculation_version=result["calculation_version"],
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/monthly-impact", response_model=SolarMonthlyImpactResponse)
def solar_monthly_impact(req: SolarMonthlyImpactRequest):
    """Calculate 30 daily solar and net-grid values with the shared equations."""

    try:
        daily_solar = []
        estimated_components = False
        for weather in req.daily_weather:
            result = calculate_planning_solar(
                sqm=req.sqm,
                numberoffloors=req.numberoffloors,
                ghi_kwh_per_m2=weather.ghi_kwh_per_m2,
                dni_kwh_per_m2=weather.dni_kwh_per_m2,
                dhi_kwh_per_m2=weather.dhi_kwh_per_m2,
                air_temperature=weather.air_temperature,
                wind_speed_mps=weather.wind_speed,
                period_multiplier=1,
                irradiance_hours=13,
            )
            daily_solar.append(result["period_solar_kwh"])
            estimated_components = estimated_components or result["dni_dhi_estimated"]

        daily_grid = [
            max(demand - solar, 0.0)
            for demand, solar in zip(req.daily_demand_kwh, daily_solar)
        ]
        total_solar = sum(daily_solar)
        total_grid = sum(daily_grid)
        total_demand = sum(req.daily_demand_kwh)
        return SolarMonthlyImpactResponse(
            daily_solar_kwh=[round(value, 2) for value in daily_solar],
            daily_net_grid=[round(value, 2) for value in daily_grid],
            daily_solar_cost=[round(value * req.tariff_per_kwh, 2) for value in daily_solar],
            daily_net_grid_cost=[round(value * req.tariff_per_kwh, 2) for value in daily_grid],
            total_solar_kwh=round(total_solar, 1),
            total_net_grid=round(total_grid, 1),
            total_solar_savings=round(total_solar * req.tariff_per_kwh, 2),
            total_net_cost=round(total_grid * req.tariff_per_kwh, 2),
            solar_coverage_pct=round(
                total_solar / total_demand * 100 if total_demand > 0 else 0,
                1,
            ),
            irradiance_source=req.irradiance_source,
            dni_dhi_estimated=estimated_components,
            calculation_version="planning-pv-v2",
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
