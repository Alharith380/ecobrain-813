#!/usr/bin/env python
"""
S6 (plan) / S7 (spec) -- RESTORATION PLAN + TREE / PROJECT REGISTRY.
=====================================================================

Chain position
--------------
    partial residual  ->  restoration scenario  ->  required trees
                      ->  project locations      ->  registry

WHAT IS AND IS NOT A CALCULATION HERE
--------------------------------------
`required_trees` IS the output of a declared scenario assumption that a human chose
and can change.  It is NOT carbon accounting:

    required_trees = residual_tco2e_yr / (tCO2e_per_tree_yr x service_years)

Every factor on the right-hand side lives in `data/s6/assumption_ledger.json` and
nowhere else.  Engine code contains NO numeric literal for any of them -- this is
acceptance test AT-03, and it is what makes the scenario adjustable: change the
ledger, re-run, the tree count moves, and the provenance chain records that it moved.

HARD RULES ENFORCED
-------------------
  * `trees_observed` is NEVER set.  10 m Sentinel-2 cannot resolve a tree.  A
    registry that filled it would be fabricating a measurement.  AT-04 tests it.
  * `planted_trees` is RUNG-1 party-reported, tier `reported` -- never `measured`.
  * `certified` never appears as a reachable state.  The word is not used.
  * A project with no independent verification CANNOT reach readiness `verified`.
"""

from __future__ import annotations

import json
import math
import os
import sys
from typing import Any, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from s5_core import ev, illustrative, reported  # noqa: E402

from rootpath import repo_root
ROOT = repo_root()
LEDGER = os.path.join(ROOT, "data", "s6", "assumption_ledger.json")
S5 = os.path.join(ROOT, "data", "s5", "s5_reduction.json")
S2V = os.path.join(ROOT, "data", "s7", "sentinel2_verification.json")
OUT_DIR = os.path.join(ROOT, "data", "s6")
OUT_PLAN = os.path.join(OUT_DIR, "restoration_plan.json")
OUT_REG = os.path.join(OUT_DIR, "tree_registry.json")

PROJECT_ID = "UAE-REST-001"
COMPANY_ID = "COMP-A"
COMPANY_NAME = "COMP-A (anonymised Al Qusais site operator)"
SITE_A_ID = "SITE-A"

# Declared project geography.  REAL coordinates so the Sentinel-2 check is real.
# The planting is illustrative -- it did not happen.
SITES = [
    {"site_id": "SITE-A", "name": "Al Ain north parcel",
     "bbox_wgs84": [55.7300, 24.1300, 55.7500, 24.1500],
     "control_bbox_wgs84": [55.6900, 24.1300, 55.7100, 24.1500],
     "area_m2": 250000.0,
     "land_state": "bare desert, illustrative"},
    {"site_id": "SITE-B", "name": "Al Ain south parcel",
     "bbox_wgs84": [55.7250, 24.1000, 55.7450, 24.1200],
     "control_bbox_wgs84": [55.6850, 24.1000, 55.7050, 24.1200],
     "area_m2": 190000.0,
     "land_state": "bare desert, illustrative"},
]


def load(p: str) -> dict:
    if not os.path.exists(p):
        raise SystemExit(f"missing input: {p}")
    with open(p, encoding="utf-8") as f:
        return json.load(f)


# ============================================================================
def required_trees(residual_tco2e: float, rest: dict, red6: dict) -> dict:
    """
    required_trees = residual / (rate x years)

    Every operand comes from the ledger. Nothing is hard-coded here.
    """
    rate = rest["sequestration_tco2e_per_tree_yr"]
    years = rest["assumed_service_years"]
    surv = rest["survival_rate_at_reporting"]
    canopy = rest["canopy_area_m2_at_maturity"]
    denom = rate * years
    if denom <= 0:
        raise SystemExit("ledger produces a non-positive denominator")
    gross_need = residual_tco2e / denom
    # survival is applied so the scenario is honest about mortality
    planted_need = gross_need / surv
    return {
        "formula": "required_trees = residual_tco2e_yr / (sequestration_tco2e_per_tree_yr * assumed_service_years), divided by survival_rate_at_reporting",
        "is_carbon_accounting": False,
        "is_adjustable_scenario_output": True,
        "inputs": {
            "residual_tco2e_yr": residual_tco2e,
            "sequestration_tco2e_per_tree_yr": rate,
            "assumed_service_years": years,
            "survival_rate_at_reporting": surv,
            "denominator_tco2e_per_tree": denom,
        },
        "trees_to_deliver_removal": int(math.ceil(gross_need)),
        "trees_to_plant": int(math.ceil(planted_need)),
        "mortality_allowance_trees": int(math.ceil(planted_need - gross_need)),
        "sensitivity": {
            k: int(math.ceil((residual_tco2e / (v * years)) / surv))
            for k, v in rest["sensitivity_tco2e_per_tree_yr"].items()
        },
        "sensitivity_note": ("required_trees ranges over the ledger's declared sensitivity band. "
                             "That spread IS the uncertainty; it is not averaged away."),
        "canopy_area_m2_at_maturity": canopy,
        "land_required_m2_at_full_survival":
            int(math.ceil(gross_need * canopy)),
        "provenance": {
            "rate": "data/s6/assumption_ledger.json REST-001.sequestration_tco2e_per_tree_yr",
            "years": "data/s6/assumption_ledger.json REST-001.assumed_service_years",
            "survival": "data/s6/assumption_ledger.json REST-001.survival_rate_at_reporting",
            "residual": "data/s5/s5_reduction.json residual.variants.partial (the basis variant)",
        },
        "caveat": ("ILLUSTRATIVE. Changing REST-001 in the ledger changes this number. It is a "
                   "scenario, not a result, and not an offset."),
    }


def obligation_gap(trees_required: int, planted: int) -> dict:
    """RED-006: linear demonstration convention, not a regulatory obligation."""
    return {
        "gap_trees": max(trees_required - planted, 0),
        "overplanted_trees": max(planted - trees_required, 0),
        "definition": "required minus registered-planted, floored at zero",
        "assumption_id": "RED-006",
        "status": "illustrative",
        "rung": 0,
        "caveat": ("This is an illustrative demonstration convention. It is NOT a legal or "
                   "regulatory obligation and no obligation scheme was consulted."),
    }


# ============================================================================
def build_plan(ledger: dict, s5: dict, s2v: dict, basis_key: str) -> dict:
    rest = ledger["REST-001"]
    red6 = ledger["RED-006"]
    res = s5["residual"]
    partial = res["variants"][basis_key]["residual_tco2e_yr"]

    rt = required_trees(partial, rest, red6)
    per_tree = red6["residual_tco2e_per_tree"]

    projects = []
    total_area = sum(s["area_m2"] for s in SITES)
    shares = [s["area_m2"] / total_area for s in SITES]
    allocs = [rt["trees_to_plant"] * sh for sh in shares]

    # Apportion the recorded total so the site counts are exhaustive. Largest
    # remainder (Hamilton): take each site's floor, then hand the deficit to the
    # largest fractional parts.
    #
    # Ceiling each share independently cannot do this. sum(ceil(x_i)) > ceil(sum(x_i))
    # whenever at least two shares are fractional, and here both are: 27,877.840909
    # and 21,187.159091 sum to exactly 49,065, yet two ceilings made the registry
    # record 49,066. The plan then published trees_to_plant = 49,065 beside rows that
    # summed to 49,066 -- one tree present in no scenario, contradicting its own
    # artifact. The rule registered in POC_SPEC.md 14.7.2 governs the vertical chain
    # (deliver -> plant -> mortality, each ceil'd from the unrounded ratio, which
    # this leaves exactly as documented at 14,720 vs 14,719); it does not authorise a
    # horizontal split that fails to add up, because that case was never contemplated.
    #
    # The total is never recomputed here. rt["trees_to_plant"] is read as-is, so no
    # threshold, assumption or figure in the chain moves -- only how many whole trees
    # each site's share is rounded to.
    floors = [int(math.floor(a)) for a in allocs]
    deficit = int(rt["trees_to_plant"]) - sum(floors)
    for i in sorted(range(len(allocs)),
                    key=lambda i: allocs[i] - floors[i], reverse=True)[:deficit]:
        floors[i] += 1

    for i, s in enumerate(SITES):
        share = shares[i]
        alloc = floors[i]
        projects.append({
            "project_id": PROJECT_ID if i == 0 else f"{PROJECT_ID}-{chr(65 + i)}",
            "site_id": s["site_id"],
            "site_name": s["name"],
            "company_id": COMPANY_ID,
            "ngo_id": None,
            "location": {"bbox_wgs84": s["bbox_wgs84"], "area_m2": s["area_m2"],
                         "land_state": s["land_state"]},
            "control_location": {"bbox_wgs84": s["control_bbox_wgs84"],
                                 "role": "non-project control for difference-in-differences"},
            "scenario_id": rest["scenario_id"],
            "assumption_id": rest["assumption_id"],
            "trees_required": alloc,
            "allocation_rule": (f"area-proportional share of the site total ({share:.4f}); "
                                "apportioned by largest remainder so the site counts sum "
                                "to trees_to_plant"),
            "species": rest["species"],
            "planting_date": None,
            "status": "planned",
            "status_reason": ("No planting has occurred. The planting in this registry is "
                              "COMP-A's illustrative claim, and the land state is bare desert."),
            "monitoring_dates": [],
            "verification_evidence": [],
            "rung": 0,
            "rung_label": "RUNG-0 assertion -- a plan, not an observation",
        })

    # attach the real Sentinel-2 verification result, whatever it is
    ver = s2v.get("ver_project", {})
    r = ver.get("result", {}) if isinstance(ver, dict) else {}
    for p in projects:
        if p["site_id"] == SITE_A_ID:
            p["verification"] = {
                "verification_id": ver.get("verification_id"),
                "status": r.get("status"),
                "claim": r.get("claim"),
                "effect_detected": r.get("effect_detected"),
                "data_source": ver.get("data_source"),
                "resolution_m": ver.get("resolution_m"),
            }

    return {
        "module": "s6_restore",
        "spec_stage": "S7 (Restoration plan half)",
        "plan_stage": "S6",
        "company": {
            "company_id": COMPANY_ID,
            "display_name": COMPANY_NAME,
            "is_anonymised": True,
            "why_anonymised": ledger["COMP-A"]["why_anonymised"],
            "facility_bbox_wgs84": [55.42462, 25.27194, 55.44539, 25.28628],
        },
        "residual_in": {
            "basis_variant": basis_key,
            "residual_tco2e_yr": partial,
            "is_net": False,
            "net_status": res["net_status"],
            "net_blocked_on": res["net_blocked_on"],
            "comparison_only": {
                k: v["residual_tco2e_yr"] for k, v in res["variants"].items()
                if not v["is_basis"]},
            "note": ("The partial residual is the computational basis. The other two variants are "
                     "reported for comparison and are not used to size the project."),
        },
        "scenario": {
            "scenario_id": rest["scenario_id"],
            "assumption_id": rest["assumption_id"],
            "status": rest["status"],
            "rung": rest["rung"],
            "statement": rest["statement"],
            "species": rest["species"],
            "why_illustrative": rest["why_illustrative"],
            "adjustable": True,
            "edit_to_change": "edit data/s6/assumption_ledger.json REST-001 and re-run s6_restore.py",
        },
        "required_trees": rt,
        "obligation_gap_basis": {
            "residual_tco2e_per_tree": per_tree,
            "assumption_id": red6["assumption_id"],
            "status": red6["status"],
            "statement": red6["statement"],
            "why_illustrative": red6["why_illustrative"],
        },
        "sites": SITES,
        "projects": projects,
        "rung": 0,
        "rung_label": "RUNG-0 assertion -- required_trees is a scenario output, not a result",
        "confidence": None,
        "confidence_reason": "no confidence is defensible for an illustrative scenario output",
        "provenance": {
            "ledger": "data/s6/assumption_ledger.json",
            "residual": "data/s5/s5_reduction.json",
            "verification": "data/s7/sentinel2_verification.json",
        },
    }


def build_registry(plan: dict, s2v: dict, basis_key: str) -> dict:
    """
    The registry.  `planted_trees` is a CLAIM. `trees_observed` does not exist as a
    value -- it is permanently null, because no method in this PoC can count trees
    from 10 m imagery.
    """
    comp = plan["company"]
    ver = s2v.get("ver_project", {}).get("result", {})

    # Illustrative self-reported planting.  Deliberately partial, so the gap is
    # non-zero and the marketplace has something honest to show.
    claims = {
        "SITE-A": {"planted_trees": 5200, "claim_date": "2024-03-15",
                   "claimant": COMPANY_ID, "method": "self-reported site log"},
        "SITE-B": {"planted_trees": 2900, "claim_date": "2024-04-02",
                   "claimant": COMPANY_ID, "method": "self-reported site log"},
    }

    rows = []
    for p in plan["projects"]:
        c = claims.get(p["site_id"], {"planted_trees": 0, "claim_date": None,
                                      "claimant": None, "method": None})
        planted = c["planted_trees"]
        gap = obligation_gap(p["trees_required"], planted)
        vres = ver if p["site_id"] == SITE_A_ID else None

        # registry-reported verification: does the independent check support it?
        if vres is None:
            vstatus, vdetail = "NOT_RUN", "no independent check for this site"
        elif vres.get("status") != "COMPUTED":
            vstatus = "NOT_COMPUTABLE"
            vdetail = vres.get("reason")
        elif vres.get("effect_detected"):
            vstatus = "vegetation_change_detected"
            vdetail = ("independent Sentinel-2 difference-in-differences shows vegetation "
                       "change relative to control")
        else:
            vstatus = "no_change_detected"
            vdetail = ("independent Sentinel-2 check found NO significant vegetation change "
                       "relative to control. The planting claim is not supported by imagery.")

        rows.append({
            "registry_id": f"TREEREG-{p['project_id']}",
            "project_id": p["project_id"],
            "company_id": comp["company_id"],
            "site_id": p["site_id"],
            "location": p["location"],
            "scenario_id": p["scenario_id"],
            "assumption_id": p["assumption_id"],
            "trees_required": p["trees_required"],
            "trees_registered_planted": planted,
            "trees_registered_planted_evidence": reported(
                planted,
                f"COMP-A self-reported site log dated {c['claim_date']}; "
                "no independent party has checked it",
                [f"claimed by {c['claimant']} via {c['method']}"]).to_dict(),
            "trees_observed": None,
            "trees_observed_reason": (
                "PERMANENTLY NULL. No method available in this PoC can count individual trees: "
                "Sentinel-2 L2A resolves 10 m pixels, which observe canopy and shrub cover. "
                "Any value here would be fabricated."),
            "verification_status": vstatus,
            "verification_detail": vdetail,
            "obligation_gap": gap,
            "status": p["status"],
            "rung": 1,
            "rung_label": "RUNG-1 party-reported -- the planted figure is a claim",
            "confidence": None,
            "provenance": {
                "plan": "data/s6/restoration_plan.json",
                "claim": "COMP-A self-report (illustrative)",
                "independent_check": "data/s7/sentinel2_verification.json ver_project",
            },
        })

    return {
        "module": "s6_registry",
        "spec_stage": "S7 (Tree registry half)",
        "plan_stage": "S6",
        "registry_kind": "tree_and_project_registry",
        "hard_rule": "trees_observed is null in every row and no code path can set it.",
        "projects": plan["projects"],
        "rows": rows,
        "totals": {
            "trees_required": sum(r["trees_required"] for r in rows),
            "trees_registered_planted": sum(r["trees_registered_planted"] for r in rows),
            "trees_observed": None,
            "gap_trees": sum(r["obligation_gap"]["gap_trees"] for r in rows),
        },
        "rung": 1,
        "rung_label": "RUNG-1 party-reported -- the registry records claims, not observations",
        "confidence": None,
        "provenance": {"plan": "data/s6/restoration_plan.json",
                       "verification": "data/s7/sentinel2_verification.json"},
    }


def main() -> None:
    ledger = load(LEDGER)
    s5 = load(S5)
    s2v = load(S2V) if os.path.exists(S2V) else {
        "ver_project": {"verification_id": "VER-PROJECT",
                        "result": {"status": "NOT_COMPUTABLE",
                                   "reason": "sentinel2 module has not been run"}}}
    basis_key = s5["residual"]["basis_variant"]

    plan = build_plan(ledger, s5, s2v, basis_key)
    reg = build_registry(plan, s2v, basis_key)

    os.makedirs(OUT_DIR, exist_ok=True)
    with open(OUT_PLAN, "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2, default=str)
    with open(OUT_REG, "w", encoding="utf-8") as f:
        json.dump(reg, f, indent=2, default=str)

    # ---- report -------------------------------------------------------------
    rt = plan["required_trees"]
    print("=" * 78)
    print("S6 RESTORE  (spec stage S7)")
    print("=" * 78)
    print(f"  company            : {plan['company']['display_name']}  (anonymised)")
    print(f"  residual basis     : {plan['residual_in']['basis_variant']} = "
          f"{plan['residual_in']['residual_tco2e_yr']:,.0f} tCO2e/yr   net={plan['residual_in']['is_net']}")
    print(f"  comparison only    : " + ", ".join(
        f"{k}={v:,.0f}" for k, v in plan["residual_in"]["comparison_only"].items()))
    print()
    print(f"  scenario           : {plan['scenario']['scenario_id']}  [{plan['scenario']['status']}]")
    print(f"  formula            : {rt['formula']}")
    print()
    print(f"  rate               : {rt['inputs']['sequestration_tco2e_per_tree_yr']} tCO2e/tree/yr"
          f"  x  {rt['inputs']['assumed_service_years']} yr"
          f"  / survival {rt['inputs']['survival_rate_at_reporting']}")
    print(f"  trees_to_deliver   : {rt['trees_to_deliver_removal']:>10,}")
    print(f"  trees_to_plant     : {rt['trees_to_plant']:>10,}   (+{rt['mortality_allowance_trees']:,} mortality)")
    print(f"  sensitivity        : " + "  ".join(f"{k}={v:,}" for k, v in rt["sensitivity"].items()))
    print(f"  land required      : {rt['land_required_m2_at_full_survival']/10000:>10,.1f} ha at maturity")
    print()
    print(f"  {'site':<8}{'required':>10}{'claimed':>10}{'gap':>10}  {'verification':<26}")
    print("  " + "-" * 66)
    for r in reg["rows"]:
        print(f"  {r['site_id']:<8}{r['trees_required']:>10,}{r['trees_registered_planted']:>10,}"
              f"{r['obligation_gap']['gap_trees']:>10,}  {r['verification_status']:<26}")
    print()
    t = reg["totals"]
    print(f"  TOTAL required     : {t['trees_required']:>10,}")
    print(f"  TOTAL claimed      : {t['trees_registered_planted']:>10,}   (RUNG-1 self-reported)")
    print(f"  TOTAL observed     : {str(t['trees_observed']):>10}   <- permanently null, by rule")
    print(f"  TOTAL gap          : {t['gap_trees']:>10,}")
    print()
    print(f"wrote {OUT_PLAN}")
    print(f"wrote {OUT_REG}")


if __name__ == "__main__":
    main()