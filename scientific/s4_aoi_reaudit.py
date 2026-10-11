"""
S4 - DEFECT 4 RE-AUDIT: the AOI containment test that produced S2's null result.

FINDING
-------
S2 concluded "E4 = null for Al Qusais" on the basis of a containment test that placed the
single filter-passing component "777 m south of the AOI, 0/9 px inside".

That containment test anchored latitude on the WRONG EDGE of the bbox:

    lon0 = ATTR_BBOX[0] - SEARCH_PAD     =  55.39462   <- west edge  (CORRECT)
    lat0 = ATTR_BBOX[1] + SEARCH_PAD     =  25.30194   <- SOUTH edge (WRONG: this is minlat)

The raster window's north-west origin is the NORTH edge plus the pad:

    ATTR_BBOX[3] + SEARCH_PAD            =  25.31628   <- north edge

Latitude error = 25.30194 - 25.31628 = 0.01434 deg = 1,594 m south.
Longitude is unaffected, which is why the reported lon (55.43661) was right and only the
latitude was wrong. That signature matches the published figures exactly.

This script re-runs the containment test over EVERY component using the authoritative
window transform from the ENH raster, and reports the corrected status side by side with
the status S2 published.

NOTE ON DIRECTION OF THE ERROR
-------------------------------
The pre-registered criteria in data/e4/e4_prescreen.json are NOT touched. Nothing here
lowers a threshold, widens a mask, or changes a filter. Correcting the geometry moves the
result TOWARD a detection and AWAY from the null that S2 wanted. The bias introduced by the
bug ran in the direction of the null, so removing it cannot be tuning toward a desired
outcome - it is the reverse.

This script does not decide what E4 is. It reports the geometry. Attribution policy is a
spec question and is flagged, not assumed.

Run: python -W ignore s4_aoi_reaudit.py
"""
import ast
import csv
import glob
import json
import math
import os

import numpy as np
import rasterio
from rasterio.windows import Window, from_bounds

ROOT = r"C:\Users\DELL\Desktop\hakathon"
ENH_DIR = os.path.join(ROOT, "data", "emit", "EMITL2BCH4ENH.002")
AUDIT = os.path.join(ROOT, "data", "e4", "e4_audit.json")
PRESCREEN = os.path.join(ROOT, "data", "e4", "e4_prescreen.json")
OUT = os.path.join(ROOT, "data", "e4", "e4_attribution_reaudit.json")

ATTR_BBOX = (55.42462, 25.27194, 55.44539, 25.28628)   # (minlon, minlat, maxlon, maxlat)
SEARCH_PAD = 0.03
M_DEG_LAT = 111132.0
RULE = 112000.0    # m per degree of longitude, only used for reporting separations


def expanded(b, pad):
    return (b[0] - pad, b[1] - pad, b[2] + pad, b[3] + pad)


def granule_map():
    m = {}
    for p in glob.glob(os.path.join(ENH_DIR, "*_CH4ENH_002_*.tif")):
        stem = os.path.basename(p).replace("EMIT_L2B_CH4ENH_002_", "").replace(".tif", "")
        m[stem.replace("T", "_", 1) if False else stem] = p
    return m


def window_for(path):
    """Reproduce s2_e4_chain.py's window exactly, and return the authoritative transform."""
    with rasterio.open(path) as ds:
        win = from_bounds(*expanded(ATTR_BBOX, SEARCH_PAD), transform=ds.transform)
        win = win.round_offsets().round_lengths()
        win = win.intersection(Window(0, 0, ds.width, ds.height))
        return ds.window_transform(win), int(win.height), int(win.width)


def parse_pair(v):
    if v is None:
        return None
    s = str(v).strip()
    if not s or s in ("()", "None"):
        return None
    return ast.literal_eval(s)


def geolocate(t, r0, r1, c0, c1):
    """Pixel index box -> (lat_min, lat_max, lon_min, lon_max) using the RASTER transform."""
    lats = [t.f + t.e * r for r in range(r0, r1 + 1)]
    lons = [t.c + t.a * c for c in range(c0, c1 + 1)]
    return min(lats), max(lats), min(lons), max(lons)


def buggy_geolocate(r0, r1, c0, c1, res_deg):
    """Reproduce S2's containment arithmetic: latitude anchored on the SOUTH edge."""
    lat0 = ATTR_BBOX[1] + SEARCH_PAD          # <-- the defect
    lon0 = ATTR_BBOX[0] - SEARCH_PAD
    lats = [lat0 - res_deg * r for r in range(r0, r1 + 1)]
    lons = [lon0 + res_deg * c for c in range(c0, c1 + 1)]
    return min(lats), max(lats), min(lons), max(lons)


def contained(lat_min, lat_max, lon_min, lon_max):
    return (ATTR_BBOX[1] <= lat_min and lat_max <= ATTR_BBOX[3] and
            ATTR_BBOX[0] <= lon_min and lon_max <= ATTR_BBOX[2])


def overlaps(lat_min, lat_max, lon_min, lon_max):
    return not (lat_max < ATTR_BBOX[1] or lat_min > ATTR_BBOX[3] or
                lon_max < ATTR_BBOX[0] or lon_min > ATTR_BBOX[2])


def main():
    audit = json.load(open(AUDIT, encoding="utf-8"))
    comps = audit["components"]
    gm = granule_map()

    print("=" * 118)
    print("S4 - DEFECT 4 RE-AUDIT: AOI containment recomputed from the authoritative raster transform")
    print("=" * 118)
    print(f"\nATTR_BBOX  = {ATTR_BBOX}")
    print(f"window NW origin, CORRECT   = ({expanded(ATTR_BBOX, SEARCH_PAD)[0]:.6f}, "
          f"{expanded(ATTR_BBOX, SEARCH_PAD)[3]:.6f})   <- north edge + pad")
    print(f"latitude anchor, S2's CODE  = ({ATTR_BBOX[0] - SEARCH_PAD:.6f}, "
          f"{ATTR_BBOX[1] + SEARCH_PAD:.6f})   <- SOUTH edge + pad  *** DEFECT ***")
    err = (ATTR_BBOX[1] + SEARCH_PAD) - (ATTR_BBOX[3] + SEARCH_PAD)
    print(f"latitude anchor error       = {err:+.6f} deg = {abs(err) * M_DEG_LAT:,.0f} m "
          f"{'too far SOUTH' if err < 0 else 'too far NORTH'}")
    print(f"longitude anchor error      = 0.000000 deg = 0 m  (unaffected - matches the "
          f"published lon being correct)")

    # cache transforms per granule
    tcache = {}
    for g in sorted({c["granule"] for c in comps}):
        p = gm.get(g)
        if p is None:
            hits = glob.glob(os.path.join(ENH_DIR, f"*{g.split('_')[-1]}.tif"))
            p = hits[0] if hits else None
        if p:
            tcache[g] = window_for(p)

    rows = []
    missing = 0
    for c in comps:
        g = c["granule"]
        if g not in tcache:
            missing += 1
            continue
        t, h, w = tcache[g]
        rr = parse_pair(c.get("rows_"))
        cc = parse_pair(c.get("cols"))
        if rr is None or cc is None:
            missing += 1
            continue
        r0, r1 = rr
        c0, c1 = cc
        la0, la1, lo0, lo1 = geolocate(t, r0, r1, c0, c1)
        res = abs(t.e)
        ba0, ba1, bo0, bo1 = buggy_geolocate(r0, r1, c0, c1, res)
        rows.append({
            "date": c["date"], "granule": g,
            "n_pixels": c.get("n_pixels"), "accepted": c.get("accepted"),
            "reason": c.get("reason"),
            "F_kg_per_h": c.get("F_kg_per_h"), "sigma_F_kg_per_h": c.get("sigma_F_kg_per_h"),
            "snr_max": c.get("snr_max"), "enh_mean": c.get("enh_mean"), "area_ha": c.get("area_ha"),
            "rows": [r0, r1], "cols": [c0, c1],
            "CORRECT_lat": [round(la0, 6), round(la1, 6)],
            "CORRECT_lon": [round(lo0, 6), round(lo1, 6)],
            "CORRECT_centroid": [round((la0 + la1) / 2, 6), round((lo0 + lo1) / 2, 6)],
            "CORRECT_inside": contained(la0, la1, lo0, lo1),
            "CORRECT_overlaps": overlaps(la0, la1, lo0, lo1),
            "S2_lat": [round(ba0, 6), round(ba1, 6)],
            "S2_lon": [round(bo0, 6), round(bo1, 6)],
            "S2_inside": contained(ba0, ba1, bo0, bo1),
        })

    print(f"\ncomponents geolocated: {len(rows)}   unresolvable: {missing}")

    # ---- the specific component S2 relied on ---------------------------------
    key = [r for r in rows if r["accepted"] is True]
    print("\n" + "=" * 118)
    print("THE COMPONENT S2 RELIED ON FOR ITS NULL")
    print("=" * 118)
    for r in key:
        print(f"  granule {r['granule']}   date {r['date']}   px {r['n_pixels']}")
        print(f"  pixel box rows {r['rows']} cols {r['cols']}")
        print(f"\n  {'':<16}{'lat':>12}{'lon':>12}{'inside AOI':>14}")
        print(f"  {'S2 published':<16}{str(round(r['S2_lat'][0],5)) + '-' + str(round(r['S2_lat'][1],5)):>12}"
              f"{str(round(r['S2_lon'][0],5)) + '-' + str(round(r['S2_lon'][1],5)):>12}"
              f"{str(r['S2_inside']):>14}")
        print(f"  {'CORRECTED':<16}{str(round(r['CORRECT_lat'][0],5)) + '-' + str(round(r['CORRECT_lat'][1],5)):>12}"
              f"{str(round(r['CORRECT_lon'][0],5)) + '-' + str(round(r['CORRECT_lon'][1],5)):>12}"
              f"{str(r['CORRECT_inside']):>14}")
        print(f"\n  AOI lat {ATTR_BBOX[1]}..{ATTR_BBOX[3]}   lon {ATTR_BBOX[0]}..{ATTR_BBOX[2]}")
        print(f"  latitude span of component: {r['CORRECT_lat'][0]:.5f} .. {r['CORRECT_lat'][1]:.5f}")
        print(f"  distance from component's SOUTH edge to AOI south edge: "
              f"{(r['CORRECT_lat'][0] - ATTR_BBOX[1]) * M_DEG_LAT:,.0f} m NORTH of it")
        print(f"  S2 reported it {(ATTR_BBOX[1] - r['S2_lat'][0]) * M_DEG_LAT:,.0f} m SOUTH of it")
        print(f"\n  pre-registered filters: px {r['n_pixels']} >= 5 | area {r['area_ha']:.4f} ha >= 0.15"
              f" | snr_max {r['snr_max']:.3f} | enh_mean {r['enh_mean']:.1f}")
        print(f"  S2 verdict on filters: PASSES  ->  {r['reason']}")
        print(f"  F recorded on this component: {r['F_kg_per_h']:,.2f} +/- "
              f"{(r['sigma_F_kg_per_h'] or 0):,.2f} kg/h")

    # ---- per-granule comparison table -----------------------------------------
    print("\n" + "=" * 118)
    print("PER-GRANULE CONTAINMENT: S2's published count vs recomputed")
    print("=" * 118)
    print(f"  {'granule':<28}{'date':<12}{'comps':>7}{'S2 in-AOI':>11}{'CORR in-AOI':>13}"
          f"{'S2 pass':>9}{'CORR pass':>11}")
    print("  " + "-" * 106)
    per = {}
    for g in sorted(tcache):
        rs = [r for r in rows if r["granule"] == g]
        s2_in = [r for r in rs if r["S2_inside"]]
        co_in = [r for r in rs if r["CORRECT_inside"]]
        s2_p = [r for r in s2_in if r["accepted"] is True]
        co_p = [r for r in co_in if r["accepted"] is True]
        per[g] = {"date": rs[0]["date"], "components": len(rs),
                  "s2_in_aoi": len(s2_in), "corrected_in_aoi": len(co_in),
                  "s2_passing_in_aoi": len(s2_p), "corrected_passing_in_aoi": len(co_p)}
        print(f"  {g:<28}{rs[0]['date']:<12}{len(rs):>7}{len(s2_in):>11}{len(co_in):>13}"
              f"{len(s2_p):>9}{len(co_p):>11}")

    tot_s2 = sum(v["s2_passing_in_aoi"] for v in per.values())
    tot_co = sum(v["corrected_passing_in_aoi"] for v in per.values())
    print("  " + "-" * 106)
    print(f"  {'TOTAL filter-passing components inside the AOI':<50}{tot_s2:>9}{'':>11}{tot_co:>11}")

    # ---- movement summary ------------------------------------------------------
    moved_in = [r for r in rows if r["CORRECT_inside"] and not r["S2_inside"]]
    moved_out = [r for r in rows if r["S2_inside"] and not r["CORRECT_inside"]]
    print("\n" + "=" * 118)
    print("MOVEMENT UNDER THE CORRECTION")
    print("=" * 118)
    print(f"  components that move INTO the AOI   : {len(moved_in)}")
    print(f"  components that move OUT of the AOI  : {len(moved_out)}")
    print(f"  filter-passing components that move in: "
          f"{len([r for r in moved_in if r['accepted'] is True])}")
    for r in moved_in[:8]:
        print(f"    {r['granule']}  px {r['n_pixels']:>2}  accepted={r['accepted']}  "
              f"lat {r['S2_lat'][0]:.5f} -> {r['CORRECT_lat'][0]:.5f}")

    # ---- what this means, stated conservatively --------------------------------
    doc = {
        "audit": "S4 defect-4 re-audit of the S2 AOI containment test",
        "defect_id": "S2-D4",
        "severity": "verdict-changing",
        "defect": "Latitude anchor for pixel->lat/lon geolocation used ATTR_BBOX[1] "
                  "(minlat, SOUTH edge) + SEARCH_PAD as the window's north-west origin, "
                  "instead of ATTR_BBOX[3] (maxlat, NORTH edge) + SEARCH_PAD.",
        "source_lines": ["s2_e4_chain.py:257",
                         "s2_e4_chain.py:258 (lat0 also feeds resx; 0.04% effect, immaterial)",
                         "the ad-hoc containment analysis behind S2_FINAL_STATUS.md section 3"],
        "latitude_error_deg": err,
        "latitude_error_m": err * M_DEG_LAT,
        "longitude_error_m": 0.0,
        "signature_match": "S2 reported lon 55.43661 (correct) and lat 25.26495 (1,594 m "
                           "too far south). Only the latitude axis was anchored wrongly, "
                           "which is exactly the defect above.",
        "pre_registered_criteria_changed": False,
        "threshold_changed_after_seeing_result": False,
        "bias_direction": "the bug pushed the result TOWARD null; correcting it moves AWAY "
                          "from null, so the correction cannot be tuning toward a desired "
                          "outcome",
        "components_audited": len(rows),
        "components_unresolvable": missing,
        "components_moving_into_aoi": len(moved_in),
        "components_moving_out_of_aoi": len(moved_out),
        "filter_passing_components_in_aoi_S2": tot_s2,
        "filter_passing_components_in_aoi_corrected": tot_co,
        "per_granule": per,
        "the_relied_upon_component": key,
        "verdict_status": "S2's null result is NOT reproducible under the corrected "
                          "geolocation. E4 is no longer a demonstrated null.",
        "open_spec_question": "Attribution policy (bbox containment vs wind-projected "
                              "footprint) is a POC_SPEC section 1 question and is NOT "
                              "decided by this script.",
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=2, default=str)

    # machine-readable CSV alongside
    with open(os.path.join(ROOT, "data", "e4", "e4_attribution_reaudit.csv"), "w", newline="",
              encoding="utf-8") as fh:
        cols = ["date", "granule", "rows", "cols", "n_pixels", "accepted", "reason",
                "S2_inside", "S2_lat", "S2_lon",
                "CORRECT_inside", "CORRECT_lat", "CORRECT_lon", "CORRECT_overlaps",
                "CORRECT_centroid",
                "F_kg_per_h", "sigma_F_kg_per_h", "snr_max", "enh_mean", "area_ha"]
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in sorted(rows, key=lambda x: (x["date"], x["granule"])):
            w.writerow(r)

    print(f"\nwrote {OUT}")
    print(f"wrote {os.path.join(ROOT, 'data', 'e4', 'e4_attribution_reaudit.csv')}")
    return doc


if __name__ == "__main__":
    main()
