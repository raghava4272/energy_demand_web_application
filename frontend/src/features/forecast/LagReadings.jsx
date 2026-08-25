import React from 'react'

function LagField({ label, sublabel, value, onChange }) {
  const ok = parseFloat(value) > 0
  const touched = value !== ''

  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between">
        <label className="text-xs font-medium text-slate-600">{label}</label>
        {touched && (
          <span
            className={`text-xs font-semibold px-2 py-0.5 rounded-full ${
              ok
                ? 'bg-emerald-100 text-emerald-700'
                : 'bg-amber-100 text-amber-700'
            }`}
          >
            {ok ? '✓ Good' : '⚠ Zero'}
          </span>
        )}
      </div>
      <input
        type="number"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder="0"
        min="0"
        step="0.1"
        className={`w-full px-3 py-2 text-sm border rounded-lg outline-none transition focus:ring-2 focus:ring-blue-500 focus:border-transparent ${
          touched && !ok
            ? 'border-amber-300 bg-amber-50'
            : 'border-slate-200 bg-white'
        }`}
      />
      <p className="text-xs text-slate-400">{sublabel}</p>
    </div>
  )
}

export default function LagReadings({ lag1, lag24, lag168, setLag1, setLag24, setLag168 }) {
  const allZero =
    parseFloat(lag1) === 0 &&
    parseFloat(lag24) === 0 &&
    parseFloat(lag168) === 0 &&
    lag1 !== '' && lag24 !== '' && lag168 !== ''

  return (
    <div className="space-y-4">
      <p className="text-xs text-slate-500 leading-relaxed">
        These are your actual meter readings, not averages. Enter the kWh consumed
        in each of those hours.
      </p>

      <LagField
        label="1 hour ago (kWh)"
        sublabel="Consumption in the most recent completed hour"
        value={lag1}
        onChange={setLag1}
      />
      <LagField
        label="24 hours ago — same time yesterday (kWh)"
        sublabel="Same hour yesterday"
        value={lag24}
        onChange={setLag24}
      />
      <LagField
        label="168 hours ago — same time last week (kWh)"
        sublabel="Same hour one week ago"
        value={lag168}
        onChange={setLag168}
      />

      {allZero && (
        <div className="bg-amber-50 border border-amber-200 rounded-lg px-3 py-2.5 text-xs text-amber-700">
          Forecast accuracy is reduced without meter history. Enter real readings
          for best results.
        </div>
      )}
    </div>
  )
}
