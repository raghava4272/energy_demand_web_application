import { apiGet } from './apiClient'


export async function fetchCurrentWeather(lat, lng) {
  return apiGet(`/api/weather/current?lat=${lat}&lng=${lng}`)
}


export async function fetchMonthlyWeather(lat, lng) {
  return apiGet(`/api/weather/monthly?lat=${lat}&lng=${lng}`, { timeout: 30000 })
}


export async function fetchSolarWeather(lat, lng) {
  return apiGet(`/api/weather/solar?lat=${lat}&lng=${lng}`, { timeout: 30000 })
}
