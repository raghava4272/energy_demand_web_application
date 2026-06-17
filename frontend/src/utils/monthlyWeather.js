export async function fetchMonthlyWeather(lat, lng) {
  const url =
    `https://api.open-meteo.com/v1/forecast` +
    `?latitude=${lat}&longitude=${lng}` +
    `&hourly=temperature_2m,dew_point_2m,cloud_cover,precipitation,` +
    `surface_pressure,wind_speed_10m,wind_direction_10m` +
    `&forecast_days=16&timezone=auto`

  const res = await fetch(url)
  if (!res.ok) throw new Error('Weather fetch failed')
  const data = await res.json()

  const h = data.hourly

  function extend(arr, target) {
    if (!arr || arr.length === 0) return Array(target).fill(0)
    // Clean nulls/undefined from source array
    const clean = arr.map(v => v ?? 0)
    const out = [...clean]
    while (out.length < target) {
      const needed = target - out.length
      const toCopy = clean.slice(0, Math.min(needed, clean.length))
      if (!toCopy || toCopy.length === 0) break
      out.push(...toCopy)
    }
    return out.slice(0, target)
  }

  return {
    hourly_air_temperature:    extend(h.temperature_2m,     720),
    hourly_dew_temperature:    extend(h.dew_point_2m,       720),
    hourly_cloud_coverage:     extend((h.cloud_cover || []).map(v => Math.round((v ?? 0) / 12.5)), 720),
    hourly_precip:             extend(h.precipitation,      720),
    hourly_sea_level_pressure: extend(h.surface_pressure,   720),
    hourly_wind_direction:     extend(h.wind_direction_10m, 720),
    hourly_wind_speed:         extend(h.wind_speed_10m,     720),
    available_hours: h.temperature_2m?.length || 0,
  }
}
