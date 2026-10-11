# S3 · E1/E2/E3 Bottom-Up Chain + Reconciliation Engine — **PASS**

> **Verdict: `PASS`.** Not "PASS with reservations". Every gate in §13 for S3 is met:
> the E1 chain was produced from documented PDD inputs, 2023/2024 are flagged as
> extrapolation, uncertainty is propagated explicitly, the reconciliation engine exists and
> runs, and it handles a null E4 without manufacturing a number.
>
> **The number the chain produces is not a measurement, and this stage does not claim it
> is.** Read §5 before quoting any figure from this document.

---

## 1 · Scope executed

```text
built   : s3_e1_chain.py     IPCC FOD bottom-up chain, full provenance tagging
          s3_reconcile.py    reconciliation engine (§5) + 10 unit tests
outputs : data/e1/pdd_inputs.json      every input with provenance class
          data/e1/e1_series.csv        1999, 2008, 2013, 2023, 2024 + 2 conflicting sources
          data/e1/e3_activity.csv      E3 activity-model recomputation
          data/e1/e2_operational.csv   E2 availability assessment
          data/e1/evidence_rows.csv    the evidence table for S4
          data/recon/s3_reconciliation.json   machine-readable, consumed by S4
downloads: ZERO. token dependency: ZERO.
```

S3 reads only the PDD inputs transcribed in `POC_SPEC.md` §4. It is structurally independent
of S2 and is unaffected by the Earthdata OAuth failure.

**Toolchain:** Python stdlib only. No package was added. (`numpy`/`pandas` are present but
unused here — this stage needed no numerics beyond `math`.)

---

## 2 · Naming: an unresolved conflict between your instruction and the frozen spec

Your instruction labels the slots *"E1 reported / E2 measured-derived / E3 Bottom-Up"*.
`POC_SPEC.md` §2 labels them *"E1 = bottom-up waste model / E2 = operational inputs /
E3 = activity-based model"*.

These are different contracts. §5's `wᵢ = 1/σᵢ²`, the 75 %/60 % caps and the E2/E3 correlation
clause all bind to the **spec** numbering, so I kept the spec numbering as canonical and did
not silently overwrite it. The mapping is carried explicitly in every output file:

```text
your label                     spec label (§2)              what it is here
─────────────────────────────────────────────────────────────────────────────────
E1 "reported"                  E1 bottom-up waste model     1,295.3 kg CH4/h  ← the number
E2 "measured/derived"         E2 operational / energy       NO VALUE EXISTS
E3 "Bottom-Up estimate"        E3 activity-based model      1,295.3 kg CH4/h  ← same number
```

Note the collision: under your labels E1 and E3 are two different kinds of thing; under the
spec's they are two routes to the *same* quantity. `evidence_rows.csv` carries a `role`
column so S4 can drive the engine either way without ambiguity.

---

## 3 · Method, stated in full

IPCC 2006 Guidelines, Volume 5, Chapter 3 (Waste), First-Order Decay, in the
parameterisation the PDD uses:

```text
E_CH4 [t CH4/yr] = SUM_j  W_j · k_j · F · DOCf · MCF

  W_j  = annual waste disposed × composition fraction of category j   [t/yr]
  k_j  = PDD waste-type emission factor                              [t CH4/t waste]
  F    = 0.5   fraction of carbon in waste that is organic  (IPCC default)
  DOCf = 0.5   fraction of degradable organic carbon that decomposes (FOD e_0)
  MCF  = 0.8   IPCC 2006 Table 3.1, UNMANAGED landfill deeper than 5 m
```

The inert fraction (glass/plastic/metal, 42.5 %) carries `k = 0`: it holds no degradable
organic carbon. Composition sums to 100.0 %; degradable organic fraction 57.5 %.

Waste-weighted factor: **K = Σ f_j k_j = 0.036415 t CH₄/t waste**; normalisation scale
`F·DOCf·MCF = 0.2000`; blended emission factor **0.007283 t CH₄/t waste**.

---

## 4 · Provenance — reported / derived / assumption / missing

### 4.1 REPORTED (printed in §4, traceable to the PDD)

| input | value |
|---|---|
| waste tonnage | 787,739 (1999) · 4,068,058 (2008) · 1,557,955 (2011–13) t/yr |
| composition % | wood 3.7 · pulp/paper 19.4 · food 28.2 · textile 6.2 · garden 0 · inert 42.5 |
| k_j | paper-textiles 0.045 · wood 0.025 · garden 0.065 · food 0.085 |
| normalisation | F 0.5 · MCF 0.8 · DOCf 0.5 |
| infrastructure | >20 km piping · 22 m wells · flare 6,000 Nm³/h · 1 MW Jenbacher · Jan 2013 |

### 4.2 DERIVED

`K = 0.036415`; scale `= 0.2000`; per-category `W_j` and `E_j`; the 2023/2024 rows
(extrapolations, §6); E3's blended EF. **No measured or instrument-derived quantity exists
anywhere in this chain.** Every number traces to a PDD transcription or to arithmetic on one.

### 4.3 ASSUMPTIONS (mine, declared, with basis)

| id | value | basis |
|---|---|---|
| A1 tonnage σ | 631,422 t/yr | uniform over the three documented current-period claims → (hi−lo)/√12 |
| A2 σ_F | 0.0577 | IPCC quotes F in 0.4–0.6 for mixed municipal waste → (0.6−0.4)/√12 |
| A3 σ_DOCf | 0.0577 | FOD e₀ quoted 0.4–0.6 for this mix |
| A4 σ_MCF | 0.05 | no range tabulated for the 0.8 IPCC point value; engineering judgement |
| A7 extrapolation gap | 10–13 yr | last documented tonnage 2011–13 → output years 2023/2024 |
| A8 GWP_CH₄ | 27.0 | AR6 biogenic. AR5 28 and AR4 25 also reported |
| A9–A12 | LHV 50 MJ/kg · η 0.40 · LFG 19.5 MJ/Nm³ · flare 0.995 | **nameplate-bound envelope only, never in E1/E3** |

### 4.4 MISSING (required by the method, absent from the inputs)

| id | field | severity | effect |
|---|---|---|---|
| M1 | gas capture efficiency | blocking-for-net | **net emissions not computable** |
| M2 | flare utilisation / hours run | blocking-for-net | nameplate ≠ operating rate |
| M3 | engine hours / load factor | blocking-for-net | same |
| M4 | raw gas CH₄ content | blocking-for-net | no point estimate possible |
| M5 | waste tonnage 2023–2024 | blocking-for-current-year | 2023/24 are extrapolations |
| M6 | composition uncertainty | degrades-confidence | completeness claim blocked |
| M7 | k_j uncertainty | degrades-confidence | completeness claim blocked |
| M8 | site operational status 2023–24 | **could-void-the-result** | if closed, E1 2023/24 is void |

M6 and M7 are **not** treated as zero uncertainty. They are carried as gaps, which is why
`C_completeness` cannot exceed 0.25.

---

## 5 · Results

### 5.1 The chain (tonnage basis 1,557,955 t/yr)

| category | comp % | k_j | W_j t/yr | E_CH₄ t/yr | share |
|---|---|---|---|---|---|
| food | 28.2 | 0.085 | 439,343 | 7,468.8 | 65.8 % |
| pulp/paper | 19.4 | 0.045 | 302,243 | 2,720.2 | 24.0 % |
| textile | 6.2 | 0.045 | 96,593 | 869.3 | 7.7 % |
| wood | 3.7 | 0.025 | 57,644 | 288.2 | 2.5 % |
| garden | 0.0 | 0.065 | 0 | 0.0 | 0.0 % |
| inert | 42.5 | 0 | 662,131 | 0.0 | 0.0 % |
| **total** | **100.0** | **0.03641** | **1,557,955** | **11,346.6** | **100 %** |

### 5.2 Uncertainty — four terms, tonnage dominant

| term | class | rel σ | share of variance |
|---|---|---|---|
| tonnage W | ASSUMPTION A1 | 0.4053 | **84.3 %** |
| F | ASSUMPTION A2 | 0.1154 | 6.8 % |
| DOCf | ASSUMPTION A3 | 0.1154 | 6.8 % |
| MCF | ASSUMPTION A4 | 0.0625 | 2.0 % |
| **combined** | | **0.4414** | 100 % |
| composition, k_j | **MISSING** | — | **not countable** |

Tonnage is modelled as **two separate uncertainties**, deliberately not merged:

- **(a) definitional conflict**, folded into the 1σ above (84 % of variance) — three
  documented claims about what this site receives *now*:
  `1,557,955` (PDD 2011–13) → 1,295 kg/h · `1,825,000` (GE ~5,000 t/d) → 1,517 kg/h ·
  `3,745,265` (PDD §2.1, 10,261 t/d) → 3,114 kg/h. A **2.40× spread**.
- **(b) temporal variability**, *not* folded in, reported as a scenario band — the 1999→2008
  swing is 787,739 → 4,068,058 t/yr, i.e. **655 → 3,382 kg/h, a 5.16× range**. A 14-year
  record shows tonnage here is not stable, so a 2023/24 figure carries an **unquantified**
  drift on top of the 1σ above. The 1999/2008 values are *not* treated as measurements of
  2023/24 and are *not* folded into σ.

### 5.3 tCO₂e — all three GWPs, none is an output in its own right

| GWP₁₀₀ | basis | tCO₂e/yr | tCO₂e/day |
|---|---|---|---|
| **AR6 biogenic 27.0** | current Paris/UNFCCC reporting | **306,358** | 839 |
| AR5 28.0 | transitional convention | 317,704 | 870 |
| AR4 25.0 | the CDM/Kyoto era the PDD and CDM benchmarks sit in | 283,665 | 777 |

Landfill CH₄ is biogenic, hence 27.0 as primary. AR4 is shown because the PDD and the
Carbon Mapper benchmark both live in that era — comparing them requires it.

### 5.4 E1 and E3 are the same number, and that is the finding

```text
E1  waste-type path :  SUM_j W_j k_j F DOCf MCF   -> 11,346.6 t/yr -> 1,295.3 kg/h
E3  activity path    :  4,268.4 t/d x 365 x 0.007283 -> 11,346.6 t/yr -> 1,295.3 kg/h
E3 / E1 = 1.000000000000      rho(E1,E3) = 1.0
```

E3 is an **algebraic rearrangement of E1's inputs**, not a second measurement. Its agreement
is guaranteed by construction and carries **zero evidential weight**. §5's non-negotiable
clause is therefore not merely satisfied but maximally loaded here.

### 5.5 E2 contributes nothing

Documented infrastructure exists; **zero operating data accompanies it.** M1–M4 are all
missing. E2 is `available = FALSE`. It is not zero, and the engine is unit-tested to refuse
to let a null row drag a mean toward zero.

**Diagnostic bound (not an estimate, excluded from E1/E3 and from reconciliation):**

```text
flare 6,000 Nm3/h, pure-CH4 assumption   ->  37,445 t CH4/yr
flare 6,000 Nm3/h, raw-LFG assumption    ->  20,396 t CH4/yr
Jenbacher 1 MW at 40% eff, 8760 h/yr    ->   1,577 t CH4/yr
gross generation (E1)                    ->  11,347 t CH4/yr
raw-LFG flare nameplate / generation = 1.80x
```

**The flare's nameplate exceeds total methane generated under both gas assumptions.** So
6,000 Nm³/h is a rating, not an operating rate, and no destruction credit may be taken from
it. That is precisely why M1/M2 are blocking.

---

## 6 · The 2023/2024 extrapolation

No documented tonnage exists for either output year. CDM verified data ends 18/11/2019.

| year | basis | t/yr | E_CH₄ t/yr | kg/h | flag |
|---|---|---|---|---|---|
| 1999 | reported | 787,739 | 5,737 | 655 | within CDM period |
| 2008 | reported | 4,068,058 | 29,628 | 3,382 | within CDM period |
| 2013 | reported | 1,557,955 | 11,347 | 1,295 | within CDM period |
| 2013 | PDD §2.1 | 3,745,265 | 27,277 | 3,114 | **conflicting source** |
| 2013 | GE (2013) | 1,825,000 | 13,292 | 1,517 | **conflicting source** |
| 2023 | extrapolation | 1,557,955 | 11,347 | 1,295 | **EXTRAPOLATION** |
| 2024 | extrapolation | 1,557,955 | 11,347 | 1,295 | **EXTRAPOLATION** |

Both rows carry `basis = EXTRAPOLATION` in `e1_series.csv`. They are **not modelled as
growth** — the last documented figure is held flat because inventing a trend from two
endpoints 14 years apart would be fabrication.

### 6.1 The structural contradiction, stated plainly

The site is documented as **both**:

- *"unmanaged, depth > 5 m"* — the **only** condition under which IPCC assigns MCF = 0.8, and
- equipped with gas collection, a 6,000 Nm³/h flare and a 1 MW Jenbacher set commissioned
  January 2013.

MCF = 0.8 is a **generation-side** factor. Using it to obtain an emission-to-atmosphere
figure at a site with collection hardware would be wrong. Therefore:

> **E1 is published as a gross GENERATION inventory. The gross→net step is left explicitly
> uncomputed, because capture efficiency is missing and cannot be invented.**

This is not resolved by choosing a different MCF. No capture or destruction efficiency is
documented, so no value can be justified.

**M8 remains live:** open item O-1 records only a news snippet that Dubai closes landfills by
end-2027 and "five sites already shut". If Al Qusais stopped receiving waste before 2023, the
2023/2024 rows are **void, not merely extrapolated.**

---

## 7 · Reconciliation engine

### 7.1 Merge, with the correlation the spec forbids omitting

```text
y_hat   = 1,295.3 kg CH4/h
sigma_y =   571.7 kg CH4/h   (44 % relative)   covariance matrix INCLUDED, rho(E1,E3)=1.0
naive sigma_y if E1,E3 wrongly treated as independent : 404.2 kg/h
  -> ignoring rho returns only 70.7 % of the true sigma_y (understates by 1.414x)
covariance rank = 1 of 2 contributing rows  ->  1 INDEPENDENT observation
```

`σ_ŷ` is computed as `aᵀ S a` with `aᵢ = wᵢ/Σw` over the **full covariance matrix** `S`, so
correlation enters exactly rather than as a fudge factor. The rank check is what exposes the
real structure: **two contributing rows, one piece of information.**

### 7.2 χ²/dof is degenerate, and must not be read as agreement

```text
chi2/dof = 0.0000  (dof 1)
DEGENERATE - covariance is rank-deficient (rank 1 < 2). These rows are not independent
observations, so chi2/dof cannot be read as agreement. A value near 0 here means the
inputs are algebraically dependent, NOT that they corroborate each other.
```

Reported because §5 requires it. **A naive reader would score this as a perfect fit. It is
the opposite.**

### 7.3 Confidence

```text
C_agreement      0.2500   UNTESTABLE - one independent source, so no pair of independent
                            measurements can be compared. Floored, NOT scored perfect.
C_completeness   0.2500   min(coverage 2/5 = 0.40, input completeness 0.25 with 6 of 8
                            registered gaps blocking or voiding)
C_independence   0.2000   1 independent source of 5 slots; rho=1 rows counted once

raw   23.21 %
caps  75 % (no E5)  and  60 % (only two evidences contribute)   BOTH ACTIVE
FINAL 23.21 %       binding: the 60 % cap is not the constraint - the raw score is
sensitivity: even assuming PERFECT agreement, raw reaches only 36.8 %, still under 60 %
```

**The conclusion does not depend on the agreement floor I chose.** The binding constraint is
structural (one source), not arithmetic.

### 7.4 R₄

```text
R4 = 0.80 x 0.5586 x 0.25 x 0.20 x 1.0 = 0.02235
  reliability    0.80   validated historically to 2019; not 1.0 - validation stops 6 yr early
  uncertainty    0.5586 = 1 - rel sigma
  completeness   0.25   6 of 8 gaps blocking or voiding
  independence   0.20   1 independent source of 5
  baseline       1.0    stated constant, cannot reduce the product
```

---

## 8 · E4 supplies no usable value, and that does not validate the bottom-up estimate

```text
E4 = DETECTED, NOT QUANTIFIED.
Plume: yes, in-AOI, wind-aligned (S2-D4 corrected, POC_SPEC 14.5).
Flux : 2,917.6 +/- 2,037.1 kg/h  ->  95% CI [0, 6,910]  ->  not distinguishable from zero.
Engine received available = FALSE and produced NO value for the slot.
```

The engine received `available = FALSE` and produced **no value for it**. The withdrawn
4,742 and 2,918 kg/h figures appear **nowhere** in `s3_e1_chain.py`, `s3_reconcile.py`, or any
S3 output file — they are not used as facility measurements anywhere.

> **Corrected 2026-10-03 (S2-D4).** This section originally read *"E4 is null / no plume
> detected"*. That was **false**: S2's AOI containment test carried a 1,594 m latitude-anchor
> defect, so the qualifying detection was wrongly placed outside the facility. Corrected, E4 is a
> **detection of uninformative magnitude**. The conclusion of §8.1 is unchanged, and now rests on
> stronger grounds — see §8.1.

### 8.1 The satellite result does **not** validate the bottom-up estimate

> *(Corrected.)* The original reasoning was: *a non-detection is consistent with a true emission
> that was diluted, advected outside the AOI, sub-threshold, or below sensor resolution.*
>
> The corrected reasoning is stronger: **the detection exists, and it still cannot corroborate
> anything.** `F = 2,917.6 ± 2,037.1 kg/h` has a 95 % interval of **[0, 6,910]** — it is
> indistinguishable from zero (z = 1.43) *and* consistent with E1 (z = +0.77). An observation
> whose interval spans zero, the bottom-up value, and three times that value has **no power to
> prefer among them.** It supplies **no corroboration in either direction** and must never be
> reported as agreement.
>
> What it *does* provide is a **one-sided 95 % upper bound of ≈ 6,910 kg/h**. E1's central value
> (1,295) and S3's high tonnage case (3,114) both sit inside it, so the satellite neither confirms
> nor refutes the bottom-up estimate.

Recorded as `does_not_validate_bottom_up: true` in the JSON.

### 8.2 What can and cannot be reconciled

```text
pair      reconcilable?  verdict
E1-E2     no              E2 has no value; the engine refuses to impute one
E1-E3     YES             TAUTOLOGY, NOT CORROBORATION. rho=1. Agreement guaranteed by
                          construction, zero evidential weight.
E1-E4     no              E4 is null; no satellite number exists to merge
E1-E5     no              E5 unavailable at this facility
E2..E5    no              as above
```

**Exactly one pair is "reconcilable" and it is vacuous.** The honest statement of this stage:

> **Nothing has been reconciled.** E1 and E3 are one model counted twice. E4 is null. E5 does
> not exist. The engine is proven to work; it has nothing to work on.

---

## 9 · Engine verification — 10/10 unit tests

Sentinel values only; none is facility data; none enters any output file.

```text
PASS  2 uncorrelated rows -> sigma/sqrt(2)
PASS  2 rows rho=1 -> sigma exactly (spec's non-negotiable)
PASS  ignoring rho returns only 1/sqrt(2) of the true sigma_y
PASS  rho=1 covariance is rank-deficient -> effective n = 1
PASS  2 rows rho=0.5 -> sigma*sqrt((1+rho)/2) = sigma*sqrt(0.75)
PASS  unequal sigma -> correct weighted mean
PASS  all rows unavailable -> y_hat is None, not 0
PASS  all rows unavailable -> no zero substituted
PASS  null row dropped, survivor unaffected
PASS  a null row cannot bias y_hat toward zero
```

The engine **refuses to run** if any test fails (`SystemExit` before producing output).

The last three are the direct tests of your requirement 9: a null evidence row cannot become
a number, and cannot become a zero.

**Independent reproduction.** E1, σ_ŷ, confidence and R₄ were recomputed on a fresh code path
with no import of either script: 11,346.5863 t/yr, 1,295.2724 kg/h, 571.6830 kg/h,
23.2079 %, 0.022346 — agreement to every printed digit.

---

## 10 · Answers

**E1 value.** 11,346.6 t CH₄/yr = **1,295.3 ± 571.7 kg CH₄/h** (44 % relative), AR6
**306,358 tCO₂e/yr**. Gross **generation**, extrapolated from the 2011–13 tonnage.

**E2 inputs.** Infrastructure only, no operating data: >20 km piping · 22 m wells · flare
6,000 Nm³/h · 1 MW Jenbacher · Jan 2013. Capture efficiency, utilisation, run hours and gas
CH₄ content all **missing** → E2 `available = FALSE`, contributing nothing, **not zero**.

**E3 Bottom-Up result.** 11,346.6 t CH₄/yr = 1,295.3 kg/h — **identical to E1 because it is
the same arithmetic rearranged** (ρ = 1.0). It is not independent confirmation.

**Uncertainty.** 44 % relative, four terms, 84 % of the variance from the tonnage conflict
(2.40× documented spread). Two further gaps (composition precision, k_j range) have **no
derivable σ** and are carried as gaps rather than as zero. An additional unquantified
temporal drift is admitted from the 5.16× historical band.

**Missing fields.** M1–M8. Four blocking-for-net, one blocking-for-current-year, two
degrading-confidence, one **could-void-the-result** (M8 site operational status).

**Methodology.** IPCC 2006 Vol.5 Ch.3 FOD as parameterised by the PDD:
`E = Σ_j W_j k_j F DOCf MCF`. Converted with AR6 biogenic GWP 27.0 (AR5/AR4 also reported).
Uncertainty by first-order quadrature on four documented/derived terms.

**What can be reconciled.** Nothing of substance. E1≡E3 is a tautology. Every other pair is
unavailable.

**What cannot be reconciled.** E1 vs E4 (null); E1 vs E5 (absent); gross vs net (capture
efficiency missing); tonnage across sources (2.40× conflict); 2023/24 vs any documented year
(10–13 yr extrapolation, possibly void under M8).

**Verdict.** **`PASS`** — the chain, the provenance tagging, the uncertainty propagation, the
extrapolation flags, the engine and its null-handling are all built, tested and reproducible.

**What `PASS` does not mean.** It does **not** mean the estimate is good. It means the stage's
deliverable was produced correctly. The confidence score of **23.21 %**, not the 1,295 kg/h, is
the honest headline: this is a well-documented single-source model with a 2.4× tonnage conflict,
extrapolated a decade past its last verified data point, with net emissions not computable at
all.

---

## 11 · Handover to S4

```text
data/recon/s3_reconciliation.json   y_hat, sigma_y, chi2/dof, confidence, R4, evidence, tests
data/e1/evidence_rows.csv           5 slots with status/rung/tier/source/verify/caveat
```

S4 must carry forward:

1. **E4 supplies no usable value.** Never a zero, never an imputed value. *(Was "E4 = null" —
   corrected at S4/S2-D4: it is a **detection** whose flux is not distinguishable from zero, and it
   carries a 95 % upper bound of ≈ 6,910 kg/h.)*
2. **ρ(E1,E3) = 1.0** in any weighted merge. E3 is not a second vote.
3. **The 60 % cap is active** alongside the 75 % no-E5 cap. Both remain in force.
4. **Gross generation only.** Any net-emissions or reduction figure is blocked on M1–M4.
5. **M8 could void the 2023/2024 rows.** Resolving the site's operational status is the single
   highest-value open item this stage produced.
6. **Cross-source wind spread** into `σ_ŷ` remains outstanding for the S4 sensitivity sweep
   (carried from S2; moot while E4 is null, but required before Experiment C).
