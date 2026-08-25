import React, { useEffect, useState } from 'react'
import { apiGet, apiPut } from '../../services/apiClient'
import { locationBuildingId } from '../../services/forecast'
import {
  generateDemoTransformerValues,
  parseTransformerHistory,
  TRANSFORMER_HISTORY_HOURS,
} from '../../services/meterHistory'


export default function TransformerHistoryInput({
  selectedLocation,
  forecastMode,
  targetTimestamp,
  weatherTimezone,
  lag1,
  lag24,
  lag168,
  onLagsLoaded,
}) {
  const [expanded, setExpanded] = useState(false)
  const [rawInput, setRawInput] = useState('')
  const [siteTimezone, setSiteTimezone] = useState(weatherTimezone || 'UTC')
  const [fileName, setFileName] = useState('')
  const [loading, setLoading] = useState(false)
  const [message, setMessage] = useState(null)

  const buildingId = locationBuildingId(selectedLocation.lat, selectedLocation.lng)

  useEffect(() => {
    if (weatherTimezone) setSiteTimezone(weatherTimezone)
  }, [weatherTimezone])

  useEffect(() => {
    setMessage(null)
  }, [buildingId, forecastMode])

  const resolveTargetContext = async () => {
    if (forecastMode === 'month') {
      const monthlyWeather = await apiGet(
        `/api/weather/monthly?lat=${selectedLocation.lat}&lng=${selectedLocation.lng}`,
        { timeout: 30000 },
      )
      const timezone = monthlyWeather.site_timezone || siteTimezone
      setSiteTimezone(timezone)
      return { timestamp: monthlyWeather.start_timestamp, timezone }
    }
    if (!targetTimestamp) {
      throw new Error('Wait for target-hour weather before loading history.')
    }
    return { timestamp: targetTimestamp, timezone: siteTimezone }
  }

  const readFile = async event => {
    const file = event.target.files?.[0]
    if (!file) return
    setRawInput(await file.text())
    setFileName(file.name)
    setMessage(null)
  }

  const generateDemo = async () => {
    setLoading(true)
    try {
      const target = await resolveTargetContext()
      const values = generateDemoTransformerValues({
        targetTimestamp: target.timestamp,
        siteTimezone: target.timezone,
        lag1,
        lag24,
        lag168,
      })
      setRawInput(values.join('\n'))
      setFileName('Generated realistic demo values')
      setMessage({
        type: 'info',
        text: `${TRANSFORMER_HISTORY_HOURS} synthetic demo readings generated. Load them to activate PatchTST.`,
      })
    } catch (error) {
      setMessage({ type: 'error', text: error.message })
    } finally {
      setLoading(false)
    }
  }

  const uploadHistory = async () => {
    setLoading(true)
    setMessage(null)
    try {
      const target = await resolveTargetContext()
      const parsed = parseTransformerHistory(rawInput, target.timestamp)
      const timezone = parsed.siteTimezone || target.timezone
      // Validate the timezone before sending it to the API.
      new Intl.DateTimeFormat('en-US', { timeZone: timezone }).format(new Date())
      const status = await apiPut(
        `/api/meter-history/${encodeURIComponent(buildingId)}`,
        { site_timezone: timezone, unit: 'kWh', readings: parsed.readings },
      )
      if (!status.patchtst_ready) {
        throw new Error(`Only ${status.continuous_hours} continuous hours were accepted`)
      }
      const values = parsed.readings.map(row => row.electricity_consumption_kwh)
      onLagsLoaded?.({
        lag1: values.at(-1),
        lag24: values.at(-24),
        lag168: values.at(-168),
      })
      setMessage({
        type: 'success',
        text: `PatchTST ready: ${status.continuous_hours} aligned hourly readings loaded.`,
      })
    } catch (error) {
      const detail = error.response?.data?.detail
      setMessage({
        type: 'error',
        text: typeof detail === 'string' ? detail : error.message || 'History upload failed',
      })
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="border-t border-slate-200 pt-4">
      <button
        type="button"
        onClick={() => setExpanded(value => !value)}
        className="w-full flex items-center justify-between text-left"
      >
        <span>
          <span className="block text-xs font-semibold text-slate-700">Transformer History (optional)</span>
          <span className="block text-[11px] text-slate-400 mt-0.5">
            Load 336 hourly readings for {forecastMode === 'month' ? 'monthly' : 'next-hour'} PatchTST fusion
          </span>
        </span>
        <span className="text-slate-400 text-sm">{expanded ? '−' : '+'}</span>
      </button>

      {expanded && (
        <div className="space-y-3 mt-3">
          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">Site timezone</label>
            <input
              type="text"
              value={siteTimezone}
              onChange={event => setSiteTimezone(event.target.value)}
              placeholder="e.g. Europe/London"
              className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">
              CSV or JSON file
            </label>
            <input
              type="file"
              accept=".csv,.json,.txt,text/csv,application/json,text/plain"
              onChange={readFile}
              className="block w-full text-xs text-slate-500 file:mr-3 file:py-2 file:px-3 file:rounded-lg file:border-0 file:bg-slate-100 file:text-slate-700 file:font-semibold hover:file:bg-slate-200"
            />
            {fileName && <p className="text-[11px] text-slate-400 mt-1">{fileName}</p>}
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">
              Or paste 336 readings
            </label>
            <textarea
              value={rawInput}
              onChange={event => { setRawInput(event.target.value); setFileName('') }}
              rows={5}
              placeholder={'One kWh value per line, or:\ntimestamp,electricity_consumption_kwh'}
              className="w-full px-3 py-2 text-xs font-mono border border-slate-200 rounded-lg outline-none focus:ring-2 focus:ring-blue-500 resize-y"
            />
          </div>

          <div className="grid grid-cols-2 gap-2">
            <button
              type="button"
              onClick={generateDemo}
              disabled={loading}
              className="px-3 py-2 text-xs font-semibold text-blue-700 bg-blue-50 border border-blue-200 rounded-lg hover:bg-blue-100"
            >
              {loading ? 'Preparing…' : 'Generate demo history'}
            </button>
            <button
              type="button"
              onClick={uploadHistory}
              disabled={loading || !rawInput.trim()}
              className="px-3 py-2 text-xs font-semibold text-white bg-slate-700 rounded-lg hover:bg-slate-800 disabled:bg-slate-300 disabled:cursor-not-allowed"
            >
              {loading ? 'Loading…' : 'Load Transformer history'}
            </button>
          </div>

          <p className="text-[11px] leading-relaxed text-slate-400">
            Value-only input is assigned to the 336 hours immediately before the target.
            Timestamped input must already have an exact hourly cadence and end one hour before it.
          </p>

          {message && (
            <div className={`rounded-lg px-3 py-2 text-xs border ${
              message.type === 'success'
                ? 'bg-emerald-50 border-emerald-200 text-emerald-700'
                : message.type === 'error'
                  ? 'bg-red-50 border-red-200 text-red-700'
                  : 'bg-blue-50 border-blue-200 text-blue-700'
            }`}>
              {message.text}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
