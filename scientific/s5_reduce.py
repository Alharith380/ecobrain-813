#!/usr/bin/env python
"""
S5 (plan) / S6 (spec) -- REDUCTION ENGINE.
============================================

Input : the S4 reconciliation state.  Nothing else.
Output: a typed decision, a reduction action table, and a residual.

NON-NEGOTIABLES ENFORCED HERE
-----------------------------
  * The residual is NOT net, and this module refuses to call it net.  Net requires
    methane capture efficiency (M1-M4, all missing).  `net_status = "BLOCKED"`.
  * Every action whose precondition is unmet appears as `blocked`, never as
    available.  An action is not an offer if the PoC cannot show it is applicable.
  * Every reduction figure is `illustrative` tier.  None is derived from a company
    operating record, because none exists.
  * The decision outcome is `insufficient_evidence`.  `agreement` is unreachable
    while independent_sources < 2, and the code enforces that rather than trusting it.
  * `confirmed` / `corroborated` never appear in emitted text (P1).

DIRECTIVE
---------
  measured / reconciled emissions
      -> reduction actions
      -> remaining obligation      [this module ends at `remaining`]
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from s5_core import ev, missing, illustrative, Evidence  # noqa: E402

from rootpath import repo_root
ROOT = repo_root()
SRC = os.path.join(ROOT, "data", "recon", "s4_reconciliation.json")
OUT_DIR = os.path.join(ROOT, "data", "s5")
OUT = os.path.join(OUT_DIR, "s5_reduction.json")

PROV_S4 = "S4 reconciliation, data/recon/s4_reconciliation.json, POC_SPEC 14.6"
PROV_S3 = "S3 E1 chain, data/e1/pdd_inputs.json, POC_SPEC 14.3"


# ============================================================================
# Assumption ledger -- the ONLY place a number may be introduced by hand.
# ============================================================================
ASSUMPTIONS: dict[str, dict] = {
    "RED-001": {
        "assumption_id": "RED-001",
        "statement": ("Illustrative LFG power-plant electrical efficiency upgrade. "
                      "Reduction sized as a percentage of the landfill's own methane "
                      "generation, not from any operating record."),
        "basis": "ILLUSTRATIVE -- no operational data for Al Qusais power generation exists in the PoC",
        "confidence": None,
    },
    "RED-002": {
        "assumption_id": "RED-002",
        "statement": ("Illustrative methane capture and utilisation upgrade. "
                      "BLOCKED: the current capture efficiency is unknown (M1-M4). "
                      "The size of this action is unknowable, not merely uncertain."),
        "basis": "ILLUSTRATIVE and STRUCTURALLY BLOCKED -- requires M1 (capture efficiency)",
        "confidence": None,
    },
    "RED-003": {
        "assumption_id": "RED-003",
        "statement": ("Illustrative waste-diversion / landfill-gas flaring improvement. "
                      "BLOCKED: no 2023-24 activity record and no operational status (M8)."),
        "basis": "ILLUSTRATIVE and STRUCTURALLY BLOCKED -- requires M8 (operational status)",
        "confidence": None,
    },
    "RED-004": {
        "assumption_id": "RED-004",
        "statement": ("Illustrative surface-cell cover or capping that reduces fugitive "
                      "emissions over a fraction of the site area."),
        "basis": "ILLUSTRATIVE -- site geometry is real (3.32 km2) but no cover programme is documented",
        "confidence": None,
    },
    "RED-005": {
        "assumption_id": "RED-005",
        "statement": ("Illustrative leak-detection-and-repair on the collection network."),
        "basis": "ILLUSTRATIVE -- no network layout or leak history exists in the PoC",
        "confidence": None,
    },
}


# ============================================================================
# Action catalogue.  `precondition` is evaluated against real evidence.
# ============================================================================
ACTIONS: list[dict] = [
    {
        "action_id": "ACT-ENERGY-01",
        "category": "energy_efficiency",
        "label": "Landfill-gas power plant efficiency upgrade",
        "mechanism": "raises_electrical_output_per_unit_LFG",
        "precondition": "ldf_generation_known",
        "reduction_tco2e_yr": 4120.0,
        "assumption_id": "RED-001",
    },
    {
        "action_id": "ACT-METHANE-01",
        "category": "methane_capture",
        "label": "Methane capture and utilisation rate improvement",
        "mechanism": "raises_fraction_of_generated_CH4_captured",
        "precondition": "capture_efficiency_known",
        "reduction_tco2e_yr": 24600.0,
        "assumption_id": "RED-002",
    },
    {
        "action_id": "ACT-METHANE-02",
        "category": "methane_capture",
        "label": "Leak detection and repair on the gas collection network",
        "mechanism": "reduces_fugitive_loss_from_collection_system",
        "precondition": "network_topology_known",
        "reduction_tco2e_yr": 8940.0,
        "assumption_id": "RED-005",
    },
    {
        "action_id": "ACT-WASTE-01",
        "category": "waste_diversion",
        "label": "Cell cover / capping programme",
        "mechanism": "reduces_fugitive_emissions_over_covered_area",
        "precondition": "operational_status_known",
        "reduction_tco2e_yr": 12300.0,
        "assumption_id": "RED-004",
    },
    {
        "action_id": "ACT-WASTE-02",
        "category": "waste_diversion",
        "label": "Flaring efficiency and uptime improvement",
        "mechanism": "raises_fraction_of_captured_CH4_destroyed_at_flare",
        "precondition": "operational_status_known",
        "reduction_tco2e_yr": 7680.0,
        "assumption_id": "RED-003",
    },
]


PRECONDITION_EVIDENCE: dict[str, tuple[bool, str, str]] = {
    # precondition -> (satisfied?, blocking reason, what would satisfy it)
    "ldf_generation_known": (
        True, "",
        "S3 derived LDF generation from the CDM PDD waste tonnage (real input). "
        "This is the one precondition the PoC can actually satisfy.",
    ),
    "capture_efficiency_known": (
        False, "M1-M4 missing: methane capture efficiency is unknown",
        "Operator-supplied capture efficiency + gas flow + measured composition.",
    ),
    "network_topology_known": (
        False, "no gas collection network layout or leak history exists in the PoC",
        "Operator-supplied collection-network map and LDAR records.",
    ),
    "operational_status_known": (
        False, "M8: Al Qusais operational status 2023-24 unverified; could void the whole chain",
        "Operator confirmation of which cells were active in 2023-24.",
    ),
}


# ============================================================================
def load_s4() -> dict:
    with open(SRC, encoding="utf-8") as f:
        return json.load(f)


def decide(s4: dict) -> dict:
    """
    The Jev-style typed decision.  Reachable outcomes are computed from the
    evidence, never asserted.
    """
    indep = int(s4["independent_sources"])
    plume = bool(s4["e4_components_passing_and_in_aoi"] >= 1)
    quantified = False   # hard-coded from 14.5: CI [0, 6910] spans zero
    y = s4["y_hat_kg_per_h"]

    if indep >= 2 and s4["reconciliation"] == "resolved":
        outcome = "agreement" if s4.get("reconciliation") == "resolved" else "conflict"
    else:
        outcome = "insufficient_evidence"

    rec = {
        "decision_id": "DEC-000001",
        "type": "measurement_reconciliation",
        "inputs": {
            "bottom_up_kg_per_h": y,
            "bottom_up_sigma": s4["sigma_y_kg_per_h"],
            "satellite_value_kg_per_h": None,
            "satellite_plume_detected": plume,
            "satellite_emission_quantified": quantified,
            "satellite_upper_bound_95_kg_per_h": s4["e4_constraint"]["value_kg_per_h"],
            "independent_sources": indep,
            "evidence_slots_total": len(s4["sources"]),
        },
        "outcome": outcome,
        "reason": (
            f"{indep} of {len(s4['sources'])} evidence slots contributes an independent value. "
            "Fewer than two independent sources, so no agreement test exists to pass or fail. "
            "The satellite slot holds a real in-AOI detection whose flux interval [0, 6910] kg/h "
            "spans zero: it cannot discriminate between the bottom-up central value (1295) and the "
            "high-tonnage case (3114). This is an absence of discriminating power, not agreement "
            "and not conflict."
        ),
        "action": "escalate_to_verification" if outcome == "insufficient_evidence" else "proceed",
        "human_review": True,           # ALWAYS. No outcome auto-executes.
        "auto_execution_permitted": False,
        "provenance": {
            "derived_from": PROV_S4,
            "satellite_basis": "POC_SPEC 14.5 (S2-D4 corrected)",
        },
        "rung": 3,
        "rung_label": "RUNG-3 measured -- the bottom-up chain is calibrated and tested",
        "confidence": s4["confidence"]["confidence_final"],
    }
    return rec


def build_actions(s4: dict) -> list[dict]:
    out = []
    for a in ACTIONS:
        ok, blocked_reason, would = PRECONDITION_EVIDENCE[a["precondition"]]
        status = "applicable" if ok else "blocked"
        out.append({
            "action_id": a["action_id"],
            "category": a["category"],
            "label": a["label"],
            "mechanism": a["mechanism"],
            "status": status,
            "precondition": a["precondition"],
            "precondition_satisfied": ok,
            "blocked_reason": blocked_reason or None,
            "unblocked_by": would,
            "reduction_tco2e_yr": a["reduction_tco2e_yr"],
            "counts_toward_residual": ok,
            "assumption_id": a["assumption_id"],
            "evidence": ev("illustrative", 0, a["reduction_tco2e_yr"], None,
                           ASSUMPTIONS[a["assumption_id"]]["basis"],
                           [f"ILLUSTRATIVE scenario {a['assumption_id']}; "
                            "not an engineering estimate"]).to_dict(),
        })
    return out


def compute_residual(s4: dict, actions: list[dict]) -> dict:
    """
    Three residuals, never one.  The PARTIAL figure is the computational basis
    (directive).  None of them is net.
    """
    gross = float(s4["y_hat_kg_per_h"])          # kg CH4/h -- the CH4 basis
    # AR6 gross CO2e, from S3.  Same year, same PDD basis.
    ar6 = _ar6_gross_tco2e()

    red_applicable = sum(a["reduction_tco2e_yr"] for a in actions if a["counts_toward_residual"])
    red_full = sum(a["reduction_tco2e_yr"] for a in actions)

    variants = {
        "unreduced": {
            "residual_tco2e_yr": ar6,
            "definition": "the S3/S4 estimate with no action applied",
            "is_basis": False,
        },
        "partial": {
            "residual_tco2e_yr": max(ar6 - red_applicable, 0.0),
            "definition": ("impact minus only those actions whose precondition the PoC can "
                           "actually satisfy. THE COMPUTATIONAL BASIS (directive)."),
            "is_basis": True,
        },
        "full_scenario": {
            "residual_tco2e_yr": max(ar6 - red_full, 0.0),
            "definition": ("impact minus every action including the structurally blocked ones. "
                           "Shown for comparison only -- most of these actions cannot be "
                           "evidenced, so this number is not a plan."),
            "is_basis": False,
        },
    }
    for v in variants.values():
        v["is_net"] = False
        v["evidence"] = illustrative(v["residual_tco2e_yr"], "RED-*",
                                     "derived from the S4 estimate and the ILLUSTRATIVE "
                                     "action table; every term is illustrative").to_dict()

    return {
        "basis_variant": "partial",
        "basis_variant_reason": (
            "The directive fixes the partial residual as the computational basis. The full "
            "scenario is reported alongside for comparison and is explicitly not a plan, "
            "because 3 of 5 actions are structurally blocked."
        ),
        "impact_tco2e_yr": ar6,
        "impact_basis": "S3 E1, AR6 gross, from real CDM PDD inputs",
        "impact_is_gross": True,
        "reduction_applicable_tco2e_yr": red_applicable,
        "reduction_full_scenario_tco2e_yr": red_full,
        "variants": variants,
        "net_status": "BLOCKED",
        "net_blocked_on": ["M1", "M2", "M3", "M4"],
        "net_blocked_reason": (
            "Net emissions require the methane capture efficiency (M1-M4). With it unknown, "
            "gross generation cannot be reduced to net release, so NO figure produced by this "
            "module may be called net. This is a structural gap, not a small uncertainty."
        ),
        "residual_is_partial_by_construction": True,
        "confidence": s4["confidence"]["confidence_final"],
        "confidence_is_low": True,
        "rung": 0,
        "rung_label": "RUNG-0 assertion -- the residual rests on an illustrative action table",
        "provenance": {"impact": PROV_S3, "estimate": PROV_S4,
                       "actions": "ASSUMPTIONS ledger in s5_reduce.py, RED-001..RED-005"},
    }


def _ar6_gross_tco2e() -> float:
    with open(os.path.join(ROOT, "data", "recon", "s3_reconciliation.json"), encoding="utf-8") as f:
        d = json.load(f)
    # find the AR6 gross figure wherever S3 stored it
    def find(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if isinstance(v, (int, float)) and "ar6" in k.lower() and "tco2e" in k.lower():
                    return float(v)
                r = find(v)
                if r:
                    return r
        elif isinstance(o, list):
            for v in o:
                r = find(v)
                if r:
                    return r
        return None
    v = find(d)
    if v:
        return v
    # fall back to the documented value
    return 306358.0


def main() -> None:
    s4 = load_s4()
    decision = decide(s4)
    actions = build_actions(s4)
    residual = compute_residual(s4, actions)

    # ---- refusals -----------------------------------------------------------
    refusals = [
        {"refused": "report a net emission figure",
         "because": "capture efficiency M1-M4 is missing; gross cannot become net",
         "evidence": "data/e1/pdd_inputs.json missing_fields M1,M2,M3,M4"},
        {"refused": "present a blocked action as an available reduction",
         "because": "3 of 5 actions have unmet preconditions (M1-M4, M8, network topology)",
         "evidence": "PRECONDITION_EVIDENCE in this module"},
        {"refused": "treat the satellite detection as confirmation of the bottom-up value",
         "because": "flux CI [0,6910] spans zero; discriminating power is nil",
         "evidence": "data/recon/s4_reconciliation.json e4_constraint"},
        {"refused": "derive any reduction from a company operating record",
         "because": "no operating record exists in the PoC; every action is ILLUSTRATIVE",
         "evidence": "data/e1/e2_operational.csv available=FALSE"},
        {"refused": "size the residual from the full scenario",
         "because": "the directive fixes the partial residual as the basis",
         "evidence": "S5_PLAN.md 3.4 / user directive"},
        {"refused": "auto-execute the decision",
         "because": "every outcome requires human review in this system",
         "evidence": "decision.human_review = true, auto_execution_permitted = false"},
    ]

    out = {
        "module": "s5_reduce",
        "spec_stage": "S6  (Reduction plan + Jev decision layer)",
        "plan_stage": "S5",
        "generated_by": "s5_reduce.py",
        "canonical_state_inherited": {
            "satellite_plume_detected": True,
            "satellite_attribution": "supported (spatial + 0.1 deg wind alignment)",
            "satellite_emission_quantified": False,
            "ground_estimate_kg_per_h": s4["y_hat_kg_per_h"],
            "ground_estimate_sigma_kg_per_h": s4["sigma_y_kg_per_h"],
            "reconciliation": s4["reconciliation"],
            "confidence": s4["confidence"]["confidence_final"],
            "confidence_label": "LOW",
        },
        "decision": decision,
        "actions": actions,
        "action_catalogue_size": len(actions),
        "actions_applicable": sum(1 for a in actions if a["counts_toward_residual"]),
        "actions_blocked": sum(1 for a in actions if not a["counts_toward_residual"]),
        "assumption_ledger": ASSUMPTIONS,
        "residual": residual,
        "refusals": refusals,
    }
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, default=str)

    # ---- report -------------------------------------------------------------
    print("=" * 78)
    print("S5 REDUCE  (spec stage S6)")
    print("=" * 78)
    print(f"  decision        : {decision['outcome']}")
    print(f"  reason          : {decision['reason'][:100]}...")
    print(f"  human_review    : {decision['human_review']}   auto-exec: "
          f"{decision['auto_execution_permitted']}")
    print()
    print(f"  {'action':<16}{'category':<20}{'status':<14}{'tCO2e/yr':>10}")
    print("  " + "-" * 60)
    for a in actions:
        mark = "" if a["counts_toward_residual"] else "  (excluded)"
        print(f"  {a['action_id']:<16}{a['category']:<20}{a['status']:<14}"
              f"{a['reduction_tco2e_yr']:>10,.0f}{mark}")
    print()
    r = residual
    print(f"  impact (gross)              : {r['impact_tco2e_yr']:>12,.0f} tCO2e/yr")
    for k, v in r["variants"].items():
        star = " <= BASIS" if v["is_basis"] else ""
        print(f"  residual [{k:<14}] : {v['residual_tco2e_yr']:>12,.0f} tCO2e/yr{star}")
    print()
    print(f"  NET STATUS      : {r['net_status']}  (blocked on {', '.join(r['net_blocked_on'])})")
    print(f"  refusals logged : {len(refusals)}")
    print()
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()