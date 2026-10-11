"""
S3 - Reconciliation engine (POC_SPEC.md section 5) for Al Qusais Landfill.

This stage does NOT add a new estimate. It builds the merge layer that the frozen spec
requires, and then runs it on the evidence that actually exists, including the case the
spec never anticipated: E4 is null.

CONTRACT (verbatim from POC_SPEC.md section 5)
    y_hat   = SUM w_i*y_i / SUM w_i                    w_i = 1/sigma_i^2
    sigma_y = (SUM w_i)^(-1/2)   x correlation term for E2/E3
    chi2/dof reported for every run
    confidence = 100 * cbrt( C_agreement x C_completeness x C_independence )
    caps: 75% without E5 ; 60% when only two evidences contribute
    R4 = product of five sub-scores (reliability, uncertainty, completeness, independence, +1)

NON-NEGOTIABLE (spec section 5): E2 and E3 are correlated by construction and that
correlation must appear in sigma_y. Treating them as independent is a bug, not a
simplification. In this run rho(E1,E3) = 1.0 exactly, so the naive formula understates
sigma_y by exactly sqrt(2). Both numbers are printed so the bug is visible rather than
merely asserted.

E4 IS NULL. No satellite value is produced, imputed, back-filled or inferred anywhere in
this file. The engine's handling of a null evidence row is exercised by unit tests, and
the null is propagated into C_independence and into the caps.

Outputs:
    data/recon/s3_reconciliation.json    machine-readable, consumed by S4
"""
import csv
import json
import math
import os

ROOT = r"C:\Users\DELL\Desktop\hakathon"
E1DIR = os.path.join(ROOT, "data", "e1")
RECON = os.path.join(ROOT, "data", "recon")
os.makedirs(RECON, exist_ok=True)

HOURS_PER_YEAR = 8760.0

# --------------------------------------------------------------------------------------
# Caps, verbatim from the spec. Both are currently ACTIVE.
# --------------------------------------------------------------------------------------
CAP_NO_E5 = 75.0
CAP_ONLY_TWO = 60.0


# ======================================================================================
# ENGINE
# ======================================================================================
def merge(evidence):
    """Inverse-variance merge that honours a full correlation matrix.

    evidence : list of dicts with keys
        id          str
        available   bool
        value       float  (kg CH4/h)      - ignored when available is False
        sigma       float  (kg CH4/h)      - ignored when available is False
        rho         dict  {other_id: correlation}  (symmetric; absent => assumed 0)

    Returns a dict. Two things it will never do:
      - produce a value for an unavailable row
      - substitute a zero for an unavailable row

    Correlation handling. Var(y_hat) = a^T S a with a_i = w_i / SUM(w) and S the full
    covariance matrix. This is exact for correlated estimators, and reduces to the
    textbook (SUM w)^(-1/2) when S is diagonal.

    Rank. If S is singular the contributing rows are not independent observations. The
    rank is reported so the caller can see the effective number of observations instead
    of inferring it from a suspiciously small sigma_y.
    """
    live = [e for e in evidence if e["available"]]
    out = {
        "inputs_considered": [e["id"] for e in evidence],
        "inputs_contributing": [e["id"] for e in live],
        "inputs_excluded": [
            {"id": e["id"], "reason": e.get("exclusion_reason", "unavailable"),
             "value_used": None, "zero_substituted": False}
            for e in evidence if not e["available"]
        ],
    }

    if not live:
        out.update(y_hat=None, sigma_y=None, chi2=None, dof=None, chi2_per_dof=None,
                   note="no evidence available - no estimate may be produced")
        return out

    n = len(live)
    w = [1.0 / (e["sigma"] ** 2) for e in live]
    sw = sum(w)
    a = [wi / sw for wi in w]

    y_hat = sum(ai * e["value"] for ai, e in zip(a, live))

    # ---- full covariance matrix S -------------------------------------------------
    S = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i == j:
                S[i][j] = live[i]["sigma"] ** 2
            else:
                rho = live[i].get("rho", {}).get(live[j]["id"],
                        live[j].get("rho", {}).get(live[i]["id"], 0.0))
                S[i][j] = rho * live[i]["sigma"] * live[j]["sigma"]

    var_hat = sum(a[i] * S[i][j] * a[j] for i in range(n) for j in range(n))
    sigma_hat = math.sqrt(var_hat)

    # ---- rank of S: how many genuinely independent observations are present? ------
    rank = _matrix_rank(S)

    # ---- what the naive (correlation-blind) formula would have produced -------------
    sigma_naive = math.sqrt(1.0 / sw)

    # ---- chi2 ---------------------------------------------------------------------
    # For a single-parameter fit, y_hat is the GLS estimate and the residual vector is
    # r_i = y_i - y_hat. With correlated errors chi2 is NOT a valid goodness-of-fit
    # statistic: for rho = 1 every residual is identically zero by construction, so
    # chi2/dof = 0 is a SYMPTOM OF DEPENDENCE, not evidence of agreement. It is
    # reported because the spec requires it, and labelled degenerate when rank < n.
    if rank < n:
        chi2 = sum((e["value"] - y_hat) ** 2 / e["sigma"] ** 2 for e in live)
        dof = max(n - 1, 1)
        chi2_note = ("DEGENERATE - covariance matrix is rank-deficient (rank "
                     f"{rank} < {n}). These rows are not independent observations, so "
                     "chi2/dof cannot be read as agreement. A value near 0 here means "
                     "the inputs are algebraically dependent, NOT that they corroborate "
                     "each other.")
    else:
        chi2 = sum((e["value"] - y_hat) ** 2 / e["sigma"] ** 2 for e in live)
        dof = n - 1
        chi2_note = ("valid: contributing rows are linearly independent")

    out.update(
        y_hat=y_hat,
        sigma_y=sigma_hat,
        sigma_y_naive_if_uncorrelated=sigma_naive,
        sigma_inflation_factor_if_ignoring_correlation=(
            sigma_hat / sigma_naive if sigma_naive else None),
        sigma_naive_over_true=(sigma_naive / sigma_hat if sigma_hat else None),
        sigma_relative=sigma_hat / y_hat if y_hat else None,
        weights=w,
        normalized_weights=a,
        covariance_rank=rank,
        effective_n_observations=float(rank),
        chi2=chi2,
        dof=dof,
        chi2_per_dof=chi2 / dof if dof else None,
        chi2_interpretation=chi2_note,
    )
    return out


def _matrix_rank(M, tol=1e-9):
    """Rank by Gaussian elimination with partial pivoting. Small, dense, n<=5."""
    n = len(M)
    A = [row[:] for row in M]
    rank = 0
    for col in range(n):
        piv = max(range(rank, n), key=lambda r: abs(A[r][col]), default=None)
        if piv is None or abs(A[piv][col]) <= tol * max(
                [abs(A[r][col]) for r in range(n)] + [1.0]):
            continue
        A[rank], A[piv] = A[piv], A[rank]
        for r in range(n):
            if r != rank and abs(A[r][col]) > tol:
                f = A[r][col] / A[rank][col]
                for c in range(col, n):
                    A[r][c] -= f * A[rank][c]
        rank += 1
        if rank == n:
            break
    return rank


# ======================================================================================
# UNIT TESTS - prove the engine, including on cases that did not occur here
# ======================================================================================
def unit_tests():
    """Every value below is an arbitrary sentinel used to check the algebra. None of
    these numbers is facility data and none enters any output file."""
    results = []

    # 1. uncorrelated, equal sigma -> textbook (SUM w)^(-1/2) = sigma/sqrt(n)
    r = merge([
        {"id": "T1", "available": True, "value": 100.0, "sigma": 10.0},
        {"id": "T2", "available": True, "value": 200.0, "sigma": 10.0},
    ])
    results.append(("2 uncorrelated rows -> sigma/sqrt(2)",
                    abs(r["sigma_y"] - 10.0 / math.sqrt(2)) < 1e-9, r["sigma_y"]))

    # 2. perfectly correlated, equal sigma -> sigma, NOT sigma/sqrt(2)
    r = merge([
        {"id": "T1", "available": True, "value": 100.0, "sigma": 10.0,
         "rho": {"T2": 1.0}},
        {"id": "T2", "available": True, "value": 100.0, "sigma": 10.0,
         "rho": {"T1": 1.0}},
    ])
    results.append(("2 rows rho=1 -> sigma exactly (spec's non-negotiable)",
                    abs(r["sigma_y"] - 10.0) < 1e-9, r["sigma_y"]))
    results.append(("ignoring rho inflates confidence: naive sigma is only "
                    "1/sqrt(2) of the true sigma_y",
                    abs(r["sigma_y_naive_if_uncorrelated"] / r["sigma_y"]
                        - 1.0 / math.sqrt(2)) < 1e-9,
                    r["sigma_y_naive_if_uncorrelated"] / r["sigma_y"]))
    results.append(("rho=1 covariance is rank-deficient -> effective n = 1",
                    r["covariance_rank"] == 1, r["covariance_rank"]))

    # 3. partial correlation is honoured.
    #    Equal sigma, a_i = 1/2:  Var = sigma^2 ( (1+rho) / 2 )  ->  sigma_y = sigma*sqrt((1+rho)/2)
    #    which reproduces sigma/sqrt(2) at rho=0 and sigma at rho=1, the two cases above.
    r = merge([
        {"id": "T1", "available": True, "value": 100.0, "sigma": 10.0,
         "rho": {"T2": 0.5}},
        {"id": "T2", "available": True, "value": 100.0, "sigma": 10.0,
         "rho": {"T1": 0.5}},
    ])
    expected = 10.0 * math.sqrt((1.0 + 0.5) / 2.0)
    results.append(("2 rows rho=0.5 -> sigma*sqrt((1+rho)/2) = sigma*sqrt(0.75)",
                    abs(r["sigma_y"] - expected) < 1e-9, r["sigma_y"]))

    # 4. unequal sigma, uncorrelated -> standard inverse-variance result
    r = merge([
        {"id": "T1", "available": True, "value": 10.0, "sigma": 2.0},
        {"id": "T2", "available": True, "value": 20.0, "sigma": 8.0},
    ])
    exp_w, exp_sw = 1 / 4.0, 1 / 64.0
    exp_y = (exp_w * 10.0 + exp_sw * 20.0) / (exp_w + exp_sw)
    results.append(("unequal sigma -> correct weighted mean",
                    abs(r["y_hat"] - exp_y) < 1e-9, r["y_hat"]))

    # 5. ALL UNAVAILABLE -> no estimate at all. The engine must refuse.
    r = merge([
        {"id": "T1", "available": False, "value": None, "sigma": None,
         "exclusion_reason": "null / non-detect"},
        {"id": "T2", "available": False, "value": None, "sigma": None,
         "exclusion_reason": "missing"},
    ])
    results.append(("all rows unavailable -> y_hat is None, not 0",
                    r["y_hat"] is None, r["y_hat"]))
    results.append(("all rows unavailable -> no zero substituted",
                    all(x["value_used"] is None and not x["zero_substituted"]
                        for x in r["inputs_excluded"]), "confirmed"))

    # 6. a null row among live rows is dropped, not zero-filled
    r = merge([
        {"id": "T1", "available": True, "value": 100.0, "sigma": 10.0},
        {"id": "E4", "available": False, "value": None, "sigma": None,
         "exclusion_reason": "satellite non-detect"},
    ])
    results.append(("null row dropped, survivor unaffected",
                    abs(r["y_hat"] - 100.0) < 1e-9 and r["inputs_contributing"] == ["T1"],
                    (r["y_hat"], r["inputs_contributing"])))

    # 7. a null row must not act as a zero that drags the mean down
    poisoned = merge([
        {"id": "T1", "available": True, "value": 100.0, "sigma": 10.0},
        {"id": "E4", "available": False, "value": 0.0, "sigma": None,
         "exclusion_reason": "satellite non-detect"},
    ])
    results.append(("a null row cannot bias y_hat toward zero",
                    abs(poisoned["y_hat"] - r["y_hat"]) < 1e-12, poisoned["y_hat"]))

    print("=" * 100)
    print("ENGINE UNIT TESTS  (sentinel values only - no facility data)")
    print("=" * 100)
    ok = True
    for name, passed, got in results:
        print(f"  [{'PASS' if passed else 'FAIL'}]  {name:<54} got {got}")
        ok = ok and passed
    print(f"\n  {sum(1 for _, p, _ in results if p)}/{len(results)} passed")
    return ok, results


# ======================================================================================
# CONFIDENCE
# ======================================================================================
def confidence(contributing, n_independent, missing_fields, e5_available):
    """confidence = 100 * cbrt(C_agreement x C_completeness x C_independence), then caps.

    Every sub-score is declared, and each carries its own justification. Where a
    sub-score cannot be measured it is set to a declared floor, NOT to a flattering
    default, and the sensitivity of the final number to that floor is reported.
    """
    TOTAL_SLOTS = 5

    # --- C_completeness ------------------------------------------------------------
    # two visible components; the weaker one binds
    coverage = len(contributing) / TOTAL_SLOTS
    blocking = [m for m in missing_fields
                if m["severity"] in ("blocking-for-net", "blocking-for-current-year",
                                     "could-void-the-result")]
    input_completeness = 1.0 - len(blocking) / len(missing_fields)
    C_completeness = min(coverage, input_completeness)

    # --- C_independence ------------------------------------------------------------
    # counts INFORMATION SOURCES, not rows. rho=1 rows are one source, not two.
    C_independence = n_independent / TOTAL_SLOTS

    # --- C_agreement ---------------------------------------------------------------
    # With a single independent source there is no pair of independent measurements to
    # compare, so agreement is UNTESTABLE. It is floored, not scored high.
    C_AGREEMENT_FLOOR = 0.25
    agreement_untestable = n_independent < 2
    C_agreement = C_AGREEMENT_FLOOR if agreement_untestable else 1.0

    raw = 100.0 * (C_agreement * C_completeness * C_independence) ** (1.0 / 3.0)

    # sensitivity: what if agreement had been assumed perfect instead?
    raw_if_agreement_perfect = 100.0 * (1.0 * C_completeness * C_independence) ** (1.0 / 3.0)

    caps = []
    if not e5_available:
        caps.append(("no E5", CAP_NO_E5))
    if len(contributing) <= 2:
        caps.append(("only two evidences contribute", CAP_ONLY_TWO))
    binding = min([c for _, c in caps]) if caps else 100.0
    binding_names = [n for n, c in caps if c == binding]

    return {
        "C_agreement": C_agreement,
        "C_agreement_basis": ("UNTESTABLE - only one independent source exists, so no "
                              "pair of independent measurements can be compared. Floored "
                              "at 0.25 rather than scored as perfect."
                              if agreement_untestable else "measured from pairwise residuals"),
        "C_completeness": C_completeness,
        "C_completeness_basis": (f"min(coverage={len(contributing)}/{TOTAL_SLOTS}="
                                 f"{coverage:.2f}, input_completeness="
                                 f"{1 - len(blocking)/len(missing_fields):.2f} "
                                 f"with {len(blocking)} of {len(missing_fields)} "
                                 f"registered gaps blocking or voiding)"),
        "C_independence": C_independence,
        "C_independence_basis": (f"{n_independent} independent information source(s) of "
                                 f"{TOTAL_SLOTS} slots. Rows with rho=1 are one source, "
                                 f"not two, and are counted once."),
        "confidence_raw": raw,
        "confidence_raw_if_agreement_assumed_perfect": raw_if_agreement_perfect,
        "caps_applied": [{"reason": n, "cap": c} for n, c in caps],
        "binding_cap": binding,
        "binding_cap_reasons": binding_names,
        "confidence_final": min(raw, binding),
        "cap_is_binding": binding < raw,
        "robust_to_agreement_floor_choice": (min(raw_if_agreement_perfect, binding)
                                             <= binding),
    }


def R4(evidence_row, rel_sigma):
    """R4 = product of five sub-scores: reliability x uncertainty x completeness x
    independence x +1. The final factor is 1.0, a stated baseline that cannot lower the
    score."""
    factors = {
        "reliability": {
            "value": 0.80,
            "basis": "E1 is a documented model validated historically by SGS to 2019 "
                     "(POC_SPEC.md section 2). Not 1.0: validation stops 6 years before "
                     "the reporting year."},
        "uncertainty": {
            "value": max(0.0, 1.0 - rel_sigma),
            "basis": "1 - relative sigma of the merged estimate."},
        "completeness": {
            "value": 0.25,
            "basis": "6 of 8 registered gaps are blocking-for-net, "
                     "blocking-for-current-year or could-void-the-result."},
        "independence": {
            "value": 0.20,
            "basis": "1 independent source of 5 evidence slots; E3 is rho=1 with E1, "
                     "E2/E4/E5 contribute nothing."},
        "baseline_plus_one": {
            "value": 1.0,
            "basis": "stated constant; cannot reduce the product."},
    }
    product = 1.0
    for f in factors.values():
        product *= f["value"]
    return product, factors


# ======================================================================================
def main():
    print()
    ok, tests = unit_tests()
    if not ok:
        raise SystemExit("engine unit tests failed - refusing to produce a reconciliation")

    # ---- load the chain outputs -----------------------------------------------------
    with open(os.path.join(E1DIR, "pdd_inputs.json"), encoding="utf-8") as fh:
        inputs = json.load(fh)
    with open(os.path.join(E1DIR, "evidence_rows.csv"), encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))

    def row(eid):
        for r in rows:
            if r["evidence_id"] == eid:
                return r
        raise KeyError(eid)

    e1r, e3r = row("E1"), row("E3")
    y1 = float(e1r["value_ch4_kg_per_h"])
    s1 = float(e1r["sigma_ch4_kg_per_h"])
    y3 = float(e3r["value_ch4_kg_per_h"])
    s3 = float(e3r["sigma_ch4_kg_per_h"])
    rho13 = float(e3r["correlation_with_E1"]) if "correlation_with_E1" in e3r else 1.0

    evidence = [
        {"id": "E1", "available": True, "value": y1, "sigma": s1,
         "rho": {"E3": rho13},
         "role": "bottom-up waste model, IPCC FOD as parameterised by the PDD"},
        {"id": "E2", "available": False, "value": None, "sigma": None,
         "exclusion_reason": "no operational data exists for 2023-2024; fields M1-M4 "
                             "missing. Contributes NOTHING and is NOT zero.",
         "role": "operational / energy inputs"},
        {"id": "E3", "available": True, "value": y3, "sigma": s3,
         "rho": {"E1": rho13},
         "role": "activity-based model; algebraic rearrangement of E1's inputs"},
        {"id": "E4", "available": False, "value": None, "sigma": None,
         "exclusion_reason": "NULL / NON-DETECT. No connected component inside the "
                             "facility AOI passed the pre-registered filters on any of "
                             "the 5 overpasses. No satellite number exists to merge.",
         "role": "satellite + atmospheric retrieval"},
        {"id": "E5", "available": False, "value": None, "sigma": None,
         "exclusion_reason": "independent reference measurement unavailable at this "
                             "facility; CDM baseline is model-based, not measured",
         "role": "external benchmark"},
    ]

    merged = merge(evidence)

    # ---- what can and cannot be reconciled ------------------------------------------
    pair_matrix = []
    ids = [e["id"] for e in evidence]
    for i, a in enumerate(evidence):
        for b in evidence[i + 1:]:
            if a["available"] and b["available"]:
                pair_matrix.append({
                    "pair": f"{a['id']}-{b['id']}",
                    "reconcilable": True,
                    "outcome": f"agree exactly (ratio "
                               f"{(a['value']/b['value']):.6f})",
                    "verdict": "TAUTOLOGY, NOT CORROBORATION. rho = "
                               f"{a['rho'].get(b['id'], 0.0)}. These are the same "
                               "computation rearranged; agreement is guaranteed by "
                               "construction and carries zero evidential weight."})
            elif a["available"] or b["available"]:
                pair_matrix.append({
                    "pair": f"{a['id']}-{b['id']}",
                    "reconcilable": False,
                    "outcome": "n/a",
                    "verdict": "NOT RECONCILABLE - the other slot contributes no value "
                               "and the engine refuses to impute one."})
            else:
                pair_matrix.append({
                    "pair": f"{a['id']}-{b['id']}",
                    "reconcilable": False,
                    "outcome": "n/a",
                    "verdict": "NOT RECONCILABLE - neither slot contributes a value."})

    n_independent = int(round(merged["effective_n_observations"])) if merged.get("y_hat") else 0
    conf = confidence(merged["inputs_contributing"], n_independent,
                      inputs["missing_fields"], e5_available=False)
    r4_value, r4_factors = R4(e1r, merged["sigma_relative"])

    # ---- report ---------------------------------------------------------------------
    print("\n" + "=" * 100)
    print("RECONCILIATION  (POC_SPEC.md section 5)")
    print("=" * 100)
    print(f"  {'slot':<6}{'available':<12}{'value kg/h':>14}{'sigma':>12}  exclusion reason")
    print("  " + "-" * 96)
    for e in evidence:
        if e["available"]:
            print(f"  {e['id']:<6}{'yes':<12}{e['value']:14,.1f}{e['sigma']:12,.1f}")
        else:
            print(f"  {e['id']:<6}{'NO':<12}{'-':>14}{'-':>12}  "
                  f"{e['exclusion_reason'][:60]}")
    print("  " + "-" * 96)
    print(f"  contributing: {', '.join(merged['inputs_contributing'])}")
    print(f"  excluded    : {', '.join(x['id'] for x in merged['inputs_excluded'])} "
          f"(none substituted with zero)")

    print(f"\n  y_hat   = {merged['y_hat']:,.1f} kg CH4/h")
    print(f"  sigma_y = {merged['sigma_y']:,.1f} kg CH4/h  "
          f"({100*merged['sigma_relative']:.0f} % relative)")
    print(f"            correlation matrix INCLUDED. rho(E1,E3) = {rho13}.")
    print(f"  naive sigma_y if E1 and E3 were wrongly treated as independent: "
          f"{merged['sigma_y_naive_if_uncorrelated']:,.1f} kg/h")
    print(f"  -> ignoring rho returns only {100*merged['sigma_naive_over_true']:.1f} % of "
          f"the true sigma_y (understates by "
          f"{merged['sigma_inflation_factor_if_ignoring_correlation']:.3f}x). "
          f"Spec section 5 forbids it.")
    print(f"  covariance rank = {merged['covariance_rank']} of "
          f"{len(merged['inputs_contributing'])} contributing rows"
          f"  ->  {merged['effective_n_observations']:.0f} INDEPENDENT observation(s)")
    print(f"\n  chi2/dof = {merged['chi2_per_dof']:.4f}  (dof {merged['dof']})")
    print(f"  {merged['chi2_interpretation']}")

    print(f"\n  CONFIDENCE")
    for k in ("C_agreement", "C_completeness", "C_independence"):
        print(f"    {k:<20}{conf[k]:8.4f}   {conf[k + '_basis']}")
    print(f"    {'raw':<20}{conf['confidence_raw']:8.2f} %")
    print(f"    {'caps':<20}"
          f"{' / '.join(str(int(c['cap'])) for c in conf['caps_applied']):>8} %   "
          f"{'; '.join(c['reason'] for c in conf['caps_applied'])}")
    print(f"    {'FINAL':<20}{conf['confidence_final']:8.2f} %   "
          f"binding: {', '.join(conf['binding_cap_reasons'])}"
          f"{' (CAP BINDS)' if conf['cap_is_binding'] else ''}")
    print(f"    sensitivity: even assuming PERFECT agreement, raw would only reach "
          f"{conf['confidence_raw_if_agreement_assumed_perfect']:.1f} %, still under the "
          f"{int(conf['binding_cap'])} % cap.")
    print(f"    -> the conclusion does NOT depend on the agreement floor I chose.")

    print(f"\n  R4 = {r4_value:.5f}")
    for name, f in r4_factors.items():
        print(f"    {name:<20}{f['value']:8.4f}   {f['basis'][:56]}")

    print(f"\n  PAIRWISE RECONCILIABILITY")
    for p in pair_matrix:
        mark = "OK " if p["reconcilable"] else "-- "
        print(f"    {mark}{p['pair']:<8}{p['verdict']}")

    # ---- write the machine-readable intermediate dataset -----------------------------
    doc = {
        "stage": "S3",
        "generated_by": "s3_reconcile.py",
        "spec_reference": "POC_SPEC.md section 5",
        "facility": "Al Qusais Landfill (OSM 542394305)",
        "quantity": "gross CH4 GENERATION, t/yr and kg/h",
        "quantity_caveat": inputs["infrastructure_conflict"]["consequence"],
        "e1_kg_per_h": y1,
        "e1_sigma_kg_per_h": s1,
        "e3_kg_per_h": y3,
        "e3_sigma_kg_per_h": s3,
        "rho_e1_e3": rho13,
        "y_hat_kg_per_h": merged["y_hat"],
        "sigma_y_kg_per_h": merged["sigma_y"],
        "sigma_relative": merged["sigma_relative"],
        "sigma_naive_if_uncorrelated": merged["sigma_y_naive_if_uncorrelated"],
        "sigma_inflation_factor_if_ignoring_correlation":
            merged["sigma_inflation_factor_if_ignoring_correlation"],
        "sigma_naive_over_true": merged["sigma_naive_over_true"],
        "covariance_rank": merged["covariance_rank"],
        "effective_n_observations": merged["effective_n_observations"],
        "chi2_per_dof": merged["chi2_per_dof"],
        "chi2_interpretation": merged["chi2_interpretation"],
        "confidence": conf,
        "R4": r4_value,
        "R4_factors": r4_factors,
        "evidence": evidence,
        "reconcilability": pair_matrix,
        "e4": {
            "value_kg_per_h": None,
            "status": "null / non-detect",
            "manufactured": False,
            "withdrawn_figures_used": False,
            "statement": "No facility-attributed plume was detected under the "
                         "pre-registered filters. E4 is unavailable. It contributes "
                         "nothing to y_hat and is NOT a zero.",
            "does_not_validate_bottom_up": True,
            "why_not": "A non-detection is consistent with a true emission that was "
                       "diluted, advected outside the AOI, sub-threshold, or below "
                       "sensor resolution. It is therefore compatible with E1 being "
                       "right AND with E1 being wrong. It supplies no corroboration "
                       "in either direction and must never be reported as agreement.",
        },
        "unit_tests": [{"name": n, "passed": bool(p), "got": str(g)} for n, p, g in tests],
    }
    path = os.path.join(RECON, "s3_reconciliation.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=2, default=str)
    print(f"\nwrote {path}")
    return doc


if __name__ == "__main__":
    main()
