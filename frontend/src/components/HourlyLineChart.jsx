import React, { useState } from 'react'
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
} from 'recharts'
import { format, parseISO } from 'date-fns'

function CustomTooltip({ active, payload }) {
  if (!active || !payload?.length) return null
  const d = payload[0].payload
  return (
    <div className="bg-white border border-slate-200 rounded-lg shadow px-3 py-2 text-xs">
      <p className="font-semibold text-slate-700">{format(parseISO(d.ts), 'EEE MMM d, HH:mm')}</p>
      <p className="text-blue-600">{d.kwh.toFixed(2)} kWh</p>
    </div>
  )
}

export default function HourlyLineChart({ hourlyPredictions, hourlyTimestamps }) {
  const [open, setOpen] = useState(false)

  const data = hourlyTimestamps.map((ts, i) => ({ ts, kwh: hourlyPredictions[i] }))

  return (
    <div>
      <button
        onClick={() => setOpen(o => !o)}
        className="flex items-center gap-1.5 text-xs text-slate-500 hover:text-slate-700 font-medium"
      >
        <svg
          className={`w-3.5 h-3.5 transition-transform ${open ? 'rotate-90' : ''}`}
          fill="none" viewBox="0 0 24 24" stroke="currentColor"
        >
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
        </svg>
        {open ? 'Hide' : 'Show'} hourly breakdown (720 hours)
      </button>
      {open && (
        <div className="mt-2">
          <ResponsiveContainer width="100%" height={160}>
            <LineChart data={data} margin={{ top: 4, right: 4, bottom: 4, left: 8 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
              <XAxis
                dataKey="ts"
                tick={{ fontSize: 8, fill: '#94a3b8' }}
                interval={23}
                tickFormatter={ts => format(parseISO(ts), 'MMM d')}
              />
              <YAxis tick={{ fontSize: 9, fill: '#94a3b8' }} width={36} />
              <Tooltip content={<CustomTooltip />} />
              <Line
                type="monotone"
                dataKey="kwh"
                stroke="#3b82f6"
                strokeWidth={1}
                dot={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  )
}
