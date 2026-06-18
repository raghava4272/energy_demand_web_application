import React, { useState, useCallback, useRef, useEffect, lazy, Suspense, Component } from 'react'

class PageErrorBoundary extends Component {
  constructor(props) { super(props); this.state = { error: null } }
  static getDerivedStateFromError(err) { return { error: err } }
  componentDidCatch(err) { console.error('[PageErrorBoundary]', err) }
  render() {
    if (this.state.error) {
      return (
        <div className="p-6 text-center">
          <p className="text-red-600 font-semibold text-sm mb-2">Something went wrong</p>
          <p className="text-xs text-slate-500 break-all">{this.state.error.message}</p>
          <button
            onClick={() => this.setState({ error: null })}
            className="mt-3 text-xs text-blue-600 underline"
          >
            Try again
          </button>
        </div>
      )
    }
    return this.props.children
  }
}
import Map3D from './components/Map3D'
import CoordinateInput from './components/CoordinateInput'
import LoadingOverlay from './components/LoadingOverlay'

const LiveForecastPage = lazy(() => import('./pages/LiveForecast'))
const SolarPredictor = lazy(() => import('./components/SolarPredictor'))

function DailyBarChartWithTooltip({ daily_kwh, daily_dates, daily_cost }) {
  const [tooltip, setTooltip] = useState(null)
  const max = Math.max(...(daily_kwh || []), 1)

  return (
    <div className="relative">
      <div className="h-32 bg-slate-50 rounded-lg p-2 flex items-end gap-1 border border-slate-200">
        {(daily_kwh || []).map((kwh, i) => {
          const height = (kwh / max) * 100
          const dateStr = daily_dates?.[i] ? new Date(daily_dates[i]).toLocaleDateString('en-US', {month: 'short', day: 'numeric'}) : `Day ${i+1}`
          return (
            <div
              key={i}
              className="flex-1 bg-blue-400 hover:bg-blue-600 rounded-t transition-all cursor-pointer"
              style={{height: `${Math.max(height, 2)}%`}}
              onMouseEnter={() => setTooltip({kwh, cost: daily_cost?.[i] || 0, date: dateStr})}
              onMouseLeave={() => setTooltip(null)}
            />
          )
        })}
      </div>
      {tooltip && (
        <div className="absolute top-0 left-1/2 -translate-x-1/2 -translate-y-12 bg-slate-800 text-white text-xs rounded-lg px-2.5 py-1.5 shadow-lg pointer-events-none z-10 whitespace-nowrap">
          <p className="font-semibold">{tooltip.date}</p>
          <p>{tooltip.kwh.toFixed(0)} kWh</p>
          <p className="text-emerald-300">${tooltip.cost.toFixed(2)}</p>
        </div>
      )}
    </div>
  )
}

const TOAST_DURATION = 3500
const API = 'http://localhost:8000'

export default function App() {
  const [selectedLocation, setSelectedLocation] = useState(null)
  const [mapRef, setMapRef] = useState(null)
  const [toast, setToast] = useState(null)
  const [offline, setOffline] = useState(!navigator.onLine)
  const [isMobile, setIsMobile] = useState(window.innerWidth < 768)
  const [activePage, setActivePage] = useState('live') // 'live' | 'solar'
  const [forecastResult, setForecastResult] = useState(null) // { type: 'hour'|'month', data: {...} }

  // Session weather cache
  const weatherCache = useRef(new Map())

  useEffect(() => {
    const handleOnline = () => setOffline(false)
    const handleOffline = () => setOffline(true)
    const handleResize = () => setIsMobile(window.innerWidth < 768)
    window.addEventListener('online', handleOnline)
    window.addEventListener('offline', handleOffline)
    window.addEventListener('resize', handleResize)
    return () => {
      window.removeEventListener('online', handleOnline)
      window.removeEventListener('offline', handleOffline)
      window.removeEventListener('resize', handleResize)
    }
  }, [])

  const showToast = useCallback((msg, type = 'info') => {
    setToast({ msg, type })
    setTimeout(() => setToast(null), TOAST_DURATION)
  }, [])

  const handleLocationSelect = useCallback((loc) => {
    setSelectedLocation(loc)
    if (navigator.vibrate) navigator.vibrate(50)
    showToast('Location selected. Start filling the forecast form.', 'success')
  }, [showToast])


  return (
    <div className="flex flex-col h-screen overflow-hidden bg-slate-900">
      {offline && (
        <div className="bg-amber-500 text-white text-sm font-medium px-4 py-2 text-center z-50">
          ⚠️ No internet connection. Some features may be unavailable.
        </div>
      )}

      {toast && (
        <div className={`fixed top-4 right-4 z-50 px-4 py-3 rounded-xl shadow-2xl text-sm font-medium text-white flex items-center gap-2 animate-fade-in max-w-sm ${
          toast.type === 'success' ? 'bg-emerald-500' : toast.type === 'error' ? 'bg-red-500' : 'bg-blue-500'
        }`}>
          {toast.msg}
        </div>
      )}

      <div className="flex flex-1 overflow-hidden relative">
        {/* Sidebar */}
        {!isMobile && (
          <div className="w-[380px] flex-shrink-0 bg-white shadow-2xl z-10 flex flex-col overflow-hidden">
            <div className="bg-gradient-to-br from-slate-900 to-blue-900 px-5 py-4 flex-shrink-0">
              <div className="flex items-center gap-3 mb-3">
                <div className="w-8 h-8 bg-blue-500 rounded-lg flex items-center justify-center text-white font-black text-sm">⚡</div>
                <div>
                  <h1 className="text-white font-bold text-lg leading-tight">EnergyAI</h1>
                  <p className="text-blue-300 text-xs">Smart Building Energy Platform</p>
                </div>
              </div>
              <div className="flex rounded-lg bg-slate-800/60 p-0.5 gap-0.5">
                {[
                  { key: 'live',     label: '● Live Forecast',   pulse: true },
                  { key: 'solar',    label: '☀ Solar' },
                ].map(({ key, label, pulse }) => (
                  <button
                    key={key}
                    onClick={() => setActivePage(key)}
                    className={`flex-1 py-2 text-xs font-semibold rounded-md transition-all flex items-center justify-center gap-1 ${
                      activePage === key
                        ? 'bg-white text-slate-800 shadow-sm'
                        : 'text-slate-300 hover:text-white'
                    }`}
                  >
                    {pulse && <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse flex-shrink-0" />}
                    {label}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex-1 overflow-y-auto scrollbar-thin">
              <CoordinateInput
                selectedLocation={selectedLocation}
                onLocationSelect={handleLocationSelect}
                mapRef={mapRef}
              />
              {activePage === 'live' ? (
                <PageErrorBoundary>
                  <Suspense fallback={<div className="p-6 text-center text-slate-400 text-sm">Loading...</div>}>
                    <LiveForecastPage
                      selectedLocation={selectedLocation}
                      onResult={setForecastResult}
                    />
                  </Suspense>
                </PageErrorBoundary>
              ) : (
                <Suspense fallback={<div className="p-6 text-center text-slate-400 text-sm">Loading...</div>}>
                  <SolarPredictor
                    selectedLocation={selectedLocation}
                  />
                </Suspense>
              )}
            </div>
          </div>
        )}

        {/* Map */}
        <div className="flex-1 relative transition-all duration-300">
          <Map3D
            onLocationSelect={handleLocationSelect}
            onMapReady={setMapRef}
            selectedLocation={selectedLocation}
          />
        </div>

        {/* Results Panel (Right Side) */}
        {!isMobile && forecastResult && activePage === 'live' && (
          <div className="fixed right-0 top-0 bottom-0 w-[450px] bg-white shadow-2xl z-20 flex flex-col border-l border-slate-200">
            <div className="bg-gradient-to-r from-blue-600 to-blue-700 px-6 py-4 flex-shrink-0">
              <h2 className="text-white font-bold text-lg">
                {forecastResult.type === 'hour' ? '⚡ Next Hour' : '📊 Next 30 Days'}
              </h2>
              <p className="text-blue-100 text-xs mt-1">Model B XGBoost Forecast</p>
            </div>

            <div className="flex-1 overflow-y-auto p-6 space-y-4">
              {/* Error State */}
              {forecastResult.data && typeof forecastResult.data === 'object' && 'msg' in forecastResult.data && (
                <div className="bg-red-50 border border-red-200 rounded-lg p-4">
                  <p className="text-sm font-semibold text-red-700 mb-2">Error</p>
                  <p className="text-xs text-red-600">
                    {typeof forecastResult.data.msg === 'string' ? forecastResult.data.msg : 'Validation error'}
                  </p>
                </div>
              )}

              {/* Validation Error Array */}
              {Array.isArray(forecastResult.data) && (
                <div className="bg-red-50 border border-red-200 rounded-lg p-4">
                  <p className="text-sm font-semibold text-red-700 mb-2">Validation Error</p>
                  <ul className="text-xs text-red-600 space-y-1">
                    {forecastResult.data.map((err, i) => (
                      <li key={i}>{typeof err.msg === 'string' ? err.msg : JSON.stringify(err)}</li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Next Hour Results */}
              {forecastResult.type === 'hour' && forecastResult.data &&
               !forecastResult.data.msg && !forecastResult.data.detail && (
                <>
                  <div className="grid grid-cols-2 gap-3">
                    <div className="bg-blue-50 rounded-lg p-4 border border-blue-200">
                      <p className="text-xs text-blue-600 font-semibold mb-1">Energy (kWh)</p>
                      <p className="text-2xl font-bold text-blue-900">{forecastResult.data.predicted_kwh?.toFixed(1) || 0}</p>
                      <p className="text-[10px] text-blue-500 mt-1">{forecastResult.data.predicted_kwh_per_sqm?.toFixed(3)} kWh/m²</p>
                    </div>
                    <div className="bg-emerald-50 rounded-lg p-4 border border-emerald-200">
                      <p className="text-xs text-emerald-600 font-semibold mb-1">Cost ($)</p>
                      <p className="text-2xl font-bold text-emerald-900">${forecastResult.data.estimated_cost?.toFixed(2) || 0}</p>
                      <p className="text-[10px] text-emerald-500 mt-1">Tariff included</p>
                    </div>
                  </div>

                  <div className="border-t border-slate-200 pt-3">
                    <p className="text-xs font-semibold text-slate-700 mb-2">Forecast Quality</p>
                    <div className="space-y-1.5">
                      {forecastResult.data.confidence_label && (
                        <div className="flex justify-between items-center">
                          <span className="text-xs text-slate-600">Confidence</span>
                          <span className={`text-xs font-bold px-2 py-1 rounded-full ${
                            forecastResult.data.confidence_label === 'High' ? 'bg-emerald-100 text-emerald-700' :
                            forecastResult.data.confidence_label === 'Medium' ? 'bg-amber-100 text-amber-700' :
                            'bg-red-100 text-red-700'
                          }`}>
                            {forecastResult.data.confidence_label}
                          </span>
                        </div>
                      )}
                      {forecastResult.data.lag_quality && (
                        <div className="text-xs text-slate-600">
                          Lags: {forecastResult.data.lag_quality.lag1_ok ? '✓' : '✗'}1h {forecastResult.data.lag_quality.lag24_ok ? '✓' : '✗'}24h {forecastResult.data.lag_quality.lag168_ok ? '✓' : '✗'}168h
                        </div>
                      )}
                    </div>
                  </div>

                  {forecastResult.data.timestamp_forecasted && (
                    <div className="text-[10px] text-slate-500 italic">
                      Forecasted for: {new Date(forecastResult.data.timestamp_forecasted).toLocaleString()}
                    </div>
                  )}

                  {/* Solar Results for Next Hour */}
                  {forecastResult.solar && (
                    <div className="border-t border-slate-200 pt-3 mt-3">
                      <p className="text-xs font-semibold text-slate-700 mb-2">☀️ Solar Generation (Automatic)</p>
                      <div className="grid grid-cols-2 gap-2">
                        <div className="bg-yellow-50 rounded-lg p-3 border border-yellow-200">
                          <p className="text-xs text-yellow-600 font-semibold mb-1">Generation</p>
                          <p className="text-lg font-bold text-yellow-900">{forecastResult.solar.solar_kwh?.toFixed(1) || 0}</p>
                          <p className="text-[10px] text-yellow-500">kWh</p>
                        </div>
                        <div className="bg-green-50 rounded-lg p-3 border border-green-200">
                          <p className="text-xs text-green-600 font-semibold mb-1">Savings</p>
                          <p className="text-lg font-bold text-green-900">${forecastResult.solar.solar_savings?.toFixed(2) || 0}</p>
                          <p className="text-[10px] text-green-500">saved</p>
                        </div>
                        <div className="bg-slate-50 rounded-lg p-3 border border-slate-200">
                          <p className="text-xs text-slate-600 font-semibold mb-1">Net Grid</p>
                          <p className="text-lg font-bold text-slate-800">{forecastResult.solar.net_grid_kwh?.toFixed(1) || 0}</p>
                          <p className="text-[10px] text-slate-500">kWh needed</p>
                        </div>
                        <div className="bg-slate-50 rounded-lg p-3 border border-slate-200">
                          <p className="text-xs text-slate-600 font-semibold mb-1">Net Cost</p>
                          <p className="text-lg font-bold text-slate-800">${forecastResult.solar.net_grid_cost?.toFixed(2) || 0}</p>
                          <p className="text-[10px] text-slate-500">to pay</p>
                        </div>
                      </div>
                    </div>
                  )}
                </>
              )}

              {/* Next Month Results */}
              {forecastResult.type === 'month' && forecastResult.data &&
               !forecastResult.data.msg && !forecastResult.data.detail && (
                <>
                  <div className="grid grid-cols-2 gap-3">
                    <div className="bg-blue-50 rounded-lg p-4 border border-blue-200">
                      <p className="text-xs text-blue-600 font-semibold mb-1">Total Energy</p>
                      <p className="text-2xl font-bold text-blue-900">{forecastResult.data.total_monthly_kwh?.toLocaleString(undefined, {maximumFractionDigits: 0}) || 0}</p>
                      <p className="text-[10px] text-blue-500 mt-1">kWh/month</p>
                    </div>
                    <div className="bg-emerald-50 rounded-lg p-4 border border-emerald-200">
                      <p className="text-xs text-emerald-600 font-semibold mb-1">Est. Cost</p>
                      <p className="text-2xl font-bold text-emerald-900">${forecastResult.data.estimated_monthly_cost?.toLocaleString(undefined, {maximumFractionDigits: 2}) || 0}</p>
                      <p className="text-[10px] text-emerald-500 mt-1">/month</p>
                    </div>
                  </div>

                  <div className="grid grid-cols-3 gap-2 text-center">
                    <div className="bg-slate-50 rounded p-2">
                      <p className="text-[10px] text-slate-600 font-semibold">Daily Avg</p>
                      <p className="text-sm font-bold text-slate-800">{forecastResult.data.avg_daily_kwh?.toFixed(0)} kWh</p>
                    </div>
                    <div className="bg-slate-50 rounded p-2">
                      <p className="text-[10px] text-slate-600 font-semibold">Peak Day</p>
                      <p className="text-sm font-bold text-slate-800">{forecastResult.data.peak_day_kwh?.toFixed(0) || forecastResult.data.daily_kwh?.[forecastResult.data.daily_kwh.indexOf(Math.max(...forecastResult.data.daily_kwh))]?.toFixed(0)} kWh</p>
                    </div>
                    <div className="bg-slate-50 rounded p-2">
                      <p className="text-[10px] text-slate-600 font-semibold">Peak Hour</p>
                      <p className="text-sm font-bold text-slate-800">{forecastResult.data.peak_hour_kwh?.toFixed(0)} kWh</p>
                    </div>
                  </div>

                  {forecastResult.data.daily_kwh && forecastResult.data.daily_kwh.length === 30 && (
                    <div className="border-t border-slate-200 pt-3">
                      <p className="text-xs font-semibold text-slate-700 mb-2">30-Day Energy Profile</p>
                      <DailyBarChartWithTooltip
                        daily_kwh={forecastResult.data.daily_kwh}
                        daily_dates={forecastResult.data.daily_dates}
                        daily_cost={forecastResult.data.daily_cost}
                      />
                      <p className="text-[10px] text-slate-500 mt-1">Hover over bars to see daily values</p>
                    </div>
                  )}

                  {/* Solar Results for Next Month */}
                  {forecastResult.solar && (
                    <div className="border-t border-slate-200 pt-3 mt-3">
                      <p className="text-xs font-semibold text-slate-700 mb-2">☀️ Solar Impact (Automatic)</p>
                      <div className="grid grid-cols-2 gap-2 mb-3">
                        <div className="bg-yellow-50 rounded-lg p-3 border border-yellow-200">
                          <p className="text-xs text-yellow-600 font-semibold mb-1">Total Generation</p>
                          <p className="text-lg font-bold text-yellow-900">{forecastResult.solar.total_solar_kwh?.toLocaleString(undefined, {maximumFractionDigits: 0}) || 0}</p>
                          <p className="text-[10px] text-yellow-500">kWh/month</p>
                        </div>
                        <div className="bg-green-50 rounded-lg p-3 border border-green-200">
                          <p className="text-xs text-green-600 font-semibold mb-1">Cost Savings</p>
                          <p className="text-lg font-bold text-green-900">${forecastResult.solar.total_solar_savings?.toFixed(2) || 0}</p>
                          <p className="text-[10px] text-green-500">saved/month</p>
                        </div>
                        <div className="bg-slate-50 rounded-lg p-3 border border-slate-200">
                          <p className="text-xs text-slate-600 font-semibold mb-1">Net Grid Needed</p>
                          <p className="text-lg font-bold text-slate-800">{forecastResult.solar.total_net_grid?.toLocaleString(undefined, {maximumFractionDigits: 0}) || 0}</p>
                          <p className="text-[10px] text-slate-500">kWh/month</p>
                        </div>
                        <div className="bg-slate-50 rounded-lg p-3 border border-slate-200">
                          <p className="text-xs text-slate-600 font-semibold mb-1">Net Cost</p>
                          <p className="text-lg font-bold text-slate-800">${forecastResult.solar.total_net_cost?.toFixed(2) || 0}</p>
                          <p className="text-[10px] text-slate-500">to pay/month</p>
                        </div>
                      </div>
                      <div className="bg-blue-50 rounded-lg p-2.5 border border-blue-200 text-center">
                        <p className="text-xs text-blue-700 font-semibold">
                          ☀️ {forecastResult.solar.solar_coverage_pct?.toFixed(1) || 0}% of your demand met by solar
                        </p>
                      </div>
                    </div>
                  )}

                  <div className="text-[10px] text-slate-500 border-t border-slate-200 pt-2">
                    <p>Model: {forecastResult.data.model}</p>
                  </div>
                </>
              )}

              {!forecastResult.data && (
                <div className="flex items-center justify-center h-full text-center">
                  <p className="text-slate-500 text-sm">Loading results...</p>
                </div>
              )}
            </div>

            <button
              onClick={() => setForecastResult(null)}
              className="absolute top-4 right-4 text-slate-400 hover:text-slate-600 transition"
            >
              ✕
            </button>
          </div>
        )}

      </div>
    </div>
  )
}

// Mobile bottom sheet with 3-state drag (collapsed / half / full) — Mod 8
function MobileBottomSheet({ selectedLocation, onLocationSelect, mapRef, onPredict, onInputChange, loading, results, buildingInputs, inputsChanged, activeView, setActiveView }) {
  const [sheetState, setSheetState] = useState('collapsed') // collapsed | half | full
  const touchStartY = useRef(null)
  const touchStartState = useRef(null)

  const heights = { collapsed: '80px', half: '50vh', full: '95vh' }

  const handleTouchStart = (e) => {
    touchStartY.current = e.touches[0].clientY
    touchStartState.current = sheetState
  }

  const handleTouchEnd = (e) => {
    if (touchStartY.current === null) return
    const diff = touchStartY.current - e.changedTouches[0].clientY
    if (diff > 40) {
      // swipe up
      if (sheetState === 'collapsed') setSheetState('half')
      else if (sheetState === 'half') setSheetState('full')
    } else if (diff < -40) {
      // swipe down
      if (sheetState === 'full') setSheetState('half')
      else if (sheetState === 'half') setSheetState('collapsed')
    }
    touchStartY.current = null
  }

  return (
    <div
      style={{
        position: 'fixed', bottom: 0, left: 0, right: 0,
        height: heights[sheetState],
        transition: 'height 0.35s cubic-bezier(0.34,1.56,0.64,1)',
        background: 'white', borderRadius: '20px 20px 0 0',
        boxShadow: '0 -8px 32px rgba(0,0,0,0.2)',
        zIndex: 100, display: 'flex', flexDirection: 'column',
        overflow: 'hidden',
      }}
      onTouchStart={handleTouchStart}
      onTouchEnd={handleTouchEnd}
    >
      {/* Drag handle */}
      <div className="flex justify-center pt-3 pb-2 flex-shrink-0">
        <div className="w-10 h-1.5 bg-slate-300 rounded-full" />
      </div>

      {sheetState === 'collapsed' && (
        <div className="px-4 pb-3 flex items-center justify-between">
          <span className="text-sm text-slate-500 font-medium">
            {selectedLocation
              ? `📍 ${selectedLocation.lat.toFixed(4)}, ${selectedLocation.lng.toFixed(4)}`
              : 'Tap to select a building'}
          </span>
          <button
            onClick={() => setSheetState('half')}
            className="text-xs font-semibold text-blue-600 bg-blue-50 px-3 py-1.5 rounded-lg"
          >
            Fill details →
          </button>
        </div>
      )}

      {(sheetState === 'half' || sheetState === 'full') && (
        <div className="flex-1 overflow-y-auto">
          <CoordinateInput selectedLocation={selectedLocation} onLocationSelect={onLocationSelect} mapRef={mapRef} />
          {selectedLocation && (
            <BuildingPanel
              selectedLocation={selectedLocation}
              onPredict={onPredict}
              onInputChange={onInputChange}
              loading={loading}
              hasResults={!!results}
              inputsChanged={inputsChanged}
            />
          )}
          {results && activeView === 'results' && (
            <Suspense fallback={<div className="p-4 text-center text-slate-400 text-sm">Loading results...</div>}>
              <ResultsDashboard
                results={results}
                inputs={buildingInputs}
                location={selectedLocation}
                inputsChanged={inputsChanged}
                onEdit={() => setActiveView('form')}
                onRecalculate={() => onPredict(buildingInputs)}
              />
            </Suspense>
          )}
        </div>
      )}
    </div>
  )
}
