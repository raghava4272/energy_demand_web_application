import React, { useState, useEffect, useCallback } from 'react'
import { apiGet, apiPost } from '../../services/apiClient'
import { fetchSolarWeather } from '../../services/weather'

function CoverageBar({ pct }) {
  const [width, setWidth] = useState(0)
  useEffect(() => {
    const t = setTimeout(() => setWidth(Math.min(pct, 100)), 200)
    return () => clearTimeout(t)
  }, [pct])

  const color =
    pct >= 100 ? 'bg-emerald-500'
    : pct >= 70  ? 'bg-emerald-400'
    : pct >= 30  ? 'bg-blue-500'
    :               'bg-amber-500'

  return (
    <div>
      <div className="flex justify-between text-xs mb-1.5">
        <span className="text-slate-500 font-medium">Solar covers your demand</span>
        <span className="font-bold flex items-center gap-1.5">
          {pct?.toFixed(1)}%
          {pct > 100 && (
            <span className="bg-emerald-100 text-emerald-700 px-1.5 py-0.5 rounded-full text-xs font-semibold">Surplus</span>
          )}
        </span>
      </div>
      <div className="h-2.5 bg-slate-100 rounded-full overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-1000 ease-out ${color}`}
          style={{ width: `${width}%` }}
        />
      </div>
    </div>
  )
}

function ZoneCard({ number, title, accent, children }) {
  const colors = {
    amber: { border: 'border-amber-200', bg: 'bg-amber-50/40', dot: 'bg-amber-500', title: 'text-amber-700', divider: 'border-amber-100' },
    sky:   { border: 'border-sky-200',   bg: 'bg-sky-50/40',   dot: 'bg-sky-500',   title: 'text-sky-700',   divider: 'border-sky-100'   },
  }
  const c = colors[accent]
  return (
    <div className={`rounded-xl border ${c.border} ${c.bg}`}>
      <div className={`flex items-center gap-2 px-4 py-3 border-b ${c.divider}`}>
        <div className={`w-6 h-6 rounded-full ${c.dot} flex items-center justify-center text-xs font-bold text-white`}>{number}</div>
        <span className={`text-sm font-semibold ${c.title}`}>{title}</span>
      </div>
      <div className="px-4 py-3">{children}</div>
    </div>
  )
}

export default function SolarPredictor({ selectedLocation, buildingInputs, planningResults }) {
  const inputClass = 'w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-transparent outline-none transition bg-white'

  // Zone 1 — Building area
  const [areaMode, setAreaMode] = useState('auto')
  const [sqm, setSqm] = useState('')
  const [floors, setFloors] = useState('')
  const [customArea, setCustomArea] = useState('')
  const [tariff, setTariff] = useState('0.12')
  const [tariffLoading, setTariffLoading] = useState(false)
  const [tariffSource, setTariffSource] = useState(null)

  // Zone 2 — Weather
  const [weather, setWeather] = useState(null)
  const [weatherLoading, setWeatherLoading] = useState(false)
  const [weatherError, setWeatherError] = useState(null)
  const [overrideActive, setOverrideActive] = useState(false)
  const [manualGhi, setManualGhi] = useState('4.5')
  const [manualTemp, setManualTemp] = useState('20')
  const [manualWind, setManualWind] = useState('3.5')

  // Zone 3 — Results
  const [result, setResult] = useState(null)
  const [calculating, setCalculating] = useState(false)
  const [calcError, setCalcError] = useState(null)
  const [showPhysics, setShowPhysics] = useState(false)

  // Pre-populate building fields from prior planning run
  useEffect(() => {
    if (!buildingInputs) return
    if (!sqm && buildingInputs.sqm) setSqm(String(buildingInputs.sqm))
    if (!floors && buildingInputs.floors) setFloors(String(buildingInputs.floors))
    if (buildingInputs.tariff) setTariff(String(buildingInputs.tariff))
  }, [buildingInputs])

  const fetchEnergyPrice = useCallback(async () => {
    if (!selectedLocation) return
    setTariffLoading(true)
    try {
      const data = await apiGet(
        `/api/energy-price?lat=${selectedLocation.lat}&lng=${selectedLocation.lng}`,
        { timeout: 3000 },
      )
      setTariff(String(data.tariff_per_kwh))
      setTariffSource(data.source)
    } catch (err) {
      // silent — keep current tariff (timeout or network error)
      if (err.name !== 'AbortError') {
        console.debug('Tariff fetch failed:', err.message)
      }
    } finally {
      setTariffLoading(false)
    }
  }, [selectedLocation])

  useEffect(() => { fetchEnergyPrice() }, [fetchEnergyPrice])

  const loadWeather = async () => {
    if (!selectedLocation) return
    setWeatherLoading(true)
    setWeatherError(null)
    try {
      const w = await fetchSolarWeather(selectedLocation.lat, selectedLocation.lng)
      setWeather(w)
    } catch {
      setWeatherError('Could not fetch solar irradiance. Enter values manually.')
      setOverrideActive(true)
    } finally {
      setWeatherLoading(false)
    }
  }

  useEffect(() => {
    if (selectedLocation) loadWeather()
  }, [selectedLocation?.lat, selectedLocation?.lng])

  const activeWeather = overrideActive
    ? {
        ghi_kwh_per_m2:  parseFloat(manualGhi) || 4.5,
        air_temperature: parseFloat(manualTemp) || 20,
        wind_speed:      parseFloat(manualWind) || 3.5,
        dni_kwh_per_m2:  null,
        dhi_kwh_per_m2:  null,
      }
    : weather

  const sqmNum    = parseFloat(sqm)
  const floorsNum = parseFloat(floors) || 1

  const autoUsable = sqmNum > 0 ? (sqmNum / floorsNum) * 0.75 * 0.65 : null

  const handleCalculate = async () => {
    if (!sqmNum || sqmNum <= 0) {
      setCalcError('Enter building floor area (m²) first.')
      return
    }
    if (!activeWeather) {
      setCalcError('Weather data not loaded yet. Please wait or enter values manually.')
      return
    }
    setCalculating(true)
    setCalcError(null)
    try {
      const payload = {
        sqm: sqmNum,
        numberoffloors: floorsNum,
        ghi_kwh_per_m2:  activeWeather.ghi_kwh_per_m2,
        air_temperature: activeWeather.air_temperature,
        wind_speed:      activeWeather.wind_speed,
        dni_kwh_per_m2:  activeWeather.dni_kwh_per_m2 ?? null,
        dhi_kwh_per_m2:  activeWeather.dhi_kwh_per_m2 ?? null,
        tariff_per_kwh:  parseFloat(tariff) || 0.12,
        monthly_demand_kwh: planningResults?.demand?.monthly_total ?? null,
        irradiance_source: activeWeather.irradiance_source || weather?.irradiance_source || 'manual',
      }
      if (areaMode === 'custom' && parseFloat(customArea) > 0) {
        payload.custom_solar_area_m2 = parseFloat(customArea)
      }
      setResult(await apiPost('/api/solar/predict', payload))
    } catch (e) {
      const detail = e.response?.data?.detail
      setCalcError(typeof detail === 'string' ? detail : 'Calculation failed. Please try again.')
    } finally {
      setCalculating(false)
    }
  }

  if (!selectedLocation) {
    return (
      <div className="p-6 text-center">
        <p className="text-4xl mb-3">☀️</p>
        <p className="text-sm font-semibold text-slate-600">Select a location on the map</p>
        <p className="text-xs text-slate-400 mt-1">Solar irradiance will be fetched automatically</p>
      </div>
    )
  }

  return (
    <div className="p-4 space-y-3">

      {/* Zone 1 — Solar area */}
      <ZoneCard number="1" title="Solar Installation Area" accent="amber">
        <div className="space-y-3">
          <div className="flex rounded-lg bg-slate-100 p-0.5">
            {['auto', 'custom'].map((mode) => (
              <button
                key={mode}
                onClick={() => setAreaMode(mode)}
                className={`flex-1 py-1.5 text-xs font-semibold rounded-md transition-all ${
                  areaMode === mode ? 'bg-white text-slate-800 shadow-sm' : 'text-slate-500 hover:text-slate-700'
                }`}
              >
                {mode === 'auto' ? 'Auto (rooftop formula)' : 'Custom area'}
              </button>
            ))}
          </div>

          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">Floor Area (m²) *</label>
              <input type="number" value={sqm} onChange={(e) => setSqm(e.target.value)} placeholder="e.g. 2500" min="1" className={inputClass} />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">Floors</label>
              <input type="number" value={floors} onChange={(e) => setFloors(e.target.value)} placeholder="e.g. 5" min="1" className={inputClass} />
            </div>
          </div>

          {areaMode === 'auto' && sqmNum > 0 && (
            <div className="bg-white border border-amber-200 rounded-lg px-3 py-2 text-xs text-amber-700 leading-relaxed">
              Roof footprint: <span className="font-bold">{(sqmNum / floorsNum).toFixed(0)} m²</span>
              {' → '}Usable (75% suitability × 65% GCR): <span className="font-bold">{autoUsable?.toFixed(0)} m²</span>
            </div>
          )}

          {areaMode === 'custom' && (
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">Solar installation area (m²)</label>
              <input type="number" value={customArea} onChange={(e) => setCustomArea(e.target.value)} placeholder="e.g. 200" min="1" className={inputClass} />
              <p className="text-xs text-slate-400 mt-1">Area dedicated to solar panels (GCR + panel sizing applied automatically)</p>
            </div>
          )}

          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1 flex items-center gap-1.5">
              Electricity tariff ($/kWh)
              {tariffLoading && (
                <svg className="animate-spin w-3 h-3 text-slate-400" viewBox="0 0 24 24" fill="none">
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/>
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/>
                </svg>
              )}
              {!tariffLoading && tariffSource === 'live_provider' && (
                <span className="bg-emerald-100 text-emerald-700 text-[10px] font-bold px-1.5 py-0.5 rounded-full leading-none">Live</span>
              )}
              {!tariffLoading && ['regional_estimate', 'default_estimate'].includes(tariffSource) && (
                <span className="bg-amber-100 text-amber-700 text-[10px] font-bold px-1.5 py-0.5 rounded-full leading-none">Est.</span>
              )}
            </label>
            <input type="number" value={tariff} onChange={(e) => { setTariff(e.target.value); setTariffSource(null) }} step="0.01" min="0" placeholder="0.12" className={inputClass} />
          </div>
        </div>
      </ZoneCard>

      {/* Zone 2 — Weather */}
      <ZoneCard number="2" title="Solar Weather Data" accent="sky">
        {weatherLoading && (
          <div className="flex items-center gap-2 text-xs text-slate-500">
            <svg className="animate-spin w-3 h-3" viewBox="0 0 24 24" fill="none">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
            </svg>
            Fetching solar irradiance from Open-Meteo...
          </div>
        )}

        {!weatherLoading && weather && !overrideActive && (
          <div className="space-y-2">
            <div className="grid grid-cols-3 gap-2 text-xs">
              {[
                { icon: '☀', label: 'Avg Daily GHI', value: `${weather.ghi_kwh_per_m2} kWh/m²` },
                { icon: '🌡', label: 'Avg Temp',    value: `${weather.air_temperature}°C` },
                { icon: '💨', label: 'Wind Speed',  value: `${weather.wind_speed} m/s` },
              ].map(({ icon, label, value }) => (
                <div key={label} className="bg-white border border-sky-100 rounded-lg px-2 py-2 text-center">
                  <p className="text-sky-500">{icon} {label}</p>
                  <p className="font-bold text-slate-700 mt-0.5">{value}</p>
                </div>
              ))}
            </div>
            <div className="flex items-center gap-3">
              <button onClick={loadWeather} className="text-xs text-sky-500 hover:text-sky-700 font-medium">↺ Refresh</button>
              <button onClick={() => setOverrideActive(true)} className="text-xs text-slate-400 underline hover:text-slate-600">Override manually ▾</button>
            </div>
          </div>
        )}

        {!weatherLoading && (overrideActive || weatherError) && (
          <div className="space-y-2">
            {weatherError && (
              <p className="text-xs text-amber-600 bg-amber-50 border border-amber-200 rounded-lg px-3 py-2">{weatherError}</p>
            )}
            <div className="grid grid-cols-3 gap-2">
              {[
                { label: 'GHI (kWh/m²)', val: manualGhi, set: setManualGhi },
                { label: 'Temp (°C)',     val: manualTemp, set: setManualTemp },
                { label: 'Wind (m/s)',    val: manualWind, set: setManualWind },
              ].map(({ label, val, set }) => (
                <div key={label}>
                  <label className="block text-xs font-medium text-slate-500 mb-1">{label}</label>
                  <input type="number" value={val} onChange={(e) => set(e.target.value)} step="0.1" className={inputClass} />
                </div>
              ))}
            </div>
            {weather && overrideActive && (
              <button onClick={() => setOverrideActive(false)} className="text-xs text-sky-500 underline hover:text-sky-700">
                Use auto-fetched data instead
              </button>
            )}
          </div>
        )}
      </ZoneCard>

      {/* Error */}
      {calcError && (
        <div className="bg-red-50 border border-red-200 rounded-xl px-4 py-3 text-xs text-red-700">{calcError}</div>
      )}

      {/* Calculate button */}
      <button
        onClick={handleCalculate}
        disabled={calculating || weatherLoading}
        className={`w-full py-3 px-4 rounded-xl text-sm font-bold transition-all ${
          !calculating && !weatherLoading
            ? 'bg-amber-500 text-white hover:bg-amber-600 active:scale-95 shadow-lg shadow-amber-200'
            : 'bg-slate-100 text-slate-400 cursor-not-allowed'
        }`}
      >
        {calculating ? (
          <span className="flex items-center justify-center gap-2">
            <svg className="animate-spin w-4 h-4" viewBox="0 0 24 24" fill="none">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
            </svg>
            Calculating...
          </span>
        ) : '☀️ Calculate Solar Generation'}
      </button>

      {/* Zone 3 — Results */}
      {result && (
        <div className="space-y-3 animate-[cardEnter_0.4s_ease-out_both]">

          {/* System specs */}
          <div className="rounded-xl bg-gradient-to-br from-amber-400 to-orange-500 p-4 text-white">
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2">
                <span className="text-lg">☀️</span>
                <h3 className="font-bold text-sm">Solar System</h3>
              </div>
              <span className="bg-white/20 text-xs font-bold px-2.5 py-1 rounded-full">{result.system_capacity_kwp} kWp</span>
            </div>
            <div className="grid grid-cols-2 gap-2 text-xs">
              {[
                ['Roof footprint', `${result.roof_area_m2} m²`],
                ['Usable area',   `${result.usable_roof_m2} m²`],
                ['Panels',        `${result.n_panels} × 400 Wp`],
                ['Area source',    result.area_source],
              ].map(([label, value]) => (
                <div key={label} className="bg-white/15 rounded-lg px-3 py-2">
                  <p className="text-amber-100">{label}</p>
                  <p className="font-bold mt-0.5 leading-tight">{value}</p>
                </div>
              ))}
            </div>
          </div>

          {/* Physics details (collapsible) */}
          <div className="rounded-xl border border-slate-200 bg-white overflow-hidden">
            <button
              onClick={() => setShowPhysics(!showPhysics)}
              className="w-full flex items-center justify-between px-4 py-3 text-xs font-semibold text-slate-600 hover:bg-slate-50 transition"
            >
              <span>🔬 Show calculation details (physics intermediates)</span>
              <span>{showPhysics ? '▲' : '▼'}</span>
            </button>
            {showPhysics && (
              <div className="px-4 pb-3 border-t border-slate-100">
                <div className="grid grid-cols-3 gap-2 mt-3 text-center text-xs">
                  <div className="bg-sky-50 border border-sky-100 rounded-lg px-2 py-2">
                    <p className="text-sky-600 font-medium">POA irradiance</p>
                    <p className="font-bold text-slate-700 text-base mt-1">{result.poa_kwh_per_m2}</p>
                    <p className="text-slate-400">kWh/m²</p>
                  </div>
                  <div className="bg-orange-50 border border-orange-100 rounded-lg px-2 py-2">
                    <p className="text-orange-600 font-medium">Cell temp</p>
                    <p className="font-bold text-slate-700 text-base mt-1">{result.cell_temperature_c}°C</p>
                  </div>
                  <div className="bg-emerald-50 border border-emerald-100 rounded-lg px-2 py-2">
                    <p className="text-emerald-600 font-medium">Eff. efficiency</p>
                    <p className="font-bold text-slate-700 text-base mt-1">{result.effective_efficiency_pct}%</p>
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* Generation output */}
          <div className="grid grid-cols-2 gap-3">
            <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-center">
              <p className="text-xs text-amber-600 font-medium">Monthly Solar</p>
              <p className="text-2xl font-black text-amber-700 mt-1">{result.monthly_solar_kwh.toLocaleString()}</p>
              <p className="text-xs text-amber-500 mt-0.5">kWh / month</p>
            </div>
            <div className="rounded-xl border border-orange-200 bg-orange-50 px-4 py-3 text-center">
              <p className="text-xs text-orange-600 font-medium">Annual Solar</p>
              <p className="text-2xl font-black text-orange-700 mt-1">{result.annual_solar_kwh.toLocaleString()}</p>
              <p className="text-xs text-orange-500 mt-0.5">kWh / year</p>
            </div>
          </div>

          {/* Cost saving + coverage */}
          <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-4 space-y-3">
            <div className="grid grid-cols-2 gap-3 text-center">
              <div>
                <p className="text-xs text-emerald-600 font-medium">Monthly Saving</p>
                <p className="text-2xl font-black text-emerald-700 mt-1">${result.monthly_cost_saving}</p>
              </div>
              <div>
                <p className="text-xs text-emerald-600 font-medium">Annual Saving</p>
                <p className="text-2xl font-black text-emerald-700 mt-1">${result.annual_cost_saving}</p>
              </div>
            </div>
            {result.solar_coverage_pct != null ? (
              <CoverageBar pct={result.solar_coverage_pct} />
            ) : (
              <p className="text-xs text-emerald-600 text-center">
                Run the Planning Tool first to see solar coverage %
              </p>
            )}
          </div>

          {/* Equation attribution */}
          <p className="text-xs text-slate-400 text-center leading-relaxed px-2">
            {result.equations_used}
          </p>
        </div>
      )}
    </div>
  )
}
