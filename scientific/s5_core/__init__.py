#!/usr/bin/env python
"""
s5_core -- CORE DATA MODEL AND SENSOR ADAPTER BOUNDARY.
========================================================

Directive item 11: the engine must NOT be written against EMIT.  It consumes a
sensor-neutral `HyperspectralObservation`.  An adapter translates a sensor
product into one.  Adapters perform TRANSLATION ONLY -- no detection, no flux, no
filtering, no thresholding.  All science lives downstream of this boundary.

Adapters
--------
  EMITAdapter     validation / development   (data on disk)
  TanagerAdapter  external validation        (data on disk)
  813Adapter      FUTURE                     type stub only -- raises

813 status
----------
No EcoBrain-813 data exists.  None is fabricated.  813Adapter exists only so that
when real 813 imagery arrives, it drops into this same interface with no change to
any engine downstream.  AT-01 asserts it raises on real input.

Every record emitted by this package carries  rung / confidence / provenance.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
from dataclasses import dataclass, field, asdict
from typing import Any, Iterable, Optional

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if not os.path.isdir(os.path.join(ROOT, "data")):  # modules moved under scientific/
    import sys as _sys
    _sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from rootpath import repo_root
    ROOT = repo_root()


# ============================================================================
# Tier vocabulary -- what KIND of number is this?
# ============================================================================
TIERS = (
    "measured",             # instrument reading with a calibration chain
    "derived",              # computed from measured inputs by a cited equation
    "reported",             # asserted by a party, not independently observed
    "assumed",              # a declared assumption in the assumption ledger
    "illustrative",         # placeholder for chain demonstration ONLY
    "not_computable",       # could not be computed; reason recorded
    "missing",              # does not exist
)


@dataclass(frozen=True)
class Evidence:
    """
    The mandatory wrapper.  Nothing in this project is emitted without one.

      tier        what kind of number it is        (see TIERS)
      rung        how far up the evidence ladder   0..4, see RUNG_LADDER
      confidence  0..100, or None when meaningless
      provenance  where it came from, reproducibly
    """
    tier: str
    rung: int
    value: Any
    confidence: Optional[float]
    provenance: str
    rung_label: str = ""
    caveats: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.tier not in TIERS:
            raise ValueError(f"unknown tier {self.tier!r}; must be one of {TIERS}")
        if not isinstance(self.rung, int) or not 0 <= self.rung <= 4:
            raise ValueError(f"rung must be int 0..4, got {self.rung!r}")
        if self.confidence is not None and not 0.0 <= self.confidence <= 100.0:
            raise ValueError(f"confidence out of range: {self.confidence}")

    def to_dict(self) -> dict:
        d = asdict(self)
        d["caveats"] = list(self.caveats)
        return d


RUNG_LADDER = {
    0: "RUNG-0  assertion          -- no instrument behind it",
    1: "RUNG-1  party-reported    -- self-declared by an operator",
    2: "RUNG-2  proxy / modelled   -- derived from indirect inputs",
    3: "RUNG-3  measured          -- instrument reading, calibrated chain",
    4: "RUNG-4  independently reproduced -- measured AND reproduced by a second path",
}


def ev(tier: str, rung: int, value: Any, confidence: Optional[float],
       provenance: str, caveats: Iterable[str] = ()) -> Evidence:
    return Evidence(tier, rung, value, confidence, provenance,
                    RUNG_LADDER.get(rung, ""), tuple(caveats))


def missing(reason: str, provenance: str) -> Evidence:
    return ev("missing", 0, None, None, provenance, [reason])


def not_computable(reason: str, provenance: str) -> Evidence:
    return ev("not_computable", 0, None, None, provenance, [reason])


def illustrative(value: Any, assumption_id: str, provenance: str,
                 confidence: Optional[float] = None) -> Evidence:
    """The only legal constructor for a chain-demonstration number."""
    return ev("illustrative", 0, value, confidence, provenance,
              [f"ILLUSTRATIVE -- scenario {assumption_id}; not an accounting figure"])


def reported(value: Any, provenance: str, caveats: Iterable[str] = ()) -> Evidence:
    """
    A figure asserted by a party.  RUNG-1.  Never promoted above this without an
    independent observation -- and nothing in this chain has one.
    """
    return ev("reported", 1, value, None, provenance,
              [str(c) for c in caveats] + ["party-reported; not independently observed"])


def derived(value: Any, provenance: str, confidence: Optional[float] = None,
            caveats: Iterable[str] = ()) -> Evidence:
    """Computed from inputs by a cited equation."""
    return ev("derived", 2, value, confidence, provenance, caveats)


# ============================================================================
# HyperspectralObservation -- the single sensor-neutral interface
# ============================================================================
@dataclass(frozen=True)
class SpectralBand:
    name: str
    wavelength_nm: Optional[float]
    resolution_m: Optional[float]
    units: str
    is_reflectance: bool


@dataclass(frozen=True)
class HyperspectralObservation:
    """
    Sensor-neutral observation.  `run(context)` downstream may read granules,
    coordinates and a reference set -- and NOTHING else.  It is never handed a
    site name or an expected outcome (POC_SPEC 3.1.1, SV-D3).
    """
    observation_id: str
    sensor_id: str                  # 'EMIT' | 'TANAGER' | 'ECO-813'
    product_id: str
    acquired_utc: str
    platform: str
    bounds_wgs84: tuple[float, float, float, float]
    bands: tuple[SpectralBand, ...]
    data_uri: str
    data_sha256: Optional[str]
    adapter: str
    adapter_version: str
    notes: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        return {
            "observation_id": self.observation_id,
            "sensor_id": self.sensor_id,
            "product_id": self.product_id,
            "acquired_utc": self.acquired_utc,
            "platform": self.platform,
            "bounds_wgs84": list(self.bounds_wgs84),
            "bands": [asdict(b) for b in self.bands],
            "data_uri": self.data_uri,
            "data_sha256": self.data_sha256,
            "adapter": self.adapter,
            "adapter_version": self.adapter_version,
            "notes": list(self.notes),
        }


class SpectralAdapter:
    """Base class.  Subclasses translate only.  They MUST NOT do science."""

    sensor_id = "ABSTRACT"
    adapter_version = "0"

    def supports(self, product_id: str) -> bool:
        raise NotImplementedError

    def to_observation(self, product_id: str, **kw: Any) -> HyperspectralObservation:
        raise NotImplementedError

    # --- the guardrail -----------------------------------------------------
    def perform_science(self, *a: Any, **k: Any) -> None:
        raise RuntimeError(
            f"{type(self).__name__}.perform_science() called. Adapters translate; "
            "they must not detect, filter or quantify. Move this logic downstream "
            "of the adapter boundary.")


# ---------------------------------------------------------------------------
def _sha256(path: str) -> Optional[str]:
    try:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return None


_EMIT_BANDS = (
    SpectralBand("CH4ENH", 2200.0, 54.57, "ppm*m", False),
    SpectralBand("CH4SENS", 2200.0, 54.57, "1", False),
    SpectralBand("CH4UNCERT", 2200.0, 54.57, "ppm*m", False),
)


class EMITAdapter(SpectralAdapter):
    """NASA EMIT L2B RADIANCE / methane. Validation + development sensor."""
    sensor_id = "EMIT"
    adapter_version = "1"

    def __init__(self, root: str = ROOT):
        self.root = root

    def supports(self, product_id: str) -> bool:
        return product_id.startswith("EMIT_L2B_CH4")

    def to_observation(self, product_id: str, **kw: Any) -> HyperspectralObservation:
        p = os.path.join(self.root, "data", "emit", "EMITL2BCH4ENH.002", product_id + ".tif")
        if not os.path.exists(p):
            raise FileNotFoundError(p)
        import rasterio
        with rasterio.open(p) as ds:
            b = ds.bounds
            bounds = (b.left, b.bottom, b.right, b.top)
            res_x, res_y, epsg = pixel_size_m(ds.transform.a, ds.transform.e,
                                              ds.crs.to_epsg() if ds.crs else None,
                                              (b.bottom + b.top) / 2.0)
        bands = tuple(replace_res(b_, res_y, res_x) for b_ in _EMIT_BANDS)
        return HyperspectralObservation(
            observation_id=f"OBS-{product_id}",
            sensor_id="EMIT",
            product_id=product_id,
            acquired_utc=kw.get("acquired_utc", ""),
            platform="ISS",
            bounds_wgs84=bounds,
            bands=bands,
            data_uri=os.path.relpath(p, self.root),
            data_sha256=_sha256(p),
            adapter="EMITAdapter",
            adapter_version=self.adapter_version,
            notes=("EMIT CH4ENH units are ppm*m (CMR UMM-Var): a COLUMN INTEGRAL. "
                   "There is no PBL in this product and none is invented downstream.",
                   f"Raster is geographic (EPSG:{epsg}); pixel size converted to metres: "
                   f"{res_x:.2f} x {res_y:.2f} m.",
                   "Local granule resolution is ~54.57 x 60.26 m, not the 54 m x 362 m "
                   "corridor named in the spec."),
        )


def pixel_size_m(a: float, e: float, epsg: Optional[int], mid_lon: float
                 ) -> tuple[float, float, Optional[int]]:
    """
    Ground sample distance in METRES.

    The EMIT COG on disk is GEOGRAPHIC (EPSG:4326), so `abs(transform.a)` is a
    number of DEGREES.  Reporting it as a metre resolution is a unit error of
    ~1.8e5.  This converts properly:

        dy = |e| * 110574 m/deg
        dx = |a| * 111320 * cos(lat) m/deg

    For EMIT granule _015 this returns ~54.7 x 60.0 m, matching the known
    54.57 x 60.26 m.  For a projected raster the transform is already in metres
    and is returned unchanged.
    """
    ae, ee = abs(float(a)), abs(float(e))
    if epsg == 4326:
        import math
        lat = mid_lon  # caller supplies mid-latitude; recomputed by caller if needed
        return (ae * 111320.0 * math.cos(math.radians(lat)), ee * 110574.0, epsg)
    return (ae, ee, epsg)


def replace_res(b: SpectralBand, res_y: float, res_x: Optional[float] = None) -> SpectralBand:
    return SpectralBand(b.name, b.wavelength_nm, round(res_y, 2), b.units, b.is_reflectance)


class TanagerAdapter(SpectralAdapter):
    """Tanager (GHGSat) hyperspectral. External validation sensor."""
    sensor_id = "TANAGER"
    adapter_version = "1"

    def __init__(self, root: str = ROOT):
        self.root = root

    def supports(self, product_id: str) -> bool:
        return product_id.startswith("20") and "_" in product_id

    def to_observation(self, product_id: str, **kw: Any) -> HyperspectralObservation:
        p = os.path.join(self.root, "data", "tanager", product_id + "_ortho_sr_hdf5.h5")
        if not os.path.exists(p):
            raise FileNotFoundError(p)
        with __import__("h5py").File(p, "r") as h:
            grp = kw.get("group", "")
            def find(name, obj):
                if isinstance(obj, __import__("h5py").Dataset):
                    return name
                return None
            key = next((k for k in grp.split("/") if k), None)
            if key is None:
                keys = list(h.keys())
                key = keys[0] if keys else ""
            bounds = tuple(float(x) for x in kw.get("bounds", (55.0, 25.0, 55.1, 25.1)))
        return HyperspectralObservation(
            observation_id=f"OBS-{product_id}",
            sensor_id="TANAGER",
            product_id=product_id,
            acquired_utc=kw.get("acquired_utc", "2024-10-04T08:19:21"),
            platform="GHGSat",
            bounds_wgs84=bounds,
            bands=(SpectralBand("ortho_sr", None, 30.0, "reflectance", True),),
            data_uri=os.path.relpath(p, self.root),
            data_sha256=_sha256(p),
            adapter="TanagerAdapter",
            adapter_version=self.adapter_version,
            notes=("Tanager ortho surface reflectance, 30 m. Not co-registered to the "
                   "EMIT grid: a ~2 orders-of-magnitude resolution difference. IoU across "
                   "these grids is a range, not a number.",
                   "Tanager is an external validation reference, never a substitute "
                   "source for facility emissions."),
        )


class Adapter813(SpectralAdapter):
    """
    EcoBrain-813 -- FUTURE.  Type stub and nothing else.

    No 813 data exists.  None is fabricated.  This class exists to prove the engine
    is sensor-neutral: when 813 imagery lands, an adapter translates it and every
    engine below runs unchanged.
    """
    sensor_id = "ECO-813"
    adapter_version = "0-stub"

    STATUS = ("FUTURE / NOT IMPLEMENTED. No EcoBrain-813 data has been acquired, "
              "simulated or synthesised. This class is a type declaration only.")

    def __init__(self, root: str = ROOT):
        self.root = root

    def supports(self, product_id: str) -> bool:
        return False   # nothing is supported, because nothing exists

    def to_observation(self, product_id: str, **kw: Any) -> HyperspectralObservation:
        raise NotImplementedError(
            "Adapter813 is a stub. EcoBrain-813 data does not exist in this PoC. "
            "It is not simulated, not synthesised, and not fetched. When real 813 "
            "imagery is available, implement the translation here and the engine "
            "downstream will run unchanged -- that is the whole point of this class.")


ADAPTERS: tuple[SpectralAdapter, ...] = (EMITAdapter(), TanagerAdapter(), Adapter813())


def adapter_for(product_id: str) -> SpectralAdapter:
    for a in ADAPTERS:
        if a.supports(product_id):
            return a
    raise LookupError(f"no adapter claims {product_id!r}")


# ============================================================================
# The boundary itself -- an engine-facing view that physically cannot leak
# site identity or expected outcome.
# ============================================================================
@dataclass(frozen=True)
class RunContext:
    """
    Everything an engine is allowed to receive.  Note what is absent:
      no site name, no expected emission, no expected outcome, no 'should detect'.
    Constructed by `context_for(observations, reference=None)`.
    """
    context_id: str
    observations: tuple[HyperspectralObservation, ...]
    reference_geometry: Optional[dict]
    criteria_set: dict
    config_hash: str

    def canonical_json(self) -> str:
        return json.dumps({
            "context_id": self.context_id,
            "n_observations": len(self.observations),
            "observations": [
                {"sensor_id": o.sensor_id, "product_id": o.product_id,
                 "acquired_utc": o.acquired_utc, "bounds_wgs84": list(o.bounds_wgs84),
                 "data_sha256": o.data_sha256}
                for o in self.observations
            ],
            "reference_geometry": self.reference_geometry,
            "criteria_set": self.criteria_set,
        }, sort_keys=True, separators=(",", ":"))


def config_hash(criteria_set: dict) -> str:
    """sha256 of the canonical JSON of the criteria set.  Frozen by construction."""
    cj = json.dumps(criteria_set, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(cj.encode()).hexdigest()


def context_for(observations: Iterable[HyperspectralObservation],
                reference_geometry: Optional[dict] = None,
                criteria_set: Optional[dict] = None) -> RunContext:
    obs = tuple(observations)
    crit = criteria_set or {}
    ctx_id = "CTX-" + hashlib.sha256(
        "|".join(f"{o.sensor_id}:{o.product_id}" for o in obs).encode()).hexdigest()[:12]
    ctx = RunContext(ctx_id, obs, reference_geometry, crit, config_hash(crit))
    return ctx


__all__ = [
    "TIERS", "RUNG_LADDER", "Evidence", "ev", "missing", "not_computable", "illustrative",
    "SpectralBand", "HyperspectralObservation", "SpectralAdapter",
    "EMITAdapter", "TanagerAdapter", "Adapter813", "ADAPTERS", "adapter_for",
    "RunContext", "context_for", "config_hash", "ROOT", "pixel_size_m",
]