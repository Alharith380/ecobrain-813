import type { AssetRegistry, MarketplaceView, NgoView, ProvenanceView, AcceptanceResults } from '../api/client'
import { num, pct, text, UNKNOWN } from '../api/client'
import { Async } from '../hooks'
import { KV } from '../components/Layout'
import { AbsentChip, Figure, Note, RefusalList, TierChip } from '../components/Provenance'

/* ====================================================== MARKETPLACE ====== */

/**
 * S8 — the listing board.
 *
 * The column set is fixed by the brief and every column is present, including the
 * two whose honest value is null. A column that had been dropped for being empty
 * would be the most misleading cell in the table, so they stay and are marked.
 *
 * "Surplus" is headed as an obligation gap. The upstream artifact calls it
 * `surplus_trees`, which reads like inventory; the gap between what the scenario
 * requires and what has been claimed is work still to be done, and nothing here
 * can acquire it.
 */
export function MarketplacePage() {
  return (
    <Async<MarketplaceView> path="/marketplace" what="the marketplace">
      {(m) => (
        <>
          <div className="banner">
            <div className="banner-title">This is not a financial market</div>
            <div className="banner-body">
              {m.WhatThisIs}
              <ul style={{ margin: '8px 0 0', paddingLeft: 18 }}>
                {m.WhatThisIsNot.map((x) => (
                  <li key={x}>{x}</li>
                ))}
              </ul>
            </div>
          </div>

          <div className="figures" style={{ marginBottom: 16 }}>
            <Figure label="Listings" value={num(m.Listings.length)} />
            <Figure label="Verified" value={num(m.VerifiedAssetCount)} tone="refused" sub="none qualify" />
            <Figure label="Tradable" value={num(m.TradableAssetCount)} tone="refused" />
            <Figure label="With a price" value={num(m.AssetsWithAPrice)} tone="refused" />
            <Figure label="Reconciliation" value={m.Reconciliation.toUpperCase()} tone="refused" />
            <Figure label="Confidence" value={pct((m.Confidence ?? 0) / 100, 2)} tone="refused" />
          </div>

          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Company</th>
                  <th className="num">Emissions tCO₂e/yr</th>
                  <th className="num">Reduction</th>
                  <th className="num">Residual</th>
                  <th className="num">Trees required</th>
                  <th className="num">Trees registered</th>
                  <th className="num">Trees verified</th>
                  <th className="num">Obligation gap</th>
                  <th>Asset readiness</th>
                  <th>Lifecycle</th>
                  <th className="num">Tradable</th>
                  <th className="num">Price</th>
                </tr>
              </thead>
              <tbody>
                {m.Listings.map((l) => (
                  <tr key={l.ListingId}>
                    <td>
                      <div style={{ fontWeight: 600 }}>{l.CompanyId}</div>
                      <div className="small muted mono">{l.ListingId}</div>
                    </td>
                    <td className="num" title={l.EmissionsBasis}>
                      {num(l.EmissionsTco2eYr)}
                      <div className="small muted">gross</div>
                    </td>
                    <td className="num" title={l.ReductionBasis}>
                      {num(l.ReductionTco2eYr)}
                      <div className="small muted">illustrative</div>
                    </td>
                    <td className="num" title={`variant: ${l.ResidualBasisVariant}`}>
                      {num(l.ResidualTco2eYr)}
                      <div className="small muted">{l.ResidualBasisVariant}</div>
                    </td>
                    <td className="num">{num(l.TreesRequired)}</td>
                    <td className="num">
                      {num(l.TreesRegistered)}
                      <div className="small muted">RUNG-1 claim</div>
                    </td>
                    <td className="absent" title={l.TreesVerifiedReason}>
                      null — no method
                    </td>
                    <td className="num" title={l.GapMeaning}>
                      {num(l.GapTrees)}
                      <div className="small muted">not inventory</div>
                    </td>
                    <td>
                      <span className={`chip ${l.Readiness === 'verified' ? 'measured' : 'assumed'}`}>
                        {l.Readiness}
                      </span>
                    </td>
                    <td><span className="chip neutral">{l.LifecycleState}</span></td>
                    <td className="num"><span className="chip absent">false</span></td>
                    <td className="absent">{l.Price === null ? 'null' : num(l.Price)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <Note kind="assumed">
            <strong>{m.SurplusRule}</strong> {m.ReadinessRule}
          </Note>

          <div className="grid-2">
            <div>
              <div className="panel-title" style={{ marginBottom: 8 }}>
                Per-listing evidence
              </div>
              <div className="stack">
                {m.Listings.map((l) => (
                  <div key={l.ListingId} className="note">
                    <div className="row" style={{ marginBottom: 6 }}>
                      <span className="mono" style={{ fontWeight: 600 }}>{l.ListingId}</span>
                      <TierChip tier={l.Tier} />
                      <span className="chip illustrative">RUNG-{l.Rung}</span>
                      <span className="chip neutral">{l.VerificationStatus}</span>
                    </div>
                    <KV
                      items={[
                        ['readiness', `${l.Readiness} / ${l.LifecycleState}`],
                        ['verification', text(l.VerificationDetail)],
                        ['trees verified', 'null — ' + l.TreesVerifiedReason],
                        ['tradable', `${l.Tradable} — ${text(l.ActionsWithheldReason)}`],
                        ['price', l.PriceDisplay],
                        ['assumption', l.AssumptionId],
                        ['confidence', l.Confidence === null ? UNKNOWN : pct(l.Confidence / 100, 2)],
                      ]}
                    />
                  </div>
                ))}
              </div>
            </div>
          </div>
        </>
      )}
    </Async>
  )
}

/* ============================================================== NGO ====== */

/**
 * S8 — the NGO directory.
 *
 * A registry only. No organisation was contacted and no HTTP client exists in the
 * code that builds this view. One project in the list is a mangrove restoration
 * with no tree target at all, because a registry that can only express restoration
 * as a stem count would misrepresent how the discipline actually measures it.
 */
export function NgoPage() {
  return (
    <Async<NgoView> path="/ngo" what="the NGO directory">
      {(n) => (
        <>
          <div className="banner">
            <div className="banner-title">Registry only — no organisation was contacted</div>
            <div className="banner-body">
              {n.ExternalApiPolicy}
              <div style={{ marginTop: 8 }}>
                External API calls made: <span className="mono">{n.ExternalApiCalls}</span>
              </div>
              <ul style={{ margin: '8px 0 0', paddingLeft: 18 }}>
                {n.WhatThisIsNot.map((x) => (
                  <li key={x}>{x}</li>
                ))}
              </ul>
            </div>
          </div>

          <div className="table-wrap" style={{ marginBottom: 16 }}>
            <table>
              <thead>
                <tr>
                  <th>NGO</th>
                  <th>Project</th>
                  <th>Location</th>
                  <th>Restoration type</th>
                  <th className="num">Target trees</th>
                  <th className="num">Registered</th>
                  <th className="num">Observed</th>
                  <th>Verification</th>
                  <th>Funding</th>
                  <th className="num">Amount</th>
                  <th>Provenance</th>
                </tr>
              </thead>
              <tbody>
                {n.Projects.map((p) => (
                  <tr key={p.ProjectId}>
                    <td className="mono">{p.NgoId}</td>
                    <td>
                      <div className="mono small">{p.ProjectId}</div>
                      {p.CompanyId && <div className="small muted">{p.CompanyId}</div>}
                    </td>
                    <td className="small">
                      {p.Location?.land_state ?? UNKNOWN}
                      {p.Location?.bbox_wgs84?.length === 4 && (
                        <div className="small muted mono">
                          {p.Location.bbox_wgs84.map((x) => x.toFixed(4)).join(', ')}
                        </div>
                      )}
                    </td>
                    <td className="small">{p.RestorationType}</td>
                    <td className="num">
                      {p.TargetTrees === null ? (
                        <span className="absent" title={p.TargetTreesReason ?? ''}>
                          not measured in trees
                        </span>
                      ) : (
                        num(p.TargetTrees)
                      )}
                    </td>
                    <td className="num">
                      {p.RegisteredTrees === null ? <span className="absent">—</span> : num(p.RegisteredTrees)}
                    </td>
                    <td className="absent">null — no method</td>
                    <td>
                      <span className={`chip ${p.VerificationStatus === 'no_change_detected' ? 'assumed' : 'neutral'}`}>
                        {p.VerificationStatus}
                      </span>
                    </td>
                    <td><span className="chip neutral">{p.FundingStatus}</span></td>
                    <td className="absent">
                      null
                      <div className="small">{p.FundingNote.slice(0, 42)}…</div>
                    </td>
                    <td>
                      <div className="chip-row">
                        <TierChip tier={p.Tier} />
                        <span className="chip illustrative">RUNG-{p.Rung}</span>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="grid-2">
            <div>
              <div className="panel-title" style={{ marginBottom: 8 }}>
                Organisations in the directory
              </div>
              <div className="stack">
                {n.Organisations.map((o) => (
                  <div key={o.NgoId} className="note">
                    <div className="row" style={{ marginBottom: 4 }}>
                      <span className="mono" style={{ fontWeight: 600 }}>{o.NgoId}</span>
                      <span className="chip absent">does not exist</span>
                    </div>
                    <div style={{ fontWeight: 600 }}>{o.Name}</div>
                    <div className="small muted">focus: {o.Focus} · regions: {o.Regions.join(', ')}</div>
                    <div className="small muted" style={{ marginTop: 4 }}>{o.Statement}</div>
                  </div>
                ))}
              </div>
            </div>
            <div>
              <div className="panel-title" style={{ marginBottom: 8 }}>
                Why one project has no tree target
              </div>
              <div className="prose">
                Mangrove restoration is measured by area and stem density, not by tree count.
                Forcing it into the same unit would have meant inventing a tree target the
                project has no method to set. The registry keeps the shape and leaves the
                value null.
              </div>
              <Note kind="measured">
                <strong>AbsentChip behaviour is the point.</strong> A null in this table is a
                deliberate non-answer. Rendering it as zero, or dropping the column, would each
                tell a reader something false.
              </Note>
            </div>
          </div>
        </>
      )}
    </Async>
  )
}

/* =========================================================== ASSETS ====== */

export function AssetsPage() {
  return (
    <Async<AssetRegistry> path="/assets" what="the asset registry">
      {(a) => (
        <>
          <div className="figures" style={{ marginBottom: 16 }}>
            <Figure label="Assets" value={num(a.n_assets)} />
            <Figure label="Readiness states" value={(a.two_axes?.readiness ?? []).join(' | ')} />
            <Figure label="Lifecycle states" value={(a.two_axes?.lifecycle ?? []).join(' | ')} />
            <Figure
              label={`'${a.two_axes?.banned_state ?? ''}' state`}
              value="UNDEFINED"
              tone="refused"
              sub="not merely unset"
            >
              <AbsentChip what={a.two_axes?.banned_state ?? 'certified'} />
            </Figure>
          </div>

          {a.assets.map((x) => (
            <div key={x.asset_id} className="panel">
              <div className="panel-head">
                <span className="panel-num mono">{x.asset_id}</span>
                <span className="panel-title">{x.project_id}</span>
                <span className="panel-note">{x.location?.land_state}</span>
                <span className={`chip ${x.readiness === 'verified' ? 'measured' : 'assumed'}`}>{x.readiness}</span>
                <span className="chip neutral">{x.state}</span>
              </div>
              <div className="panel-body">
                <div className="grid-2">
                  <KV
                    items={[
                      ['readiness reason', text(x.readiness_reason)],
                      ['lifecycle reason', text(x.state_reason)],
                      ['status (display)', x.status],
                      ['verification', `${x.verification_status} — ${text(x.verification_detail)}`],
                      ['tradable', `${x.tradable} — ${text(x.tradable_reason)}`],
                      ['monetary fields', text(x.monetary_fields)],
                    ]}
                  />
                  <KV
                    items={[
                      ['trees target', num(x.trees_target)],
                      ['trees claimed (RUNG-1)', num(x.trees_claimed)],
                      ['trees observed', 'null'],
                      ['gap / not inventory', num(x.surplus_trees)],
                      ['assumption', x.assumption_id],
                      ['confidence', x.confidence === null ? UNKNOWN : pct(x.confidence / 100, 2)],
                    ]}
                  />
                </div>
                <Note kind="refusal">
                  <strong>trees_observed is null.</strong> {x.trees_observed_reason}
                </Note>
                <KV
                  items={[
                    ['provenance', text(x.provenance?.required)],
                    ['claim', text(x.provenance?.claimed)],
                    ['independent check', text(x.provenance?.independent_check)],
                  ]}
                />
              </div>
            </div>
          ))}

          <div className="panel">
            <div className="panel-head">
              <span className="panel-title">What the asset stage refused to do</span>
            </div>
            <div className="panel-body">
              <RefusalList items={a.refusals} />
            </div>
          </div>
        </>
      )}
    </Async>
  )
}

/* ======================================================= PROVENANCE ====== */

/**
 * Every figure on this site links back to a file, a script and a stage.
 *
 * The status column is the interesting part. `CHANGED_SINCE_DECLARED` is not a
 * failure: re-running a Python stage legitimately rewrites its output. What would
 * be a failure is `NULL_SLOT_POPULATED`, because that means a stage began putting a
 * value where the honest answer was "unknown".
 */
export function ProvenancePage() {
  return (
    <Async<ProvenanceView> path="/provenance" what="the provenance manifest">
      {(p) => (
        <>
          <div className="figures" style={{ marginBottom: 16 }}>
            <Figure label="Contracted artifacts" value={num(p.TotalArtifacts)} />
            <Figure label="Verified" value={num(p.Verified)} tone="measured" />
            <Figure label="Changed since declared" value={num(p.TotalArtifacts - p.Verified - p.Missing - p.NullSlotsPopulated)} />
            <Figure label="Contract drift" value={num(p.Drifted)} tone={p.Drifted > 0 ? 'refused' : undefined} />
            <Figure
              label="Null slots populated"
              value={num(p.NullSlotsPopulated)}
              tone={p.NullSlotsPopulated > 0 ? 'refused' : undefined}
              sub="would mean a stage began manufacturing a value"
            />
            <Figure label="Missing" value={num(p.Missing)} tone={p.Missing > 0 ? 'refused' : undefined} />
          </div>

          <Note kind="measured">
            <strong>Contract v{p.ContractVersion}</strong> from <span className="mono">{p.ContractPath}</span>.{' '}
            Consumer may recompute: <span className="mono">{String(p.ConsumerMayRecompute)}</span>.
            <ul style={{ margin: '6px 0 0', paddingLeft: 18 }}>
              {p.Policy.map((x) => (
                <li key={x}>{x}</li>
              ))}
            </ul>
          </Note>

          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Artifact</th>
                  <th>Stage</th>
                  <th>Producer</th>
                  <th className="num">Bytes</th>
                  <th>Status</th>
                  <th>Note</th>
                </tr>
              </thead>
              <tbody>
                {p.Rows.map((r) => (
                  <tr key={r.Path}>
                    <td>
                      <div className="mono small" style={{ fontWeight: 600 }}>{r.Path}</div>
                      <div className="hash">{r.LiveSha256.slice(0, 32)}…</div>
                    </td>
                    <td><span className="chip neutral">{r.Contract.stage}</span></td>
                    <td className="small mono">{r.Contract.producer}</td>
                    <td className="num">{num(r.Bytes)}</td>
                    <td>
                      <span
                        className={`chip ${
                          r.Status === 'VERIFIED' ? 'measured'
                          : r.Status === 'MISSING' || r.Status === 'CONTRACT_DRIFT' || r.Status === 'NULL_SLOT_POPULATED' ? 'refusal'
                          : 'neutral'
                        }`}
                      >
                        {r.Status}
                      </span>
                    </td>
                    <td className="small muted">
                      {r.Note}
                      {r.NullSlotFindings?.map((f) => (
                        <div key={f.Path} className="small" style={{ color: 'var(--refusal)' }}>
                          {f.Path}: {f.Message}
                        </div>
                      ))}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <AcceptanceBlock />
        </>
      )}
    </Async>
  )
}

/** The Python acceptance suite's verdicts, shown next to the C# guardrails. */
function AcceptanceBlock() {
  return (
    <Async<AcceptanceResults> path="/acceptance" what="the acceptance suite">
      {(a) => (
        <div className="panel" style={{ marginTop: 16 }}>
          <div className="panel-head">
            <span className="panel-title">{a.suite}</span>
            <span className="panel-note">run by the Python pipeline against the final artifacts</span>
            <span className={`chip ${a.n_fail === 0 ? 'measured' : 'refusal'}`}>
              {a.n_pass} / {a.n} PASS
            </span>
          </div>
          <div className="panel-body">
            <div className="table-wrap">
              <table>
                <thead>
                  <tr><th>Test</th><th>Title</th><th>Verdict</th><th>Detail</th></tr>
                </thead>
                <tbody>
                  {a.results.map((r) => (
                    <tr key={r.id}>
                      <td className="mono">{r.id}</td>
                      <td>{r.title}</td>
                      <td>
                        <span className={`chip ${r.verdict === 'PASS' ? 'measured' : 'refusal'}`}>{r.verdict}</span>
                      </td>
                      <td className="small muted">{r.detail}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Note kind="measured">{a.policy}</Note>
          </div>
        </div>
      )}
    </Async>
  )
}