# The scientific pipeline

Fourteen Python modules. This directory owns every scientific decision in EcoBrain:
the thresholds, the equations, the assumptions, and the answers. The C# application
under `app/` reads what these write and displays it. It does not re-derive anything.

That separation is the whole design. If the tree count were computed in C# there
would be two implementations of a scientific claim, they would eventually disagree,
and nothing would say which one was right. So the tree count is computed once, here,
written to `data/s6/restoration_plan.json`, and read by everyone.

---

## Layout

| Path | Role |
|---|---|
| `rootpath.py` | Resolves the repository root by walking up for `data/` and `scientific/`. |
| `make_contracts.py` | Emits `contracts/artifact_contracts.json` — the manifest the C# store verifies against. |
| `s5_core/acceptance.py` | AT-01 … AT-12. Writes `data/qa/acceptance_results.json`. |
| `s5_core/` | Shared S5 machinery: the action catalogue and the residual algebra. |
| `s2_fetch_plm.py` … `s7_asset_registry.py` | Stages S2 through S7, in order. |

`data/` stays at the repository root rather than moving in here. Nine of the S2/S3/S4
scripts hard-code an absolute `ROOT`, so they already resolve there, and relocating it
would have bought tidiness at the cost of a change to code that already works.

---

## Running one stage

Every stage is standalone and re-runnable:

```
cd scientific
python s7_sentinel2.py
```

Stages read their inputs from `data/` and write to `data/<stage>/`. Nothing is
mutated in place. The only shared state between stages is a file on disk, which is
what makes each one independently checkable.

S7 is the slow stage at around 35 s, because it reads a disk-cached `.npz` from
`data/sentinel2/` rather than re-downloading. The first run took about 909 s.

To regenerate everything, run the stages in numeric order, then refresh the contract
manifest, run the acceptance suite and build the .NET solution:

```
python s1_h5_inspect.py
python s2_fetch_plm.py
python s2_emit_criteria.py
python s2_e4_chain.py
python s3_e1_chain.py
python s3_reconcile.py
python s4_reconcile.py
python s4_aoi_reaudit.py
python s4_e4_discriminating_power.py
python s5_reduce.py
python s6_restore.py
python s7_sentinel2.py
python s7_asset_registry.py
python make_contracts.py            # → contracts/artifact_contracts.json
python -m s5_core.acceptance        # → data/qa/acceptance_results.json
dotnet build app\EcoBrain.sln
```

(The former `run/regenerate-artifacts.ps1`, which automated exactly this order, was
removed during repo cleanup. Every stage is standalone: if an input is missing it fails
loudly rather than guessing, so a wrong order surfaces immediately.)

---

## What each stage is allowed to decide

S0–S4 measure and attribute. S5 reduces. S6 restores. S7 verifies against independent
imagery and registers what exists.

The discipline throughout: **a stage that cannot compute something records that it
cannot, with a reason.** Not a placeholder, not an interpolation, not a default.

Concretely, and these are all load-bearing:

- `trees_observed` is `null` in every artifact and will stay so. Sentinel-2 L2A
  resolves 10 m canopy, not stems. There is no counting method, so there is no number.
- `satellite_attribution` is `null` in S4 — a plume was detected but not measured. In
  S5 the same key is a string. Two types under one name; the DTOs on both sides keep
  them apart rather than coercing.
- The marketplace carries no price and no tradable flag, because nothing here is a
  tradeable instrument and calling one that would be a category error, not a rounding
  difference.
- `readiness = verified` is unreachable in this PoC. It requires an independent check
  with a real positive result, and the honest NDVI result on bare desert is
  `NO_DETECTABLE_CHANGE`. That is the correct finding, so it stands.

---

## The thresholds, and why they are not being changed

`MAX_CLOUD = 8.0`, `MIN_CLEAR_FRACTION = 0.90`, `MIN_SCENES = 3`, `MAX_SCENES = 10`,
`NDVI_CLIP = (0.02, 0.85)`, `EFFECT_MIN = 0.01`, `ALPHA = 0.05`.

These were fixed before the first NDVI value was computed, and the artifact records
both facts as booleans (`thresholds_pre_registered`,
`thresholds_unchanged_since_run1`) so a reviewer does not have to take the claim on
trust.

Run 1 produced zero valid pixels. That was a code defect — the raster read window was
computed from the WGS84 bounding box and applied against a projected transform — and
it was fixed without touching a threshold. Worth being explicit about, because the
honest move and the convenient move coincide here only by accident of the order in
which the bug was found.

The effect rule requires **both** `p < alpha` **and** `|DiD| > 0.01`.

That second condition is the finding. The facility verification returns
`p = 8.31e-37` with `DiD = −0.002656`. Astronomically significant, operationally
meaningless. The significance is an artifact of sample size: 33,971 valid 10 m pixels
resolve a drift of 0.0027 that means nothing for a landfill. A p-value-only rule
would have announced vegetation change on sand. Sample size, not threshold choice, was
the governing trap.

---

## Where assumptions live

`data/s6/assumption_ledger.json` is the **only** home for every human-chosen
afforestation number: the sequestration rate, the service life, the survival rate,
the canopy area. Nothing else may hold them.

This is enforced rather than merely intended. `SourceScanTests.AT03_NoSequestration
RateIsHardCodedAnywhere` reads the ledger, then scans every `.cs` file in `app/src`
for a numeric literal equal to any of those values or to any pre-registered
threshold, and fails if it finds one. The display copy cannot quietly become the
source.

`RequiredTrees` is explicitly flagged `is_carbon_accounting: false` and
`is_adjustable_scenario_output: true` in the artifact. It is a scenario for sizing a
planting programme, not a claim about removed carbon.

---

## The contract manifest

`make_contracts.py` walks every artifact and records the type of every leaf, which
leaves are null, and a SHA-256 per file. The C# `FileArtifactStore` verifies against
it on startup, so a renamed key fails loudly instead of deserialising to a default.

Two lists in it mean different things and must not be conflated:

- **`nullable_keys`** pins leaf *names* that were honest nulls at some earlier run
  (`p_value`, `ndvi_mean`, …) whether or not they hold a value now. Used for
  type-drift tolerance.
- **`null_leaves`** lists only what is null at generation time. This is the frozen
  promise. `VerifyStillNull` enforces it: populating one of these means a stage began
  manufacturing a number, and it requires a deliberate regeneration with the evidence
  recorded.

Conflating them once produced fourteen false drift reports on the first run of the
check — the pinned name `p_value` legitimately holds `8.31e-37` now that the raster
read is fixed. A check that cries wolf is a check that gets deleted.

---

## Known limitations

- **Nine scripts hard-code `ROOT`.** `s2_fetch_plm.py`, the S3 and S4 stages, and
  others set `ROOT = r"C:\Users\DELL\Desktop\hakathon"` absolutely. They work on
  this machine and would break on another. Left as they are: the alternative was
  editing code that produces frozen, verified outputs, which is a worse trade than a
  known portability limit. Six files that were `__file__`-relative were converted to
  `rootpath.repo_root()`.
- **`earthsearch.aws.element84.com` does not resolve on this host.** Planetary
  Computer STAC does. DNS here is intermittently flaky and needed retries.
- **Python is 3.10.0rc2.** An RC. It works. It is not a thing to build a project on,
  and it is recorded here so nobody has to rediscover that.
- **No Earthdata credentials.** `EMITL2BCH4PLM.002` and Tanager cannot be fetched, so
  CTX-V is undiscovered and Experiment A has not been run. See the blocked items in
  `POC_SPEC.md`.
- **Earth Engine is unavailable**, which is why the Sentinel-2 path is rasterio and
  STAC rather than EE.

---

## One more thing

The 8,100-tree planting claim in `tree_registry.json` is party-reported and
**explicitly unsupported by imagery** — 8,100 trees at RUNG-1, against a requirement of
34,346 to deliver. The claim is shown, not hidden, because hiding it would make the
gap look smaller than it is and would misrepresent where the gap comes from.

The honest state of this facility is: a detected plume, an unresolved reconciliation,
a partial residual, a planting claim the satellites cannot see, and no measurable
vegetation change. Every screen in the app says so.
