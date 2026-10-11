import type { ReactNode } from 'react'

/**
 * Provenance chips.
 *
 * Every figure in this application carries one of these. That is the mechanism
 * which lets a reader tell a measured number from an assumed one without reading
 * the methodology, and it is why the components are used unconditionally rather
 * than where they seem most needed.
 *
 * The tier vocabulary is deliberately blunt. "Illustrative" and "assumed" are
 * shown as themselves rather than softened into "projected" or "modelled", because
 * the softening is exactly what would let an assumption pass as a result.
 */

export type Tier = 'measured' | 'derived' | 'reported' | 'assumed' | 'illustrative' | 'not_computable' | 'missing'

const CHIP_CLASS: Record<Tier, string> = {
  measured: 'measured',
  derived: 'derived',
  reported: 'reported',
  assumed: 'assumed',
  illustrative: 'illustrative',
  not_computable: 'absent',
  missing: 'absent',
}

export function TierChip({ tier }: { tier: string }) {
  const t = (tier in CHIP_CLASS ? tier : 'missing') as Tier
  return (
    <span className={`chip ${CHIP_CLASS[t]}`} title={`evidence tier: ${tier}`}>
      {tier || 'tier missing'}
    </span>
  )
}

/**
 * The evidence-rung ladder. Lower is worse: rung 0 is an assertion with no
 * instrument behind it, rung 4 is a calibrated measurement.
 */
export function RungChip({ rung, label }: { rung: number; label?: string }) {
  const tone = rung >= 3 ? 'measured' : rung === 2 ? 'derived' : rung === 1 ? 'reported' : 'illustrative'
  return (
    <span className={`chip ${tone}`} title={label ?? `RUNG-${rung}`}>
      RUNG-{rung}
    </span>
  )
}

/**
 * Marks a value the system does not have.
 *
 * This is the most important component in the file. It exists so that "we did not
 * measure this" has a visible, unambiguous form that can never be mistaken for a
 * zero, an empty cell, or a value of zero that happens to be correct.
 */
export function AbsentChip({ what }: { what: string }) {
  return (
    <span className="chip absent" title={`${what} was not computed. No value exists and none was substituted.`}>
      {what} — null
    </span>
  )
}

/** A full provenance wrapper: tier + rung + confidence, as one unit. */
export function ProvenanceRow({
  tier,
  rung,
  rungLabel,
  confidence,
}: {
  tier: string
  rung: number
  rungLabel?: string
  confidence?: number | null
}) {
  return (
    <span className="chip-row">
      <TierChip tier={tier} />
      <RungChip rung={rung} label={rungLabel} />
      {confidence !== null && confidence !== undefined && (
        <span className="chip neutral" title="confidence of this figure">
          conf {confidence.toFixed(1)}%
        </span>
      )}
    </span>
  )
}

/**
 * A figure tile. Renders the value, its unit, and the provenance chips together,
 * so a number never appears on screen without its own provenance attached.
 */
export function Figure({
  label,
  value,
  unit,
  sub,
  tone,
  children,
}: {
  label: string
  value: ReactNode
  unit?: string
  sub?: ReactNode
  tone?: 'measured' | 'assumed' | 'refused'
  children?: ReactNode
}) {
  const absent = value === '— not available —'
  return (
    <div className={`figure${tone && !absent ? ` is-${tone}` : ''}`}>
      <span className="figure-label">{label}</span>
      <span className={`figure-value${absent ? ' absent' : ''}`}>
        {value}
        {unit && !absent && <span className="figure-unit">{unit}</span>}
      </span>
      {sub && <div className="figure-sub">{sub}</div>}
      {children && <div style={{ marginTop: 7 }}>{children}</div>}
    </div>
  )
}

/** Status pills for the sticky header. */
export function Pill({
  tone,
  children,
  title,
}: {
  tone: 'blocked' | 'refusal' | 'assumed' | 'measured' | 'absent' | 'plain'
  children: ReactNode
  title?: string
}) {
  return (
    <span className={`pill ${tone}`} title={title}>
      {children}
    </span>
  )
}

/** A refusal row: something the system declined to do, and why. */
export function RefusalList({
  items,
}: {
  items: { refused: string; because: string; evidence: string }[]
}) {
  if (!items?.length) return null
  return (
    <div className="refusals">
      {items.map((r, i) => (
        <div className="refusal-row" key={`${r.refused}-${i}`}>
          <div className="refusal-mark" aria-hidden>
            ✕
          </div>
          <div>
            <div className="refusal-what">{r.refused}</div>
            <div className="refusal-why">{r.because}</div>
            <div className="refusal-ev">{r.evidence}</div>
          </div>
        </div>
      ))}
    </div>
  )
}

/** An explanatory note, colour-keyed to its kind. */
export function Note({
  kind = 'plain',
  children,
}: {
  kind?: 'plain' | 'assumed' | 'refusal' | 'measured'
  children: ReactNode
}) {
  return <div className={`note${kind === 'plain' ? '' : ` ${kind}`}`}>{children}</div>
}