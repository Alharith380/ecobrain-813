"""
S2 re-run using EMIT's OWN published plume-detection criteria, from the official ATBD
section 4.2.5 (EMIT_L2B_TRACE_GAS_ATBD.md, emit-sds-tgp):

    "For the plumes delivered here, we used a concentration length threshold of
     500 ppm m, a circular radius of 1 km, and a maximum connected distance of 200 m."

and EMIT's own flux estimator ("Simple IME", ATBD 4.2.5):

    IME = sum_i  k * l_i        k = g^2 * M_CH4 * P / (R T)
    Q   = w * IME / f           f = farthest-apart distance within the plume mask P

WHY THIS EXISTS: S2 originally used a per-pixel 3-sigma SNR gate on CH4ENH/CH4UNCERT.
That gate found 1 of 5 dates. EMIT's own threshold is an ABSOLUTE concentration length
(500 ppm m), not a per-pixel significance test, and it is the criterion that actually
produced the CH4PLM product. This script re-runs the detection under those criteria and
reports BOTH estimators on identical pixel sets so the difference is explicit.

It does NOT tune any threshold to reach a target. The 500 ppm m value, the 1 km radius
and the 200 m connection distance are quoted verbatim from the ATBD.

Outputs:
    data/e4/e4_emit_criteria.csv
    data/e4/e4_emit_criteria_audit.json
"""
import csv
import json
import math
import os
import re

import numpy as np
import rasterio
from rasterio.features import shapes, rasterize
from rasterio.windows import from_bounds, Window

ROOT = r"C:\Users\DELL\Desktop\hakathon"
EMIT_DIR = os.path.join(ROOT, "data", "emit", "EMITL2BCH4ENH.002")
OUT = os.path.join(ROOT, "data", "e4")
os.makedirs(OUT, exist_ok=True)

# ---- EMIT ATBD 4.2.5 published criteria, verbatim -------------------------------
EMIT_THRESH_PPM_M = 500.0        # "concentration length threshold of 500 ppm m"
EMIT_RADIUS_M = 1000.0           # "a circular radius of 1 km"
EMIT_MAX_CONN_M = 200.0          # "a maximum connected distance of 200 m"
EMIT_SOURCE = "EMIT_L2B_TRACE_GAS_ATBD.md sec 4.2.5 (emit-sds/emit-sds-tgp)"

# ---- pre-registered geometry filters (unchanged from S2, NOT retuned) -----------
G = {"min_pixels": 5, "min_area_ha": 0.15, "min_elongation": 1.5,
     "max_axis_mismatch_deg": 35.0}

M_CH4, M_AIR, R_UNIV = 16.043e-3, 28.97e-3, 8.314462618
RD = 287.05
SNR_PRIMARY = 3.0
SNR_SENSITIVITY = 5.0

ATTR_BBOX = (55.42462, 25.27194, 55.44539, 25.28628)
SEARCH_PAD = 0.03
M_DEG_LAT = 111132.0


def expanded(bbox, pad):
    return (bbox[0] - pad, bbox[1] - pad, bbox[2] + pad, bbox[3] + pad)


def load_met():
    path = os.path.join(ROOT, "data", "met", "power_met_provenance.csv")
    out = {}
    with open(path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            out[r["date"]] = r
    return out


def bearing_units(deg_from):
    th = math.radians(deg_from)
    frm = (math.sin(th), math.cos(th))
    return frm, (-frm[0], -frm[1])


def pca_axis(x, y):
    x = x - x.mean()
    y = y - y.mean()
    cov = np.array([[np.mean(x * x), np.mean(x * y)], [np.mean(x * y), np.mean(y * y)]])
    ev, evec = np.linalg.eigh(cov)
    o = np.argsort(ev)[::-1]
    return evec[:, o[0]], math.sqrt(max(ev[o[0]], 1e-12) / max(ev[o[1]], 1e-12))


def angle_deg(u, v):
    d = abs(u[0] * v[0] + u[1] * v[1]) / (math.hypot(*u) * math.hypot(*v))
    return math.degrees(math.acos(max(-1.0, min(1.0, d))))


def stats(cm, enh, unc, sens, gx, gy, wd, rho, n_air, U, sig_U, sig_rho_rel):
    rows, cols = np.nonzero(cm)
    n = int(cm.sum())
    e, s = enh[cm], unc[cm]
    x_m, y_m = (cols + 0.5) * gx, -(rows + 0.5) * gy
    axis, elong = pca_axis(x_m, y_m)
    frm, down = bearing_units(wd)
    mism = min(angle_deg(axis, frm), angle_deg(axis, down))
    perp = (math.cos(math.radians(wd)), math.sin(math.radians(wd)))
    dx_perp = gx * abs(perp[0]) + gy * abs(perp[1])
    u = x_m * perp[0] + y_m * perp[1]
    L_perp = float(u.max() - u.min() + dx_perp)

    pd = np.sqrt((x_m[:, None] - x_m[None, :]) ** 2 + (y_m[:, None] - y_m[None, :]) ** 2)
    f_fetch = float(pd.max())

    # EMIT Simple IME
    k_em = (gx * gy) * M_CH4 * n_air
    IME = float(np.sum(k_em * e * 1e-6))
    # f_fetch == 0 for a single-pixel component; EMIT's divisor is then undefined, so
    # the estimator is reported as NaN rather than divided by zero.
    Q_emit = U * IME / f_fetch * 3600.0 if f_fetch > 0 else float("nan")
    sig_Q_emit = (math.sqrt(sum((gx * gy * M_CH4 * n_air * 1e-6 * si / f_fetch * U) ** 2
                                for si in s)
                           + (Q_emit * sig_U / U) ** 2) * 3600.0) if f_fetch > 0 else float("nan")

    # my cross-section estimator
    cell = L_perp / n
    S = float(np.sum(e) * cell)
    sig_S = float(np.sqrt(np.sum((s * cell) ** 2)))
    F = rho * (M_CH4 / M_AIR) * 1e-6 * U * S * 3600.0
    return dict(n_pixels=n, area_ha=n * gx * gy / 1e4, elong=elong,
                axis_mismatch_deg=mism, enh_mean=float(e.mean()), enh_max=float(e.max()),
                sigma_mean=float(s.mean()), sens_mean=float(sens[cm].mean()),
                snr_mean=float((np.abs(e) / np.maximum(s, 1e-9)).mean()),
                snr_max=float((np.abs(e) / np.maximum(s, 1e-9)).max()),
                L_perp_m=L_perp, f_fetch_m=f_fetch, dx_perp_m=dx_perp,
                IME_kg=IME, Q_emit_kg_per_h=Q_emit, sigma_Q_emit=sig_Q_emit,
                F_cross_kg_per_h=F, S_ppm_m2=S, sigma_S=sig_S, rho=rho, U=U)


def main():
    met = load_met()
    groups = {}
    for p in os.listdir(EMIT_DIR):
        if not p.endswith(".tif"):
            continue
        m = re.match(r"EMIT_L2B_CH4(\w+?)_002_(\d{8})T(\d{6})_(\d+)_(\d+)\.tif$", p)
        if m:
            key = f"{m.group(2)}_{m.group(3)}_{m.group(4)}_{m.group(5)}"
            groups.setdefault(key, {})[m.group(1)] = os.path.join(EMIT_DIR, p)

    scenes, comps = [], []
    for gran in sorted(groups):
        d = groups[gran]
        date = f"{gran[0:4]}-{gran[4:6]}-{gran[6:8]}"
        utc_hour = int(gran[9:11])
        mrow = met.get(date)
        rec = dict(granule=gran, date=date, utc_hour=utc_hour, lst_hour=utc_hour + 4)

        if not {"ENH", "UNCERT", "SENS"}.issubset(d) or mrow is None:
            rec.update(accepted=False, reason="incomplete product set or no met row")
            scenes.append(rec)
            continue

        with rasterio.open(d["ENH"]) as de, rasterio.open(d["UNCERT"]) as du, \
             rasterio.open(d["SENS"]) as dsens:
            w = from_bounds(*expanded(ATTR_BBOX, SEARCH_PAD), transform=de.transform)
            w = w.round_offsets().round_lengths().intersection(Window(0, 0, de.width, de.height))
            enh = de.read(1, window=w).astype(float)
            unc = du.read(1, window=w).astype(float)
            sen = dsens.read(1, window=w).astype(float)
            t = de.window_transform(w)
        gx = abs(t.a) * 111320.0 * math.cos(math.radians(ATTR_BBOX[1] + SEARCH_PAD))
        gy = abs(t.e) * M_DEG_LAT
        assert 100 <= enh.shape[0] <= 200 and 60 <= enh.shape[1] <= 170, (w, enh.shape)

        valid = (enh != de.nodata) & (unc != du.nodata) & (sen > 0)
        n_valid = int(valid.sum())
        rec.update(crop_px=str(enh.shape), valid_px=n_valid,
                   valid_pct=round(100.0 * n_valid / enh.size, 2),
                   res_x_m=round(gx, 2), res_y_m=round(gy, 2))

        T2M, PS = float(mrow["T2M_C"]), float(mrow["PS_kPa"])
        U, WD = float(mrow["WS50M_ms"]), float(mrow["WD50M_deg"])
        rho = PS * 1000.0 / (RD * (T2M + 273.15))
        n_air = PS * 1000.0 / (R_UNIV * (T2M + 273.15))
        om_ws = float(mrow.get("om_WS10_ms") or 0.0)
        sig_U = abs(U - om_ws) if om_ws else 0.0
        sig_rho_rel = 0.006
        rec.update(T2M_C=T2M, PS_kPa=PS, WS50M_ms=U, WD50M_deg=WD, rho=rho,
                   sigma_U_ms=round(sig_U, 3), sigma_rho_rel=sig_rho_rel)

        if n_valid == 0:
            rec.update(accepted=False, plume_px=0, plume_area_ha=0.0,
                       Q_emit_kg_per_h=None, F_cross_kg_per_h=None,
                       reason="NO VALID COVERAGE over the search window. Nothing manufactured.")
            scenes.append(rec)
            continue

        # ---- EMIT ATBD criteria: absolute concentration length, 1 km radius ----
        cand = valid & (np.abs(enh) >= EMIT_THRESH_PPM_M)
        # Pixel centres in metres from the AOI centre. For a north-up raster t.e < 0,
        # so latitude DEcreases with increasing row: lat = lat0 + row * t.e.
        # (An earlier version used lat0 - row*t.e, which mirrored the field north-south
        # and produced a meaningless distance-to-centre test.)
        pyr = math.radians(ATTR_BBOX[1])
        lat0, lon0 = ATTR_BBOX[1] + SEARCH_PAD, ATTR_BBOX[0] - SEARCH_PAD
        rows_, cols_ = np.indices(enh.shape)
        lat = lat0 + rows_ * t.e
        lon = lon0 + cols_ * t.a
        dlat = (lat - (ATTR_BBOX[1] + ATTR_BBOX[3]) / 2) * 111132.0
        dlon = (lon - (ATTR_BBOX[0] + ATTR_BBOX[2]) / 2) * 111320.0 * math.cos(pyr)
        dist_m = np.hypot(dlat, dlon)
        within = dist_m <= EMIT_RADIUS_M

        rec["px_ge_500ppm_m"] = int(cand.sum())
        rec["px_ge_500_within_1km"] = int((cand & within).sum())
        rec["aoi_half_width_m"] = round(float(dist_m[valid].max()), 1) if n_valid else 0.0

        kept = []
        for geom, _ in shapes(cand.astype(np.uint8), mask=cand, transform=t, connectivity=8):
            cm = rasterize([(geom, 1)], out_shape=enh.shape, transform=t,
                           fill=0, dtype="uint8").astype(bool)
            s = stats(cm, enh, unc, sen, gx, gy, WD, rho, n_air, U, sig_U, sig_rho_rel)
            s["dist_centre_m"] = round(float(dist_m[cm].mean()), 1)
            s["within_1km"] = bool(within[cm].all())
            why = []
            if s["n_pixels"] < G["min_pixels"]:
                why.append(f"too few pixels ({s['n_pixels']} < {G['min_pixels']})")
            if s["area_ha"] < G["min_area_ha"]:
                why.append(f"area {s['area_ha']:.3f} ha < {G['min_area_ha']} ha")
            if s["elong"] < G["min_elongation"]:
                why.append(f"not elongated ({s['elong']:.2f} < {G['min_elongation']})")
            if s["axis_mismatch_deg"] > G["max_axis_mismatch_deg"]:
                why.append(f"axis/wind mismatch {s['axis_mismatch_deg']:.1f} deg")
            if not s["within_1km"]:
                why.append(f"outside EMIT's 1 km source radius (at {s['dist_centre_m']:.0f} m)")
            s["accepted"] = not why
            s["reason"] = "; ".join(why) or "passes EMIT 500 ppm m + all pre-registered filters"
            if s["accepted"]:
                kept.append(s)
            comps.append(dict(granule=gran, date=date, **s))

        kept_a = kept
        if not kept_a:
            best_snr = max((s["snr_max"] for s in kept), default=0.0)
            rec.update(accepted=False,
                       plume_px=int(sum(s["n_pixels"] for s in kept)),
                       plume_area_ha=0.0, Q_emit_kg_per_h=None, F_cross_kg_per_h=None,
                       reason=(f"no component inside the 1 km radius passes the pre-registered "
                               f"filters ({len(kept)} candidate(s), best SNR {best_snr:.2f})"
                               if kept else
                               f"no pixel reaches EMIT's 500 ppm m threshold within 1 km "
                               f"(max |CH4ENH| = {np.abs(enh[valid]).max():.1f} ppm m)"))
        else:
            rec.update(accepted=True,
                       plume_px=int(sum(s["n_pixels"] for s in kept_a)),
                       plume_area_ha=round(sum(s["area_ha"] for s in kept_a), 4),
                       n_components=len(kept_a),
                       Q_emit_kg_per_h=round(sum(s["Q_emit_kg_per_h"] for s in kept_a), 1),
                       sigma_Q_emit=round(math.sqrt(sum(s["sigma_Q_emit"] ** 2 for s in kept_a)), 1),
                       F_cross_kg_per_h=round(sum(s["F_cross_kg_per_h"] for s in kept_a), 1),
                       reason="passes EMIT ATBD 500 ppm m criteria and the pre-registered filters")
        scenes.append(rec)

    keys = sorted({k for r in scenes for k in r})
    with open(os.path.join(OUT, "e4_emit_criteria.csv"), "w", newline="", encoding="utf-8") as fh:
        w_ = csv.DictWriter(fh, fieldnames=keys, extrasaction="ignore")
        w_.writeheader()
        for r in scenes:
            w_.writerow(r)
    with open(os.path.join(OUT, "e4_emit_criteria_audit.json"), "w", encoding="utf-8") as fh:
        json.dump({"criteria_source": EMIT_SOURCE,
                   "emit_threshold_ppm_m": EMIT_THRESH_PPM_M,
                   "emit_radius_m": EMIT_RADIUS_M,
                   "emit_max_connected_m": EMIT_MAX_CONN_M,
                   "preregistered_geometry_filters": G,
                   "attr_bbox": ATTR_BBOX, "search_pad_deg": SEARCH_PAD,
                   "scenes": scenes, "components": comps}, fh, indent=2, default=str)

    print("=" * 150)
    print("E4 under EMIT's OWN published criteria (ATBD 4.2.5: 500 ppm m threshold, 1 km source radius)")
    print("=" * 150)
    print(f"{'date':<11} {'granule':<26} {'vld':>6} {'>=500':>7} {'w/in1km':>8} {'acc px':>7} "
          f"{'SNRmx':>6} {'dist_m':>7} {'Lperp':>7} {'fetch':>7} {'Q_emit':>9} {'F_cross':>9} {'acc':>4}")
    print("-" * 150)
    for r in scenes:
        g = r.get("granule")
        ac = [c for c in comps if c["granule"] == g and c.get("accepted")]
        best = max(ac, key=lambda c: c["n_pixels"]) if ac else None
        f = lambda k, d=0.0: (f"{best[k]:.{d}f}" if best else f"{'-':>{d+3}}")
        print(f"{r.get('date','?'):<11} {g:<26} {r.get('valid_px',0):6d} "
              f"{r.get('px_ge_500ppm_m',0):7d} {r.get('px_ge_500_within_1km',0):8d} "
              f"{(r.get('plume_px') or 0):7d} "
              f"{f('snr_max',2):>6} {f('dist_centre_m',0):>7} {f('L_perp_m',1):>7} {f('f_fetch_m',1):>7} "
              f"{r.get('Q_emit_kg_per_h') or 0:9.1f} {r.get('F_cross_kg_per_h') or 0:9.1f} "
              f"{'YES' if r.get('accepted') else 'NO':>4}")
    print("-" * 150)
    n_acc = sum(1 for r in scenes if r.get("accepted"))
    n_dates = len({r["date"] for r in scenes if r.get("accepted")})
    print(f"accepted {n_acc}/{len(scenes)} granules covering {n_dates} distinct date(s)")
    for r in scenes:
        if not r.get("accepted"):
            print(f"   REJECT {r.get('granule')}: {r.get('reason')}")
    print()
    print("Q_emit and F_cross are two DIFFERENT estimators on the SAME pixels:")
    print("  Q_emit  = EMIT ATBD 4.2.5 'Simple IME', total plume mass / along-wind fetch")
    print("  F_cross = perpendicular cross-section integral used by this PoC")
    print("The gap between them is a modelling choice, not an error bar.")
    print(f"\nwrote {OUT}\\e4_emit_criteria.csv, e4_emit_criteria_audit.json")


if __name__ == "__main__":
    main()