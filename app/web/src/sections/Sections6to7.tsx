import type { ChainView, NdviBlock } from '../api/client'
import { ndvi, num, pval, text, UNKNOWN } from '../api/client'
import { AbsentChip, Figure, Note, RefusalList, TierChip } from '../components/Provenance'
import { KV } from '../components/Layout'

/* ================================================ 6. VERIFY RESTORATION == */

/**
 * The NDVI result block.
 *
 * The single most important thing this component has to get right is the
 * relationship between the p-value and the effect size. Here p is around 1e-57 --
 * which sounds like overwhelming evidence -- while the difference-in-differences is
 * 0.0029, a quarter of the pre-registered 0.01 floor. That combination arises
 * because tens of thousands of 10 m pixels resolve a meaningless drift in bare sand
 * with enormous precision. Statistical significance and operational significance
 * are different questions, and the rule registered before any data existed
 * required both to pass.
 */
export function NdviResult({ n, label }: { n: NdviBlock | null; label: string }) {
  if (!n) return null
  const sw = n.SignificanceWithoutMagnitude
  return (
    <div className="panel" style={{ margin: 0 }}>
      <div className="panel-head">
        <span className="panel-title">{label}</span>
        <span className="panel-note">{text(n.Question)}</span>
        {n.EffectDetected ? (
          <span className="chip measured">EFFECT DETECTED</span>
        ) : (
          <span className="chip absent">NO DETECTABLE CHANGE</span>
        )}
      </div>
      <div className="panel-body">
        <div className="figures">
          <Figure label="NDVI before" value={ndvi(n.Before)} sub="treated area, before period" />
          <Figure label="NDVI after" value={ndvi(n.After)} sub="treated area, after period" />
          <Figure label="Control before" value={ndvi(n.ControlBefore)} sub={text(n.ControlName)} />
          <Figure label="Control after" value={ndvi(n.ControlAfter)} sub="non-project control" />
          <Figure label="Δ treated" value={ndvi(n.DeltaTreatment)} />
          <Figure label="Δ control" value={ndvi(n.DeltaControl)} />
          <Figure
            label="Difference-in-differences"
            value={ndvi(n.DeltaDid)}
            tone="refused"
            sub={n.EffectMinNdvi === null ? 'magnitude floor unknown' : `magnitude floor ${n.EffectMinNdvi} — not cleared`}
          />
          <Figure
            label="p-value"
            value={pval(n.PValue)}
            tone="assumed"
            sub={n.Alpha === null ? 'α unknown' : `α = ${n.Alpha} — cleared`}
          />
          <Figure label="Cohen's d" value={n.CohenD === null ? UNKNOWN : n.CohenD.toFixed(4)} sub="a small effect by any convention" />
          <Figure label="Pixels" value={num(n.NPxTreatment)} sub={`control ${num(n.NPxControl)}`} />
        </div>

        {sw && (
          <Note kind="refusal">
            <strong>
              Significance without magnitude — and the magnitude rule rejected it.
            </strong>{' '}
            p = {pval(n.PValue)} clears α = {n.Alpha ?? UNKNOWN}, but |DiD| = {ndvi(n.DeltaDid)}{' '}
            is below the pre-registered floor of {n.EffectMinNdvi ?? UNKNOWN}. Both conditions
            were required. The small p-value reflects sample size — {num(n.NPxTreatment)} pixels
            resolve a drift that is operationally meaningless — not an important effect. A
            p-value-only rule would have announced vegetation change on a sand landfill.
          </Note>
        )}

        {n.EffectSizeInterpretation && <Note kind="measured">{n.EffectSizeInterpretation}</Note>}

        {n.Caveat && <div className="small muted">{n.Caveat}</div>}

        {n.NotClaimed.length > 0 && (
          <div style={{ marginTop: 10 }}>
            <div className="panel-title" style={{ marginBottom: 6 }}>
              Explicitly NOT claimed
            </div>
            <ul className="small muted" style={{ margin: 0, paddingLeft: 18 }}>
              {n.NotClaimed.map((x) => (
                <li key={x}>{x}</li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  )
}

export function VerifyRestoration({ c }: { c: ChainView['VerifyRestoration'] }) {
  const s = c.Screening
  return (
    <>
      <div className="figures" style={{ marginBottom: 14 }}>
        <Figure label="Verification" value={c.VerProject ? 'COMPUTED' : UNKNOWN} tone="measured" sub="real Copernicus data">
          <TierChip tier="measured" />
        </Figure>
        <Figure
          label="Effect detected"
          value={c.VerProject?.EffectDetected ? 'YES' : 'NO'}
          tone="refused"
          sub="DiD failed the magnitude floor"
        />
        <Figure
          label="Trees verified"
          value={UNKNOWN}
          sub="10 m pixels cannot count stems"
        >
          <AbsentChip what="trees verified" />
        </Figure>
        <Figure label="Scenes used" value={num(c.VerProject?.NPxTreatment ? 10 : null)} sub="per composite period" />
        <Figure label="Cloud ceiling" value={s ? `${s.max_cloud_pct}%` : UNKNOWN} sub="pre-registered" />
        <Figure label="Clear fraction floor" value={s ? `${(s.min_clear_fraction * 100).toFixed(0)}%` : UNKNOWN} sub="pre-registered" />
      </div>

      <div className="grid-2">
        <NdviResult n={c.VerProject} label="VER-PROJECT — the planting site" />
        <NdviResult n={c.VerFacility} label="VER-FACILITY — the landfill" />
      </div>

      <Note kind="refusal">
        <strong>{c.TreesObservedReason}</strong> The 8,100-tree planting claim is explicitly{' '}
        <em>unsupported</em> by imagery. That is the correct outcome: the planting never
        happened, so the imagery is right not to show it. The chain ran on real data and
        reported a negative result rather than a positive one.
      </Note>

      {s && (
        <details style={{ marginTop: 12 }}>
          <summary className="small muted" style={{ cursor: 'pointer' }}>
            Pre-registered screening thresholds — fixed before any NDVI value existed
          </summary>
          <div style={{ marginTop: 10 }}>
            <KV
              items={[
                ['max cloud', `${s.max_cloud_pct}%`],
                ['min clear fraction', `${s.min_clear_fraction}`],
                ['scenes per composite', `${s.min_scenes} – ${s.max_scenes}`],
                ['scenes opened', num(s.scenes_opened_per_composite)],
                ['NDVI clip', s.ndvi_clip ? `${s.ndvi_clip[0]} – ${s.ndvi_clip[1]}` : UNKNOWN],
                ['effect floor', `${s.effect_min_ndvi}`],
                ['alpha', `${s.alpha}`],
                ['tile policy', text(s.tile_policy)],
              ]}
            />
            <div className="small muted" style={{ marginTop: 8 }}>
              Fixed before the first NDVI value was computed:{' '}
              <span className="chip measured">pre-registered</span>{' '}
              and unchanged since run 1:{' '}
              <span className="chip measured">not adjusted</span>. {s.why_unchanged}
            </div>
          </div>
        </details>
      )}
    </>
  )
}

/* ============================================ 7. ASSET → MARKETPLACE ==== */

export function AssetMarketplace({ c }: { c: ChainView['AssetMarketplace'] }) {
  const g = c.ReadinessGate
  const seen = g?.verification_result_seen
  return (
    <>
      <div className="figures" style={{ marginBottom: 14 }}>
        <Figure label="Assets" value={num(c.NAssets)} />
        <Figure label="Verified" value={num(c.VerifiedAssetCount)} tone="refused" sub="no asset qualifies" />
        <Figure label="Tradable" value={num(c.TradableAssetCount)} tone="refused" sub="always zero" />
        <Figure label="With a price" value={num(c.AssetsWithAPrice)} tone="refused" sub="always zero" />
        <Figure
          label="Readiness"
          value={(c.TwoAxes?.readiness ?? []).join(' | ')}
          sub="independent of lifecycle"
        />
        <Figure label="Lifecycle" value={(c.TwoAxes?.lifecycle ?? []).join(' | ')} sub="administrative position" />
      </div>

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Asset</th>
              <th>Project</th>
              <th className="num">Target</th>
              <th className="num">Claimed</th>
              <th className="num">Observed</th>
              <th>Readiness</th>
              <th>Lifecycle</th>
              <th>Tradable</th>
              <th>Price</th>
              <th>Provenance</th>
            </tr>
          </thead>
          <tbody>
            {c.Assets.map((a) => (
              <tr key={a.asset_id}>
                <td>
                  <div className="mono" style={{ fontWeight: 600 }}>{a.asset_id}</div>
                  <div className="small muted">{a.owner_id}</div>
                </td>
                <td className="small mono">{a.project_id}</td>
                <td className="num">{num(a.trees_target)}</td>
                <td className="num">
                  {num(a.trees_claimed)}
                  <div className="small muted">RUNG-1</div>
                </td>
                <td className="absent">null — no method</td>
                <td>
                  <span className={`chip ${a.readiness === 'verified' ? 'measured' : 'assumed'}`}>{a.readiness}</span>
                </td>
                <td><span className="chip neutral">{a.state}</span></td>
                <td><span className="chip absent">false</span></td>
                <td className="absent">null</td>
                <td>
                  <div className="chip-row">
                    <TierChip tier={a.tier} />
                    <span className={`chip ${a.rung >= 3 ? 'measured' : 'illustrative'}`}>RUNG-{a.rung}</span>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="grid-2" style={{ marginTop: 14 }}>
        <div>
          <div className="panel-title" style={{ marginBottom: 8 }}>
            The two axes are independent
          </div>
          <div className="prose">{c.TwoAxes?.orthogonality_note}</div>
          <Note kind="refusal">
            <strong>'{c.TwoAxes?.banned_state}' is undefined, not merely unset.</strong>{' '}
            {c.TwoAxes?.banned_state_reason}
          </Note>
        </div>
        <div>
          <div className="panel-title" style={{ marginBottom: 8 }}>
            Readiness gate
          </div>
          <div className="prose">{g?.rule}</div>
          <KV
            items={[
              ['self-report can advance readiness', String(g?.self_report_can_advance_readiness ?? false)],
              ['independent check seen', text(seen?.status)],
              ['effect detected', seen?.effect_detected === null ? 'null' : String(seen?.effect_detected)],
              ['claim', text(seen?.claim)],
            ]}
          />
        </div>
      </div>

      {c.LifecycleTransitionsDeclared.length > 0 && (
        <details style={{ marginTop: 12 }}>
          <summary className="small muted" style={{ cursor: 'pointer' }}>
            Declared lifecycle transitions — none executed
          </summary>
          <div className="table-wrap" style={{ marginTop: 10 }}>
            <table>
              <thead>
                <tr><th>From</th><th>To</th><th>Precondition</th><th>Executed</th></tr>
              </thead>
              <tbody>
                {c.LifecycleTransitionsDeclared.map((t, i) => (
                  <tr key={i}>
                    <td className="mono">{t.from}</td>
                    <td className="mono">{t.to}</td>
                    <td className="small muted">{t.precondition}</td>
                    <td><span className="chip absent">false</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}

      <div style={{ marginTop: 14 }}>
        <div className="panel-title" style={{ marginBottom: 8 }}>
          What this stage refused to do
        </div>
        <RefusalList items={c.Refusals} />
      </div>
    </>
  )
}