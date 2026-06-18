import React, { useState, useEffect, useCallback } from 'react'
import axios from 'axios'
import { ChevronDownIcon } from '@heroicons/react/24/solid'
import LagReadings from '../components/LagReadings'
import ForecastResult from '../components/ForecastResult'
import NextMonthForecast from '../components/NextMonthForecast'
import { fetchCurrentWeather } from '../utils/weatherLive'
import { fetchSolarWeather } from '../utils/solarWeather'
import { calculateSolarHour, calculateNetGrid } from '../utils/solarCalc'

const API = 'http://localhost:8000'

const LIVE_SUBTYPES = {
  'Education': ['Classroom', 'College', 'Dormitory', 'Laboratory', 'Library', 'Preschool', 'Religious'],
  'Entertainment/public assembly': ['Arena', 'Convention', 'Entertainment', 'Movie Theater', 'Museum', 'Performance', 'Sports', 'Stadium'],
  'Food sales and service': ['Bar', 'Fast food', 'Food retail', 'Restaurant'],
  'Healthcare': ['Clinic', 'Hospital', 'Nursing', 'Outpatient'],
  'Lodging/residential': ['Hotel', 'Multifamily', 'Senior'],
  'Manufacturing/industrial': ['Assembly', 'Distribution', 'Factory', 'Industrial', 'Warehouse'],
  'Mixed use': ['Mixed'],
  'Nonenergy': ['None'],
  'Office': ['Administrative', 'Bank', 'Courthouse', 'Government', 'Post office', 'Public safety'],
  'Other': ['Other'],
  'Parking': ['None'],
  'Public assembly': ['Assembly hall', 'Community center', 'Courthouse', 'Place of worship', 'Recreation'],
  'Retail': ['Retail store', 'Strip mall'],
  'Services': ['Auto', 'Laundry', 'Personal services', 'Repair'],
  'Technology/science': ['Data center', 'Laboratory/R&D', 'Technology'],
  'Warehouse/storage': ['Cold storage', 'Self storage', 'Warehouse'],
}
const PRIMARY_TYPES = Object.keys(LIVE_SUBTYPES)

function SectionCard({ number, title, complete, active, children }) {
  return (
    <div className={`rounded-xl border transition-all mb-3 ${
      complete ? 'border-emerald-200 bg-emerald-50/30'
      : active  ? 'border-blue-200 bg-blue-50/20'
      : 'border-slate-100 bg-slate-50/50'
    }`}>
      <div className="flex items-center gap-2 px-4 py-3 border-b border-inherit">
        <div className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold ${
          complete ? 'bg-emerald-500 text-white'
          : active  ? 'bg-blue-500 text-white'
          : 'bg-slate-200 text-slate-500'
        }`}>{complete ? '✓' : number}</div>
        <span className={`text-sm font-semibold ${
          complete ? 'text-emerald-700' : active ? 'text-blue-700' : 'text-slate-500'
        }`}>{title}</span>
      </div>
      <div className="px-4 py-3">{children}</div>
    </div>
  )
}

export default function LiveForecastPage({ selectedLocation, initialBuilding, onResult }) {
  const inputClass = 'w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none transition bg-white'
  const selectClass = 'w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none transition bg-white appearance-none'

  // Tab toggle
  const [activeTab, setActiveTab] = useState('hour')

  // Building state — pre-populate from Model A if available
  const [primaryType, setPrimaryType] = useState(initialBuilding?.primaryType || '')
  const [subType, setSubType] = useState('')
  const [sqm, setSqm] = useState(initialBuilding?.sqm ? String(initialBuilding.sqm) : '')
  const [floors, setFloors] = useState(initialBuilding?.floors ? String(initialBuilding.floors) : '')
  const [yearBuilt, setYearBuilt] = useState(initialBuilding?.yearBuilt ? String(initialBuilding.yearBuilt) : '')
  const [tariff, setTariff] = useState(initialBuilding?.tariff ? String(initialBuilding.tariff) : '0.12')
  const [currency, setCurrency] = useState(initialBuilding?.currency || '$')
  const [tariffLoading, setTariffLoading] = useState(false)
  const [tariffSource, setTariffSource] = useState(null)

  // Lag readings
  const [lag1, setLag1] = useState('')
  const [lag24, setLag24] = useState('')
  const [lag168, setLag168] = useState('')

  // Weather state
  const [weather, setWeather] = useState(null)
  const [weatherLoading, setWeatherLoading] = useState(false)
  const [weatherError, setWeatherError] = useState(null)
  const [overrideActive, setOverrideActive] = useState(false)
  const [manualWeather, setManualWeather] = useState({
    airTemperature: 20, dewTemperature: 10, windSpeed: 3,
    cloudCoverage: 3, precipDepth1HR: 0, seaLvlPressure: 1013, windDirection: 180,
    timestamp: new Date().toISOString().slice(0, 16),
  })

  // Forecast state
  const [result, setResult] = useState(null)
  const [forecasting, setForecasting] = useState(false)
  const [forecastError, setForecastError] = useState(null)

  const fetchEnergyPrice = useCallback(async () => {
    if (!selectedLocation) return
    setTariffLoading(true)
    try {
      const resp = await fetch(`http://localhost:8000/api/energy-price?lat=${selectedLocation.lat}&lng=${selectedLocation.lng}`)
      if (!resp.ok) return
      const data = await resp.json()
      setTariff(String(data.tariff_per_kwh))
      setTariffSource(data.source)
    } catch {
      // silent — keep current tariff
    } finally {
      setTariffLoading(false)
    }
  }, [selectedLocation])

  useEffect(() => { fetchEnergyPrice() }, [fetchEnergyPrice])

  const loadWeather = useCallback(async () => {
    if (!selectedLocation) return
    setWeatherLoading(true)
    setWeatherError(null)
    try {
      const w = await fetchCurrentWeather(selectedLocation.lat, selectedLocation.lng)
      setWeather(w)
    } catch (err) {
      setWeatherError('Could not fetch live weather. Enter values manually.')
      setOverrideActive(true)
    } finally {
      setWeatherLoading(false)
    }
  }, [selectedLocation])

  useEffect(() => {
    loadWeather()
  }, [loadWeather])

  const activeWeather = overrideActive ? manualWeather : weather

  // Validation
  const sqmNum = parseFloat(sqm)
  const floorsNum = parseFloat(floors)
  const yearNum = parseInt(yearBuilt)

  const sec1Complete = !!(primaryType && subType)
  const sec2Complete = !!(sqm && sqmNum > 0 && floors && floorsNum >= 1 && yearBuilt && yearNum >= 1800)
  const lag1Num = parseFloat(lag1) || 0
  const lag24Num = parseFloat(lag24) || 0
  const lag168Num = parseFloat(lag168) || 0
  const sec3Complete = lag1 !== '' && lag24 !== '' && lag168 !== ''
  const sec4Complete = !!(activeWeather && activeWeather.airTemperature !== undefined)

  const canForecast = sec1Complete && sec2Complete && sec3Complete && sec4Complete && !forecasting

  const runForecast = async () => {
    if (!canForecast) return
    setForecasting(true)
    setForecastError(null)
    try {
      const w = activeWeather
      const tariffNum = parseFloat(tariff) || 0.12

      // Forecast demand
      const payload = {
        sqm: sqmNum,
        numberoffloors: floorsNum,
        yearbuilt: yearNum,
        primaryspaceusage: primaryType,
        sub_primaryspaceusage: subType,
        timestamp: w.timestamp,
        airTemperature: w.airTemperature,
        dewTemperature: w.dewTemperature,
        cloudCoverage: w.cloudCoverage,
        precipDepth1HR: w.precipDepth1HR,
        seaLvlPressure: w.seaLvlPressure,
        windDirection: w.windDirection,
        windSpeed: w.windSpeed,
        cons_lag1: lag1Num,
        cons_lag24: lag24Num,
        cons_lag168: lag168Num,
        tariff_per_kwh: tariffNum,
      }

      // Fetch forecast + solar data in parallel
      const [forecastResp, solarData] = await Promise.all([
        axios.post(`${API}/api/forecast/live`, payload, { timeout: 30000 }),
        fetchSolarWeather(selectedLocation.lat, selectedLocation.lng).catch(() => null),
      ])

      const forecastResult = forecastResp.data
      let solarResult = null

      // Calculate solar if we have irradiance data
      if (solarData) {
        try {
          const solarCalc = calculateSolarHour(
            solarData.ghi_kwh_per_m2,
            solarData.dni_kwh_per_m2,
            solarData.dhi_kwh_per_m2,
            solarData.air_temperature,
            solarData.wind_speed,
            sqmNum,
            floorsNum
          )

          const gridCalc = calculateNetGrid(
            forecastResult.predicted_kwh,
            solarCalc.solar_kwh,
            tariffNum
          )

          solarResult = {
            solar_kwh: solarCalc.solar_kwh,
            efficiency_pct: solarCalc.efficiency_pct,
            cell_temperature_c: solarCalc.cell_temperature_c,
            ...gridCalc,
          }
        } catch (e) {
          console.error('[LiveForecast] Solar calc failed:', e)
        }
      }

      setResult(forecastResult)
      if (onResult) onResult({ type: 'hour', data: forecastResult, solar: solarResult })
    } catch (err) {
      const detail = err.response?.data?.detail
      setForecastError(detail || 'Forecast failed. Please check your inputs and try again.')
    } finally {
      setForecasting(false)
    }
  }

  const handleRefresh = async () => {
    await loadWeather()
    if (canForecast) runForecast()
  }

  if (!selectedLocation) {
    return (
      <div className="p-6 text-center">
        <p className="text-4xl mb-3">📍</p>
        <p className="text-sm font-semibold text-slate-600">Select a location on the map first</p>
        <p className="text-xs text-slate-400 mt-1">Live weather will be fetched automatically</p>
      </div>
    )
  }

  return (
    <div className="p-4">
      {/* Tab toggle */}
      <div className="flex gap-1 bg-slate-100 p-1 rounded-xl mb-4">
        {[
          { id: 'hour',  label: 'Next Hour' },
          { id: 'month', label: 'Next Month' },
        ].map(({ id, label }) => (
          <button
            key={id}
            onClick={() => setActiveTab(id)}
            className={`flex-1 py-1.5 px-3 rounded-lg text-sm font-semibold transition-all ${
              activeTab === id
                ? 'bg-white text-slate-800 shadow-sm'
                : 'text-slate-500 hover:text-slate-700'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {/* Section 1 — Building type */}
      <SectionCard number="1" title="Building Type" complete={sec1Complete} active={!sec1Complete}>
        <div className="space-y-3">
          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">Primary Type *</label>
            <div className="relative">
              <select
                value={primaryType}
                onChange={(e) => { setPrimaryType(e.target.value); setSubType('') }}
                className={selectClass}
              >
                <option value="">Select type...</option>
                {PRIMARY_TYPES.map(t => <option key={t} value={t}>{t}</option>)}
              </select>
              <ChevronDownIcon className="absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400 pointer-events-none" />
            </div>
          </div>
          {primaryType && (
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">Sub Type *</label>
              <div className="relative">
                <select value={subType} onChange={(e) => setSubType(e.target.value)} className={selectClass}>
                  <option value="">Select sub type...</option>
                  {(LIVE_SUBTYPES[primaryType] || []).map(t => <option key={t} value={t}>{t}</option>)}
                </select>
                <ChevronDownIcon className="absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400 pointer-events-none" />
              </div>
            </div>
          )}
        </div>
      </SectionCard>

      {/* Section 2 — Building details */}
      <SectionCard number="2" title="Building Details" complete={sec2Complete} active={sec1Complete && !sec2Complete}>
        <div className="space-y-3">
          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">Floor Area (m²) *</label>
            <input
              type="number" value={sqm} min="1" placeholder="e.g. 2500"
              onChange={(e) => setSqm(e.target.value)}
              className={inputClass}
            />
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">Floors *</label>
              <input
                type="number" value={floors} min="1" placeholder="e.g. 5"
                onChange={(e) => setFloors(e.target.value)}
                className={inputClass}
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">Year Built *</label>
              <input
                type="number" value={yearBuilt} min="1800" max="2024" placeholder="e.g. 1990"
                onChange={(e) => setYearBuilt(e.target.value)}
                className={inputClass}
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1 flex items-center gap-1.5">
                Tariff ($/kWh)
                {tariffLoading && (
                  <svg className="animate-spin w-3 h-3 text-slate-400" viewBox="0 0 24 24" fill="none">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/>
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/>
                  </svg>
                )}
                {!tariffLoading && tariffSource === 'electricity_maps' && (
                  <span className="bg-emerald-100 text-emerald-700 text-[10px] font-bold px-1.5 py-0.5 rounded-full leading-none">Live</span>
                )}
                {!tariffLoading && tariffSource === 'static_fallback' && (
                  <span className="bg-amber-100 text-amber-700 text-[10px] font-bold px-1.5 py-0.5 rounded-full leading-none">Est.</span>
                )}
              </label>
              <input
                type="number" value={tariff} min="0" step="0.01" placeholder="0.12"
                onChange={(e) => { setTariff(e.target.value); setTariffSource(null) }}
                className={inputClass}
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">Currency</label>
              <input
                type="text" value={currency} maxLength={3} placeholder="$"
                onChange={(e) => setCurrency(e.target.value)}
                className={inputClass}
              />
            </div>
          </div>
        </div>
      </SectionCard>

      {/* Section 3 — Lag readings */}
      <SectionCard number="3" title="Recent Meter Readings" complete={sec3Complete} active={sec2Complete && !sec3Complete}>
        <LagReadings
          lag1={lag1} lag24={lag24} lag168={lag168}
          setLag1={setLag1} setLag24={setLag24} setLag168={setLag168}
        />
      </SectionCard>

      {activeTab === 'hour' && (<>
      {/* Section 4 — Weather */}
      <SectionCard number="4" title="Weather for Target Hour" complete={sec4Complete} active={sec3Complete && !sec4Complete}>
        {weatherLoading && (
          <div className="flex items-center gap-2 text-xs text-slate-500">
            <svg className="animate-spin w-3 h-3" viewBox="0 0 24 24" fill="none">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/>
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/>
            </svg>
            Fetching live weather...
          </div>
        )}

        {!weatherLoading && weather && !overrideActive && (
          <div className="space-y-3">
            <div className="bg-sky-50 border border-sky-200 rounded-lg px-3 py-2.5">
              <p className="text-xs font-semibold text-sky-700 mb-1.5">
                Weather fetched for {selectedLocation.lat.toFixed(3)}, {selectedLocation.lng.toFixed(3)}
              </p>
              <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-xs text-sky-800">
                <span>🌡 {weather.airTemperature?.toFixed(1)}°C</span>
                <span>💧 Dew {weather.dewTemperature?.toFixed(1)}°C</span>
                <span>💨 {weather.windSpeed?.toFixed(1)} km/h</span>
                <span>☁ Cloud {weather.cloudCoverage} okta</span>
                <span>🌧 {weather.precipDepth1HR} mm</span>
                <span>🔵 {weather.seaLvlPressure?.toFixed(0)} hPa</span>
              </div>
            </div>
            <button
              onClick={() => setOverrideActive(true)}
              className="text-xs text-slate-500 underline hover:text-slate-700"
            >
              Override with manual values
            </button>
          </div>
        )}

        {!weatherLoading && (overrideActive || weatherError) && (
          <div className="space-y-3">
            {weatherError && (
              <p className="text-xs text-amber-600 bg-amber-50 border border-amber-200 rounded-lg px-3 py-2">
                {weatherError}
              </p>
            )}
            <div className="grid grid-cols-2 gap-2">
              {[
                { key: 'airTemperature',  label: 'Air Temp (°C)',  step: '0.1' },
                { key: 'dewTemperature',  label: 'Dew Temp (°C)',  step: '0.1' },
                { key: 'windSpeed',       label: 'Wind (km/h)',    step: '0.1' },
                { key: 'cloudCoverage',   label: 'Cloud (0–8 okta)', step: '1' },
                { key: 'precipDepth1HR',  label: 'Precip (mm)',    step: '0.1' },
                { key: 'seaLvlPressure',  label: 'Pressure (hPa)', step: '1'   },
              ].map(({ key, label, step }) => (
                <div key={key}>
                  <label className="block text-xs font-medium text-slate-500 mb-1">{label}</label>
                  <input
                    type="number"
                    value={manualWeather[key]}
                    step={step}
                    onChange={(e) =>
                      setManualWeather((prev) => ({ ...prev, [key]: parseFloat(e.target.value) || 0 }))
                    }
                    className={inputClass}
                  />
                </div>
              ))}
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">Target timestamp</label>
              <input
                type="datetime-local"
                value={manualWeather.timestamp}
                onChange={(e) => setManualWeather((prev) => ({ ...prev, timestamp: e.target.value }))}
                className={inputClass}
              />
            </div>
            {weather && overrideActive && (
              <button
                onClick={() => setOverrideActive(false)}
                className="text-xs text-sky-600 underline hover:text-sky-800"
              >
                Use auto-fetched weather instead
              </button>
            )}
          </div>
        )}
      </SectionCard>

      {/* Error */}
      {forecastError && (
        <div className="mb-3 bg-red-50 border border-red-200 rounded-xl px-4 py-3 text-xs text-red-700">
          {forecastError}
        </div>
      )}

      {/* Forecast button */}
      <button
        onClick={runForecast}
        disabled={!canForecast}
        className={`w-full py-3 px-4 rounded-xl text-sm font-bold transition-all mb-4 ${
          canForecast
            ? 'bg-emerald-600 text-white hover:bg-emerald-700 active:scale-95 shadow-lg shadow-emerald-200'
            : 'bg-slate-100 text-slate-400 cursor-not-allowed'
        }`}
      >
        {forecasting ? (
          <span className="flex items-center justify-center gap-2">
            <svg className="animate-spin w-4 h-4" viewBox="0 0 24 24" fill="none">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/>
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/>
            </svg>
            Forecasting...
          </span>
        ) : 'Forecast next hour'}
      </button>

      {!canForecast && !forecasting && (
        <p className="text-xs text-slate-400 text-center mb-4">Complete all sections to forecast</p>
      )}

      {/* Result */}
      <ForecastResult
        result={result}
        lag1={lag1}
        currency={currency}
        onRefresh={handleRefresh}
        loading={forecasting || weatherLoading}
      />
      </>)}

      {activeTab === 'month' && (
        <NextMonthForecast
          selectedLocation={selectedLocation}
          sqm={sqm}
          floors={floors}
          yearBuilt={yearBuilt}
          primaryType={primaryType}
          subType={subType}
          tariff={tariff}
          lag1={lag1}
          lag24={lag24}
          lag168={lag168}
          onResult={onResult}
        />
      )}
    </div>
  )
}
