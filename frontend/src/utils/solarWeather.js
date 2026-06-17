export async function fetchSolarWeather(lat, lng) {
  const url =
    `https://api.open-meteo.com/v1/forecast` +
    `?latitude=${lat}&longitude=${lng}` +
    `&daily=shortwave_radiation_sum,temperature_2m_max,wind_speed_10m_max` +
    `&forecast_days=7&timezone=auto`

  const res = await fetch(url)
  if (!res.ok) throw new Error(`Open-Meteo returned ${res.status}`)
  const data = await res.json()

  const avg = (arr) => arr.reduce((a, b) => a + b, 0) / arr.length

  // Open-Meteo daily sums are in MJ/m² — convert to kWh/m² by dividing by 3.6
  const ghiArr  = data.daily.shortwave_radiation_sum.map((v) => v / 3.6)
  const tempArr = data.daily.temperature_2m_max
  const windArr = data.daily.wind_speed_10m_max

  // Estimate DNI/DHI from GHI when direct data unavailable
  const ghiAvg = avg(ghiArr)
  const dniAvg = ghiAvg * 0.55
  const dhiAvg = ghiAvg * 0.25

  return {
    ghi_kwh_per_m2:  parseFloat(ghiAvg.toFixed(2)),
    dni_kwh_per_m2:  parseFloat(dniAvg.toFixed(2)),
    dhi_kwh_per_m2:  parseFloat(dhiAvg.toFixed(2)),
    air_temperature: parseFloat(avg(tempArr).toFixed(1)),
    wind_speed:      parseFloat(avg(windArr).toFixed(1)),
  }
}
