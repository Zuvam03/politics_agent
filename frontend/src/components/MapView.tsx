import { useRef, useEffect, useState } from 'react'
import maplibregl from 'maplibre-gl'
import { PARTY_COLORS } from '../types'

interface Props {
  geoData: GeoJSON.FeatureCollection | null
  solutionGeojson: GeoJSON.FeatureCollection | null
  acChanges: GeoJSON.FeatureCollection | null
  mapLayer: 'ac' | 'constituency'
  onLayerChange: (layer: 'ac' | 'constituency') => void
  hasSolutions: boolean
}

const WB_CENTER: [number, number] = [87.85, 24.0]
const WB_ZOOM = 6.2

const DISTRICT_COLORS = [
  '#264653', '#2a9d8f', '#e9c46a', '#f4a261', '#e76f51',
  '#606c38', '#283618', '#dda15e', '#bc6c25', '#457b9d',
  '#1d3557', '#a8dadc', '#e63946', '#6d6875', '#b5838d',
  '#ffb4a2', '#6b705c', '#a5a58d', '#3d405b', '#81b29a',
  '#f2cc8f', '#d4a373', '#ccd5ae',
]

export default function MapView({ geoData, solutionGeojson, acChanges, mapLayer, onLayerChange, hasSolutions }: Props) {
  const containerRef = useRef<HTMLDivElement>(null)
  const mapRef = useRef<maplibregl.Map | null>(null)
  const popupRef = useRef<maplibregl.Popup | null>(null)
  const [showChangesOnly, setShowChangesOnly] = useState(false)

  useEffect(() => {
    if (!containerRef.current) return

    const map = new maplibregl.Map({
      container: containerRef.current,
      style: {
        version: 8,
        sources: {
          'osm-tiles': {
            type: 'raster',
            tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'],
            tileSize: 256,
            attribution: '&copy; OpenStreetMap contributors',
          },
        },
        layers: [
          {
            id: 'osm-layer',
            type: 'raster',
            source: 'osm-tiles',
            paint: { 'raster-opacity': 0.3 },
          },
        ],
      },
      center: WB_CENTER,
      zoom: WB_ZOOM,
    })

    map.addControl(new maplibregl.NavigationControl(), 'bottom-right')
    mapRef.current = map

    return () => {
      map.remove()
      mapRef.current = null
    }
  }, [])

  useEffect(() => {
    const map = mapRef.current
    if (!map || !geoData) return

    const addLayers = () => {
      if (map.getSource('ac-data')) {
        (map.getSource('ac-data') as maplibregl.GeoJSONSource).setData(geoData)
      } else {
        map.addSource('ac-data', { type: 'geojson', data: geoData })

        const districtList = [...new Set(
          geoData.features.map(f => f.properties?.district as string)
        )].sort()
        const colorExpr: any[] = ['match', ['get', 'district']]
        districtList.forEach((d, i) => {
          colorExpr.push(d, DISTRICT_COLORS[i % DISTRICT_COLORS.length])
        })
        colorExpr.push('#666')

        map.addLayer({
          id: 'ac-fill',
          type: 'fill',
          source: 'ac-data',
          paint: {
            'fill-color': colorExpr,
            'fill-opacity': 0.5,
          },
        })
        map.addLayer({
          id: 'ac-outline',
          type: 'line',
          source: 'ac-data',
          paint: {
            'line-color': '#ffffff',
            'line-width': 0.5,
            'line-opacity': 0.6,
          },
        })
      }
    }

    if (map.isStyleLoaded()) {
      addLayers()
    } else {
      map.on('load', addLayers)
    }
  }, [geoData])

  useEffect(() => {
    const map = mapRef.current
    if (!map) return

    const addConstituencyLayers = () => {
      if (solutionGeojson && map.getSource('constituency-data')) {
        (map.getSource('constituency-data') as maplibregl.GeoJSONSource).setData(solutionGeojson)
      } else if (solutionGeojson) {
        map.addSource('constituency-data', { type: 'geojson', data: solutionGeojson })

        const partyColors: [string, string][] = Object.entries(PARTY_COLORS)
        const colorExpr: any[] = ['match', ['get', 'winner']]
        partyColors.forEach(([party, color]) => {
          colorExpr.push(party, color)
        })
        colorExpr.push('#666')

        map.addLayer({
          id: 'constituency-fill',
          type: 'fill',
          source: 'constituency-data',
          paint: {
            'fill-color': colorExpr,
            'fill-opacity': 0.6,
          },
        })
        map.addLayer({
          id: 'constituency-outline',
          type: 'line',
          source: 'constituency-data',
          paint: {
            'line-color': '#ffffff',
            'line-width': 1.5,
            'line-opacity': 0.9,
          },
        })
      }

      const showAC = mapLayer === 'ac'
      if (map.getLayer('ac-fill')) {
        map.setLayoutProperty('ac-fill', 'visibility', showAC ? 'visible' : 'none')
        map.setLayoutProperty('ac-outline', 'visibility', showAC ? 'visible' : 'none')
      }
      if (map.getLayer('constituency-fill')) {
        map.setLayoutProperty('constituency-fill', 'visibility', !showAC ? 'visible' : 'none')
        map.setLayoutProperty('constituency-outline', 'visibility', !showAC ? 'visible' : 'none')
      }
    }

    if (map.isStyleLoaded()) {
      addConstituencyLayers()
    } else {
      map.on('load', addConstituencyLayers)
    }
  }, [solutionGeojson, mapLayer])

  useEffect(() => {
    const map = mapRef.current
    if (!map) return

    const updateChangesLayer = () => {
      if (acChanges && !map.getSource('ac-changes')) {
        map.addSource('ac-changes', { type: 'geojson', data: acChanges })

        const partyColors: [string, string][] = Object.entries(PARTY_COLORS)
        const colorExpr: any[] = ['match', ['get', 'winner']]
        partyColors.forEach(([party, color]) => {
          colorExpr.push(party, color)
        })
        colorExpr.push('#666')

        map.addLayer({
          id: 'ac-changes-fill',
          type: 'fill',
          source: 'ac-changes',
          paint: {
            'fill-color': [
              'case',
              ['get', 'changed'],
              colorExpr,
              '#555555',
            ] as any,
            'fill-opacity': [
              'case',
              ['get', 'changed'],
              0.7,
              0.15,
            ] as any,
          },
        })
        map.addLayer({
          id: 'ac-changes-outline',
          type: 'line',
          source: 'ac-changes',
          paint: {
            'line-color': [
              'case',
              ['get', 'changed'],
              '#ffffff',
              '#444444',
            ] as any,
            'line-width': [
              'case',
              ['get', 'changed'],
              1.0,
              0.3,
            ] as any,
            'line-opacity': 0.8,
          },
        })
      } else if (acChanges && map.getSource('ac-changes')) {
        (map.getSource('ac-changes') as maplibregl.GeoJSONSource).setData(acChanges)
      }

      const showChanges = showChangesOnly && acChanges != null
      if (map.getLayer('ac-changes-fill')) {
        map.setLayoutProperty('ac-changes-fill', 'visibility', showChanges ? 'visible' : 'none')
        map.setLayoutProperty('ac-changes-outline', 'visibility', showChanges ? 'visible' : 'none')
      }

      if (showChanges) {
        if (map.getLayer('ac-fill')) map.setLayoutProperty('ac-fill', 'visibility', 'none')
        if (map.getLayer('ac-outline')) map.setLayoutProperty('ac-outline', 'visibility', 'none')
        if (map.getLayer('constituency-fill')) map.setLayoutProperty('constituency-fill', 'visibility', 'none')
        if (map.getLayer('constituency-outline')) map.setLayoutProperty('constituency-outline', 'visibility', 'none')
      }
    }

    if (map.isStyleLoaded()) {
      updateChangesLayer()
    } else {
      map.on('load', updateChangesLayer)
    }
  }, [acChanges, showChangesOnly])

  useEffect(() => {
    const map = mapRef.current
    if (!map) return

    const popup = new maplibregl.Popup({
      closeButton: false,
      closeOnClick: false,
      className: 'tooltip-popup',
    })
    popupRef.current = popup

    const onMouseMove = (e: maplibregl.MapMouseEvent) => {
      const activeLayer = showChangesOnly && acChanges
        ? 'ac-changes-fill'
        : mapLayer === 'constituency' && solutionGeojson
          ? 'constituency-fill'
          : 'ac-fill'

      if (!map.getLayer(activeLayer)) return

      const features = map.queryRenderedFeatures(e.point, { layers: [activeLayer] })
      if (features.length === 0) {
        popup.remove()
        map.getCanvas().style.cursor = ''
        return
      }

      map.getCanvas().style.cursor = 'pointer'
      const props = features[0].properties || {}

      let html: string
      if (activeLayer === 'constituency-fill') {
        const shares = typeof props.vote_shares === 'string'
          ? JSON.parse(props.vote_shares) : props.vote_shares || {}
        html = `
          <strong>Constituency ${props.constituency_id}</strong><br/>
          Pop: ${Number(props.population).toLocaleString()}<br/>
          Winner: <span style="color:${PARTY_COLORS[props.winner] || '#fff'}">${props.winner}</span><br/>
          Margin: ${(Number(props.winning_margin) * 100).toFixed(1)}%<br/>
          ${Object.entries(shares).map(([p, s]) =>
            `${p}: ${((s as number) * 100).toFixed(1)}%`
          ).join('<br/>')}
        `
      } else if (activeLayer === 'ac-changes-fill') {
        const changed = props.changed === true || props.changed === 'true'
        html = `
          <strong>${props.name}</strong><br/>
          District: ${props.district}<br/>
          Constituency: ${props.constituency_id}<br/>
          Current PC: ${props.current_pc}<br/>
          Winner: <span style="color:${PARTY_COLORS[props.winner] || '#fff'}">${props.winner}</span><br/>
          <span style="color:${changed ? '#ff9800' : '#4caf50'}">${changed ? 'Changed' : 'Unchanged'}</span>
        `
      } else {
        html = `
          <strong>${props.name}</strong><br/>
          District: ${props.district}<br/>
          Pop: ${Number(props.population).toLocaleString()}
        `
      }

      popup.setLngLat(e.lngLat).setHTML(html).addTo(map)
    }

    map.on('mousemove', onMouseMove)
    return () => {
      map.off('mousemove', onMouseMove)
      popup.remove()
    }
  }, [mapLayer, solutionGeojson, showChangesOnly, acChanges])

  return (
    <>
      <div className="map-overlay">
        <button
          className={`btn ${mapLayer === 'ac' ? 'active' : ''}`}
          onClick={() => onLayerChange('ac')}
        >
          Assembly Constituencies
        </button>
        {hasSolutions && (
          <button
            className={`btn ${mapLayer === 'constituency' ? 'active' : ''}`}
            onClick={() => { setShowChangesOnly(false); onLayerChange('constituency') }}
          >
            Generated Map
          </button>
        )}
        {acChanges && (
          <button
            className={`btn ${showChangesOnly ? 'active' : ''}`}
            onClick={() => {
              setShowChangesOnly(prev => !prev)
              if (!showChangesOnly) onLayerChange('ac')
            }}
            style={showChangesOnly ? { background: '#ff9800', borderColor: '#ff9800' } : {}}
          >
            Show Changes
          </button>
        )}
      </div>

      <div ref={containerRef} style={{ width: '100%', height: '100%' }} />

      {mapLayer === 'constituency' && solutionGeojson && (
        <div className="legend">
          <div className="legend-title">Winner</div>
          {Object.entries(PARTY_COLORS).map(([party, color]) => (
            <div className="legend-item" key={party}>
              <div className="legend-swatch" style={{ background: color }} />
              <span>{party}</span>
            </div>
          ))}
        </div>
      )}
    </>
  )
}
