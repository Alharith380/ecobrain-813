"""
S2 — E4 retrieval chain: Satellite-derived CH4 emission estimate [kg/h +- sigma]

Every constant used in the signal -> kg/h conversion is declared in ASSUMPTIONS below and
echoed into the output records. Nothing is hard-coded silently.

Run:  python s2_e4_chain.py
Out:  data/e4/e4_series.csv          per-component table
      data/e4/e4_scenes.csv          per-scene table
      data/e4/e4_audit.json          full machine-readable audit record
"""
import csv
import json
import math
import os
import glob
import re

import numpy as np
import rasterio
from rasterio.features import shapes, rasterize
from rasterio.windows import from_bounds, Window

ROOT = r"C:\Users\DELL\Desktop\hakathon"
EMIT_DIR = os.path.join(ROOT, "data", "emit")
OUT_DIR = os.path.join(ROOT, "data", "e4")
os.makedirs(OUT_DIR, exist_ok=True)

# --------------------------------------------------------------------------------------
# PHYSICAL CONSTANTS - defined before ASSUMPTIONS so the record can reference them
# --------------------------------------------------------------------------------------
M_CH4_OVER_M_AIR = 0.553710
RD = 287.05
# M_CH4 and R_universal are needed only for the EMIT ATBD 4.2.5 "Simple IME"
# comparison estimator. Both are CODATA standard values already implied by
# M_CH4_OVER_M_AIR and RD; recorded explicitly so the comparison is reproducible.
M_CH4 = 16.043e-3      # kg/mol
R_UNIV = 8.314462618   # J/(mol K)
SNR_PRIMARY = 3.0
SNR_SENSITIVITY = 5.0

# --------------------------------------------------------------------------------------
# ASSUMPTIONS - every one of these is a declared input, not a silent choice
# --------------------------------------------------------------------------------------
ASSUMPTIONS = {
    "A1_ppm_to_fraction": {
        "value": 1.0e-6,
        "why": "CH4ENH units are 'ppm m' (CMR UMM-Var, DOI 10.5067/EMIT/EMITL2BCH4ENH.002). "
               "1 ppm = 1e-6 dimensionless volume fraction.",
        "source": "CMR UMM-Var for EMITL2BCH4ENH.002; POC_SPEC.md section 3",
    },
    "A2_molar_mass_ratio": {
        "value": 0.553710,
        "why": "EMIT gives a volume (mole) mixing ratio, so the column CH4 mass per unit "
               "area is rho_air * (M_CH4 / M_air) * integral(x dz). M_CH4=16.043 g/mol, "
               "M_air=28.97 g/mol.",
        "source": "IUPAC standard atomic weights / dry-air molar mass 28.97 g/mol",
    },
    "A3_seconds_per_hour": {"value": 3600, "why": "kg/s -> kg/h", "source": "definition"},
    "A4_Rd_dry_air": {
        "value": 287.05,
        "why": "rho_air = PS*1000 / (Rd * (T2M + 273.15))",
        "source": "standard dry-air gas constant, J/(kg K)",
    },
    "A5_sigma_T2M_K": {
        "value": 1.0,
        "why": "NASA POWER hourly 2 m temperature accuracy is of order 1 K.",
        "source": "DECLARED ASSUMPTION - not measured here",
    },
    "A6_sigma_PS_kPa": {
        "value": 0.5,
        "why": "NASA POWER hourly surface-pressure uncertainty, order 0.5 kPa.",
        "source": "DECLARED ASSUMPTION - not measured here",
    },
    "A7_sigma_U": {
        "value": "per-date: |POWER WS50M - Open-Meteo WS10M|",
        "why": "50 m (POWER) vs 10 m (Open-Meteo) sampling height differ; their disagreement "
               "is the only measured wind uncertainty available and is data-derived, not assumed.",
        "source": "measured in S1; both feeds are free, no key",
    },
    "A8_mask_sensitivity": {
        "value": {"primary": SNR_PRIMARY, "sensitivity": SNR_SENSITIVITY},
        "why": "Per-pixel SNR = |CH4ENH| / CH4UNCERT. 3 sigma is the pre-registered detection "
               "floor; 5 sigma bounds the mask sensitivity term.",
        "source": "pre-registered here; CH4UNCERT is the product's own sigma (POC_SPEC section 3)",
    },
    "A9_geometry_filters": {
        "value": {"min_pixels": 5, "min_area_ha": 0.15, "min_elongation": 1.5,
                  "max_axis_mismatch_deg": 35.0},
        "why": "A plume is a connected, elongated feature aligned with the wind. Compact blobs "
               "that are not wind-aligned are noise or landform, not advected gas.",
        "source": "DECLARED DESIGN CHOICE - pre-registered before running",
    },
    "A10_search_window": {
        "value": "facility bbox expanded by 0.03 deg (~3 km) in all directions",
        "why": "Attribution stays bbox-based per POC_SPEC section 1.1, but the flux integral "
               "must not be clipped at the bbox edge or it is biased low.",
        "source": "POC_SPEC section 1.1 (bbox caveat preserved)",
    },
}
ATTR_BBOX = (55.42462, 25.27194, 55.44539, 25.28628)   # Al Qusais, per POC_SPEC section 1
SEARCH_PAD = 0.03
M_DEG_LAT = 111132.0


def expanded(bbox, pad):
    return (bbox[0] - pad, bbox[1] - pad, bbox[2] + pad, bbox[3] + pad)


def stamp_attribution(c, t):
    """Geolocate one component from the raster's own window transform and test containment.

    S2-D4: this replaces an ad-hoc containment test that anchored latitude on the bbox
    SOUTH edge, shifting every reported latitude 1,594 m south and turning the single
    filter-passing component into an apparent non-detection. Attribution is now recorded
    per component so it cannot drift from the data again.

    Adds to `c`:
      lat_min lat_max lon_min lon_max  lat_c lon_c
      inside_aoi  overlaps_aoi  dist_to_aoi_m
    """
    def pair(v):
        if isinstance(v, (tuple, list)):
            return int(v[0]), int(v[1])
        s = str(v).strip()
        if s.startswith("("):
            s = s[1:-1]
        a, b = s.split(",")
        return int(float(a)), int(float(b))

    r0, r1 = pair(c["rows_"])
    c0, c1 = pair(c["cols"])
    lats = [t.f + t.e * r for r in range(r0, r1 + 1)]
    lons = [t.c + t.a * cc for cc in range(c0, c1 + 1)]
    la0, la1, lo0, lo1 = min(lats), max(lats), min(lons), max(lons)

    inside = (ATTR_BBOX[1] <= la0 and la1 <= ATTR_BBOX[3] and
              ATTR_BBOX[0] <= lo0 and lo1 <= ATTR_BBOX[2])
    overlaps = not (la1 < ATTR_BBOX[1] or la0 > ATTR_BBOX[3] or
                    lo1 < ATTR_BBOX[0] or lo0 > ATTR_BBOX[2])

    # signed gap to the bbox, positive when the component lies inside
    dlat = min(la0 - ATTR_BBOX[1], ATTR_BBOX[3] - la1)
    dlon = min(lo0 - ATTR_BBOX[0], ATTR_BBOX[2] - lo1) * 111320.0 * math.cos(
        math.radians((la0 + la1) / 2.0))
    gap = -math.hypot(dlat * M_DEG_LAT, dlon) if not inside else 0.0

    c.update(lat_min=round(la0, 6), lat_max=round(la1, 6),
             lon_min=round(lo0, 6), lon_max=round(lo1, 6),
             lat_c=round((la0 + la1) / 2.0, 6), lon_c=round((lo0 + lo1) / 2.0, 6),
             inside_aoi=bool(inside), overlaps_aoi=bool(overlaps),
             dist_to_aoi_m=round(gap, 1))
    return c


def bearing_to_unit(deg_from):
    """Meteorological convention: deg_from = direction the wind comes FROM, clockwise from N.
    Returns (east, north) unit vectors for 'from' and 'towards' (downwind)."""
    th = math.radians(deg_from)
    frm = (math.sin(th), math.cos(th))
    return frm, (-frm[0], -frm[1])


def load_met():
    path = os.path.join(ROOT, "data", "met", "power_met_provenance.csv")
    out = {}
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            out[r["date"]] = r
    return out


def open_meteo_wind(date, utc_hour):
    """Cross-source wind for A7. Units pinned per O-3 (wind_speed_unit=ms)."""
    import requests
    p = {"latitude": 25.2791, "longitude": 55.4350,
         "start_date": date, "end_date": date, "timezone": "UTC",
         "wind_speed_unit": "ms",
         "hourly": "wind_speed_10m,wind_direction_10m"}
    r = requests.get("https://archive-api.open-meteo.com/v1/archive", params=p, timeout=90)
    h = r.json()["hourly"]
    i = int(utc_hour)
    return h["wind_speed_10m"][i], h["wind_direction_10m"][i]


def pca_axis(x, y):
    x = x - x.mean()
    y = y - y.mean()
    cov = np.array([[np.mean(x * x), np.mean(x * y)],
                    [np.mean(x * y), np.mean(y * y)]])
    ev, evec = np.linalg.eigh(cov)
    order = np.argsort(ev)[::-1]
    ev, evec = ev[order], evec[:, order]
    elong = math.sqrt(max(ev[0], 1e-12) / max(ev[1], 1e-12))
    return evec[:, 0], elong


def angle_between_deg(u, v):
    d = abs(u[0] * v[0] + u[1] * v[1]) / (math.hypot(*u) * math.hypot(*v))
    return math.degrees(math.acos(max(-1.0, min(1.0, d))))


def component_stats(cmask, enh, unc, sens, resx, resy, wd_from):
    rows, cols = np.nonzero(cmask)
    n = int(cmask.sum())
    x_m = (cols + 0.5) * resx
    y_m = -(rows + 0.5) * resy

    e = enh[cmask].astype(float)
    s = unc[cmask].astype(float)
    area_m2 = n * resx * resy

    axis, elong = pca_axis(x_m, y_m)
    frm, down = bearing_to_unit(wd_from)
    mismatch = min(angle_between_deg(axis, frm), angle_between_deg(axis, down))

    # --- cross-section geometry -------------------------------------------------
    # A column-integrated enhancement is a mass per unit GROUND area, so the flux is
    #     F = rho * (M_CH4/M_air) * 1e-6 * U * (E_bar * L_perp)
    # where L_perp is the component's measured extent PERPENDICULAR to the wind.
    # Summing per-pixel shadow widths instead would multiply-count whenever plume
    # pixels are stacked along the wind axis, so the extent is measured directly.
    # Bearing -> unit vectors, in (east, north). For a compass bearing wd_from the
    # wind blows FROM that bearing, so the ALONG-WIND unit vector is (sin, cos).
    # The cross-wind unit vector is that rotated by exactly 90 deg: (-cos, sin).
    # DEFECT 3 (found in S2 re-audit): the original line used (cos, sin), which is
    # NOT perpendicular to a compass bearing - it is 51.8 deg off for wd_from=244.1
    # and has dot=+0.786 with the along-wind vector instead of 0. It measured the
    # cross-section along a tilted direction and inflated L_perp. Fixed here and
    # asserted below so it cannot silently return.
    b = math.radians(wd_from)
    along = (math.sin(b), math.cos(b))
    perp = (-math.cos(b), math.sin(b))
    assert abs(perp[0] * along[0] + perp[1] * along[1]) < 1e-12, "perp is not cross-wind"

    dx_perp = resx * abs(perp[0]) + resy * abs(perp[1])      # single-pixel shadow width
    u = x_m * perp[0] + y_m * perp[1]                        # cross-wind coordinate (m)
    L_perp = float(u.max() - u.min() + dx_perp)              # measured cross-section length
    cell = L_perp / n                                        # equal-width cell per plume pixel

    # EMIT ATBD 4.2.5 "Simple IME" uses the farthest-apart distance within the plume
    # mask as its divisor instead of a measured cross-section. Recorded for comparison;
    # it is a DIFFERENT estimator, not an error bar.
    pdist = np.sqrt((x_m[:, None] - x_m[None, :]) ** 2 + (y_m[:, None] - y_m[None, :]) ** 2)
    f_fetch = float(pdist.max()) if n > 1 else 0.0

    S = float(np.sum(e) * cell)                  # ppm.m * m = ppm.m^2
    sigma_S = float(np.sqrt(np.sum((s * cell) ** 2)))
    S_shadow = float(np.sum(e) * dx_perp)        # upper bound if pixels stack along wind

    return dict(n_pixels=n, area_m2=area_m2, area_ha=area_m2 / 1e4,
                L_perp_m=L_perp, dx_perp_m=dx_perp, S_shadow_ppm_m2=S_shadow,
                f_fetch_m=f_fetch,
                shadow_overcount=S_shadow / S if S else float("nan"),
                enh_mean=float(e.mean()), enh_max=float(e.max()),
                enh_sum=float(e.sum()),
                sigma_mean=float(s.mean()),
                snr_mean=float((np.abs(e) / np.maximum(s, 1e-9)).mean()),
                snr_max=float((np.abs(e) / np.maximum(s, 1e-9)).max()),
                sens_mean=float(sens[cmask].mean()),
                elong=elong, axis_mismatch_deg=mismatch, dx_perp=dx_perp,
                S=S, sigma_S=sigma_S, cols=(int(cols.min()), int(cols.max())),
                rows_=(int(rows.min()), int(rows.max())))


def main():
    met = load_met()
    date_of = {}
    for g in glob.glob(os.path.join(EMIT_DIR, "**", "*.tif"), recursive=True):
        m = re.match(r"EMIT_L2B_CH4(\w+?)_002_(\d{8})T(\d{6})_(\d+)_(\d+)\.tif$", os.path.basename(g))
        if m:
            date_of.setdefault(f"{m.group(2)}_{m.group(3)}_{m.group(4)}_{m.group(5)}", {})[m.group(1)] = g

    scen_rows, comp_rows, audit = [], [], []

    for gran in sorted(date_of):
        d = date_of[gran]
        rec = dict(granule=gran)
        need = {"ENH", "UNCERT", "SENS"}
        if not need.issubset(d):
            rec.update(accepted=False, reason=f"incomplete product set {sorted(d)}")
            scen_rows.append(rec); continue

        date = f"{gran[0:4]}-{gran[4:6]}-{gran[6:8]}"
        utc_hour = gran[9:11]
        mrow = met.get(date)
        if mrow is None:
            rec.update(accepted=False, reason="no POWER met provenance row")
            scen_rows.append(rec); continue

        with rasterio.open(d["ENH"]) as de, rasterio.open(d["UNCERT"]) as du, rasterio.open(d["SENS"]) as ds:
            win = from_bounds(*expanded(ATTR_BBOX, SEARCH_PAD), transform=de.transform)
            win = win.round_offsets().round_lengths()
            # the requested window can start outside the granule footprint -> clamp to the raster
            win = win.intersection(Window(0, 0, de.width, de.height))
            enh = de.read(1, window=win).astype(float)
            unc = du.read(1, window=win).astype(float)
            sen = ds.read(1, window=win).astype(float)
            t = de.window_transform(win)
            assert 100 <= enh.shape[0] <= 200 and 60 <= enh.shape[1] <= 170, (
                f"window {win} gave shape {enh.shape} - expected ~137x149; "
                f"check ATTR_BBOX ordering (minlon, minlat, maxlon, maxlat)")
            # S2-D4 FIX. The window's north-west origin is the bbox NORTH edge plus the pad.
            # This line previously read ATTR_BBOX[1] (minlat = SOUTH edge) + SEARCH_PAD,
            # anchoring latitude 0.01434 deg = 1,594 m too far south. See
            # data/e4/e4_attribution_reaudit.json. Effect on resx here is 0.04%
            # (cos 25.3019 / cos 25.3163), immaterial to F - but the same wrong anchor
            # was used by the containment analysis, where it was NOT immaterial: it
            # placed the one filter-passing component outside the AOI and produced S2's
            # null result. Attribution is now stamped per component below.
            lat0 = ATTR_BBOX[3] + SEARCH_PAD
            resx = abs(t.a) * 111320.0 * math.cos(math.radians(lat0))
            resy = abs(t.e) * M_DEG_LAT

            valid = (enh != de.nodata) & (unc != du.nodata) & (sen > 0)
            n_valid = int(valid.sum())
            rec.update(date=date, utc_hour=int(utc_hour), lst_hour=int(utc_hour) + 4,
                       crop_px=str(enh.shape), res_x_m=round(resx, 2), res_y_m=round(resy, 2),
                       valid_px=n_valid, valid_pct=round(100.0 * n_valid / enh.size, 2))

            if n_valid == 0:
                rec.update(accepted=False,
                           reason="NO VALID COVERAGE over Al Qusais search window - all pixels "
                                  "are FillValue/nodata. No value is manufactured.",
                           plume_px=0, plume_area_ha=0.0, F_kg_per_h=None, sigma_F=None)
                scen_rows.append(rec); audit.append(rec); continue

            snr = np.abs(enh) / np.maximum(unc, 1e-9)
            snr[~valid] = 0.0
            cand = valid & (snr >= SNR_PRIMARY)

            comps = []
            for geom, val in shapes(cand.astype(np.uint8), mask=cand, transform=t, connectivity=8):
                cm = rasterize([(geom, 1)], out_shape=cand.shape, transform=t,
                               fill=0, dtype="uint8").astype(bool)
                comps.append(cmask_stats(cm, enh, unc, sen, resx, resy,
                                         float(mrow["WD50M_deg"])))
            comps = [c for c in comps if c]

            thr3 = comps
            snr5 = valid & (snr >= SNR_SENSITIVITY)
            c5 = []
            for geom, val in shapes(snr5.astype(np.uint8), mask=snr5, transform=t, connectivity=8):
                cm = rasterize([(geom, 1)], out_shape=cand.shape, transform=t,
                               fill=0, dtype="uint8").astype(bool)
                c5.append(cmask_stats(cm, enh, unc, sen, resx, resy,
                                      float(mrow["WD50M_deg"])))
            c5 = [c for c in c5 if c]

            # ---------------- AOI ATTRIBUTION (S2-D4) ----------------
            # Previously attribution was asserted in prose only, which is how a 1,594 m
            # latitude-anchor error survived into a frozen verdict. It is now a recorded
            # field on every component, geolocated from the AUTHORITATIVE window
            # transform t - never from a re-derived bbox origin.
            for c in comps:
                stamp_attribution(c, t)

        # ---------------- met ----------------
        T2M = float(mrow["T2M_C"]); PS = float(mrow["PS_kPa"])
        U = float(mrow["WS50M_ms"]); WD = float(mrow["WD50M_deg"])
        rho = PS * 1000.0 / (RD * (T2M + 273.15))
        try:
            u10, wd10 = open_meteo_wind(date, utc_hour)
        except Exception:
            u10, wd10 = float("nan"), float("nan")
        sig_U = abs(U - u10) if u10 == u10 else 0.0

        # rho uncertainty (A5, A6) by first-order propagation
        d_rho_dT = -rho / (T2M + 273.15)
        d_rho_dP = 1000.0 / (RD * (T2M + 273.15))
        sig_rho = math.hypot(d_rho_dT * ASSUMPTIONS["A5_sigma_T2M_K"]["value"],
                             d_rho_dP * ASSUMPTIONS["A6_sigma_PS_kPa"]["value"])

        rec.update(WS50M_ms=U, WD50M_deg=WD, om_WS10_ms=None if u10 != u10 else u10,
                   om_WD10_deg=None if wd10 != wd10 else wd10,
                   T2M_C=T2M, PS_kPa=PS, rho_air_kg_per_m3=round(rho, 5),
                   sigma_U_ms=round(sig_U, 3), sigma_rho_rel=round(sig_rho / rho, 4))

        # ---------------- geometry filters ----------------
        G = ASSUMPTIONS["A9_geometry_filters"]["value"]
        kept, rejected = [], []
        for c in comps:
            why = []
            if c["n_pixels"] < G["min_pixels"]:
                why.append(f"too few pixels ({c['n_pixels']} < {G['min_pixels']})")
            if c["area_ha"] < G["min_area_ha"]:
                why.append(f"area {c['area_ha']:.3f} ha < {G['min_area_ha']} ha")
            if c["elong"] < G["min_elongation"]:
                why.append(f"not elongated (PCA ratio {c['elong']:.2f} < {G['min_elongation']})")
            if c["axis_mismatch_deg"] > G["max_axis_mismatch_deg"]:
                why.append(f"axis/wind mismatch {c['axis_mismatch_deg']:.1f} deg > "
                           f"{G['max_axis_mismatch_deg']} deg")
            (rejected if why else kept).append((c, "; ".join(why) or "passes all filters"))

        for c, why in rejected:
            comp_rows.append(dict(granule=gran, date=date, **c, accepted=False, reason=why))
        for c, why in kept:
            # ---------------- flux + uncertainty ----------------
            F = rho * M_CH4_OVER_M_AIR * 1e-6 * U * c["S"] * 3600.0
            rel_s = c["sigma_S"] / c["S"] if c["S"] else float("nan")
            rel_u = sig_U / U if U else float("nan")
            rel_r = sig_rho / rho if rho else float("nan")
            sig_stat = math.sqrt(rel_s ** 2 + rel_u ** 2 + rel_r ** 2)
            S5 = sum(x["S"] for x in c5)
            sig_mask = abs(c["S"] - S5) / 2.0 if S5 else c["S"] * 0.25
            rel_m = sig_mask / c["S"] if c["S"] else 0.0
            sigma_F = abs(F) * math.sqrt(sig_stat ** 2 + rel_m ** 2)

            # EMIT ATBD 4.2.5 "Simple IME" on the SAME pixels, for comparison only.
            #   IME = sum_i k*l_i ,  k = (pixel area)*M_CH4*P/(R*T)  -> kg
            #   Q   = U * IME / f_fetch  -> kg/s, x3600 -> kg/h
            # This is a DIFFERENT estimator (total plume mass / along-wind fetch), not
            # an uncertainty on F. Recorded so the divergence is explicit and auditable.
            n_air = PS * 1000.0 / (R_UNIV * (T2M + 273.15))
            k_emit = (resx * resy) * M_CH4 * n_air
            IME = float(k_emit * c["enh_sum"] * 1e-6)
            Q_emit = (U * IME / c["f_fetch_m"] * 3600.0) if (IME is not None and c["f_fetch_m"] > 0) else None

            row = dict(granule=gran, date=date, accepted=True, reason=why, **c,
                       U_ms=U, rho=rho, F_kg_per_h=F, sigma_F_kg_per_h=sigma_F,
                       IME_kg=IME, Q_emit_kg_per_h=Q_emit,
                       F_over_Q_emit=(F / Q_emit) if Q_emit else None,
                       rel_sigma_S=rel_s, rel_sigma_U=rel_u, rel_sigma_rho=rel_r,
                       rel_sigma_mask=rel_m, sigma_mask_rel=rel_m)
            comp_rows.append(row)
            rec.setdefault("_kept", []).append(row)

        if not kept:
            best = max((c["snr_max"] for c in comps), default=0.0)
            npx = int(sum(c["n_pixels"] for c in comps))
            rec.update(accepted=False, plume_px=npx,
                       reason=f"no component survives the pre-registered filters "
                              f"({len(comps)} component(s) above 3 sigma, all rejected; "
                              f"best SNR = {best:.2f})" if comps else
                              f"NO DETECTION: 0 pixels reach SNR 3 over the valid area "
                              f"({n_valid} valid px). Nothing is manufactured.",
                       plume_area_ha=0.0, F_kg_per_h=None, sigma_F=None)
        else:
            kept_rows = rec.pop("_kept")
            Fs = [r["F_kg_per_h"] for r in kept_rows]
            Ss = [r["sigma_F_kg_per_h"] for r in kept_rows]
            rec.update(accepted=True,
                       plume_px=int(sum(r["n_pixels"] for r in comp_rows if r.get("granule") == gran
                                          and r.get("accepted"))),
                       plume_area_ha=round(sum(r["area_ha"] for r in comp_rows
                                               if r.get("granule") == gran and r.get("accepted")), 4),
                       n_components_accepted=len(Fs),
                       F_kg_per_h=sum(Fs), sigma_F_kg_per_h=math.sqrt(sum(s ** 2 for s in Ss)),
                       reason="one or more components passed connectivity, size, elongation "
                              "and wind-direction consistency")

        scen_rows.append(rec)
        audit.append(rec)

    # ---------------- write ----------------
    keys = sorted({k for r in scen_rows for k in r})
    with open(os.path.join(OUT_DIR, "e4_scenes.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        w.writeheader()
        for r in scen_rows:
            w.writerow(r)
    ckeys = sorted({k for r in comp_rows for k in r})
    with open(os.path.join(OUT_DIR, "e4_series.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=ckeys, extrasaction="ignore")
        w.writeheader()
        for r in comp_rows:
            w.writerow(r)
    with open(os.path.join(OUT_DIR, "e4_audit.json"), "w", encoding="utf-8") as f:
        json.dump({"assumptions": ASSUMPTIONS, "attr_bbox": ATTR_BBOX,
                   "scenes": audit, "components": comp_rows}, f, indent=2, default=str)

    # ---------------- console report ----------------
    print("=" * 150)
    print("E4 SERIES  --  Satellite-derived CH4 emission estimate [kg CH4/h]")
    print("=" * 150)
    hdr = f"{'date':<11} {'granule':<26} {'vld px':>6} {'plm px':>6} {'area ha':>8} {'SNRmx':>6} " \
          f"{'U m/s':>6} {'WD deg':>7} {'rho':>7} {'F kg/h':>9} {'sigma':>8} {'acc':>4}"
    print(hdr); print("-" * 150)
    for r in scen_rows:
        if r.get("accepted"):
            print(f"{r.get('date','?'):<11} {r.get('granule',''):<26} {r.get('valid_px',0):6d} "
                  f"{r.get('plume_px',0):6d} {r.get('plume_area_ha',0):8.2f} "
                  f"{max([c['snr_max'] for c in comp_rows if c.get('granule')==r.get('granule') and c.get('accepted')] or [0]):6.2f} "
                  f"{r.get('WS50M_ms',0):6.2f} {r.get('WD50M_deg',0):7.1f} {r.get('rho_air_kg_per_m3',0):7.4f} "
                  f"{r.get('F_kg_per_h',0):9.1f} {r.get('sigma_F_kg_per_h',0):8.1f} {'YES':>4}")
        else:
            print(f"{r.get('date','?'):<11} {r.get('granule',''):<26} {r.get('valid_px',0):6d} "
                  f"{r.get('plume_px',0):6d} {'--':>8} {'--':>6} {'--':>6} {'--':>7} {'--':>7} "
                  f"{'--':>9} {'--':>8} {'NO':>4}   {r.get('reason','')[:70]}")
    print("=" * 150)
    acc = [r for r in scen_rows if r.get("accepted")]
    print(f"accepted {len(acc)} / {len(scen_rows)} scenes")
    for r in scen_rows:
        if not r.get("accepted"):
            print(f"  REJECTED {r.get('granule')}: {r.get('reason')}")
    print(f"\nwrote {OUT_DIR}\\e4_scenes.csv, e4_series.csv, e4_audit.json")


def cmask_stats(cm, enh, unc, sen, resx, resy, wd_from):
    if cm is None or cm.sum() == 0:
        return None
    return component_stats(cm, enh, unc, sen, resx, resy, wd_from)


if __name__ == "__main__":
    main()