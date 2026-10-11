import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import type { StickyStatus } from '../api/client'
import { num, pct } from '../api/client'
import { Pill } from './Provenance'

/**
 * The permanently visible status bar.
 *
 * These five facts are the ones most likely to be lost in a screenshot, a summary,
 * or a verbal retelling: the confidence is low, the reconciliation is unresolved,
 * the net figure is blocked, nothing can be traded, and no state of certification
 * exists. They are pinned here rather than buried in a section, because the
 * numbers are only honest when read next to them.
 */
export function StickyStatusBar({ s }: { s: StickyStatus }) {
  return (
    <div className="statusbar" role="status" aria-label="System status">
      <span className="label">System state</span>

      <Pill tone={s.Confidence !== null && s.Confidence >= 50 ? 'measured' : 'blocked'}>
        confidence {pct((s.Confidence ?? 0) / 100, 2)} · {s.ConfidenceLabel}
      </Pill>

      <Pill tone="refusal" title="Two independent sources are required for agreement. Only one exists.">
        reconciliation {s.Reconciliation.toUpperCase()}
      </Pill>

      <Pill tone="blocked" title="Net emissions require the methane capture efficiency (M1–M4).">
        net {s.NetStatus}
      </Pill>

      <Pill tone="plain">
        {s.IndependentSources} of {s.EvidenceSlotsTotal} independent sources
      </Pill>

      <Pill tone="absent" title="No order, bid, offer or settlement endpoint exists.">
        trading disabled
      </Pill>

      <Pill tone="absent" title={`'${s.BannedState}' is undefined, not merely unset.`}>
        not {s.BannedState}
      </Pill>

      <Pill tone="absent" title="No asset carries a price. No monetary field is non-null.">
        no price
      </Pill>

      <span className="spacer" />
      <span className="small muted">
        figures carry tier · rung · confidence · provenance —{' '}
        <Link to="/provenance">see where each one came from</Link>
      </span>
    </div>
  )
}

/** Section wrapper: number, title, and the honest caption underneath. */
export function Section({
  n,
  title,
  note,
  children,
  right,
}: {
  n: number
  title: string
  note?: ReactNode
  children: ReactNode
  right?: ReactNode
}) {
  return (
    <section className="panel">
      <div className="panel-head">
        <span className="panel-num">{String(n).padStart(2, '0')}</span>
        <span className="panel-title">{title}</span>
        {note && <span className="panel-note">{note}</span>}
        {right && <span style={{ marginLeft: 'auto' }}>{right}</span>}
      </div>
      <div className="panel-body">{children}</div>
    </section>
  )
}

/** A small definition list for provenance and reasoning fields. */
/**
 * A two-column label/value list.
 *
 * Keys are de-duplicated with a positional suffix. Callers pass label text as the
 * key, and two rows may legitimately share a label — the reconcile section used to
 * emit two rows both called "reason", which React flagged as a duplicate key.
 *
 * The suffix is appended rather than the caller's label being rewritten, because the
 * label is displayed and must stay honest about what the row is.
 */
export function KV({ items }: { items: [string, ReactNode][] }) {
  return (
    <dl className="kv">
      {items.map(([k, v], i) => (
        <div key={`${k}#${i}`} style={{ display: 'contents' }}>
          <dt>{k}</dt>
          <dd>{v}</dd>
        </div>
      ))}
    </dl>
  )
}

/** Confidence shown as a breakdown, never as a lone percentage. */
export function ConfidenceBreakdown({
  terms,
  final,
}: {
  terms: {
    Agreement: number
    AgreementBasis: string
    Completeness: number
    CompletenessBasis: string
    Independence: number
    IndependenceBasis: string
    BindingCap: number
    BindingCapReasons: string[]
    CapIsBinding: boolean
  } | null
  final: number | null
}) {
  if (!terms) return null
  const rows: [string, string][] = [
    ['agreement', `${pct(terms.Agreement)} — ${terms.AgreementBasis}`],
    ['completeness', `${pct(terms.Completeness)} — ${terms.CompletenessBasis}`],
    ['independence', `${pct(terms.Independence)} — ${terms.IndependenceBasis}`],
    [
      'binding cap',
      `${pct(terms.BindingCap)}${terms.CapIsBinding ? ' (applied)' : ' (not binding)'} — ${terms.BindingCapReasons.join('; ') || 'none'}`,
    ],
  ]
  return (
    <div className="stack">
      <div className="row">
        <strong className="mono" style={{ fontSize: 22 }}>
          {num(final, 2)}%
        </strong>
        <span className="small muted">final confidence, product of the terms above</span>
      </div>
      <KV items={rows} />
    </div>
  )
}