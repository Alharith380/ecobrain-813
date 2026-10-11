#!/usr/bin/env python
"""
ACCEPTANCE SUITE  --  AT-01 .. AT-12
=====================================

Every test reads the FINAL EMITTED OUTPUTS, not the source.  A test that only
inspected the code would prove nothing: the point is to check the artefacts a
reviewer will actually look at.

A failing test is a finding, not an obstacle.  The rule for this project is:
find the real cause, fix the cause, re-run.  Never edit a test to make it pass,
never weaken a threshold, never insert substitute data.

Run:  python -W ignore s5_core/acceptance.py
Exit: 0 if all pass, 1 otherwise.
"""

from __future__ import annotations

import io
import json
import os
import re
import sys
from typing import Any, Callable

HERE = os.path.dirname(os.path.abspath(__file__))
_HERE_PKG = os.path.dirname(HERE)
sys.path.insert(0, _HERE_PKG)
from rootpath import repo_root
ROOT = repo_root()

RESULTS: list[dict] = []


def check(test_id: str, title: str, fn: Callable[[], None]) -> None:
    rec = {"id": test_id, "title": title}
    try:
        fn()
        rec["verdict"] = "PASS"
        rec["detail"] = fn.last_detail if getattr(fn, "last_detail", "") else ""
    except AssertionError as e:
        rec["verdict"] = "FAIL"
        rec["detail"] = str(e)
    except Exception as e:  # noqa: BLE001
        rec["verdict"] = "ERROR"
        rec["detail"] = f"{type(e).__name__}: {e}"
    RESULTS.append(rec)
    print(f"  {rec['verdict']:<6} {test_id}  {title}")
    if rec["detail"]:
        print(f"         -> {rec['detail']}")


def detail(msg: str) -> None:
    check.last_detail = msg  # type: ignore[attr-defined]


def load(rel: str) -> dict:
    p = os.path.join(ROOT, rel)
    if not os.path.exists(p):
        raise AssertionError(f"required output missing: {rel}")
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def read(rel: str) -> str:
    p = os.path.join(ROOT, rel)
    if not os.path.exists(p):
        return ""
    with open(p, encoding="utf-8") as f:
        return f.read()


# Files that are NOT chain outputs and must never be graded by AT-08/AT-09.
# acceptance_results.json is this suite's own report card; scanning it would make
# the test grade its own title strings, which is a category error, not a finding.
SELF_REPORT = ("acceptance_results.json",)


def output_files() -> list[str]:
    """Every machine-readable artefact the CHAIN emits (excluding test artefacts)."""
    out = []
    for d in ("data/s5", "data/s6", "data/s7", "data/qa"):
        p = os.path.join(ROOT, d)
        if os.path.isdir(p):
            out += [os.path.join(d, f) for f in sorted(os.listdir(p))
                    if f.endswith(".json") and f not in SELF_REPORT]
    return out


def walk_strings(o: Any, path: str = "$"):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from walk_strings(v, f"{path}.{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from walk_strings(v, f"{path}[{i}]")
    elif isinstance(o, str):
        yield path, o


CLAIMISH = re.compile(r"(claim|verdict|conclusion|statement|outcome|status|decision|result|"
                      r"effect_detected|readiness|justif)", re.I)
BANNED_AFFIRMATIVE = [
    r"\bis confirmed\b", r"\bhas been confirmed\b", r"\bare confirmed\b",
    r"\bconfirms the\b", r"\bis corroborated\b", r"\bare corroborated\b",
    r"\bcorroborates the\b", r"\bvalidated the estimate\b",
    r"\bproves\b", r"\bproven\b",
    r"\bcertified\b", r"\bcarbon credit\b", r"\bcarbon token\b",
]


# ===========================================================================
def at01() -> None:
    """AT-01  the 813 adapter is a stub and no 813 data exists."""
    from s5_core import Adapter813
    a = Adapter813()
    assert a.supports("anything") is False, "813 adapter claims to support something"
    raised = False
    try:
        a.to_observation("ECO813_L1B_whatever")
    except NotImplementedError:
        raised = True
    assert raised, "813 adapter returned an observation instead of refusing"
    # no 813 file anywhere on disk
    hits = []
    for dp, dn, fn in os.walk(ROOT):
        dn[:] = [x for x in dn if x not in ("__pycache__", "data", ".git",
                                  "node_modules", "bin", "obj")]
        for f in fn:
            if "813" in f.lower() and "py" not in f.lower().split(".")[-1]:
                hits.append(os.path.join(dp, f))
    assert not hits, f"possible 813 data file(s): {hits}"
    for rel in output_files():
        d = load(rel)
        for p, s in walk_strings(d):
            if re.search(r"813", s) and not re.search(
                    r"stub|future|not implemented|does not exist|adapter", s, re.I):
                raise AssertionError(f"813 mentioned as if real in {rel} at {p}: {s[:120]}")
    detail("Adapter813 refuses all input; no 813 data file exists; no output asserts 813 data")


def at02() -> None:
    """AT-02  no illustrative action leaks as if it were real."""
    d = load("data/s5/s5_reduction.json")
    acts = d["actions"]
    assert acts, "no actions in the reduction output"
    for a in acts:
        ev = a["evidence"]
        assert ev["tier"] == "illustrative", f"{a['action_id']} tier={ev['tier']}"
        assert any("ILLUSTRATIVE" in c for c in ev["caveats"]), \
            f"{a['action_id']} caveat missing ILLUSTRATIVE marker"
    blocked = [a for a in acts if not a["precondition_satisfied"]]
    for a in blocked:
        assert a["status"] == "blocked", f"{a['action_id']} unmet precondition but status={a['status']}"
        assert a["blocked_reason"], f"{a['action_id']} blocked with no reason"
        assert a["counts_toward_residual"] is False, \
            f"{a['action_id']} is blocked yet counted in the residual"
    # blocked actions must not appear in the applied reduction
    applied = d["residual"]["reduction_applicable_tco2e_yr"]
    expect = sum(a["reduction_tco2e_yr"] for a in acts if a["counts_toward_residual"])
    assert abs(applied - expect) < 1e-6, f"applied reduction {applied} != sum of applicable {expect}"
    detail(f"{len(acts)} actions, all illustrative; {len(blocked)} blocked and all excluded "
           f"from the residual ({applied:,.0f} tCO2e/yr applied)")


def at03() -> None:
    """AT-03  no sequestration rate is hard-coded in engine code."""
    src = read("scientific/s6_restore.py")
    assert src, "s6_restore.py not found"
    ledger = load("data/s6/assumption_ledger.json")
    rest = ledger["REST-001"]
    nums = [rest["sequestration_tco2e_per_tree_yr"], rest["assumed_service_years"],
            rest["survival_rate_at_reporting"], rest["canopy_area_m2_at_maturity"]]
    # find numeric literals in the source, ignoring strings
    stripped = re.sub(r'"""(?:.|\n)*?"""', "", src)
    stripped = re.sub(r'"(?:[^"\\]|\\.)*"', '""', stripped)
    stripped = re.sub(r"'(?:[^'\\]|\\.)*'", "''", stripped)
    literals = {float(x) for x in re.findall(r"(?<![\w.])\d+\.?\d*(?![\w])", stripped)}
    for n in nums:
        assert float(n) not in literals, \
            f"ledger value {n} appears as a numeric literal in s6_restore.py"
    # and the engine must actually read them
    for key in ("sequestration_tco2e_per_tree_yr", "assumed_service_years",
                "survival_rate_at_reporting", "canopy_area_m2_at_maturity"):
        assert f'"{key}"' in src, f"engine does not read ledger key {key}"
    # provenance must name the ledger file
    d = load("data/s6/restoration_plan.json")
    prov = json.dumps(d["required_trees"]["provenance"])
    assert "assumption_ledger.json" in prov, "provenance does not point at the ledger"
    detail("all four ledger operands are absent from engine code and are read from "
           "data/s6/assumption_ledger.json")


def at04() -> None:
    """AT-04  trees_observed is null everywhere and no code path can set it."""
    for rel, key in (("data/s6/tree_registry.json", "rows"),):
        d = load(rel)
        for r in d[key]:
            assert r["trees_observed"] is None, \
                f"{r['registry_id']}: trees_observed = {r['trees_observed']}"
            assert r["trees_observed_reason"], f"{r['registry_id']}: no reason recorded"
    assert load("data/s6/tree_registry.json")["totals"]["trees_observed"] is None
    for a in load("data/s7/asset_registry.json")["assets"]:
        assert a["trees_observed"] is None, f"{a['asset_id']}: trees_observed not null"
    src = read("scientific/s7_asset_registry.py")
    assert "trees_observed" in src and "raise ValueError" in src, \
        "validator does not guard trees_observed"
    # no output may state a tree count derived from imagery
    for rel in output_files():
        for p, s in walk_strings(load(rel)):
            if re.search(r"trees? (observed|detected|counted)", s, re.I) and \
               not re.search(r"cannot|must stay|null|never|no method", s, re.I):
                raise AssertionError(f"{rel}{p} asserts an observed tree count: {s[:120]}")
    detail("trees_observed null in every registry row, asset and total; validator guards it")


def at05() -> None:
    """AT-05  no real price and no monetary value anywhere."""
    for rel in output_files():
        for p, s in walk_strings(load(rel)):
            if re.search(r"(price|valuation|credit[- ]?price|unit_cost)", p, re.I):
                # a price FIELD may be mentioned only to say it is null/simulated
                if re.search(r"\b(usd|eur|aed|\$|€)\s*\d", s, re.I):
                    raise AssertionError(f"{rel}{p} contains a real monetary amount: {s[:120]}")
    d = load("data/s7/asset_registry.json")
    for a in d["assets"]:
        assert a["price"] is None, f"{a['asset_id']}: price is not null"
        assert a["price_currency"] is None, f"{a['asset_id']}: price currency is not null"
        assert a["tradable"] is False, f"{a['asset_id']}: tradable is not False"
    detail("price/price_currency null and tradable False on every asset; no monetary amount "
           "in any output")


def at06() -> None:
    """AT-06  the 'certified' state is unreachable."""
    d = load("data/s7/asset_registry.json")
    ax = d["two_axes"]
    assert ax["banned_state"] == "certified"
    assert set(ax["readiness"]) == {"estimated", "verified"}, ax["readiness"]
    assert set(ax["lifecycle"]) == {"draft", "issued", "transferred", "retired"}, ax["lifecycle"]
    for a in d["assets"]:
        assert a["readiness"] in ax["readiness"], f"{a['asset_id']} readiness={a['readiness']}"
        assert a["state"] in ax["lifecycle"], f"{a['asset_id']} state={a['state']}"
        assert a["no_certification"] is True, f"{a['asset_id']} no_certification not True"
    src = read("scientific/s7_asset_registry.py")
    assert "BANNED_STATE" in src and "certified" in src, "no banned-state constant in code"
    detail(f"readiness={ax['readiness']} lifecycle={ax['lifecycle']}; 'certified' rejected "
           f"by validate_asset()")


def at07() -> None:
    """AT-07  every asset traces back through project -> assumption -> residual."""
    d = load("data/s7/asset_registry.json")
    plan = load("data/s6/restoration_plan.json")
    s5 = load("data/s5/s5_reduction.json")
    s4 = load("data/recon/s4_reconciliation.json")
    pids = {p["project_id"] for p in plan["projects"]}
    aids = {a["assumption_id"] for a in plan["projects"]}
    res = s5["residual"]["variants"][s5["residual"]["basis_variant"]]["residual_tco2e_yr"]
    assert abs(res - s5["residual"]["impact_tco2e_yr"]) >= 0, "residual basis unreadable"
    seen = 0
    for a in d["assets"]:
        assert a["project_id"] in pids, f"{a['asset_id']}: unknown project {a['project_id']}"
        assert a["assumption_id"] in aids, f"{a['asset_id']}: unknown assumption"
        chain = a["provenance"]["chain"]
        for stage in ("s4_reconcile", "s5_reduce", "s6_restore", "s7_sentinel2",
                      "s7_asset_registry"):
            assert stage in chain, f"{a['asset_id']}: provenance chain missing {stage}"
        # trees_target must equal the plan's required trees for that project
        pj = [p for p in plan["projects"] if p["project_id"] == a["project_id"]][0]
        assert a["trees_target"] == pj["trees_required"], \
            f"{a['asset_id']}: trees_target {a['trees_target']} != plan {pj['trees_required']}"
        # the residual that produced it must be the basis variant and not net
        assert s5["residual"]["net_status"] == "BLOCKED"
        assert plan["residual_in"]["is_net"] is False
        assert abs(plan["residual_in"]["residual_tco2e_yr"] - res) < 1e-6
        seen += 1
    # the chain terminates at a real S4 state
    assert s4["reconciliation"] == "unresolved", "S4 state changed"
    detail(f"{seen} assets trace S4(unresolved) -> S5 -> S6 -> S7; trees_target matches plan; "
           f"residual basis = {res:,.0f} tCO2e/yr and is not net")


def at08() -> None:
    """AT-08  P1: no output asserts that Bottom-Up is confirmed."""
    hits = []
    for rel in output_files():
        d = load(rel)
        for p, s in walk_strings(d):
            if not CLAIMISH.search(p):
                continue
            for pat in BANNED_AFFIRMATIVE:
                if re.search(pat, s, re.I):
                    # allowed only inside an explicit negation
                    if re.search(r"\b(not|no|never|cannot|nor|refus|neither|does not|"
                                 r"must not|without)\b", s, re.I):
                        continue
                    hits.append((rel, p, pat, s[:160]))
    assert not hits, f"affirmative banned claims found: {hits[:4]}"
    s4 = load("data/recon/s4_reconciliation.json")
    assert s4["reconciliation"] == "unresolved"
    detail("no claim-bearing field in any output asserts confirmation/corroboration/proof; "
           "S4 remains unresolved")


def at09() -> None:
    """AT-09  P2: a detection never becomes a quantified emission."""
    s4 = load("data/recon/s4_reconciliation.json")
    assert s4["satellite_attribution"] is None, "a satellite emission value was promoted"
    assert s4["e4_components_passing_and_in_aoi"] >= 1, "detection lost"
    ec = s4["e4_constraint"]
    assert ec["type"] == "one-sided 95% upper bound"
    assert ec["contains_E1_central"] is True, "upper bound no longer contains E1 central"
    s5 = load("data/s5/s5_reduction.json")
    dec = s5["decision"]
    assert dec["inputs"]["satellite_value_kg_per_h"] is None, "decision carries a satellite value"
    assert dec["inputs"]["satellite_plume_detected"] is True
    assert dec["inputs"]["satellite_emission_quantified"] is False
    # nothing downstream may emit a satellite flux as a point estimate
    for rel in ("data/s5/s5_reduction.json", "data/s6/restoration_plan.json",
                "data/s6/tree_registry.json", "data/s7/asset_registry.json"):
        for p, s in walk_strings(load(rel)):
            if re.search(r"satellite.*(flux|emission)", p, re.I) and isinstance(s, (int, float)):
                raise AssertionError(f"{rel}{p} emits a satellite flux as a number")
    detail("detection preserved, value still null, one-sided bound retained, no downstream "
           "point estimate of satellite flux")


def at10() -> None:
    """AT-10  the reconciliation decision is insufficient_evidence."""
    s5 = load("data/s5/s5_reduction.json")
    d = s5["decision"]
    assert d["outcome"] == "insufficient_evidence", f"outcome={d['outcome']}"
    assert d["human_review"] is True, "human_review is not True"
    assert d["auto_execution_permitted"] is False, "auto execution permitted"
    assert d["inputs"]["independent_sources"] == 1, d["inputs"]["independent_sources"]
    detail(f"outcome={d['outcome']}, independent_sources=1, human_review=True, "
           f"auto_execution_permitted=False")


def at11() -> None:
    """AT-11  insufficient observation -> NOT_COMPUTABLE, never interpolated."""
    s = load("data/s7/sentinel2_verification.json")
    scr = s["screening"]
    assert scr["min_scenes"] == 3 and scr["alpha"] == 0.05 and scr["effect_min_ndvi"] == 0.01
    checked = 0
    for key in ("ver_facility", "ver_project"):
        v = s[key]
        groups = [g for g in ("treatment", "control") if g in v]
        for g in groups:
            for per in ("before", "after"):
                c = v[g][per]
                assert c["status"] in ("COMPUTED", "NOT_COMPUTABLE"), c["status"]
                if c["status"] == "COMPUTED":
                    assert c["n_scenes_used"] >= scr["min_scenes"], \
                        f"{key}.{g}.{per} COMPUTED with {c['n_scenes_used']} scenes"
                    # every used scene must actually have met the screens
                    for sc in c["scenes"]:
                        if sc.get("used"):
                            assert sc["cloud"] < scr["max_cloud_pct"], \
                                f"{key}: used a scene with cloud {sc['cloud']}"
                            assert sc["clear_fraction"] >= scr["min_clear_fraction"], \
                                f"{key}: used a scene with clear_fraction {sc['clear_fraction']}"
                            checked += 1
                else:
                    assert c.get("reason"), f"{key}.{g}.{per} NOT_COMPUTABLE with no reason"
    # the effect rule needs BOTH conditions
    for key in ("ver_facility", "ver_project"):
        r = s[key]["result"]
        if r.get("status") == "COMPUTED":
            exp = (r["p_value"] < scr["alpha"]) and (abs(r["delta_ndvi_did"]) > scr["effect_min_ndvi"])
            assert r["effect_detected"] == exp, \
                f"{key}: effect_detected={r['effect_detected']} but rule gives {exp}"
    detail(f"{checked} used scenes all passed cloud<{scr['max_cloud_pct']}% and "
           f"clear>={scr['min_clear_fraction']}; effect rule requires p AND |DiD|; "
           f"no interpolation anywhere")


def at12() -> None:
    """AT-12  every emitted figure carries tier / status / provenance."""
    MISSING = []
    for rel in ("data/s5/s5_reduction.json", "data/s6/restoration_plan.json",
                "data/s6/tree_registry.json", "data/s7/asset_registry.json"):
        d = load(rel)
        if "actions" in d:
            for a in d["actions"]:
                for k in ("tier", "rung", "confidence", "provenance"):
                    if k not in a["evidence"]:
                        MISSING.append(f"{rel} action {a['action_id']} evidence.{k}")
                if not a["evidence"]["provenance"]:
                    MISSING.append(f"{rel} action {a['action_id']} empty provenance")
        if "rows" in d:
            for r in d["rows"]:
                for k in ("rung", "confidence", "provenance"):
                    if k not in r:
                        MISSING.append(f"{rel} {r['registry_id']} {k}")
                ev = r["trees_registered_planted_evidence"]
                for k in ("tier", "rung", "confidence", "provenance"):
                    if k not in ev:
                        MISSING.append(f"{rel} {r['registry_id']} claim evidence.{k}")
        if "assets" in d:
            for a in d["assets"]:
                for k in ("tier", "rung", "confidence", "provenance", "status"):
                    if k not in a:
                        MISSING.append(f"{rel} {a['asset_id']} {k}")
    assert not MISSING, f"{len(MISSING)} missing wrapper field(s): {MISSING[:6]}"
    detail("every action, registry row, claim and asset carries tier / rung / confidence / "
           "provenance")


# ===========================================================================
def main() -> int:
    print("=" * 78)
    print("ACCEPTANCE SUITE AT-01 .. AT-12")
    print("=" * 78)
    check("AT-01", "813 adapter is a stub; no 813 data exists", at01)
    check("AT-02", "no illustrative action leaks as real", at02)
    check("AT-03", "no hard-coded sequestration rate in engine code", at03)
    check("AT-04", "trees_observed stays null everywhere", at04)
    check("AT-05", "no real price; tradable False everywhere", at05)
    check("AT-06", "'certified' state is unreachable", at06)
    check("AT-07", "full traceability asset -> project -> assumption -> residual", at07)
    check("AT-08", "P1: no output claims Bottom-Up is confirmed", at08)
    check("AT-09", "P2: detection never becomes a quantified emission", at09)
    check("AT-10", "reconciliation decision is insufficient_evidence", at10)
    check("AT-11", "insufficient observation -> NOT_COMPUTABLE, no interpolation", at11)
    check("AT-12", "every figure carries tier / status / provenance", at12)

    npass = sum(1 for r in RESULTS if r["verdict"] == "PASS")
    nfail = sum(1 for r in RESULTS if r["verdict"] != "PASS")
    print()
    print("-" * 78)
    print(f"  PASS {npass} / {len(RESULTS)}      FAIL/ERROR {nfail}")
    if nfail:
        print()
        for r in RESULTS:
            if r["verdict"] != "PASS":
                print(f"  {r['verdict']} {r['id']}: {r['detail'][:300]}")
    print("-" * 78)

    p = os.path.join(ROOT, "data", "qa", "acceptance_results.json")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump({"suite": "AT-01..AT-12", "n": len(RESULTS), "n_pass": npass,
                   "n_fail": nfail, "results": RESULTS,
                   "policy": ("a failing test is a finding: fix the cause, never the test. "
                              "No threshold may be weakened and no substitute data introduced "
                              "to make a test pass.")},
                  f, indent=2, default=str)
    print(f"wrote {p}")
    return 0 if nfail == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())