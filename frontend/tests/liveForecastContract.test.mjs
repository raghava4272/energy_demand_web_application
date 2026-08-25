import test from 'node:test'
import assert from 'node:assert/strict'

import {
  buildLiveForecastPayload,
  buildMonthlyForecastPayload,
  hourlyIsoTimestamp,
  locationBuildingId,
} from '../src/services/forecast.js'


test('location coordinates produce the backend meter-history key', () => {
  assert.equal(locationBuildingId(51.5074, -0.1278), 'location:51.50740:-0.12780')
})


test('forecast timestamps are timezone-aware and hour-aligned', () => {
  assert.equal(
    hourlyIsoTimestamp('2026-08-25T11:25:45+05:30'),
    '2026-08-25T05:00:00.000Z',
  )
})


test('live payload preserves controls and converts displayed wind speed to m/s', () => {
  const payload = buildLiveForecastPayload({
    selectedLocation: { lat: 51.5074, lng: -0.1278 },
    primaryType: 'Office',
    subType: 'Administrative',
    sqm: '4500',
    floors: '6',
    yearBuilt: '1990',
    tariff: '0.23',
    lag1: '135',
    lag24: '138',
    lag168: '132',
    weather: {
      timestamp: '2026-08-25T12:00:00Z',
      airTemperature: 20,
      dewTemperature: 10,
      cloudCoverage: 3,
      precipDepth1HR: 0,
      seaLvlPressure: 1013,
      windDirection: 180,
      windSpeed: 10.8,
      site_timezone: 'Europe/London',
    },
  })

  assert.equal(payload.building_id, 'location:51.50740:-0.12780')
  assert.equal(payload.windSpeed, 3)
  assert.equal(payload.cons_lag168, 132)
  assert.equal(payload.tariff_per_kwh, 0.23)
  assert.equal(payload.site_timezone, 'Europe/London')
})


test('live payload uses the backend model wind value without converting it twice', () => {
  const payload = buildLiveForecastPayload({
    selectedLocation: { lat: 51.5074, lng: -0.1278 },
    primaryType: 'Office', subType: 'Administrative',
    sqm: '4500', floors: '6', yearBuilt: '1990', tariff: '0.23',
    lag1: '135', lag24: '138', lag168: '132',
    weather: {
      timestamp: '2026-08-25T12:00:00Z',
      airTemperature: 20, dewTemperature: 10, cloudCoverage: 3,
      precipDepth1HR: 0, seaLvlPressure: 1013, windDirection: 180,
      windSpeed: 17.64,
      windSpeedMps: 4.9,
    },
  })

  assert.equal(payload.windSpeed, 4.9)
})


test('monthly payload preserves 720-hour model arrays and source metadata', () => {
  const weather = {
    hourly_air_temperature: Array(720).fill(20),
    hourly_dew_temperature: Array(720).fill(10),
    hourly_cloud_coverage: Array(720).fill(3),
    hourly_precip: Array(720).fill(0),
    hourly_sea_level_pressure: Array(720).fill(1013),
    hourly_wind_direction: Array(720).fill(180),
    hourly_wind_speed: Array(720).fill(3),
    start_timestamp: '2026-08-25T12:00:00Z',
    weather_source: 'open_meteo_forecast_plus_diurnal_climatology',
    available_hours: 384,
    site_timezone: 'Europe/London',
  }
  const payload = buildMonthlyForecastPayload({
    selectedLocation: { lat: 51.5074, lng: -0.1278 },
    primaryType: 'Office', subType: 'Administrative',
    sqm: '4500', floors: '6', yearBuilt: '1990', tariff: '0.23',
    lag1: '135', lag24: '138', lag168: '132', weather,
  })

  assert.equal(payload.building_id, 'location:51.50740:-0.12780')
  assert.equal(payload.start_timestamp, '2026-08-25T12:00:00.000Z')
  assert.equal(payload.hourly_wind_speed.length, 720)
  assert.equal(payload.hourly_wind_speed[0], 3)
  assert.equal(payload.live_weather_hours, 384)
  assert.equal(payload.site_timezone, 'Europe/London')
})
