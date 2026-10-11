#!/usr/bin/env python
"""
S7 (plan) / S8 (spec) -- ENVIRONMENTAL ASSET REGISTRY.
=======================================================

Two ORTHOGONAL axes.  Conflating them is the single most common way a prototype
like this starts lying, so they are separate fields with separate validators:

    readiness :  estimated  ->  verified      (how good is the EVIDENCE)
    lifecycle:  draft -> issued -> transferred -> retired  (bookkeeping state)

An asset can be `issued` and still `estimated`.  An asset can be `retired` and
still `verified`.  Neither axis implies the other.

HARD RULES ENFORRED
-------------------
  * `readiness = verified` is reachable ONLY with an independent verification whose
    `effect_detected` is true.  A self-report can never do it.
  * The word `certified` is not a reachable value.  There is no certified rung in
    this PoC and the validator rejects the state if it ever appears.
  * `tradable` is ALWAYS False and `price` is ALWAYS null.  There is no code path
    that sets either, and the registry refuses to load a record that has them set.
  * `trees_observed` propagates from the registry as null and stays null.
  * Surplus is a demonstration metric, not inventory.  It is an obligation gap.
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from s5_core import illustrative  # noqa: E402

from rootpath import repo_root
ROOT = repo_root()
D_REG = os.path.join(ROOT, "data", "s6", "tree_registry.json")
S2V = os.path.join(ROOT, "data", "s7", "sentinel2_verification.json")
OUT_DIR = os.path.join(ROOT, "data", "s7")
OUT = os.path.join(OUT_DIR, "asset_registry.json")

READINESS = ("estimated", "verified")
LIFECYCLE = ("draft", "issued", "transferred", "retired")
BANNED_STATE = "certified"          # unreachable in this PoC


def load(p: str) -> dict:
    with open(p, encoding="utf-8") as f:
        return json.load(f)


# ============================================================================
def validate_asset(a: dict) -> None:
    """Refuse to emit anything that breaks a hard rule. Raises on violation."""
    if a["readiness"] not in READINESS:
        raise ValueError(f"{a['asset_id']}: bad readiness {a['readiness']!r}")
    if a["state"] not in LIFECYCLE:
        raise ValueError(f"{a['asset_id']}: bad lifecycle {a['state']!r}")
    if a["state"] == BANNED_STATE or a["readiness"] == BANNED_STATE:
        raise ValueError(f"{a['asset_id']}: the state 'certified' does not exist in this PoC")
    if a["tradable"] is not False:
        raise ValueError(f"{a['asset_id']}: tradable must be False; no financial instrument exists")
    if a["price"] is not None:
        raise ValueError(f"{a['asset_id']}: price must be null; this is not a market")
    if a["trees_observed"] is not None:
        raise ValueError(f"{a['asset_id']}: trees_observed must stay null; 10 m imagery "
                         "cannot count trees and any value would be fabricated")
    if a["rung"] not in (0, 1, 2, 3, 4):
        raise ValueError(f"{a['asset_id']}: rung must be 0..4")
    for k in ("tier", "confidence", "provenance"):
        if k not in a:
            raise ValueError(f"{a['asset_id']}: missing mandatory field {k}")
    if not a["provenance"]:
        raise ValueError(f"{a['asset_id']}: empty provenance")


def readiness_for(row: dict, ver_result: dict) -> tuple[str, str, Optional[str]]:
    """
    readiness is EARNED, never assigned.

      verified  requires an independent check with effect_detected == True
      estimated  everything else, including NOT_COMPUTABLE and 'no change'
    """
    v = ver_result or {}
    st = v.get("status")
    if st == "COMPUTED" and v.get("effect_detected") is True:
        return "verified", ("independent Sentinel-2 difference-in-differences detected "
                            "vegetation change relative to a matched control"), v.get("verification_id_ref")
    if st == "COMPUTED":
        return ("estimated",
                "independent check RAN and found NO significant change, so the claim is "
                "unsupported; it stays at the floor", None)
    if st == "NOT_COMPUTABLE":
        return ("estimated",
                f"independent check NOT_COMPUTABLE ({v.get('reason')}); the claim is "
                "unverified, so it cannot advance", None)
    return ("estimated",
            f"no independent check for this site ({row.get('verification_status')}); "
            "unverified claims cannot advance", None)


def asset_id_for(project_id: str, site_id: str) -> str:
    """
    Deterministic id.  Must NOT use hash() -- Python string hashing is salted per
    process, so the same project would get a different id on every run and the
    provenance chain would break.
    """
    import hashlib
    d = hashlib.sha256(f"{project_id}|{site_id}".encode()).hexdigest()
    return f"ENV-{d[:6].upper()}"


def build(reg: dict, s2v: dict) -> dict:
    ver_res = (s2v.get("ver_project") or {}).get("result", {}) or {}
    assets = []
    for row in reg["rows"]:
        readiness, why, _ = readiness_for(row, ver_res if row["site_id"] == "SITE-A" else {})
        required = row["trees_required"]
        claimed = row["trees_registered_planted"]
        surplus = max(0, required - claimed) if readiness == "estimated" else max(0, required - claimed)
        a = {
            "asset_id": asset_id_for(row["project_id"], row["site_id"]),
            "project_id": row["project_id"],
            "site_id": row["site_id"],
            "owner_id": row["company_id"],
            "ngo_id": row.get("ngo_id"),
            "location": row["location"],
            # --- the two orthogonal axes -------------------------------------
            "readiness": readiness,
            "readiness_reason": why,
            "state": "draft",
            "state_reason": ("issued requires a named holder and a logged issuance event; "
                             "no issuance has occurred in this PoC"),
            # Unified human-readable status for the display layer. Derived, never
            # an independent axis -- readiness and state remain authoritative.
            "status": f"{readiness} / draft",
            # --- evidence ------------------------------------------------------
            "trees_target": required,
            "trees_claimed": claimed,
            "trees_observed": None,
            "trees_observed_reason": row["trees_observed_reason"],
            "verification_status": row["verification_status"],
            "verification_detail": row["verification_detail"],
            "surplus_trees": surplus,
            "surplus_meaning": ("illustrative obligation gap: trees still required by REST-001 but "
                                "not registered as planted. It is NOT available inventory and NOT "
                                "a deliverable asset."),
            # --- the financial prohibitions -----------------------------------
            "tradable": False,
            "tradable_reason": ("no financial instrument exists in this PoC; there is no market, "
                                "no settlement and no transfer of value"),
            "price": None,
            "price_currency": None,
            "monetary_fields": "ALL NULL / SIMULATED. No price is produced anywhere in this system.",
            "no_certification": True,
            # --- mandatory wrapper --------------------------------------------
            "tier": "illustrative" if readiness == "estimated" else "derived",
            "rung": 1,
            "rung_label": row["rung_label"],
            "confidence": None,
            "confidence_reason": ("no confidence is defensible for an illustrative obligation "
                                  "derived from a self-reported claim"),
            "assumption_id": row["assumption_id"],
            "provenance": {
                "required": "data/s6/restoration_plan.json required_trees (scenario REST-001)",
                "claimed": row["provenance"]["claim"],
                "independent_check": row["provenance"]["independent_check"],
                "chain": ["s4_reconcile", "s5_reduce", "s6_restore", "s6_registry",
                          "s7_sentinel2", "s7_asset_registry"],
            },
        }
        validate_asset(a)
        assets.append(a)

    return {
        "module": "s7_asset_registry",
        "spec_stage": "S8 (Asset registry half)",
        "plan_stage": "S7",
        "two_axes": {
            "readiness": list(READINESS),
            "lifecycle": list(LIFECYCLE),
            "orthogonality_note": ("readiness and lifecycle are independent. An issued asset can be "
                                   "estimated; a retired asset can be verified. Neither implies "
                                   "the other."),
            "banned_state": BANNED_STATE,
            "banned_state_reason": ("no certification body, standard or process exists in this PoC, "
                                    "so the state is not merely unset -- it is undefined"),
        },
        "readiness_gate": {
            "rule": "readiness = verified requires an independent verification with effect_detected = true",
            "self_report_can_advance_readiness": False,
            "verification_result_seen": {
                "status": ver_res.get("status"),
                "effect_detected": ver_res.get("effect_detected"),
                "claim": ver_res.get("claim"),
                "reason": ver_res.get("reason"),
            },
        },
        "assets": assets,
        "n_assets": len(assets),
        "lifecycle_events": [],
        "refusals": [
            {"refused": "set readiness = verified on a self-reported planting figure",
             "because": "readiness is evidence-gated; RUNG-1 claims cannot advance it",
             "evidence": "data/s6/tree_registry.json rung=1"},
            {"refused": "populate trees_observed",
             "because": "no method in this PoC can count trees from 10 m Sentinel-2 pixels",
             "evidence": "validate_asset() raises on any non-null trees_observed"},
            {"refused": "attach a price or mark an asset tradable",
             "because": "no financial instrument, market or settlement exists in this PoC",
             "evidence": "validate_asset() raises on tradable=True or price != null"},
            {"refused": "introduce a certified state",
             "because": "no certification body, standard or process exists",
             "evidence": f"banned_state = {BANNED_STATE!r}, rejected by validate_asset()"},
            {"refused": "present surplus as sellable inventory",
             "because": "surplus is an obligation gap, not a deliverable",
             "evidence": "surplus_meaning on every asset"},
        ],
    }


def lifecycle_transitions() -> list[dict]:
    """The state machine, declared.  Nothing executes a transition yet."""
    def t(a, b, pre):
        return {"from": a, "to": b, "precondition": pre, "executed": False}
    return [
        t("draft", "issued", "named holder + logged issuance event + readiness set"),
        t("issued", "transferred", "a transfer event between two named holders, both logged"),
        t("transferred", "retired", "retirement event with reason"),
        t("issued", "retired", "retirement event with reason"),
        t("draft", "retired", "withdrawal before issuance"),
    ]


def main() -> None:
    reg = load(D_REG)
    s2v = load(S2V) if os.path.exists(S2V) else {}
    out = build(reg, s2v)
    out["lifecycle_transitions_declared"] = lifecycle_transitions()

    os.makedirs(OUT_DIR, exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, default=str)

    print("=" * 78)
    print("S7 ENVIRONMENTAL ASSET REGISTRY  (spec stage S8)")
    print("=" * 78)
    vr = out["readiness_gate"]["verification_result_seen"]
    print(f"  independent check seen : status={vr.get('status')} "
          f"effect_detected={vr.get('effect_detected')}")
    verdict = (vr.get("claim") if vr.get("status") == "COMPUTED"
               else f"NOT_COMPUTABLE -- {vr.get('reason')}")
    print(f"  verdict                : {verdict}")
    print(f"  => readiness floor     : no independent positive result, so no asset can advance")
    print()
    print(f"  {'asset':<12}{'project':<16}{'readiness':<12}{'state':<10}"
          f"{'target':>9}{'claimed':>9}{'surplus':>9}{'tradable':>9}")
    print("  " + "-" * 88)
    for a in out["assets"]:
        print(f"  {a['asset_id']:<12}{a['project_id']:<16}{a['readiness']:<12}{a['state']:<10}"
              f"{a['trees_target']:>9,}{a['trees_claimed']:>9,}{a['surplus_trees']:>9,}"
              f"{str(a['tradable']):>9}")
    print()
    print(f"  banned state           : {out['two_axes']['banned_state']!r} (undefined, not just unset)")
    print(f"  price fields           : {out['assets'][0]['monetary_fields']}")
    print(f"  refusals logged        : {len(out['refusals'])}")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()