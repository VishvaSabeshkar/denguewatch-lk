import { useEffect, useMemo, useState } from 'react'
import { geoIdentity, geoPath } from 'd3-geo'
import type { FeatureCollection, Geometry } from 'geojson'
import type { DistrictLatest } from '../types'
import { formatNumber, levelClass } from '../format'
import { loadJson } from '../data'

const WIDTH = 260
const HEIGHT = 420

// District names in the map file can differ slightly from the health reports
const ALIASES: Record<string, string> = {
  amparai: 'ampara',
  moneragala: 'monaragala',
  mulativu: 'mullaitivu',
  mullativu: 'mullaitivu',
  mulathivu: 'mullaitivu',
  kegalla: 'kegalle',
  rathnapura: 'ratnapura',
  hambanthota: 'hambantota',
}

// "Nuwara Eliya District" -> "nuwaraeliya"
function nameKey(name: string): string {
  const key = name.toLowerCase().replace(/district/g, '').replace(/[^a-z]/g, '')
  return ALIASES[key] ?? key
}

type GeoProps = { shapeName?: string }

export function SriLankaMap({ districts }: { districts: DistrictLatest[] }) {
  const [geo, setGeo] = useState<FeatureCollection<Geometry, GeoProps> | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    loadJson<FeatureCollection<Geometry, GeoProps>>('geo/lka-districts.geojson')
      .then(setGeo)
      .catch(() => setFailed(true))
  }, [])

  const drawn = useMemo(() => {
    if (!geo) return null
    const byKey = new Map(districts.map((d) => [nameKey(d.district), d]))

    // Sri Lanka is small and near the equator, so a flat (planar) projection is accurate enough
    const projection = geoIdentity().reflectY(true).fitSize([WIDTH, HEIGHT], geo)
    const path = geoPath(projection)

    const shapes = geo.features.map((feature, i) => {
      const name = feature.properties?.shapeName ?? `Area ${i + 1}`
      return { id: `${name}-${i}`, name, d: path(feature) ?? '', district: byKey.get(nameKey(name)) }
    })

    const dots = districts
      .filter((d) => d.risk_level === 'High')
      .map((d) => {
        const point = projection([d.lon, d.lat])
        return point ? { name: d.district, x: point[0], y: point[1] } : null
      })
      .filter((p): p is { name: string; x: number; y: number } => p !== null)

    return { shapes, dots }
  }, [geo, districts])

  // Developer check: any map district we could not match to the data?
  useEffect(() => {
    if (!drawn) return
    const unmatched = drawn.shapes.filter((s) => !s.district).map((s) => s.name)
    if (unmatched.length > 0) console.warn('Map districts without data:', unmatched)
  }, [drawn])

  if (failed) return <p className="map-fallback">The map could not be loaded.</p>
  if (!drawn) return <div className="map-placeholder" aria-hidden="true" />

  return (
    <svg
      className="sl-map"
      viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
      role="img"
      aria-label="Map of Sri Lanka's 25 districts, coloured by this week's dengue risk level"
    >
      {drawn.shapes.map((shape) => (
        <path
          key={shape.id}
          d={shape.d}
          className={`district fill-${shape.district ? levelClass(shape.district.risk_level) : 'none'}`}
        >
          <title>
            {shape.district
              ? `${shape.district.district}: ${shape.district.risk_level} · ${formatNumber(shape.district.cases)} cases this week`
              : shape.name}
          </title>
        </path>
      ))}
      {drawn.dots.map((dot) => (
        <g key={dot.name} transform={`translate(${dot.x} ${dot.y})`} aria-hidden="true">
          <circle r="2.6" className="pulse-core" />
          <circle r="2.6" className="pulse-ring" />
        </g>
      ))}
    </svg>
  )
}