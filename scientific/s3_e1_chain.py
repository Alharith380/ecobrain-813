"""
S3 - E1/E2/E3 bottom-up chain for Al Qusais Landfill.

Single source of documented activity data: POC_SPEC.md section 4 (transcribed from the
UNFCCC PDD). No value is invented. Every input carries a provenance class:

    REPORTED   - a number printed in POC_SPEC.md, traceable to the PDD
    DERIVED    - computed here from REPORTED values by a stated formula
    ASSUMPTION - a value or uncertainty this script had to choose; provenance given
    MISSING    - required by the method, absent from the documented inputs

METHOD (stated explicitly, because the PDD's parameterisation must be reconstructed):

    IPCC 2006 Guidelines, Volume 5, Chapter 3 (Waste), First-Order Decay / FOD,
    in the form the PDD parameterises it:

        E_CH4 [t CH4/yr] = SUM_j  W_j * k_j * F * DOCf * MCF

        W_j   = annual waste disposed * composition fraction of category j   [t/yr]
        k_j   = PDD waste-type emission factor                              [t CH4/t waste]
        F     = fraction of carbon in waste that is organic                 [-]  (0.5)
        DOCf  = fraction of degradable organic carbon that decomposes        [-]  (0.5)
        MCF   = methane correction factor                                    [-]  (0.8)

    Identification of each factor against IPCC 2006 Vol.5 Ch.3:
        F    = 0.5  is IPCC's default for "fraction of carbon that is organic"
        MCF  = 0.8  is IPCC 2006 Table 3.1's value for UNMANAGED landfill, >5 m deep
        DOCf = 0.5  is the FOD e_0 term, fraction of DOC decomposing anaerobically

    The inert fraction (glass/plastic/metal 42.5 %) carries k = 0: it holds no
    degradable organic carbon and contributes nothing to CH4 generation.

This is a GENERATION-side (gross) inventory. It is NOT an emission-to-atmosphere figure.
See INFRA_CONFLICT below and the MISSING register for why net emissions are not computable.

E4 (satellite) is NOT used anywhere in this script and is NOT a facility measurement.

Outputs (machine-readable, for S4):
    data/e1/pdd_inputs.json      every input with provenance class and value
    data/e1/e1_series.csv        E1 bottom-up per year
    data/e1/e3_activity.csv      E3 activity-model recomputation
    data/e1/e2_operational.csv   E2 availability assessment
    data/e1/evidence_rows.csv    the evidence table for the reconciliation stage
"""
import csv
import json
import math
import os

ROOT = r"C:\Users\DELL\Desktop\hakathon"
OUT = os.path.join(ROOT, "data", "e1")
os.makedirs(OUT, exist_ok=True)

SPEC_SOURCE = "POC_SPEC.md section 4 (transcribed from the UNFCCC PDD)"

# ======================================================================================
# 1. REPORTED INPUTS - every one is printed in POC_SPEC.md section 4
# ======================================================================================
REPORTED = {
    # --- composition, percent of disposed waste -----------------------------------
    "comp_wood":            3.7,     # "wood 3.7"
    "comp_pulp_paper":     19.4,     # "pulp/paper 19.4"
    "comp_food":           28.2,     # "food 28.2"
    "comp_textile":         6.2,     # "textile 6.2"
    "comp_garden":          0.0,     # "garden 0"
    "comp_inert":          42.5,     # "glass/plastic/metal/inert 42.5"

    # --- emission factors k_j, t CH4 per t waste ----------------------------------
    "k_paper_textiles":    0.045,    # "paper-textiles 0.045"
    "k_wood":              0.025,    # "wood 0.025"
    "k_garden":            0.065,    # "garden 0.065"
    "k_food":              0.085,    # "food 0.085"

    # --- normalisation factors ----------------------------------------------------
    "F":                   0.5,      # "F = 0.5"
    "MCF":                 0.8,      # "MCF = 0.8 (site classed unmanaged, depth > 5 m)"
    "DOCf":                0.5,      # "DOCf = 0.5"
}

# Documented waste tonnages. Each is REPORTED, with the year the PDD attributes it to.
TONNAGE_REPORTED = {
    1999: 787_739.0,
    2008: 4_068_058.0,
    2013: 1_557_955.0,     # "1,557,955 (2011-13)" - most recent documented annual figure
}

# POC_SPEC.md section 2.1 - a documented CONFLICT that must be shown, not resolved silently.
#   PDD       : 10,261 t/day
#   GE (2013) : ~5,000 t/day
TONNAGE_CONFLICT = {
    "source_a": {"label": "PDD section 2.1", "value_t_per_day": 10_261.0,
                 "value_t_per_yr": 10_261.0 * 365.0,
                 "caveat": 'PDD text reads "10261 1 tonnes" - flagged as a possible '
                           'footnote-extraction artefact (open item O-8)'},
    "source_b": {"label": "GE (2013) section 2.1", "value_t_per_day": 5_000.0,
                 "value_t_per_yr": 5_000.0 * 365.0,
                 "caveat": "approximate, written as '~5,000 t/day'"},
}

# Infrastructure documented in section 4. No OPERATIONAL data accompanies it.
INFRA_REPORTED = {
    "piping_km": "> 20 km",
    "wells_m": 22,
    "flare_nm3_per_h": 6_000,
    "engine_mw": 1.0,
    "engine_manufacturer": "Jenbacher",
    "commissioned": "January 2013",
}

# ======================================================================================
# 2. ASSUMPTIONS - declared, not silent. Nothing here is in the PDD.
# ======================================================================================
ASSUMPTIONS = {
    "A1_tonnage_sigma": {
        "class": "ASSUMPTION",
        "value": None,          # computed below
        "basis": "POC_SPEC.md 2.1 documents three mutually inconsistent tonnages: "
                 "1,557,955 t/yr (2011-13), 1,825,000 t/yr (GE 2013 ~5,000 t/day) and "
                 "3,745,265 t/yr (PDD 10,261 t/day). Modelled as a uniform distribution "
                 "over the documented span and converted to a 1-sigma equivalent.",
        "kind": "uniform range -> 1 sigma, (hi-lo)/sqrt(12)",
    },
    "A2_F_sigma": {
        "class": "ASSUMPTION",
        "value": 0.0577,
        "basis": "IPCC 2006 Vol.5 Ch.3 quotes F in the range 0.4-0.6 for mixed municipal "
                 "waste. sigma = (0.6-0.4)/sqrt(12) = 0.0577. The PDD states only 0.5.",
        "kind": "uniform range -> 1 sigma",
    },
    "A3_DOCf_sigma": {
        "class": "ASSUMPTION",
        "value": 0.0577,
        "basis": "FOD e_0 (fraction of DOC decomposing anaerobically) is quoted 0.4-0.6 "
                 "for this waste mix. sigma = 0.0577. The PDD states only 0.5.",
        "kind": "uniform range -> 1 sigma",
    },
    "A4_MCF_sigma": {
        "class": "ASSUMPTION",
        "value": 0.05,
        "basis": "IPCC 2006 Table 3.1 gives MCF = 0.8 for unmanaged landfill >5 m. No "
                 "range is tabulated, so +/-0.05 is taken as an order-of-magnitude "
                 "engineering uncertainty on a single IPCC point value.",
        "kind": "engineering judgement",
    },
    "A5_composition_sigma": {
        "class": "MISSING",
        "value": None,
        "basis": "The PDD prints composition percentages with no stated precision and no "
                 "range. No defensible sigma can be attached. Carried as an explicit gap, "
                 "NOT as zero.",
        "kind": "MISSING - blocks a completeness claim",
    },
    "A6_kj_sigma": {
        "class": "MISSING",
        "value": None,
        "basis": "The PDD prints k_j as point values with no range. No defensible sigma "
                 "can be attached. Carried as an explicit gap, NOT as zero.",
        "kind": "MISSING - blocks a completeness claim",
    },
    "A7_extrapolation_years": {
        "class": "ASSUMPTION",
        "value": 10.0,
        "basis": "The most recent documented tonnage is 2011-13. Output years are 2023 and "
                 "2024, i.e. 10-13 years later. No documented tonnage exists for 2023-2024.",
        "kind": "EXTRAPOLATION - flagged, not modelled as growth",
    },
    "A8_GWP_CH4": {
        "class": "ASSUMPTION",
        "value": 27.0,
        "basis": "AR6 GWP100 for BIOGENIC methane = 27.0. Landfill methane is biogenic. "
                 "AR5 (28) and AR4 (25, the CDM-period value) are reported alongside "
                 "because the PDD and the Carbon Mapper benchmark both sit in the AR4 era.",
        "kind": "reporting convention - all three reported",
    },
    "A9_LHV_CH4": {
        "class": "ASSUMPTION",
        "value": 50.0,       # MJ/kg
        "basis": "Lower heating value of natural gas used for genset sizing. Used ONLY in "
                 "the nameplate-bound envelope, never in E1/E3.",
        "kind": "engineering judgement - bound only",
    },
    "A10_engine_efficiency": {
        "class": "ASSUMPTION",
        "value": 0.40,
        "basis": "Electrical efficiency of a 1 MW Jenbacher S312 genset at full load. Used "
                 "ONLY in the nameplate-bound envelope, never in E1/E3.",
        "kind": "engineering judgement - bound only",
    },
    "A11_raw_lfg_lhv": {
        "class": "ASSUMPTION",
        "value": 19.5,       # MJ/Nm3
        "basis": "Raw landfill gas is ~55-60% CH4 by volume; LHV ~19-20 MJ/Nm3. Used ONLY "
                 "in the nameplate-bound envelope, never in E1/E3.",
        "kind": "engineering judgement - bound only",
    },
    "A12_flare_destruction": {
        "class": "ASSUMPTION",
        "value": 0.995,
        "basis": "Enclosed gas flare destruction efficiency. Used ONLY in the nameplate-"
                 "bound envelope, never in E1/E3.",
        "kind": "engineering judgement - bound only",
    },
}

# ======================================================================================
# 3. MISSING REGISTER - required by the method, absent from the documented inputs
# ======================================================================================
MISSING_FIELDS = [
    {"id": "M1", "field": "gas_capture_efficiency",
     "needed_for": "net CH4 to atmosphere = gross x (1 - capture) - destroyed",
     "why": "A flare, 22 m wells and >20 km of piping are documented, but the fraction of "
            "generated methane actually collected is not reported anywhere in the PDD "
            "inputs available to this PoC.",
     "effect": "NET EMISSIONS NOT COMPUTABLE. Only the gross generation inventory is produced.",
     "severity": "blocking-for-net"},
    {"id": "M2", "field": "flare_utilisation / hours_operated",
     "needed_for": "CH4 destroyed by the flare",
     "why": "6,000 Nm3/h is a NAMEPLATE rating, not an operating rate. No uptime data.",
     "effect": "The nameplate-bound envelope (below) shows nameplate capacity exceeds total "
               "generation, proving nameplate cannot be used as an operating rate.",
     "severity": "blocking-for-net"},
    {"id": "M3", "field": "engine_hours_operated / load_factor",
     "needed_for": "CH4 destroyed by the Jenbacher set",
     "why": "1 MW nameplate is documented; no operating hours or load factor.",
     "effect": "Same as M2.",
     "severity": "blocking-for-net"},
    {"id": "M4", "field": "raw_gas_CH4_content",
     "needed_for": "converting Nm3 of raw gas to kg CH4",
     "why": "Not reported. The bound envelope therefore spans both pure-CH4 and raw-LFG "
            "assumptions.",
     "effect": "Envelope widened; no point estimate possible.",
     "severity": "blocking-for-net"},
    {"id": "M5", "field": "waste_tonnage_2023_2024",
     "needed_for": "any 2023 or 2024 activity figure",
     "why": "Last documented annual tonnage is 2011-13. CDM verified data ends 18/11/2019.",
     "effect": "2023 and 2024 are EXTRAPOLATIONS of the 2011-13 figure, flagged as such.",
     "severity": "blocking-for-current-year"},
    {"id": "M6", "field": "composition_uncertainty",
     "needed_for": "sigma on the waste mix",
     "why": "Percentages printed without precision or range.",
     "effect": "Cannot claim completeness on composition.",
     "severity": "degrades-confidence"},
    {"id": "M7", "field": "kj_uncertainty",
     "needed_for": "sigma on the emission factors",
     "why": "k_j printed as point values without range.",
     "effect": "Cannot claim completeness on k_j.",
     "severity": "degrades-confidence"},
    {"id": "M8", "field": "landfill_operational_status_2023_2024",
     "needed_for": "whether the generation inventory applies at all",
     "why": "Open item O-1: only a news snippet says Dubai closes all landfills by end-2027 "
            "and 'five sites already shut'. It is unknown whether Al Qusais still operated.",
     "effect": "If the site closed before 2023, E1 for 2023/2024 is void, not merely "
               "extrapolated.",
     "severity": "could-void-the-result"},
]

# Every register entry is, by construction, a field the method requires and the
# documented inputs do not contain. Stamp the provenance class so downstream
# consumers never have to infer it.
for _m in MISSING_FIELDS:
    _m["class"] = "MISSING"
assert len(MISSING_FIELDS) == 8, f"missing register changed: {len(MISSING_FIELDS)}"

# The single most important structural finding of this stage.
INFRA_CONFLICT = {
    "statement": "The site is documented as BOTH 'unmanaged' (which is the only condition "
                 "under which IPCC assigns MCF = 0.8) AND equipped with gas collection, a "
                 "6,000 Nm3/h flare and a 1 MW Jenbacher set commissioned January 2013.",
    "consequence": "MCF = 0.8 is a GENERATION-side factor. Applying it to obtain an "
                   "emission-to-atmosphere figure would be wrong at a site with collection "
                   "hardware. E1 is therefore published as a gross generation inventory and "
                   "the gross-to-net step is left explicitly uncomputed.",
    "not_resolved_by": "Choosing a different MCF. No capture or destruction efficiency is "
                       "documented, so no value can be justified.",
}

# ======================================================================================
# 4. THE CHAIN
# ======================================================================================
# category -> (composition key, k_j key, k_j value, note)
CATEGORIES = [
    ("wood",             "comp_wood",         "k_wood",           REPORTED["k_wood"],
     "k_wood = 0.025"),
    ("pulp_paper",       "comp_pulp_paper",   "k_paper_textiles", REPORTED["k_paper_textiles"],
     "shares the paper-textiles factor"),
    ("food",             "comp_food",         "k_food",           REPORTED["k_food"],
     "k_food = 0.085"),
    ("textile",          "comp_textile",      "k_paper_textiles", REPORTED["k_paper_textiles"],
     "shares the paper-textiles factor"),
    ("garden",           "comp_garden",       "k_garden",         REPORTED["k_garden"],
     "zero share in this waste stream"),
    ("glass_plastic_metal_inert", "comp_inert", None,             0.0,
     "no degradable organic carbon -> k = 0"),
]


def build_category_table():
    """Per-category activity and its contribution. Deterministic from REPORTED inputs."""
    rows = []
    comp_total = sum(REPORTED[c[1]] for c in CATEGORIES)
    assert abs(comp_total - 100.0) < 1e-9, f"composition does not sum to 100: {comp_total}"
    for name, ck, kk, kv, note in CATEGORIES:
        rows.append({
            "category": name,
            "composition_pct": REPORTED[ck],
            "composition_class": "REPORTED",
            "k_j_t_ch4_per_t": kv,
            "k_j_class": "REPORTED" if kk else "DERIVED (k=0: no degradable organic carbon)",
            "note": note,
        })
    return rows, comp_total


def blended_k(cats):
    """K = SUM_j f_j * k_j  - the waste-weighted emission factor, unitless."""
    return sum(c["composition_pct"] / 100.0 * c["k_j_t_ch4_per_t"] for c in cats)


def e1_chain(tonnage_t_per_yr, F, DOCf, MCF, cats):
    """E_CH4 [t/yr] = W * K * F * DOCf * MCF, plus the full per-category breakdown."""
    K = blended_k(cats)
    scale = F * DOCf * MCF
    per_cat = []
    for c in cats:
        w_j = tonnage_t_per_yr * c["composition_pct"] / 100.0
        e_j = w_j * c["k_j_t_ch4_per_t"] * scale
        per_cat.append(dict(category=c["category"], W_j_t_per_yr=w_j,
                            composition_pct=c["composition_pct"],
                            k_j=c["k_j_t_ch4_per_t"], E_ch4_t_per_yr=e_j,
                            share_pct=(100.0 * e_j / (tonnage_t_per_yr * K * scale)
                                       if tonnage_t_per_yr * K * scale else 0.0)))
    total_t_per_yr = tonnage_t_per_yr * K * scale
    return {
        "tonnage_t_per_yr": tonnage_t_per_yr,
        "K_waste_weighted_k": K,
        "F": F, "DOCf": DOCf, "MCF": MCF,
        "normalisation_scale_F_DOCf_MCF": scale,
        "E_ch4_t_per_yr": total_t_per_yr,
        "E_ch4_kg_per_h": total_t_per_yr * 1000.0 / 8760.0,
        "per_category": per_cat,
    }


def sigma_budget(W_lo, W_hi, W_central, F, DOCf, MCF):
    """First-order (Gaussian) propagation of relative uncertainties, in quadrature.

    Only terms with a defensible sigma are included. MISSING terms are reported
    separately and are NOT silently treated as zero.
    """
    sig_W = (W_hi - W_lo) / math.sqrt(12.0)
    terms = {
        "tonnage_W": {"class": "ASSUMPTION A1", "rel_sigma": sig_W / W_central,
                      "note": f"uniform over documented [{W_lo:,.0f}, {W_hi:,.0f}] t/yr"},
        "F": {"class": "ASSUMPTION A2", "rel_sigma": ASSUMPTIONS["A2_F_sigma"]["value"] / F},
        "DOCf": {"class": "ASSUMPTION A3",
                 "rel_sigma": ASSUMPTIONS["A3_DOCf_sigma"]["value"] / DOCf},
        "MCF": {"class": "ASSUMPTION A4", "rel_sigma": ASSUMPTIONS["A4_MCF_sigma"]["value"] / MCF},
    }
    var = sum(t["rel_sigma"] ** 2 for t in terms.values())
    return terms, math.sqrt(var)


def kg_h_to_t_per_yr(kg_per_h):
    """kg/h -> t/yr.  1 kg/h x 8760 h = 8760 kg/yr = 8.76 t/yr."""
    return kg_per_h * 8760.0 / 1000.0


def nameplate_bound_envelope(generated_t_ch4_per_yr):
    """DIAGNOSTIC ONLY. What the documented flare and engine nameplate COULD destroy if
    run continuously at assumed efficiencies. This is an upper bound, not an estimate,
    and it is excluded from E1/E3 and from reconciliation.

    Unit path, stated explicitly:
        flare : Nm3/h x MJ/Nm3 = MJ/h ; / (MJ/kg) = kg/h
        engine: MW / eta       = MW thermal = MJ/s ; / (MJ/kg) = kg/s ; x3600 = kg/h
    """
    lhv = ASSUMPTIONS["A9_LHV_CH4"]["value"]                 # MJ per kg CH4
    eta = ASSUMPTIONS["A10_engine_efficiency"]["value"]      # electrical efficiency
    lfg = ASSUMPTIONS["A11_raw_lfg_lhv"]["value"]            # MJ/Nm3, raw landfill gas
    flare_eff = ASSUMPTIONS["A12_flare_destruction"]["value"]
    q = INFRA_REPORTED["flare_nm3_per_h"]

    # --- flare, assuming the gas is pure methane (upper bound on mass destroyed) ---
    flare_pure_kg_h = q * 35.8 / lhv * flare_eff
    # --- flare, assuming raw landfill gas at ~19.5 MJ/Nm3 (lower bound on mass) ---
    flare_raw_kg_h = q * lfg / lhv * flare_eff
    # --- 1 MW genset held at nameplate, 8760 h/yr ---
    engine_kg_h = INFRA_REPORTED["engine_mw"] / eta / lhv * 3600.0

    env = {
        "class": "DIAGNOSTIC BOUND - not an evidence value, excluded from reconciliation",
        "flare_pure_CH4_assumption_t_ch4_per_yr": kg_h_to_t_per_yr(flare_pure_kg_h),
        "flare_raw_LFG_assumption_t_ch4_per_yr": kg_h_to_t_per_yr(flare_raw_kg_h),
        "engine_1MW_t_ch4_per_yr": kg_h_to_t_per_yr(engine_kg_h),
        "generated_t_ch4_per_yr": generated_t_ch4_per_yr,
    }
    env["flare_raw_vs_generated"] = (env["flare_raw_LFG_assumption_t_ch4_per_yr"]
                                    / generated_t_ch4_per_yr) if generated_t_ch4_per_yr else None
    env["flare_pure_vs_generated"] = (env["flare_pure_CH4_assumption_t_ch4_per_yr"]
                                     / generated_t_ch4_per_yr) if generated_t_ch4_per_yr else None
    return env


def main():
    cats, comp_total = build_category_table()
    K = blended_k(cats)
    F = REPORTED["F"]; DOCf = REPORTED["DOCf"]; MCF = REPORTED["MCF"]

    W_central = TONNAGE_REPORTED[2013]

    # TWO DISTINCT tonnage uncertainties, kept separate on purpose:
    #
    # (a) DEFINITIONAL CONFLICT - three documented claims about what this site receives
    #     "now". All three are current-period or near-current claims, so all three are
    #     candidates for a 2023/2024 figure. This becomes the 1-sigma term.
    CONFLICT_CANDIDATES = {
        "PDD 2011-13 annual": TONNAGE_REPORTED[2013],
        "GE (2013) ~5,000 t/day": TONNAGE_CONFLICT["source_b"]["value_t_per_yr"],
        "PDD section 2.1 10,261 t/day": TONNAGE_CONFLICT["source_a"]["value_t_per_yr"],
    }
    W_lo = min(CONFLICT_CANDIDATES.values())
    W_hi = max(CONFLICT_CANDIDATES.values())
    ASSUMPTIONS["A1_tonnage_sigma"]["value"] = (W_hi - W_lo) / math.sqrt(12.0)
    ASSUMPTIONS["A1_tonnage_sigma"]["candidates"] = CONFLICT_CANDIDATES
    ASSUMPTIONS["A1_tonnage_sigma"]["excludes"] = (
        "The 1999 (787,739 t/yr) and 2008 (4,068,058 t/yr) tonnages are NOT folded into "
        "this 1-sigma term. They are historical facts about a different year, not "
        "measurements of 2023/2024. They are reported separately as a temporal-variability "
        "scenario band, because a 5x historical swing does demonstrate that tonnage at this "
        "site is not stable, but it is a different kind of uncertainty from a definitional "
        "conflict between two documents describing the same period."
    )
    T_hist_lo = min(TONNAGE_REPORTED.values())
    T_hist_hi = max(TONNAGE_REPORTED.values())

    print("=" * 116)
    print("S3 - E1 BOTTOM-UP CHAIN (IPCC 2006 Vol.5 Ch.3 FOD, as parameterised by the PDD)")
    print("=" * 116)
    print(f"\ncomposition sums to {comp_total:.1f} %  ->  degradable organic fraction "
          f"{100.0 - REPORTED['comp_inert']:.1f} %")
    print(f"{'category':<30}{'comp %':>9}{'k_j':>9}{'W_j t/yr':>15}{'E_CH4 t/yr':>14}{'share %':>9}")
    print("-" * 116)

    e1 = e1_chain(W_central, F, DOCf, MCF, cats)
    for c in e1["per_category"]:
        print(f"{c['category']:<30}{c['composition_pct']:9.1f}{c['k_j']:9.3f}"
              f"{c['W_j_t_per_yr']:15,.0f}{c['E_ch4_t_per_yr']:14,.1f}{c['share_pct']:9.1f}")
    print("-" * 116)
    print(f"{'TOTAL':<30}{comp_total:9.1f}{K:9.5f}{W_central:15,.0f}"
          f"{e1['E_ch4_t_per_yr']:14,.1f}{100.0:9.1f}")

    terms, rel_sig = sigma_budget(W_lo, W_hi, W_central, F, DOCf, MCF)
    sigma_abs = e1["E_ch4_kg_per_h"] * rel_sig
    print(f"\n  K (waste-weighted k_j)        = {K:.6f} t CH4/t waste")
    print(f"  scale = F x DOCf x MCF        = {F} x {DOCf} x {MCF} = {e1['normalisation_scale_F_DOCf_MCF']:.4f}")
    print(f"  E1 gross CH4                  = {e1['E_ch4_t_per_yr']:,.1f} t/yr")
    print(f"                                  = {e1['E_ch4_kg_per_h']:,.1f} kg/h")

    print(f"\n  UNCERTAINTY BUDGET (relative, quadrature; {len(terms)} terms)")
    print(f"  {'term':<14}{'class':<18}{'rel sigma':>11}{'contribution':>14}")
    print("  " + "-" * 57)
    for k, t in terms.items():
        print(f"  {k:<14}{t['class']:<18}{t['rel_sigma']:11.4f}"
              f"{100*t['rel_sigma']**2/rel_sig**2:13.1f}%")
    print("  " + "-" * 57)
    print(f"  {'COMBINED':<14}{'':<18}{rel_sig:11.4f}{100.0:13.1f}%")
    print(f"  MISSING (no sigma derivable, NOT counted as zero): composition precision, k_j range")
    print(f"\n  E1 = {e1['E_ch4_kg_per_h']:,.1f} +/- {sigma_abs:,.1f} kg CH4/h  "
          f"({100*rel_sig:.0f} % relative)")
    print(f"  and is therefore NOT reported as a bare point estimate anywhere.")

    print(f"\n  TONNAGE - two SEPARATE uncertainties, deliberately not merged:")
    print(f"  (a) definitional conflict, folded into the 1-sigma above "
          f"({100*terms['tonnage_W']['rel_sigma']**2/rel_sig**2:.0f} % of total variance)")
    for lab, v in CONFLICT_CANDIDATES.items():
        print(f"        {lab:<32}{v:14,.0f} t/yr -> "
              f"{e1_chain(v,F,DOCf,MCF,cats)['E_ch4_kg_per_h']:8,.0f} kg/h")
    print(f"      uniform over [{W_lo:,.0f}, {W_hi:,.0f}] -> sigma = {W_hi/W_lo:.2f}x spread")
    print(f"  (b) temporal variability, NOT folded in, reported as a scenario band only:")
    print(f"        historical 1999..2008 swing        {T_hist_lo:14,.0f} .. {T_hist_hi:,.0f} t/yr"
          f" -> {e1_chain(T_hist_lo,F,DOCf,MCF,cats)['E_ch4_kg_per_h']:8,.0f} .. "
          f"{e1_chain(T_hist_hi,F,DOCf,MCF,cats)['E_ch4_kg_per_h']:,.0f} kg/h "
          f"({T_hist_hi/T_hist_lo:.2f}x)")
    print( "      a 14-year record shows tonnage at this site is not stable. A 2023/2024")
    print( "      figure therefore carries an unquantified drift on top of the 1-sigma above.")

    # ---------------- GWP conversion ----------------
    print("\n" + "=" * 116)
    print("CH4 -> tCO2e  (all three GWPs reported; none is a PoC output of its own)")
    print("=" * 116)
    print(f"  {'GWP100':<28}{'basis':<34}{'tCO2e/yr':>15}{'tCO2e/day':>13}")
    gwp = {
        "AR6 biogenic CH4 = 27.0": (27.0, "Paris/UNFCCC current reporting, biogenic"),
        "AR5 CH4 = 28.0": (28.0, "transitional reporting convention"),
        "AR4 CH4 = 25.0": (25.0, "the CDM / Kyoto era the PDD and CDM benchmarks sit in"),
    }
    gwp_out = {}
    for label, (v, basis) in gwp.items():
        tc = e1["E_ch4_t_per_yr"] * v
        gwp_out[label] = {"gwp": v, "basis": basis, "tco2e_per_yr": tc,
                          "tco2e_per_day": tc / 365.0}
        print(f"  {label:<28}{basis:<34}{tc:15,.1f}{tc/365.0:13,.1f}")
    primary = gwp_out["AR6 biogenic CH4 = 27.0"]

    # ---------------- historical series + extrapolation ----------------
    print("\n" + "=" * 116)
    print("TONNAGE SERIES AND EXTRAPOLATION")
    print("=" * 116)
    series = []
    print(f"  {'year':<8}{'source':<34}{'t/yr':>14}{'E_CH4 t/yr':>14}{'E_CH4 kg/h':>13}  flag")
    for yr in sorted(TONNAGE_REPORTED):
        e = e1_chain(TONNAGE_REPORTED[yr], F, DOCf, MCF, cats)
        series.append(dict(year=yr, basis="REPORTED", tonnage_t_per_yr=TONNAGE_REPORTED[yr],
                           E_ch4_t_per_yr=e["E_ch4_t_per_yr"],
                           E_ch4_kg_per_h=e["E_ch4_kg_per_h"],
                           tco2e_per_yr_ar6=e["E_ch4_t_per_yr"] * 27.0,
                           flag="reported, within CDM verified period" if yr < 2019
                                else "reported"))
        print(f"  {yr:<8}{'PDD '+str(yr)+' tonnage':<34}{TONNAGE_REPORTED[yr]:14,.0f}"
              f"{e['E_ch4_t_per_yr']:14,.1f}{e['E_ch4_kg_per_h']:13,.1f}  "
              f"{'reported' if yr<2019 else 'reported'}")
    for key, conf in TONNAGE_CONFLICT.items():
        e = e1_chain(conf["value_t_per_yr"], F, DOCf, MCF, cats)
        series.append(dict(year=2013, basis=f"REPORTED-CONFLICT ({conf['label']})",
                           tonnage_t_per_yr=conf["value_t_per_yr"],
                           E_ch4_t_per_yr=e["E_ch4_t_per_yr"],
                           E_ch4_kg_per_h=e["E_ch4_kg_per_h"],
                           tco2e_per_yr_ar6=e["E_ch4_t_per_yr"] * 27.0,
                           flag=f"CONFLICTING SOURCE - {conf['caveat']}"))
        print(f"  {'2013':<8}{conf['label']:<34}{conf['value_t_per_yr']:14,.0f}"
              f"{e['E_ch4_t_per_yr']:14,.1f}{e['E_ch4_kg_per_h']:13,.1f}  CONFLICTING SOURCE")
    for yr in (2023, 2024):
        e = e1_chain(W_central, F, DOCf, MCF, cats)
        series.append(dict(year=yr, basis="EXTRAPOLATION",
                           tonnage_t_per_yr=W_central,
                           E_ch4_t_per_yr=e["E_ch4_t_per_yr"],
                           E_ch4_kg_per_h=e["E_ch4_kg_per_h"],
                           tco2e_per_yr_ar6=e["E_ch4_t_per_yr"] * 27.0,
                           flag="EXTRAPOLATION of the 2011-13 tonnage; CDM verified data "
                                "ends 18/11/2019; no documented 2023/2024 activity exists"))
        print(f"  {yr:<8}{'2011-13 tonnage carried forward':<34}{W_central:14,.0f}"
              f"{e['E_ch4_t_per_yr']:14,.1f}{e['E_ch4_kg_per_h']:13,.1f}  "
              f"** EXTRAPOLATION **")

    # ---------------- E3: independent activity-model path ----------------
    print("\n" + "=" * 116)
    print("E3 - ACTIVITY-BASED MODEL, recomputed by a deliberately different route")
    print("=" * 116)
    e3_tpd = W_central / 365.0
    e3_ef = K * F * DOCf * MCF
    e3_t_ch4 = e3_tpd * 365.0 * e3_ef
    e3_kg_h = e3_t_ch4 * 1000.0 / 8760.0
    print(f"  path: t/day ({e3_tpd:,.1f}) x 365 d/yr x blended EF ({e3_ef:.6f} t CH4/t)")
    print(f"        = {e3_t_ch4:,.1f} t CH4/yr = {e3_kg_h:,.1f} kg/h")
    rho_13 = 1.0 if abs(e3_kg_h - e1["E_ch4_kg_per_h"]) < 1e-9 else float("nan")
    print(f"\n  E3 / E1 = {e3_kg_h/e1['E_ch4_kg_per_h']:.12f}")
    print(f"  correlation(E1,E3) = {rho_13:.1f}  <-- DETERMINISTIC: E3 is an algebraic")
    print( "  rearrangement of the same REPORTED inputs. Treating E1 and E3 as independent")
    print( "  evidence would understate sigma_y. The spec section 5 forbids that.")

    # ---------------- E2 ----------------
    print("\n" + "=" * 116)
    print("E2 - OPERATIONAL / ENERGY INPUTS")
    print("=" * 116)
    env = nameplate_bound_envelope(e1["E_ch4_t_per_yr"])
    print(f"  documented: {'; '.join(f'{k}={v}' for k,v in INFRA_REPORTED.items())}")
    print(f"  AVAILABLE operational values: NONE. Fields M1-M4 are all missing.")
    print(f"\n  DIAGNOSTIC nameplate-bound envelope (NOT an estimate, excluded from E1/E3):")
    print(f"    flare 6,000 Nm3/h, pure-CH4 assumption   -> {env['flare_pure_CH4_assumption_t_ch4_per_yr']:>12,.0f} t CH4/yr")
    print(f"    flare 6,000 Nm3/h, raw-LFG assumption    -> {env['flare_raw_LFG_assumption_t_ch4_per_yr']:>12,.0f} t CH4/yr")
    print(f"    Jenbacher 1 MW at 40% eff, 8760 h/yr     -> {env['engine_1MW_t_ch4_per_yr']:>12,.0f} t CH4/yr")
    print(f"    gross generation (E1)                     -> {env['generated_t_ch4_per_yr']:>12,.0f} t CH4/yr")
    print(f"\n    raw-LFG flare nameplate / gross generation = "
          f"{env['flare_raw_vs_generated']:.2f}x")
    print( "    The flare nameplate exceeds total methane generated, under BOTH gas")
    print( "    assumptions. So 6,000 Nm3/h is a rating, not an operating rate, and no")
    print( "    destruction credit may be taken from it. This is why M1/M2 are blocking.")

    print("\n" + "=" * 116)
    print("INFRASTRUCTURE vs MCF CONFLICT")
    print("=" * 116)
    print(f"  {INFRA_CONFLICT['statement']}")
    print(f"\n  {INFRA_CONFLICT['consequence']}")

    # ---------------- write machine-readable outputs ----------------
    inputs_doc = {
        "_provenance_classes": {
            "REPORTED": "printed in POC_SPEC.md section 4, traceable to the UNFCCC PDD",
            "DERIVED": "computed here from REPORTED values by a stated formula",
            "ASSUMPTION": "chosen by this script; basis and kind recorded",
            "MISSING": "required by the method, absent from the documented inputs",
        },
        "_spec_source": SPEC_SOURCE,
        "reported_inputs": REPORTED,
        "tonnage_reported_t_per_yr": {str(k): v for k, v in TONNAGE_REPORTED.items()},
        "tonnage_conflict": TONNAGE_CONFLICT,
        "infrastructure_reported": INFRA_REPORTED,
        "category_table": cats,
        "composition_sum_pct": comp_total,
        "K_waste_weighted_k": K,
        "method": {
            "reference": "IPCC 2006 Guidelines, Volume 5, Chapter 3 (Waste), FOD",
            "equation": "E_CH4 = SUM_j W_j * k_j * F * DOCf * MCF",
            "units": "E_CH4 in t CH4/yr; k_j in t CH4 per t waste; W_j in t/yr",
            "note": "GENERATION-side (gross). Not an emission-to-atmosphere figure.",
        },
        "assumptions": ASSUMPTIONS,
        "missing_fields": MISSING_FIELDS,
        "infrastructure_conflict": INFRA_CONFLICT,
        "e4_usage": "NOT USED. E4 is null for this facility (S2 closed BLOCKED). No "
                    "withdrawn satellite figure is used as a facility measurement.",
    }
    with open(os.path.join(OUT, "pdd_inputs.json"), "w", encoding="utf-8") as fh:
        json.dump(inputs_doc, fh, indent=2, default=str)

    # e1_series.csv
    keys = ["year", "basis", "tonnage_t_per_yr", "E_ch4_t_per_yr", "E_ch4_kg_per_h",
            "tco2e_per_yr_ar6", "flag"]
    with open(os.path.join(OUT, "e1_series.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=keys, extrasaction="ignore")
        w.writeheader()
        for r in series:
            w.writerow(r)

    # e3_activity.csv
    with open(os.path.join(OUT, "e3_activity.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["evidence", "path", "tonnage_t_per_day", "blended_EF_t_ch4_per_t",
                    "E_ch4_t_per_yr", "E_ch4_kg_per_h", "tco2e_per_yr_ar6",
                    "correlation_with_E1", "status", "rung", "caveat"])
        w.writerow(["E3", "t/day x 365 x blended EF", round(e3_tpd, 3), round(e3_ef, 8),
                    round(e3_t_ch4, 2), round(e3_kg_h, 2), round(e3_t_ch4 * 27.0, 1),
                    1.0, "synthetic", "estimated",
                    "algebraic rearrangement of E1's inputs; rho=1 by construction"])

    # e2_operational.csv
    with open(os.path.join(OUT, "e2_operational.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["field", "value", "class", "source", "effect"])
        for m in MISSING_FIELDS[:4]:
            w.writerow([m["field"], "", m["class"], "POC_SPEC.md 4 (absent)",
                        m["effect"]])
        for k, v in INFRA_REPORTED.items():
            w.writerow([k, v, "REPORTED", SPEC_SOURCE, "nameplate only - no operating data"])

    # evidence_rows.csv -- the machine-readable table for S4
    with open(os.path.join(OUT, "evidence_rows.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["evidence_id", "role", "status", "rung", "tier", "value_ch4_kg_per_h",
                    "sigma_ch4_kg_per_h", "value_tco2e_per_yr", "sigma_tco2e_per_yr",
                    "available", "source", "verify", "caveat"])
        w.writerow(["E1", "bottom_up_waste_model_ACM0001_IPCC_FOD", "verified", "estimated",
                    "A", round(e1["E_ch4_kg_per_h"], 2), round(sigma_abs, 2),
                    round(primary["tco2e_per_yr"], 1), round(sigma_abs * 27.0 * 8760 / 1000, 1),
                    "TRUE", "UNFCCC PDD via POC_SPEC.md 4", "SGS validation report, to 2019",
                    "GROSS GENERATION inventory. Extrapolated from 2011-13 tonnage. "
                    "NOT an emission-to-atmosphere figure: gas collection is documented "
                    "but capture efficiency is not, so net emissions are not computable."])
        w.writerow(["E2", "operational_energy_inputs", "synthetic", "estimated", "A",
                    "", "", "", "", "FALSE",
                    "POC_SPEC.md 4 infrastructure list only",
                    "no operating data exists for 2023-2024",
                    "nameplate only: >20 km piping, 22 m wells, flare 6,000 Nm3/h, "
                    "1 MW Jenbacher (Jan 2013). Fields M1-M4 MISSING. Contributes no "
                    "value. Must NOT be assigned a zero."])
        w.writerow(["E3", "activity_based_model", "synthetic", "estimated", "A",
                    round(e3_kg_h, 2), round(sigma_abs, 2), round(e3_t_ch4 * 27.0, 1),
                    round(sigma_abs * 27.0 * 8760 / 1000, 1), "TRUE",
                    "derived from PDD activity data", "same inputs as E1",
                    "rho(E1,E3) = 1.0 by construction. NOT independent evidence. "
                    "Its correlation must enter sigma_y (POC_SPEC.md section 5)."])
        w.writerow(["E4", "satellite_retrieval", "reported", "estimated", "A",
                    "", "", "", "", "FALSE",
                    "EMITL2BCH4ENH.002 + POWER + Open-Meteo", "S2 closed BLOCKED",
                    "NULL / NON-DETECT: no component inside the facility AOI passed the "
                    "pre-registered filters on any of the 5 overpasses. No satellite "
                    "number exists. The engine must not manufacture one."])
        w.writerow(["E5", "independent_reference_measurement", "missing", "", "",
                    "", "", "", "", "FALSE",
                    "CDM baseline is model-based, not measured", "unavailable at this facility",
                    "Used only as a labelled External Benchmark. Caps confidence at 75%."])

    print(f"\nwrote {OUT}\\pdd_inputs.json, e1_series.csv, e3_activity.csv, "
          f"e2_operational.csv, evidence_rows.csv")
    return dict(e1=e1, sigma_abs=sigma_abs, rel_sig=rel_sig, e3_kg_h=e3_kg_h,
                K=K, comp_total=comp_total, W_central=W_central, W_lo=W_lo, W_hi=W_hi,
                terms=terms, primary=primary, env=env, series=series)


if __name__ == "__main__":
    main()
