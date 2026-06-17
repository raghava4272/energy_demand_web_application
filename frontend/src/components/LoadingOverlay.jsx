import React from 'react'

const STEPS = [
  { icon: '🌤️', label: 'Fetching weather data for your location...' },
  { icon: '🤖', label: 'Running AI energy model...' },
  { icon: '☀️', label: 'Calculating costs and solar coverage...' },
]

export default function LoadingOverlay({ step, progress }) {
  return (
    <div className="absolute inset-0 bg-slate-900/75 backdrop-blur-sm flex flex-col items-center justify-center z-30 animate-fade-in">
      <div className="bg-white rounded-2xl shadow-2xl p-8 max-w-sm w-full mx-4">
        {/* Spinning icon */}
        <div className="flex justify-center mb-6">
          <div className="relative w-16 h-16">
            <svg className="animate-spin w-16 h-16 text-blue-600" viewBox="0 0 24 24" fill="none">
              <circle className="opacity-20" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="3"/>
              <path className="opacity-80" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/>
            </svg>
            <div className="absolute inset-0 flex items-center justify-center text-2xl">
              {STEPS[step]?.icon}
            </div>
          </div>
        </div>

        <h3 className="text-center font-bold text-slate-800 text-base mb-1">
          Predicting Energy Demand
        </h3>
        <p className="text-center text-slate-500 text-sm mb-5 min-h-[40px]">
          {STEPS[step]?.label}
        </p>

        {/* Progress bar */}
        <div className="relative h-2 bg-slate-100 rounded-full overflow-hidden">
          <div
            className="absolute top-0 left-0 h-full bg-gradient-to-r from-blue-500 to-cyan-400 rounded-full progress-bar"
            style={{ width: `${progress}%` }}
          />
        </div>
        <div className="flex justify-between mt-1">
          <span className="text-xs text-slate-400 font-medium">{Math.round(progress)}%</span>
          <span className="text-xs text-slate-400">AI Model v2</span>
        </div>

        {/* Step indicators */}
        <div className="mt-4 space-y-2">
          {STEPS.map((s, i) => (
            <div key={i} className={`flex items-center gap-2 text-xs transition-all ${
              i < step ? 'text-emerald-600' : i === step ? 'text-blue-600 font-medium' : 'text-slate-300'
            }`}>
              <span className={`w-4 h-4 rounded-full flex items-center justify-center text-xs flex-shrink-0 ${
                i < step ? 'bg-emerald-100' : i === step ? 'bg-blue-100' : 'bg-slate-100'
              }`}>
                {i < step ? '✓' : i + 1}
              </span>
              {s.label}
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
