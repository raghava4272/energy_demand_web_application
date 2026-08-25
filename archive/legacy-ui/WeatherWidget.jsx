import React, { useState, useEffect, useRef } from 'react'
import axios from 'axios'

export default function WeatherWidget({ location, date }) {
  const [weather, setWeather] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(false)
  const lastKey = useRef(null)

  useEffect(() => {
    if (!location || !date) return
    const key = `${location.lat.toFixed(4)},${location.lng.toFixed(4)},${date}`
    if (key === lastKey.current) return
    lastKey.current = key

    setLoading(true)
    setError(false)
    setWeather(null)

    axios.get('http://localhost:8000/weather', {
      params: { lat: location.lat, lng: location.lng, date },
      timeout: 8000,
    })
      .then(r => { setWeather(r.data); setLoading(false) })
      .catch(() => { setError(true); setLoading(false) })
  }, [location?.lat, location?.lng, date])

  if (!location || !date) return null

  if (loading) {
    return (
      <div className="mx-4 mb-3 rounded-xl border border-slate-100 bg-slate-50 px-3 py-2 animate-pulse">
        <div className="flex gap-4">
          {[1, 2, 3, 4].map(i => (
            <div key={i} className="flex-1">
              <div className="h-3 bg-slate-200 rounded mb-1" />
              <div className="h-4 bg-slate-200 rounded w-3/4" />
            </div>
          ))}
        </div>
      </div>
    )
  }

  if (error || !weather) {
    return (
      <div className="mx-4 mb-3 rounded-xl border border-slate-100 bg-slate-50 px-3 py-2">
        <p className="text-xs text-slate-400 text-center">Weather data unavailable</p>
      </div>
    )
  }

  return (
    <div className="mx-4 mb-3 rounded-xl border border-blue-100 bg-blue-50 px-3 py-2">
      <p className="text-xs text-blue-500 font-medium mb-1.5">🌍 Weather at selected location</p>
      <div className="flex gap-3 text-xs">
        <div className="flex items-center gap-1 text-slate-600">
          <span>🌡️</span>
          <span className="font-bold text-slate-800">{weather.temp_avg}°C</span>
          <span className="text-slate-400">({weather.temp_min}–{weather.temp_max})</span>
        </div>
        <div className="flex items-center gap-1 text-slate-600">
          <span>☁️</span>
          <span className="font-semibold">{weather.cloud_avg}%</span>
        </div>
        <div className="flex items-center gap-1 text-slate-600">
          <span>💨</span>
          <span className="font-semibold">{weather.wind_avg} m/s</span>
        </div>
        <div className="flex items-center gap-1 text-slate-600">
          <span>🌧️</span>
          <span className="font-semibold">{weather.precip_total} mm</span>
        </div>
      </div>
    </div>
  )
}
