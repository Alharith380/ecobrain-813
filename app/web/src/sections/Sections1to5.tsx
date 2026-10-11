import type { ChainView } from '../api/client'
import { ndvi, num, pct, text, UNKNOWN } from '../api/client'
import { AbsentChip, Figure, Note, ProvenanceRow, RefusalList, TierChip } from '../components/Provenance'
import { KV } from '../components/Layout'

/* ============================================================ 1. MEASURE == */

export function Measure({ c }: { c: ChainView['Measure'] }) {
  return (
    <>
      <div className="figures">
        <Figure label="Bottom-up CH₄" value={num(c.BottomUpKgPerH, 2)} unit="kg/h">
          <ProvenanceRow tier="derived" rung={3} rungLabel="RUNG-3 calibrated bottom-up chain" />
        </Figure>
        <Figure
          label="Sigma"
          value={`± ${num(c.BottomUpSigmaKgPerH, 2)}`}
          unit="kg/h"
          sub={`${pct(c.RelativeSigma)} of the estimate`}
        />
        <Figure label="Gross annual" value={num(c.GrossTco2eYr)} unit="tCO₂e/yr" tone="measured">
          <ProvenanceRow tier="derived" rung={3} />
        </Figure>
        <Figure label="Reliability R₄" value={num(c.R4, 5)} sub="very low, shown as computed" />
        <Figure
          label="Confidence"
          value={num(c.Confidence, 2)}
          unit="%"
          tone="refused"
          sub={`${c.ConfidenceLabel} — product of the terms below`}
        />
        <Figure
          label="Net figure"
          value={UNKNOWN}
          sub={`blocked on ${c.NetBlockedOn.join(', ')}`}
        >
          <AbsentChip what="net emissions" />
        </Figure>
      </div>

      <Note kind="measured">
        <strong>Gross, not net.</strong> {c.Basis} {c.NetBlockedReason}
      </Note>

      <KV
        items={[
          ['is_gross', String(c.IsGross)],
          ['is_net', String(c.IsNet)],
          ['net_status', c.NetStatus],
          ['blocked on', c.NetBlockedOn.join(', ') || '—'],
        ]}
      />
    </>
  )
}

/* ====================================================== 2. VERIFY (SAT) == */

export function VerifySatellite({ c }: { c: ChainView['VerifySatellite'] }) {
  const n = c.FacilityNdvi
  return (
    <>
      <div className="figures">
        <Figure
          label="Plume detected"
          value={c.PlumeDetected ? 'YES' : 'NO'}
          tone="measured"
          sub="a filter-passing EMIT component lies inside the AOI"
        >
          <TierChip tier="measured" />
        </Figure>
        <Figure label="Emission quantified" value="NO" tone="refused" sub="detection is not quantification">
          <AbsentChip what="satellite flux" />
        </Figure>
        <Figure label="Attribution" value={c.Attribution ? 'supported' : UNKNOWN} sub={c.ConstraintType} />
        <Figure
          label="Flux"
          value={UNKNOWN}
          sub="never derived — no value exists to display"
        >
          <AbsentChip what="flux kg/h" />
        </Figure>
        <Figure
          label="95% upper bound"
          value={num(c.UpperBound95KgPerH)}
          unit="kg/h"
          tone="assumed"
          sub="a bound, not a measurement"
        >
          <TierChip tier="illustrative" />
        </Figure>
        <Figure label="Landfill NDVI (DiD)" value={n ? ndvi(n.DeltaDid) : UNKNOWN} sub="Sentinel-2, before vs after" />
      </div>

      <Note kind="refusal">
        <strong>The satellite contributed a bound, not a value.</strong> {c.ConstraintNote}
      </Note>

      <div className="grid-2">
        <div>
          <div className="panel-title" style={{ marginBottom: 8 }}>
            Detection evidence
          </div>
          <KV
            items={[
              ['status', text(c.AttributionStatus)],
              ['evidence', text(c.PlumeDetectedEvidence)],
              ['constraint type', text(c.ConstraintType)],
            ]}
          />
        </div>
        <div>
          <div className="panel-title" style={{ marginBottom: 8 }}>
            Why this is not corroboration
          </div>
          <div className="prose">
            An upper bound wide enough to contain the ground estimate is the{' '}
            <em>expected</em> behaviour of an uninformative observation, not agreement
            between two sources. Containing a value is not measuring it. This is why the
            flux column above is empty and stays empty.
          </div>
        </div>
      </div>
    </>
  )
}

/* ========================================================= 3. RECONCILE == */

export function Reconcile({ c }: { c: ChainView['Reconcile'] }) {
  return (
    <>
      <div className="figures">
        <Figure label="Verdict" value={c.Reconciliation.toUpperCase()} tone="refused" />
        <Figure
          label="Independent sources"
          value={`${c.IndependentSources} / ${c.EvidenceSlotsTotal}`}
          sub="two are required for agreement"
          tone="refused"
        />
        <Figure label="χ² / dof" value={c.Chi2Degenerate ? 'degenerate' : 'defined'} sub={`covariance rank ${c.CovarianceRank}`} />
        <Figure label="Decision" value={c.DecisionOutcome} tone="refused" />
        <Figure
          label="Auto-execution"
          value={c.AutoExecutionPermitted ? 'PERMITTED' : 'FORBIDDEN'}
          tone={c.AutoExecutionPermitted ? 'measured' : 'measured'}
          sub={`human review: ${c.HumanReview ? 'required' : 'not required'}`}
        />
        <Figure
          label="Ranking stability"
          value={c.RankingStability?.computable === false ? 'NOT COMPUTABLE' : UNKNOWN}
          sub={text(c.RankingStability?.reason)}
        />
      </div>

      <Note kind="refusal">
        <strong>{c.Reason}</strong> {c.DecisionReason}
      </Note>

      <div className="grid-2">
        <div>
          <div className="panel-title" style={{ marginBottom: 8 }}>
            Questions left unanswered
          </div>
          <div className="stack">
            {/* One row per question. An earlier version used a flat key/value list
                with two rows both labelled "reason", which produced duplicate React
                keys and — more seriously — let the two reasons blur into a single
                unlabelled value. Naming the experiment in its own row is what keeps
                each reason attached to the thing it explains. */}
            <KV
              items={[
                [
                  'experiment C',
                  <span key="c-status">
                    {c.ExperimentC?.computable === false ? 'NOT COMPUTABLE' : 'computed'}
                  </span>,
                ],
                ['C — why', text(c.ExperimentC?.reason)],
                [
                  'ranking stability',
                  <span key="rs-status">
                    {c.RankingStability?.computable === false ? 'NOT COMPUTABLE' : 'computed'}
                  </span>,
                ],
                ['stability — why', text(c.RankingStability?.reason)],
              ]}
            />
          </div>
        </div>
        <div>
          <div className="panel-title" style={{ marginBottom: 8 }}>
            CTX-V (context validation)
          </div>
          <KV
            items={[
              ['target', text(c.Ctxv?.target)],
              ['discovery', text(c.Ctxv?.cmr_discovery)],
              ['download', text(c.Ctxv?.download)],
              ['metrics computed', String(c.Ctxv?.metrics_computed ?? false)],
            ]}
          />
          <div className="small muted" style={{ marginTop: 8 }}>
            {c.Ctxv?.note}
          </div>
        </div>
      </div>
    </>
  )
}

/* ============================================================ 4. REDUCE == */

export function Reduce({ c }: { c: ChainView['Reduce'] }) {
  const r = c.Residual
  const variants = Object.entries(r.variants)
  return (
    <>
      <div className="figures">
        <Figure label="Gross impact" value={num(r.impact_tco2e_yr)} unit="tCO₂e/yr" sub={r.impact_basis} />
        <Figure
          label="Reduction applied"
          value={num(r.reduction_applicable_tco2e_yr)}
          unit="tCO₂e/yr"
          tone="assumed"
          sub={`${c.Applicable} of ${c.CatalogueSize} actions applicable`}
        >
          <TierChip tier="illustrative" />
        </Figure>
        <Figure
          label="Residual (basis)"
          value={num(c.BasisResidualTco2eYr)}
          unit="tCO₂e/yr"
          tone="assumed"
          sub={`variant: ${r.basis_variant} — never called net`}
        >
          <TierChip tier="illustrative" />
        </Figure>
        <Figure label="Net" value={UNKNOWN} sub={r.net_status}>
          <AbsentChip what="net" />
        </Figure>
      </div>

      <div className="table-wrap" style={{ marginTop: 14 }}>
        <table>
          <thead>
            <tr>
              <th>Action</th>
              <th>Status</th>
              <th className="num">tCO₂e/yr</th>
              <th className="num">Counts?</th>
              <th>Provenance</th>
              <th>Precondition</th>
            </tr>
          </thead>
          <tbody>
            {c.Actions.map((a) => (
              <tr key={a.action_id}>
                <td>
                  <div style={{ fontWeight: 600 }}>{a.label}</div>
                  <div className="small muted mono">{a.action_id}</div>
                </td>
                <td>
                  <span className={`chip ${a.precondition_satisfied ? 'measured' : 'refusal'}`}>
                    {a.status}
                  </span>
                </td>
                <td className="num">{num(a.reduction_tco2e_yr)}</td>
                <td className="num">{a.counts_toward_residual ? 'yes' : 'no'}</td>
                <td>
                  <div className="chip-row">
                    <TierChip tier={a.evidence?.tier ?? ''} />
                    <span className={`chip ${a.evidence && a.evidence.rung >= 3 ? 'measured' : 'illustrative'}`}>
                      RUNG-{a.evidence?.rung ?? 0}
                    </span>
                  </div>
                </td>
                <td className="small muted">
                  <div className="mono">{a.precondition}</div>
                  {a.blocked_reason ?? a.unblocked_by}
                </td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <td colSpan={2}>Applied to the residual</td>
              <td className="num">{num(r.reduction_applicable_tco2e_yr)}</td>
              <td className="num">
                {c.Applicable} of {c.CatalogueSize}
              </td>
              <td colSpan={2} className="small muted">
                blocked actions are shown but never counted
              </td>
            </tr>
          </tfoot>
        </table>
      </div>

      <Note kind="assumed">
        <strong>Every action above is illustrative.</strong> No operational data exists for
        this facility, so the reduction figures are an assumption table, not measurements.{' '}
        {r.basis_variant_reason}
      </Note>

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Residual variant</th>
              <th className="num">tCO₂e/yr</th>
              <th>Definition</th>
              <th>Basis</th>
              <th>is_net</th>
            </tr>
          </thead>
          <tbody>
            {variants.map(([k, v]) => (
              <tr key={k} style={v.is_basis ? { background: 'rgba(45,212,191,0.05)' } : undefined}>
                <td className="mono">{k}</td>
                <td className="num">{num(v.residual_tco2e_yr)}</td>
                <td className="small muted">{v.definition}</td>
                <td>{v.is_basis ? <span className="chip measured">COMPUTATIONAL BASIS</span> : <span className="chip neutral">comparison only</span>}</td>
                <td className="absent">{String(v.is_net)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div style={{ marginTop: 14 }}>
        <div className="panel-title" style={{ marginBottom: 8 }}>
          What this stage refused to do
        </div>
        <RefusalList items={c.Refusals} />
      </div>
    </>
  )
}

/* =========================================================== 5. RESTORE == */

export function Restore({ c }: { c: ChainView['Restore'] }) {
  const rt = c.RequiredTrees
  const inp = rt?.inputs
  return (
    <>
      <div className="figures">
        <Figure label="Scenario" value={c.Scenario?.scenario_id ?? UNKNOWN} sub={c.Scenario?.assumption_id} />
        <Figure
          label="Trees to deliver"
          value={num(rt?.trees_to_deliver_removal)}
          tone="assumed"
          sub="scenario output, not carbon accounting"
        >
          <TierChip tier="illustrative" />
        </Figure>
        <Figure
          label="Trees to plant"
          value={num(rt?.trees_to_plant)}
          tone="assumed"
          sub={`+ ${num(rt?.mortality_allowance_trees)} mortality allowance`}
        >
          <TierChip tier="illustrative" />
        </Figure>
        <Figure
          label="Sensitivity band"
          value={rt?.sensitivity ? `${num(rt.sensitivity.low)} – ${num(rt.sensitivity.high)}` : UNKNOWN}
          sub={rt?.sensitivity_note}
        />
        <Figure label="Land at maturity" value={rt ? `${num(Math.round(rt.land_required_m2_at_full_survival / 10000), 1)}` : UNKNOWN} unit="ha" />
        <Figure
          label="Trees observed"
          value={UNKNOWN}
          sub="no counting method exists in this system"
        >
          <AbsentChip what="trees observed" />
        </Figure>
      </div>

      <Note kind="assumed">
        <strong>Illustrative scenario, and editable.</strong> {rt?.caveat}
      </Note>

      <div className="grid-2">
        <div>
          <div className="panel-title" style={{ marginBottom: 8 }}>
            Every operand comes from the assumption ledger
          </div>
          <KV
            items={[
              ['formula', rt?.formula ?? UNKNOWN],
              ['residual in', num(inp?.residual_tco2e_yr)],
              ['rate (tCO₂e/tree/yr)', num(inp?.sequestration_tco2e_per_tree_yr, 2)],
              ['service years', num(inp?.assumed_service_years)],
              ['survival at reporting', pct(inp?.survival_rate_at_reporting, 0)],
              ['source', rt?.provenance?.rate ?? UNKNOWN],
            ]}
          />
          <div className="small muted" style={{ marginTop: 8 }}>
            {c.Scenario?.edit_to_change}
          </div>
        </div>
        <div>
          <div className="panel-title" style={{ marginBottom: 8 }}>
            Registry: claims, not observations
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Site</th>
                  <th className="num">Required</th>
                  <th className="num">Registered</th>
                  <th className="num">Observed</th>
                  <th>Verification</th>
                </tr>
              </thead>
              <tbody>
                {c.RegistryRows.map((r) => (
                  <tr key={r.registry_id}>
                    <td>
                      <div className="mono small">{r.site_id}</div>
                      <div className="small muted">{r.location?.land_state}</div>
                    </td>
                    <td className="num">{num(r.trees_required)}</td>
                    <td className="num">
                      {num(r.trees_registered_planted)}
                      <div className="small muted">RUNG-1 claim</div>
                    </td>
                    <td className="absent">null — no method</td>
                    <td>
                      <span className={`chip ${r.verification_status === 'no_change_detected' ? 'assumed' : 'neutral'}`}>
                        {r.verification_status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
              {c.Totals && (
                <tfoot>
                  <tr>
                    <td>Total</td>
                    <td className="num">{num(c.Totals.trees_required)}</td>
                    <td className="num">{num(c.Totals.trees_registered_planted)}</td>
                    <td className="absent">null</td>
                    <td className="small muted">gap {num(c.Totals.gap_trees)}</td>
                  </tr>
                </tfoot>
              )}
            </table>
          </div>
        </div>
      </div>

      <Note kind="refusal">
        <strong>{c.RegistryHardRule}</strong> Sentinel-2 resolves 10 m. That observes canopy and
        shrub cover, not stems. The 8,100 planted trees are a RUNG-1 self-report that the
        imagery does not support — which is the honest outcome, because that planting
        never occurred.
      </Note>
    </>
  )
}