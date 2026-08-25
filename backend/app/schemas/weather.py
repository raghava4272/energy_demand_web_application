"""Weather response schemas."""

from pydantic import BaseModel


class WeatherSummary(BaseModel):
    temp_avg: float
    temp_min: float
    temp_max: float
    wind_avg: float
    cloud_avg: float
    precip_total: float

