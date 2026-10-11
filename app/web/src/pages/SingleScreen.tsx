import type { ChainView } from '../api/client'
import { UNKNOWN } from '../api/client'
import { Async } from '../hooks'
import { Section, StickyStatusBar, ConfidenceBreakdown } from '../components/Layout'
import { Measure, Reconcile, Reduce, Restore, VerifySatellite } from '../sections/Sections1to5'
import { AssetMarketplace, VerifyRestoration } from '../sections/Sections6to7'

/**
 * S9 — the single screen.
 *
 * Seven sections, one payload, one reading. The order is the chain: what was
 * measured, what the satellite saw, whether the two agree, what can be reduced,
 * what would be planted, whether the planting can be seen, and what asset results.
 *
 * A reader who stops after section 3 has already learned the two most important
 * things in the project. Sections 4-7 show what follows from an unresolved
 * reconciliation, and section 6 shows the pipeline reporting a negative result on
 * real data rather than a positive one it could not have earned.
 */
export function SingleScreen() {
  return (
    <Async<ChainView> path="/chain" what="the chain">
      {(c) => (
        <>
          <StickyStatusBar s={c.StickyStatus} />

          <div className="section-intro">
            <strong>{c.Facility.FacilityName}</strong>
            {/* Not interpolated blind. No stage emits this as a number, so the value
                is null and the reason travels with it -- and the reason now quotes
                S5's own sentence about the site geometry, read from the artifact. The
                typed-in figure that used to live here was a second source for a number
                the pipeline already had, which is the failure this guards against. */}
            {c.Facility.AreaKm2 === null ? (
              <>
                {' '}
                · site area{' '}
                <span className="mono">{UNKNOWN}</span>
              </>
            ) : (
              <>
                {' '}
                · {c.Facility.AreaKm2} km²
              </>
            )}{' '}
            ·{' '}
            {c.Facility.MetPointLat === null || c.Facility.MetPointLon === null ? (
              <>
                met point <span className="mono">{UNKNOWN}</span>
              </>
            ) : (
              <>
                met point{' '}
                <span className="mono">
                  {c.Facility.MetPointLat.toFixed(4)} N, {c.Facility.MetPointLon.toFixed(4)} E
                </span>
              </>
            )}
            . Operator identity is anonymised as <span className="mono">COMP-A</span>.{' '}
            {c.Facility.IsAnonymisedOperator &&
              'No named company is implicated: the finding is about a facility, not an accusation against an identifiable operator.'}
            {c.Facility.AreaKm2 === null && (
              <span className="small muted"> {c.Facility.AreaKm2Reason}</span>
            )}
          </div>

          <Section
            n={1}
            title="MEASURE"
            note="Bottom-up CH₄ from real CDM project inputs, converted at AR6 GWP. Gross generation."
            right={<span className="chip reported">RUNG-3</span>}
          >
            <Measure c={c.Measure} />
            <div style={{ marginTop: 14 }}>
              <details>
                <summary className="small muted" style={{ cursor: 'pointer' }}>
                  Why the confidence is {c.Measure.ConfidenceLabel.toLowerCase()}
                </summary>
                <div style={{ marginTop: 10 }}>
                  <ConfidenceBreakdown terms={c.Measure.ConfidenceTerms} final={c.Measure.Confidence} />
                </div>
              </details>
            </div>
          </Section>

          <Section
            n={2}
            title="VERIFY — SATELLITE"
            note="EMIT CH4PLM plume detection, AOI re-audit, and the NDVI signal at the landfill itself."
            right={<span className="chip measured">real data</span>}
          >
            <VerifySatellite c={c.VerifySatellite} />
          </Section>

          <Section
            n={3}
            title="RECONCILE"
            note="Do the two sources agree? This is the question the project exists to answer honestly."
            right={<span className="chip refusal">unresolved</span>}
          >
            <Reconcile c={c.Reconcile} />
          </Section>

          <Section
            n={4}
            title="REDUCE"
            note="What could plausibly be reduced, what is blocked, and the residual under three stated definitions."
            right={<span className="chip illustrative">illustrative actions</span>}
          >
            <Reduce c={c.Reduce} />
          </Section>

          <Section
            n={5}
            title="RESTORE"
            note="An adjustable afforestation scenario. Every operand lives in the assumption ledger."
            right={<span className="chip illustrative">RUNG-0 scenario</span>}
          >
            <Restore c={c.Restore} />
          </Section>

          <Section
            n={6}
            title="VERIFY RESTORATION"
            note="Difference-in-differences on Sentinel-2 L2A. Pre-registered thresholds; both conditions required."
            right={<span className="chip absent">no detectable change</span>}
          >
            <VerifyRestoration c={c.VerifyRestoration} />
          </Section>

          <Section
            n={7}
            title="ASSET → MARKETPLACE"
            note="Environmental assets and their readiness. Nothing is priced, nothing is tradable, no certification state exists."
            right={<span className="chip assumed">estimated / draft</span>}
          >
            <AssetMarketplace c={c.AssetMarketplace} />
          </Section>
        </>
      )}
    </Async>
  )
}