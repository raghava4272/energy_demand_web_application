export async function fetchCurrentWeather(lat, lng) {
  const url =
    `https://api.open-meteo.com/v1/forecast?latitude=${lat}&longitude=${lng}` +
    `&hourly=temperature_2m,dew_point_2m,cloud_cover,precipitation,` +
    `surface_pressure,wind_speed_10m,wind_direction_10m` +
    `&forecast_days=1&timezone=auto`

  const res = await fetch(url)
  if (!res.ok) throw new Error(`Open-Meteo returned ${res.status}`)
  const data = await res.json()

  const hourIndex = new Date().getHours()

  return {
    airTemperature: data.hourly.temperature_2m[hourIndex],
    dewTemperature: data.hourly.dew_point_2m[hourIndex],
    cloudCoverage: Math.round(data.hourly.cloud_cover[hourIndex] / 12.5),
    precipDepth1HR: data.hourly.precipitation[hourIndex],
    seaLvlPressure: data.hourly.surface_pressure[hourIndex],
    windSpeed: data.hourly.wind_speed_10m[hourIndex],
    windDirection: data.hourly.wind_direction_10m[hourIndex],
    timestamp: data.hourly.time[Math.min(hourIndex + 1, 23)],
  }
}
