# S5 PLAN — Reduction → Restoration → Verification → Asset → Marketplace

**Stage:** S5–S8 · **Date:** 2026-10-03 · **Executor:** AI agent
**Status:** PLAN ONLY — no code written for the downstream chain yet
**Authority:** `POC_SPEC.md` (frozen) · canonical state per §14.5 and §14.6
**Governing principle:** the hard scientific core is **done and closed**. Nothing downstream may
weaken, re-interpret, or paper over it. This chain is a *consumer* of S4's output, never a substitute
for it.

---

## 0 · Canonical state this chain inherits (read before anything else)

These five statements are the **only** inputs the downstream chain is permitted to assume. They are
established, tested, and not reopenable without a new reproducible defect.

| # | Statement | Value | Source |
|---|---|---|---|
| C1 | Satellite plume detection | **detected** — in-AOI, wind-aligned, passes all pre-registered filters | §14.5 |
| C2 | Attribution | **supported** — spatial containment **and** 0.1° wind alignment, 137 m from source | §14.5 |
| C3 | Quantitative flux | **high uncertainty** — 2,917.6 ± 2,037.1 kg/h, 95 % CI **[0, 6,910]** | §14.5 |
| C4 | Reconciliation with Bottom-Up | **unresolved** — z vs zero 1.43, z vs E1 +0.77 | §14.6 |
| C5 | Confidence | **low** — 23.21 %, both caps active | §14.6 |

Supporting numbers: ground estimate **1,295.3 ± 571.7 kg CH₄/h** (44 % rel), AR6 gross **306,358
tCO₂e/yr**, `R₄` = 0.02235, **1 independent source of 5** evidence slots.

### 0.1 The four things this chain may never do

These are inherited prohibitions. Each has a mechanical acceptance test (§5) — not a code review, a
**test that fails the build**.

| # | Prohibition | Rationale |
|---|---|---|
| **P1** | Never claim Bottom-Up is **confirmed** | C4 says unresolved. Consistency (z = +0.77) is not agreement. |
| **P2** | Never let a detection become a measurement | C3: CI spans zero. `plume_detected ≠ quantified`. |
| **P3** | Never present any tree→carbon figure as certified accounting | All conversions are illustrative scenarios (§3, `REST-001`). |
| **P4** | Never emit a financial price, credit, or tradeable instrument | Marketplace is a prototype over provenance, not a market. |

### 0.2 The honest framing the demo must carry

```
Satellite:  DETECTED · ATTRIBUTED · NOT QUANTIFIED
Bottom-Up:  1,295 ± 572 kg CH4/h
Reconcile:  UNRESOLVED   (independent sources: 1 of 5)
Confidence: 23.21%       LOW
```

The engine's *decision* output must be `insufficient_evidence` — **not** "agreement" and **not**
"conflict". See §3.3.

---

## 1 · Adapter boundary — EMIT/Tanager today, 813 tomorrow

Item 11 of the directive. The engine must not be written against EMIT.

```
                    ┌──────────────────────────────────────┐
   observation ───► │  HyperspectralObservation  (frozen)  │ ───► engine
                    │  + SpectralAdapter  (pluggable)      │
                    └──────────────────────────────────────┘
                                      ▲
              ┌───────────────────────┼───────────────────────┐
        EMITAdapter              TanagerAdapter         813Adapter
        (validation/dev)         (validation)            (FUTURE — stub only)
```

**Rule:** an adapter translates a sensor product into `HyperspectralObservation`. It performs **no
science** — no detection, no flux, no filtering. The engine is identical for all adapters.

**813 in this PoC:** a **type stub and a fixture only**. No 813 data exists, none is fabricated, and
the adapter must raise `NotImplementedError` on any real input. Acceptance test **AT-01** (§5).

---

## 2 · Stage map and exit gates

| Stage | Deliverable | Exit gate | Verdict expected |
|---|---|---|---|
| **S5** | `Observation` model + adapters · Reduction engine · residual | typed decisions; reduction table with **every** cost labelled synthetic | `PASS` |
| **S6** | Restoration plan · tree registry · Sentinel-2 verification | `remaining` → plan → trees, each with `assumption_id`; NDVI before/after/control + p-value | `PASS (prototype)` |
| **S7** | Environmental Asset Registry + lifecycle | `draft→issued→transferred→retired` all reachable; `tradable` **always** FALSE | `PASS (prototype)` |
| **S8** | NGO registry · Marketplace · single end-to-end screen | every asset traces to an assumption id; **zero** prices | `PASS (prototype)` |

**`PASS (prototype)`** means the state machine runs correctly on synthetic data. It is **not** a claim
that any real project was verified.

---

## 3 · S5 — Reduction

### 3.1 Inputs

| Field | Type | Source | Tier |
|---|---|---|---|
| `impact_tco2e_yr` | float | `s3_reconciliation.json` → E1 AR6 306,358 | **derived from real PDD inputs** |
| `impact_is_gross` | bool | `true` — S3-D2: this is **gross generation**, not net | **real** |
| `net_blocked_on` | list | `["M1","M2","M3","M4"]` — capture efficiency missing | **real gap** |
| `confidence` | float | 23.21 | real |
| `reconciliation` | enum | `unresolved` | real |

> ⚠ **The reduction engine is driven by a GROSS figure that is blocked from becoming NET.** Reduction
> planning without capture efficiency is incomplete by construction. This is surfaced in the UI as a
> banner, not hidden. `reduction_is_partial = true` on every output.

### 3.2 Action model — actions reduce, they do not "offset"

Per the directive: never "you have emissions, plant trees". Energy/methane/waste actions come first.

```json
{
  "action_id": "ACT-ENERGY-01",
  "category": "energy_efficiency",
  "label": "Landfill gas power plant efficiency upgrade",
  "mechanism": "increases_electrical_output_per_unit_LFG",
  "applicability": "requires_methane_capture",
  "reduction_tco2e_yr": 1500.0,
  "synthetic": true,
  "assumption_id": "RED-001",
  "confidence": "illustrative",
  "blocked_when": ["net_flux_unavailable"]
}
```

**Actions are conditional on evidence the PoC does not have.** `applicability` and `blocked_when` encode
this. An action whose precondition is unmet must appear as **`blocked`**, never as available.

Ship **3–4 actions per category** (`energy_efficiency`, `methane_capture`, `waste_diversion`),
**all `synthetic: true`**. Acceptance test **AT-02** verifies none is silently treated as real.

### 3.3 Decision layer — `insufficient_evidence` is the expected output

```json
{
  "decision_id": "DEC-000001",
  "type": "measurement_reconciliation",
  "inputs": {"bottom_up": 1295.3, "satellite": null, "independent_sources": 1},
  "outcome": "insufficient_evidence",
  "reason": "1 of 5 evidence slots contributes; satellite flux CI [0,6910] spans zero and cannot discriminate between E1 central (1295) and high case (3114)",
  "action": "escalate_to_verification",
  "human_review": true
}
```

`outcome` ∈ `agreement` · `conflict` · `insufficient_evidence`. At current state it is
**`insufficient_evidence`**. Reaching `agreement` requires ≥ 2 independent sources — impossible today
(E2 missing, E4 unquantified, E5 absent). **`human_review` is `true` for every outcome**, always.

### 3.4 Residual

```
residual = impact − Σ(reduction of actions whose preconditions are MET)
```

Reported **three ways, never one**:

1. **Unreduced** — impact as-is.
2. **Partial** — only currently-applicable actions (the honest headline).
3. **Full-scenario** — all actions, flagged as conditional.

`residual_tco2e_yr` fed downstream is the **partial** figure, with the other two carried alongside.

---

## 4 · S6 — Restoration (a prototype, not an equation)

### 4.1 The conversion is a labelled scenario, never a law

```
residual_tco2e
      ↓
scenario_id  →  assumption_id  →  ASSUMPTION LEDGER ENTRY
      ↓
required_trees  (status: estimated)
      ↓
restoration_project
```

```json
{
  "assumption_id": "REST-001",
  "scenario_id": "UAE_native_afforestation_v1",
  "statement": "Illustrative afforestation scenario. NOT a certified carbon-removal calculation.",
  "residual_tco2e": 5500.0,
  "sequestration_tco2e_per_tree_yr": 0.44,
  "assumed_lifetime_yr": 20,
  "required_trees": 12500,
  "status": "estimated",
  "certified": false,
  "source": "ILLUSTRATIVE — no field measurement backs this per-tree figure"
}
```

`sequestration_tco2e_per_tree_yr` is **in the assumption, never hard-coded in the engine.** The engine
reads it from the ledger. Acceptance test **AT-03**: no numeric literal for this constant appears in
engine code.

**UI rule (item 8):** every tree-derived figure renders with
`Scenario estimate — not a certified carbon-removal calculation` **inline**, not only in a tooltip.

### 4.2 Tree registry

```
RestorationProject
├── project_id · company_id · ngo_id · location
├── scenario_id · assumption_id · required_trees
├── species[] · planting_date · sites[]
├── monitoring_dates[] · verification_evidence[]
└── status: planned → planted → monitoring → verified → reported
```

`planted_trees` is **registry-reported** (self-declared by the company) — tier `claimed`, never `verified`.
Satellite verification (§4.3) produces `observed_vegetation_change`, which is a **different claim**: it
establishes *vegetation changed*, **not** that N trees exist.

### 4.3 Sentinel-2 verification — control-based, and honest about resolution

```
  before (pre-planting)   NDVI₀
  after  (post-planting)  NDVI₁
  control (non-project)   NDVI₀ᶜ → NDVI₁ᶜ
```

`Δ = (NDVI₁ − NDVI₀) − (NDVI₁ᶜ − NDVI₀ᶜ)` — difference-in-differences, with a **p-value** and effect size.

Output — and the ceiling on what it may claim:

```json
{
  "verification_id": "VER-000001",
  "method": "difference_in_differences",
  "ndvi_before": 0.18, "ndvi_after": 0.39,
  "control_before": 0.20, "control_after": 0.21,
  "delta_ndvi": 0.18, "p_value": 0.008,
  "effect_detected": true,
  "claim": "vegetation_change_detected_relative_to_control",
  "NOT_claimed": ["tree_count_verified", "carbon_sequestered", "tonnes_removed"],
  "resolution_m": 10,
  "caveat": "10 m pixels cannot resolve individual trees; shrub/canopy cover is the observable, not tree count"
}
```

**Honest limits, mandatory in the record:**
- 10 m pixels **cannot count trees**. If `planted_trees` ≈ 8,420 over a known area, the *area* must be
  large enough that 10 m pixels are a meaningful sample — otherwise record `insufficient_resolution`.
- Vegetation change is **consistent with** afforestation. Drought, irrigation or land-use change produce
  the same signal. The control region reduces this but does not eliminate it.
- Cloud cover on both dates ⇒ `NOT_COMPUTABLE`, never interpolated.

---

## 5 · S7 — Environmental Asset Registry

### 5.1 Two orthogonal axes — never conflated

```
readiness : estimated ──────────────────► verified        (evidentiary quality)
lifecycle : draft → issued → transferred → retired        (registry bookkeeping)
```

`readiness = verified` requires `verification_id` with `effect_detected = true`. **`certified` does not
exist in this PoC** — the field is absent, not merely `false`, so no code path can set it.

### 5.2 Asset record

```json
{
  "asset_id": "ENV-000184",
  "project_id": "UAE-REST-001",
  "owner_id": "COMP-A",
  "trees_target": 10000,
  "trees_claimed": 8420,
  "trees_observed": null,
  "readiness": "estimated",
  "state": "draft",
  "tradable": false,
  "price": null,
  "certified": false,
  "assumption_id": "REST-001",
  "verification_id": null,
  "provenance": ["UAE-REST-001", "REST-001"]
}
```

`trees_observed` stays **`null`** — 10 m Sentinel-2 cannot resolve a tree. A registry that filled this
field would be fabricating. **This is a feature; AT-04 tests it.**

### 5.3 Marketplace (item 7)

Companies · projects · **surplus assets** · status · provenance. Surplus is
`max(0, trees_target − trees_claimed)` — an **illustrative** obligation-gap metric, not a deliverable
inventory. **Every price is `SIMULATED`; `price` is `null` everywhere** (P4). Acceptance test **AT-05**.

---

## 6 · S8 — NGO layer (no external APIs)

`NGO` · `project` · `funding_record` · `verification_record`. Funding amounts are **`SIMULATED`**.
No HTTP calls to any NGO endpoint. PoC data only.

---

## 7 · Acceptance tests

Each is executable and **fails the build**. No test asserts only "the code ran".

| # | Test | Passes iff |
|---|---|---|
| **AT-01** | 813 adapter is a stub | `NotImplementedError` on real input; no 813 data file exists |
| **AT-02** | No synthetic action leaks | every action with `synthetic: true` is labelled in output and UI |
| **AT-03** | No hard-coded sequestration rate | no numeric literal for per-tree sequestration in engine code |
| **AT-04** | `trees_observed` stays null | no code path sets it from a raster; it stays `null` without a `tree_count` source |
| **AT-05** | No real price | `price` is `null` in every asset; all monetary fields `SIMULATED` |
| **AT-06** | `certified` unreachable | `readiness ∈ {estimated, verified}` only; no `certified` state |
| **AT-07** | Full traceability | every asset → project → assumption_id → residual, resolvable |
| **AT-08** | P1 guard | output containing "confirmed" / "corroborated" fails the build |
| **AT-09** | P2 guard | any emission value emitted where `plume_detected ∧ ¬quantified` fails the build |
| **AT-10** | S4 gate | `decision.outcome == insufficient_evidence` at current state |
| **AT-11** | Cloud gap honest | insufficient observations ⇒ `NOT_COMPUTABLE`, never interpolated |
| **AT-12** | Provenance complete | every figure on screen carries `tier` + `status` + `source` |

---

## 8 · Demo flow — one screen, seven sections

```
1  MEASURE      Bottom-Up 1,295 ± 572 kg/h · AR6 306,358 tCO2e/yr · gross generation
2  VERIFY       Satellite: plume DETECTED · attributed (0.1° wind) · flux CI [0, 6,910]
3  RECONCILE    UNRESOLVED · 1 of 5 independent sources · confidence 23.21% LOW
4  REDUCE       energy + methane + waste actions · all SIMULATED · residual (partial)
5  RESTORE      scenario UAE_native_afforestation_v1 · 12,500 trees · REST-001 · estimated
6  VERIFY RS    Sentinel-2 DiD · ΔNDVI +0.18 · p = 0.008 · vegetation change detected
7  ASSET        ENV-000184 · estimated · draft · tradable FALSE · no price → marketplace listing
```

Scrolling must keep visible at all times: `confidence 23.21 %` · `reconciliation UNRESOLVED` ·
`SIMULATED` chips · `not certified` markers.

---

## 9 · Open questions for you before I code

1. **Which residual feeds restoration** — partial (applicable actions only) or full-scenario? *Default:
   partial, with all three reported.*
2. **Is the S5 stage numbering right** — you said `S5_PLAN.md`; the spec's stage table has S6=Reduce,
   S7=Restore, S8=Assets, S9=Screen. Should the plan renumber, or stay a cross-stage plan?
3. **Sentinel-2 access** — Planetary Computer STAC is free and needs no token, but this machine has
   had `ERR_TUNNEL_CONNECTION_FAILED` on outbound HTTP. If it still fails, verification ships
   **synthetic with `NOT_COMPUTABLE` for the real fetch** — never fabricated rasters.
4. **Company identity** — use the real Al Qusais operator, or an anonymised `COMP-A`? *Default:
   anonymised, to avoid implying a named company is non-compliant.*

---

## 10 · What this plan deliberately does not build

No Carbon Token · no blockchain · no legally-binding credit · no financial trading · no real prices ·
no external NGO API · no certified sequestration accounting · no claim that Bottom-Up is confirmed ·
no 813 data · no LSTM/Transformer · no digital twin · no ministries linkage · no homomorphic encryption.

Vision stays in Part B. The PoC proves one real core and demonstrates the chain honestly.
