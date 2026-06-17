import React, { useState } from 'react'
import { MapPinIcon } from '@heroicons/react/24/solid'

export default function CoordinateInput({ selectedLocation, onLocationSelect, mapRef }) {
  const [activeTab, setActiveTab] = useState('click')
  const [lat, setLat] = useState('')
  const [lng, setLng] = useState('')
  const [error, setError] = useState('')

  const handleGoToLocation = () => {
    setError('')
    const latNum = parseFloat(lat)
    const lngNum = parseFloat(lng)

    if (isNaN(latNum) || isNaN(lngNum)) {
      setError('Please enter valid numbers')
      return
    }
    if (latNum < -90 || latNum > 90) {
      setError('Latitude must be between -90 and 90')
      return
    }
    if (lngNum < -180 || lngNum > 180) {
      setError('Longitude must be between -180 and 180')
      return
    }

    if (mapRef) {
      mapRef.flyTo({
        center: [lngNum, latNum],
        zoom: 16,
        pitch: 45,
        bearing: -17.6,
        speed: 1.4,
      })
    }

    onLocationSelect({ lat: latNum, lng: lngNum })
  }

  return (
    <div className="p-4 border-b border-slate-100">
      <h2 className="text-sm font-bold text-slate-500 uppercase tracking-wider mb-3">
        Select Location
      </h2>

      {/* Tabs */}
      <div className="flex rounded-xl bg-slate-100 p-1 mb-4 gap-1">
        <button
          onClick={() => setActiveTab('click')}
          className={`flex-1 py-2 px-3 rounded-lg text-xs font-semibold transition-all ${
            activeTab === 'click'
              ? 'bg-white text-blue-700 shadow-sm'
              : 'text-slate-500 hover:text-slate-700'
          }`}
        >
          🖱️ Click Map
        </button>
        <button
          onClick={() => setActiveTab('coords')}
          className={`flex-1 py-2 px-3 rounded-lg text-xs font-semibold transition-all ${
            activeTab === 'coords'
              ? 'bg-white text-blue-700 shadow-sm'
              : 'text-slate-500 hover:text-slate-700'
          }`}
        >
          📐 Enter Coords
        </button>
      </div>

      {activeTab === 'click' ? (
        <div className="bg-blue-50 border border-blue-100 rounded-xl p-3 text-sm text-blue-700">
          <p className="flex items-start gap-2">
            <span className="text-lg mt-0.5">👆</span>
            <span>Click anywhere on the 3D map to select a building location. The map will fly to the selected point.</span>
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">Latitude</label>
              <input
                type="number"
                value={lat}
                onChange={(e) => setLat(e.target.value)}
                placeholder="e.g. 51.5074"
                step="any"
                min="-90"
                max="90"
                className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none transition"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">Longitude</label>
              <input
                type="number"
                value={lng}
                onChange={(e) => setLng(e.target.value)}
                placeholder="e.g. -0.1278"
                step="any"
                min="-180"
                max="180"
                className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none transition"
              />
            </div>
          </div>

          {error && (
            <p className="text-xs text-red-500 font-medium">{error}</p>
          )}

          <button
            onClick={handleGoToLocation}
            className="w-full py-2 px-4 bg-blue-600 text-white text-sm font-semibold rounded-lg hover:bg-blue-700 transition-all active:scale-95"
          >
            Go to Location →
          </button>
        </div>
      )}

      {selectedLocation && (
        <div className="mt-3 flex items-center gap-2 bg-emerald-50 border border-emerald-100 rounded-xl px-3 py-2">
          <MapPinIcon className="w-4 h-4 text-emerald-500 flex-shrink-0" />
          <span className="text-xs font-medium text-emerald-700">
            Lat: {selectedLocation.lat.toFixed(4)} &nbsp; Lng: {selectedLocation.lng.toFixed(4)}
          </span>
          <span className="ml-auto w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
        </div>
      )}
    </div>
  )
}
