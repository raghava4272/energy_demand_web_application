import React, { useState } from 'react'
import { format, parseISO } from 'date-fns'

function lerpColor(ratio) {
  // blue → amber gradient
  const r = Math.round(59  + ratio * (245 - 59))
  const g = Math.round(130 + ratio * (158 - 130))
  const b = Math.round(246 - ratio * (246 - 11))
  return `rgb(${r},${g},${b})`
}

export default function DailyBarChart({ dailyKwh, dailyDates, dailyCost }) {
  const [tooltip, setTooltip] = useState(null)

  const max = dailyKwh.reduce((a, b) => Math.max(a, b), 0) || 1
  const min = dailyKwh.reduce((a, b) => Math.min(a, b), max)

  return (
    <div className="relative">
      {/* Bars */}
      <div className="flex items-end gap-px h-36">
        {dailyKwh.map((kwh, i) => {
          const heightPct = Math.max((kwh / max) * 100, 2)
          const ratio     = max === min ? 0.5 : (kwh - min) / (max - min)
          const color     = lerpColor(ratio)
          let label = ''
          try { label = format(parseISO(dailyDates[i]), 'MMM d') } catch { label = '' }

          return (
            <div
              key={i}
              className="flex-1 flex flex-col items-center justify-end cursor-pointer group"
              style={{ height: '100%' }}
              onMouseEnter={() => setTooltip({ i, kwh, label, cost: dailyCost[i] })}
              onMouseLeave={() => setTooltip(null)}
            >
              <div
                style={{ height: `${heightPct}%`, backgroundColor: color, minHeight: 3 }}
                className="w-full rounded-t-sm transition-opacity group-hover:opacity-80"
              />
            </div>
          )
        })}
      </div>

      {/* X-axis labels — every 5th day */}
      <div className="flex gap-px mt-1">
        {dailyDates.map((date, i) => {
          let label = ''
          try { label = i % 5 === 0 ? format(parseISO(date), 'MMM d') : '' } catch { label = '' }
          return (
            <div key={i} className="flex-1 text-center text-[8px] text-slate-400 truncate">
              {label}
            </div>
          )
        })}
      </div>

      {/* Tooltip */}
      {tooltip && (
        <div className="absolute top-0 left-1/2 -translate-x-1/2 bg-slate-800 text-white text-xs rounded-lg px-3 py-2 shadow-lg pointer-events-none z-10 whitespace-nowrap">
          <p className="font-semibold">{tooltip.label}</p>
          <p>{tooltip.kwh.toFixed(1)} kWh</p>
          <p className="text-emerald-300">${(tooltip.cost ?? 0).toFixed(2)}</p>
        </div>
      )}

      {/* Y-axis hint */}
      <div className="flex justify-between mt-1 text-[8px] text-slate-400">
        <span>0</span>
        <span>{Math.round(max).toLocaleString()} kWh</span>
      </div>
    </div>
  )
}
