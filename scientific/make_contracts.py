#!/usr/bin/env python
"""
CONTRACT MANIFEST GENERATOR
===========================

Emits `contracts/artifact_contracts.json`: the declared, machine-checked contract
between the Python scientific pipeline (producer) and the C#/.NET application
(consumer).

Why this file exists
--------------------
The two halves of this system are written in different languages by different
stages of the project and communicate only through files on disk.  Nothing in
C# can see a Python type error.  The failure mode without a manifest is silent:
a renamed key deserialises to `default`, the UI renders `0` or `undefined`, and
the number on screen stops being the number that was computed.  A null that has
been laundered into a zero is precisely the failure this whole project is built
to prevent, so the coupling is made explicit and enforced instead.

What it records per artifact
----------------------------
    producer            the script that writes it
    stage               which stage of POC_SPEC.md it belongs to
    required_keys       must all be present, at any depth
    key_types           every leaf key -> JSON type, so type drift is visible
    nullable_keys       leaves that are legitimately null (the interesting ones)
    sha256 / bytes      exact fingerprint of the file as generated

`nullable_keys` is the field that matters most.  Every entry is a place where
the honest answer is "we do not know" -- a satellite flux that was never
quantified, a tree count no method can produce, a price that must never exist.
The manifest pins those as *expected* null so that a future edit which quietly
populates one is reported as drift rather than absorbed.

Run:  python -W ignore scientific/make_contracts.py
"""

from __future__ import annotations

import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rootpath import repo_root  # noqa: E402

ROOT = repo_root()
OUT = os.path.join(ROOT, "contracts", "artifact_contracts.json")

# artifact relpath -> (producing script, POC_SPEC stage, human role)
CATALOGUE = {
    "data/recon/s3_reconciliation.json":      ("s3_reconcile.py",            "S3",
        "Bottom-Up CH4 series from real CDM PDD inputs, AR6 gross tCO2e"),
    "data/recon/s4_reconciliation.json":      ("s4_reconcile.py",            "S4",
        "Canonical state: y-hat, sigma, reconciliation verdict, confidence, R4"),
    "data/recon/s4_e4_discriminating_power.json": ("s4_e4_discriminating_power.py", "S4",
        "T1/T2/T3 discriminating-power tests that overturned the E4 null"),
    "data/e1/evidence_rows.csv":              ("s3_e1_chain.py",             "S3",
        "Evidence register: five slots, tier, rung, availability"),
    "data/e1/e1_series.csv":                  ("s3_e1_chain.py",             "S3",
        "Annual E1 series, both withdrawn tonnage cases"),
    "data/e1/pdd_inputs.json":                ("s3_e1_chain.py",             "S3",
        "Verbatim CDM PDD project inputs with provenance"),
    "data/e4/e4_attribution_reaudit.json":    ("s4_aoi_reaudit.py",          "S4",
        "Per-granule AOI re-audit; 796 m north correction"),
    "data/s5/s5_reduction.json":              ("s5_reduce.py",               "S5",
        "Reduction decision, action catalogue, three residual variants"),
    "data/s6/assumption_ledger.json":         ("s6_restore.py",              "S6",
        "THE ONLY home for every human-chosen afforestation number"),
    "data/s6/restoration_plan.json":          ("s6_restore.py",              "S6",
        "required_trees scenario, sites, projects"),
    "data/s6/tree_registry.json":             ("s6_restore.py",              "S6",
        "Party-reported planting claims; trees_observed permanently null"),
    "data/s7/sentinel2_verification.json":    ("s7_sentinel2.py",            "S7",
        "Sentinel-2 NDVI difference-in-differences for both verifications"),
    "data/s7/asset_registry.json":            ("s7_asset_registry.py",       "S7",
        "Environmental asset registry: readiness and lifecycle, two axes"),
    "data/qa/acceptance_results.json":        ("s5_core/acceptance.py",      "QA",
        "AT-01..AT-12 verdicts on the final outputs"),
}

# Leaves whose honest value is null. Pinned so that populating one is drift.
EXPECTED_NULL_HINTS = (
    "value_kg_per_h", "satellite_attribution", "trees_observed", "trees_verified",
    "price", "price_currency", "funding_amount", "funding_currency",
    "delta_ndvi_did", "effect_size_cohen_d", "p_value", "ndvi_mean",
)


def json_type(v) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, (int, float)):
        return "number"
    if isinstance(v, str):
        return "string"
    if isinstance(v, list):
        return "array"
    if isinstance(v, dict):
        return "object"
    return type(v).__name__


def walk(v, path: str, types: dict, nullable: list, nulls: list, depth: int = 0) -> None:
    """Record the type of every leaf. Recurses through objects and one array level.

    Two null-related lists are produced, and they mean different things:

    `nullable` -- every leaf whose *name* is in EXPECTED_NULL_HINTS, whether or not
        it currently holds a value. These are the leaves that were honest nulls at
        some earlier run: `p_value` was null when the raster read window was broken,
        and is a real number now. The pin survives so that a *future* edit that
        quietly nulls one of these is reported as drift.

    `nulls` -- only the leaves whose value is null at generation time. This is the
        list the C# side treats as a frozen promise: populating one of these is the
        thing that must require a deliberate regeneration.

    Collapsing the two made `VerifyStillNull` report a false drift for every
    pinned-name leaf that had legitimately acquired a value, which is precisely
    the noise that would train a reviewer to ignore the check.
    """
    if depth > 4:
        return
    if isinstance(v, dict):
        for k, sub in v.items():
            walk(sub, f"{path}.{k}" if path else k, types, nullable, nulls, depth + 1)
    elif isinstance(v, list):
        types[path] = "array"
        if v and isinstance(v[0], (dict, list)):
            walk(v[0], f"{path}[]", types, nullable, nulls, depth + 1)
    else:
        t = json_type(v)
        types[path] = t
        leaf = path.split(".")[-1].replace("[]", "")
        if t == "null":
            nulls.append(path)
        if t == "null" or leaf in EXPECTED_NULL_HINTS:
            nullable.append(path)


def sha256_of(p: str) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    arts: dict = {}
    missing: list[str] = []
    for rel, (producer, stage, role) in CATALOGUE.items():
        p = os.path.join(ROOT, rel.replace("/", os.sep))
        if not os.path.exists(p):
            missing.append(rel)
            continue
        if rel.endswith(".json"):
            with open(p, encoding="utf-8") as f:
                d = json.load(f)
            types: dict = {}
            nullable: list = []
            nulls: list = []
            walk(d, "", types, nullable, nulls)
            entry = {
                "producer": producer,
                "stage": stage,
                "role": role,
                "media_type": "application/json",
                "top_level_keys": sorted(d.keys()),
                "key_types": dict(sorted(types.items())),
                "nullable_keys": sorted(set(nullable)),
                "null_leaves": sorted(set(nulls)),
            }
        else:  # CSV -- header is the contract
            with open(p, encoding="utf-8", newline="") as f:
                header = f.readline().strip()
            entry = {
                "producer": producer,
                "stage": stage,
                "role": role,
                "media_type": "text/csv",
                "columns": [c.strip() for c in header.split(",")],
            }
        entry["bytes"] = os.path.getsize(p)
        entry["sha256"] = sha256_of(p)
        arts[rel] = entry

    doc = {
        "contract_version": "1.0.0",
        "target_framework": "net8.0",
        "generated_by": "scientific/make_contracts.py",
        "repo_root_relative": True,
        "policy": {
            "consumer": "EcoBrain.Infrastructure FileArtifactStore",
            "on_missing_required_key": "refuse to serve; report the key",
            "on_type_drift": "report as drift; nullable widening (number->null) is allowed",
            "on_hash_change": "recorded and displayed as provenance; not fatal, because "
                              "re-running the pipeline legitimately changes the hash",
            "on_null_leaf_populated": "refuse to serve. A leaf listed in null_leaves was "
                                      "null when this manifest was generated; filling one "
                                      "means a stage began manufacturing a number, so it "
                                      "must be a deliberate regeneration with the evidence "
                                      "recorded, never a side effect.",
            "nullable_keys_vs_null_leaves":
                "nullable_keys pins leaf NAMES that were honest nulls at some earlier run "
                "(p_value, ndvi_mean, ...), whether or not they hold a value now. "
                "null_leaves lists only what is null at generation time. The C# side "
                "checks the latter; conflating them produced false drift reports on "
                "every pinned name that had legitimately acquired a value.",
            "consumer_may_recompute": False,
            "rationale": "C# composes and displays. It never re-derives a scientific value.",
        },
        "artifact_count": len(arts),
        "artifacts": arts,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=2)

    print(f"wrote {OUT}")
    print(f"  artifacts contracted : {len(arts)}")
    if missing:
        print(f"  MISSING ({len(missing)}) -- run the producing stage first:")
        for m in missing:
            print(f"     - {m}")
    print()
    print(f"  {'artifact':<52}{'stage':<6}{'keys':>6}{'nullable':>10}")
    for rel, e in sorted(arts.items()):
        nk = len(e.get("key_types", e.get("columns", [])))
        nn = len(e.get("nullable_keys", []))
        print(f"  {rel:<52}{e['stage']:<6}{nk:>6}{nn:>10}")
    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())