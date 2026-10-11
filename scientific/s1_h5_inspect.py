"""S1 Gate 3 — verify the two downloaded Tanager HDF5 scenes are readable.

Structure check only (no science engine): dataset inventory, shapes, dtypes,
and a light read of the small QA masks to prove the data is real, not a shell.
"""
import os
import h5py
import numpy as np

FILES = [
    r"C:\Users\DELL\Desktop\hakathon\data\tanager\20241004_081921_28_4001_basic_sr_hdf5.h5",
    r"C:\Users\DELL\Desktop\hakathon\data\tanager\20241004_081921_28_4001_ortho_sr_hdf5.h5",
]
ROOT = "HDFEOS/GRIDS/HYP/Data Fields"
MASKS = ("beta_cloud_mask", "beta_cirrus_mask", "nodata_pixels")


def inventory(f):
    rows = []
    f.visititems(lambda n, o: rows.append((n, o.shape, o.dtype))
                 if isinstance(o, h5py.Dataset) else None)
    return rows


for path in FILES:
    print("=" * 78)
    name = os.path.basename(path)
    print(f"{name}\n  bytes = {os.path.getsize(path):,}")
    try:
        with h5py.File(path, "r") as f:
            print(f"  OPEN OK   root keys = {list(f.keys())}")
            rows = inventory(f)
            print(f"  datasets  = {len(rows)}")
            for n, s, d in rows:
                print(f"    {n:<58} {str(s):<24} {d}")

            if ROOT in f:
                g = f[ROOT]
                print(f"  data fields = {len(list(g.keys()))}: {list(g.keys())}")

                # read only the tiny QA masks — proves real data, not a corrupt file
                present = [m for m in MASKS if m in g]
                if present:
                    cloud = f[f"{ROOT}/beta_cloud_mask"][:] if "beta_cloud_mask" in g else None
                    nod = f[f"{ROOT}/nodata_pixels"][:] if "nodata_pixels" in g else None
                    cir = f[f"{ROOT}/beta_cirrus_mask"][:] if "beta_cirrus_mask" in g else None
                    print(f"  mask dtype cloud={cloud.dtype} nodata={nod.dtype} cirrus={cir.dtype}")
                    print(f"  mask values cloud={np.unique(cloud)[:8]} nodata={np.unique(nod)[:8]} cirrus={np.unique(cir)[:8]}")
                    valid = (nod == 0) & (cloud == 0) & (cir == 0)
                    print(f"  valid pixels = {valid.mean() * 100:.1f}%   "
                          f"cloud != 0 = {(cloud != 0).mean() * 100:.1f}%")

                sr = f.get(f"{ROOT}/surface_reflectance")
                if sr is not None:
                    print(f"  surface_reflectance shape={sr.shape} dtype={sr.dtype} "
                          f"chunks={sr.chunks} compression={sr.compression}")
                    # read one scanline slice only — cheap proof it decodes
                    line = sr[:, sr.shape[1] // 2, sr.shape[2] // 2]
                    print(f"  centre spectrum: n={line.size} "
                          f"min={np.nanmin(line):.4f} max={np.nanmax(line):.4f} "
                          f"finite={np.isfinite(line).mean() * 100:.1f}%")

                # geometry / attributes
                geo = f.get(f"{ROOT}/geometry")
                if geo is not None:
                    print(f"  geometry: {list(geo.keys()) if hasattr(geo, 'keys') else geo}")
                for attr in ("projection", "geolocation"):
                    a = f.get(f"{ROOT}/{attr}")
                    if a is not None:
                        print(f"  {attr}: {a}")
    except Exception as exc:  # noqa: BLE001
        print(f"  OPEN FAILED: {type(exc).__name__}: {exc}")

print("=" * 78)
print("reference raster for the IoU comparison:")
import rasterio
with rasterio.open(r"C:\Users\DELL\AppData\Local\Temp\s1_ql_ch4.tif") as ds:
    print(f"  ortho_ql_ch4: {ds.width}x{ds.height} crs={ds.crs} "
          f"res={ds.res} dtype={ds.dtypes[0]}")
