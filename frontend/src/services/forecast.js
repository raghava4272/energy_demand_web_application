export function locationBuildingId(lat, lng) {
  const latitude = Number(lat)
  const longitude = Number(lng)
  if (!Number.isFinite(latitude) || !Number.isFinite(longitude)) {
    throw new Error('A valid location is required for forecasting')
  }
  return `location:${latitude.toFixed(5)}:${longitude.toFixed(5)}`
}


export function hourlyIsoTimestamp(value) {
  const timestamp = new Date(value)
  if (Number.isNaN(timestamp.getTime())) {
    throw new Error('A valid forecast timestamp is required')
  }
  timestamp.setUTCMinutes(0, 0, 0)
  return timestamp.toISOString()
}


export function buildLiveForecastPayload({
  selectedLocation,
  primaryType,
  subType,
  sqm,
  floors,
  yearBuilt,
  tariff,
  lag1,
  lag24,
  lag168,
  weather,
}) {
  return {
    building_id: locationBuildingId(selectedLocation.lat, selectedLocation.lng),
    lat: Number(selectedLocation.lat),
    lng: Number(selectedLocation.lng),
    sqm: Number(sqm),
    numberoffloors: Number(floors),
    yearbuilt: Number(yearBuilt),
    primaryspaceusage: primaryType,
    sub_primaryspaceusage: subType,
    steam: 0,
    chilledwater: 0,
    timestamp: hourlyIsoTimestamp(weather.timestamp),
    airTemperature: Number(weather.airTemperature),
    dewTemperature: Number(weather.dewTemperature),
    cloudCoverage: Number(weather.cloudCoverage),
    precipDepth1HR: Number(weather.precipDepth1HR),
    seaLvlPressure: Number(weather.seaLvlPressure),
    windDirection: Number(weather.windDirection ?? 180),
    // Backend weather carries both display km/h and exact model m/s. Manual
    // UI values have only km/h and retain the explicit conversion here.
    windSpeed: weather.windSpeedMps !== undefined
      ? Number(weather.windSpeedMps)
      : Number(weather.windSpeed) / 3.6,
    cons_lag1: Number(lag1),
    cons_lag24: Number(lag24),
    cons_lag168: Number(lag168),
    tariff_per_kwh: Number(tariff),
    site_timezone: weather.site_timezone || null,
  }
}


export function nextHourlyIsoTimestamp(now = new Date()) {
  const timestamp = new Date(now)
  if (Number.isNaN(timestamp.getTime())) {
    throw new Error('A valid forecast timestamp is required')
  }
  timestamp.setUTCMinutes(0, 0, 0)
  timestamp.setUTCHours(timestamp.getUTCHours() + 1)
  return timestamp.toISOString()
}


export function buildMonthlyForecastPayload({
  selectedLocation,
  primaryType,
  subType,
  sqm,
  floors,
  yearBuilt,
  tariff,
  lag1,
  lag24,
  lag168,
  weather,
}) {
  const arrays = [
    'hourly_air_temperature',
    'hourly_dew_temperature',
    'hourly_cloud_coverage',
    'hourly_precip',
    'hourly_sea_level_pressure',
    'hourly_wind_direction',
    'hourly_wind_speed',
  ]
  for (const name of arrays) {
    if (!Array.isArray(weather[name]) || weather[name].length !== 720) {
      throw new Error(`${name} must contain exactly 720 values`)
    }
  }

  return {
    building_id: locationBuildingId(selectedLocation.lat, selectedLocation.lng),
    lat: Number(selectedLocation.lat),
    lng: Number(selectedLocation.lng),
    sqm: Number(sqm),
    numberoffloors: Number(floors),
    yearbuilt: Number(yearBuilt),
    primaryspaceusage: primaryType,
    sub_primaryspaceusage: subType,
    steam: 0,
    chilledwater: 0,
    cons_lag1: Number(lag1),
    cons_lag24: Number(lag24),
    cons_lag168: Number(lag168),
    start_timestamp: weather.start_timestamp
      ? hourlyIsoTimestamp(weather.start_timestamp)
      : nextHourlyIsoTimestamp(),
    hourly_air_temperature: weather.hourly_air_temperature,
    hourly_dew_temperature: weather.hourly_dew_temperature,
    hourly_cloud_coverage: weather.hourly_cloud_coverage,
    hourly_precip: weather.hourly_precip,
    hourly_sea_level_pressure: weather.hourly_sea_level_pressure,
    hourly_wind_direction: weather.hourly_wind_direction,
    hourly_wind_speed: weather.hourly_wind_speed,
    tariff_per_kwh: Number(tariff),
    weather_source: weather.weather_source || 'manual_climatology',
    live_weather_hours: Number(weather.available_hours || 0),
    site_timezone: weather.site_timezone || null,
  }
}
