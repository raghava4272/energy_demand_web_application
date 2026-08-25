import React, { useEffect, useRef, useState } from 'react'
import mapboxgl from 'mapbox-gl'

const TOKEN = import.meta.env.VITE_MAPBOX_TOKEN
const DEFAULT_LNG = -0.1278
const DEFAULT_LAT = 51.5074
const DEFAULT_ZOOM = 14

function makeMarkerEl() {
  const el = document.createElement('div')
  el.className = 'custom-marker'
  el.innerHTML = `
    <div style="width:32px;height:40px;display:flex;flex-direction:column;align-items:center;animation:markerDrop 0.4s ease-out">
      <svg width="32" height="36" viewBox="0 0 32 36" fill="none" xmlns="http://www.w3.org/2000/svg">
        <ellipse cx="16" cy="34" rx="6" ry="2" fill="rgba(0,0,0,0.25)"/>
        <path d="M16 0C9.373 0 4 5.373 4 12c0 9 12 24 12 24S28 21 28 12C28 5.373 22.627 0 16 0z" fill="#ef4444"/>
        <circle cx="16" cy="12" r="5" fill="white"/>
      </svg>
    </div>`
  el.style.cursor = 'pointer'
  return el
}

export default function Map3D({ onLocationSelect, onMapReady, selectedLocation }) {
  const mapContainer = useRef(null)
  const map = useRef(null)
  const marker = useRef(null)
  const tooltip = useRef(null)
  const [mapLoaded, setMapLoaded] = useState(false)
  const [tokenMissing, setTokenMissing] = useState(false)

  useEffect(() => {
    if (!TOKEN) { setTokenMissing(true); return }

    mapboxgl.accessToken = TOKEN

    map.current = new mapboxgl.Map({
      container: mapContainer.current,
      style: 'mapbox://styles/mapbox/dark-v11',
      center: [DEFAULT_LNG, DEFAULT_LAT],
      zoom: DEFAULT_ZOOM,
      pitch: 45,
      bearing: -17.6,
      antialias: true,
    })

    map.current.addControl(new mapboxgl.NavigationControl(), 'top-right')
    map.current.addControl(new mapboxgl.ScaleControl({ maxWidth: 100, unit: 'metric' }), 'bottom-right')

    map.current.on('load', () => {
      // 3D buildings
      map.current.addLayer({
        id: '3d-buildings',
        source: 'composite',
        'source-layer': 'building',
        filter: ['==', 'extrude', 'true'],
        type: 'fill-extrusion',
        minzoom: 14,
        paint: {
          'fill-extrusion-color': '#aaa',
          'fill-extrusion-height': ['interpolate', ['linear'], ['zoom'], 14, 0, 14.05, ['get', 'height']],
          'fill-extrusion-base': ['interpolate', ['linear'], ['zoom'], 14, 0, 14.05, ['get', 'min_height']],
          'fill-extrusion-opacity': 0.8,
        },
      })

      // Building footprint highlight (2D outline at base) — Mod 6A
      map.current.addLayer({
        id: 'building-footprint-highlight',
        source: 'composite',
        'source-layer': 'building',
        type: 'fill',
        minzoom: 14,
        paint: {
          'fill-color': '#06b6d4',
          'fill-opacity': 0,
          'fill-outline-color': '#06b6d4',
        },
        filter: ['==', ['id'], ''],
      })

      // Hover highlight layer
      map.current.addLayer({
        id: 'building-hover',
        source: 'composite',
        'source-layer': 'building',
        type: 'fill-extrusion',
        minzoom: 14,
        paint: {
          'fill-extrusion-color': '#06b6d4',
          'fill-extrusion-height': ['interpolate', ['linear'], ['zoom'], 14, 0, 14.05, ['get', 'height']],
          'fill-extrusion-base': ['interpolate', ['linear'], ['zoom'], 14, 0, 14.05, ['get', 'min_height']],
          'fill-extrusion-opacity': 0,
        },
        filter: ['==', ['id'], ''],
      })

      // Sky
      map.current.addLayer({
        id: 'sky', type: 'sky',
        paint: { 'sky-type': 'atmosphere', 'sky-atmosphere-sun': [0, 0], 'sky-atmosphere-sun-intensity': 15 },
      })

      setMapLoaded(true)
      if (onMapReady) onMapReady(map.current)
    })

    // Hover tooltip — Mod 6D
    const tooltipEl = document.createElement('div')
    tooltipEl.style.cssText = `
      position: absolute; pointer-events: none; z-index: 10;
      background: rgba(15,23,42,0.85); color: white;
      padding: 6px 10px; border-radius: 8px; font-size: 12px;
      font-family: Inter, sans-serif; white-space: nowrap;
      backdrop-filter: blur(4px); display: none;
      box-shadow: 0 4px 12px rgba(0,0,0,0.3);
    `
    tooltip.current = tooltipEl
    mapContainer.current?.appendChild(tooltipEl)

    map.current.on('mousemove', (e) => {
      const features = map.current.queryRenderedFeatures(e.point, { layers: ['3d-buildings'] })
      const rect = mapContainer.current?.getBoundingClientRect()
      if (!rect) return

      if (features.length > 0) {
        tooltipEl.textContent = 'Click to select this location'
        tooltipEl.style.display = 'block'
        tooltipEl.style.left = `${e.originalEvent.clientX - rect.left + 12}px`
        tooltipEl.style.top = `${e.originalEvent.clientY - rect.top - 36}px`

        // Highlight hovered building
        map.current.setPaintProperty('building-hover', 'fill-extrusion-opacity', 0.35)
        map.current.setFilter('building-hover', ['==', ['id'], features[0].id])
        map.current.getCanvas().style.cursor = 'pointer'
      } else {
        tooltipEl.style.display = 'none'
        map.current.setPaintProperty('building-hover', 'fill-extrusion-opacity', 0)
        map.current.setFilter('building-hover', ['==', ['id'], ''])
        map.current.getCanvas().style.cursor = ''
      }
    })

    map.current.on('mouseleave', () => {
      if (tooltipEl) tooltipEl.style.display = 'none'
    })

    // Click handler
    map.current.on('click', (e) => {
      const { lng, lat } = e.lngLat

      // Query clicked building for footprint highlight — Mod 6A
      const features = map.current.queryRenderedFeatures(e.point, { layers: ['3d-buildings'] })
      if (features.length > 0) {
        const fid = features[0].id
        map.current.setFilter('building-footprint-highlight', ['==', ['id'], fid])
        map.current.setPaintProperty('building-footprint-highlight', 'fill-opacity', 0.3)
      } else {
        map.current.setPaintProperty('building-footprint-highlight', 'fill-opacity', 0)
      }

      if (marker.current) marker.current.remove()
      marker.current = new mapboxgl.Marker({ element: makeMarkerEl(), anchor: 'bottom' })
        .setLngLat([lng, lat])
        .addTo(map.current)

      map.current.flyTo({ center: [lng, lat], zoom: 16, pitch: 45, bearing: -17.6, speed: 1.4, curve: 1.4 })
      onLocationSelect({ lat, lng })
    })

    return () => {
      if (marker.current) marker.current.remove()
      if (map.current) map.current.remove()
    }
  }, [])

  // Geocoder search
  useEffect(() => {
    if (!mapLoaded || !TOKEN) return
    try {
      const wrapper = document.createElement('div')
      wrapper.style.cssText = 'position:absolute;top:12px;left:12px;z-index:10;display:flex;gap:8px;'

      const input = document.createElement('input')
      input.type = 'text'
      input.placeholder = '🔍 Search city or address...'
      input.style.cssText = `
        width:280px;padding:10px 14px;border-radius:12px;border:none;
        background:rgba(255,255,255,0.95);backdrop-filter:blur(8px);
        font-family:Inter,sans-serif;font-size:14px;color:#1e293b;
        box-shadow:0 4px 24px rgba(0,0,0,0.3);outline:none;`

      let suggestionsEl = null
      let debounceTimer = null

      input.addEventListener('input', (e) => {
        clearTimeout(debounceTimer)
        const query = e.target.value.trim()
        if (!query || query.length < 3) { if (suggestionsEl) suggestionsEl.style.display = 'none'; return }
        debounceTimer = setTimeout(async () => {
          try {
            const resp = await fetch(`https://api.mapbox.com/geocoding/v5/mapbox.places/${encodeURIComponent(query)}.json?access_token=${TOKEN}&autocomplete=true&limit=5`)
            const data = await resp.json()
            if (!suggestionsEl) {
              suggestionsEl = document.createElement('div')
              suggestionsEl.style.cssText = `position:absolute;top:44px;left:0;width:280px;background:white;border-radius:12px;box-shadow:0 8px 32px rgba(0,0,0,0.2);overflow:hidden;z-index:100;`
              wrapper.appendChild(suggestionsEl)
            }
            suggestionsEl.innerHTML = ''
            suggestionsEl.style.display = 'block'
            if (!data.features?.length) { suggestionsEl.style.display = 'none'; return }
            data.features.forEach(f => {
              const item = document.createElement('div')
              item.style.cssText = `padding:10px 14px;font-size:13px;font-family:Inter,sans-serif;cursor:pointer;border-bottom:1px solid #f1f5f9;color:#1e293b;line-height:1.4;`
              item.innerHTML = `<div style="font-weight:500">${f.text}</div><div style="color:#64748b;font-size:12px">${f.place_name}</div>`
              item.addEventListener('mouseenter', () => { item.style.background = '#f8fafc' })
              item.addEventListener('mouseleave', () => { item.style.background = 'white' })
              item.addEventListener('click', () => {
                const [lng, lat] = f.center
                input.value = f.place_name
                suggestionsEl.style.display = 'none'
                if (marker.current) marker.current.remove()
                marker.current = new mapboxgl.Marker({ element: makeMarkerEl(), anchor: 'bottom' })
                  .setLngLat([lng, lat]).addTo(map.current)
                map.current.flyTo({ center: [lng, lat], zoom: 16, pitch: 45, bearing: -17.6, speed: 1.4 })
                if (typeof onLocationSelect === 'function') onLocationSelect({ lat, lng })
              })
              suggestionsEl.appendChild(item)
            })
          } catch { /* silent */ }
        }, 300)
      })

      document.addEventListener('click', (e) => {
        if (!wrapper.contains(e.target) && suggestionsEl) suggestionsEl.style.display = 'none'
      })

      wrapper.appendChild(input)
      mapContainer.current?.appendChild(wrapper)
    } catch { /* silent */ }
  }, [mapLoaded])

  // Sync marker for external location changes (coordinate input)
  useEffect(() => {
    if (!mapLoaded || !selectedLocation || !map.current) return
    const { lat, lng } = selectedLocation
    if (!marker.current) {
      marker.current = new mapboxgl.Marker({ element: makeMarkerEl(), anchor: 'bottom' })
        .setLngLat([lng, lat]).addTo(map.current)
    } else {
      marker.current.setLngLat([lng, lat])
    }
  }, [selectedLocation, mapLoaded])

  if (tokenMissing) {
    return (
      <div className="w-full h-full flex flex-col items-center justify-center bg-slate-900 text-white gap-4 p-8">
        <div className="text-5xl">🗺️</div>
        <h2 className="text-xl font-bold">Mapbox Token Required</h2>
        <p className="text-slate-400 text-center max-w-sm">
          Create a <code className="bg-slate-800 px-1 rounded">frontend/.env</code> file and add:
        </p>
        <code className="bg-slate-800 text-blue-300 px-4 py-2 rounded-lg text-sm">
          VITE_MAPBOX_TOKEN=your_token_here
        </code>
      </div>
    )
  }

  return (
    <div className="w-full h-full relative">
      <div ref={mapContainer} className="w-full h-full" />
    </div>
  )
}
