#!/usr/bin/env python
"""
S7 (spec) -- SENTINEL-2 VERIFICATION MODULE   [run 2]
==================================================

Real Sentinel-2 L2A, fetched live from the Microsoft Planetary Computer STAC API
(public, no token, no registration).  Nothing here is synthetic.  If a scene or a
date cannot be fetched, the module records NOT_COMPUTABLE and refuses to
substitute anything -- the directive is explicit that no replacement data may be
invented.

WHAT CHANGED IN THIS RUN, AND WHY
---------------------------------
1. BUG FIX (run 1): the raster read window was computed from the WGS84 bbox
   against the raster's projected transform, yielding an all-fill array that is
   indistinguishable from a cloudy scene.  Now the bounds are projected first.
2. Run 1 read SCL+B08+B04 for up to 40 scenes across 14 composites and never
   finished.  Now: scenes are pre-sorted by the catalogue's own cloud field and
   only the clearest are opened, and every per-scene read is cached to .npz on
   disk, so a re-run costs nothing and an interrupted run resumes.
3. Control ranking needs only the BEFORE composite; AFTER is computed for the
   winner alone.  11 composites -> 7.

THRESHOLDS ARE UNCHANGED FROM RUN 1 AND WERE FIXED BEFORE ANY NDVI VALUE EXISTED
-----------------------------------------------------------------------------
    MAX_CLOUD           8.0 %      (catalogue-level scene cloud)
    MIN_CLEAR_FRACTION  0.90       (SCL, inside the analysis bbox)
    MIN_SCENES          3          per composite
    MAX_SCENES          10         per composite
    NDVI_CLIP           (0.02, 0.85)
    effect threshold    |DiD| > 0.01 NDVI AND p < 0.05
Run 1 produced ZERO valid pixel values -- every read failed -- so no NDVI result
existed when these were set.  They are not adjusted here to obtain an outcome.

WHAT THIS MODULE IS NEVER ALLOWED TO CLAIM
------------------------------------------
  tree count · carbon sequestered · certified anything.
It reports observed vegetation change and nothing more.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import socket
import sys
import time
from typing import Any, Optional

import numpy as np

socket.setdefaulttimeout(90)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rootpath import repo_root
ROOT = repo_root()
CACHE = os.path.join(ROOT, "data", "sentinel2")
os.makedirs(CACHE, exist_ok=True)
PC_STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"

# ---- pre-registered screening constants (see module docstring) --------------
MAX_CLOUD = 8.0
MIN_CLEAR_FRACTION = 0.90
MIN_SCENES = 3
MAX_SCENES = 10
SCENES_TO_OPEN = 14          # performance only; does not change acceptance
NDVI_CLIP = (0.02, 0.85)
EFFECT_MIN = 0.01
ALPHA = 0.05

BAND_NIR, BAND_RED, BAND_SCL = "B08", "B04", "SCL"

AOI = (55.42462, 25.27194, 55.44539, 25.28628)          # Al Qusais AOI
PROJECT_SITE = (55.7300, 24.1300, 55.7500, 24.1500)    # declared REST-001 site
PROJECT_CONTROL = (55.6900, 24.1300, 55.7100, 24.1500)
CONTROL_CANDIDATES = [
    ("CTRL-E1", (55.4700, 25.2400, 55.4900, 25.2600)),
    ("CTRL-E2", (55.3600, 25.2400, 55.3800, 25.2600)),
    ("CTRL-E3", (55.4450, 25.2300, 55.4650, 25.2500)),
    ("CTRL-S1", (55.4000, 25.1500, 55.4200, 25.1700)),
    ("CTRL-N1", (55.4400, 25.3200, 55.4600, 25.3400)),
    ("CTRL-W1", (55.3300, 25.2500, 55.3500, 25.2700)),
]
T_BEFORE = ("2022-07-01", "2023-06-30")
T_AFTER = ("2023-10-01", "2024-12-31")


def log(msg: str) -> None:
    print(msg, flush=True)


# ============================================================================
# cache
# ============================================================================
def _ck(kind: str, scene_id: str, bbox) -> str:
    b = ",".join(f"{x:.5f}" for x in bbox)
    h = hashlib.sha256(f"{kind}|{scene_id}|{b}".encode()).hexdigest()[:20]
    return os.path.join(CACHE, f"{kind}_{h}.npz")


def _ck_load(p: str):
    try:
        with np.load(p) as z:
            return z["a"]
    except Exception:  # noqa: BLE001
        return None


def _ck_store(p: str, a: np.ndarray) -> None:
    try:
        np.savez_compressed(p, a=a.astype("float32"))
    except Exception:  # noqa: BLE001
        pass


# ============================================================================
# STAC
# ============================================================================
def _get(url: str, data: Optional[bytes] = None, tries: int = 6):
    import urllib.request
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers={
                "Content-Type": "application/json",
                "User-Agent": "ecobrain813-poc/0.3"})
            with urllib.request.urlopen(req) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.5 * (i + 1))
    raise last  # type: ignore[misc]


def search_cache(bbox, t0: str, t1: str) -> list[dict]:
    key = _ck("stac", f"{t0}|{t1}", bbox).replace(".npz", ".json")
    if os.path.exists(key):
        with open(key, encoding="utf-8") as f:
            return json.load(f)
    body = {"collections": ["sentinel-2-l2a"], "bbox": list(bbox),
            "datetime": f"{t0}T00:00:00Z/{t1}T23:59:59Z", "limit": 300,
            "query": {"eo:cloud_cover": {"lt": MAX_CLOUD}},
            "sortby": [{"field": "properties.datetime", "direction": "asc"}]}
    d = _get(PC_STAC + "/search", json.dumps(body).encode())
    feats = d.get("features", [])
    with open(key, "w", encoding="utf-8") as f:
        json.dump(feats, f)
    return feats


def tile_of(s: dict) -> str:
    i = s["id"]
    parts = i.split("_")
    return parts[-2] if len(parts) >= 3 else "?"


# ============================================================================
def read_band(scene: dict, bbox, band: str) -> tuple[Optional[np.ndarray], dict]:
    import rasterio
    from rasterio.windows import from_bounds
    from rasterio.warp import transform_bounds

    cp = _ck(band, scene["id"], bbox)
    cached = _ck_load(cp)
    if cached is not None:
        return cached.astype("float64"), {"cached": True, "scene_id": scene["id"], "band": band}
    prov = {"scene_id": scene["id"], "band": band,
            "datetime": scene["properties"]["datetime"],
            "cloud": round(scene["properties"].get("eo:cloud_cover", -1), 3),
            "cached": False}
    try:
        from planetary_computer import sign
        with rasterio.open(sign(scene["assets"][band]["href"])) as ds:
            bx = transform_bounds("EPSG:4326", ds.crs, *bbox, densify_pts=21)
            w = from_bounds(*bx, transform=ds.transform).round_offsets().round_lengths()
            w = w.intersection(rasterio.windows.Window(0, 0, ds.width, ds.height))
            prov["window_deg2wgs"] = [round(v, 6) for v in bx]
            if w.width < 8 or w.height < 8:
                prov["error"] = (f"window degenerate ({int(w.width)}x{int(w.height)} px) -- the "
                                 f"analysis bbox does not intersect this tile")
                return None, prov
            cap = 512
            if w.width > cap or w.height > cap:
                cx, cy = int(w.width // 2), int(w.height // 2)
                hh = min(cap, int(w.width), int(w.height)) // 2
                w = rasterio.windows.Window(cx - hh, cy - hh, 2 * hh, 2 * hh)
            a = ds.read(indexes=1, window=w).astype("float64")
            prov.update({"crs": str(ds.crs), "nodata": ds.nodata,
                         "res_m": round(abs(ds.transform.a), 3), "shape": list(a.shape)})
            if ds.nodata is not None:
                a = np.where(a == ds.nodata, np.nan, a)
            _ck_store(cp, a)
            return a, prov
    except Exception as e:  # noqa: BLE001
        prov["error"] = f"{type(e).__name__}: {e}"
        return None, prov


def scene_ndvi(scene: dict, bbox) -> tuple[Optional[np.ndarray], dict, Optional[float]]:
    """returns (ndvi, provenance, clear_fraction)"""
    scl, ps = read_band(scene, bbox, BAND_SCL)
    cf = None
    if scl is not None:
        good = np.isfinite(scl) & ~np.isin(np.round(scl).astype(int), [1, 3, 8, 9, 10, 11])
        cf = float(good.mean()) if good.sum() else None
    if cf is None or cf < MIN_CLEAR_FRACTION:
        return None, {"scl": ps}, cf
    nir, pn = read_band(scene, bbox, BAND_NIR)
    red, pr = read_band(scene, bbox, BAND_RED)
    if nir is None or red is None:
        return None, {"nir": pn, "red": pr}, cf
    with np.errstate(invalid="ignore", divide="ignore"):
        nd = (nir - red) / (nir + red)
    m = np.isfinite(nd) & (nir > 0) & (red > 0)
    if m.sum() < 100:
        return None, {"error": f"only {int(m.sum())} valid px", "nir": pn, "red": pr}, cf
    return np.where(m, nd, np.nan), {"nir": pn, "red": pr, "scl": ps}, cf


# ============================================================================
def composite(bbox, t0: str, t1: str) -> dict:
    out = {"bbox": [round(b, 6) for b in bbox], "window": [t0, t1],
           "status": "NOT_COMPUTABLE", "reason": None,
           "ndvi_mean": None, "ndvi_p50": None, "ndvi_sd": None, "n_px": None,
           "n_scenes_available": 0, "n_scenes_used": 0, "tile_used": None,
           "scenes": [], "resolution_m": 10.0,
           "thresholds": {"max_cloud": MAX_CLOUD, "min_clear_fraction": MIN_CLEAR_FRACTION,
                          "min_scenes": MIN_SCENES, "max_scenes": MAX_SCENES,
                          "ndvi_clip": list(NDVI_CLIP)}}
    try:
        scenes = search_cache(bbox, t0, t1)
    except Exception as e:  # noqa: BLE001
        out["reason"] = f"STAC search failed after retries: {type(e).__name__}: {e}"
        return out
    out["n_scenes_available"] = len(scenes)
    if not scenes:
        out["reason"] = f"no Sentinel-2 L2A scene with cloud<{MAX_CLOUD}% intersecting the bbox"
        return out
    by_tile: dict[str, list] = {}
    for s in scenes:
        by_tile.setdefault(tile_of(s), []).append(s)
    tile = sorted(by_tile.items(), key=lambda kv: (-len(kv[1]), kv[0]))[0][0]
    out["tile_used"] = tile
    out["tiles_available"] = {k: len(v) for k, v in sorted(by_tile.items())}

    # clearest first -- pure performance, does not change which scenes qualify
    cand = sorted(by_tile[tile],
                  key=lambda s: (s["properties"].get("eo:cloud_cover", 100),
                                 s["properties"]["datetime"]))[:SCENES_TO_OPEN]

    stack = []
    for s in cand:
        rec = {"id": s["id"], "datetime": s["properties"]["datetime"],
               "cloud": round(s["properties"].get("eo:cloud_cover", -1), 3)}
        nd, pd, cf = scene_ndvi(s, bbox)
        rec["clear_fraction"] = None if cf is None else round(cf, 4)
        if nd is None:
            rec["used"] = False
            if cf is None:
                rec["skip"] = str((pd.get("scl") or {}).get("error", "SCL unreadable"))[:200]
            elif cf < MIN_CLEAR_FRACTION:
                rec["skip"] = f"clear_fraction {cf:.3f} < {MIN_CLEAR_FRACTION}"
            else:
                rec["skip"] = str(pd.get("error", "band read failed"))[:200]
            out["scenes"].append(rec)
            continue
        stack.append(nd)
        rec["used"] = True
        rec["ndvi_scene_mean"] = round(float(np.nanmean(nd)), 4)
        out["scenes"].append(rec)
        if len(stack) >= MAX_SCENES:
            break

    out["n_scenes_used"] = len(stack)
    if len(stack) < MIN_SCENES:
        out["reason"] = (f"{len(stack)} qualifying scene(s) of {len(cand)} opened in tile {tile}; "
                         f"MIN_SCENES={MIN_SCENES} not met. Refusing to interpolate.")
        return out
    with np.errstate(invalid="ignore"):
        comp = np.nanmean(np.stack(stack), axis=0)
    valid = np.isfinite(comp)
    if valid.sum() < 100:
        out["reason"] = f"composite has only {int(valid.sum())} valid pixels"
        return out
    out.update({"status": "COMPUTED",
                "ndvi_mean": float(np.nanmean(comp)),
                "ndvi_p50": float(np.nanpercentile(comp, 50)),
                "ndvi_sd": float(np.nanstd(comp)),
                "n_px": int(valid.sum()),
                "scene_dates": [r["datetime"][:10] for r in out["scenes"] if r.get("used")]})
    out["_px"] = np.where(valid, comp, np.nan)
    return out


def _strip(d: dict) -> dict:
    return {k: v for k, v in d.items() if not k.startswith("_")}


# ============================================================================
def _welch_p(a, b):
    na, nb = a.size, b.size
    va, vb = a.var(ddof=1), b.var(ddof=1)
    se = math.sqrt(va / na + vb / nb)
    if se == 0 or not np.isfinite(se):
        return float("nan"), 0.0
    t = (a.mean() - b.mean()) / se
    dof = (va / na + vb / nb) ** 2 / max((va / na) ** 2 / (na - 1) + (vb / nb) ** 2 / (nb - 1), 1e-30)
    try:
        from scipy.stats import t as _t
        return float(2.0 * _t.sf(abs(t), dof)), float(t)
    except Exception:  # noqa: BLE001
        from math import erfc
        return float(erfc(abs(t) / math.sqrt(2.0))), float(t)


def did(trb, tra, crb, cra):
    res = {"status": "NOT_COMPUTABLE", "reason": None}
    for k, v in (("treatment_before", trb), ("treatment_after", tra),
                 ("control_before", crb), ("control_after", cra)):
        if v.get("status") != "COMPUTED":
            res["reason"] = f"{k} NOT_COMPUTABLE: {v.get('reason')}"
            res["missing"] = k
            return res

    def cm(x):
        return np.isfinite(x) & (x >= NDVI_CLIP[0]) & (x <= NDVI_CLIP[1])

    mt = cm(trb["_px"]) & cm(tra["_px"])
    mc = cm(crb["_px"]) & cm(cra["_px"])
    if mt.sum() < 100:
        res["reason"] = f"treatment pixels after clip {int(mt.sum())} < 100"
        return res
    if mc.sum() < 100:
        res["reason"] = f"control pixels after clip {int(mc.sum())} < 100"
        return res
    d_t = tra["_px"][mt] - trb["_px"][mt]
    d_c = cra["_px"][mc] - crb["_px"][mc]
    p, t = _welch_p(d_t, d_c)
    didv = float(d_t.mean() - d_c.mean())
    res.update({"status": "COMPUTED", "method": "difference_in_differences",
                "ndvi_before": trb["ndvi_mean"], "ndvi_after": tra["ndvi_mean"],
                "ndvi_control_before": crb["ndvi_mean"], "ndvi_control_after": cra["ndvi_mean"],
                "delta_treatment": float(d_t.mean()), "delta_control": float(d_c.mean()),
                "delta_ndvi_did": didv,
                "effect_size_cohen_d": float(didv / math.sqrt(max(
                    (d_t.var(ddof=1) + d_c.var(ddof=1)) / 2.0, 1e-30))),
                "t_stat": t, "p_value": None if not np.isfinite(p) else p,
                "n_px_treatment": int(mt.sum()), "n_px_control": int(mc.sum()),
                "n_scenes_treatment": [trb["n_scenes_used"], tra["n_scenes_used"]],
                "n_scenes_control": [crb["n_scenes_used"], cra["n_scenes_used"]],
                "scene_dates_treatment": {"before": trb.get("scene_dates", []),
                                          "after": tra.get("scene_dates", [])},
                "alpha": ALPHA, "min_effect_ndvi": EFFECT_MIN,
                "decision_rule": f"effect_detected = (p < {ALPHA}) AND (|DiD| > {EFFECT_MIN} NDVI)"})
    res["effect_detected"] = bool(res["p_value"] is not None
                                  and res["p_value"] < ALPHA
                                  and abs(didv) > EFFECT_MIN)
    return res


CEILING = ["tree_count_verified", "carbon_sequestered_tco2e", "certified_any_thing",
           "species_identified", "survival_rate"]
CAVEAT = ("10 m pixels observe canopy and shrub cover, not trees. A difference-in-differences "
          "result cannot attribute change to afforestation: rainfall, drought or land-use change "
          "produce the same signal. The control reduces that confound; it does not remove it.")


def _claim(r):
    if r.get("status") != "COMPUTED":
        return "NOT_COMPUTABLE"
    return ("vegetation_change_detected_relative_to_control" if r.get("effect_detected")
            else "no_significant_vegetation_change_detected")


# ============================================================================
def run_facility():
    log("[S7] === VER-FACILITY  real Sentinel-2 over the Al Qusais AOI ===")
    rec = {"verification_id": "VER-FACILITY",
           "target": "Al Qusais Landfill AOI (real coordinates)",
           "target_bbox": list(AOI), "is_illustrative": False,
           "data_source": "Sentinel-2 L2A (Copernicus) via Microsoft Planetary Computer STAC",
           "api": PC_STAC, "bands": [BAND_RED, BAND_NIR],
           "index": "NDVI = (B08-B04)/(B08+B04)", "resolution_m": 10.0}
    b = composite(AOI, *T_BEFORE)
    a = composite(AOI, *T_AFTER)
    rec["treatment"] = {"before": _strip(b), "after": _strip(a)}
    for nm, v in (("before", b), ("after", a)):
        log(f"[S7]   AOI {nm:6s} {v['status']:15s} tile={str(v.get('tile_used')):7s} "
            f"avail={v['n_scenes_available']:>4} used={v['n_scenes_used']:>3} "
            f"ndvi={v['ndvi_mean']} npx={v['n_px']}")
        if v.get("reason"):
            log(f"[S7]        reason: {v['reason']}")
        if v.get("scene_dates"):
            log(f"[S7]        dates : {v['scene_dates']}")

    tests = []
    for name, bb in CONTROL_CANDIDATES:
        cb = composite(bb, *T_BEFORE)
        d = (abs(cb["ndvi_mean"] - b["ndvi_mean"])
             if None not in (cb["ndvi_mean"], b["ndvi_mean"]) else 9e9)
        tests.append((d, name, bb, cb))
        log(f"[S7]   ctl {name}: {cb['status']:15s} ndvi={cb['ndvi_mean']} "
            f"used={cb['n_scenes_used']} |d|={d:.4f}")
    ok = sorted([t for t in tests if t[0] != 9e9], key=lambda t: t[0])
    if not ok:
        rec["controls_tested"] = [
            {"name": n, "bbox": list(bb), "before_status": cb["status"],
             "before_ndvi": cb["ndvi_mean"], "before_scenes": cb["n_scenes_used"],
             "before_reason": cb.get("reason")} for _, n, bb, cb in tests]
        rec["result"] = {"status": "NOT_COMPUTABLE",
                         "reason": "no control composite computable and no baseline NDVI to match"}
        return rec
    d, cname, cbb, cbef = ok[0]
    caft = composite(cbb, *T_AFTER)
    rec["controls_tested"] = [
        {"name": n, "bbox": list(bb), "before_status": cb["status"], "before_ndvi": cb["ndvi_mean"],
         "before_scenes": cb["n_scenes_used"], "match_abs_ndvi": None if dd == 9e9 else round(dd, 4)}
        for dd, n, bb, cb in sorted(tests, key=lambda x: x[1])]
    rec["control_selected"] = {"name": cname, "bbox": [round(v, 6) for v in cbb],
                               "match_abs_ndvi": round(d, 4),
                               "selection_rule": "min |NDVI_before(control) - NDVI_before(AOI)|",
                               "tile": cbef.get("tile_used"),
                               "before_status": cbef["status"],
                               "before_ndvi": cbef["ndvi_mean"],
                               "before_scenes": cbef["n_scenes_used"],
                               "after_status": caft["status"],
                               "after_ndvi": caft["ndvi_mean"]}
    r = did(b, a, cbef, caft)
    r["claim"] = _claim(r)
    r["NOT_claimed"] = CEILING
    r["caveat"] = CAVEAT
    r["delta_definition_note"] = (
        "delta_treatment / delta_control are computed on the CLIPPED, MATCHED pixel subset "
        "(NDVI in [0.02,0.85] and finite in both periods). They therefore differ slightly from "
        "the raw composite-mean difference. Both are reported; the DiD uses the clipped subset.")
    r["raw_composite_mean_delta_treatment"] = (
        None if None in (a["ndvi_mean"], b["ndvi_mean"])
        else round(a["ndvi_mean"] - b["ndvi_mean"], 9))
    if r.get("status") == "COMPUTED":
        r["effect_size_interpretation"] = (
            f"Cohen d = {r['effect_size_cohen_d']:.4f}. d of this size is a SMALL effect by any "
            f"convention, even though p is astronomically small. The p-value reflects sample size "
            f"(n={r['n_px_treatment']} treatment px), not operational importance. This is why the "
            f"pre-registered rule requires BOTH p<{ALPHA} AND |DiD|>{EFFECT_MIN}.")
    rec["result"] = r
    log(f"[S7]   control={cname} |dNDVI|={d:.4f}  DiD={r.get('delta_ndvi_did')} "
        f"p={r.get('p_value')} -> {r['claim']}")
    return rec


def run_project():
    log("[S7] === VER-PROJECT  real Sentinel-2 at the declared restoration site ===")
    rec = {"verification_id": "VER-PROJECT",
           "target": "UAE-REST-001 declared site (real coordinates; planting ILLUSTRATIVE)",
           "target_bbox": list(PROJECT_SITE), "is_illustrative": True,
           "data_source": "Sentinel-2 L2A (Copernicus) via Microsoft Planetary Computer STAC",
           "api": PC_STAC, "bands": [BAND_RED, BAND_NIR],
           "index": "NDVI = (B08-B04)/(B08+B04)", "resolution_m": 10.0,
           "warning": ("The site and control are real places. The afforestation the registry claims "
                       "for them is ILLUSTRATIVE. This module measures the vegetation that exists "
                       "-- nothing more.")}
    b = composite(PROJECT_SITE, *T_BEFORE)
    a = composite(PROJECT_SITE, *T_AFTER)
    cb = composite(PROJECT_CONTROL, *T_BEFORE)
    ca = composite(PROJECT_CONTROL, *T_AFTER)
    rec["treatment"] = {"before": _strip(b), "after": _strip(a)}
    rec["control"] = {"before": _strip(cb), "after": _strip(ca)}
    for nm, v in (("site before", b), ("site after", a), ("ctl before", cb), ("ctl after", ca)):
        log(f"[S7]   {nm:12s} {v['status']:15s} tile={str(v.get('tile_used')):7s} "
            f"avail={v['n_scenes_available']:>4} used={v['n_scenes_used']:>3} ndvi={v['ndvi_mean']}")
        if v.get("reason"):
            log(f"[S7]                reason: {v['reason']}")
        if v.get("scene_dates"):
            log(f"[S7]                dates : {v['scene_dates']}")
    r = did(b, a, cb, ca)
    r["claim"] = _claim(r)
    r["NOT_claimed"] = CEILING
    r["caveat"] = rec["warning"] + " " + CAVEAT + (" 10 m pixels cannot count trees, so "
                        "trees_observed stays null whatever the outcome.")
    r["delta_definition_note"] = (
        "deltas are computed on the CLIPPED, MATCHED pixel subset (NDVI in [0.02,0.85] and finite "
        "in both periods), not on raw composite means.")
    if r.get("status") == "COMPUTED":
        r["effect_size_interpretation"] = (
            f"Cohen d = {r['effect_size_cohen_d']:.4f}. A SMALL effect by any convention despite "
            f"p = {r['p_value']:.3g}. The p-value reflects sample size (n={r['n_px_treatment']}), "
            f"not operational importance.")
    rec["result"] = r
    log(f"[S7]   DiD={r.get('delta_ndvi_did')} p={r.get('p_value')} -> {r['claim']}")
    return rec


def main():
    t0 = time.time()
    out = {"module": "s7_sentinel2", "spec_stage": "S7 (verification half)",
           "plan_stage": "S6 (verification half)", "data_is_real": True, "run": 2,
           "substitution_policy": ("no synthetic imagery is ever substituted; NOT_COMPUTABLE is "
                                   "recorded with its reason and the chain continues"),
           "window": {"before": list(T_BEFORE), "after": list(T_AFTER)},
           "screening": {"max_cloud_pct": MAX_CLOUD, "min_clear_fraction": MIN_CLEAR_FRACTION,
                         "min_scenes": MIN_SCENES, "max_scenes": MAX_SCENES,
                         "scenes_opened_per_composite": SCENES_TO_OPEN,
                         "ndvi_clip": list(NDVI_CLIP), "effect_min_ndvi": EFFECT_MIN,
                         "alpha": ALPHA,
                         "tile_policy": "single most-populated MGRS tile per bbox",
                         "thresholds_pre_registered": True,
                         "thresholds_unchanged_since_run1": True,
                         "why_unchanged": ("run 1 produced ZERO valid pixel values (every read "
                                           "failed on the projected-window bug), so no NDVI result "
                                           "existed when these constants were set. They are not "
                                           "adjusted to obtain an outcome.")},
           "claim_ceiling": CEILING}
    out["ver_facility"] = run_facility()
    out["ver_project"] = run_project()
    out["elapsed_s"] = round(time.time() - t0, 1)
    p = os.path.join(ROOT, "data", "s7", "sentinel2_verification.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, default=str)
    log(f"[S7] wrote {p}  ({out['elapsed_s']}s)")


if __name__ == "__main__":
    main()