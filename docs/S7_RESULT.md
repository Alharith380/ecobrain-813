# S7 RESULT — Sentinel-2 verification and asset registry

**Stage:** S7 · **Producer:** `scientific/s7_sentinel2.py`, `scientific/s7_asset_registry.py`
**Artifacts:** `data/s7/sentinel2_verification.json`, `data/s7/asset_registry.json`
**Verdict:** `CLOSED` — both verifications returned **`NO_DETECTABLE_CHANGE`**
**Spec:** `POC_SPEC.md` §13 (S7 row), §14.7.3

---

## The result

| | VER-FACILITY | VER-PROJECT |
|---|---|---|
| question | did vegetation change at the landfill itself? | did it change in the project area? |
| status | `COMPUTED` | `COMPUTED` |
| DiD | **−0.002656** | **+0.002877** |
| p-value | **8.31e-37** | **3.63e-57** |
| Cohen's d | −0.0985 | +0.1128 |
| treatment pixels | 29,598 | 40,328 |
| control pixels | 35,177 | 39,994 |
| `effect_detected` | **false** | **false** |
| verdict | `NO_DETECTABLE_CHANGE` | `NO_DETECTABLE_CHANGE` |

Both used the same engine, the same pre-registered thresholds, and real Copernicus
Sentinel-2 L2A imagery via Microsoft Planetary Computer STAC.

---

## Why this is the correct result and not a failure

Al Qusais is a sand landfill in bare desert. The 8,100-tree planting claim in
`tree_registry.json` was made by the operator and has never been corroborated by
imagery — because the planting did not happen. Finding no vegetation change is finding
the truth.

The trap here was not the threshold choice. It was **sample size**.

Both p-values are astronomically small — 8.31e-37 and 3.63e-57 — while both effect
sizes are operationally meaningless: a DiD of 0.0027 in normalised NDVI. With
29,598–40,328 valid 10 m pixels, a drift that small is resolved with enormous
precision, and the significance is an artifact of `n`, not of an important effect.

**A p-value-only rule would have announced vegetation change on a sand landfill.**
That is the single most important thing this stage found.

---

## The pre-registered rule

```text
effect_detected  ⇔  (p_value < alpha)  AND  (|delta_ndvi_did| > effect_min_ndvi)
```

Both conditions. `alpha = 0.05`, `effect_min_ndvi = 0.01`. Both verifications cleared
the first and failed the second, so both return `false`.

The other thresholds, all fixed before the first NDVI value existed:

| | |
|---|---|
| `MAX_CLOUD` | 8.0 % |
| `MIN_CLEAR_FRACTION` | 0.90 |
| `MIN_SCENES` | 3 |
| `MAX_SCENES` | 10 |
| `NDVI_CLIP` | (0.02, 0.85) |
| tile policy | single most-populated MGRS tile per bbox |

The artifact carries `thresholds_pre_registered: true` and
`thresholds_unchanged_since_run1: true` as booleans, so the claim is checkable rather
than asserted. `why_unchanged` states it in the artifact's own words:

> run 1 produced ZERO valid pixel values (every read failed on the
> projected-window bug), so no NDVI result existed when these constants were set.
> They are not adjusted to obtain an outcome.

### Run 1 returned zero valid pixels

The raster read window was computed from the WGS84 bounding box and applied against a
projected transform, so every pixel read failed. This was a **code defect**, fixed
without touching a threshold.

Worth being explicit, because in this case the honest move and the convenient move
happen to coincide — and they only coincide because the bug was found *before* there
was a result that a threshold change could have influenced. Had the buggy run returned
a large effect, the temptation to adjust `EFFECT_MIN` rather than fix the read window
would have been exactly the failure this project exists to avoid.

Two corrections are on the record:

- `CTRL-S1 after` is **0.072097**. An earlier figure of 0.075916 was wrong and is
  retracted.
- `control_selected.before_ndvi` was `None` in the JSON. It was completed from
  `controls_tested` and fixed at source in `s7_sentinel2.py` rather than patched in
  the artifact.

`delta_treatment` and `delta_control` are computed on the **clipped, matched** pixel
subset, so they legitimately differ from the raw composite-mean deltas. Both are now
reported side by side rather than only the convenient one.

---

## What is explicitly not claimed

From `not_claimed`, identical for both verifications:

```text
tree_count_verified · carbon_sequestered_tco2e · certified_any_thing
species_identified · survival_rate
```

Sentinel-2 L2A resolves **10 m canopy**, not stems. It cannot count trees, cannot
attribute species, cannot measure survival, and says nothing about stored carbon. The
verification proves **change**, never **carbon**.

`trees_observed` is `null` in the verification, in every registry row, in both assets,
and in the application. It is not unset — there is no counting method in this PoC, so
there is no number.

---

## Asset registry

Two assets, both at the floor of both axes:

| | `ENV-AD5581` | `ENV-AD868A` |
|---|---|---|
| project | UAE-REST-001 | UAE-REST-001-B |
| `readiness` | `estimated` | `estimated` |
| `lifecycle` | `draft` | `draft` |
| `tradable` | `false` | `false` |
| `price` | `null` | `null` |
| `trees_observed` | `null` | `null` |
| rung | 1 | 1 |

`asset_id` is `sha256(project_id|site_id)[:6]` — derived, not assigned, so an asset
cannot be renamed away from its provenance.

### The two axes are orthogonal

- **`readiness`**: `estimated` → `verified`. How much we trust the claim.
- **`lifecycle`**: `draft` → `issued` → `transferred` → `retired`. What has happened to
  the record.

An asset can be `verified` and still `draft`, or `issued` and still `estimated`. A
single state field would conflate "how much do we know" with "what has been done to
this record", and would make one of them unrepresentable.

### `certified` is undefined, not merely unset

There is no certification body, standard, or process in this PoC. So the state does not
exist. Contrast with `trees_observed`, which exists as a question and is answered
"unknown". The distinction matters: `certified: null` would imply a value could be
supplied later by whoever completes the field.

`certified` appears nowhere as a value. It appears only as the name of the state that is
prohibited. Both `readiness` and `lifecycle` are constrained against it in
`s7_asset_registry.py` and again by guardrail G05 in C#.

### `readiness = verified` is unreachable — correctly

It requires an independent check with a genuine positive result. The honest NDVI result
on bare desert is `NO_DETECTABLE_CHANGE`. No threshold may be changed to manufacture a
pass, and no substitute data may be introduced.

The state is therefore unreachable in this PoC. That is the correct outcome, and the
screens say so rather than hiding the absence.

---

## What remains blocked

**Earthdata OAuth.** `EMITL2BCH4PLM.002` and Tanager need a fresh EDL token for LP DAAC
client `FtSFfbOeuxDcdf4px-elGw`. Without it:

- CTX-V cannot be scored — no POD, no disagreement rate, no IoU, no centroid error.
- Experiment A cannot run.

The extraction half of CTX-V needs no new downloads: granule `_016` (2024-10-22), the
spec's own named parent of a confirmed plume, has a complete ENH/SENS/UNCERT triplet on
disk.

**M8** — the Al Qusais operational status for 2023–24 — could void the entire facility
chain and the S3 output years. Highest-value open item, and it is a records question, not
a data question.

---

## Reproducing

```
cd scientific
python -W ignore s7_sentinel2.py      # ~35 s from the disk-cached .npz
python -W ignore s7_asset_registry.py
python -W ignore make_contracts.py    # refresh contracts/artifact_contracts.json
python -W ignore s5_core/acceptance.py
```

The 35 s depends on `data/sentinel2/` being cached. The first run took 909 s because it
downloaded and reprojected the full scene set.

Verification of this result is in the test suites, not in this document:

```text
Python AT-01 … AT-12        12 / 12 PASS
C# Guardrails.Tests         20 / 20 PASS
```

including `EffectVerdictsAgreeWithThePreRegisteredRule`, which recomputes the
pre-registered rule from the artifact and asserts both verifications fail magnitude
while clearing significance — and
`ScreeningThresholdsAreReadFromTheArtifactAndNotDefaulted`, which exists because a DTO
once read the NDVI clip array as two scalars and displayed `0.0 – 0.0`.
