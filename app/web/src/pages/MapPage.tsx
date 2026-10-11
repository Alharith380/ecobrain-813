import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import type { MapEntity, MapView } from '../api/client'
import { num, pct } from '../api/client'
import { Async } from '../hooks'
import { KV } from '../components/Layout'
import { Pill } from '../components/Provenance'

/**
 * A map of the evidence, not a calculator.
 *
 * The five markers are the five footprints the Python pipeline recorded. Selecting
 * one shows the results already computed for it; selecting anywhere else produces
 * the refusal the API ships in this payload. There is no code path here that turns
 * a coordinate into a number, because the map has no input for one: no site can be
 * nominated, and nothing on this page is derived from the imagery underneath.
 *
 * Implemented without a mapping library. That is a deliberate constraint rather than
 * a preference: the only third-party code in this client is React and the router, and
 * a PoC whose credibility rests on not quietly acquiring a dependency is better off
 * with ninety lines of Web Mercator than with a dependency tree nobody reviewed.
 */

const TILE = 256
const MIN_ZOOM = 8
const MAX_ZOOM = 17

/** [west, south, east, north] -> validated tuple, or null if the artifact shape is wrong. */
function asBbox(raw: number[] | null | undefined): [number, number, number, number] | null {
  if (!raw || raw.length !== 4) return null
  const [w, s, e, n] = raw
  if (w === undefined || s === undefined || e === undefined || n === undefined) return null
  if (![w, s, e, n].every((v) => Number.isFinite(v))) return null
  return [w, s, e, n]
}

function lonToWorldX(lon: number, z: number): number {
  return ((lon + 180) / 360) * 2 ** z * TILE
}

function latToWorldY(lat: number, z: number): number {
  const clamped = Math.max(-85.05112878, Math.min(85.05112878, lat))
  const r = (clamped * Math.PI) / 180
  return ((1 - Math.log(Math.tan(r) + 1 / Math.cos(r)) / Math.PI) / 2) * 2 ** z * TILE
}

function worldXToLon(x: number, z: number): number {
  return (x / (2 ** z * TILE)) * 360 - 180
}

function worldYToLat(y: number, z: number): number {
  const n = Math.PI - (2 * Math.PI * y) / (2 ** z * TILE)
  return (180 / Math.PI) * Math.atan(0.5 * (Math.exp(n) - Math.exp(-n)))
}

/** The recorded footprints, sorted so the measured facility frames the default view. */
function boundsOf(entities: MapEntity[]): [number, number, number, number] | null {
  let w = Infinity
  let s = Infinity
  let e = -Infinity
  let n = -Infinity
  let any = false
  for (const ent of entities) {
    const b = asBbox(ent.BboxWgs84)
    if (!b) continue
    any = true
    w = Math.min(w, b[0])
    s = Math.min(s, b[1])
    e = Math.max(e, b[2])
    n = Math.max(n, b[3])
  }
  return any ? [w, s, e, n] : null
}

const KIND_STYLE: Record<MapEntity['Kind'], { stroke: string; label: string }> = {
  measured_facility: { stroke: '#f0b429', label: 'measured facility' },
  restoration_site: { stroke: '#4cc9f0', label: 'restoration site (illustrative)' },
  environmental_asset: { stroke: '#8b9bb4', label: 'environmental asset (illustrative)' },
}

export function MapPage() {
  return (
    <Async<MapView> path="/map" what="the evidence registry">
      {(m) => <MapBoard m={m} />}
    </Async>
  )
}

function MapBoard({ m }: { m: MapView }) {
  const hostRef = useRef<HTMLDivElement | null>(null)
  const [size, setSize] = useState({ w: 900, h: 560 })
  const [view, setView] = useState<{ lon: number; lat: number; z: number } | null>(null)
  const [selected, setSelected] = useState<MapEntity | null>(null)
  const [refusedAt, setRefusedAt] = useState<{ lon: number; lat: number } | null>(null)
  const [tileFailures, setTileFailures] = useState(0)

  // Frame every recorded footprint on first paint. Derived from the payload, so a
  // different set of sites would frame itself without a coordinate being written here.
  const framed = useMemo(() => {
    const b = boundsOf(m.Entities)
    if (!b) return { lon: 54.5, lat: 24.5, z: 9 }
    const [w, s, e, n] = b
    const lon = (w + e) / 2
    const lat = (s + n) / 2
    for (let z = MAX_ZOOM; z >= MIN_ZOOM; z--) {
      const halfW = size.w / 2
      const halfH = size.h / 2
      const fits =
        lonToWorldX(e, z) - lonToWorldX(w, z) < halfW * 1.7 &&
        latToWorldY(s, z) - latToWorldY(n, z) < halfH * 1.7
      if (fits) return { lon, lat, z }
    }
    return { lon, lat, z: MIN_ZOOM }
  }, [m.Entities, size.w, size.h])

  useEffect(() => {
    if (view === null) setView(framed)
  }, [framed, view])

  useEffect(() => {
    const el = hostRef.current
    if (!el) return
    const measure = () => {
      const r = el.getBoundingClientRect()
      if (r.width > 0 && r.height > 0) setSize({ w: Math.round(r.width), h: Math.round(r.height) })
    }
    measure()
    const ro = new ResizeObserver(measure)
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  const c = view ?? framed
  const originX = lonToWorldX(c.lon, c.z) - size.w / 2
  const originY = latToWorldY(c.lat, c.z) - size.h / 2

  const toScreen = useCallback(
    (lon: number, lat: number) => ({
      x: lonToWorldX(lon, c.z) - originX,
      y: latToWorldY(lat, c.z) - originY,
    }),
    [c.z, originX, originY],
  )

  // --- tiles ---------------------------------------------------------------
  const tiles = useMemo(() => {
    const out: { key: string; url: string; left: number; top: number }[] = []
    const x0 = Math.floor(originX / TILE)
    const x1 = Math.floor((originX + size.w) / TILE)
    const y0 = Math.floor(originY / TILE)
    const y1 = Math.floor((originY + size.h) / TILE)
    const max = 2 ** c.z
    for (let ty = y0; ty <= y1; ty++) {
      if (ty < 0 || ty >= max) continue
      for (let tx = x0; tx <= x1; tx++) {
        const wrapped = ((tx % max) + max) % max
        out.push({
          key: `${c.z}/${wrapped}/${ty}`,
          url: m.Imagery.TileUrlTemplate.replace('{z}', String(c.z))
            .replace('{x}', String(wrapped))
            .replace('{y}', String(ty)),
          left: tx * TILE - originX,
          top: ty * TILE - originY,
        })
      }
    }
    return out
  }, [c.z, originX, originY, size.w, size.h, m.Imagery.TileUrlTemplate])

  // --- drag to pan ---------------------------------------------------------
  const drag = useRef<{ x: number; y: number; lon: number; lat: number } | null>(null)
  const onPointerDown = (ev: React.PointerEvent) => {
    ;(ev.target as Element).setPointerCapture?.(ev.pointerId)
    drag.current = { x: ev.clientX, y: ev.clientY, lon: c.lon, lat: c.lat }
  }
  const onPointerMove = (ev: React.PointerEvent) => {
    const d = drag.current
    if (!d) return
    const dx = ev.clientX - d.x
    const dy = ev.clientY - d.y
    setView({
      lon: worldXToLon(lonToWorldX(d.lon, c.z) - dx, c.z),
      lat: worldYToLat(latToWorldY(d.lat, c.z) - dy, c.z),
      z: c.z,
    })
  }
  const endDrag = () => {
    drag.current = null
  }

  const zoomBy = (delta: number) =>
    setView({ lon: c.lon, lat: c.lat, z: Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, c.z + delta)) })

  const onBackgroundClick = (ev: React.MouseEvent) => {
    const host = hostRef.current
    if (!host) return
    const r = host.getBoundingClientRect()
    const sx = ev.clientX - r.left
    const sy = ev.clientY - r.top
    setSelected(null)
    setRefusedAt({
      lon: worldXToLon(originX + sx, c.z),
      lat: worldYToLat(originY + sy, c.z),
    })
  }

  const imageryDown = tileFailures > 0
  const refusalVisible = refusedAt !== null

  return (
    <div className="map-page">
      <section className="panel">
        <div className="panel-head">
          <span className="panel-num">MAP</span>
          <span className="panel-title">Where the evidence is</span>
          <span className="panel-note">
            {m.EntityCount} recorded footprints · selecting one shows its results · selecting
            anywhere else is refused
          </span>
        </div>

        <div className="panel-body">
          <p className="small" style={{ marginTop: 0 }}>
            {m.WhatThisIs}
          </p>

          {imageryDown && (
            <div className="notice" role="status">
              <strong>{m.Imagery.FailureNotice}</strong>
              <span className="small muted">
                {' '}
                Every marker, footprint and figure below is unaffected: no number in this
                system is derived from the imagery.
              </span>
            </div>
          )}

          {/*
            Only data-backed regions reach the map, so anything withheld has to say so
            here. Suppressing the note would leave the reader to compare the pin count
            against nothing and notice a gap they have no way to account for -- four
            pins and no explanation is indistinguishable from four pins being right.
          */}
          {m.Withheld.length > 0 && (
            <div className="notice" role="status">
              <strong>
                {m.Withheld.length} region{m.Withheld.length === 1 ? '' : 's'} withheld:
                this system holds a record for{' '}
                {m.Withheld.length === 1 ? 'it' : 'them'} but no footprint to plot.
              </strong>
              <ul className="small" style={{ marginBottom: 0 }}>
                {m.Withheld.map((w) => (
                  <li key={`w-${w.EntityId}`}>
                    <span className="mono">{w.EntityId}</span> · {w.Label} — {w.Reason}
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div
            className={`map-host${imageryDown ? ' map-host--noimagery' : ''}`}
            ref={hostRef}
            onPointerDown={onPointerDown}
            onPointerMove={onPointerMove}
            onPointerUp={endDrag}
            onPointerCancel={endDrag}
          >
            {tiles.map((t) => (
              <img
                key={t.key}
                className="map-tile"
                src={t.url}
                alt=""
                draggable={false}
                style={{ left: t.left, top: t.top }}
                onError={() => setTileFailures((n) => n + 1)}
              />
            ))}

            {/* The click plane. Sits over the imagery and under the markers, so a
                click that is not on a footprint is a request about a place with no
                recorded evidence -- and is answered with the refusal, not a number. */}
            <div className="map-clickplane" onClick={onBackgroundClick} />

            <svg className="map-overlay" width={size.w} height={size.h} aria-hidden>
              {m.Entities.map((ent) => {
                const b = asBbox(ent.BboxWgs84)
                if (!b) return null
                const tl = toScreen(b[0], b[3])
                const br = toScreen(b[2], b[1])
                const style = KIND_STYLE[ent.Kind]
                const isSel = selected?.EntityId === ent.EntityId
                return (
                  <rect
                    key={`box-${ent.EntityId}`}
                    x={tl.x}
                    y={tl.y}
                    width={Math.max(br.x - tl.x, 2)}
                    height={Math.max(br.y - tl.y, 2)}
                    fill="none"
                    stroke={style.stroke}
                    strokeWidth={isSel ? 3 : 1.5}
                    strokeDasharray={ent.Kind === 'environmental_asset' ? '5 4' : undefined}
                    opacity={isSel ? 1 : 0.75}
                  />
                )
              })}
              {refusedAt && (
                <g>
                  <line
                    x1={toScreen(refusedAt.lon - 0.02, refusedAt.lat).x}
                    y1={toScreen(refusedAt.lon - 0.02, refusedAt.lat).y}
                    x2={toScreen(refusedAt.lon + 0.02, refusedAt.lat).x}
                    y2={toScreen(refusedAt.lon + 0.02, refusedAt.lat).y}
                    stroke="#ff6b6b"
                    strokeWidth={2}
                  />
                  <line
                    x1={toScreen(refusedAt.lon, refusedAt.lat - 0.015).x}
                    y1={toScreen(refusedAt.lon, refusedAt.lat - 0.015).y}
                    x2={toScreen(refusedAt.lon, refusedAt.lat + 0.015).x}
                    y2={toScreen(refusedAt.lon, refusedAt.lat + 0.015).y}
                    stroke="#ff6b6b"
                    strokeWidth={2}
                  />
                </g>
              )}
            </svg>

            {m.Entities.map((ent, i) => {
              const b = asBbox(ent.BboxWgs84)
              if (!b) return null
              // An asset sits on the site it came from, so the two share a centroid.
              // A deterministic offset separates the markers without moving either
              // footprint: the rectangles still overlap, which is the truth.
              const dx = ent.Kind === 'environmental_asset' ? 16 : 0
              const dy = ent.Kind === 'environmental_asset' ? 16 : 0
              const p = toScreen((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
              const style = KIND_STYLE[ent.Kind]
              const isSel = selected?.EntityId === ent.EntityId
              return (
                <button
                  key={`pin-${ent.EntityId}`}
                  type="button"
                  className={`map-pin map-pin--${ent.Kind}${isSel ? ' is-selected' : ''}`}
                  style={{ left: p.x + dx, top: p.y + dy, borderColor: style.stroke }}
                  onClick={(ev) => {
                    ev.stopPropagation()
                    setRefusedAt(null)
                    setSelected(ent)
                  }}
                  title={`${ent.EntityId} — ${ent.Label}`}
                >
                  <span className="map-pin-id">{i + 1}</span>
                </button>
              )
            })}

            <div className="map-controls">
              <button type="button" onClick={() => zoomBy(1)} disabled={c.z >= MAX_ZOOM} aria-label="zoom in">
                +
              </button>
              <button type="button" onClick={() => zoomBy(-1)} disabled={c.z <= MIN_ZOOM} aria-label="zoom out">
                −
              </button>
              <button type="button" onClick={() => setView(framed)}>
                reset
              </button>
            </div>

            <div className="map-attribution">
              {m.Imagery.Provider} · {m.Imagery.Attribution}
              {imageryDown ? ' · imagery unavailable' : ''}
            </div>
          </div>

          <div className="map-legend">
            {m.Entities.map((ent, i) => (
              <button
                key={ent.EntityId}
                type="button"
                className={`map-legend-row${selected?.EntityId === ent.EntityId ? ' is-selected' : ''}`}
                onClick={() => {
                  setRefusedAt(null)
                  setSelected(ent)
                }}
              >
                <span className="map-pin-id" style={{ borderColor: KIND_STYLE[ent.Kind].stroke }}>
                  {i + 1}
                </span>
                <span className="mono">{ent.EntityId}</span>
                <span className="small muted">{ent.Label}</span>
              </button>
            ))}
          </div>
        </div>
      </section>

      <div className="map-split">
        {selected ? <EntityCard ent={selected} /> : <MapIntro m={m} />}
        {refusalVisible && <RefusalCard m={m} at={refusedAt} onDismiss={() => setRefusedAt(null)} />}
      </div>
    </div>
  )
}

function MapIntro({ m }: { m: MapView }) {
  return (
    <section className="panel">
      <div className="panel-head">
        <span className="panel-num">·</span>
        <span className="panel-title">What this map is</span>
      </div>
      <div className="panel-body">
        <div className="row" style={{ gap: 8, marginBottom: 12 }}>
          <Pill tone="blocked">
            calculation surface: {m.IsACalculationSurface ? 'true' : 'false'}
          </Pill>
          <Pill tone="plain">{m.EntityCount} footprints</Pill>
          <Pill tone="refusal">{m.NoDataOutcome}</Pill>
        </div>
        <p className="small">{m.WhatThisIs}</p>
        <p className="small muted">It is not:</p>
        <ul className="small">
          {m.WhatThisIsNot.map((x, i) => (
            <li key={`wn-${i}`}>{x}</li>
          ))}
        </ul>
        <p className="small muted">{m.Imagery.Policy}</p>
      </div>
    </section>
  )
}

function EntityCard({ ent }: { ent: MapEntity }) {
  const b = asBbox(ent.BboxWgs84)
  const ctrl = asBbox(ent.ControlBboxWgs84)
  return (
    <section className="panel">
      <div className="panel-head">
        <span className="panel-num">{ent.EntityId}</span>
        <span className="panel-title">{ent.Label}</span>
        <span className="panel-note">{KIND_STYLE[ent.Kind].label}</span>
      </div>
      <div className="panel-body">
        <div className="row" style={{ gap: 8, marginBottom: 12, flexWrap: 'wrap' }}>
          <Pill tone={ent.IsIllustrative ? 'blocked' : 'measured'}>
            {ent.IsIllustrative ? 'illustrative parcel' : 'real coordinates'}
          </Pill>
          <Pill tone="plain">
            tier {ent.Tier} · rung {ent.Rung}
          </Pill>
          {/* Not `?? 0`: the registry row for a scenario parcel carries no
              confidence, and defaulting it to zero would put a measured-looking
              0.00% on the card for a figure nobody computed. `pct` already renders
              an explicit unknown, so the null is passed through. */}
          <Pill tone={ent.Confidence === null ? 'absent' : 'plain'}>
            confidence {pct(ent.Confidence === null ? null : ent.Confidence / 100, 2)}
          </Pill>
          <Pill tone="refusal">route {ent.Route}</Pill>
        </div>

        <KV
          items={[
            ['bbox WGS84', b ? b.map((x) => x.toFixed(5)).join(', ') : '— not available —'],
            ['control bbox', ctrl ? ctrl.map((x) => x.toFixed(5)).join(', ') : '— not available —'],
            ['area', ent.AreaM2 !== null ? `${num(ent.AreaM2)} m²` : '— not available —'],
            ['land state', ent.LandState ?? '— not available —'],
          ]}
        />

        <h4 className="sub">Recorded results</h4>
        <KV items={ent.Facts.map((f) => [f.Label, `${f.Value} — ${f.Basis}`] as [string, React.ReactNode])} />

        <h4 className="sub">Not claimed</h4>
        <ul className="small">
          {ent.NotClaims.map((x, i) => (
            <li key={`nc-${i}`}>{x}</li>
          ))}
        </ul>

        <h4 className="sub">Provenance</h4>
        <p className="small mono muted">{ent.RungLabel}</p>
        <p className="small mono muted">{ent.Provenance}</p>
        <ul className="small mono muted">
          {ent.SourceArtifacts.map((x, i) => (
            <li key={`sa-${i}`}>{x}</li>
          ))}
        </ul>

        <p className="small" style={{ marginBottom: 0 }}>
          <Link to={ent.Route}>open the full view →</Link>
        </p>
      </div>
    </section>
  )
}

function RefusalCard({
  m,
  at,
  onDismiss,
}: {
  m: MapView
  at: { lon: number; lat: number }
  onDismiss: () => void
}) {
  return (
    <section className="panel panel--refused">
      <div className="panel-head">
        <span className="panel-num">{m.NoDataOutcome}</span>
        <span className="panel-title">{m.NoDataHeadlineEn}</span>
        <span className="panel-note">
          {m.NoDataStatus} · {at.lat.toFixed(4)} N, {at.lon.toFixed(4)} E
        </span>
        <span style={{ marginLeft: 'auto' }}>
          <button type="button" className="btn-ghost" onClick={onDismiss}>
            dismiss
          </button>
        </span>
      </div>
      <div className="panel-body">
        <p className="headline-ar">{m.NoDataHeadline}</p>
        <p>{m.NoDataReason}</p>

        <h4 className="sub">What would be required</h4>
        <ul className="small">
          {m.NoDataWhatWouldBeNeeded.map((x, i) => (
            <li key={`wn-${i}`}>{x}</li>
          ))}
        </ul>

        <div className="notice notice--refused">
          <strong>{m.NoEstimateStatement}</strong>
          <p className="small" style={{ margin: '6px 0 0' }}>
            {m.NoEstimateStatementEn}
          </p>
        </div>
      </div>
    </section>
  )
}
