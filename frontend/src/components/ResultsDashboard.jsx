import React, { useState, useEffect, useRef, useMemo, lazy, Suspense } from 'react'
import {
  AreaChart, Area, BarChart, Bar, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, ReferenceDot, Legend,
} from 'recharts'
import { format } from 'date-fns'

const HOURS = Array.from({ length: 24 }, (_, i) => {
  if (i === 0) return '12AM'
  if (i === 12) return '12PM'
  if (i < 12) return `${i}AM`
  return `${i - 12}PM`
})

function useCountUp(target, duration = 800, decimals = 0) {
  const [value, setValue] = useState(0)
  const raf = useRef(null)
  useEffect(() => {
    const start = performance.now()
    const animate = (now) => {
      const elapsed = now - start
      const progress = Math.min(elapsed / duration, 1)
      const eased = 1 - Math.pow(1 - progress, 3)
      setValue(parseFloat((eased * target).toFixed(decimals)))
      if (progress < 1) raf.current = requestAnimationFrame(animate)
    }
    raf.current = requestAnimationFrame(animate)
    return () => cancelAnimationFrame(raf.current)
  }, [target])
  return value
}

function SolarBar({ pct }) {
  const [width, setWidth] = useState(0)
  useEffect(() => {
    const t = setTimeout(() => setWidth(pct), 300)
    return () => clearTimeout(t)
  }, [pct])
  return (
    <div className="relative h-3 bg-slate-200 rounded-full overflow-hidden">
      <div
        className="absolute top-0 left-0 h-full bg-gradient-to-r from-amber-400 to-yellow-300 rounded-full transition-all duration-1000 ease-out"
        style={{ width: `${width}%` }}
      />
    </div>
  )
}

function RecommendationItem({ text, delay }) {
  const [visible, setVisible] = useState(false)
  useEffect(() => {
    const t = setTimeout(() => setVisible(true), delay)
    return () => clearTimeout(t)
  }, [delay])
  return (
    <div className={`flex items-start gap-3 transition-all duration-500 ${visible ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-2'}`}>
      <span className="text-blue-500 mt-0.5 flex-shrink-0">•</span>
      <p className="text-sm text-slate-600 leading-relaxed">{text}</p>
    </div>
  )
}

const DemandTooltip = ({ active, payload, label }) => {
  if (active && payload && payload.length) {
    return (
      <div className="bg-white border border-slate-200 rounded-xl px-3 py-2 shadow-lg text-xs">
        <p className="font-semibold text-slate-700">{label}</p>
        {payload.map((p, i) => (
          <p key={i} style={{ color: p.color }} className="font-bold">{p.name}: {p.value?.toFixed(2)} kWh</p>
        ))}
      </div>
    )
  }
  return null
}

function handleExport(results, inputs) {
  const buildingType = results?.building?.type?.replace(/[^a-z0-9]/gi, '_') || 'building'
  const dateStr = format(new Date(), 'yyyy-MM-dd')
  const filename = `energy_report_${buildingType}_${dateStr}.json`
  const blob = new Blob([JSON.stringify({ results, inputs, exported_at: new Date().toISOString() }, null, 2)], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url; a.download = filename; a.click()
  URL.revokeObjectURL(url)
}

export default function ResultsDashboard({ results, inputs, location, inputsChanged, onEdit, onRecalculate }) {
  const [cardVisible, setCardVisible] = useState([false, false, false, false, false, false])

  useEffect(() => {
    [0, 100, 200, 300, 400, 500].forEach((delay, i) => {
      setTimeout(() => {
        setCardVisible(prev => { const n = [...prev]; n[i] = true; return n })
      }, delay)
    })
  }, [])

  if (!results) return null

  const { building, demand, cost, recommendations, period } = results
  const isYear = period.type === 'year'
  const isHour = period.type === 'hour'

  const periodLabel = isYear ? `Year: ${period.year}`
    : isHour ? `${period.date} at ${period.hour}:00`
    : period.type === 'day' ? `Day: ${period.date}`
    : `Month: ${period.month_year}`

  // Chart data
  const chartData = useMemo(() => demand.hourly_kwh.map((kwh, i) => ({
    hour: HOURS[i],
    demand: parseFloat((kwh || 0).toFixed(2)),
  })), [demand.hourly_kwh])

  // Monthly chart for year mode
  const monthlyChartData = useMemo(() => {
    if (!isYear || !demand.monthly_breakdown) return []
    return demand.monthly_breakdown.map(m => ({
      month: m.name.slice(0, 3),
      demand: m.total_kwh,
    }))
  }, [demand.monthly_breakdown, isYear])

  const cardClass = (i) => `transition-all duration-500 ${cardVisible[i] ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-5'}`

  // Energy intensity badge
  const intensityBadge = {
    green: 'bg-emerald-100 text-emerald-700',
    amber: 'bg-amber-100 text-amber-700',
    red: 'bg-red-100 text-red-700',
  }[demand.intensity_color] || 'bg-slate-100 text-slate-600'

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="bg-gradient-to-br from-slate-900 to-blue-900 px-5 py-4 flex-shrink-0">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-white font-bold text-base">Energy Report</h2>
            <p className="text-blue-300 text-xs mt-0.5">{periodLabel}</p>
          </div>
          <div className="flex gap-2">
            {inputsChanged && (
              <button onClick={onRecalculate}
                className="px-3 py-1.5 bg-amber-500 text-white text-xs font-bold rounded-lg hover:bg-amber-600 transition animate-pulse">
                🔄 Recalculate
              </button>
            )}
            <button onClick={onEdit}
              className="px-3 py-1.5 bg-white/10 text-white text-xs font-medium rounded-lg hover:bg-white/20 transition border border-white/20">
              📝 Edit
            </button>
          </div>
        </div>
        {inputsChanged && (
          <div className="mt-2 text-xs text-amber-300 bg-amber-500/20 border border-amber-400/30 rounded-lg px-3 py-1.5">
            ⚠️ Inputs changed — results may be outdated
          </div>
        )}
      </div>

      {/* Cards */}
      <div className="flex-1 overflow-y-auto scrollbar-thin p-4 space-y-4">

        {/* Card 1 — Building Summary */}
        <div className={`rounded-2xl bg-gradient-to-br from-blue-600 to-blue-800 p-5 text-white ${cardClass(0)}`}>
          <div className="flex items-start gap-2 mb-3">
            <span className="text-2xl">🏢</span>
            <div className="flex-1 min-w-0">
              <h3 className="font-bold text-sm leading-tight">{building.type}</h3>
              <p className="text-blue-200 text-xs">{building.sub_type}</p>
            </div>
            <span className={`text-xs font-bold px-2 py-0.5 rounded-full flex-shrink-0 ${intensityBadge}`}>
              {demand.intensity_label}
            </span>
          </div>

          {/* Peak demand warning */}
          {[13,14,15,16,17].includes(demand.peak_hour) && (
            <div className="mb-3 text-xs bg-amber-400/20 border border-amber-400/40 rounded-lg px-3 py-2 text-amber-200">
              ⚠️ Peak demand at {demand.peak_hour}:00. Time-of-use tariffs may apply.
            </div>
          )}

          <div className="grid grid-cols-2 gap-2 text-xs mb-3">
            {[
              ['Area', `${building.sqm.toLocaleString()} m²`],
              ['Floors', building.floors],
              ['Year Built', building.year_built],
              ['Location', `${building.lat.toFixed(3)}, ${building.lng.toFixed(3)}`],
            ].map(([label, val]) => (
              <div key={label} className="bg-white/10 rounded-xl px-3 py-2">
                <div className="text-blue-200 mb-0.5">{label}</div>
                <div className="font-bold text-sm">{val}</div>
              </div>
            ))}
          </div>

          <div className="grid grid-cols-2 gap-2">
            {[
              [isYear ? `${demand.monthly_breakdown?.reduce((a,m)=>a+m.total_kwh,0).toFixed(0)}` : demand.monthly_total.toLocaleString(), isYear ? 'kWh / year' : 'kWh / month'],
              [demand.daily_total.toLocaleString(), 'kWh / day'],
              [`${demand.peak_hour}:00`, 'Peak Hour'],
              [demand.peak_kwh, 'Peak kWh'],
            ].map(([val, label], i) => (
              <div key={i} className="bg-white/15 rounded-xl px-3 py-3 text-center">
                <div className="text-2xl font-black">{val}</div>
                <div className="text-blue-200 text-xs mt-0.5">{label}</div>
              </div>
            ))}
          </div>
        </div>

        {/* Card 2 — Demand Chart */}
        <div className={`rounded-2xl bg-white border border-slate-100 shadow-sm p-5 ${cardClass(1)}`}>
          <h3 className="font-bold text-slate-800 text-sm mb-1">
            {isYear ? 'Monthly Energy Breakdown' : 'Hourly Demand Profile'}
          </h3>
          <p className="text-slate-400 text-xs mb-4">
            {isYear ? '12-month energy consumption' :
             period.type === 'month' ? 'Average daily hourly profile' :
             isHour ? `Snapshot at ${period.hour}:00` : 'Hourly consumption for selected day'}
          </p>

          {isYear && monthlyChartData.length > 0 ? (
            <ResponsiveContainer width="100%" height={180}>
              <BarChart data={monthlyChartData} margin={{ top: 5, right: 5, left: -20, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                <XAxis dataKey="month" tick={{ fontSize: 10, fill: '#94a3b8' }} tickLine={false} axisLine={false} />
                <YAxis tick={{ fontSize: 10, fill: '#94a3b8' }} tickLine={false} axisLine={false} />
                <Tooltip content={<DemandTooltip />} />
                <Bar dataKey="demand" name="Demand" fill="#3b82f6" radius={[3, 3, 0, 0]} isAnimationActive />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <ResponsiveContainer width="100%" height={180}>
              <AreaChart data={chartData} margin={{ top: 5, right: 5, left: -20, bottom: 0 }}>
                <defs>
                  <linearGradient id="demandGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.3} />
                    <stop offset="95%" stopColor="#3b82f6" stopOpacity={0} />
                  </linearGradient>
                  <linearGradient id="solarGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#f59e0b" stopOpacity={0.3} />
                    <stop offset="95%" stopColor="#f59e0b" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                <XAxis dataKey="hour" tick={{ fontSize: 9, fill: '#94a3b8' }} interval={3} tickLine={false} axisLine={false} />
                <YAxis tick={{ fontSize: 10, fill: '#94a3b8' }} tickLine={false} axisLine={false} />
                <Tooltip content={<DemandTooltip />} />
                <Area type="monotone" dataKey="demand" name="Demand" stroke="#3b82f6" strokeWidth={2} fill="url(#demandGrad)" dot={false} activeDot={{ r: 4 }} isAnimationActive />
                {!isHour && demand.peak_hour < chartData.length && (
                  <ReferenceDot
                    x={chartData[demand.peak_hour]?.hour}
                    y={chartData[demand.peak_hour]?.demand}
                    r={5} fill="#ef4444" stroke="white" strokeWidth={2}
                  />
                )}
              </AreaChart>
            </ResponsiveContainer>
          )}
          {!isYear && (
            <p className="text-xs text-slate-400 text-center mt-2">
              🔴 Peak at {HOURS[demand.peak_hour]} ({demand.peak_kwh} kWh)
            </p>
          )}
        </div>

        {/* Card 3 — Cost Estimate */}
        <div className={`rounded-2xl bg-gradient-to-br from-emerald-500 to-green-700 p-5 text-white ${cardClass(2)}`}>
          <div className="flex items-center gap-2 mb-4">
            <span className="text-xl">💰</span>
            <h3 className="font-bold text-sm">Cost Estimate</h3>
          </div>
          <div className="text-center mb-4">
            <div className="text-5xl font-black count-up">
              {cost.currency}{cost.monthly_cost.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </div>
            <div className="text-emerald-200 text-xs mt-1">Estimated Monthly Cost</div>
          </div>
          <div className="grid grid-cols-2 gap-2 text-center text-xs">
            <div className="bg-white/10 rounded-xl p-2">
              <div className="text-emerald-200">Daily Est.</div>
              <div className="font-bold text-sm mt-0.5">{cost.currency}{(cost.monthly_cost / 30).toFixed(2)}</div>
            </div>
            <div className="bg-white/10 rounded-xl p-2">
              <div className="text-emerald-200">Tariff</div>
              <div className="font-bold text-sm mt-0.5">{cost.currency}{cost.tariff}/kWh</div>
            </div>
          </div>
        </div>

        {/* Card 4 — AI Recommendations */}
        <div className={`rounded-2xl bg-white border border-slate-100 shadow-sm p-5 ${cardClass(5)}`}>
          <div className="flex items-center gap-2 mb-4">
            <span className="text-xl">🤖</span>
            <h3 className="font-bold text-slate-800 text-sm">AI Recommendations</h3>
          </div>
          <div className="space-y-3">
            {recommendations.map((rec, i) => (
              <RecommendationItem key={i} text={rec} delay={i * 150 + 500} />
            ))}
          </div>
        </div>

        {/* Footer: model info + export */}
        <div className="flex items-center justify-between pt-1 pb-2">
          <span className="text-xs text-slate-400">
            {results.model_info.model} · v{results.model_info.version} · {results.model_info.framework}
          </span>
          <button
            onClick={() => handleExport(results, inputs)}
            className="px-3 py-1.5 text-xs font-medium text-slate-600 bg-white border border-slate-200 rounded-lg hover:bg-slate-50 transition flex items-center gap-1.5 shadow-sm"
          >
            📥 Export Report
          </button>
        </div>
      </div>
    </div>
  )
}
