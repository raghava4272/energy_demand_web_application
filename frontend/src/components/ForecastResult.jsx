import React, { useState } from 'react'

const CONFIDENCE_STYLES = {
  High:   { bg: 'bg-emerald-100', text: 'text-emerald-700', dot: 'bg-emerald-500' },
  Medium: { bg: 'bg-amber-100',   text: 'text-amber-700',   dot: 'bg-amber-500'   },
  Low:    { bg: 'bg-red-100',     text: 'text-red-700',     dot: 'bg-red-500'      },
}

function ConfidenceBadge({ label, lagQuality }) {
  const [tip, setTip] = useState(false)
  const s = CONFIDENCE_STYLES[label] || CONFIDENCE_STYLES.Low

  return (
    <div className="relative inline-block">
      <button
        onMouseEnter={() => setTip(true)}
        onMouseLeave={() => setTip(false)}
        onFocus={() => setTip(true)}
        onBlur={() => setTip(false)}
        className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold ${s.bg} ${s.text} cursor-default`}
      >
        <span className={`w-2 h-2 rounded-full ${s.dot}`} />
        {label} Confidence
      </button>
      {tip && (
        <div className="absolute bottom-full left-1/2 -translate-x-1/2 mb-2 w-52 bg-slate-800 text-white text-xs rounded-lg p-3 shadow-xl z-10">
          <p className="font-semibold mb-1.5">Lag data quality</p>
          <ul className="space-y-1">
            <li className="flex items-center gap-2">
              <span>{lagQuality.lag1_ok ? '✅' : '⚠️'}</span> 1 hr ago reading
            </li>
            <li className="flex items-center gap-2">
              <span>{lagQuality.lag24_ok ? '✅' : '⚠️'}</span> 24 hr ago reading
            </li>
            <li className="flex items-center gap-2">
              <span>{lagQuality.lag168_ok ? '✅' : '⚠️'}</span> 168 hr ago reading
            </li>
          </ul>
          <div className="absolute top-full left-1/2 -translate-x-1/2 w-2 h-2 bg-slate-800 rotate-45 -mt-1" />
        </div>
      )}
    </div>
  )
}

export default function ForecastResult({ result, lag1, currency = '$', onRefresh, loading }) {
  if (!result) return null

  const delta = result.predicted_kwh - parseFloat(lag1 || 0)
  const deltaUp = delta >= 0
  const ts = new Date(result.timestamp_forecasted)
  const hourLabel = isNaN(ts.getTime())
    ? result.timestamp_forecasted
    : ts.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })

  return (
    <div className="rounded-xl border border-slate-200 bg-white overflow-hidden animate-[cardEnter_0.4s_ease-out_both]">
      {/* Header */}
      <div className="bg-gradient-to-br from-emerald-600 to-teal-700 px-4 py-3 flex items-center justify-between">
        <div>
          <p className="text-emerald-100 text-xs font-medium">Next-hour forecast · {hourLabel}</p>
          <p className="text-white text-2xl font-black mt-0.5">
            {result.predicted_kwh.toLocaleString(undefined, { maximumFractionDigits: 1 })}
            <span className="text-lg font-semibold ml-1 opacity-80">kWh</span>
          </p>
        </div>
        {parseFloat(lag1) > 0 && (
          <div className={`flex flex-col items-center px-3 py-2 rounded-xl ${
            deltaUp ? 'bg-emerald-500/30' : 'bg-blue-400/30'
          }`}>
            <span className="text-2xl">{deltaUp ? '↑' : '↓'}</span>
            <span className="text-xs text-white font-semibold mt-0.5">
              {Math.abs(delta).toFixed(1)} kWh
            </span>
            <span className="text-xs text-emerald-100 opacity-75">vs now</span>
          </div>
        )}
      </div>

      {/* Metrics row */}
      <div className="grid grid-cols-2 divide-x divide-slate-100 border-b border-slate-100">
        <div className="px-4 py-3">
          <p className="text-xs text-slate-400 font-medium">Intensity</p>
          <p className="text-lg font-bold text-slate-800 mt-0.5">
            {result.predicted_kwh_per_sqm.toFixed(4)}
            <span className="text-xs font-medium text-slate-500 ml-1">kWh/m²</span>
          </p>
        </div>
        <div className="px-4 py-3">
          <p className="text-xs text-slate-400 font-medium">Est. Cost</p>
          <p className="text-lg font-bold text-slate-800 mt-0.5">
            {currency}{result.estimated_cost.toFixed(2)}
          </p>
        </div>
      </div>

      {/* Confidence + refresh */}
      <div className="px-4 py-3 flex items-center justify-between">
        <ConfidenceBadge label={result.confidence_label} lagQuality={result.lag_quality} />
        <button
          onClick={onRefresh}
          disabled={loading}
          className="text-xs text-blue-600 font-semibold hover:text-blue-700 disabled:opacity-50 flex items-center gap-1"
        >
          {loading ? (
            <svg className="animate-spin w-3 h-3" viewBox="0 0 24 24" fill="none">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/>
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/>
            </svg>
          ) : '↺'} Refresh
        </button>
      </div>

      {/* Attribution */}
      <div className="px-4 pb-3">
        <p className="text-xs text-slate-400">{result.model}</p>
      </div>
    </div>
  )
}
