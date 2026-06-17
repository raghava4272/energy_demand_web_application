import React, { useState, useMemo, useEffect, useCallback } from 'react'
import { CheckCircleIcon, ChevronDownIcon, ChevronUpIcon } from '@heroicons/react/24/solid'
import { addDays, format } from 'date-fns'
import WeatherWidget from './WeatherWidget'

const PRIMARY_SUBTYPES = {
  'Education': ['College/University', 'K-12 School', 'Other - Education', 'Pre-school/Daycare', 'Vocational School'],
  'Entertainment/public assembly': ['Aquarium', 'Bowling Alley', 'Convention Center', 'Fitness Center/Health Club/Gym', 'Movie Theater', 'Museum', 'Other - Entertainment/Public Assembly', 'Other - Recreation', 'Performing Arts', 'Race Track', 'Roller Rink', 'Social/Meeting Hall', 'Stadium (Closed)', 'Stadium (Open)', 'Swimming Pool', 'Zoo'],
  'Food sales and service': ['Bar/Nightclub', 'Fast Food Restaurant', 'Food Service', 'Grocery Store/Food Market', 'Other - Food Sales and Service', 'Other - Restaurant/Bar', 'Restaurant', 'Supermarket/Grocery Store (No Gas)'],
  'Healthcare': ['Ambulatory Surgical Center', 'Hospital (General Medical and Surgical)', 'Medical Office', 'Other - Healthcare', 'Other/Specialty Hospital', 'Outpatient Rehabilitation/Physical Therapy', 'Urgent Care/Clinic/Other Outpatient'],
  'Lodging/residential': ['Barracks', 'Hotel', 'Other - Lodging/Residential', 'Residence Hall/Dormitory', 'Residential Care Facility', 'Senior Care Community', 'Single Family Home'],
  'Manufacturing/industrial': ['Distribution Center', 'Energy/Power Station', 'Manufacturing/Industrial Plant', 'Other - Manufacturing/Industrial', 'Wastewater Treatment Plant'],
  'Mixed use': ['Mixed Use Predominantly Commercial', 'Mixed Use Predominantly Residential'],
  'Nonenergy': ['Other - Utility'],
  'Office': ['Financial Office', 'Office', 'Other - Office'],
  'Other': ['Other - Mall', 'Other/Specialty Hospital'],
  'Parking': ['Parking'],
  'Public assembly': ['Courthouse', 'Fire Station', 'Library', 'Other - Public Assembly', 'Police Station', 'Prison/Incarceration', 'Transportation Terminal/Station', 'Worship Facility'],
  'Retail': ['Automobile Dealership', 'Convenience Store with Gas Station', 'Convenience Store without Gas Station', 'Enclosed Mall', 'Lifestyle Center', 'Other - Retail/Mall', 'Retail Store', 'Strip Mall', 'Wholesale Club/Supercenter'],
  'Services': ['Mailing Center/Post Office', 'Other - Services', 'Personal Services (Laundry, Dry Cleaning, etc.)', 'Repair Services (Vehicle, Shoe, Locksmith, etc.)', 'Veterinary Office'],
  'Technology/science': ['Data Center', 'Laboratory', 'Other - Technology/Science'],
  'Warehouse/storage': ['Non-Refrigerated Warehouse', 'Other - Warehouse/Storage', 'Refrigerated Warehouse', 'Self-Storage Facility'],
}
const PRIMARY_TYPES = Object.keys(PRIMARY_SUBTYPES)

const HOURS_OPTIONS = Array.from({ length: 24 }, (_, i) => {
  if (i === 0) return { value: 0, label: '12:00 AM' }
  if (i === 12) return { value: 12, label: '12:00 PM' }
  return { value: i, label: i < 12 ? `${i}:00 AM` : `${i - 12}:00 PM` }
})

function getAgeInfo(year) {
  if (!year || isNaN(year)) return null
  const age = 2026 - parseInt(year)
  let era, color
  if (year < 1950) { era = 'Pre-modern (likely poor insulation)'; color = 'red' }
  else if (year < 1970) { era = 'Post-war construction'; color = 'red' }
  else if (year < 1990) { era = '1970s–80s energy standards'; color = 'amber' }
  else if (year < 2005) { era = 'Modern construction'; color = 'emerald' }
  else { era = 'Contemporary building'; color = 'emerald' }
  return { age, era, color }
}

function StepIndicator({ step, label, complete, active }) {
  return (
    <div className={`flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
      complete ? 'text-emerald-700 bg-emerald-50' :
      active ? 'text-blue-700 bg-blue-50' : 'text-slate-400'
    }`}>
      {complete
        ? <CheckCircleIcon className="w-4 h-4 text-emerald-500" />
        : <span className={`w-5 h-5 rounded-full border-2 flex items-center justify-center text-xs ${
            active ? 'border-blue-500 text-blue-600' : 'border-slate-300 text-slate-400'
          }`}>{step}</span>
      }
      {label}
    </div>
  )
}

function SectionCard({ title, number, complete, active, children }) {
  return (
    <div className={`rounded-xl border transition-all mb-3 ${
      complete ? 'border-emerald-200 bg-emerald-50/30' :
      active ? 'border-blue-200 bg-blue-50/20' : 'border-slate-100 bg-slate-50/50'
    }`}>
      <div className="flex items-center gap-2 px-4 py-3 border-b border-inherit">
        <div className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold ${
          complete ? 'bg-emerald-500 text-white' : active ? 'bg-blue-500 text-white' : 'bg-slate-200 text-slate-500'
        }`}>{complete ? '✓' : number}</div>
        <span className={`text-sm font-semibold ${complete ? 'text-emerald-700' : active ? 'text-blue-700' : 'text-slate-500'}`}>
          {title}
        </span>
        {complete && <CheckCircleIcon className="w-4 h-4 text-emerald-500 ml-auto" />}
      </div>
      <div className="px-4 py-3">{children}</div>
    </div>
  )
}

export default function BuildingPanel({ selectedLocation, onPredict, onInputChange, loading, hasResults, inputsChanged }) {
  const tomorrow = format(addDays(new Date(), 1), 'yyyy-MM-dd')
  const nextMonthDate = addDays(new Date(), 31)
  const nextMonth = nextMonthDate.getMonth() + 1
  const nextYear = nextMonthDate.getFullYear()

  const [primaryType, setPrimaryType] = useState('')
  const [subType, setSubType] = useState('')
  const [subSearch, setSubSearch] = useState('')
  const [sqm, setSqm] = useState('')
  const [floors, setFloors] = useState('')
  const [yearBuilt, setYearBuilt] = useState('')
  const [periodType, setPeriodType] = useState('day')
  const [date, setDate] = useState(tomorrow)
  const [selectedHour, setSelectedHour] = useState(12)
  const [month, setMonth] = useState(nextMonth)
  const [year, setYear] = useState(nextYear)
  const [tariff, setTariff] = useState('0.12')
  const [currency, setCurrency] = useState('$')
  const [optionsExpanded, setOptionsExpanded] = useState(false)
  const [tariffLoading, setTariffLoading] = useState(false)
  const [tariffSource, setTariffSource] = useState(null)

  const notifyChange = () => { if (onInputChange) onInputChange() }

  const fetchEnergyPrice = useCallback(async () => {
    if (!selectedLocation) return
    setTariffLoading(true)
    try {
      const resp = await fetch(`http://localhost:8000/api/energy-price?lat=${selectedLocation.lat}&lng=${selectedLocation.lng}`)
      if (!resp.ok) return
      const data = await resp.json()
      setTariff(String(data.tariff_per_kwh))
      setTariffSource(data.source)
    } catch {
      // silent — keep current tariff
    } finally {
      setTariffLoading(false)
    }
  }, [selectedLocation])

  useEffect(() => { fetchEnergyPrice() }, [fetchEnergyPrice])

  // Sub-type filtering
  const availableSubs = useMemo(() => {
    const all = PRIMARY_SUBTYPES[primaryType] || []
    if (!subSearch.trim()) return all
    return all.filter(s => s.toLowerCase().includes(subSearch.toLowerCase()))
  }, [primaryType, subSearch])

  // Validation
  const sqmNum = parseFloat(sqm)
  const floorsNum = parseInt(floors)
  const yearNum = parseInt(yearBuilt)
  const sqmError = sqm && sqmNum < 50 ? 'Area seems too small' : ''
  const floorsError = floors && (floorsNum < 1 || floorsNum > 200) ? 'Must be between 1 and 200' : ''
  const yearError = yearBuilt && (yearNum < 1800 || yearNum > 2024) ? 'Please enter a valid year (1800–2024)' : ''

  // sqm per floor warning
  const sqmPerFloor = (sqm && floors && floorsNum > 0) ? sqmNum / floorsNum : null
  const sqmPerFloorWarning = sqmPerFloor !== null && (sqmPerFloor < 50 || sqmPerFloor > 5000)
    ? `⚠️ ${Math.round(sqmPerFloor)} m² per floor seems unusual. Please verify.` : ''

  // Age info
  const ageInfo = getAgeInfo(yearNum)

  const sec1Complete = !!(primaryType && subType)
  const sec2Complete = !!(sqm && sqmNum >= 50 && floors && floorsNum >= 1 && floorsNum <= 200 && yearBuilt && yearNum >= 1800 && yearNum <= 2024)
  const sec3Complete = !!(
    periodType === 'day' ? date :
    periodType === 'hour' ? (date && selectedHour >= 0 && selectedHour <= 23) :
    periodType === 'year' ? (year >= 2024) :
    (month >= 1 && month <= 12 && year >= 2024 && year <= 2100)
  )

  const canPredict = sec1Complete && sec2Complete && sec3Complete && !loading

  const handlePrimaryChange = (val) => {
    setPrimaryType(val)
    setSubType('')
    setSubSearch('')
    notifyChange()
  }

  // Weather widget date: use selected date if day/hour, or first of selected month
  const weatherDate = periodType === 'day' || periodType === 'hour'
    ? date
    : periodType === 'month' ? `${year}-${String(month).padStart(2, '0')}-01`
    : periodType === 'year' ? `${year}-06-15`
    : date

  const handlePredict = () => {
    if (!canPredict) return
    if (navigator.vibrate) navigator.vibrate(50)
    onPredict({
      primaryType, subType,
      sqm: sqmNum,
      floors: floorsNum,
      yearBuilt: yearNum,
      periodType,
      date: (periodType === 'day' || periodType === 'hour') ? date : null,
      hour: periodType === 'hour' ? selectedHour : null,
      month: periodType === 'month' ? parseInt(month) : null,
      year: (periodType === 'month' || periodType === 'year') ? parseInt(year) : null,
      tariff: parseFloat(tariff) || 0.12,
      currency: currency || '$',
    })
  }

  const inputClass = "w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none transition bg-white"
  const selectClass = "w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none transition bg-white appearance-none"

  return (
    <div className="p-4">
      {/* Progress row */}
      <div className="flex flex-wrap gap-1 mb-4">
        <StepIndicator step="1" label="Type" complete={sec1Complete} active={!sec1Complete} />
        <StepIndicator step="2" label="Details" complete={sec2Complete} active={sec1Complete && !sec2Complete} />
        <StepIndicator step="3" label="Period" complete={sec3Complete} active={sec2Complete && !sec3Complete} />
        <StepIndicator step="4" label="Options" complete={false} active={sec3Complete} />
      </div>

      {/* Section 1 */}
      <SectionCard title="Building Type" number="1" complete={sec1Complete} active={!sec1Complete}>
        <div className="space-y-3">
          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">Primary Type *</label>
            <div className="relative">
              <select value={primaryType} onChange={(e) => handlePrimaryChange(e.target.value)} className={selectClass}>
                <option value="">Select primary type...</option>
                {PRIMARY_TYPES.map(t => <option key={t} value={t}>{t}</option>)}
              </select>
              <ChevronDownIcon className="absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400 pointer-events-none" />
            </div>
          </div>

          {primaryType && (
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">Sub Type *</label>
              <input
                type="text"
                value={subSearch}
                onChange={e => setSubSearch(e.target.value)}
                placeholder="Search sub-type..."
                className={`${inputClass} mb-1.5`}
              />
              <div className="relative">
                <select
                  value={subType}
                  onChange={(e) => { setSubType(e.target.value); notifyChange() }}
                  className={selectClass}
                  size={availableSubs.length > 0 && subSearch ? Math.min(availableSubs.length + 1, 6) : 1}
                >
                  <option value="">Select sub type...</option>
                  {availableSubs.map(t => <option key={t} value={t}>{t}</option>)}
                </select>
                {!subSearch && <ChevronDownIcon className="absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400 pointer-events-none" />}
              </div>
            </div>
          )}
        </div>
      </SectionCard>

      {/* Section 2 */}
      <SectionCard title="Building Details" number="2" complete={sec2Complete} active={sec1Complete && !sec2Complete}>
        <div className="space-y-3">
          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">Floor Area (m²) *</label>
            <input
              type="number"
              value={sqm}
              onChange={(e) => { setSqm(e.target.value); notifyChange() }}
              placeholder="e.g. 2500"
              min="50"
              className={`${inputClass} ${sqmError ? 'border-red-300 focus:ring-red-500' : ''}`}
            />
            {sqmError && <p className="text-xs text-red-500 mt-1">{sqmError}</p>}
            {sqmPerFloorWarning && <p className="text-xs text-amber-600 mt-1">{sqmPerFloorWarning}</p>}
            <p className="text-xs text-slate-400 mt-1">
              Tip: Typical office floor plate is 500–2000 m². A 10-storey building with 1000 m² footprint = 10,000 m² total.
            </p>
          </div>

          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">Floors *</label>
              <input
                type="number"
                value={floors}
                onChange={(e) => { setFloors(e.target.value); notifyChange() }}
                placeholder="e.g. 5"
                min="1" max="200"
                className={`${inputClass} ${floorsError ? 'border-red-300 focus:ring-red-500' : ''}`}
              />
              {floorsError && <p className="text-xs text-red-500 mt-1">{floorsError}</p>}
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">Year Built *</label>
              <input
                type="number"
                value={yearBuilt}
                onChange={(e) => { setYearBuilt(e.target.value); notifyChange() }}
                placeholder="e.g. 1990"
                min="1800" max="2024"
                className={`${inputClass} ${yearError ? 'border-red-300 focus:ring-red-500' : ''}`}
              />
              {yearError && <p className="text-xs text-red-500 mt-1">{yearError}</p>}
              {ageInfo && !yearError && (
                <p className={`text-xs mt-1 font-medium ${
                  ageInfo.color === 'red' ? 'text-red-500' :
                  ageInfo.color === 'amber' ? 'text-amber-600' : 'text-emerald-600'
                }`}>
                  {ageInfo.age} yrs · {ageInfo.era}
                </p>
              )}
            </div>
          </div>

        </div>
      </SectionCard>

      {/* Section 3 */}
      <SectionCard title="Planning Period" number="3" complete={sec3Complete} active={sec2Complete && !sec3Complete}>
        <div className="space-y-3">
          {/* Mode toggle — 4 options in 2x2 grid */}
          <div className="grid grid-cols-2 gap-1 rounded-xl bg-slate-100 p-1">
            {[
              { key: 'hour', label: '⏱️ Hour' },
              { key: 'day', label: '📅 Day' },
              { key: 'month', label: '📆 Month' },
              { key: 'year', label: '📊 Year' },
            ].map(({ key, label }) => (
              <button
                key={key}
                onClick={() => { setPeriodType(key); notifyChange() }}
                className={`py-2 text-xs font-semibold rounded-lg transition-all ${
                  periodType === key ? 'bg-white text-blue-700 shadow-sm' : 'text-slate-500 hover:text-slate-700'
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          {(periodType === 'hour' || periodType === 'day') && (
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">Select Date *</label>
              <input
                type="date"
                value={date}
                min={tomorrow}
                onChange={(e) => { setDate(e.target.value); notifyChange() }}
                className={inputClass}
              />
            </div>
          )}

          {periodType === 'hour' && (
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">Select Hour *</label>
              <div className="relative">
                <select
                  value={selectedHour}
                  onChange={(e) => { setSelectedHour(parseInt(e.target.value)); notifyChange() }}
                  className={selectClass}
                >
                  {HOURS_OPTIONS.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
                </select>
                <ChevronDownIcon className="absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400 pointer-events-none" />
              </div>
            </div>
          )}

          {periodType === 'month' && (
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-xs font-medium text-slate-500 mb-1">Month *</label>
                <div className="relative">
                  <select value={month} onChange={(e) => { setMonth(parseInt(e.target.value)); notifyChange() }} className={selectClass}>
                    {['January','February','March','April','May','June','July','August','September','October','November','December'].map((m, i) => (
                      <option key={m} value={i + 1}>{m}</option>
                    ))}
                  </select>
                  <ChevronDownIcon className="absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400 pointer-events-none" />
                </div>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-500 mb-1">Year *</label>
                <input
                  type="number" value={year} min="2024" max="2100"
                  onChange={(e) => { setYear(parseInt(e.target.value)); notifyChange() }}
                  className={inputClass}
                />
              </div>
            </div>
          )}

          {periodType === 'year' && (
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">Year *</label>
              <input
                type="number" value={year} min="2024" max="2100"
                onChange={(e) => { setYear(parseInt(e.target.value)); notifyChange() }}
                className={inputClass}
              />
              <p className="text-xs text-slate-400 mt-1">
                Note: Year prediction uses climate normals for months beyond the 2-week forecast window.
              </p>
            </div>
          )}
        </div>
      </SectionCard>

      {/* Weather widget — shown between period and options once location+date known */}
      <WeatherWidget location={selectedLocation} date={weatherDate} />

      {/* Section 4 — Optional */}
      <div className="rounded-xl border border-slate-100 mb-4">
        <button
          onClick={() => setOptionsExpanded(!optionsExpanded)}
          className="w-full flex items-center gap-2 px-4 py-3 text-left"
        >
          <div className="w-6 h-6 rounded-full bg-slate-200 flex items-center justify-center text-xs font-bold text-slate-500">4</div>
          <span className="text-sm font-semibold text-slate-500 flex-1">⚙️ Cost and Solar Options</span>
          <span className="text-xs text-slate-400">(optional)</span>
          {optionsExpanded ? <ChevronUpIcon className="w-4 h-4 text-slate-400" /> : <ChevronDownIcon className="w-4 h-4 text-slate-400" />}
        </button>

        {optionsExpanded && (
          <div className="px-4 pb-4 space-y-3 border-t border-slate-100">
            <div className="grid grid-cols-2 gap-2 pt-3">
              <div>
                <label className="block text-xs font-medium text-slate-500 mb-1 flex items-center gap-1.5">
                  Tariff ($/kWh)
                  {tariffLoading && (
                    <svg className="animate-spin w-3 h-3 text-slate-400" viewBox="0 0 24 24" fill="none">
                      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/>
                      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/>
                    </svg>
                  )}
                  {!tariffLoading && tariffSource === 'electricity_maps' && (
                    <span className="bg-emerald-100 text-emerald-700 text-[10px] font-bold px-1.5 py-0.5 rounded-full leading-none">Live</span>
                  )}
                  {!tariffLoading && tariffSource === 'static_fallback' && (
                    <span className="bg-amber-100 text-amber-700 text-[10px] font-bold px-1.5 py-0.5 rounded-full leading-none">Est.</span>
                  )}
                </label>
                <input
                  type="number" value={tariff}
                  onChange={(e) => { setTariff(e.target.value); setTariffSource(null); notifyChange() }}
                  step="0.01" min="0" placeholder="0.12"
                  className={inputClass}
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-500 mb-1">Currency</label>
                <input
                  type="text" value={currency}
                  onChange={(e) => { setCurrency(e.target.value); notifyChange() }}
                  maxLength={3} placeholder="$"
                  className={inputClass}
                />
              </div>
            </div>

          </div>
        )}
      </div>

      {/* Status message */}
      {!canPredict && !loading && (
        <div className="text-xs text-amber-600 bg-amber-50 border border-amber-200 rounded-lg px-3 py-2 mb-3 text-center">
          Complete: {sec1Complete ? '✓ Type' : '✗ Type'} • {sec2Complete ? '✓ Details' : '✗ Details'} • {sec3Complete ? '✓ Period' : '✗ Period'}
        </div>
      )}

      {/* Predict Button */}
      <button
        onClick={handlePredict}
        disabled={!canPredict}
        className={`w-full py-3 px-4 rounded-xl text-sm font-bold transition-all ${
          canPredict
            ? 'bg-blue-600 text-white hover:bg-blue-700 active:scale-95 predict-pulse shadow-lg shadow-blue-200'
            : 'bg-slate-100 text-slate-400 cursor-not-allowed'
        }`}
      >
        {loading ? (
          <span className="flex items-center justify-center gap-2">
            <svg className="animate-spin w-4 h-4" viewBox="0 0 24 24" fill="none">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/>
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/>
            </svg>
            Analyzing...
          </span>
        ) : hasResults && inputsChanged ? '🔄 Recalculate'
          : periodType === 'year' ? '📊 Predict Full Year'
          : periodType === 'hour' ? '⚡ Predict Single Hour'
          : '⚡ Predict Energy Demand'
        }
      </button>

      {!canPredict && !loading && (
        <p className="text-xs text-slate-400 text-center mt-2">Complete sections 1–3 to enable prediction</p>
      )}
    </div>
  )
}
