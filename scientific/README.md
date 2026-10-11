# The scientific pipeline

Fourteen Python modules, and every scientific decision in EcoBrain belongs to
this folder: the thresholds, the equations, the assumptions, the answers. The
C# application in `app/` only reads what is written here and shows it. It
never recalculates anything.

This rule matters more than it sounds. If the tree count were worked out in
C# as well, there would be two implementations of the same claim. Eventually
they would disagree, and nothing would tell you which one was right. So the
tree count is calculated once, saved to `data/s6/restoration_plan.json`, and
everybody reads that file.

## What is in here

`rootpath.py` finds the repository root. `make_contracts.py` writes
`contracts/artifact_contracts.json`, the manifest that the C# store checks
itself against. `s5_core/` holds the shared machinery for S5, including
`acceptance.py`, which runs the twelve acceptance tests AT-01 … AT-12 and
saves the results to `data/qa/acceptance_results.json`. The stage scripts
themselves run from `s2_fetch_plm.py` through `s7_asset_registry.py`.

`data/` stays in the repository root instead of moving in here. Nine of the
S2/S3/S4 scripts contain an absolute `ROOT` path, so they already look there,
and moving things around would mean editing code that works just for the sake
of tidiness.

## Running a stage

Each stage runs on its own and can be re-run whenever you like:

```
cd scientific
python s7_sentinel2.py
```

Stages read their inputs from `data/` and write their outputs to
`data/<stage>/`. Nothing overwrites its own input. The only thing stages
share is a file on disk, and that is exactly what makes each one checkable on
its own.

S7 is the slow one — about 35 seconds, because it reads a cached `.npz` from
`data/sentinel2/` instead of downloading again. The very first run took
around 909 seconds.

To rebuild everything, run the stages in this order, then refresh the
manifest and the acceptance suite, then build the .NET solution:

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
python make_contracts.py            # writes contracts/artifact_contracts.json
python -m s5_core.acceptance        # writes data/qa/acceptance_results.json
dotnet build app\EcoBrain.sln
```

A script that used to do all of this automatically, `run/regenerate-artifacts.ps1`,
was deleted during repo cleanup. If an input is missing, a stage stops with
an error instead of guessing, so running things out of order shows up
immediately.

## What each stage is allowed to decide

S0 to S4 measure and attribute. S5 reduces. S6 restores. S7 checks the result
against independent imagery and records what actually exists.

The rule throughout: **if a stage cannot compute something, it writes down
that it cannot, and says why.** No placeholders, no interpolation, no default
values. Some concrete examples, and all of them matter:

- `trees_observed` is `null` in every artifact and will stay that way.
  Sentinel-2 L2A can see a 10 m canopy, not individual tree trunks. There is
  no method to count trees, so there is no number.
- `satellite_attribution` is `null` in S4 — a plume was detected but never
  measured. In S5 the same key holds a string. Two different types under one
  name; the DTOs on both sides keep them apart instead of forcing them into
  one shape.
- The marketplace shows no price and no tradable flag. Nothing here is a
  tradeable instrument, and calling it one would be a category error, not a
  rounding difference.
- `readiness = verified` cannot be reached in this PoC. It needs an
  independent check with a real positive result, and the honest NDVI result
  on bare desert is `NO_DETECTABLE_CHANGE`. That is the correct finding, so
  it stays.

## The thresholds, and why they are not being changed

`MAX_CLOUD = 8.0`, `MIN_CLEAR_FRACTION = 0.90`, `MIN_SCENES = 3`,
`MAX_SCENES = 10`, `NDVI_CLIP = (0.02, 0.85)`, `EFFECT_MIN = 0.01`,
`ALPHA = 0.05`.

All of these were fixed before the first NDVI value was ever computed, and
the artifact records both facts as booleans (`thresholds_pre_registered`,
`thresholds_unchanged_since_run1`), so a reviewer does not have to take the
claim on trust.

The first run produced zero valid pixels. That was a bug in the code — the
raster read window was calculated from a WGS84 bounding box and applied to a
projected transform — and it was fixed without touching any threshold. Worth
saying out loud: the honest fix and the convenient fix happened to be the
same thing here only because of the order the bug was found in.

The effect rule needs **both** `p < alpha` **and** `|DiD| > 0.01`.

That second condition is the interesting part. The facility verification
comes back with `p = 8.31e-37` and `DiD = -0.002656`. Astronomically
significant, operationally meaningless: 33,971 valid 10 m pixels can resolve
a drift of 0.0027, and that means nothing for a landfill. A rule based on the
p-value alone would have announced vegetation change on sand. The trap was
the sample size, not the threshold.

## Where the assumptions live

`data/s6/assumption_ledger.json` is the only place the human-chosen
afforestation numbers are allowed to be: the sequestration rate, the service
life, the survival rate, the canopy area. Nothing else may hold them.

This is enforced, not just intended. The test
`SourceScanTests.AT03_NoSequestrationRateIsHardCodedAnywhere` reads the
ledger and then scans every `.cs` file in `app/src` for any number equal to
those values or to a pre-registered threshold. If it finds one, the test
fails. The copy used for display cannot quietly turn into the source.

In the artifact, `RequiredTrees` is flagged `is_carbon_accounting: false`
and `is_adjustable_scenario_output: true`. It is a scenario for sizing a
planting programme, not a claim about carbon that has been removed.

## The contract manifest

`make_contracts.py` walks every artifact and records the type of each value,
which values are null, and a SHA-256 for each file. On startup, the C#
`FileArtifactStore` checks everything against this manifest, so a renamed
key fails loudly instead of quietly loading a default value.

The manifest holds two lists that mean different things and must not be
mixed up:

- **`nullable_keys`** pins the *names* of values that were honest nulls in an
  earlier run (`p_value`, `ndvi_mean`, and so on), whether or not they hold a
  value now. This exists to tolerate type drift.
- **`null_leaves`** lists only what was null when the artifact was generated.
  This is a frozen promise. `VerifyStillNull` enforces it: filling one of
  these in means a stage has started manufacturing a number, and that
  requires a deliberate regeneration with the evidence recorded.

Mixing the two up once produced fourteen false drift reports on the first
run — the pinned name `p_value` legitimately holds `8.31e-37` now that the
raster read is fixed. A check that cries wolf is a check that gets deleted.

## Known limitations

- **Nine scripts contain an absolute `ROOT` path.** `s2_fetch_plm.py`, the
  S3 and S4 stages and others set `ROOT = r"C:\Users\DELL\Desktop\hakathon"`.
  They work on this machine and would break on another one. This was left as
  it is: the alternative was editing code that produces frozen, verified
  outputs, which is a worse trade than a known portability limit. Six other
  files that used `__file__`-relative paths were converted to
  `rootpath.repo_root()`.
- **`earthsearch.aws.element84.com` does not resolve on this machine.**
  Planetary Computer STAC does. The DNS here is flaky and needed retries.
- **Python is 3.10.0rc2.** A release candidate. It works, but it is not
  something to build a project on, and it is written down here so nobody has
  to rediscover it.
- **No Earthdata credentials.** `EMITL2BCH4PLM.002` and Tanager cannot be
  fetched, so CTX-V has not been discovered and Experiment A has not run. The
  blocked items are listed in `POC_SPEC.md`.
- **Earth Engine is unavailable**, which is why the Sentinel-2 path uses
  rasterio and STAC instead.

## One more thing

The 8,100-tree planting claim in `tree_registry.json` was reported by the
party making it, and the satellites do not support it: 8,100 trees at
RUNG-1, against a requirement of 34,346 to deliver. The claim is shown, not
hidden — hiding it would make the gap look smaller than it is and would
misrepresent where the gap comes from.

The honest state of this facility is: a detected plume, an unresolved
reconciliation, a partial residual, a planting claim the satellites cannot
see, and no measurable vegetation change. Every screen in the app says so.

