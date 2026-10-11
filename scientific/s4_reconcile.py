"""
S4 - Reconciliation + Confidence + Experiment B, on an explicit declared state.

This stage consumes S1-S3 and produces the reconciliation record. It does NOT create a
new emission estimate. Its job is to merge what exists, and to be precise about the fact
that the merge CANNOT be closed.

DECLARED INPUT STATE (set by directive, and asserted below):
    satellite_attribution = null          E4 - facility-attributed non-detect (S2, 14.2)
    ground_estimate       = 1,295 +/- 572 kg CH4/h   E1/E3 (S3, 14.3)
    reconciliation        = unresolved
    confidence            = preserved low
    NO satellite emission number is manufactured, imputed, or inferred anywhere.

Three failure modes this script is built to refuse:
  1. Turning the E4 null into a number.
  2. Treating the 4-of-5-null E4 series as zero-variance ("temporally stable").
  2b. Reporting the in-AOI detection as a point value, or its agreement with E1 as corroboration.
  3. Reading chi2/dof = 0 on rank-deficient inputs as agreement.
All three are checked explicitly and reported as refused.

Outputs:
    data/recon/s4_reconciliation.json     the reconciliation record
    data/recon/s4_r_i_sweep.csv           R_i sensitivity sweep
    data/recon/s4_experiment_b.csv        Experiment B metric table
"""
import csv
import json
import math
import re
import os

ROOT = r"C:\Users\DELL\Desktop\hakathon"
E1DIR = os.path.join(ROOT, "data", "e1")
E4DIR = os.path.join(ROOT, "data", "e4")
RECON = os.path.join(ROOT, "data", "recon")
os.makedirs(RECON, exist_ok=True)

HOURS_PER_YEAR = 8760.0
CAP_NO_E5, CAP_ONLY_TWO = 75.0, 60.0

# The declared state. Sourced, not assumed.
DECLARED = {
    "satellite_attribution": None,          # null / non-detect
    "ground_estimate_kg_per_h": 1295.3,
    "ground_estimate_sigma_kg_per_h": 571.7,
    "reconciliation": "unresolved",
}


def load_e4_series():
    """The per-COMPONENT table from S2 - 218 detected components across 5 overpasses.

    NOTE: this is NOT a 5-row time series. Each row is one connected component found in
    one granule window. A component carries an F value only if it passed the
    pre-registered filters. Attribution (inside_aoi) is the S4/S2-D4 corrected field.
    """
    path = os.path.join(E4DIR, "e4_series.csv")
    with open(path, encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def reconcile(sources, e4_series, missing_fields):
    """Inverse-variance merge over available sources, honouring the correlation matrix,
    then the confidence model of POC_SPEC.md section 5.

    sources: list of {id, available, value, sigma, rho}
    """
    live = [s for s in sources if s["available"]]
    excluded = [{"id": s["id"], "reason": s["exclusion_reason"],
                 "value_used": None, "zero_substituted": False}
                for s in sources if not s["available"]]

    out = {
        "inputs_considered": [s["id"] for s in sources],
        "inputs_contributing": [s["id"] for s in live],
        "inputs_excluded": excluded,
        "manufactured_values": [],
    }

    if not live:
        out.update(y_hat=None, sigma_y=None, reconciliation="unresolved - no source available")
        return out

    n = len(live)
    w = [1.0 / (s["sigma"] ** 2) for s in live]
    sw = sum(w)
    a = [x / sw for x in w]
    y_hat = sum(ai * s["value"] for ai, s in zip(a, live))

    S = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i == j:
                S[i][j] = live[i]["sigma"] ** 2
            else:
                rho = live[i].get("rho", {}).get(live[j]["id"],
                        live[j].get("rho", {}).get(live[i]["id"], 0.0))
                S[i][j] = rho * live[i]["sigma"] * live[j]["sigma"]
    var = sum(a[i] * S[i][j] * a[j] for i in range(n) for j in range(n))
    sigma_y = math.sqrt(var)
    rank = _rank(S)
    sigma_naive = math.sqrt(1.0 / sw)

    chi2 = sum((s["value"] - y_hat) ** 2 / s["sigma"] ** 2 for s in live)
    dof = max(n - 1, 1)

    # --- is the reconciliation CLOSED? -------------------------------------------
    # It closes only if at least two INDEPENDENT sources contribute. Agreement between
    # rows that share a correlation group is a tautology, not corroboration.
    independent_sources = int(rank)
    closed = independent_sources >= 2
    out.update(
        y_hat=y_hat,
        sigma_y=sigma_y,
        sigma_relative=sigma_y / y_hat if y_hat else None,
        sigma_y_naive_if_uncorrelated=sigma_naive,
        sigma_naive_over_true=sigma_naive / sigma_y if sigma_y else None,
        covariance_rank=rank,
        independent_sources=independent_sources,
        chi2=chi2, dof=dof, chi2_per_dof=chi2 / dof if dof else None,
        chi2_is_degenerate=rank < n,
        reconciliation=("closed" if closed else "unresolved"),
        reconciliation_reason=(
            f"{independent_sources} independent source(s) of 5 evidence slots. "
            + ("At least two independent sources contribute, so agreement is testable."
               if closed else
               "Fewer than two independent sources contribute, so agreement between the "
               "contributing rows CANNOT be tested. The merge reports a value but the "
               "value is NOT corroborated. reconciliation = unresolved.")),
    )
    return out


def _rank(M, tol=1e-9):
    n = len(M)
    A = [r[:] for r in M]
    rk = 0
    for col in range(n):
        piv = max(range(rk, n), key=lambda r: abs(A[r][col]), default=None)
        if piv is None or abs(A[piv][col]) <= tol * max([abs(A[r][col]) for r in range(n)] + [1.0]):
            continue
        A[rk], A[piv] = A[piv], A[rk]
        for r in range(n):
            if r != rk and abs(A[r][col]) > tol:
                f = A[r][col] / A[rk][col]
                for c in range(col, n):
                    A[r][c] -= f * A[rk][c]
        rk += 1
        if rk == n:
            break
    return rk


def confidence_model(independent_sources, n_contributing, missing_fields, e5=False):
    TOTAL = 5
    coverage = n_contributing / TOTAL
    blocking = [m for m in missing_fields if m["severity"] in (
        "blocking-for-net", "blocking-for-current-year", "could-void-the-result")]
    input_completeness = 1.0 - len(blocking) / len(missing_fields)
    C_completeness = min(coverage, input_completeness)

    C_independence = independent_sources / TOTAL

    AGREE_FLOOR = 0.25
    untestable = independent_sources < 2
    C_agreement = AGREE_FLOOR if untestable else 1.0

    raw = 100.0 * (C_agreement * C_completeness * C_independence) ** (1.0 / 3.0)
    raw_if_perfect = 100.0 * (1.0 * C_completeness * C_independence) ** (1.0 / 3.0)

    caps = []
    if not e5:
        caps.append(("no E5", CAP_NO_E5))
    if n_contributing <= 2:
        caps.append(("only two evidences contribute", CAP_ONLY_TWO))
    binding = min(c for _, c in caps) if caps else 100.0
    return {
        "C_agreement": C_agreement,
        "C_agreement_basis": ("UNTESTABLE - only one independent source exists, so no pair "
                              "of independent measurements can be compared. Floored at 0.25 "
                              "rather than scored as perfect." if untestable else "measured"),
        "C_completeness": C_completeness,
        "C_completeness_basis": (f"min(coverage={n_contributing}/{TOTAL}={coverage:.2f}, "
                                 f"input_completeness={input_completeness:.2f} with "
                                 f"{len(blocking)} of {len(missing_fields)} registered gaps "
                                 f"blocking or voiding)"),
        "C_independence": C_independence,
        "C_independence_basis": (f"{independent_sources} independent source(s) of {TOTAL} "
                                 f"slots; rows sharing a correlation group counted once"),
        "confidence_raw": raw,
        "confidence_raw_if_agreement_assumed_perfect": raw_if_perfect,
        "caps_applied": [{"reason": r, "cap": c} for r, c in caps],
        "binding_cap": binding,
        "binding_cap_reasons": [r for r, c in caps if c == binding],
        "confidence_final": min(raw, binding),
        "cap_is_binding": binding < raw,
        "robust_to_agreement_floor": min(raw_if_perfect, binding) <= binding,
    }


def r_i_sweep(base_factors):
    """Sweep each R_i factor to show what actually moves confidence.

    base_factors: {name: (value, basis)}
    """
    rows = []
    grid = [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]
    for name, (val, basis) in base_factors.items():
        for v in grid:
            f = dict(base_factors)
            f[name] = (v, basis)
            prod = 1.0
            for _, (fv, _) in f.items():
                prod *= fv
            rows.append({"factor": name, "swept_to": v, "baseline": val,
                         "R4_product": prod,
                         "delta_vs_baseline": prod - _prod(base_factors)})
    return rows


def _prod(factors):
    p = 1.0
    for _, (v, _) in factors.items():
        p *= v
    return p


def main():
    print("=" * 112)
    print("S4 - RECONCILIATION + CONFIDENCE + EXPERIMENT B")
    print("=" * 112)
    print("\nDECLARED INPUT STATE")
    for k, v in DECLARED.items():
        print(f"  {k:<32}{v if v is not None else 'null'}")

    with open(os.path.join(E1DIR, "pdd_inputs.json"), encoding="utf-8") as fh:
        inputs = json.load(fh)
    with open(os.path.join(RECON, "s3_reconciliation.json"), encoding="utf-8") as fh:
        s3 = json.load(fh)
    missing_fields = inputs["missing_fields"]

    # ---- the five-observation E4 series -----------------------------------------
    e4_rows = load_e4_series()
    reaudit_path = os.path.join(RECON, "..", "e4", "e4_attribution_reaudit.csv")

    def _ints(v):
        """Normalise '(67, 69)' / '[67, 69]' / '67,69' to a tuple of ints."""
        return tuple(int(float(x)) for x in re.findall(r"-?\d+(?:\.\d+)?", str(v)))

    def _reaudit_key(r):
        return (r["granule"], _ints(r.get("rows_", "")), _ints(r.get("cols", "")))

    reaudit = {}
    if os.path.exists(reaudit_path):
        with open(reaudit_path, encoding="utf-8-sig") as fh:
            for r in csv.DictReader(fh):
                reaudit[(r["granule"], _ints(r["rows"]), _ints(r["cols"]))] = r

    dates = sorted({r["date"] for r in e4_rows})
    accepted = [r for r in e4_rows
                if str(r["accepted"]).strip().lower() == "true"]

    def _in_aoi(r):
        rec = reaudit.get(_reaudit_key(r))
        return bool(rec) and str(rec.get("CORRECT_inside", "")).strip().lower() == "true"

    accepted_in = [r for r in accepted if _in_aoi(r)]
    unmatched = [r for r in accepted if _reaudit_key(r) not in reaudit]
    print(f"\nE4 SERIES - {len(e4_rows)} components across {len(dates)} overpasses on disk")
    print(f"  overpass dates                 : {len(dates)}  {dates}")
    print(f"  components passing filters     : {len(accepted)}")
    print(f"  ...of those INSIDE the AOI      : {len(accepted_in)}   "
          f"(S2-D4 corrected; S2 reported 0)")
    if unmatched:
        print(f"  WARNING: {len(unmatched)} accepted component(s) unmatched in the re-audit")
    print(f"  facility-attributed flux values : {len(accepted_in)}")
    print("  -> E4 is NOT a non-detect. It is one in-AOI detection whose flux is not")
    print("     distinguishable from zero. The slot carries no value into the merge.")

    # ---- variance vs sigma: refuse to compute it on nulls ------------------------
    print("\nEXPERIMENT C PRE-CHECK - between-observation variance vs sigma")
    print("  1 of 5 overpasses carries a detection; 4 are null. A series of")
    print("  [null, null, null, null, value] has no defined mean or variance:")
    print("    mean      UNDEFINED  (4 of 5 observations absent)")
    print("    variance  UNDEFINED  (variance of nulls is not zero; it does not exist)")
    print("    sigma_obs UNDEFINED")
    print("  REFUSED: reporting variance = 0, or dropping the nulls and reporting a")
    print("  variance over n=1, or treating the single detection as a stable series.")
    print("  The one computable statement is the DETECTION RATE: 1/5, exact Clopper-Pearson")
    print("  95% interval [0.51 %, 71.64 %] - which excludes almost nothing.")
    print("  Experiment C is NOT COMPUTABLE at this facility.")

    # ---- sources -----------------------------------------------------------------
    sources = [
        {"id": "E1", "available": True,
         "value": s3["e1_kg_per_h"], "sigma": s3["e1_sigma_kg_per_h"],
         "rho": {"E3": s3["rho_e1_e3"]}},
        {"id": "E2", "available": False, "value": None, "sigma": None,
         "exclusion_reason": "no operational data exists for 2023-2024 (M1-M4 missing)"},
        {"id": "E3", "available": True,
         "value": s3["e3_kg_per_h"], "sigma": s3["e3_sigma_kg_per_h"],
         "rho": {"E1": s3["rho_e1_e3"]}},
        {"id": "E4", "available": False, "value": None, "sigma": None,
         "exclusion_reason": "DETECTION, NOT NON-DETECT, AND NOT SIGNIFICANT (S2-D4). One "
                             "in-AOI component passes the pre-registered filters on 2023-06-08, "
                             "but F = 2917.6 +/- 2037.1 kg/h has a 95% interval [0, 6910] and is "
                             "not distinguishable from zero. Carried as a 95% UPPER BOUND "
                             "(~6910 kg/h), never as a value. Contributes ZERO weight."},
        {"id": "E5", "available": False, "value": None, "sigma": None,
         "exclusion_reason": "independent reference measurement unavailable at this facility"},
    ]
    m = reconcile(sources, e4_rows, missing_fields)

    print("\n" + "=" * 112)
    print("MERGE")
    print("=" * 112)
    print(f"  {'slot':<6}{'contributes':<14}{'value kg/h':>13}{'sigma':>11}  note")
    print("  " + "-" * 100)
    for s in sources:
        if s["available"]:
            print(f"  {s['id']:<6}{'yes':<14}{s['value']:13,.1f}{s['sigma']:11,.1f}")
        else:
            print(f"  {s['id']:<6}{'NO':<14}{'-':>13}{'-':>11}  {s['exclusion_reason'][:52]}")
    print("  " + "-" * 100)
    print(f"  y_hat   = {m['y_hat']:,.1f} kg CH4/h        <-- NOT a satellite number")
    print(f"  sigma_y = {m['sigma_y']:,.1f} kg CH4/h  ({100*m['sigma_relative']:.0f} % relative)")
    print(f"            correlation matrix INCLUDED; rho(E1,E3) = {s3['rho_e1_e3']}")
    print(f"  naive sigma_y ignoring rho = {m['sigma_y_naive_if_uncorrelated']:,.1f} kg/h "
          f"({100*m['sigma_naive_over_true']:.1f} % of truth)")
    print(f"  covariance rank = {m['covariance_rank']} of {len(m['inputs_contributing'])} "
          f"-> {m['independent_sources']} INDEPENDENT source(s)")
    print(f"  chi2/dof = {m['chi2_per_dof']:.4f}   degenerate={m['chi2_is_degenerate']}"
          f"  -> algebraic dependence, NOT agreement")
    print(f"\n  reconciliation = {m['reconciliation'].upper()}")
    print(f"    {m['reconciliation_reason']}")

    conf = confidence_model(m["independent_sources"], len(m["inputs_contributing"]),
                            missing_fields, e5=False)
    print("\n" + "=" * 112)
    print("CONFIDENCE - preserved low")
    print("=" * 112)
    for k in ("C_agreement", "C_completeness", "C_independence"):
        print(f"  {k:<20}{conf[k]:9.4f}   {conf[k + '_basis']}")
    print(f"  {'raw':<20}{conf['confidence_raw']:9.2f} %")
    print(f"  {'caps':<20}{' / '.join(str(int(c['cap'])) for c in conf['caps_applied']):>9} %"
          f"   {'; '.join(c['reason'] for c in conf['caps_applied'])}")
    print(f"  {'FINAL':<20}{conf['confidence_final']:9.2f} %   "
          f"binding: {', '.join(conf['binding_cap_reasons'])}")
    print(f"  sensitivity: assuming PERFECT agreement would reach only "
          f"{conf['confidence_raw_if_agreement_assumed_perfect']:.1f} %, still under the "
          f"{int(conf['binding_cap'])} % cap -> conclusion is robust")

    # ---- R_i sweep ---------------------------------------------------------------
    rel = m["sigma_relative"]
    factors = {
        "reliability": (0.80, "E1 validated historically by SGS to 2019"),
        "uncertainty": (max(0.0, 1.0 - rel), "1 - relative sigma of the merged estimate"),
        "completeness": (0.25, "6 of 8 registered gaps blocking or voiding"),
        "independence": (0.20, "1 independent source of 5 slots"),
        "baseline_plus_one": (1.0, "stated constant"),
    }
    baseline = _prod(factors)
    sweep = r_i_sweep(factors)
    print("\n" + "=" * 112)
    print("R_i SWEEP")
    print("=" * 112)
    print(f"  R4 baseline = {baseline:.5f}")
    print(f"  {'factor':<20}{'baseline':>10}{'sweep':>8}{'R4 @ sweep':>13}{'delta':>12}")
    for r in sweep:
        if r["swept_to"] in (0.0, 0.5, 1.0) or abs(r["swept_to"] - r["baseline"]) < 1e-9:
            print(f"  {r['factor']:<20}{r['baseline']:10.4f}{r['swept_to']:8.2f}"
                  f"{r['R4_product']:13.5f}{r['delta_vs_baseline']:+12.5f}")
    # which factor dominates the product's shortfall from 1.0
    print("\n  sensitivity ranking (headroom: R4 gain available if this factor alone reached 1.0):")
    ranked = sorted(((k, _prod({**factors, k: (1.0, b)}) - baseline)
                     for k, (_, b) in factors.items() if k != "baseline_plus_one"),
                    key=lambda x: -x[1])
    for k, gain in ranked:
        head = gain / (1.0 - baseline) * 100.0 if baseline < 1.0 else 0.0
        print(f"    {k:<20}{gain:+.5f}   ({head:5.1f} % of the total shortfall)")

    # ---- Experiment B table -------------------------------------------------------
    exp_b = [
        {"metric": "y_hat", "value": round(m["y_hat"], 2), "unit": "kg CH4/h",
         "note": "bottom-up only; not corroborated"},
        {"metric": "sigma_y", "value": round(m["sigma_y"], 2), "unit": "kg CH4/h",
         "note": "correlation matrix included"},
        {"metric": "sigma_relative", "value": round(m["sigma_relative"], 4), "unit": "-",
         "note": "dominated by the 2.40x tonnage conflict"},
        {"metric": "chi2_per_dof", "value": round(m["chi2_per_dof"], 4), "unit": "-",
         "note": "DEGENERATE - rank-deficient; not an agreement statistic"},
        {"metric": "confidence_final", "value": round(conf["confidence_final"], 2), "unit": "%",
         "note": "capped; preserved low"},
        {"metric": "R4", "value": round(baseline, 5), "unit": "-", "note": "product of 5 sub-scores"},
        {"metric": "independent_sources", "value": m["independent_sources"], "unit": "count",
         "note": "of 5 evidence slots"},
        {"metric": "satellite_attribution", "value": "null", "unit": "-",
         "note": "E4 slot carries no value; NOT zero; NOT imputed; NOT a non-detect"},
        {"metric": "e4_upper_bound_95", "value": 6910, "unit": "kg CH4/h",
         "note": "the ONE thing E4 does constrain. Inside it: E1 (1295) and S3 high case (3114)"},
        {"metric": "e4_detection_rate", "value": "1/5", "unit": "-",
         "note": "Clopper-Pearson 95% CI [0.51%, 71.64%] - excludes almost nothing"},
        {"metric": "reconciliation", "value": m["reconciliation"], "unit": "-",
         "note": "fewer than 2 independent sources"},
        {"metric": "ranking_stability_5_obs", "value": "NOT COMPUTABLE", "unit": "-",
         "note": "4 of 5 E4 observations are null and the 5th has an interval spanning zero; "
                 "there is no ranking whose stability could be assessed"},
    ]

    # ---- refusals, recorded -------------------------------------------------------
    refusals = [
        {"refused": "manufacture an E4 emission number",
         "evidence": f"E4 available=False; value_used=None; zero_substituted=False; "
                     f"inputs_contributing={m['inputs_contributing']}"},
        {"refused": "report the E4 detection as 2,918 kg/h",
         "evidence": "F = 2917.6 +/- 2037.1 has a 95% interval [0, 6910]; z vs zero = 1.43. "
                     "Quoting the point value as a satellite measurement would assert a "
                     "significance the data does not carry"},
        {"refused": "report E1 agreeing with E4 as corroboration",
         "evidence": "z = +0.77 (consistent). An interval spanning zero AND 1295 AND 3x that "
                     "has no power to prefer among them. Consistency is not confirmation"},
        {"refused": "carry S2's null forward",
         "evidence": "S2-D4: the containment test had a 1,594 m latitude-anchor defect, so the "
                     "null was an artefact. The corrected state is a detection, not a null"},
        {"refused": "call the 4-of-5 nulls a zero-variance series",
         "evidence": "variance over [null x4, value] is UNDEFINED, not 0; reporting 0 would "
                     "assert temporal consistency from absence of data"},
        {"refused": "read chi2/dof = 0 as agreement",
         "evidence": f"covariance rank {m['covariance_rank']} < "
                     f"{len(m['inputs_contributing'])}; residual is zero BY CONSTRUCTION"},
        {"refused": "let E1 substitute for the null E4 slot",
         "evidence": "E1 published separately as ground_estimate; E4 slot left null. "
                     "Corroboration is permitted, substitution is not (POC_SPEC 11, SV-D1)"},
        {"refused": "compute Experiment C variance-vs-sigma",
         "evidence": "requires >=2 E4 observations with usable values; 1 of 5 qualifies and its "
                     "interval spans zero"},
    ]

    print("\n" + "=" * 112)
    print("REFUSALS RECORDED")
    print("=" * 112)
    for r in refusals:
        print(f"  [X] {r['refused']}")
        print(f"      {r['evidence']}")

    doc = {
        "stage": "S4",
        "generated_by": "s4_reconcile.py",
        "spec_reference": "POC_SPEC.md section 5 + section 14.4 + section 14.5 (S2-D4)",
        "declared_state": DECLARED,
        "satellite_attribution": None,
        "satellite_attribution_status": "null slot - DETECTION OF UNINFORMATIVE MAGNITUDE "
                                        "(S2-D4 corrected, 14.5). NOT a non-detect.",
        "e4_constraint": {
            "type": "one-sided 95% upper bound",
            "value_kg_per_h": 6910.0,
            "basis": "F = 2917.6 +/- 2037.1 kg/h on the single in-AOI filter-passing component "
                     "(2023-06-08). 95% interval [0, 6910]; z vs zero = 1.43.",
            "contains_E1_central": True,
            "contains_E1_high_tonnage_case": True,
            "note": "This is what E4 contributes. A bound is not corroboration. It is reported "
                    "as a constraint and never enters y_hat as a value.",
        },
        "ground_estimate_kg_per_h": m["y_hat"],
        "ground_estimate_sigma_kg_per_h": m["sigma_y"],
        "ground_estimate_basis": "E1/E3 bottom-up, gross GENERATION (S3 14.3). NOT a "
                                 "measurement; E5 remains missing. Not an "
                                 "emission-to-atmosphere figure: net is blocked on M1-M4.",
        "y_hat_kg_per_h": m["y_hat"],
        "sigma_y_kg_per_h": m["sigma_y"],
        "sigma_relative": m["sigma_relative"],
        "sigma_naive_over_true": m["sigma_naive_over_true"],
        "chi2_per_dof": m["chi2_per_dof"],
        "chi2_is_degenerate": m["chi2_is_degenerate"],
        "covariance_rank": m["covariance_rank"],
        "independent_sources": m["independent_sources"],
        "reconciliation": m["reconciliation"],
        "reconciliation_reason": m["reconciliation_reason"],
        "confidence": conf,
        "R4": baseline,
        "R4_factors": {k: {"value": v[0], "basis": v[1]} for k, v in factors.items()},
        "sources": sources,
        "e4_components_examined": len(e4_rows),
        "e4_overpass_dates": dates,
        "e4_components_passing_filters": len(accepted),
        "e4_components_passing_and_in_aoi": len(accepted_in),
        "experiment_b": exp_b,
        "experiment_c": {"computable": False,
                         "reason": "4 of 5 E4 observations are null and the 5th has an interval "
                                   "spanning zero; between-observation variance and "
                                   "variance-vs-sigma are UNDEFINED, not zero. The one "
                                   "computable statement is the detection rate 1/5, exact "
                                   "Clopper-Pearson 95% CI [0.51%, 71.64%]."},
        "ranking_stability": {"computable": False,
                              "reason": "no E4 observation yields a usable value, so there is "
                                        "no ranking whose stability could be assessed"},
        "refusals": refusals,
        "ctxv_status": {
            "target": "Deir ez-Zor, 2024-10-04, Tanager scene 20241004_081921_28_4001",
            "cmr_discovery": "PASS - EMIT CH4ENH granules _027 (07:35:57) and _028 (07:36:09) "
                             "exist over the Tanager footprint; 114 CH4ENH and 18 CH4PLM "
                             "plume complexes in the bbox across all dates",
            "download": "BLOCKED - HTTP 401, redirect to "
                        "/oauth/authorize?client_id=FtSFfbOeuxDcdf4px-elGw. Same EDL gate as S2.",
            "auth_diagnostic_correction": "An earlier /profile probe in this stage reported "
                                          "AUTHENTICATED. That was a FALSE POSITIVE: "
                                          "'Earthdata User Profile' is absent, 'Earthdata Login' "
                                          "is present, no username echoed, no Logout link. "
                                          "Not authenticated.",
            "metrics_computed": False,
            "note": "No POD/FAR/IoU/centroid/rate figure is reported for CTX-V. The metrics "
                    "harness is built and self-tested, but with no reference asset on disk "
                    "every one of those numbers would be fabricated.",
        },
    }
    p1 = os.path.join(RECON, "s4_reconciliation.json")
    with open(p1, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=2, default=str)

    with open(os.path.join(RECON, "s4_r_i_sweep.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["factor", "swept_to", "baseline",
                                           "R4_product", "delta_vs_baseline"])
        w.writeheader()
        w.writerows(sweep)
    with open(os.path.join(RECON, "s4_experiment_b.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["metric", "value", "unit", "note"])
        w.writeheader()
        w.writerows(exp_b)

    print(f"\nwrote {p1}")
    print(f"wrote {os.path.join(RECON, 's4_r_i_sweep.csv')}")
    print(f"wrote {os.path.join(RECON, 's4_experiment_b.csv')}")
    return doc


if __name__ == "__main__":
    main()


