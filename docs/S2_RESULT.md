# S2 — E4 retrieval chain → `E4_series`

> ## ⛔ SUPERSEDED — do not cite the number in this document
>
> **Verdict moved `REDEFINE` → `BLOCKED`.** See **`S2_FINAL_STATUS.md`** and **`S2_AUTH_DIAGNOSTIC.md`**,
> and `POC_SPEC.md` §14.2.
>
> **The 4,742 ± 1,788 kg/h figure below is WITHDRAWN as an estimate of Al Qusais Landfill emissions.**
> Two further findings invalidate it:
>
> 1. **A third defect** — the cross-section axis was not perpendicular to the wind (51.8° off;
>    `dot` with the along-wind vector = +0.786, not 0). Correcting it gives F = **2,918 kg/h**, not
>    4,742 kg/h.
> 2. **~~The detected plume is not at the landfill.~~ RETRACTED — this was a defect, not a finding.**
>    It claimed the centroid sits at lat 25.26495, **777 m south of the AOI's southern edge**, 0/9 px
>    inside. That was an artefact of a **latitude-anchor defect (S2-D4)**: the containment test anchored
>    latitude on the bbox **south** edge instead of the **north** edge, shifting every pixel **1,594 m
>    south**. Corrected, the component **is inside the AOI** (lat 25.27910–25.28018) and **does** pass the
>    pre-registered filters — filter-passing in-AOI components go **0 → 1**, and the component sits 137 m
>    from the facility met point on the wind vector (0.1° off it). See `POC_SPEC.md` §14.5.
>
> **E4 is therefore NOT a null result and NOT a corroboration.** It is a **detection of uninformative
> magnitude**: `F = 2,917.6 ± 2,037.1 kg/h`, 95 % interval **[0, 6,910]** — not distinguishable from zero,
> consistent with E1, and bounding emission from above at ≈ 6,910 kg/h. `F` is not quoted as a measurement.
> This document is retained as the audit trail for defects 1–4 and for the S2 CDM scope analysis.

---

**Status at time of writing: `S2 REDEFINE`** · not a pass. 1 of 5 required estimates produced.

Gate (`POC_SPEC.md` §13 S2): *5 estimates + σ, magnitude sane vs CDM benchmark.*
Delivered: **1** estimate with σ, and the benchmark comparison cannot be made at all
because no CH₄-bearing CDM reference exists at this facility.

---

## 1 · Two defects found and fixed before any number was trusted

### 1.1 Transposed latitude in the facility bbox — invalidated every earlier number

`s2_e4_chain.py:96` carried `ATTR_BBOX = (..., 55.44539, **55.28628**)` where
`POC_SPEC.md` §1 line 48 specifies **25.28628**. The 5 was a typo for 2.

`rasterio.windows.from_bounds` received `top = 55.31628°`, so it built a
**55,464-row** window running from 25.24°N to 55.32°N — 6× the intended ground
area, reaching out of the UAE across Saudi Arabia and into central Asia. A 55,000-row
window is silently accepted by `rasterio`; it is not an error condition.

Effect: reported `valid_px` was 3–6× too large and the accepted plume component was
surrounded by tens of thousands of foreign pixels. Caught by cross-checking
`enh.shape` against `from_bounds` on a standalone reproduction, which disagreed:
`(893, 149)` recorded vs `(137, 149)` expected.

Fixed, plus an assertion (`s2_e4_chain.py:227`) that fails the run if the window
shape leaves the plausible range, so this cannot recur silently. A window
intersection clamp (`Window(0,0,de.width,de.height)`) was also added because
granule `_024` has a footprint edge west of the bbox, giving `col_off = -53`.

Valid-pixel counts after the fix dropped from 65,466 → 20,407 (2023-06-08) and
65,484 → 20,321 (2024-08-21). **The accepted detection itself was unchanged**,
because the 9-pixel plume sat inside the facility bbox in both cases.

### 1.2 Cross-section over-count — inflated F by 2.5×

First implementation integrated the flux as `Σ(E_i × dx_perp)`, summing each plume
pixel's *shadow width* perpendicular to the wind. That is only valid if plume pixels
are stacked across the wind; when they are stacked **along** the wind axis it
multiplies the cross-section length by the pixel count.

Replaced with the component's **measured** perpendicular extent:
`L_perp = max(u) − min(u) + dx_perp` where `u` is the cross-wind coordinate, and an
equal-width cell `L_perp / n` per pixel. Both values are retained in
`e4_audit.json` as `L_perp_m`, `S`, `S_shadow_ppm_m2` and `shadow_overcount`.

For the accepted plume `shadow_overcount = 2.49`, so the original code reported
**11,819 kg/h** against the correct **4,742 kg/h** — a 2.5× overstatement that no
amount of σ would have covered, because it was a systematic, not a random, error.

---

## 2 · The signal → kg/h conversion, in full

The chain specified in the brief was `F = ΔCH₄ × ρ_air × A × U / 3600`.
Implemented as

```
F [kg/h] = ρ_air [kg/m³] · (M_CH₄/M_air) · 1e-6 · U [m/s] · (E_bar · L_perp [ppm·m²]) · 3600
```

Three documented departures from the formula as written, each forced by a unit
requirement, none silently applied:

| # | departure | why | source |
|---|-----------|-----|--------|
| 1 | `× (M_CH₄/M_air) = 0.553710` | EMIT returns a **volume/mole** mixing ratio, so column CH₄ *mass* per unit area is `ρ·(M_CH₄/M_air)·∫x dz`. Without it the result is a mole rate. | M_CH₄ 16.043, M_air 28.97 g/mol |
| 2 | `× 1e-6` | `CH4ENH` units are **ppm·m**, not ppm (CMR `UMM-Var`, DOI `10.5067/EMIT/EMITL2BCH4ENH.002`). | POC_SPEC §3 |
| 3 | `× 3600`, **not ÷ 3600** | the product is kg/s; kg/h is the mandated display unit. Dividing would give a rate 3600× too small. | definition |

A fourth point is definitional rather than dimensional: `A` in the chain is the
**cross-section perpendicular to the wind**, `L_perp`, *not* the plume footprint.
`CH4ENH` is a column integral, so its mass is already per unit ground area; the
footprint area (2.96 ha) must **not** be substituted for `L_perp` (282 m), which
would inflate F by ~100×. Footprint area is reported separately, as
`plume_area_ha`, because Experiment A needs it for IoU.

Dimensional check, accepted plume: `9 px`, `E_bar = 1696.7 ppm·m`, `L_perp = 281.8 m`,
`U = 4.41 m/s`, `ρ = 1.1282 kg/m³`

```
column mass   = 1.1282 · 0.553710 · 1e-6 · 1696.7      = 1.060e-3 kg/m²
flux          = 1.060e-3 · 4.41 · 281.8               = 1.317 kg/s
F             = 1.317 · 3600                          = 4,742 kg/h
```

---

## 3 · Per-scene table — `Satellite-derived CH₄ emission estimate [kg/h ± σ]`

7 granules cover 5 dates. Wind is POWER `WS50M`/`WD50M` at the EMIT overpass hour,
`time-standard=LST` (UTC+4), locked in S1 by reproducing the accepted wind values to
3 decimals.

| date (UTC) | granule | valid px | plume px | plume area | SNR max | U m/s | WD ° | ρ kg/m³ | ΔCH₄ ppm·m | **F kg/h** | **σ** | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2023-06-08 05:31 | `…2315904_**014**` | 3 | 0 | — | — | 4.41 | 244.1 | 1.1282 | — | — | — | **REJECT** — 3 valid px, no coverage |
| 2023-06-08 05:31 | `…2315904_**015**` | 20,407 | 9 | 2.96 ha | 6.27 | 4.41 | 244.1 | 1.1282 | 1696.7 | **4,742** | **1,788** | **ACCEPT** |
| 2023-11-27 09:19 | `…2333106_**023**` | 18,829 | 0 | — | 3.81 | 2.87 | 266.6 | 1.1590 | — | — | — | **REJECT** — 5 components, all < 5 px |
| 2023-11-27 09:19 | `…2333106_**024**` | 1,333 | 0 | — | — | 2.87 | 266.6 | 1.1590 | — | — | — | **REJECT** — no valid coverage |
| 2024-04-19 09:26 | `…2411006_**039**` | 19,185 | 0 | — | 4.27 | 4.01 | 289.4 | 1.1513 | — | — | — | **REJECT** — 4 components, all < 5 px |
| 2024-08-21 08:21 | `…2423406_**040**` | 20,321 | 0 | — | 5.56 | 7.17 | 107.9 | 1.1274 | — | — | — | **REJECT** — 182 components, none wind-aligned |
| 2024-10-22 07:49 | `…2429605_**016**` | 20,332 | 0 | — | 4.15 | 3.28 | 210.6 | 1.1382 | — | — | — | **REJECT** — 9 components, none wind-aligned |

Granule `_014` has advertised bounds covering Al Qusais but **3 valid pixels** inside
the window. Granule `_015`, twelve seconds later, has 20,407. Both are reported; the
usable one for 2023-06-08 is `_015`.

### Uncertainty budget — the accepted plume

| term | relative | source |
|---|---|---|
| σ_ΔCH₄ (from `CH4UNCERT`) | 0.0708 | product's own per-pixel σ, propagated as `√Σ(σ_i·cell)²` |
| σ_wind | **0.3243** | **dominant** — `\|POWER WS50M − Open-Meteo WS10M\|` = 1.43 m/s on 4.41 m/s |
| σ_ρ_air | 0.0060 | propagated from declared σ_T2M = 1.0 K, σ_PS = 0.5 kPa |
| σ_mask | 0.1787 | F recomputed at SNR 5.0 instead of 3.0; half the difference |
| **combined (quadrature)** | **0.377** | **F = 4,742 ± 1,788 kg/h** |

**Wind, not the instrument, dominates the error.** `CH4UNCERT` contributes 7 %.
This is the cross-source spread between two free reanalysis feeds sampling at
different heights (50 m vs 10 m), and it is irreducible without a measurement —
which is exactly the gap E5 would fill.

---

## 4 · Why 4 dates were rejected — and it is not a threshold I chose to fit

Per §3 of the brief, no pixel above 3σ is treated as a plume automatically. A
detection must also be 8-connected, ≥ 5 px, ≥ 0.15 ha, elongated (PCA ratio ≥ 1.5)
and wind-aligned (axis vs `WD50M` within 35°, taking the acute angle against both the
from- and towards-directions so the 180° convention cannot cause a false rejection).

These were **pre-registered** in `data/e4/e4_prescreen.json` before any Experiment A
metric (POD/FAR/IoU) existed, so POD and FAR are not threshold-fitted.

The filters are not doing the rejecting. The data is:

- 2024-08-21 produced **182** connected components above 3σ, the largest only 6 px,
  and every one of the five ≥ 5 px components failed wind alignment by 68–83°. That
  is speckle in the `CH4ENH` raster, not advected gas.
- 2023-11-27 and 2024-04-19 never produce a single component of 5 px.
- **The best per-pixel SNR on any date is 6.27.** Not one date reaches the ~10σ that
  would make a landfill plume unambiguous at 54.6 × 60.3 m resolution.

So the rejections are a statement about the data, not about the filter.

---

## 5 · Comparison with the CDM reference — **scope-incompatible, not attempted**

The brief asks that incompatibility be reported rather than forced. It is worse than
expected: **there is no CH₄-bearing CDM reference at Al Qusais in the frozen spec.**

| candidate reference | units | time basis | scope | usable? |
|---|---|---|---|---|
| PDD 10,261 t/day | t of **waste** | 1999 baseline | whole facility | ✗ waste, not CH₄ |
| GE (2013) ~5,000 t/day | t of **waste** | 2013 | whole facility | ✗ waste, not CH₄ |
| Carbon Mapper `ql_ch4_json` | kg CH₄/**h** | 2024-10-04T08:19Z | **Deir ez-Zor, Syria** | ✗ different site |

The two CDM figures are waste tonnage and diverge from each other by 2× (§2.1 of the
spec: *"Display both with their sources. Do not silently pick one."*). Converting
either to CH₄ requires the E1 chain — landfilled waste, F, MCF, DOC_f, k_j by
component — which **is S3**. No CH₄ rate for Al Qusais exists before S3 runs, so the
gate's "magnitude sane vs CDM benchmark" cannot be evaluated inside S2 at all.

The only CH₄ kg/h reference in scope of the spec is Carbon Mapper, at a different
site. It is used below strictly as an **order-of-magnitude envelope**, explicitly not
as validation.

**Correction to the spec's §7 figures.** §7 records `sum: 11,750 kg/h`. That is the
sum over all **12** plume records, 6 of which carry `plume_quality = "questionable"`.
Restricted to the 6 `good` records the sum is **4,959 kg/h**, median **771**, mean
**826**, range **366–1,374**. The deck should quote the `good`-only statistics, and
should state that the 11,750 figure includes questionable records.

| | Al Qusais 2023-06-08 | Carbon Mapper good plumes (Deir ez-Zor) |
|---|---|---|
| F | **4,742 ± 1,788 kg/h** | 366 – 1,374 kg/h (median 771) |
| wind | 4.41 m/s | 2.45 m/s |

The E4 estimate is **~5.8× the median good plume and 3.5× the largest**. It is
inside the same order of magnitude as an intense landfill plume but clearly above
the reference distribution, and the ±38% uncertainty does not reach down into it.

Two candidate explanations, neither tested here, both flagged rather than resolved:
the cross-section may still include more than one plume source within the 282 m
extent; and the single 9-pixel, 6σ feature may be a core sample of a plume whose
full extent the per-pixel SNR does not resolve. The official `CH4PLM` mask would
settle which, and §7 below says why that is blocked.

---

## 6 · Correctness and provenance defects worth carrying forward

- **§7 `sum: 11,750 kg/h` conflates `good` and `questionable`** — good-only is 4,959.
- **EMIT granules are 54.6 × 60.3 m**, ~1000× coarser than the Tanager 30 m lattice.
  Any Experiment A IoU between an EMIT mask and `ortho_ql_ch4.tif` is comparing
  rasters two orders of magnitude apart in GSD, and the spec's 54 m × 362 m
  "corridor" is narrower than a single EMIT pixel.
- **A third granule, `_024`, overlaps the same date and time as `_023`** with 1,333
  valid px vs 18,829. Overlapping granules for one overpass need a documented
  selection rule before any multi-grume scene is used.

---

## 7 · The obstacle, stated precisely

**`EMITL2BCH4PLM.002` plume masks could not be retrieved.** `POC_SPEC.md` §3.1
requires them, and CMR confirms they exist — exactly **5 granules, one per date**,
with plume ids `000357`, `001976`, `003523`, `003589`, `003701`, which are the same
ids §1.2 already cites. They are ~44 kB total.

The Earthdata Bearer token in my context is corrupt: it is well-formed and
unexpired (claims decode, `exp` 2026-12-02) but returns `{"error":"invalid_token"}`
on a URL that demonstrably worked in S1. The URS cookie session authenticates
correctly — `GET /home` returns "Earthdata User Profile" — but
`/oauth/authorize` for the LP DAAC client re-serves the login page, so no file bytes
come back. No cached token exists anywhere on disk.

**One action unblocks it: paste a fresh EDL token**, or confirm that the local 3σ
mask is acceptable for S2 with the product mask deferred.

Why this matters for the verdict: EMIT's own detector found a plume on all 5 dates.
The raw per-pixel SNR resolves exactly one of them. Those two facts disagree, and
the official mask is what adjudicates. I am not going to pick a threshold that makes
the numbers come out — the 4 rejections are reported as they are.

---

## 8 · Verdict

### `S2 REDEFINE`

Not `PASS`: 1 of 5 required estimates, and the CDM comparison is structurally
impossible before S3.

Not a pipeline failure either — the chain runs end to end, is dimensionally audited,
and reproduces its own arithmetic. What is missing is the instrument input that the
spec already names.

**To reach `S2 PASS`:**

1. **Fresh EDL token** → download the 5 `CH4PLM` masks, re-run with the product mask
   replacing the local 3σ threshold, and re-adjudicate the 4 rejected dates. The
   pre-registered geometry and SNR filters stay exactly as they are; only the mask
   source changes. *This is the blocking item.*
2. **E1/CDM CH₄ rate for Al Qusais** (S3) — without it no CH₄-vs-CH₄ comparison
   exists at this facility, at any σ.
3. **Wind at a common height.** `σ_U/U = 32%` dominates the budget. POWER `WS50M` and
   Open-Meteo `WS10M` sample different heights; one wind source at one anemometer
   height would cut most of the total error.
4. **Accept that a 9-px, 6σ feature may be the honest limit** for these overpasses.
   If the official mask confirms the other four are also marginal, the deck's claim
   is a lower bound on emission, not a point measurement.

Nothing in this section authorises S3 work: Reduction, Afforestation, Marketplace and
the dashboard remain untouched and downstream.

---

### Reproduce

```powershell
python s2_e4_chain.py      # -> data/e4/{e4_scenes.csv, e4_series.csv, e4_audit.json}
python s2_fetch_plm.py     # -> data/emit/EMITL2BCH4PLM.002/   [blocked on item 1]
```

`e4_audit.json` carries every per-scene and per-component field, the full
`ASSUMPTIONS` block with per-assumption provenance, and the facility bbox used.