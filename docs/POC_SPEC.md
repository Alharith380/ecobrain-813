# POC_SPEC.md — EcoBrain 813

> **Single source of truth.** If this file conflicts with anything else — including the vision document, Slack, or a previous conversation — **this file wins.**
>
> Scope decisions in this file are **frozen**. Do not re-open them.
> Deadline: **11 October 2026**.

**Execution model:** the implementing agent executes end-to-end. Day-counts below are *stages with exit gates*, not estimates of human labour.

**Document structure:** Part A = Core (build now) · Part B = Vision annex (design only, never built in PoC).

---

## 0 · Frozen decisions — do not re-litigate

| # | Decision | Value |
|---|---|---|
| D1 | Facility | **Al Qusais Landfill, Dubai** |
| D2 | PoC gas axis | **CH₄**, converted to CO₂e only in comparison/reporting |
| D3 | Facility count | **one**, plus its surrounding area |
| D4 | Core chain | `Measure → Verify → Reconcile → Reduce → Restore → Verify Restoration → Create Environmental Asset → Marketplace` |
| D5 | Scope type | **Hybrid** — Core built fully; advanced layers are Vision annex |
| D6 | E1 | **real** (UNFCCC PDD + validated by SGS) |
| D7 | E2, E3 | **synthetic, labelled `synthetic`** |
| D8 | E5 | **unavailable as a measurement** — confidence ceiling **75 %** stays active |
| D9 | Primary satellite for the facility | **NASA EMIT** |
| D10 | External validation scene | **Deir ez-Zor, Syria** (Tanager + 16 EMIT detections) |
| D11 | Negative control | **Al Dhafra Landfill** (zero plume detections) |
| D12 | Engine | Dynamic evidence weighting `w_i = 1/σ_i²` is the hero of the pitch |
| D13 | Jev | typed Decision Layer **after** Reconciliation; it **never** computes a scientific number |
| D14 | Repo | `Tnecniv-Teikram/813-hyperspectral-hackathon` is the mandated EO reference |
| D15 | Forbidden | see §11 — Blockchain, real trading, legal carbon credits, soil-carbon claims |
| D16 | Interface | built **last**; no website before the engines work |

**Explicitly forbidden this phase:** blockchain · government/NGO *agents* · credit registry · any claim that the satellite measures soil carbon.

---

## Part A — CORE (build this)

---

## 1 · Facility + scene  *(Q1 — closed)*

```yaml
name: Al Qusais Landfill, Dubai
osm_way: 542394305
bbox: [55.42462, 25.27194, 55.44539, 25.28628]     # minlon, minlat, maxlon, maxlat
approx_area: 3.32 km2        # OSM polygon
active_area: 53 ha           # source: GE press release (tier C)
total_area_claimed: ~3.5 km2 # source: GE press release (tier C)
operating_since: 1989        # source: PDD (tier B) — municipal data only from 1999
status: active               # ⚠ see §14 open item O-1
```

### 1.1 Source attribution — why this facility, proven in three independent lines

The claim *"the plumes come from this facility"* is supported by:

1. **Spatial** — all **5** EMIT plume polygons' bounding boxes intersect a **54 m × 362 m corridor** that lies **inside** the facility bbox.
   ⚠️ **Honest limitation:** this is an intersection of *bounding boxes*, not of polygons. The true polygon intersection was attempted via Overpass `out geom` and **failed with HTTP 504**; it was never completed. State this caveat wherever the attribution is shown.
2. **Wind** — NASA POWER wind direction agrees with each plume axis to **Δ = 3°, 15°, 26°, 0°, 15°** (wind is independent of EMIT).
   ⚠️ **Honest limitation:** plume bearings were approximated from **bbox centres**, not from the plume skeleton.
3. **Source stability** — wind directions on the five dates vary (**64° / 87° / 109° / 288° / 31°**) while the source stays fixed → stationary-source signature.

### 1.2 The five detections

| Plume id | Date | Inside target bbox |
|---|---|---|
| `000357` | 2023-06-08 | ✅ |
| `001976` | 2023-11-27 | ✅ |
| `003523` | 2024-04-19 | ✅ |
| `003589` | 2024-08-21 | ✅ |
| `003701` | 2024-10-22 | ✅ |

> ⚠️ A **6th** detection `003702` at `25.160 N, 55.426 E` is a **different source** (Warsan, Dubai). **Exclude from the Al Qusais series.** It may serve as a second panel — but is out of scope.

### 1.3 Negative control

```yaml
control: Al Dhafra Landfill
bbox: [54.30, 23.90, 54.55, 24.20]
plume_detections: 0                    # verified via CMR bbox query
enhance_granules_over_it: 58           # observations DO exist
first_granule_cloud: 83%               # ⚠ clear-sky subset NOT yet filtered
```
⚠️ **Open item O-2:** the negative control is only valid if we select **clear-sky** observation dates. Filter on cloud cover first.

---

## 2 · Evidence model  *(Q2 — closed)*

| ID | Meaning | `status` | `rung` | Basis |
|---|---|---|---|---|
| **E1** | Bottom-up waste model (ACM0001 / IPCC FOD) | `verified` *(model validated historically by SGS to 2019)* | `estimated` | UNFCCC PDD + SGS validation report |
| **E2** | Operational / energy inputs | **`synthetic`** | `estimated` | **No real facility data available** — CDM crediting period ended 18/11/2019; nothing verified for 2023–2024 |
| **E3** | Activity-based model | **`synthetic`** | `estimated` | same |
| **E4** | Satellite + atmospheric retrieval | `reported` | `estimated` | EMIT + POWER + Open-Meteo. **TWO contexts, one engine** (§3.1.1): CTX-V = capability, CTX-F = Al Qusais = **NON-DETECT**. `null` at the facility does **not** demote the slot or license a substitute |
| **E5** | Independent reference measurement | **`missing`** | — | **Unavailable at this facility.** CDM baseline is model-based, not measured. Used only as a labelled **External Benchmark** |

**Every evidence row MUST carry:** `status`, `rung`, `tier`, `source`, `verify`, `caveat`. A row missing any of these is rejected at ingest.

```sql
status ∈ {verified, reported, synthetic, missing}                       -- mandatory
rung   ∈ {observed, estimated, verified}                                -- PoC set
rung   ∌ {certified, tradable}                                          -- enforced by CHECK
```

### 2.1 Known discrepancy — show it, do not hide it

```text
PDD         : 10,261 t/day          ⚠ source text reads "10261 1 tonnes" — possibly a footnote artifact
GE (2013)   : ~5,000 t/day
```
Display both with their sources. **Do not silently pick one.**

---

## 3 · Science layer 1 — E4 retrieval chain

```text
EMIT CH4ENH  (enhancement, ppm·m)  ─┐
EMIT CH4SENS (column sensitivity)  ─┼─►  σ_E4 from product, NOT hand-waved
EMIT CH4UNCERT (per-pixel σ)       ─┘
            │
            + wind  (NASA POWER WS50M/WD50M, free)
            + PBL   (Open-Meteo boundary_layer_height, free, hourly, historical)
            │
            ▼
   Satellite-derived CH₄ emission estimate  [kg/h ± σ]     <-- exact display name
```

**Display name is mandatory:** `Satellite-derived CH₄ emission estimate` — never "the satellite measures X kg/h".

### 3.1 Required EMIT assets (per date)

```text
EMIT_L2B_CH4ENH_002_<ts>_<id>  +  CH4SENS  +  CH4UNCERT     (GeoTIFF, one scene)
EMIT_L2B_CH4PLM_002_<ts>_<plume>  .tif (30,310 B)  +  .json (13,929 B)   (plume complex)
```
Parent ENH scene for the 2024-10-22 plume: `EMIT_L2B_CH4ENH_002_20241022T074913_2429605_016`.

> ⚠️ **Access:** `HEAD` returns `200` but **`GET` redirects to Earthdata Login.** A **free** Earthdata account is required. Register it in **S1**.

### 3.1.1 · E4 Detection Engine — **ONE engine, TWO evaluation contexts**  ⭐ core

The satellite component is a **mandatory Core component**. It is not demoted to a
"non-detect module" when it returns null at the facility. The null is a *result of the
engine*; the engine's capability is established **separately**, in a context where a plume
is known to exist.

```text
ONE ENGINE (site-independent, no facility parameter anywhere in it)

  run(context) where context ∈ {CTX-V, CTX-F} and context supplies ONLY:
      • which granules / window to read
      • which coordinates to geolocate against
      • which official reference to score against, if any
  the engine NEVER receives a site name, a facility flag, or a hint about the expected
  outcome. It cannot branch on the answer.

  CH4ENH + CH4SENS + CH4UNCERT
        ↓  SNR = CH4ENH / CH4UNCERT            (σ from the product, never hand-waved)
        ↓  threshold                            (from the frozen config, see below)
        ↓  8-connectivity labelling
        ↓  filters: min px · min area · elongation · wind-axis alignment
        ↓  segment → geolocate (lon/lat) → attribute (bearing + distance to candidate source)
        ↓  flux: ATBD §4.2.5   Q = w·IME/f,  IME = Σ k·l_i,  f = farthest-apart distance
        ↓  emit components with full provenance
```

#### The two contexts

| | **CTX-V — Validation** | **CTX-F — Facility** |
|---|---|---|
| site | a granule where EMIT's own detector confirmed a plume | Al Qusais Landfill (OSM 542394305) |
| question | *can the engine extract methane evidence at all?* | *what did the engine find at the actual UAE case?* |
| reference | official `CH4PLM` mask/GeoJSON, or Tanager | **none** — by construction |
| metrics | POD · FAR · IoU · centroid error · Δemission-rate | detect \| **NON-DETECT** |
| current status | extraction runnable **now**; scoring **blocked** on the token | **NON-DETECT** (S2, §14.2) |

#### Threshold freeze — mechanically enforced, not promised

```text
config_hash = sha256( canonical_json(criteria_set) )
criteria_set = { snr threshold · connectivity · min px · min area · elongation ·
                 wind-axis tolerance · flux method version }

RULES
  1. CTX-V may REPORT both pre-registered criteria sets. It may not invent one.
     Pre-registered and already on disk: data/e4/e4_prescreen.json
       · primary      3σ, 8-conn, ≥5 px, ≥0.15 ha, elongation ≥1.5, axis ≤35°
       · sensitivity  5σ, same otherwise
     EMIT's own published criteria (500 ppm·m · 1 km radius · 200 m max connected
     distance, ATBD §4.2.5) are evaluated as a THIRD named set for comparison.
  2. Selection between the named sets may use CTX-V ONLY, and must be declared and
     frozen in writing BEFORE CTX-F is re-run. Selecting a detector using a known-plume
     granule and then transferring it is legitimate model selection.
     Selecting or adjusting one to make Al Qusais fire is FORBIDDEN.
  3. Both runs must record the SAME config_hash. A mismatch is a gate failure.
  4. The engine refuses to execute CTX-F with a config_hash absent from the CTX-V
     ledger. This is a code-level refusal, not a review convention.
```

#### Metrics — and the conditions under which each is *valid*

Reporting a metric is not the same as it being meaningful. Each carries a validity gate.

| metric | definition | valid only if |
|---|---|---|
| **POD** | confirmed reference plumes we detected ÷ all confirmed reference plumes | a complete reference exists **and** every reference plume lies inside both the scene and our window. A reference that only lists plumes EMIT found cannot yield a meaningful *miss* rate for our own detector — it biases POD upward. |
| **FAR** | our components with zero reference overlap ÷ our components | the reference is **complete over the window**. Against an incomplete reference this is a *disagreement rate*, not a false-alarm rate, and must be labelled as such. |
| **IoU** | \|A∩B\| ÷ \|A∪B\| | both masks are resampled to a **declared common grid** and the cell size is reported. EMIT grain is **54.57 × 60.26 m**; Tanager is **30 m**. Report IoU at two grid resolutions (native-fine and native-coarse) to bracket it. Never compare rasters at different supports and call the result IoU. |
| **centroid error** | great-circle distance between centroids, metres | always valid, **but** must be reported with the resolution floor: below ~½ pixel (≈27 m) it is not resolvable. A "0 m centroid error" against a 30 m reference grid is a grid artefact, not accuracy. |
| **Δemission-rate** | our Q vs the reference Q | the reference carries an **independent** flux retrieval. ⚠️ `CH4PLM` carries **no** flux. If both numbers come from our own ATBD §4.2.5 chain, the comparison is circular and **must not be reported as validation.** Requires Tanager or a published rate. |

#### What each context is forbidden to conclude

```text
CTX-V must NOT  →  claim the engine is validated at Al Qusais (different site, different plume)
CTX-V must NOT  →  transfer a site-specific rate to Al Qusais
CTX-F must NOT  →  convert NON-DETECT into zero emissions, or into "no plume exists"
CTX-F must NOT  →  re-tune any threshold, or re-select a criteria set
CTX-F must NOT  →  be run before CTX-V has fixed config_hash (ordering constraint)
neither may     →  be replaced, supplemented by, or argued from Bottom-Up E1
```

#### Why both contexts are required

Neither one alone is sufficient, and the failure mode is different in each:

```text
CTX-V alone  →  proves a detector works somewhere, says nothing about the UAE case.
CTX-F alone  →  a null that cannot be distinguished from a broken pipeline.
BOTH         →  a calibrated non-detection: "the engine demonstrably recovers known
                plumes, and it found none here under the same frozen configuration."
```

A null from CTX-F is only interpretable **because** CTX-V ran. That is the entire argument
for this section.

### 3.2 Verified meteorological inputs

```text
NASA POWER   : WS50M, WD50M           free, no key
Open-Meteo   : boundary_layer_height   free, no key
               2024-10-22 @ source (UTC): 07:00→870 m · 08:00→1070 m · 11:00→655 m · 12:00→550 m
```
⚠️ **Open item O-3:** Open-Meteo wind **units are unverified** (values 14.5–21.3 look like km/h but this was assumed, not tested). **Fix with `&wind_speed_unit=ms`.** The POWER/Open-Meteo wind disagreement feeds into `σ_ŷ`.

---

## 4 · Science layer 2 — E1 bottom-up chain

**Inputs — all citable from the PDD:**

```text
waste tonnage : 787,739 (1999) → 4,068,058 (2008) → 1,557,955 (2011–13)
composition   : wood 3.7 · pulp/paper 19.4 · food 28.2 · textile 6.2 · garden 0
                glass/plastic/metal/inert 42.5
F = 0.5   MCF = 0.8 (site classed "unmanaged", depth > 5 m)   DOCf = 0.5
k_j        : paper-textiles 0.045 · wood 0.025 · garden 0.065 · food 0.085
infrastructure : > 20 km piping · 22 m wells · flare 6,000 Nm³/h · 1 MW Jenbacher
                 commissioned Jan 2013
```

**Output:** CH₄ for 2023 and 2024, **explicitly flagged as extrapolation** (CDM verified data ends 18/11/2019).

---

## 5 · Science layer 3 — Reconciliation & Confidence  ⭐ hero

```text
ŷ      = Σ wᵢ·yᵢ / Σ wᵢ            wᵢ = 1/σᵢ²
σ_ŷ    = ( Σ wᵢ )^(-1/2)           × correlation term for E2/E3
χ²/dof reported for every run

confidence = 100 × ∛( C_agreement × C_completeness × C_independence )
caps:  75 %   without E5            (stays active — E5 is unavailable)
       60 %   when only two evidences contribute
R₄     = product of five sub-scores (reliability, uncertainty, completeness, independence, +1)
```

**Non-negotiable:** E2 and E3 are correlated by construction. Their correlation **must** appear in `σ_ŷ`. Treating them as independent is a bug, not a simplification.

**Acceptance criteria (proposed for this PoC, not cited standards):** `POD ≥ 0.8`, `R² ≥ 0.8`.

---

## 6 · Science layer 4 — Jev Decision Layer

Typed outputs only. **Jev reads; Jev never writes a scientific number.**

```text
Classification | Risk | Routing | Anomaly | Human-review   →   Decision Gate
```
If an LLM is used anywhere: it **classifies, routes, summarises** structured outputs. It never performs arithmetic on evidence.

---

## 7 · Experiments A–D  *(Q3 — closed, wording approved)*

| ID | Name | Location | Proves |
|---|---|---|---|
| **A** | Retrieval Validation | Deir ez-Zor, Syria | The algorithm can recover a **real** plume |
| **B** | **Reconciliation (primary)** | Al Qusais | The workflow merges E1–E5 into an estimate + uncertainty + confidence |
| **C** | Temporal Consistency | Al Qusais, 5 dates | The same source gives comparable results across dates, not a single snapshot |
| **D** | **Non-detection Control** | Al Dhafra | The system does **not** fire an alert merely because it exists |

### Approved phrasing (verbatim — do not paraphrase)

```text
B demonstrates the reconciliation workflow on a real UAE satellite observation
with explicitly labeled operational inputs.
```

### Story ladder (use on the slide, in this order)

```text
A: هل نستطيع رؤية الميثان؟
        ↓
B: هل نستطيع تحويل الرصد إلى قرار انبعاث موثوق؟
        ↓
C: هل النتيجة تتكرر عبر الزمن؟
        ↓
D: هل نتجنّب الإنذارات غير المدعومة؟

Detect → Reconcile → Verify over time → Control false alarms
```

### Experiment A — ground truth available (tier A)

Source: `ql_ch4_json.geojson` inside the Tanager scene assets.

```text
scene : 20241004_081921_28_4001   (Deir ez-Zor, 2024-10-04T08:19:21Z)
records: 12   good: 6   sum: 11,750 kg/h   range: 150 – 3,189 kg/h
fields : emission · emission_uncertainty · fetch (m) · ime ·
         wind_speed_avg/std · wind_direction_avg/std ·
         wind_source=ecmwf_ifs · plume_quality · plume_provider=carbon_mapper
```
EMIT supplies **16** plume detections inside the same footprint → comparison set.

> ⚠️ **Design decision that must be documented in the results:** the reference geometry is a **Point + `fetch` + wind direction — not a polygon.** Therefore `IoU` requires a **constructed reference footprint**. Either (a) construct a buffer along `fetch`/`wind_direction_avg`, or (b) examine `ortho_ql_ch4.tif` first — it may already be a signal raster from which a polygon can be extracted. **Open item O-4: inspect `ortho_ql_ch4.tif` before finalising IoU.**

> ⚠️ **Now binding via §3.1.1 (SV-D6, SV-D11):** this experiment is the **CTX-V** context. Because the
> reference has *no polygon*, an IoU against Tanager carries a **construction choice** on top of the
> grid-resolution choice. Both must be declared and varied, and the resulting **IoU range** reported
> rather than a single number. A single IoU against a constructed footprint is not a measurement.

> ⚠️ **Mandatory warning for the deck:** the starter notebook's default scene `item_links[3]` = `20250219_053251_31_4001` (Kusmunda, India) has **0 reference records**. 3 of 8 scenes have 0/404 records. **The spec pins Deir ez-Zor (`item_links[0]`) explicitly.**

### Experiment B — the hero

Inputs: E1 (real) + E4 (real) + E2/E3 (synthetic, labelled).
Metric set: `ŷ`, `σ_ŷ`, `χ²/dof`, confidence vs `R_i` sweep, ranking stability across 5 observations.

### Experiment C

Between-observation variance **vs σ**, and estimate stability across the 5 dates.

### Experiment D

False-alarm rate at Al Dhafra. **Confidence must drop — the system must not fabricate a value.**

---

## 8 · Hybrid extensions — built as ONE derived chain, not seven features

> **Design rule: items 9–15 are derived rows of a single pipeline with one schema and one screen. Treating any of them as a separate product costs a day each.**

```text
 E1 ─┐
 E4 ─┴─► Reconcile ─► ŷ ± σ + Confidence              [01]
                          │
             Reduction: action table + Σ reduction      [02]
                          │
             remaining = ŷ − Σ reduction   →  tCO₂e
                          │
      ⚠ ILLUSTRATIVE LINK: tCO₂e ──► required_trees   [03]
                          │
             Afforestation/Restoration plan             [04]
             (sites · species · counts)   [SIMULATED]
                          │
             Tree Registry                              [05]
                          │
             Satellite restoration verification         [06]  ← only real data here
             (Sentinel-2 NDVI · project vs control)
                          │
             actual_trees → surplus = actual − required [07]
                          │
             Environmental Asset (rung / state / tradable)
                          │
             Marketplace prototype                      [08]
                          │
             NGO / Charity directory        (lookup table, not a stage)
```

### 8.1 Guardrail α — the `tCO₂e → trees` link is a *stated assumption*, not a calculation

The vision document forbids *"1 million trees = 1 tonne of carbon" without methodology*. This link is exactly that assumption, so:

```yaml
required_trees: f(remaining_tCO2e, assumption_id)      # a scenario function, not accounting
assumption_id : displayed on screen, user-editable
label         : "ILLUSTRATIVE ASSUMPTION — not a carbon accounting methodology"
rung          : estimated
```

### 8.2 Guardrail β — the marketplace demonstrates a state machine, not issuance

```sql
asset(
  id, project_id,
  rung CHECK (rung IN ('estimated','verified')),   -- certified / tradable impossible by CHECK
  methodology_id      NULL,                        -- NULL ⇒ cannot become certified
  certification_body  NULL,                        -- NULL ⇒ cannot become certified
  qty,
  state CHECK (state IN ('draft','issued','transferred','retired')),
  owner, issued_at, retired_at
)
-- derived, never stored as an assertion:
tradable = (rung = 'certified' AND state = 'issued')   -- evaluates FALSE in PoC
```

Target example (as approved):

```text
Company A
Emissions:            1,000 tCO₂e
Required restoration: 10,000 trees     ← under stated illustrative assumption
Actual restoration:   20,000 trees     ← SIMULATED
Surplus:              10,000 trees
Environmental Asset:  REST-00001
Status (rung):        estimated
State:                issued
Tradable:             prototype only
```
**Never** `Certified Credits`, **never** `Carbon Credits` (legal).

### 8.3 Guardrail γ — satellite restoration verification proves *change*, not *carbon*

```text
Repo provides : NDVI/NDWI/NDCI (nb00 C60, nb05 C23)
                Sentinel-2 via Planetary Computer (nb00 C11/C13)
                quality masks (nb05 C15) · "don't read all 426 bands" trick (nb00 M53)
Repo does NOT : time series · before/after · control site · significance · per-pixel QA masking
```
- **Sensor: Sentinel-2** (10 m, 5-day, free) — **not Tanager**, which has too few scenes to monitor anything.
- Required pattern: **before / after / control** — this is *Experiment D's structure reused*.
- Allowed claim: `vegetation change detected in project polygon vs control polygon, cloud-masked, statistically significant`.
- **Forbidden claims:** tree counts (10 m pixel ≈ 100 m² — trees are not resolvable) · carbon sequestration · additionality · survival rate.

### 8.4 NGO / Charity layer

A **registry**, not an integration: `organization(id, name, type, country, verified)` + projects + funding + verification status. All records `SIMULATED` unless a real source is cited. **No API integration with any organisation.**

---

## 9 · Architecture (agent-executable)

```text
[Ingestion]    static files + 6 endpoints, batch, read-only
      │        mandatory: status · rung · tier · source · verify · caveat
      ▼
[Evidence Store]  versioned files (JSON / GeoParquet) + optional SQLite
      ▼
[E4 DETECTION ENGINE]   ONE engine · numpy only · site-independent · CORE COMPONENT
   CH4ENH / CH4SENS / CH4UNCERT → SNR → threshold → 8-connectivity → filter
   → segment → geolocate → attribute → flux
   ★ runs even if every other stage fails; no stage may substitute for it
      │
      ├─ CTX-V   VALIDATION context  (confirmed-plume granule)
      │            → POD · FAR · IoU · centroid error · Δemission-rate
      │            proves the engine extracts methane evidence at all
      │
      └─ CTX-F   FACILITY context   (Al Qusais Landfill)
                   → detect  |  NON-DETECT
                   says what the engine found at the actual UAE case
      ▼
[Science]       E1 · E2 · E3 · Attribution        ← numpy only
      ▼
[Reconciliation] w_i · ŷ · σ_ŷ(+correlation) · χ²/dof
      ▼
[Confidence]    ∛(3) + caps 75 % / 60 %
      ▼
[Jev Decision]  Classification / Risk / Routing / Anomaly / Human-review → Gate
      ▼
[Derived chain] Reduction → Restoration → Registry → Verification → Asset → Market → NGO
      ▼
[Presentation]  single screen (notebook + leafmap, or static HTML)
```

**Three inviolable principles**
1. **Jev reads, never writes** a scientific number.
2. **The EO engine is independent and first-class** — it must still run if every other
   stage fails, and **no other stage may substitute for it.** A null E4 is a *result
   produced by the engine*, never grounds for demoting the engine, and never grounds for
   promoting Bottom-Up into E4's slot. E1 may corroborate E4; E1 may never replace it.
3. **Dependencies flow one way** — no stage reads from a stage below it.

### 9.1 Toolchain constraint — `requirements.txt` (19 packages, EO-only)

```text
certifi geopandas h5py ipywidgets jupyter leafmap localtileserver matplotlib
numpy planetary-computer pystac pystac-client rasterio requests>=2.32.4
rioxarray shapely stackstac urllib3 xarray
```
**Absent:** `pandas · scipy · statsmodels` (no stats stack) · `Flask/FastAPI/React` (no web) · `sqlalchemy/duckdb` (no DB) · any LLM library.

→ All statistics are implemented with **numpy**. Presentation is **notebook + leafmap** or static HTML. **Any package added outside this list must be declared as a deviation in the spec.**

### 9.2 Storage schema

```sql
-- ═══ Core ═══
facility(id, name, bbox, geom, source, status)
observation(id, facility_id, sensor, scene_id, t_utc, cloud_pct, quality, url, sha512)

evidence(id, run_id, code, kind,
         y_hat, sigma, unit,
         status CHECK(status IN ('verified','reported','synthetic','missing')),
         rung   CHECK(rung   IN ('observed','estimated','verified')),
         tier, source_url, verify_cmd, caveat,
         correlation_group,                       -- E2/E3 share one group
         completeness, independence, reliability, R)

reconciliation_run(id, facility_id, t_utc, config_hash, code_version,
                   y_hat, sigma_yhat, confidence, capped_by,
                   weights_json, chi2_dof, breakdown_json)

decision(id, run_id, type, reason, action, requires_human, jev_version)
experiment(id, name, metric, value, threshold, pass, notes)
audit_log(id, t_utc, actor, action, input_hashes, output_hash)   -- append-only

-- ═══ Derived chain ═══
reduction_action(id, name, est_reduction, est_cost, benefit, payback, difficulty, confidence)
restoration_plan(id, run_id, remaining_tco2e, assumption_id, required_trees,
                 sites_json, species, status)
tree_registry(id, plan_id, site, geom, target, reported, actual, status, source)
vegetation_check(id, registry_id, sensor, t0, t1, control_id,
                 delta, p_value, cloud_masked, claim)   -- claim ∈ {detected, not_detected}
asset(id, project_id,
      rung CHECK(rung IN ('estimated','verified')),
      methodology_id NULL, certification_body NULL,
      qty, state CHECK(state IN ('draft','issued','transferred','retired')),
      owner, issued_at, retired_at)                      -- append-only
organization(id, name, type, country, verified)
market_listing(id, asset_id, price, price_basis, status)  -- price_basis = 'SIMULATED'
```

### 9.3 Interfaces (Python functions, not HTTP)

```python
ingest(path) -> Evidence                 # enforces status + rung + tier + source + verify + caveat
retrieve_ch4(obs, wind, pbl) -> Estimate # y_hat, sigma
reconcile(evs, corr_groups) -> Reconciled# y_hat, sigma, confidence, breakdown
decide(reconciled) -> Decision           # type, reason, action, human_review
plan_reduction(reconciled) -> ReductionPlan
plan_restoration(reduction, assumption) -> RestorationPlan
verify_restoration(registry, sat_series) -> VegetationCheck
issue_asset(plan, registry, check) -> Asset        # rung never 'certified'
render(all) -> Screen
```

### 9.4 External endpoints (all free; one free token)

| Endpoint | Purpose | Auth |
|---|---|---|
| `cmr.earthdata.nasa.gov` | EMIT granule search | none |
| `data.lpdaac.earthdatacloud.nasa.gov` | EMIT rasters | **free Earthdata Login** (GET only) |
| `power.larc.nasa.gov/api` | wind | none |
| `archive-api.open-meteo.com` | PBL | none |
| `www.planet.com/data/stac/...` | Tanager items | none |
| `storage.googleapis.com/open-cogs/...` | Tanager assets + Carbon Mapper GeoJSON | none |
| Overpass `maps.mail.ru/...` + `overpass.kumi.systems/...` | OSM facility geometry | none |
| `planetarycomputer.microsoft.com/api/stac/v1` | Sentinel-2 (restoration check) | none |

**Mirrors/flakiness:** `overpass-api.de` → 406 ✗ · use small bboxes, `way`/`node` not `nwr`, avoid `out geom` (504).
**DNS-blocked here:** `ghgcenter.org` ✗ · `data.enmap.org` ✗ · `www.ghg.copernicus.eu` ✗ · `cds.climate.copernicus.eu` **works**.

### 9.5 Mandatory attribution

```text
Tanager STAC Data, available at www.planet.com/data/stac © [YEAR] Planet Labs PBC. All Rights Reserved.
```
CC-BY 4.0. Carbon Mapper methodology: `doi:10.5194/amt-8-4383-2015`. Notebook author: Dr. Vincent Markiet (Space42).

---

## 10 · Repo reuse map  *(mandated reference)*

Repo: `https://github.com/Tnecniv-Teikram/813-hyperspectral-hackathon`
Contents: notebooks `00`–`06`, `requirements.txt`, `README.md`, `.gitignore`.
**The repo covers the EO half only.** It contains **no** code for E1, reconciliation, confidence, Jev, reduction, restoration, assets, marketplace, or NGOs — those are ours and are bound to `🔗 EXT` sources instead.

| Notebook | Cells | Reuse |
|---|---|---|
| `00_EO_data_quickstart` | 75 | **Sentinel-2 via Planetary Computer** (C11/C13) → used by §8.3 · NDVI/NDWI/NDCI (C60) · band-selection trick (M53) · AOI example `[54,24,55,25]` |
| `03_air_quality_ghg_plumes` | 31 | Pipeline A. Reuse verbatim `03,04,06,13,15,17,19,21,22,27,28,30`; `17` becomes `R_4`. Fix: see 10.1 |
| `05_ecosystem_health_blue_carbon` | 35 | NDVI/NDWI/NDCI/Mangrove_proxy (C23) · quality masks (C15) · UAE/Arabian-Gulf mangrove scenes |
| `01,02,04,06` | — | out of scope |

### 10.1 Three fixes applied when reusing `03`

```text
1. Cell 08 line 101/102 duplicate request      → delete one
2. item_links[3] = Kusmunda (0 reference recs)  → item_links[0] = Deir ez-Zor (12 recs)
3. Cell 26 hard-coded vmin/vmax                → statistical threshold (ĉ + k·σ_noise)
```

**What `03` does NOT do** (all of it is ours): plume thresholding/localisation · row/col → lat/lon (`geolocation_array.tif` is unused in the repo) · kg/h · σ · **validation against `ql_ch4_json.geojson`, which sits unused in the same `item["assets"]`** · facility overlay · time series.

---

## 11 · Forbidden — hard rules

```text
✗ Blockchain of any kind
✗ Real financial trading system
✗ Legal carbon credits / Certified Credits
✗ Claiming the satellite measures soil carbon
✗ NDVI → exact carbon sequestration
✗ Tree count from 10 m imagery
✗ Environmental Unit = security
✗ Any database row with rung ∈ {certified, tradable}
✗ Any screen showing a number without tier/source/verify/caveat
✗ Filling missing data silently          -- status 'missing' must be visible
✗ Government/NGO autonomous agents, credit registry   -- this phase
✗ Substituting Bottom-Up E1 for a null E4      -- a null is a RESULT, not a vacancy (§3.1.1)
✗ Re-tuning or re-selecting criteria per facility -- config_hash must match CTX-V (§3.1.1)
✗ Reporting a non-detect as zero emissions     -- see §12 item 7
✗ Scoring POD/FAR against a CH4PLM-only reference without calling it a
  disagreement rate                          -- the reference is incomplete (§3.1.1, SV-D4)
```

---

## 12 · What this PoC does NOT prove  *(approved list — show on the slide)*

1. **Absolute accuracy of kg/h** — no E5 measurement exists at this facility.
2. **POD detection limit** — no controlled release was performed.
3. **Soil carbon measurement** — never claimed, by anyone, at any point.
4. **Generalisability** — results apply to Al Qusais; they are not transferable to other sites.

Specific to the satellite track (CTX-V / CTX-F, §3.1.1):

5. **A validated engine is not a validated emission rate.** CTX-V can show the engine
   recovers known plumes. It cannot validate an absolute kg/h figure — that needs E5, which
   does not exist at this facility. §5's 75 % cap stands.
6. **POD is scoped to the references obtained.** It characterises the engine against the
   specific granules whose official plume references we hold. It is not a population POD,
   and the denominator must be printed alongside it — never quoted bare.
7. **An unquantified detection at Al Qusais is not a finding of zero emissions — nor a measurement.**
   *(Corrected at §14.5; this item previously described a "calibrated null" at Al Qusais, which was a
   defect artefact.)* One component **does** pass the frozen criteria inside the AOI. Its flux,
   `2,917.6 ± 2,037.1 kg/h`, has a 95 % interval of **[0, 6,910]** and is indistinguishable from zero.
   So the correct handling is **neither** "a calibrated null" **nor** "a satellite measurement": it is a
   **detection of uninformative magnitude**, carrying a one-sided upper bound. It must be reported as
   exactly that, and the engine must never promote it to a value.
8. **An incomplete reference cannot produce a false-alarm rate.** If `CH4PLM` is the
   reference, it lists only plumes EMIT's own detector found; our extra components are then
   a disagreement rate, not false alarms (§3.1.1).

Plus, specific to the extended chain:

9.  The `tCO₂e → trees` conversion is a **stated illustrative assumption**, not a methodology.
10. `Actual restoration` figures are **SIMULATED**; the Sentinel-2 check proves *vegetation change* at one site, not carbon.
11. `E2/E3` are **synthetic** — Experiment B proves a **workflow**, not a verified facility emission.

---

## 13 · Stages and exit gates

Stages replace day-counts: the executor runs them sequentially, and **a stage does not start until its exit gate passes.**

| Stage | Content | Exit gate |
|---|---|---|
| **S0** | Freeze this spec | ✅ done |
| **S1** | **Kill-gates R1 + R2** — free Earthdata account · download ENH/SENS/UNCERT for all 5 dates · confirm PBL+wind for all 5 · download one Tanager HDF5 · inspect `ortho_ql_ch4.tif` (O-4) | ✅ **GO** — see §14.1 (carries DEV-02, a substituted PBL value that provably cannot move any output) |
| **S2** | E4 chain → `E4_series` (5 dates, kg/h ± σ) | ⛔ **BLOCKED** — see §14.2, **§14.5**. 3 method defects found and fixed. **S2's null result was itself defective (S2-D4) and is withdrawn:** the AOI containment test anchored latitude on the bbox **south** edge, shifting every pixel 1,594 m south and reporting the one qualifying detection as 777 m outside. Corrected, that detection **is inside the AOI** and **passes the pre-registered filters**. E4 is therefore **not a non-detect** — it is a detection whose flux is not distinguishable from zero (§14.5) |
| **S2V** | **Satellite Engine Validation (CTX-V)** — run the *same* engine on a confirmed-plume granule; segment · geolocate · attribute; score vs official `CH4PLM`/Tanager; freeze `config_hash` | ⏳ **NOT STARTED** — see §14.4. Inserted as **S2V** (not renumbered) so the S0–S10 IDs and the §14.1–14.3 audit trail stay intact. **No new downloads needed for the extraction half:** granule `_016` (2024-10-22) — the spec's own named parent of a confirmed plume — has a complete ENH/SENS/UNCERT triplet on disk. The scoring half is blocked on the same Earthdata token as S2 |
| **S3** | E1 chain → `E1_series` (2023, 2024, extrapolation flagged) | ✅ **PASS** — see §14.3. E1 = **1,295.3 ± 571.7 kg CH₄/h** (gross generation, AR6 306,358 tCO₂e/yr) from real PDD inputs. Reconciliation engine built and 10/10 unit-tested; handles null E4 without manufacturing a number. **Nothing was substantively reconciled** — E1≡E3 is a tautology, E4 is null, E5 absent. Confidence **23.21 %** |
| **S4** | Reconciliation + Confidence + **Experiment B** | ✅ **`PASS` (deliverable), state preserved** — see §14.6. `ŷ` = **1,295.3 ± 571.7 kg CH₄/h**, σ **44 %**, covariance **rank 1 of 2 → 1 independent source**, `χ²/dof` **degenerate**, **confidence 23.21 %** (both caps active), R₄ = 0.02235. `reconciliation` = **unresolved**. E4 contributes **zero weight** but now supplies a **95 % upper bound of ≈ 6,910 kg/h** (§14.5). Experiment C and ranking stability are **NOT COMPUTABLE**, and that is recorded rather than faked. 8 refusals logged |
| **S5** | **Reduce** — Jev Decision Layer + residual + action catalogue | ✅ **`insufficient_evidence`, state preserved** — see §14.7. `net_status` = **BLOCKED** on capture-efficiency (M1–M4). 5 actions, **1 applicable** (`ACT-ENERGY-01`), 4 blocked. Partial residual **302,238 tCO₂e/yr** (computational basis). 6 refusals logged. Nothing was auto-executed |
| **S6** | **Restore** — restoration plan + tree registry + assumption ledger | ✅ **PASS, scenario-labelled** — see §14.7. **34,346** trees to deliver, **49,065** to plant (+14,720 mortality), sensitivity 34,821–77,102, 41.2 ha. `trees_observed` = **`null`** and permanently so. 8,100 claimed (RUNG-1) → gap **40,965**. Every human-chosen number lives in `assumption_ledger.json` and nowhere else |
| **S7** | Sentinel-2 verification + asset registry | ✅ **CLOSED, both verifications `NO_DETECTABLE_CHANGE`** — see §14.7 and `S7_RESULT.md`. VER-FACILITY DiD **−0.002656**, p = **8.31e-37**; VER-PROJECT DiD **+0.002877**, p = **3.63e-57**. Thresholds were pre-registered and **not adjusted**. 2 assets, both `estimated`/`draft`, `tradable` FALSE |
| **S8** | Asset registry + Marketplace prototype + NGO directory | ✅ **C# prototype** — see §14.7. Read-only API; **no POST/PUT/PATCH/DELETE route exists**. 2 listings, `tradable` FALSE, price `null`, `tradableAssetCount` = **0**, `isAFinancialMarket` = **false**. NGO: registry only, `externalApiCalls` = **0**. `certified` is **undefined**, not merely unset |
| **S9** | **Single screen** — the whole chain in 7 sections | ✅ **BUILT** — 5 views (`/chain`, `/marketplace`, `/ngo`, `/assets`, `/provenance`). Every figure carries tier / status / rung. Tree counts show `UNKNOWN`, never 0 |
| **S10** | Slides + final QC | see gate below |

**S10 final QC — mandatory checklist:**
```text
☐ every displayed number is either a PoC output or labelled `simulated`
☐ no rung > 'verified' anywhere
☐ E2/E3 visibly labelled synthetic on screen
☐ 4-point "does not prove" list present
☐ Tanager attribution string present
☐ caveats from §1.1 (bbox-not-polygon, bbox-centre bearings) present
☐ a queue with no UI element without tier/source/verify/caveat
```

---

## 14 · Open items to close during implementation

| ID | Item | Priority |
|---|---|---|
| **O-1** | Confirm Al Qusais is **still operating** in Oct 2026 — only a news snippet says Dubai closes all landfills by end-2027 and "five sites already shut"; we do not know if this is one | High |
| **O-2** | Filter Al Dhafra control observations to **clear sky** (first granule is 83 % cloud) | High |
| **O-3** | Verify **Open-Meteo wind units** — set `wind_speed_unit=ms` explicitly | **CLOSED in S1** — default is `km/h`; 14.5 → 4.04 reconciles exactly |
| **O-4** | Inspect **`ortho_ql_ch4.tif`** — may yield a plume polygon and settle the IoU design | **CLOSED in S1** — non-quantitative continuous raster, not a mask; IoU = pre-registered threshold + 25/50/80 band + 2 threshold-independent metrics |
| **O-5** | Complete the **true polygon intersection** for attribution (Overpass `out geom` returned 504) | Medium |
| **O-6** | Read **`CH4PLMMETA_*.json`** (13,929 B) — may carry plume quality flags and possibly a rate | **BLOCKED in S2** — the 5 `CH4PLM` granules exist (CMR, anonymous) but every retrieval dies at OAuth `/oauth/authorize`. Also: `CH4PLM` is **not** a binary mask, it is a plume-complex raster in ppm·m plus GeoJSON (ATBD §5) |
| **O-7** | Resolve the CDM table **42.0 concentration ratio** anomaly before reusing any CDM baseline figure | Medium |
| **O-8** | Confirm whether `10,261 t/day` in the PDD is real or a footnote-extraction artifact | Low |
| **O-9** | Team size for parallelisation (executor is the agent; affects calendar only) | Low |

**Known evidence weaknesses — carry these caveats, do not silently fix them:**
`1.` attribution uses **bounding-box** intersection, not polygon · `2.` plume bearings from **bbox centres** · `3.` EMIT plume *quality flags* unread · `4.` EMIT `GET` needs Earthdata Login (a `HEAD` test falsely suggested otherwise earlier).

---

## 14.1 · S1 verdict — **GO**

Written by the S1 kill-gate stage. Full evidence: `S1_DECISION.md`. All four gates pass **on
evidence**. No gate failed on data existence; every obstacle encountered was an access or licence
step.

| Gate | Condition (line 538) | Result | Evidence |
|------|----------------------|--------|----------|
| 1 | download ENH/SENS/UNCERT for all 5 dates | **PASS** | 21/21 TIFF on disk, 221,925,653 B; all opened with `rasterio`; all 7 scenes cover the Al Qusais bbox; `σ_E4` from `CH4UNCERT` per §3 |
| 2 | confirm PBL + wind for all 5 dates | **PASS** | wind 5/5 from POWER + Open-Meteo; PBL 4 measured + **1 substituted** (DEV-02) |
| 3 | download one Tanager HDF5; inspect `ortho_ql_ch4.tif` (O-4) | **PASS** | both scenes open with `h5py`; **O-4 closed**; `ortho_sr` and `ortho_ql_ch4` share one 30 m UTM37N lattice with integer offset `dx=+1, dy=−2` → IoU needs no reprojection |
| 4 | GO / REDEFINE | **GO** | this section |

**O-3 closed:** Open-Meteo's default wind unit **is** `km/h`; `&wind_speed_unit=ms` is now passed
explicitly and the 14.5 → 4.04 km/h → m/s conversion reconciles exactly.

**O-4 closed:** `ortho_ql_ch4.tif` is a **non-quantitative continuous uint8 signal surface**
(vendor wording, quoted in `S1_DECISION.md`), 15,702 non-zero px = 1.60 %. Polygonised area spans
**35×** across thresholds 25→120 (445.6 → 12.7 ha) and origin-recall falls 9/12 → 1/12. A single IoU
number would therefore be an artefact of an arbitrary cut. IoU is fixed as: **pre-registered
threshold + reported sensitivity band over 25 / 50 / 80 + two threshold-independent companion
metrics** (origin-to-component distance, origin containment).

**DEV-02 — the only substitution carried forward.** `boundary_layer_height` is NULL for **all** of
2024-04-19: a global, single-variable, temporal hole (≈ 2024-02-15 → 2024-06-30) spanning 4
continents and 8 test points, while every other variable on that date returns 0/24 NULL. Eleven
`models=` overrides, the historical-forecast API and the previous-runs API are all NULL; the archive
API exposes no pressure levels, so a profile-derived PBL is impossible from that source. Adopted
value **1058 ± 397 m** (median ± 1.4826·MAD of the four co-located Open-Meteo values 395 / 870 /
1245 / 1405 m), labelled `SUBSTITUTED` wherever it appears.

> **Why DEV-02 cannot move a number.** `CH4ENH` units are `ppm m` (CMR `UMM-Var`, DOI
> `10.5067/EMIT/EMITL2BCH4ENH.002`, PGE `emit-ghg v0.3.3`) — a **column integral**. The mandated
> output is `Satellite-derived CH₄ emission estimate [kg/h ± σ]`, whose mass flux is
> `Δ_CH₄ · ρ_air · A / (U · 3600)`. That consumes `Δ_CH₄`, `ρ_air`, `A`, `U` — **no PBL**. PBL
> enters only the optional surface-mixing-ratio diagnostic `X_surface = Δ_CH₄ / PBL`, which no stage
> or experiment in this spec consumes. All four load-bearing inputs are present **5/5**
> (`T2M`, `PS` → `ρ_air` = 1.127–1.159 kg·m⁻³, `WS50M`, `WD50M`), and POWER's time standard was
> re-proved by reproducing the accepted wind values exactly at `time-standard=LST`, hour = UTC+4.

**Effect on Experiments A–D: none.** No experiment, metric or threshold consumes PBL.

**Deviation declared.** `cdsapi 0.7.7` + `ecmwf-datastores-client 0.5.3` were installed (not in
`requirements.txt`) because the CDS server mandates them — `/api/v2/resources/…` returns **404**
*"update your cdsapi client to the latest version available"*. The retrieval itself never succeeded
(`403 required licences not accepted`), so no S2–S10 code imports either package. MERRA-2 was
pursued as an alternative and is dead: GES DISC's on-premises OPeNDAP returns **410 Service
Retired** host-wide, and its `/data/` tree, though the file exists, rejects both `Bearer` and
`Basic` and bounces an authenticated URS session to a *Contact Us* authorisation page.

**Not blocking, but the user can act on them:** accept the ERA5 licence at
`https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels?tab=download#manage-licences`
(one command then replaces DEV-02 with a cited value), and/or request GES DISC data authorisation
(would allow PBL to be cross-validated against a second reanalysis instead of substituted).

**S1 closed — i.e. S2 was unblocked *from S1's exit*, meaning only that the ENH/SENS/UNCERT assets
were in hand. S2 subsequently closed `BLOCKED`; see §14.2. This sentence is scoped to S1's gate
and must not be read as S2's status.**

---

## 14.2 · S2 verdict — **BLOCKED** (supersedes the `REDEFINE` recorded in `S2_RESULT.md`)

Full evidence: `S2_AUTH_DIAGNOSTIC.md` + `S2_FINAL_STATUS.md`. The exit gate at line 539 asked for
**5 estimates + σ**. E4 delivers **0 usable estimates for the facility**: a detection whose flux is not
distinguishable from zero. *(As written at S2 this read "a null result"; that was a defect — see §14.5.)*

**The method is no longer the blocker.** Three defects were found and fixed, none reverted:

| # | Defect | Effect | Guard |
|---|---|---|---|
| 1 | `ATTR_BBOX` north edge `55.28628` should be **`25.28628`** (§1 line 48) | `from_bounds` built a **55,464-row** window spanning 25.24 °N→55.32 °N — 6× the ground, out of the UAE | shape assertion + `Window` intersection clamp |
| 2 | `Σ(E_i·dx_perp)` multiplies the cross-section by pixel count when pixels stack along-wind | **2.49× over-count** (11,819 → 4,742 kg/h) | measured `L_perp = max(u)−min(u)+dx_perp`, cell `L_perp/n` |
| 3 | `perp = (cos wd, sin wd)` is **not perpendicular to a compass bearing**; `dot` with the along-wind vector is **+0.786**, not 0, and it sits **51.8°** off | `L_perp` 281.80 → **173.39 m**; F 4,742 → **2,918 kg/h** | `assert abs(dot(perp, along)) < 1e-12` |

Defect 3 was found in this stage and independently reproduced on a fresh code path (F = 2918.0 vs
2917.6). `dx_perp` was unaffected — it uses only `|cos|` and `|sin|` — which is why it hid.

**~~Why there is no estimate.~~ — RETRACTED AT §14.5.** This subsection asserted that 0 components pass
the pre-registered filters in the AOI and that the one qualifying 9 px component sits at lat 25.26495,
**777 m south** of the AOI's southern edge, 0/9 px inside. Both assertions were **artefacts of a
latitude-anchor defect (S2-D4)**, not properties of the data. See §14.5 for the correction, the
reproduction, and what replaces this claim. The `CH4PLM` adjudication blocker described below remains
untouched, and the three fixed defects remain fixed.

**Equation validated, not tuned.** EMIT ATBD §4.2.5 publishes `Q = w·IME/f`, `IME = Σ k·l_i`,
`k = g²·M_CH4·P/(RT)`. On identical pixels that yields **1,782.7 kg/h** against this PoC's
cross-section **2,918 kg/h** — ratio 1.64. Both are recorded (`Q_emit_kg_per_h`, `F_over_Q_emit`).
The gap is a modelling divergence, **not** an error bar, and the equation was **not** changed to force
agreement.

**The blocker is external and singular.** CMR discovery passes anonymously (HTTP 200, 5 granules:
`000357`/`001976`/`003523`/`003589`/`003701`); URS credential auth passes; the chain dies at
**stage 3, OAuth `/oauth/authorize`** for client `FtSFfbOeuxDcdf4px-elGw`, which re-serves the login
page (HTTP 200, `text/html`, 8,317 B) instead of a code. Binary download is never reached. Required
credential: an **EDL application token, `edl_ops` scope** — username/password alone is insufficient.
The previously-held token is well-formed and unexpired but returns `invalid_token`, i.e. a mistyped
signature segment. **No bypass was attempted.**

**Self-inflicted contamination found and contained.** `s2_fetch_plm.py` wrote *any* HTTP 200 body to
disk; the endpoint serves the login page with HTTP 200, so **10 login pages were saved into the
product tree as `EMIT_L2B_CH4PLM_*.tif` / `*.json`** — a later stage would have read a web page as a
plume mask. All 10 moved to `data/emit/_quarantine_html_not_data/`; the product dir now holds **0
files**; the fetcher now checks payload magic bytes against the extension and refuses mismatches.
All 21 `EMITL2BCH4ENH` TIFFs verified intact.

**What `CH4PLM` actually is (CMR + ATBD §5, no auth needed).** Title *"EMIT L2B Estimated Methane
Plume Complexes 60 m V002"*; delivered as a **1-band COG in ppm·m plus a GeoJSON** — **not a binary
mask**, so it must never be silently substituted for the local detection mask. It *can* adjudicate by
stating where EMIT's own detector placed plume complexes. Its published gate is **500 ppm·m**, which
on these rasters selects 988–3,309 px per scene at **median SNR 1.05–1.63** — broad structure, not
sources — so it cannot by itself settle a detection. The browse PNG in `lp-prod-public` is genuinely
unauthenticated but is a **64 × 34 un-georeferenced thumbnail** with 205 viridis colours and no
`iTXt`: evidence of nothing quantitative, and not used as data.

**Carbon Mapper — context only, never validation.** Correcting §7's conflation of 6 `good` with 6
`questionable`: the **`good`-only sum is 4,959 kg/h**, median 771, mean 826, range 366–1,374. The
withdrawn 2,918 kg/h sits above that whole range. These are Syrian facilities, different instrument,
different method; **no CDM tonnage was converted to methane**, and the scope mismatch (instantaneous
single-overpass retrieval vs multi-month validated rate, CDM series ending 18/11/2019) is reported,
not resolved.

**Also corrected:** `data/met/power_met_provenance.csv` column `rho_air_kg_per_m3` holds **0.00113**,
which is **g·cm⁻³, not kg·m⁻³**. `s2_e4_chain.py` recomputes ρ from `PS`/`T2M` and is unaffected
(1.1282 kg·m⁻³), but the column must not be read directly.

**To unblock:** one fresh EDL application token (`edl_ops`), pasted into context. Nothing else.

---

## 14.3 · S3 verdict — **PASS**

Artifacts: `s3_e1_chain.py`, `s3_reconcile.py`, `S3_RESULT.md`, `data/e1/*`, `data/recon/s3_reconciliation.json`.
Zero downloads; zero token dependency; no package added (Python stdlib only).

**Method.** IPCC 2006 Guidelines Vol.5 Ch.3 (Waste), First-Order Decay, as parameterised by the PDD:

```text
E_CH4 [t/yr] = SUM_j  W_j · k_j · F · DOCf · MCF
  K = Σ f_j k_j = 0.036415 t CH4/t waste      F·DOCf·MCF = 0.2000
  k = 0 on the 42.5 % inert fraction (no degradable organic carbon)
```

**E1 = 11,346.6 t CH₄/yr = 1,295.3 ± 571.7 kg CH₄/h** (44 % relative).
AR6 biogenic GWP 27.0 → **306,358 tCO₂e/yr** (839/day). AR5 28 → 317,704; AR4 25 → 283,665.

**Uncertainty.** Four quadrature terms; tonnage dominates at **84.3 %** of variance. Split deliberately into
(a) a **definitional conflict** — three documented current-period claims spanning **2.40×**
(1,557,955 / 1,825,000 / 3,745,265 t/yr → 1,295 / 1,517 / 3,114 kg/h) — folded into σ; and
(b) **temporal variability** (1999→2008 = 787,739 → 4,068,058 t/yr, a **5.16×** swing → 655–3,382 kg/h),
reported as a scenario band and **not** folded in, since a 1999 or 2008 tonnage is not a measurement of 2023/24.
Composition precision (M6) and k_j range (M7) have **no derivable σ** and are carried as gaps, **not as zero**.

**Recorded as technical decisions:**

- **S3-D1 — the PDD's parameterisation was reconstructed, not assumed.** §4 gives `k_j` per waste type
  alongside `F`, `DOCf`, `MCF`. The reconstruction is `E = Σ_j W_j k_j F DOCf MCF`, with `F=0.5` as IPCC's
  default organic-carbon fraction, `MCF=0.8` as IPCC 2006 Table 3.1's unmanaged-deep value, and `DOCf=0.5` as
  the FOD `e₀` term. Documented in `s3_e1_chain.py` and `data/e1/pdd_inputs.json` → `method`.
- **S3-D2 — E1 is published as GROSS GENERATION, not emissions to atmosphere.** The site is documented as
  *both* "unmanaged, depth > 5 m" (the only condition for which IPCC assigns MCF = 0.8) *and* equipped with
  >20 km of piping, a 6,000 Nm³/h flare and a 1 MW Jenbacher set commissioned January 2013. MCF is a
  generation-side factor; applying it to atmosphere at a site with collection hardware would be wrong.
  **The gross→net step is left uncomputed because capture efficiency (M1) is missing and cannot be invented.**
- **S3-D3 — the flare nameplate is provably not an operating rate.** At 6,000 Nm³/h the flare could destroy
  20,396 t CH₄/yr (raw-LFG) to 37,445 t/yr (pure-CH₄), against gross generation of 11,347 t/yr — **exceeding
  total generation under both gas assumptions, by 1.80× at the conservative end.** No destruction credit may
  be taken from a nameplate rating. This bound is diagnostic only and is excluded from E1/E3 and from
  reconciliation.
- **S3-D4 — 2023/2024 are flagged EXTRAPOLATION and are not modelled as growth.** The last documented tonnage
  is 2011–13; CDM verified data ends 18/11/2019. The last documented figure is held flat because fitting a
  trend to two endpoints 14 years apart would be fabrication.
- **S3-D5 — M8 registered as `could-void-the-result`.** Open item O-1 records only a news snippet that Dubai
  closes landfills by end-2027 and "five sites already shut". If Al Qusais stopped receiving waste before 2023,
  the 2023/2024 rows are **void, not merely extrapolated**. Highest-value open item this stage produced.
- **S3-D6 — the user's E1/E2/E3 labelling conflicts with §2 and was NOT silently merged.** The instruction
  labels E1 "reported", E2 "measured/derived", E3 "Bottom-Up"; §2 labels E1 the bottom-up waste model, E2
  operational inputs, E3 the activity-based model. §5's `wᵢ = 1/σᵢ²`, the caps and the E2/E3 correlation clause
  all bind to the **§2** numbering, so §2 remains canonical and every output carries a `role` column so S4 can
  drive the engine either way without ambiguity.
- **S3-D7 — χ²/dof = 0.0000 is recorded as DEGENERATE, not as a perfect fit.** With ρ(E1,E3)=1 the covariance
  matrix is rank-deficient (rank 1 of 2), so the residual is identically zero **by construction**. A value near
  zero here means the inputs are algebraically dependent, **not** that they corroborate each other. The engine
  labels this automatically whenever rank < n.
- **S3-D8 — the independence bug is demonstrated, not asserted.** σ_ŷ is computed as `aᵀ S a` over the full
  covariance matrix. Ignoring ρ returns 404.2 kg/h against the correct 571.7 kg/h — **only 70.7 % of the truth,
  an understatement of 1.414×**.
- **S3-D9 — `C_agreement` is floored at 0.25 because it is UNTESTABLE, and the result is shown to be robust
  to that choice.** With one independent source there is no pair of independent measurements to compare.
  Even assuming *perfect* agreement, raw confidence reaches only 36.8 %, still under the active 60 % cap — so
  the conclusion does not hinge on the constant I picked.
- **S3-D10 — E4 supplies no corroboration in either direction.** *(Reason corrected at §14.5: E4 is a
  detection, not a non-detection. The conclusion is unchanged and the reasoning is now stronger.)* As
  written at S3 this rested on the null — a non-detection is consistent with a true emission that was
  diluted, advected outside the AOI, sub-threshold, or below sensor resolution. Corrected, it rests on
  the detection instead: `F = 2,917.6 ± 2,037.1` has a 95 % interval of **[0, 6,910]** and is consistent
  with E1 at `z = +0.77`, so it is equally compatible with E1 being right **and** with E1 being wrong.
  Neither reading corroborates. The withdrawn 4,742 and 2,918 kg/h figures appear nowhere in S3 code or
  output.

**Reconciliation output.** `y_hat = 1,295.3 kg CH₄/h`, `σ_ŷ = 571.7 kg CH₄/h` (44 %), covariance rank **1 of 2
contributing rows → 1 independent observation**. Confidence **23.21 %** after both active caps
(75 % no-E5, 60 % only-two-evidences). `R₄ = 0.02235`.

**What was actually reconciled: nothing.** Exactly one pair (E1–E3) is mechanically reconcilable and it is a
**tautology** — `E3/E1 = 1.000000000000`, ρ = 1.0 by construction. The engine is proven to work; it has nothing
to work on. `PASS` means the deliverable was produced correctly, **not** that the estimate is good.

**Verification.** 10/10 engine unit tests pass on sentinel values (none is facility data), including three
direct tests that a null row cannot become a number and cannot become a zero. The engine `SystemExit`s rather
than emit output if any test fails. E1, σ_ŷ, confidence and R₄ were independently reproduced on a fresh code
path with no import of either script — agreement to every printed digit.

**Carried into S4:** E4 supplies no usable value (never zero); ρ(E1,E3)=1.0 in any merge; both caps active; gross generation only,
net blocked on M1–M4; M8 could void the output years; cross-source wind spread into σ_ŷ still outstanding.
> **Superseded in part by §14.5:** the premise "E4 = null" was wrong. E4 carries a real in-AOI detection
> whose flux is not distinguishable from zero. The slot still contributes no weight to `ŷ`, but the
> *reason* is no longer non-detection.

---

## 14.4 · Satellite track architecture — E4 is a **Core component**, evaluated in two contexts

**Directive.** The satellite component is mandatory Core and must not be downgraded to a
"non-detect" module. S2's facility result — **E4 supplies no usable emission value** — stands unchanged,
but that outcome is a *result of the engine*, not grounds for demoting it, and
never grounds for substituting Bottom-Up into E4's slot.
> **Corrected at §14.5.** This paragraph originally read "E4 = facility-attributed non-detect". That was
> false: S2's containment test carried a 1,594 m latitude-anchor defect, and the corrected result is a
> **detection of uninformative magnitude**, not a non-detection. The directive's substance — Core status,
> no demotion, no substitution — is unaffected and now rests on firmer ground.

**Recorded as technical decisions:**

- **SV-D1 — the architecture gains an explicit `[E4 DETECTION ENGINE]` node** (§9) carrying the
  stated Core invariant, so E4 is no longer one undifferentiated item inside a `[Science] E1 · E4`
  row. Principle 2 upgraded from "independent" to "**independent and first-class**", with the
  substitution prohibition written into the spec rather than left to good intentions.
- **SV-D2 — ONE engine, TWO contexts, formalised as `run(context)`.** `context` supplies only
  *which granules, which coordinates, which reference*. It never supplies a site name, a facility
  flag, or any hint of the expected outcome, so **the engine cannot branch on the answer.** This is
  the structural guarantee behind "do not change thresholds specifically for Al Qusais".
- **SV-D3 — threshold freeze is enforced in code, not by review.** `config_hash =
  sha256(canonical_json(criteria_set))` must be identical across CTX-V and CTX-F, and the engine
  **refuses to execute CTX-F with a `config_hash` absent from the CTX-V ledger.** Selection among
  the already-pre-registered sets (`data/e4/e4_prescreen.json`: 3σ primary / 5σ sensitivity, plus
  EMIT's published 500 ppm·m set) may use CTX-V only, and must be frozen in writing before CTX-F
  re-runs. The §9.2 `reconciliation_run.config_hash` column already anticipated this.
- **SV-D4 — each metric carries an explicit validity gate** (§3.1.1). Two gates are load-bearing:
  **(i)** POD against `CH4PLM` is **biased upward**, because that reference lists only plumes EMIT's
  own detector found, so our own misses are structurally absent from the denominator;
  **(ii)** our components with no `CH4PLM` overlap are a **disagreement rate, not a false-alarm
  rate**, for the same reason. Both must be labelled as such or not reported.
- **SV-D5 — `CH4PLM` carries no flux, so Δemission-rate cannot be validated against it.** If both
  rates come from our own ATBD §4.2.5 chain the comparison is circular and **must not be reported
  as validation.** Δrate therefore requires Tanager or a published rate.
- **SV-D6 — geometric validity is mandatory for IoU.** EMIT grain is **54.57 × 60.26 m**, Tanager is
  **30 m**. Masks are resampled to a **declared common grid**, IoU is reported at two resolutions
  (native-fine, native-coarse) to bracket it, and centroid error is reported in metres with the
  **~27 m (½ pixel) resolution floor** stated. A "0 m centroid error" against a 30 m reference grid
  is a grid artefact, not accuracy.
- **SV-D11 — the Tanager reference has no polygon, so IoU carries a construction uncertainty on top
  of the resolution uncertainty.** §7 already records that the reference geometry is
  **Point + `fetch` + wind direction**. Any IoU against it therefore requires a *constructed*
  footprint, and the construction method is an assumption that materially moves the number. IoU must
  be reported as a **range over declared construction choices × grid resolutions**, never as a single
  value. Preferred path remains **open item O-4**: inspect `ortho_ql_ch4.tif` first — it may be a
  signal raster from which a defensible polygon can be extracted, which would remove the
  construction assumption entirely.
- **SV-D7 — new stage `S2V`, inserted rather than renumbering.** Experiment A's POD/FAR/IoU/Δrate
  gate moves from S5 to S2V, because it is *engine validation*, not a late-stage extra. Using a
  new ID (`S2V`) rather than shifting S3–S10 preserves the S0–S10 identifiers and the §14.1–14.3
  audit trail.
- **SV-D8 — the CTX-V extraction half needs NO new download.** Granule
  `EMIT_L2B_CH4ENH_002_20241022T074913_2429605_016` — the parent scene §3.1 already names for the
  2024-10-22 plume — has a **complete ENH/SENS/UNCERT triplet already on disk**. Extraction,
  segmentation, geolocation and attribution are runnable **now, offline, with zero tokens**.
  Only the *scoring* half is blocked.
- **SV-D9 — the S2 quarantine was re-audited this stage and holds.** `data/emit/EMITL2BCH4PLM.002/`
  is **empty** (zero authentic `CH4PLM` files on disk); all 11 files under
  `_quarantine_html_not_data/` are **10 HTML login pages + 1 browse PNG**, confirmed by magic
  byte. Nothing in that directory is data and none may enter a metric. **Every official reference
  (CH4PLM *and* Tanager) sits behind the same Earthdata OAuth failure** — one `edl_ops` token
  unblocks both contexts.
- **SV-D10 — §12 gained four satellite-specific non-proofs** (items 5–8): a validated engine is not
  a validated emission rate; POD is scoped to the references obtained and must print its
  denominator; a calibrated non-detection is not a finding of zero emissions; an incomplete
  reference cannot yield a false-alarm rate.

**Status: `NOT STARTED`.** What is now true of the satellite track:

```text
CTX-V  extraction · segmentation · geolocation · attribution   RUNNABLE NOW (offline, granule _016)
CTX-V  scoring vs official CH4PLM / Tanager                   BLOCKED  (EDL edl_ops token)
CTX-V  metric harness + config_hash freeze                     BUILDABLE NOW (synthetic self-test first)
CTX-F  Al Qusais                                                DETECTION, UNINFORMATIVE (§14.5) — re-run required
```

**Ordering constraint, now binding:** CTX-F must not be re-run before CTX-V has fixed
`config_hash`. The existing S2 facility result was produced *before* this section existed, so it
carries **no** `config_hash`. The first act of S2V is to re-run CTX-F under the frozen ledger.
> **Revised at §14.5.** This originally required confirming "the Al Qusais non-detect is reproduced
> unchanged". There is no non-detect to reproduce, and there is no frozen threshold — the original run
> was simply wrong. The re-run must instead **reproduce the corrected detection** (1 filter-passing
> in-AOI component, 9 px, F = 2,917.6 ± 2,037.1 kg/h) and must carry a `config_hash`. What makes the
> facility result defensible is that the *corrected* run reproduces under a frozen, hashed criteria set —
> not that a defective one did.

**To unblock the scoring half:** one fresh EDL application token (`edl_ops`), pasted into context.
Nothing else.

---

## 14.5 — S2-D4: the S2 null result is **withdrawn** (defect found and corrected at S4)

**SV-D1 established that E4 is a first-class independent engine and that a null must stay a null. SV-D1
also assumed the S2 null was real. It was not. S4 found a fourth defect in the S2 chain, and it reverses
the verdict's central factual claim.**

### The defect

`s2_e4_chain.py:257` read:

```python
lat0 = ATTR_BBOX[1] + SEARCH_PAD     # ATTR_BBOX[1] is minlat = the SOUTH edge
```

`ATTR_BBOX = (55.42462, 25.27194, 55.44539, 25.28628)` is `(minlon, minlat, maxlon, maxlat)`. A search
window's north-west origin is the **north** edge plus the pad — `ATTR_BBOX[3] + SEARCH_PAD = 25.31628` —
not `ATTR_BBOX[1] + SEARCH_PAD = 25.30194`. The error is **0.01434° = 1,594 m south**. The longitude anchor
(`ATTR_BBOX[0] - SEARCH_PAD`) was correct, which is why S2's published longitude (55.43661) was right and
only the latitude was wrong — the exact signature of this defect.

The same wrong anchor was used by the containment analysis behind `S2_FINAL_STATUS.md` §3. **That analysis
was prose, not code**, which is precisely why a 1,594 m error survived into a frozen verdict: no test, no
recorded field, and no machine-readable record of where any component actually sat. `e4_series.csv` and
`e4_audit.json` recorded `accepted=True` with `F_kg_per_h=2917.59` and **no attribution field at all** —
so the one component that mattered was simultaneously "accepted" and, in the narrative, non-existent.

### The correction

Geolocating all **218** components from the authoritative window transform
(`data/e4/e4_attribution_reaudit.json`):

| | S2 published | corrected |
|---|---|---|
| filter-passing components inside the AOI | **0** | **1** |
| components inside the AOI | 21 | **40** |
| the 9 px component's latitude span | 25.26453 – 25.26561 | **25.27910 – 25.28018** |
| that component's containment | `False` ("777 m south") | **`True`** (796 m **north** of the AOI south edge) |

The published table was also **internally inconsistent before correction**: `S2_FINAL_STATUS.md` §3 reported
granule `_015` as "px ≥3σ in AOI = 2", while S2's own component table records a **9 px** component on that
same granule. A 9 px component cannot fit inside a 2 px count. The component table was right and the
containment test was wrong.

### What the detection is

On **2023-06-08**, granule `_015`, inside the AOI, passing every pre-registered filter:
9 px, 2.96 ha, all 9 px above EMIT's own 500 ppm·m, SNR_max 6.267, elongation 3.31, axis **7.9°** from
wind. Its centroid lies **137 m from the facility met point on a bearing of 64.0°, against a wind
blowing toward 64.1° — a 0.1° angle.** It sits essentially *on the wind vector from the facility*. The
finding therefore does not rest on the bbox rule: a stricter wind-projected attribution test reaches the
same verdict, and would have to, because a surface source is expected to peak at its own source cell.

### What it does **not** establish — and what replaces the null

`F = 2,917.6 ± 2,037.1 kg CH₄/h` (70 % relative). **The pixel-level detection is significant; the flux is
not.**

- **vs zero:** z = 1.43, 95 % interval **[0, 6,910] kg/h**. Not distinguishable from no emission.
- **vs E1/E3:** z = +0.77 — *consistent*. This is **not corroboration**. An observation whose interval spans
  zero *and* 1,295 *and* 3× that has no power to prefer among them.
- **what it does constrain:** a 95 % **upper bound of ~6,910 kg/h**. E1's central value (1,295) and even
  S3's high tonnage case (3,114) sit **inside** that bound, so E4 does not discriminate between them.
- **detection rate:** 1 of 5 overpasses; exact Clopper–Pearson 95 % interval on the true rate is
  **[0.51 %, 71.64 %]** — nearly the whole unit interval. That is a fact about our sampling, not a
  measured intermittency of the facility.

**S4-D5 — the replacement statement.** E4 is **not** a non-detect and **not** a corroboration. It is a
**detection of uninformative magnitude**: a real, in-AOI, wind-aligned methane enhancement whose integrated
flux cannot be distinguished from zero. The evidence slot therefore still contributes **zero weight** to
`ŷ` — but as a *reported constraint* (upper bound ≈ 6,910 kg/h), not as a *null*.

**Prohibitions observed.** The pre-registered set in `data/e4/e4_prescreen.json` was **not** touched; no
threshold, mask or filter was altered. The defect's bias ran **toward** the null, so correcting it moved
**away** from the null — the correction cannot be tuning toward a desired outcome. The non-detect was not
converted to a number, and a detection was not converted into corroboration. Both failure modes are now
separately tested.

**Fixed in code.** `s2_e4_chain.py:257` corrected; `stamp_attribution()` added so `inside_aoi`,
`overlaps_aoi`, `lat_*`, `lon_*` and `dist_to_aoi_m` are **recorded per component** — attribution can no
longer live only in prose. The patched module independently reproduces the re-audit (lat 25.27910 –
25.28018, `inside_aoi=True`), agreeing with `s4_aoi_reaudit.py` on a separate code path.

**Unaffected by this correction:** S2's three original defects and their fixes; the `CH4PLM`/Tanager
OAuth blocker; `Q_emit` = 1,782.7 kg/h and `F` = 2,918 kg/h on identical pixels (ratio 1.64, recorded not
tuned); the withdrawal of 4,742 kg/h; and every S3 result, since S3 never used an E4 value.

**Consequence for the S4 state.** The `satellite_attribution = null` declaration remains *operationally*
true — E4 contributes no weight and no number to the merge — but it is **factually wrong as a
non-detection claim**, and `ground_estimate = 1,295 ± 572 kg CH₄/h` is now bounded from above by
satellite at ≈ 6,910 kg/h rather than unopposed. Confidence remains low and `reconciliation` remains
**unresolved**: two sources that fail to contradict each other have not agreed.

---

## 14.6 — S4 verdict: `PASS` as a deliverable, state preserved, `reconciliation` **unresolved**

Run on the **S2-D4-corrected** state. `PASS` means the reconciliation record was produced correctly.
It does **not** mean the estimate is good — the same distinction drawn at §14.3.

### Inputs actually merged

| slot | contributes | value (kg CH₄/h) | σ | note |
|---|---|---|---|---|
| E1 | **yes** | 1,295.3 | 571.7 | bottom-up, gross **generation** (not net; net blocked on M1–M4) |
| E2 | no | — | — | no operational data exists for 2023–24 (M1–M4) |
| E3 | **yes** | 1,295.3 | 571.7 | ρ(E1,E3) = 1.0 — a tautology, not corroboration |
| E4 | no | — | — | detection of uninformative magnitude (§14.5); **zero weight**, carries a bound |
| E5 | no | — | — | independent reference measurement unavailable at this facility |

### Outputs

- `ŷ` = **1,295.3 kg CH₄/h** · `σ_ŷ` = **571.7 kg CH₄/h** (**44 %** relative)
- Covariance **rank 1 of 2 → 1 independent source** of 5 slots. Ignoring ρ would give σ_ŷ = 404.2 kg/h,
  i.e. **70.7 % of truth** — a 1.41× understatement. The correlation matrix is therefore not optional.
- `χ²/dof` = **0.0000**, flagged **DEGENERATE** (rank < n): the residual is zero *by construction*, not
  because the sources agree.
- **Confidence = 23.21 %**, after both active caps (75 % no-E5; 60 % only-two). Robust: even assuming
  *perfect* agreement, raw reaches only **36.8 %**, still under the 60 % cap.
- `R₄` = **0.02235**. Headroom ranking: **independence** (9.1 % of the shortfall) > **completeness**
  (6.9 %) > **uncertainty** (1.8 %) > **reliability** (0.6 %). The binding constraint is *how few
  independent sources exist*, not how precisely any one of them is measured.

### `reconciliation` = **unresolved**

E4 cannot confirm E1 (`z = +0.77`) and cannot be distinguished from zero itself (`z = 1.43`), so no pair
of independent observations can be compared. Two sources that **fail to contradict** each other have
**not agreed**. `ŷ` is reported; it is **not corroborated**.

### Recorded as NOT COMPUTABLE, not faked

- **Experiment C** (between-observation variance vs σ): a series of `[null ×4, value]` has **no defined
  mean or variance**. Variance of nulls is not zero — it does not exist. The only computable statement is
  the **detection rate, 1/5**, exact Clopper–Pearson 95 % interval **[0.51 %, 71.64 %]**.
- **Ranking stability across 5 observations**: no E4 observation yields a usable value, so there is no
  ranking to stabilise.

### Eight refusals logged in `data/recon/s4_reconciliation.json`

Manufacturing an E4 number · reporting the detection as 2,918 kg/h · reporting E1–E4 agreement as
corroboration · carrying S2's null forward · calling 4-of-5 nulls zero-variance · reading `χ²/dof = 0` as
agreement · letting E1 substitute for the E4 slot · computing Experiment C on 1 usable value.

### CTX-V (S2V) status — still blocked, honestly

Deir ez-Zor 2024-10-04: CMR discovery **PASSES** (EMIT `_027`/`_028` exist over the Tanager footprint;
114 CH4ENH and 18 CH4PLM plume complexes in the bbox across all dates). Download returns **HTTP 401 →
`/oauth/authorize?client_id=FtSFfbOeuxDcdf4px-elGw`** — the same EDL gate as S2. **No POD, FAR, IoU,
centroid-error or Δ-rate figure is reported**, because with no reference asset on disk every one of them
would be fabricated. *Self-correction logged:* an earlier `/profile` probe in this stage reported
`AUTHENTICATED`; that was a **false positive** (`Earthdata Login` present, no username echoed, no Logout
link). Also self-corrected: an initial CMR query used `short_name=EMIT_L2B_CH4ENH_002` and returned
0 hits **everywhere, including Al Qusais where data provably exists** — the correct short_name is
`EMITL2BCH4ENH`. The "0 hits at Deir ez-Zor" reading was a query bug, not a coverage finding.

---

## 14.7 — S5, S6, S7, S8, S9 verdicts, and the C# application layer

### 14.7.1 S5 Reduce — `insufficient_evidence`, state preserved

Five actions catalogued; **one applicable** (`ACT-ENERGY-01`), four blocked. Partial residual
**302,238 tCO₂e/yr**, used as the computational basis only. `net_status` = **BLOCKED** on the
capture-efficiency inputs M1–M4. Six refusals logged. Nothing auto-executed:
`human_review = true`, `auto_execution_permitted = false`, always.

The refusal that matters most is the one that stops a reduction number from being presented as a
net figure. Emissions here are **gross**; a net claim needs a capture efficiency this PoC has not
established, so `net` stays blocked rather than being computed from a plausible-looking constant.

### 14.7.2 S6 Restore — a scenario, explicitly not carbon accounting

**34,346** trees to deliver the partial residual; **49,065** to plant after a 70 % survival
assumption, i.e. a mortality allowance of **14,720**. Sensitivity range **34,821–77,102** trees.
Land **41.2 ha**.

Three details worth recording because they are easy to get wrong on a re-read:

- The three counts are **not** derivable from one another. Each is rounded up independently from the
  unrounded ratio, so `mortality_allowance ≠ trees_to_plant − trees_to_deliver` (14,720 vs 14,719).
- `required_trees` is flagged `is_carbon_accounting: false` and `is_adjustable_scenario_output: true`
  **in the artifact itself**. The tCO₂e → trees link is a stated assumption from
  `assumption_ledger.json` (REST-001), not a calculation.
- `trees_observed` is **`null`** in the plan, in every registry row, in both assets, and in the
  application. Sentinel-2 L2A resolves 10 m canopy, not stems; there is no counting method, so there
  is no number. AT-04 and the C# suite both enforce this.

Party-reported planting: **8,100** trees at **RUNG-1** — a claim, not a measurement — against a
requirement of 34,346. The **gap is 40,965 trees**. The claim is shown rather than hidden, because
hiding it would make the gap look smaller than it is.

### 14.7.3 S7 Sentinel-2 — closed, and the finding is a negative one

| | VER-FACILITY | VER-PROJECT |
|---|---|---|
| DiD | **−0.002656** | **+0.002877** |
| p-value | **8.31e-37** | **3.63e-57** |
| Cohen's d | −0.0985 | +0.1128 |
| pixels (treat / ctrl) | 29,598 / 35,177 | 40,328 / 39,994 |
| `effect_detected` | **false** | **false** |
| verdict | `NO_DETECTABLE_CHANGE` | `NO_DETECTABLE_CHANGE` |

**This is the correct result, not a failure.** The facility is bare sand. The governing trap was
**sample size, not threshold choice**: both p-values are astronomically small while both effect sizes
are operationally meaningless, because ~30,000–40,000 valid 10 m pixels resolve a drift of 0.0027
with total precision. A p-value-only rule would have announced vegetation change on a sand landfill.

The pre-registered rule requires **both** `p < α` **and** `|DiD| > 0.01`. Both thresholds were fixed
before any NDVI value existed and were **not adjusted** afterwards; the artifact carries both facts as
booleans (`thresholds_pre_registered`, `thresholds_unchanged_since_run1`) so the claim is checkable
rather than asserted.

Run 1 produced **zero** valid pixels — a code defect, the raster read window computed from the WGS84
bbox and applied against a projected transform. It was fixed **without touching a threshold**, which is
worth stating plainly: here the honest move and the convenient move happened to coincide only because
of the order in which the bug was found.

Two asset-registry axes are kept **orthogonal**: `readiness` (estimated → verified) and `lifecycle`
(draft → issued → transferred → retired). `certified` is **undefined rather than unset**, and
`readiness = verified` is unreachable in this PoC because it requires an independent check with a
positive result, and the honest result here is `NO_DETECTABLE_CHANGE`.

### 14.7.4 S8 / S9 — the C# application, and why it is a reader and not a second pipeline

`.NET 8` minimal API plus a React client. The division of labour is the point:

```text
Python S0–S7   owns every threshold, equation and assumption → writes data/*.json
C# Domain/     reads those artifacts through contracts/artifact_contracts.json
C# Application/ composes view models and re-implements 10 guardrails
C# Api/        14 read-only endpoints, guardrail + contract middleware
React          displays, and performs no arithmetic on any scientific value
```

Three design decisions that matter:

1. **`double?` / `int?` on every satellite, tree and price number.** A non-detect must never be
   silently rendered as `0`. That is why the tree columns show `UNKNOWN` rather than a figure.
2. **No write endpoint exists at all.** The marketplace cannot be traded if there is no verb with which
   to trade; `MapPost`/`MapPut`/`MapPatch`/`MapDelete` appear nowhere in the API, and a source scan
   test enforces it.
3. **Guardrails G01–G10 run before serialisation**, so a violation returns an attributed **500** naming
   the guardrail, rather than a degraded-but-plausible response.

The prohibitions are **enforced twice**, once in Python (AT-01…AT-12) and once in C# (20 tests), because
the C# layer is new code and a rule that is only checked where it was written down is not a rule.

Verified on the real artifacts, with no synthetic data:

```text
Python AT-01 … AT-12          12 / 12 PASS
C#    Guardrails.Tests        20 / 20 PASS
Endpoints smoke-tested        14 / 14 HTTP 200
Write verbs (POST/PUT/PATCH/DELETE)   405 Method Not Allowed
Bad artifact → 500 contract_violation, naming the leaf and the contract
readiness='certified' → 500 guardrail_violation G05NoCertifiedState
```

**Three real defects were found by writing those tests**, all now fixed:

| Defect | What it was | Why it mattered |
|---|---|---|
| `S2Screening` read `ndvi_clip_min`/`ndvi_clip_max` as scalars | The artifact stores one `ndvi_clip` **array**; both scalars defaulted to **0** | The pre-registered clip bounds displayed as `0.0 – 0.0`. A missing JSON key leaves a non-nullable `double` at zero, and zero looks like a measurement — **the exact failure mode this project exists to prevent, occurring inside the mechanism built to detect it** |
| `0.01` and `0.05` were literal in `ChainComposer` | `min_effect_ndvi` and `alpha` were defaulted rather than read | Two pre-registered thresholds sat in C# source. **A threshold that can be invented by omission is not pre-registered**; it is a default wearing a lab coat. Both are now `double?` |
| `VerifyStillNull` read `nullable_keys` as "currently null" | That list pins leaf *names* that were null at some earlier run | Fourteen **false** drift reports on first run — `p_value` legitimately holds `8.31e-37` now. The manifest now separates `null_leaves` from `nullable_keys` |

A fourth finding is worth recording because the guardrail caught my own mistake: `ChainComposer` was
passing `two_axes.banned_state` — the *name* of the prohibited state — into the readiness slot of G05,
and G05 correctly refused to serve. That is the guard working on first contact with real data.

Two corrections are also on the record, because a system that hides its own errors cannot be trusted
to report anyone else's:

- `CTRL-S1 after` is **0.072097**. An earlier figure of 0.075916 was wrong and is retracted.
  `control_selected.before_ndvi` was `None` in the JSON and was completed from `controls_tested`,
  fixed at source in `s7_sentinel2.py`.
- `delta_treatment` / `delta_control` are computed on the **clipped, matched** pixel subset, so they
  legitimately differ from the raw composite-mean deltas. Both are now reported side by side rather
  than only the convenient one.

### 14.7.5 A note on framework

The plan originally specified **.NET 9**; the build targets **`net8.0`** (user override). There is no
.NET 8 SDK installed — only 6.0.428 and 9.0.100 — but the 9.0.100 SDK targets `net8.0` against the
installed `Microsoft.NETCore.App.Ref/8.0.11` and `Microsoft.AspNetCore.App.Ref/8.0.11` targeting packs.
Verified rather than assumed, with a throwaway `dotnet new web -f net8.0` probe. Builds clean:
**0 warnings, 0 errors**, with `TreatWarningsAsErrors` on.

### 14.7.6 Why `readiness = verified` stays unreachable

It needs an independent check with a genuine positive result. The real NDVI difference on bare desert
is 0.0027. No threshold may be changed to manufacture a pass, and no substitute data may be
introduced. The state is therefore unreachable **in this PoC, correctly** — and the screens say so
rather than hiding the absence.

---

# PART B — VISION ANNEX  *(designed, not built)*

> Everything below is **design only**. Nothing in Part B is implemented in the PoC, and no screen, slide, or database row may present it as built.
> It exists so that the team does not have to re-derive it later.

## B1 · Target end-state

```text
Environmental Intelligence + Verification + Restoration + Environmental Economy Platform
Measure → Verify → Reduce → Restore → Verify Restoration → Value → Trade → Reinvest
```

## B2 · Readiness ladder — the governing invariant

```text
Observed → Estimated → Verified → Certified → Tradable
```
| Rung | Requires | PoC |
|---|---|---|
| Observed | raw measurement | ✅ |
| Estimated | model + σ | ✅ |
| Verified | independent cross-check | ✅ |
| **Certified** | accredited methodology + third-party body | ❌ **not reachable** — CDM ended 18/11/2019; no successor adopted |
| **Tradable** | law + ledger + KYC/AML + settlement | ❌ **not reachable** — securities & multi-jurisdiction regulation |

**Invariant:** no artefact may display a value at a rung above its evidence. Enforced by `CHECK`, not by convention.

## B3 · Deferred scope

```text
Digital Twin · government/utility integration · institutional APIs · multi-agent (10 agents)
Environmental Shares · Environmental Exchange · full ledger & KYC/AML · volunteer network
public transparency portal · regional/global expansion
```

## B4 · Data classification carried forward

```text
Real     : EMIT · Tanager · Carbon Mapper GeoJSON · POWER · Open-Meteo · OSM · Sentinel-2
           UNFCCC PDD · SGS validation report
Synthetic: E2/E3 · market prices · buyers/sellers · tree counts · NGO records
           reduction costs · financial assumptions
```
Every synthetic value must be visible **in the interface**, not only in documentation.

## B5 · Commercial thesis (for later, not for the deck's core)

The defensible asset is **the verification layer + audit trail + reconciliation engine**, not the marketplace. Buyers of confidence-with-provenance: auditors, insurers, lenders, regulators. Path: PoC → verification API → registry integrations → *(optionally)* marketplace.

---

*End of file. Decisions D1–D16 and Experiments A–D are frozen.*
