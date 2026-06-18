import React, { useState, useEffect, useCallback, useMemo } from 'react'
import axios from 'axios'
import { format, parseISO } from 'date-fns'
import { fetchMonthlyWeather } from '../utils/monthlyWeather'
import { fetchSolarWeather } from '../utils/solarWeather'
import DailyBarChart from './DailyBarChart'
import HourlyLineChart from './HourlyLineChart'
import { calculateSolarDay, calculateNetGrid } from '../utils/solarCalc'

const API = 'http://localhost:8000'

// ── helpers ────────────────────────────────────────────────────────────────

function safeMax(arr) {
  if (!arr || arr.length === 0) return { value: 0, index: 0 }
  let idx = 0, max = arr[0]
  for (let i = 1; i < arr.length; i++) { if (arr[i] > max) { max = arr[i]; idx = i } }
  return { value: max, index: idx }
}

function safeMin(arr) {
  if (!arr || arr.length === 0) return { value: 0, index: 0 }
  let idx = 0, min = arr[0]
  for (let i = 1; i < arr.length; i++) { if (arr[i] < min) { min = arr[i]; idx = i } }
  return { value: min, index: idx }
}

function safeFormat(dateStr) {
  try { return format(parseISO(dateStr), 'MMM d') } catch { return '—' }
}

// ── error boundary (catches Recharts / child render errors) ────────────────

class ResultBoundary extends React.Component {
  constructor(props) { super(props); this.state = { error: null } }
  static getDerivedStateFromError(err) { return { error: err } }
  render() {
    if (this.state.error) {
      return (
        <div className="bg-red-50 border border-red-200 rounded-xl px-4 py-3 text-xs text-red-700">
          Could not display results — {this.state.error.message}
        </div>
      )
    }
    return this.props.children
  }
}

// ── main component ──────────────────────────────────────────────────────────

export default function NextMonthForecast({
  selectedLocation,
  sqm, floors, yearBuilt, primaryType, subType, tariff,
  lag1, lag24, lag168,
  onResult,
}) {
  const [monthWeather, setMonthWeather]   = useState(null)
  const [weatherLoading, setWeatherLoading] = useState(false)
  const [weatherError, setWeatherError]   = useState(null)
  const [manualOverride, setManualOverride] = useState(false)
  const [avgTemp, setAvgTemp] = useState('20')
  const [avgWind, setAvgWind] = useState('3')

  const [result, setResult]         = useState(null)
  const [forecasting, setForecasting] = useState(false)
  const [loadingStep, setLoadingStep] = useState(0) // 0=none, 1=weather, 2=model, 3=pricing
  const [forecastError, setForecastError] = useState(null)

  // ── weather fetch ──────────────────────────────────────────────────────

  const loadWeather = useCallback(async () => {
    if (!selectedLocation) return
    setWeatherLoading(true)
    setWeatherError(null)
    try {
      const w = await fetchMonthlyWeather(selectedLocation.lat, selectedLocation.lng)
      setMonthWeather(w)
      setManualOverride(false)
    } catch {
      setWeatherError('Could not fetch 16-day forecast. Enter average values manually.')
      setManualOverride(true)
    } finally {
      setWeatherLoading(false)
    }
  }, [selectedLocation])

  useEffect(() => { loadWeather() }, [loadWeather])

  // ── derived weather summary ────────────────────────────────────────────

  const avgTempDisplay = monthWeather
    ? (monthWeather.hourly_air_temperature.slice(0, 384).reduce((a, b) => a + b, 0) / 384).toFixed(1)
    : null
  const avgWindDisplay = monthWeather
    ? (monthWeather.hourly_wind_speed.slice(0, 384).reduce((a, b) => a + b, 0) / 384).toFixed(1)
    : null
  const rainyDays = monthWeather
    ? Math.round(monthWeather.hourly_precip.slice(0, 384).filter(v => v > 0).length / 24)
    : null

  // ── parsed numerics ────────────────────────────────────────────────────

  const sqmNum    = parseFloat(sqm)    || 0
  const floorsNum = parseFloat(floors) || 1
  const yearNum   = parseInt(yearBuilt) || 1990
  const lag1Num   = parseFloat(lag1)   || 0
  const lag24Num  = parseFloat(lag24)  || 0
  const lag168Num = parseFloat(lag168) || 0
  const tariffNum = parseFloat(tariff) || 0.12

  // ── result stats (useMemo — never setState during render) ──────────────

  const resultStats = useMemo(() => {
    if (!result) return null
    try {
      const peak  = safeMax(result.daily_kwh)
      const cheap = safeMin(result.daily_kwh)
      const expectedMax = lag1Num > 0 ? lag1Num * 24 * 30 * 10 : null
      return {
        showWarning: expectedMax !== null && result.total_monthly_kwh > expectedMax,
        maxDateStr:  safeFormat(result.daily_dates?.[peak.index]),
        minDateStr:  safeFormat(result.daily_dates?.[cheap.index]),
        maxCost:     (result.daily_cost?.[peak.index]  ?? 0).toFixed(2),
        minCost:     (result.daily_cost?.[cheap.index] ?? 0).toFixed(2),
      }
    } catch {
      return null
    }
  }, [result, lag1Num])

  // ── sampled hourly data (180 pts instead of 720) ───────────────────────

  const sampledHourly = useMemo(() => {
    if (!result) return { predictions: [], timestamps: [] }
    return {
      predictions: result.hourly_predictions.filter((_, i) => i % 4 === 0),
      timestamps:  result.hourly_timestamps.filter((_, i) => i % 4 === 0),
    }
  }, [result])

  // ── manual weather arrays ──────────────────────────────────────────────

  function buildManualArrays() {
    const temp = parseFloat(avgTemp) || 20
    const wind = parseFloat(avgWind) || 3
    return {
      hourly_air_temperature:    Array(720).fill(temp),
      hourly_dew_temperature:    Array(720).fill(temp - 5),
      hourly_cloud_coverage:     Array(720).fill(3),
      hourly_precip:             Array(720).fill(0),
      hourly_sea_level_pressure: Array(720).fill(1013),
      hourly_wind_direction:     Array(720).fill(180),
      hourly_wind_speed:         Array(720).fill(wind),
    }
  }

  // ── forecast gate ──────────────────────────────────────────────────────

  const canForecast = !!(
    sqmNum > 0 && primaryType && subType &&
    lag1 !== '' && lag24 !== '' && lag168 !== '' &&
    (monthWeather || manualOverride) &&
    !forecasting
  )

  // Debug: log what's blocking the forecast
  if (!canForecast && typeof window !== 'undefined') {
    const blocks = []
    if (sqmNum <= 0) blocks.push('sqm')
    if (!primaryType) blocks.push('primaryType')
    if (!subType) blocks.push('subType')
    if (lag1 === '') blocks.push('lag1')
    if (lag24 === '') blocks.push('lag24')
    if (lag168 === '') blocks.push('lag168')
    if (!monthWeather && !manualOverride) blocks.push('weather')
    if (forecasting) blocks.push('forecasting')
    if (blocks.length > 0 && Math.random() < 0.01) {
      console.debug('[NextMonthForecast] Button disabled — missing:', blocks.join(', '))
    }
  }

  // ── run forecast ───────────────────────────────────────────────────────

  const runMonthlyForecast = async () => {
    if (!canForecast) return
    setForecasting(true)
    setLoadingStep(1)
    setForecastError(null)
    setResult(null)
    try {
      // Step 1: Prepare weather data
      const weatherArrays = manualOverride ? buildManualArrays() : monthWeather
      const startTs = new Date()
      startTs.setMinutes(0, 0, 0)

      const payload = {
        sqm: sqmNum, numberoffloors: floorsNum, yearbuilt: yearNum,
        primaryspaceusage: primaryType, sub_primaryspaceusage: subType,
        steam: 0, chilledwater: 0,
        cons_lag1: lag1Num, cons_lag24: lag24Num, cons_lag168: lag168Num,
        start_timestamp: startTs.toISOString().slice(0, 19),
        hourly_air_temperature:    weatherArrays.hourly_air_temperature,
        hourly_dew_temperature:    weatherArrays.hourly_dew_temperature,
        hourly_cloud_coverage:     weatherArrays.hourly_cloud_coverage,
        hourly_precip:             weatherArrays.hourly_precip,
        hourly_sea_level_pressure: weatherArrays.hourly_sea_level_pressure,
        hourly_wind_direction:     weatherArrays.hourly_wind_direction,
        hourly_wind_speed:         weatherArrays.hourly_wind_speed,
        tariff_per_kwh: tariffNum,
      }

      // Step 2: Send to model & fetch solar data in parallel
      setLoadingStep(2)
      console.debug('[NextMonthForecast] Sending payload:', { ...payload, hourly_air_temperature: `[${payload.hourly_air_temperature.length} values]` })

      const [resp, solarData] = await Promise.all([
        axios.post(`${API}/api/forecast/monthly`, payload, { timeout: 120000 }),
        fetchSolarWeather(selectedLocation.lat, selectedLocation.lng).catch(() => null),
      ])

      console.debug('[NextMonthForecast] Got response:', resp.data)

      // Step 3: Calculate solar for each day
      setLoadingStep(3)
      let solarResult = null

      if (solarData) {
        try {
          // Extend solar data to 30 days (same as weather)
          function extendSolarArray(arr, target) {
            const out = [...arr]
            while (out.length < target) {
              const needed = target - out.length
              out.push(...arr.slice(0, Math.min(needed, arr.length)))
            }
            return out.slice(0, target)
          }

          const daily_ghi = extendSolarArray([solarData.ghi_kwh_per_m2], 30)
          const daily_temp = extendSolarArray([solarData.air_temperature], 30)
          const daily_wind = extendSolarArray([solarData.wind_speed], 30)

          // Calculate daily solar generation
          const daily_solar_kwh = []
          let total_solar_kwh = 0

          for (let day = 0; day < 30; day++) {
            const dayData = calculateSolarDay(
              daily_ghi[day],
              daily_temp[day],
              daily_wind[day],
              sqmNum,
              floorsNum
            )
            daily_solar_kwh.push(dayData.solar_kwh)
            total_solar_kwh += dayData.solar_kwh
          }

          // Calculate net grid and costs for each day
          const daily_net_grid = resp.data.daily_kwh.map((demand, i) =>
            Math.max(demand - daily_solar_kwh[i], 0)
          )
          const daily_solar_cost = daily_solar_kwh.map(kwh => kwh * tariffNum)
          const daily_net_grid_cost = daily_net_grid.map(kwh => kwh * tariffNum)

          const total_demand = resp.data.total_monthly_kwh
          const total_net_grid = daily_net_grid.reduce((a, b) => a + b, 0)
          const total_solar_savings = total_solar_kwh * tariffNum
          const total_net_cost = total_net_grid * tariffNum

          solarResult = {
            daily_solar_kwh,
            daily_net_grid,
            daily_solar_cost,
            daily_net_grid_cost,
            total_solar_kwh: parseFloat(total_solar_kwh.toFixed(1)),
            total_net_grid: parseFloat(total_net_grid.toFixed(1)),
            total_solar_savings: parseFloat(total_solar_savings.toFixed(2)),
            total_net_cost: parseFloat(total_net_cost.toFixed(2)),
            solar_coverage_pct: total_demand > 0 ? parseFloat(((total_solar_kwh / total_demand) * 100).toFixed(1)) : 0,
          }
        } catch (e) {
          console.error('[NextMonthForecast] Solar calc failed:', e)
        }
      }

      await new Promise(resolve => setTimeout(resolve, 300))

      setResult(resp.data)
      setLoadingStep(0)
      if (onResult) onResult({ type: 'month', data: resp.data, solar: solarResult })
    } catch (err) {
      let errorMsg = 'Monthly forecast failed. Check your inputs.'
      try {
        if (err.response?.data?.detail && typeof err.response.data.detail === 'string') {
          errorMsg = err.response.data.detail
        } else if (Array.isArray(err.response?.data)) {
          // Pydantic validation errors — convert to readable string
          errorMsg = err.response.data.map(e => `${e.loc?.join('.')}: ${e.msg}`).join('; ')
        } else if (typeof err.response?.data === 'object' && err.response?.data) {
          errorMsg = JSON.stringify(err.response.data)
        } else if (err.message) {
          errorMsg = err.message
        }
      } catch (_) {
        errorMsg = 'Monthly forecast failed. Check your inputs.'
      }
      console.error('[NextMonthForecast] Error:', err.response?.data || err.message)
      setForecastError(errorMsg)
    } finally {
      setForecasting(false)
      setLoadingStep(0)
    }
  }

  // ── shared input class ─────────────────────────────────────────────────

  const inputCls = 'w-full px-3 py-2 text-sm border border-slate-200 rounded-lg outline-none bg-white focus:ring-2 focus:ring-blue-500 focus:border-transparent transition'

  // ── render ─────────────────────────────────────────────────────────────

  return (
    <div className="space-y-3">

      {/* Loading modal */}
      {forecasting && (
        <div className="fixed inset-0 bg-black/30 backdrop-blur-sm flex items-center justify-center z-50">
          <div className="bg-white rounded-2xl shadow-2xl p-8 max-w-sm w-11/12">
            <h3 className="text-lg font-bold text-slate-800 mb-6 text-center">Generating Monthly Forecast</h3>

            <div className="space-y-4">
              {/* Step 1: Weather */}
              <div className="flex items-center gap-3">
                <div className={`w-8 h-8 rounded-full flex items-center justify-center text-white text-sm font-bold transition-all ${
                  loadingStep >= 1 ? 'bg-blue-600' : 'bg-slate-300'
                }`}>
                  {loadingStep > 1 ? '✓' : '1'}
                </div>
                <div className="flex-1">
                  <p className="text-sm font-medium text-slate-700">Fetching Weather Data</p>
                  <p className="text-xs text-slate-500">16-day forecast from Open-Meteo</p>
                </div>
                {loadingStep === 1 && <svg className="animate-spin w-5 h-5 text-blue-600" viewBox="0 0 24 24" fill="none"><circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/><path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/></svg>}
              </div>

              {/* Step 2: Model */}
              <div className="flex items-center gap-3">
                <div className={`w-8 h-8 rounded-full flex items-center justify-center text-white text-sm font-bold transition-all ${
                  loadingStep >= 2 ? 'bg-blue-600' : 'bg-slate-300'
                }`}>
                  {loadingStep > 2 ? '✓' : '2'}
                </div>
                <div className="flex-1">
                  <p className="text-sm font-medium text-slate-700">Running XGBoost Model</p>
                  <p className="text-xs text-slate-500">720-hour autoregressive rollout</p>
                </div>
                {loadingStep === 2 && <svg className="animate-spin w-5 h-5 text-blue-600" viewBox="0 0 24 24" fill="none"><circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/><path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/></svg>}
              </div>

              {/* Step 3: Pricing */}
              <div className="flex items-center gap-3">
                <div className={`w-8 h-8 rounded-full flex items-center justify-center text-white text-sm font-bold transition-all ${
                  loadingStep >= 3 ? 'bg-blue-600' : 'bg-slate-300'
                }`}>
                  {loadingStep > 3 ? '✓' : '3'}
                </div>
                <div className="flex-1">
                  <p className="text-sm font-medium text-slate-700">Calculating Energy Costs</p>
                  <p className="text-xs text-slate-500">Using your tariff: ${tariffNum}/kWh</p>
                </div>
                {loadingStep === 3 && <svg className="animate-spin w-5 h-5 text-blue-600" viewBox="0 0 24 24" fill="none"><circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/><path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/></svg>}
              </div>
            </div>

            <div className="mt-6 pt-4 border-t border-slate-200">
              <div className="w-full h-1.5 bg-slate-200 rounded-full overflow-hidden">
                <div className={`h-full bg-blue-600 transition-all duration-300 ${
                  loadingStep === 0 ? 'w-0' : loadingStep === 1 ? 'w-1/3' : loadingStep === 2 ? 'w-2/3' : 'w-full'
                }`}/>
              </div>
              <p className="text-xs text-slate-500 text-center mt-2">This may take up to 30 seconds...</p>
            </div>
          </div>
        </div>
      )}

      {/* Shared inputs summary */}
      {(sqmNum > 0 || primaryType) && (
        <div className="bg-slate-50 border border-slate-200 rounded-xl px-4 py-2.5 text-xs text-slate-600">
          <div className="flex flex-wrap items-center justify-between gap-1">
            <span>
              {sqmNum > 0 && `${sqmNum.toLocaleString()} m²`}
              {floorsNum > 1 && ` · ${floorsNum} floors`}
              {primaryType && ` · ${primaryType}`}
            </span>
            <span className="text-slate-400">
              lag1: {lag1Num} · lag24: {lag24Num} · lag168: {lag168Num} kWh
            </span>
          </div>
          {(lag1Num === 0 || lag24Num === 0 || lag168Num === 0) && (
            <p className="mt-1 text-amber-600">⚠ Some lag readings are 0 — forecast accuracy may be reduced</p>
          )}
        </div>
      )}

      {/* 16-day weather card */}
      <div className="rounded-xl border border-sky-200 bg-sky-50/40">
        <div className="flex items-center gap-2 px-4 py-2.5 border-b border-sky-200">
          <span className="text-sm font-semibold text-sky-700">16-Day Weather Forecast</span>
          {!weatherLoading && monthWeather && !manualOverride && (
            <span className="text-[10px] bg-emerald-100 text-emerald-700 font-bold px-1.5 py-0.5 rounded-full">Live</span>
          )}
        </div>
        <div className="px-4 py-3">
          {weatherLoading && (
            <div className="flex items-center gap-2 text-xs text-slate-500">
              <svg className="animate-spin w-3 h-3" viewBox="0 0 24 24" fill="none">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/>
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/>
              </svg>
              Fetching 16-day forecast...
            </div>
          )}
          {!weatherLoading && monthWeather && !manualOverride && (
            <div className="space-y-2">
              <p className="text-xs text-sky-600">16-day forecast fetched · extended to 30 days for monthly prediction</p>
              <div className="grid grid-cols-3 gap-2 text-xs text-sky-800">
                <span>🌡 Avg {avgTempDisplay}°C</span>
                <span>💨 Avg {avgWindDisplay} m/s</span>
                <span>🌧 ~{rainyDays} rainy days</span>
              </div>
              <div className="flex gap-3">
                <button onClick={() => setManualOverride(true)} className="text-xs text-slate-400 underline hover:text-slate-600">
                  Override manually
                </button>
                <button onClick={loadWeather} className="text-xs text-sky-500 underline hover:text-sky-700">
                  Refresh
                </button>
              </div>
            </div>
          )}
          {!weatherLoading && (manualOverride || weatherError) && (
            <div className="space-y-2">
              {weatherError && <p className="text-xs text-amber-600">{weatherError}</p>}
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-xs font-medium text-slate-500 mb-1">Avg. Temperature (°C)</label>
                  <input type="number" value={avgTemp} step="0.5" onChange={e => setAvgTemp(e.target.value)} className={inputCls} />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-500 mb-1">Avg. Wind Speed (m/s)</label>
                  <input type="number" value={avgWind} step="0.1" min="0" onChange={e => setAvgWind(e.target.value)} className={inputCls} />
                </div>
              </div>
              {monthWeather && (
                <button onClick={() => setManualOverride(false)} className="text-xs text-sky-500 underline hover:text-sky-700">
                  Use auto-fetched weather instead
                </button>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Forecast error */}
      {forecastError && (
        <div className="bg-red-50 border border-red-200 rounded-xl px-4 py-3 text-xs text-red-700">
          {typeof forecastError === 'string' ? forecastError : (Array.isArray(forecastError) ? JSON.stringify(forecastError) : 'Forecast failed')}
        </div>
      )}

      {/* Forecast button */}
      <button
        onClick={runMonthlyForecast}
        disabled={!canForecast}
        className={`w-full py-3 px-4 rounded-xl text-sm font-bold transition-all ${
          canForecast
            ? 'bg-blue-600 text-white hover:bg-blue-700 active:scale-95 shadow-lg shadow-blue-200'
            : 'bg-slate-100 text-slate-400 cursor-not-allowed'
        }`}
      >
        {forecasting ? (
          <span className="flex items-center justify-center gap-2">
            <svg className="animate-spin w-4 h-4" viewBox="0 0 24 24" fill="none">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/>
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/>
            </svg>
            Running 720-step autoregressive rollout...
          </span>
        ) : 'Forecast next 30 days'}
      </button>

      {!canForecast && !forecasting && (
        <div className="text-xs text-slate-400 text-center space-y-1">
          <p>Complete to forecast:</p>
          <p>
            {!sqmNum && '• Floor area'}
            {!primaryType && ' • Building type'}
            {!subType && ' • Sub-type'}
            {lag1 === '' && ' • Lag1'}
            {lag24 === '' && ' • Lag24'}
            {lag168 === '' && ' • Lag168'}
            {!monthWeather && !manualOverride && ' • Weather'}
          </p>
        </div>
      )}

      {/* Results — wrapped in ErrorBoundary so a child crash shows a message, not blank */}
      {result && resultStats && (
        <ResultBoundary key={result.peak_hour_timestamp}>
          <div className="space-y-3 mt-1">

            {resultStats.showWarning && (
              <div className="bg-amber-50 border border-amber-200 rounded-xl px-4 py-3 text-xs text-amber-700">
                ⚠ This estimate is much higher than expected — check your meter readings
              </div>
            )}

            {/* Summary cards */}
            <div className="grid grid-cols-2 gap-2">
              {[
                { label: 'Total Monthly', value: result.total_monthly_kwh.toLocaleString(undefined, { maximumFractionDigits: 0 }), unit: 'kWh' },
                { label: 'Avg. Daily',    value: result.avg_daily_kwh.toFixed(1),                unit: 'kWh/day' },
                { label: 'Peak Hour',     value: result.peak_hour_kwh.toFixed(2),                unit: 'kWh' },
                { label: 'Monthly Cost',  value: `$${result.estimated_monthly_cost.toFixed(2)}`, unit: '' },
              ].map(({ label, value, unit }) => (
                <div key={label} className="bg-white border border-slate-200 rounded-xl px-3 py-2.5 text-center">
                  <p className="text-[10px] text-slate-400 font-medium uppercase tracking-wide">{label}</p>
                  <p className="text-lg font-bold text-slate-800">{value}</p>
                  {unit && <p className="text-[10px] text-slate-400">{unit}</p>}
                </div>
              ))}
            </div>

            {/* Daily bar chart */}
            <div className="bg-white border border-slate-200 rounded-xl px-4 py-3">
              <p className="text-xs font-semibold text-slate-600 mb-2">Daily energy consumption — next 30 days</p>
              <DailyBarChart
                dailyKwh={result.daily_kwh}
                dailyDates={result.daily_dates}
                dailyCost={result.daily_cost}
              />
            </div>

            {/* Hourly line chart — collapsed by default, sampled to 180 pts */}
            <div className="bg-white border border-slate-200 rounded-xl px-4 py-3">
              <HourlyLineChart
                hourlyPredictions={sampledHourly.predictions}
                hourlyTimestamps={sampledHourly.timestamps}
              />
            </div>

            {/* Cost breakdown */}
            <div className="bg-white border border-slate-200 rounded-xl px-4 py-3 space-y-1.5">
              <p className="text-xs font-semibold text-slate-600 mb-1">Cost Breakdown</p>
              {[
                { label: 'Monthly cost estimate', value: `$${result.estimated_monthly_cost.toFixed(2)}`,       cls: 'text-slate-700' },
                { label: 'Avg. daily cost',       value: `$${result.estimated_daily_avg_cost.toFixed(2)}/day`, cls: 'text-slate-700' },
                { label: 'Most expensive day',    value: `${resultStats.maxDateStr} — $${resultStats.maxCost}`, cls: 'text-red-600' },
                { label: 'Cheapest day',          value: `${resultStats.minDateStr} — $${resultStats.minCost}`, cls: 'text-emerald-600' },
              ].map(({ label, value, cls }) => (
                <div key={label} className="flex justify-between text-xs">
                  <span className="text-slate-500">{label}</span>
                  <span className={`font-semibold ${cls}`}>{value}</span>
                </div>
              ))}
            </div>

            {/* Attribution */}
            <div className="text-[10px] text-slate-400 text-center space-y-0.5 pb-1">
              <p>{result.model}</p>
              <p>Weather: Open-Meteo 16-day forecast, extended cyclically to 30 days</p>
            </div>

          </div>
        </ResultBoundary>
      )}
    </div>
  )
}
