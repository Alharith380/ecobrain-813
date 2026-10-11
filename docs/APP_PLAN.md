# APP PLAN — C#/.NET + React application layer

**Date:** 2026-10-04 · **Status:** ✅ **BUILT AND RUNNING** — this document is retained as the
design record. For what actually shipped, see §9 below and `POC_SPEC.md` §14.7.
**Scope:** S8 Marketplace/NGO + S9 single screen, built in C#/.NET + React
**Out of scope by directive:** the S0–S7 scientific pipeline. It stays Python, is not rewritten,
and its results are not recomputed.

> **Reconciled 2026-10-04 against the shipped build.** Four points where the plan and the
> implementation diverged, recorded rather than quietly edited away:
>
> | | Planned | Shipped | Why |
> |---|---|---|---|
> | 1 | .NET 9 | **`net8.0`** | User override. No .NET 8 SDK is installed (only 6.0.428 and 9.0.100), but the 9.0.100 SDK targets `net8.0` against the installed `Microsoft.NETCore.App.Ref/8.0.11` / `Microsoft.AspNetCore.App.Ref/8.0.11` packs. Verified with a throwaway `dotnet new web -f net8.0` probe, not assumed. |
> | 2 | `s8_marketplace.py` **deleted**, NGO seed moved to a data file | deleted; seed is composed in `NgoComposer` from `restoration_plan.json` | Nothing needed a separate seed file. The NGO projects *are* the restoration projects, so deriving them avoids a second source of truth. |
> | 3 | separate `Guardrails` namespace | class `Guardrails` lives in `EcoBrain.Application` (folder only) | `EcoBrain.Guardrails` as a namespace shadowed the type name, so `Guardrails.G05…` resolved to the namespace and would not compile. Hit this twice — once in production code, once in the test project (`EcoBrain.Guardrails.Tests`), which is why the test namespace is `EcoBrain.Tests`. |
> | 4 | Swagger / OpenAPI | **omitted** | 14 read-only endpoints behind guardrail middleware. Swagger would be the most attractive thing to click in a demo and the easiest way to imply an API that can be written to. Not shipping it makes "there is no write verb" structural rather than a promise. |

---

## 0 · Four things this plan resolves before any code

| # | Issue | Resolution |
|---|---|---|
| R1 | Your tree says `Blazor UI`; your last line says **the frontend is React** | **React wins.** The layered structure is kept; the `Blazor UI` slot becomes `app/web` (React + Vite + TypeScript). No Blazor. |
| R2 | `s8_marketplace.py` exists, is **broken**, and S8 is now a C# deliverable | **Delete it.** Its illustrative NGO seed moves to a data file (see §5). |
| R3 | The Python AT suite writes to `data/s8/`, which now means "the C# stage" | Move AT results to **`data/qa/acceptance_results.json`**. One-line change in the Python suite. |
| R4 | AT-03 requires all afforestation assumptions to live only in `assumption_ledger.json` | C# **reads** the ledger and **must not** redeclare any rate. A C# test asserts no numeric sequestration constant exists in the C# source. |

---

## 1 · What stays in Python (scientific/ — do not touch)

These produce the artifacts. Nothing in C# may recompute, round, adjust or second-guess them.

| Module | Stage | Emits |
|---|---|---|
| `s1_h5_inspect.py` | S1 | (inspection only) |
| `s2_e4_chain.py`, `s2_emit_criteria.py`, `s2_fetch_plm.py` | S2 | `data/e4/*` |
| `s2v_fetch_ctxv.py` | S2V | CTX-V status (blocked on EDL token) |
| `s3_e1_chain.py`, `s3_reconcile.py` | S3 | `data/e1/*`, `data/recon/s3_reconciliation.json` |
| `s4_reconcile.py`, `s4_aoi_reaudit.py`, `s4_e4_discriminating_power.py` | S4 | `data/recon/s4_*`, `data/e4/e4_attribution_reaudit.*` |
| `s5_reduce.py` | S5 / spec S6 | `data/s5/s5_reduction.json` |
| `s6_restore.py` | S6 / spec S7 | `data/s6/restoration_plan.json`, `data/s6/tree_registry.json` |
| `s7_sentinel2.py` | S7 / spec S7 | `data/s7/sentinel2_verification.json` |
| `s7_asset_registry.py` | S7 / spec S8 | `data/s7/asset_registry.json` |
| `s5_core/` | shared | `Evidence`/`rung`/`tier` model, adapters, `acceptance.py` |
| `s8_marketplace.py` | — | **DELETE** (R2) |

**Hard rule:** Python owns the numbers, the thresholds, the equations and the assumptions.
C# owns presentation, composition and enforcement.

---

## 2 · What moves to C#/.NET

| Concern | Where | Why it belongs there |
|---|---|---|
| S8 Marketplace listings | `Application` | Pure **join** of asset registry + reduction residual. No new science — arithmetic on already-decided numbers. |
| S8 NGO / charity directory | `Application` + `Infrastructure` | Registry and display. **0 external API calls.** |
| S9 single screen aggregation | `Application` | One endpoint composing the 7 sections. |
| Enforcement of P1–P4 | `Application` guards | The prohibitions must hold **at the API boundary**, or the new architecture silently drops the guardrails the Python chain enforced. |
| Artifact loading + schema verification | `Infrastructure` | Contracts live next to the producer. |
| React UI | `app/web` | — |

**C# must never:** recompute NDVI, re-derive `required_trees`, re-evaluate a DiD, re-rank
confidence, or re-decide reconciliation. It reads `ŷ = 1295.27` and displays `1295.27`.

---

## 3 · .NET solution

```
app/
├── EcoBrain.sln
├── Directory.Build.props          # nullable enable, TreatWarningsAsErrors
├── src/
│   ├── EcoBrain.Domain/           # 0 dependencies. DTOs + guardrail enums + exceptions.
│   ├── EcoBrain.Application/      # use cases, view models, P1–P4 guards
│   ├── EcoBrain.Infrastructure/   # ArtifactStore: load + verify contracts + cache
│   ├── EcoBrain.Api/              # ASP.NET Core minimal API, Swagger, CORS
│   └── EcoBrain.Guardrails.Tests/ # xUnit: AT-01..AT-12 mirrored onto the API boundary
└── web/                           # React + Vite + TypeScript
```

| Project | Depends on | Responsibility |
|---|---|---|
| `Domain` | — | DTOs mirroring the Python JSON. Enums `Readiness`, `Lifecycle`, `Tier`. `GuardrailViolationException`. |
| `Application` | Domain | `BuildChainSummary`, `BuildMarketplace`, `BuildNgoDirectory`, `BuildProvenance`. Guardrail guards. |
| `Infrastructure` | Domain, Application | `IArtifactStore` / `FileArtifactStore`. Contract verification. SHA-256 manifest. |
| `Api` | all | Endpoints. Guardrails run **before** serialisation. |
| `Guardrails.Tests` | Domain, Application, Infrastructure | Proves the prohibitions survive the port. |

### API surface

```
GET /api/health
GET /api/chain                 # S9 single screen, all 7 sections, one payload
GET /api/measure               # S3/S4 bottom-up
GET /api/verify-satellite      # S4 E4 upper bound + S7 facility NDVI/DiD
GET /api/reconcile             # S5 decision
GET /api/reduce                # actions + residual (3 variants)
GET /api/restore               # plan + tree registry
GET /api/verify-restoration    # S7 project NDVI/DiD
GET /api/assets                # asset registry
GET /api/marketplace           # S8 listings
GET /api/ngo                   # S8 NGO directory
GET /api/assumptions           # assumption ledger, read-only
GET /api/provenance            # artifact manifest: file, bytes, sha256, producer, stage
GET /api/acceptance            # AT results from data/qa/
```

All endpoints are **read-only**. There is no POST/PUT/DELETE anywhere — a marketplace that
cannot be traded cannot accidentally be traded.

---

## 4 · Contracts between Python and C#

### 4.1 Mechanism

Python writes JSON. C# reads JSON. The coupling is **explicit and verified**, not implicit.

`contracts/artifact_contracts.json` — a manifest generated from the current artifacts:

```json
{
  "version": "1.0.0",
  "generated_from": "data/",
  "artifacts": {
    "data/recon/s4_reconciliation.json": {
      "producer": "s4_reconcile.py",
      "stage": "S4",
      "required_keys": ["y_hat_kg_per_h","sigma_y_kg_per_h","reconciliation",
                        "independent_sources","e4_constraint","confidence","R4"],
      "types": {"y_hat_kg_per_h":"number","reconciliation":"string",
                "satellite_attribution":"null"},
      "nullable_keys": ["satellite_attribution","e4_constraint.value_kg_per_h"]
    }
  }
}
```

`FileArtifactStore` refuses to serve an artifact whose required keys are missing or whose types
drifted, and says which key broke. **Schema drift fails loudly instead of rendering `undefined`.**

`data/qa/artifact_manifest.json` additionally records bytes + SHA-256 + producing stage for every
file, so the UI can display "this number came from this file, written by this script".

### 4.2 Key DTOs (mirroring the real schemas I inspected)

```csharp
// ---- Domain ----
public sealed record S4Reconciliation(
    double   YHatKgPerH,          // 1295.27
    double   SigmaKgPerH,         // 571.68
    string   Reconciliation,      // "unresolved"
    int      IndependentSources,  // 1
    double?  SatelliteAttribution,// null  <-- nullable is the POINT
    E4Constraint E4Constraint,
    S4Confidence Confidence,
    double   R4);                 // 0.02235

public sealed record E4Constraint(
    string  Type,                 // "one-sided 95% upper bound"
    double  ValueKgPerH,          // 6910.0
    bool    ContainsE1Central,    // true
    bool    ContainsE1HighTonnageCase);

public sealed record S5Decision(
    string   DecisionId,
    DecisionInputs Inputs,
    string   Outcome,             // "insufficient_evidence"
    string   Reason,
    bool     HumanReview,         // true
    bool     AutoExecutionPermitted); // false

public sealed record ResidualBlock(
    string   BasisVariant,        // "partial"
    double   ImpactTco2eYr,       // 306358.0
    bool     ImpactIsGross,       // true
    double   ReductionApplicableTco2eYr,
    double   ReductionFullScenarioTco2eYr,
    IReadOnlyDictionary<string, ResidualVariant> Variants, // partial|unreduced|full_scenario
    string   NetStatus,           // "BLOCKED"
    IReadOnlyList<string> NetBlockedOn); // M1..M4

public sealed record EvidenceBlock(   // the mandatory wrapper, mirrored from s5_core
    string Tier, int Rung, string RungLabel,
    string? Provenance, double? Confidence, IReadOnlyList<string> Caveats);

public sealed record Sentinel2Result(
    string  Status,               // COMPUTED | NOT_COMPUTABLE
    string? Reason,
    double? NdviBefore, double? NdviAfter,
    double? NdviControlBefore, double? NdviControlAfter,
    double? DeltaTreatment, double? DeltaControl,
    double? DeltaNdviDid, double? EffectSizeCohenD,
    double? TStat, double? PValue,
    int?    NPxTreatment, int? NPxControl,
    double  Alpha, double MinEffectNdvi,
    bool    EffectDetected,       // false
    string  Claim,               // "no_significant_vegetation_change_detected"
    IReadOnlyList<string> NotClaimed);
```

**`double?` on every satellite number is deliberate.** A non-nullable `double` would invite a
`0` default and silently convert a non-detect into a zero — the exact failure the whole project
is built to prevent. `System.Text.Json` leaves the property `null`; the DTO cannot lie.

```csharp
// ---- Application: the S8 listing, composed, never computed ----
public sealed record MarketplaceListing(
    string  ListingId, string CompanyId, string CompanyDisplay,
    double  EmissionsTco2eYr, bool EmissionsIsNet,
    double  ReductionTco2eYr, double ResidualTco2eYr,
    int     TreesRequired, int TreesRegistered,
    int?    TreesVerified,        // ALWAYS null -- no counting method exists
    int     GapTrees, string GapMeaning,
    Readiness Readiness, Lifecycle LifecycleState,
    bool    Tradable,             // always false
    double? Price, string? PriceCurrency,  // always null
    IReadOnlyList<string> ActionsAvailable, // always empty
    string  AssumptionId,
    string  Tier, int Rung, string RungLabel, double? Confidence,
    ProvenanceBlock Provenance);
```

### 4.3 Number formatting

JSON round-trips `1295.27` exactly. The DTO is `double`; the API returns it raw; **formatting
happens only in React**, with `toLocaleString`. No rounding in C# — a display decision must not
alter the transported value.

---

## 5 · Guardrails ported to C# (`Application/Guardrails`)

The prohibitions are re-implemented as guards that run **before serialisation**, so the new stack
cannot emit something the Python chain refused to emit.

| Guard | Rule | Fires if |
|---|---|---|
| `G01NoAffirmativeConfirmation` | no response string asserts confirmed/corroborated/proven | a claim-bearing field matches, outside a negation |
| `G02DetectionIsNotMeasurement` | no satellite point estimate where `detected ∧ ¬quantified` | any DTO sets `SatelliteAttribution` non-null |
| `G03TreesObservedStaysNull` | `trees_observed` / `trees_verified` always null | any code path assigns one |
| `G04NoPriceNoTradable` | `price`, `price_currency` null; `tradable` false | any listing violates it |
| `G05NoCertifiedState` | readiness ∈ {estimated, verified}, lifecycle ∈ {draft, issued, transferred, retired} | `certified` appears |
| `G06ReadinessNeedsIndependentProof` | `verified` requires `EffectDetected == true` | readiness=verified without it |
| `G07WrapperAlwaysPresent` | every figure carries tier/rung/confidence/provenance | a field is missing |
| `G08NoNetClaim` | no response labels a figure net | `net_status` is not `BLOCKED` while net is claimed |
| `G09ResidualNotAssumedNet` | residual carries `is_net=false` and its blocked reasons | either is dropped |
| `G10NoSyntheticSubstitution` | verification is real data or `NOT_COMPUTABLE` | a fabricated value appears |

A violation throws `GuardrailViolationException` → HTTP 500 with the guard id. **The API would
rather fail than lie.** This is the C# mirror of AT-08/AT-09/AT-12, and it is what makes the port
safe rather than a regression.

---

## 6 · S8 / S9 page structure

### S9 — single screen, 7 sections (React, `/`)

A sticky header is **always** visible: `confidence 23.21 %` · `reconciliation UNRESOLVED` ·
`SIMULATED` chips · `not certified` · `net BLOCKED`.

| § | Section | Headline content |
|---|---|---|
| 1 | **Measure** | Bottom-Up 1,295 ± 572 kg CH₄/h · AR6 gross 306,358 tCO₂e/yr · `gross`, never net |
| 2 | **Verify (satellite)** | plume **DETECTED** · attributed (0.1° wind, 137 m) · flux CI **[0, 6,910]** · **not quantified** |
| 3 | **Reconcile** | **UNRESOLVED** · 1 of 5 independent sources · χ²/dof degenerate · confidence 23.21 % LOW |
| 4 | **Reduce** | 5 actions, **1 applicable / 4 blocked** · residual **partial = 302,238** · unreduced & full-scenario shown for comparison |
| 5 | **Restore** | `UAE_native_afforestation_v1` · 34,346 to deliver / **49,065** to plant · `REST-001` · editable |
| 6 | **Verify Restoration** | Sentinel-2 DiD **Δ = +0.0029, p = 3.6e-57, d = 0.11 → NO_DETECTABLE_CHANGE** |
| 7 | **Asset → Marketplace** | `ENV-AD5581` · `estimated / draft` · tradable FALSE · no price · listing |

Section 6 is the point of the whole demo: the pipeline ran on **real Copernicus data**, found
nothing, and says so.

### S8 — three routes

| Route | Content |
|---|---|
| `/marketplace` | the listing board. Columns exactly as specified: `COMP-A \| emissions \| reduction \| residual \| trees required \| trees registered \| trees verified \| surplus \| readiness \| lifecycle`. Surplus headed **"obligation gap — not inventory"**. Zero price cells, no action buttons. |
| `/ngo` | `NGO → project → location → restoration type → target trees → registered trees → verification status → funding status`. Includes `UAE-MANG-002`, a mangrove project with **no tree target**, so the registry does not force every restoration type into one unit. |
| `/assets` | asset detail: the two axes, readiness reason, provenance chain, verification evidence. |
| `/provenance` | artifact manifest: file → bytes → sha256 → producer → stage. Every number on the site links to its source here. |

---

## 7 · File tree (target)

```
hakathon/
├── docs/                            ← all project documents (POC_SPEC.md — the single
│                                      source of truth —, APP_PLAN.md, PITCH_DECK_BRIEF.md,
│                                      S1_DECISION.md, S2_*.md, S3_RESULT.md, S5_PLAN.md,
│                                      S7_RESULT.md)
│
├── scientific/                     ← Python S0–S7 (MOVED, UNCHANGED)
│   ├── s1_h5_inspect.py
│   ├── s2_e4_chain.py  s2_emit_criteria.py  s2_fetch_plm.py  s2v_fetch_ctxv.py
│   ├── s3_e1_chain.py   s3_reconcile.py
│   ├── s4_reconcile.py  s4_aoi_reaudit.py  s4_e4_discriminating_power.py
│   ├── s5_reduce.py  s6_restore.py
│   ├── s7_sentinel2.py  s7_asset_registry.py
│   ├── s5_core/  (__init__.py, acceptance.py)
│   ├── requirements.txt            ← NEW: pins the 19 EO packages actually used
│   └── README.md                   ← NEW: how to regenerate every artifact
│
├── data/                           ← artifacts (Python writes, C# reads; unchanged paths)
│   ├── e1/ e4/ met/ recon/ s5/ s6/ s7/ qa/
│   └── app/ngo_seed.json           ← NEW: illustrative NGO content, as DATA
│
├── contracts/
│   └── artifact_contracts.json     ← NEW: schema manifest + drift policy
│
├── app/
│   ├── EcoBrain.sln  Directory.Build.props
│   ├── src/
│   │   ├── EcoBrain.Domain/
│   │   │   ├── Contracts/   (S4Reconciliation, S5Decision, ResidualBlock, EvidenceBlock,
│   │   │   │                  Sentinel2Result, AssetRecord, TreeRegistryRow, AssumptionLedger…)
│   │   │   ├── Enums.cs     (Readiness, Lifecycle, Tier, GuardrailId)
│   │   │   └── GuardrailViolationException.cs
│   │   ├── EcoBrain.Application/
│   │   │   ├── Abstractions/ IArtifactStore, IChainComposer…
│   │   │   ├── UseCases/    BuildChainSummary, BuildMarketplace, BuildNgoDirectory,
│   │   │   │                BuildProvenance, BuildAssumptions
│   │   │   └── Guardrails/  G01..G10 + GuardrailRunner
│   │   ├── EcoBrain.Infrastructure/
│   │   │   ├── FileArtifactStore.cs
│   │   │   ├── ContractVerifier.cs
│   │   │   └── ArtifactManifestBuilder.cs
│   │   ├── EcoBrain.Api/
│   │   │   ├── Program.cs
│   │   │   └── Endpoints/   (Health, Chain, Measure, Reconcile, Reduce, Restore,
│   │   │                   Assets, Marketplace, Ngo, Assumptions, Provenance, Acceptance)
│   │   └── EcoBrain.Guardrails.Tests/
│   │       └── G01..G10Tests.cs, ContractDriftTests.cs
│   └── web/                        ← React + Vite + TypeScript
│       ├── package.json  vite.config.ts  tsconfig.json
│       └── src/
│           ├── api/            typed client generated from the OpenAPI document
│           ├── components/     ProvenanceBadge, RungChip, GuardrailBanner,
│           │                   StickyConfidenceBar, NullField, ScenarioEstimate
│           ├── sections/       Measure, VerifySatellite, Reconcile, Reduce,
│           │                   Restore, VerifyRestoration, AssetMarketplace
│           ├── pages/          SingleScreen, Marketplace, Ngo, Assets, Provenance
│           └── types/          generated from contracts
└── run/
    ├── regenerate-artifacts.ps1   ← Python S0–S7 end to end
    ├── run-api.ps1
    └── run-web.ps1
```

---

## 8 · Build order

| Step | Deliverable | Gate |
|---|---|---|
| 1 | `scientific/` move + `requirements.txt` + `README.md`; delete `s8_marketplace.py`; move AT output to `data/qa/` | Python re-runs and reproduces byte-identical science |
| 2 | `contracts/artifact_contracts.json` generated from real artifacts | every artifact listed, types captured |
| 3 | `Domain` DTOs mirroring the schemas in §4.2 | deserialise every artifact with zero unknown-field failures |
| 4 | `Infrastructure` `FileArtifactStore` + `ContractVerifier` | corrupt an artifact → refuses and names the key |
| 5 | `Application` guards G01–G10 | a deliberate violation is caught in a test |
| 6 | `Application` use cases + `Api` endpoints | `/api/chain` returns all 7 sections |
| 7 | React `SingleScreen` | the demo runs |
| 8 | React `Marketplace` + `Ngo` + `Provenance` | the columns you specified are on screen |
| 9 | `Guardrails.Tests` mirroring AT-01–AT-12 | all green |
| 10 | `run/*.ps1` + final demo pass | one command starts the stack |

---

## 9 · What this application will still refuse to say

Ported intact, enforced in C# this time, not just in Python:

```
Bottom-Up is confirmed .................. S4 reconciliation = unresolved, and the API says so
Satellite measured the emission .......... value null, one-sided 95% upper bound 6,910 kg/h
8,420 trees were verified ................ trees_observed / trees_verified stay null
49,065 trees remove 302,238 tCO2e ........ scenario output, editable in the ledger, never accounting
Vegetation change was detected ........... effect_detected = false, |DiD| = 0.0029 < 0.01
This asset can be traded ................. tradable = false, price = null, no endpoints to trade
This is a certified credit ............... 'certified' is not a reachable state
This is a net emission figure ............ net_status = BLOCKED on M1–M4
EcoBrain-813 observed this ............... Adapter813 is a stub; no 813 data exists
```

---

## 10 · Three decisions I needed from you — all three now resolved

1. **R1 — React, not Blazor.** ✅ **Resolved: React.** Vite + TypeScript in `app/web`.
2. **`data/` location.** ✅ **Resolved: `data/` stays at the repo root.** Nine S2/S3/S4 scripts
   hard-code an absolute `ROOT`, so they already resolve there. Six files that were
   `__file__`-relative were converted to `scientific/rootpath.py`, which walks up for
   `data/` and `scientific/` and honours `ECOBRAIN_ROOT`.
3. **Move `scientific/`, or leave Python at the root?** ✅ **Moved**, with the verification
   proposed below actually performed rather than assumed:

   ```text
   25 / 25 derived artifacts byte-identical after the move
   ```

   The only diffs were the AT results path (`data/s8/` → `data/qa/`), the one planned delete,
   and `sentinel2_verification.json`, whose five differences were **all provenance hygiene**:
   `elapsed_s` 909.0 → 35.5 from the disk cache, two natively-emitted explanatory strings, and
   removal of the now-obsolete hand-patched `completeness_note`. **Every scientific value was
   bit-identical.**

---

## 11 · What actually shipped

Recorded here because a plan left to drift from its build becomes misleading, and this one
already said "PLAN ONLY".

### Verified, on the real artifacts, with no synthetic data

```text
.NET 8 solution          0 warnings, 0 errors  (TreatWarningsAsErrors on)
TypeScript               tsc --noEmit clean under strict; vite build 42 modules, 211.88 kB
Python AT-01 … AT-12     12 / 12 PASS
C# Guardrails.Tests      20 / 20 PASS
Endpoints                14 / 14 HTTP 200
POST/PUT/PATCH/DELETE    405 Method Not Allowed, all four verbs
```

### Deliberate refusals, demonstrated rather than asserted

Proven against a staged copy of the artifacts in `%TEMP%`, so the real ones were untouched:

```text
readiness = "certified"        → 500 guardrail_violation  G05NoCertifiedState
                                   rule:   'certified' is undefined, not merely unset
                                   detail: asset[ENV-AD5581].readiness is "certified"

a contracted number → a string  → 500 contract_violation
                                   'required_trees.trees_to_plant' is string but the
                                   contract declares number
```

Both name the guardrail and the leaf. Neither degrades into a plausible-looking response.

### Three real defects, found by writing the tests

| Defect | Consequence |
|---|---|
| `S2Screening` read `ndvi_clip_min`/`ndvi_clip_max` as scalars; the artifact stores one `ndvi_clip` **array** | Both silently defaulted to **0**. The pre-registered clip bounds displayed as `0.0 – 0.0`. A missing JSON key leaves a non-nullable `double` at zero, and **zero looks like a measurement** — the project's own failure mode, occurring inside the mechanism built to detect it |
| `0.01` and `0.05` as literals in `ChainComposer` | Two pre-registered thresholds lived in C# source. A threshold that can be invented by omission is not pre-registered; it is a default wearing a lab coat. Now `double?` and read through |
| `VerifyStillNull` read `nullable_keys` as "currently null" | Fourteen **false** drift reports on first run — `p_value` legitimately holds `8.31e-37` now. The manifest now separates `null_leaves` (frozen promise) from `nullable_keys` (pinned names) |

And one finding worth recording because the guard caught **my** mistake: `ChainComposer` was
passing `two_axes.banned_state` — the *name* of the prohibited state — into the readiness slot
of G05, and G05 correctly refused to serve. The guard working on first contact with real data.

### Running it

```powershell
dotnet run --project app\src\EcoBrain.Api   # .NET 8 on :5199 (launch profile)
npm --prefix app\web run dev                # vite on :5173, proxying /api → :5199
```

Both ports come from checked-in config: `launchSettings.json` pins the API to
`http://localhost:5199`, and `vite.config.ts` pins the UI to 5173 and proxies `/api` to 5199 —
so the two commands line up without any environment variable. If you *do* override the API URL
via `ASPNETCORE_URLS`, note that a launch profile's `applicationUrl` takes precedence over it;
the original `run-api.ps1` passed `--no-launch-profile` for exactly that reason. Getting this
wrong looks like an application bug (UI loads, every request 502s) rather than a port mismatch.

The `run/` scripts — `run-api.ps1`, `run-web.ps1` and `regenerate-artifacts.ps1` — were
removed during repo cleanup. `regenerate-artifacts.ps1` re-ran every stage in dependency
order, refreshed the contract manifest, ran the acceptance suite, and built the solution; the
stage order now lives in `scientific/README.md`. It decided only *what* to run and *in what
order*; no threshold, assumption or equation was touched by it.

### Environment note

No .NET 8 SDK is installed — SDKs 6.0.428 and 9.0.100 — but `net8.0` builds and runs against
the installed 8.0.11 targeting packs. Verified, not assumed.