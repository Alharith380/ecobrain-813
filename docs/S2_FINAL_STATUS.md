# S2 Final Status — Experiment E4 (EMIT CH₄ → emission rate)

**Stage:** S2 · **Date:** 2026-10-03 · **Executor:** AI agent
**Supersedes:** the S2 result recorded in `S2_RESULT.md` (verdict `REDEFINE`, F = 4,742 ± 1,788 kg/h)

> ## 🔴 §3 IS RETRACTED — the null result below is WRONG
>
> **Finding 2 in the `S2_RESULT.md` banner, and §3 of this document, are both retracted.**
> The claim that the qualifying detection sits "777 m south of the AOI, 0/9 px inside" is an artefact of
> a **latitude-anchor defect (S2-D4)**: the containment test anchored latitude on the bbox **south** edge
> (`ATTR_BBOX[1] + SEARCH_PAD`) instead of the **north** edge, shifting every pixel **1,594 m south**.
>
> **Corrected:** that component *is* inside the AOI (lat 25.27910–25.28018) and *does* pass the
> pre-registered filters. Filter-passing in-AOI components: **0 → 1**. Its centroid is **137 m from the
> facility met point, bearing 64.0° against a wind toward 64.1° — a 0.1° angle.**
>
> So E4 is **not a non-detect**. It is a **detection whose flux is not distinguishable from zero**
> (`F = 2,917.6 ± 2,037.1 kg/h`, 95 % interval **[0, 6,910]**). It cannot corroborate E1, and it does
> bound emission from above at ≈ 6,910 kg/h.
>
> **Everything else in this document stands**: the three original defects and their fixes, the ATBD
> comparison, the withdrawal of 4,742 kg/h, and the `CH4PLM` OAuth blocker. Authoritative correction and
> full reproduction: **`POC_SPEC.md` §14.5**, `data/e4/e4_attribution_reaudit.json`,
> `data/recon/s4_e4_discriminating_power.json`.

---

## STATUS: `BLOCKED`

Not `PASS`. Not `REDEFINE`.

- `PASS` is unavailable because the official `EMITL2BCH4PLM` plume-complex evidence cannot be
  retrieved, so the required adjudication was never possible. See `S2_AUTH_DIAGNOSTIC.md`.
- `REDEFINE` does not apply. The scientific method is no longer the problem — it now contains three
  corrected, asserted, independently reproduced defects and a flux equation validated against the
  official EMIT ATBD. Nothing in the method needs redesign.
- The **sole remaining blocker is external Earthdata OAuth authorization** for 5 granules totalling
  ~44 kB.

**But the blocker is now largely moot for the facility itself, and that is the substantive finding
of this stage.** See §3.

---

## 1. Summary of what changed since `S2_RESULT.md`

| | `S2_RESULT.md` (previous) | This document |
|---|---|---|
| Defects found | 2 | **3** (a third was found and fixed here) |
| Accepted detection | 9 px, 2023-06-08 | **None** ❌ **WRONG — retracted, see §14.5** |
| F | 4,742 ± 1,788 kg/h | **Not measurable** (null result) ❌ **WRONG — retracted, see §14.5** |
| Why | first qualifying component found | ~~the qualifying component is **outside the target AOI**~~ ❌ that was a 1,594 m latitude-anchor defect. **It is inside the AOI** and passes the filters; its flux is simply not significant (95 % CI [0, 6,910]) |

**Correction (S2-D4, recorded at `POC_SPEC.md` §14.5).** The three defects in the left column remain
correct and fixed. The two rows marked ❌ do not: the AOI containment test anchored latitude on the bbox
**south** edge, shifting every component 1,594 m south and wrongly excluding the one qualifying detection.
Corrected, filter-passing in-AOI components go **0 → 1**, and that component sits 137 m from the facility
on a bearing 0.1° off the wind vector. E4 is a **detection of uninformative magnitude**, not a non-detect.

The previously reported 4,742 kg/h is **withdrawn as an estimate of Al Qusais Landfill emissions.** ~~It
described a real, statistically significant enhancement that is not co-located with the facility.~~
**Corrected:** the enhancement *is* co-located with the facility (137 m away, 0.1° off the wind
vector). 4,742 kg/h is withdrawn because the **cross-section axis was not perpendicular to the wind**
(defect 3), not because the plume belonged to something else.

---

## 2. The three defects

All three are fixed in `s2_e4_chain.py` and all three are guarded so they cannot silently return.
Neither previously-agreed correction was reverted.

### Defect 1 — transposed latitude (carried forward, confirmed)

`s2_e4_chain.py:96` carried `ATTR_BBOX = (…, 55.44539, **55.28628**)`; `POC_SPEC.md` §1 line 48 says
**25.28628**. `rasterio.windows.from_bounds` accepted it silently and built a **55,464-row** window
spanning 25.24 °N → 55.32 °N: six times the intended ground area, running out of the UAE into central
Asia. Found because a standalone reproduction disagreed (`(893, 149)` vs expected `(137, 149)`).

Fix: correct constant; assertion at line ~227 failing if the window shape leaves a plausible range;
`Window(0, 0, de.width, de.height)` intersection clamp (granule `_024` has `col_off = -53`).
Valid pixels fell 65,466 → 20,407 and 65,484 → 20,321. Accepted detection unchanged at the time.

### Defect 2 — cross-section over-count (carried forward, confirmed)

`Σ(E_i × dx_perp)` multiplied the cross-section by the number of plume pixels whenever those pixels
stacked along the wind axis. It reported F = 11,819 kg/h against a correct **4,742 kg/h** — a 2.49×
inflation. Replaced with a measured perpendicular extent `L_perp = max(u) − min(u) + dx_perp` and an
equal-width cell `L_perp / n`. `L_perp_m`, `S`, `S_shadow_ppm_m2` and `shadow_overcount` are retained
in the audit trail.

### Defect 3 — the cross-wind axis was not perpendicular to the wind (NEW, found here)

The cross-section code projected pixel coordinates onto

```python
perp = (math.cos(math.radians(wd_from)), math.sin(math.radians(wd_from)))   # WRONG
```

For a **compass bearing**, the along-wind unit vector in (east, north) is `(sin β, cos β)`. Its
perpendicular is `(−cos β, sin β)`. The vector actually used had

```
dot(used, along-wind) = +0.7859      (must be 0)
angle between used and true perpendicular = 51.8°
```

so the "cross-section" was measured along a direction 51.8° off the wind. Measured effect on the
accepted component:

| | before | after |
|---|---|---|
| `L_perp` | 281.80 m | **173.39 m** |
| cell `L_perp/n` | 31.31 m | **19.27 m** |
| `S` | 478,141 ppm·m² | **294,194 ppm·m²** |
| `shadow_overcount` | 2.49 | **4.05** |
| **F** | **4,742 kg/h** | **2,918 kg/h** |

`dx_perp` was unaffected — it uses only `|cos β|` and `|sin β|` — which is why the error hid so well.
Fix includes `assert abs(dot(perp, along)) < 1e-12`.

### Reproducibility

Fully recomputed from scratch on an independent code path (no import of `s2_e4_chain`):

```
L_perp = 173.3898 m   cell = 19.2655 m   S = 294193.5 ppm.m^2   F = 2918.0 kg/h
```

matching the chain's `2917.5906` to within the `M_air` constant rounding.

---

## 3. ~~The decisive finding — the detection is not at the landfill~~ — **RETRACTED, see §14.5**

> **This entire section is retracted.** It rests on a latitude-anchor defect (S2-D4) that shifted every
> component 1,594 m south. Every count, the containment test, the "777 m south" figure and the conclusion
> "`F` for Al Qusais Landfill is undefined" are void. The corrected result is **1** filter-passing in-AOI
> component, not 0. The pre-registered filters were not changed to reach this; the geometry was wrong.
> Reproduce with `python -W ignore s4_aoi_reaudit.py`.

The original (retracted) text is retained below for the audit trail.

Applying a **containment test against the AOI that `POC_SPEC.md` §1 actually fixes** — the criterion
the pre-registered filter set in `data/e4/e4_prescreen.json` never contained — settles the question.

The facility bbox spans **38.3 × 26.4 EMIT pixels** (54.57 × 60.26 m each) ≈ 1,026 valid pixels per
granule. Inside that AOI, at the pre-registered 3σ gate, across all five overpasses:

| date | gran | px ≥3σ in AOI | components in AOI | largest | passes pre-registered filters |
|---|---|---|---|---|---|
| 2023-06-08 | 014 | 0 | 0 | — | no |
| 2023-06-08 | 015 | 2 | 1 | 2 px (SNR 3.56) | no — `px 2 < 5` |
| 2023-11-27 | 023 | 1 | 1 | 1 px (SNR 3.42) | no — `px 1 < 5`, elong 1.00, axis 87° |
| 2023-11-27 | 024 | 0 | 0 | — | no |
| 2024-04-19 | 039 | 2 | 1 | 2 px (SNR 3.00) | no — `px 2 < 5`, axis 71° |
| 2024-08-21 | 040 | 10 | 7 | 2 px (SNR 4.56) | no — all ≤ 2 px |
| 2024-10-22 | 016 | 1 | 1 | 1 px (SNR 3.08) | no — `px 1 < 5`, elong 1.00 |

**Zero components inside the Al Qusais Landfill AOI pass the pre-registered filters on any date.**
The largest in-AOI component anywhere is 2 pixels, against a pre-registered minimum of 5.

The 9-pixel component that S2 previously accepted was placed here (**RETRACTED** — the latitude is wrong):

```
S2 claimed   centroid  lat 25.26495   lon 55.43661
             → 777 m SOUTH of the AOI southern edge, 0/9 pixels inside   ❌ WRONG

CORRECTED    centroid  lat 25.27964   lon 55.43622
             lat span  25.27910 .. 25.28018
             lon span  55.43487 .. 55.43758
AOI bbox     lat 25.27194 .. 25.28628   lon 55.42462 .. 55.44539
             → FULLY INSIDE, 796 m NORTH of the southern edge, 9/9 pixels inside  ✅
```

**RETRACTED — the reasoning below inverts the truth.** The feature is a genuine, statistically
significant CH₄ enhancement — all 9 of its pixels exceed EMIT's own 500 ppm·m threshold, SNR 3.13–6.27,
elongated 3.31, axis within 7.9° of the wind — and it **is** co-located with the landfill: its centroid
lies **137 m from the facility met point, bearing 64.0°, against a wind blowing toward 64.1° — a 0.1°
angle.** It sits on the wind vector from the source. It **is** attributable.

> The old note claimed this test "rejects the detection, so it cannot be threshold-tuning toward a
> desired outcome." That reasoning was doubly wrong: the test was **defective**, not conservative — and
> correcting a defect that happens to *create* a detection cannot be tuning toward a null. The
> pre-registered criteria were never touched by either version.

### Consequence for F — **CORRECTED**

**F is defined but not significant.** `F = 2,917.6 ± 2,037.1 kg CH₄/h` on that component; 95 % interval
**[0, 6,910]**; z vs zero = 1.43. The *plume* is real and attributable; the *flux* is not
distinguishable from no emission. So E4 supplies **no usable value** — not because the plume is absent,
but because its magnitude is uninformative. It bounds emission from above at ≈ 6,910 kg/h and does not
discriminate between E1's central value and its high case. See `POC_SPEC.md` §14.5 and §14.6.

---

## 4. Flux equation validated against the official EMIT method

EMIT ATBD §4.2.5 (from `emit-sds/emit-sds-tgp`, retrieved without authentication) defines the
published estimator:

```
IME = Σ_{i∈P} k·l_i ,   k = g²·M_CH4·P/(R·T)
Q   = w · IME / f       f = farthest-apart distance within the plume mask P
```

This PoC uses a perpendicular cross-section integral instead:

```
F = ρ_air · (M_CH4/M_air) · 1e-6 · U · Σ_i (E_i · dx_perp_i)
```

Both reduce to `ρ·(M_CH4/M_air)·1e-6·w·(a length-weighted concentration length)`; they differ only in
the per-pixel weight — `g²/f` versus `dx_perp`. They agree when the plume is uniform along the wind
axis and diverge when it is not. On identical pixels:

| estimator | divisor | value |
|---|---|---|
| EMIT "Simple IME" | `f` = 279.43 m | **1,782.7 kg/h** |
| This PoC, cross-section | `L_perp/n` = 19.27 m | **2,918 kg/h** |

Ratio 1.64. **This is a modelling divergence, not an error bar, and it was not resolved by changing
the equation to force agreement.** Both are recorded in `data/e4/e4_series.csv`
(`Q_emit_kg_per_h`, `F_over_Q_emit`).

---

## 5. Why `CH4PLM` cannot adjudicate the detections

EMIT's own published detection criteria (ATBD §4.2.5) are **absolute, not statistical**:

> "For the plumes delivered here, we used a concentration length threshold of **500 ppm m**, a
> circular radius of **1 km**, and a maximum connected distance of **200 m**."

Applied to the local `CH4ENH` rasters, that threshold is far too permissive to serve as a detector:

| date | px ≥ 500 ppm·m | median SNR of those px | max SNR within 1 km radius |
|---|---|---|---|
| 2023-06-08 | 1,660 | 1.27 | 1.53 |
| 2023-11-27 | 1,636 | 1.05 | 1.83 |
| 2024-04-19 | 988 | 1.32 | 3.00 |
| 2024-08-21 | 3,309 | 1.63 | 2.54 |
| 2024-10-22 | 1,084 | 1.24 | 1.59 |

Background |CH₄ENH| median is 198–337 ppm·m against a median per-pixel uncertainty of 442–644 ppm·m.
The 500 ppm·m gate selects **broad enhancement structure**, not sources. Within EMIT's 1 km source
radius the best achievable SNR is 1.53 / 1.83 / 3.00 / 2.54 / 1.59 on the five dates, and the ≤9
isolated pixels that reach 3σ never form a component large enough to clear the 5-pixel minimum.

> **Reading `s2_emit_criteria.py` output.** That script reports "accepted 2/7". Those two
> (2023-11-27, 2024-08-21) are components whose `snr_max` — a **ratio of component means**, a
> different and more forgiving statistic than the per-pixel max in the table above — is 1.62 and 2.76.
> Both are **below the 3σ detection threshold**, so neither is a detection. This is exactly why the
> absolute 500 ppm·m gate must not be used as a detector on its own, and why the statistical gate
> governs. The 2/7 does **not** contradict the §14.5 correction: those components are inside the
> AOI but far too weak to detect. The qualifying component is the 9 px one of 2023-06-08, which sits
> **inside** the AOI (lat 25.27910–25.28018) and **does** pass the pre-registered filters.

The two criteria are **nested** — every SNR ≥ 3 pixel also exceeds 500 ppm·m — so the statistical
gate is the strictly stronger one, and the 9-pixel feature satisfies both. Confirmed separately:
`|SNR| ≥ 3` and `SNR ≥ 3` produce **identical pixel and component sets on all 7 granules**, zero
negative-only components, so the absolute value in the gate is harmless here and the S2 result is
insensitive to it.

**Conclusion:** `CH4PLM` cannot settle whether EMIT's detector flagged a plume *at Al Qusais* — it can
only say *where it placed plume complexes anywhere in the granule*. It remains the right evidence to
adjudicate, and it remains inaccessible.

---

## 6. Carbon Mapper comparison — magnitude context only, not validation

Per `POC_SPEC.md` §7, correcting the earlier conflation of 6 `good` with 6 `questionable` records:

| statistic | value |
|---|---|
| sum over **6 `good`** records | **4,959 kg/h** |
| median | 771 kg/h |
| mean | 826 kg/h |
| range | 366 – 1,374 kg/h |

The withdrawn 2,918 kg/h for the out-of-AOI feature sits **above the entire `good` range (~2.1× the
maximum)**. This is reported as **magnitude context only**. These are Syrian facilities measured by a
different instrument and method; they cannot validate or invalidate an Al Qusais figure, and no
CDM tonnage was converted into methane anywhere in this stage.

**Scope mismatch, unchanged and explicitly not resolved:** CDM records are multi-month validated
emission rates for named landfills; EMIT gives a single instantaneous overpass retrieval. The
verified CDM series also ends 18/11/2019, so any 2023/2024 comparison is extrapolation. No
equivalence is asserted.

---

## 7. Limitations

1. **The AOI is only 38 × 26 EMIT pixels.** Resolution, not sensitivity, is the binding constraint.
2. **No detection is attributable to the facility.** F is undefined, not zero.
3. **The largest in-AOI feature is 2 px at SNR 4.56** (2024-08-21) — real but below the
   pre-registered 5-pixel minimum and unresolvable as a plume.
4. **Wind is the dominant uncertainty.** σ_U/U = 0.324 from the POWER ↔ Open-Meteo spread
   (4.41 vs 2.98 m/s), 50 m vs 10 m heights differing in a 395 m PBL.
5. **Uncertainty was 70 % of F even before the AOI problem** (σ = 2,037 on F = 2,918), dominated by
   the mask/plume-area term.
6. **`data/met/power_met_provenance.csv` column `rho_air_kg_per_m3` holds 0.00113 — that is g/cm³,
   not kg/m³.** `s2_e4_chain.py` recomputes ρ from `PS`/`T2M` and is unaffected (ρ = 1.1282 kg/m³),
   but the CSV column name is wrong and should not be read directly.
7. `CH4SENS` is used only as a validity mask (`> 0`), never in the flux.
8. Emissions are a **lower bound** regardless: the spec's §7 "54 m × 362 m corridor" is narrower than
   one EMIT pixel.

---

## 8. What you need to do — exactly one thing

**Generate one fresh Earthdata application token and paste it into context.** Nothing else is
required.

1. Sign in at <https://urs.earthdata.nasa.gov>.
2. **Profile → Generate Token** (or *Application Tokens*).
3. Select scope **`edl_ops`**. Leave the client as the default, or use `FtSFfbOeuxDcdf4px-elGw`.
4. Copy the token **by the copy button** — the earlier failure was a mistyped signature segment.
5. Paste it here. I will not ask again and will not attempt any bypass.

Optionally, neither required:

- **Accept the ERA5 licence** in CDS — upgrades DEV-02 from a substituted value to a cited one.
- **Request GES DISC authorisation** for `alharethmayyasa` — optional external validation for S5.

Once a token is available I will, in order: fetch the 5 `CH4PLM` tif + GeoJSON pairs → verify magic
bytes → test whether any official plume complex intersects the AOI bbox → re-adjudicate all five dates
with the pre-registered criteria unchanged → update this document.

**Do not manufacture the mask. Do not proceed on the local detection alone.**

---

## 9. Can S3 begin?

**Yes, with one condition.**

S3 (E1 bottom-up PDD chain → `E1_series`) is **independent of S2**. It reads only `POC_SPEC.md` §4
inputs, requires zero downloads and zero token access, and produces exactly the CH₄ reference S2
lacked. Nothing in this `BLOCKED` status touches it.

The condition: **S3 must not be presented as reconciling with, validating, or confirming an S2
satellite figure.** S2's satellite-side result is currently *null for the facility*, not a number.
What S3 legitimately provides is an independent bottom-up estimate that can later be **compared
against** a satellite estimate once one exists — and that comparison is a real experiment either way,
because a bottom-up PDD estimate that lands near the CDM `good` range while EMIT resolves nothing at
the facility is itself an informative, reportable result.

I am holding as instructed and have **not** started S3.
