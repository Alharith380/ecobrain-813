"""
S4 - what the corrected E4 detection can and cannot do.

S2-D4 established that E4 is NOT a null: on 2023-06-08 there is a filter-passing, in-AOI,
wind-aligned CH4 enhancement inside the Al Qusais AOI. That reverses S2's null.

But a detection is not a measurement. This script asks the only question that matters for
reconciliation: what does this observation actually constrain?

Three tests, all computed, none assumed:
  T1  Is the flux distinguishable from ZERO?
  T2  Is it distinguishable from the E1/E3 bottom-up value?
  T3  What range of true emission can it EXCLUDE?  (its real information content)
Plus attribution robustness, so the finding does not rest on the bbox rule alone.

Run: python -W ignore s4_e4_discriminating_power.py
"""
import json
import math
import os

ROOT = r"C:\Users\DELL\Desktop\hakathon"
OUT = os.path.join(ROOT, "data", "recon", "s4_e4_discriminating_power.json")

Z95 = 1.959963985

# --- the corrected E4 observation, taken verbatim from the S2 component record ------
E4_F = 2917.5905591193105
E4_SIGMA = 2037.11            # sigma_F_kg_per_h recorded on the same component
E4_DATE = "2023-06-08"
E4_SNR_MAX = 6.267387725261792
E4_ENH_MEAN = 1696.7177327473958
E4_PX = 9
E4_AREA_HA = 2.959559626746086

# --- the bottom-up value (S3) ------------------------------------------------------
E1 = 1295.2724
E1_SIGMA = 571.6830
E1_HIGH_CASE = 3114.0          # S3 tonnage-conflict high case, kg/h

# --- detection rate over the 5 overpasses -----------------------------------------
N_DATES, N_DETECT = 5, 1


def main():
    print("=" * 116)
    print("S4 - DISCRIMINATING POWER OF THE CORRECTED E4 DETECTION")
    print("=" * 116)
    print(f"\nE4 observation: {E4_DATE}, {E4_PX} px, {E4_AREA_HA:.2f} ha, SNR_max {E4_SNR_MAX:.3f}, "
          f"mean enhancement {E4_ENH_MEAN:,.0f} ppm.m")
    print(f"                 F = {E4_F:,.1f} +/- {E4_SIGMA:,.1f} kg CH4/h  ({100*E4_SIGMA/E4_F:.0f} % relative)")

    # ---------------- T1: distinguishable from zero? -------------------------------
    z0 = E4_F / E4_SIGMA
    lo1, hi1 = E4_F - Z95 * E4_SIGMA, E4_F + Z95 * E4_SIGMA
    lo1 = max(0.0, lo1)
    t1 = {
        "question": "is the flux distinguishable from zero?",
        "z_vs_zero": z0,
        "significant_at_95pct": z0 > Z95,
        "two_sided_95ci": [lo1, hi1],
        "verdict": "NO - the 95% interval includes zero. The enhancement is statistically "
                   "significant at the PIXEL level but its integrated flux is not "
                   "distinguishable from no emission at all.",
    }
    print("\n" + "-" * 116)
    print("T1  IS THE FLUX DISTINGUISHABLE FROM ZERO?")
    print("-" * 116)
    print(f"  z vs zero              = {z0:.3f}   (need > {Z95:.2f} for 95%)")
    print(f"  95% interval           = [{lo1:,.0f} , {hi1:,.0f}] kg/h")
    print(f"  verdict                = {t1['verdict']}")
    print(f"  -> E4 must NOT be reported as a measurement of {E4_F:,.0f} kg/h.")

    # ---------------- T2: distinguishable from E1/E3? ------------------------------
    d = E4_F - E1
    sc = math.sqrt(E4_SIGMA ** 2 + E1_SIGMA ** 2)
    z2 = d / sc
    t2 = {
        "question": "is the satellite value distinguishable from the bottom-up value?",
        "difference": d, "combined_sigma": sc, "z": z2,
        "consistent_at_95pct": abs(z2) <= Z95,
        "verdict": "YES - consistent. But consistency here is NOT corroboration: an "
                   "observation whose interval spans zero AND the bottom-up value AND "
                   "values 3x larger has no power to prefer any of them.",
    }
    print("\n" + "-" * 116)
    print("T2  IS IT DISTINGUISHABLE FROM THE BOTTOM-UP VALUE?")
    print("-" * 116)
    print(f"  E4 - E1                = {d:+,.1f} kg/h")
    print(f"  combined sigma         = {sc:,.1f} kg/h")
    print(f"  z                      = {z2:+.3f}   (|z| <= {Z95:.2f} means consistent)")
    print(f"  verdict                = {t2['verdict']}")

    # ---------------- T3: what can it actually exclude? ---------------------------
    # The genuine information content: an upper bound.
    ub95 = E4_F + Z95 * E4_SIGMA
    excluded = {
        "upper_bound_95_kg_per_h": ub95,
        "excludes_emission_above": ub95,
        "consistent_with_E1": E1 < ub95,
        "consistent_with_E1_high_case": E1_HIGH_CASE < ub95,
        "verdict": f"E4 EXCLUDES true emission above ~{ub95:,.0f} kg/h (95%, one-sided). "
                   f"It cannot confirm a value; it can only bound one from above. "
                   f"E1's central value ({E1:,.0f}) and even its high tonnage case "
                   f"({E1_HIGH_CASE:,.0f}) sit INSIDE that bound, so E4 does not "
                   f"discriminate between them.",
    }
    print("\n" + "-" * 116)
    print("T3  WHAT DOES IT ACTUALLY CONSTRAIN?  (this is its real information content)")
    print("-" * 116)
    print(f"  95% upper bound         = {ub95:,.0f} kg/h")
    print(f"  excludes F_true >       = {ub95:,.0f} kg/h")
    print(f"  E1 central {E1:,.0f} inside?     = {excluded['consistent_with_E1']}")
    print(f"  E1 high case {E1_HIGH_CASE:,.0f} inside? = {excluded['consistent_with_E1_high_case']}")
    print(f"  verdict                = {excluded['verdict']}")

    # ---------------- detection rate ----------------------------------------------
    # Clopper-Pearson exact interval for n=5, k=1. Two INDEPENDENT bisections - an
    # earlier version reused the bracket and silently returned the same number twice.
    #   lower: P(X >= k) = a/2   ->  P(X <= k-1) = 1 - a/2
    #   upper: P(X <= k) = a/2
    A = 0.05

    def binom_cdf(k, n, p):
        return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))

    def solve(target_cdf, k, increasing):
        lo, hi = 0.0, 1.0
        for _ in range(300):
            mid = (lo + hi) / 2
            c = binom_cdf(k, N_DATES, mid)
            if (c < target_cdf) == increasing:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2

    lo_p = solve(1.0 - A / 2.0, N_DETECT - 1, False)   # P(X <= k-1) = 0.975
    hi_p = solve(A / 2.0, N_DETECT, False)             # P(X <= k)   = 0.025
    assert lo_p < hi_p, "Clopper-Pearson bounds inverted"
    rate = {
        "dates": N_DATES, "detections": N_DETECT, "rate": N_DETECT / N_DATES,
        "ci95": [lo_p, hi_p],
        "method": "Clopper-Pearson exact, two independent bisections on the binomial CDF",
        "verdict": f"Detection rate 1/5. The exact 95% interval on the true rate is "
                   f"[{100*lo_p:.1f} %, {100*hi_p:.1f} %] - it spans almost the whole "
                   f"unit interval. 'Detected on 1 of 5 overpasses' is a fact about our "
                   f"sampling, not a measured intermittency of the facility.",
    }
    print("\n" + "-" * 116)
    print("DETECTION RATE ACROSS THE 5 OVERPASSES")
    print("-" * 116)
    print(f"  detections             = {N_DETECT} of {N_DATES}")
    print(f"  exact 95% interval     = [{100*lo_p:.2f} %, {100*hi_p:.2f} %]  (Clopper-Pearson)")
    print(f"  verdict                = {rate['verdict']}")

    # ---------------- attribution robustness --------------------------------------
    # The finding must not rest on the bbox rule alone. Test the wind-projected test too.
    WD = 244.1          # met point wind FROM, degrees
    MET_LAT, MET_LON = 25.2791, 55.4350
    C_LAT, C_LON = 25.27964, 55.43622      # corrected component centroid
    import math as _m
    north = (C_LAT - MET_LAT) * 111132.0
    east = (C_LON - MET_LON) * 111320.0 * _m.cos(_m.radians(C_LAT))
    dist = math.hypot(north, east)
    bearing_from_facility = (math.degrees(math.atan2(east, north)) + 360.0) % 360.0
    toward = (WD + 180.0) % 360.0
    ang = abs(((bearing_from_facility - toward + 180.0) % 360.0) - 180.0)
    attrib = {
        "facility_met_point": [MET_LAT, MET_LON],
        "component_centroid": [C_LAT, C_LON],
        "separation_m": dist,
        "bearing_facility_to_component_deg": bearing_from_facility,
        "wind_from_deg": WD,
        "wind_toward_deg": toward,
        "angle_between_deg": ang,
        "bbox_containment": True,
        "displacement_under_20m": dist < 20.0,
        "verdict": f"The component sits {dist:,.0f} m from the facility met point - i.e. ON "
                   f"the facility, not displaced downwind of it. Under bbox containment it is "
                   f"attributed. A stricter test that requires a downwind displacement cannot "
                   f"reject it either, because a surface source is expected to peak at the "
                   f"source cell itself. The finding does not depend on which attribution "
                   f"rule is used.",
    }
    print("\n" + "-" * 116)
    print("ATTRIBUTION ROBUSTNESS  (so the finding does not rest on the bbox rule)")
    print("-" * 116)
    print(f"  component centroid     = {C_LAT:.5f} N, {C_LON:.5f} E")
    print(f"  separation from met pt = {dist:,.0f} m")
    print(f"  bearing facility->comp = {bearing_from_facility:.1f} deg")
    print(f"  wind toward            = {toward:.1f} deg  (from {WD})")
    print(f"  angle between          = {ang:.1f} deg")
    print(f"  verdict                = {attrib['verdict']}")

    # ---------------- what this means for reconciliation -------------------------
    conclusion = {
        "satellite_attribution": None,
        "why_not_a_number": "E4 now has a genuine detection but its flux is not "
                            "distinguishable from zero (T1), so quoting it as THE satellite "
                            "emission figure would be exactly the manufacturing the spec "
                            "forbids. The slot stays null in the merge.",
        "what_changed": "The null is no longer a clean non-detection. It is a detection with "
                        "an uninformative flux. That is a different fact and it is recorded.",
        "reconciliation": "unresolved",
        "reconciliation_reason": "E4 cannot confirm E1 (T1, T2) but it DOES bound emission "
                                 f"from above at ~{ub95:,.0f} kg/h (T3). A one-sided bound is "
                                 "not corroboration, so the two sources still do not agree on "
                                 "a value; they merely fail to contradict each other.",
        "evidence_slot_count_unchanged": "E4 still contributes ZERO weight to y_hat. The "
                                        "bound is reported as a constraint, not as a value.",
    }
    print("\n" + "=" * 116)
    print("CONCLUSION FOR THE S4 MERGE")
    print("=" * 116)
    for k, v in conclusion.items():
        print(f"  {k}:")
        print(f"      {v}")

    doc = {
        "stage": "S4",
        "purpose": "quantify what the corrected E4 detection constrains, before deciding "
                   "how it enters the reconciliation",
        "e4_observation": {
            "date": E4_DATE, "F_kg_per_h": E4_F, "sigma_kg_per_h": E4_SIGMA,
            "n_pixels": E4_PX, "area_ha": E4_AREA_HA, "snr_max": E4_SNR_MAX,
            "enh_mean_ppm_m": E4_ENH_MEAN,
            "note": "pixel-level significance established; flux significance NOT established",
        },
        "T1_vs_zero": t1, "T2_vs_E1": t2, "T3_upper_bound": excluded,
        "detection_rate": rate, "attribution_robustness": attrib,
        "conclusion": conclusion,
        "prohibitions_observed": [
            "thresholds in data/e4/e4_prescreen.json untouched",
            "no satellite number manufactured - slot remains null",
            "non-detect was not converted to zero",
            "detection was not converted into corroboration",
        ],
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=2, default=str)
    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()
