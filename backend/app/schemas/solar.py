"""Solar calculation API schemas."""

from typing import List, Optional

from pydantic import BaseModel, Field, model_validator


class SolarPredictRequest(BaseModel):
    sqm: float = Field(..., gt=0)
    numberoffloors: float = Field(1, ge=1)
    custom_solar_area_m2: Optional[float] = None
    ghi_kwh_per_m2: float
    air_temperature: float
    wind_speed: float = 3.5
    dni_kwh_per_m2: Optional[float] = None
    dhi_kwh_per_m2: Optional[float] = None
    tariff_per_kwh: float = 0.12
    monthly_demand_kwh: Optional[float] = None
    irradiance_source: str = "unspecified"


class SolarPredictResponse(BaseModel):
    roof_area_m2: float
    usable_roof_m2: float
    solar_area_used_m2: float
    n_panels: int
    system_capacity_kwp: float
    poa_kwh_per_m2: float
    cell_temperature_c: float
    effective_efficiency_pct: float
    monthly_solar_kwh: float
    annual_solar_kwh: float
    monthly_demand_kwh: Optional[float] = None
    solar_coverage_pct: Optional[float] = None
    monthly_cost_saving: float
    annual_cost_saving: float
    area_source: str
    irradiance_source: str = "unspecified"
    dni_dhi_estimated: bool = False
    calculation_version: str = "planning-pv-v2"
    equations_used: str = (
        "Gagnon 2016 · Hay & Davies 1980 · IEC 61215 · "
        "Skoplaki & Palyvos 2009 · Lorenzo 2011 · Reich 2012"
    )


class SolarWeatherPoint(BaseModel):
    ghi_kwh_per_m2: float = Field(ge=0)
    dni_kwh_per_m2: Optional[float] = Field(default=None, ge=0)
    dhi_kwh_per_m2: Optional[float] = Field(default=None, ge=0)
    air_temperature: float
    wind_speed: float = Field(ge=0)


class SolarHourlyRequest(SolarWeatherPoint):
    sqm: float = Field(gt=0)
    numberoffloors: float = Field(default=1, ge=1)
    demand_kwh: float = Field(ge=0)
    tariff_per_kwh: float = Field(default=0.12, ge=0)
    irradiance_source: str = "unspecified"


class SolarHourlyResponse(BaseModel):
    solar_kwh: float
    efficiency_pct: float
    cell_temperature_c: float
    n_panels: int
    roof_area_m2: float
    net_grid_kwh: float
    net_grid_cost: float
    solar_savings: float
    solar_offset_pct: float
    irradiance_source: str
    dni_dhi_estimated: bool
    calculation_version: str


class SolarMonthlyImpactRequest(BaseModel):
    sqm: float = Field(gt=0)
    numberoffloors: float = Field(default=1, ge=1)
    tariff_per_kwh: float = Field(default=0.12, ge=0)
    daily_weather: List[SolarWeatherPoint] = Field(min_length=30, max_length=30)
    daily_demand_kwh: List[float] = Field(min_length=30, max_length=30)
    irradiance_source: str = "unspecified"

    @model_validator(mode="after")
    def demand_values_are_non_negative(self):
        if any(value < 0 for value in self.daily_demand_kwh):
            raise ValueError("daily_demand_kwh values cannot be negative")
        return self


class SolarMonthlyImpactResponse(BaseModel):
    daily_solar_kwh: List[float]
    daily_net_grid: List[float]
    daily_solar_cost: List[float]
    daily_net_grid_cost: List[float]
    total_solar_kwh: float
    total_net_grid: float
    total_solar_savings: float
    total_net_cost: float
    solar_coverage_pct: float
    irradiance_source: str
    dni_dhi_estimated: bool
    calculation_version: str
