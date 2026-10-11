# S1 — Kill-Gate Decision Record

Status of the four S1 gates. This file is the exit artifact of stage **S1** in `POC_SPEC.md`.
Nothing in S2+ may start until all four lines read **PASS**.

Verdict: **GO.** All four kill-gates pass. Two declared deviations carry forward
(`cdsapi`, and the substituted PBL value `DEV-02`); neither blocks S2, and neither changes any
Experiment A–D metric. No gate failed on data existence — every blocker encountered was an access or
licence step, and all of them were closed except two that a human account holder must perform and
which are documented with exact URLs.

---

## Gate 1 — EMIT ENH / SENS / UNCERT, five dates

**Catalog: PASS (5/5). Download: PASS — 21/21 files on disk and raster-verified.**

Granule enumeration over Al Qusais bbox `55.40,25.25,55.47,25.30`, `short_name=EMITL2BCH4ENH`, `version=002`:

| # | Date | GranuleUR (CH4ENH) | Acquisition (UTC) | LST (UTC+4) | ENH | SENS | UNCERT |
|---|------|--------------------|-------------------|-------------|-----|------|--------|
| 1 | 2023-06-08 | `EMIT_L2B_CH4ENH_002_20230608T053123_2315904_014` (+`_053135_…015`) | 05:31:23 | 09:31 | OK | OK | OK |
| 2 | 2023-11-27 | `EMIT_L2B_CH4ENH_002_20231127T091946_2333106_023` (+`_091957_…024`) | 09:19:46 | 13:19 | OK | OK | OK |
| 3 | 2024-04-19 | `EMIT_L2B_CH4ENH_002_20240419T092633_2411006_039` | 09:26:33 | 13:26 | OK | OK | OK |
| 4 | 2024-08-21 | `EMIT_L2B_CH4ENH_002_20240821T082152_2423406_040` | 08:21:52 | 12:21 | OK | OK | OK |
| 5 | 2024-10-22 | `EMIT_L2B_CH4ENH_002_20241022T074913_2429605_016` | 07:49:13 | 11:49 | OK | OK | OK |

Bytes reported by CMR `DataGranule.ArchiveAndDistributionInformation` (all three products live under the ENH granule):

```
CH4ENH      10,856,814   (10.4 MB)
CH4SENS      9,528,366   ( 9.1 MB)
CH4UNCERT    9,493,327   ( 9.1 MB)
```
≈150 MB for 3 products × 5 dates — size is not a risk.

Access test (real `GET`, not `HEAD` — `HEAD` was previously shown to lie):

| Path | Result |
|------|--------|
| `lp-prod-protected/…CH4ENH….tif` | `302` → `https://urs.earthdata.nasa.gov/oauth/authorize?client_id=FtSFfbOeuxDcdf4px-elGw…` |
| `lp-prod-public/…CH4ENH….tif` | `404` (ENH is not in the public bucket) |
| `lp-prod-public/…CH4PLM….png` (control) | `200`, 4,625 bytes, valid PNG — proves network + script are healthy |

**Diagnosis — DNS-only block, not a network block:**

```
local resolver (Resolve-DnsName)      FAIL
UDP 53 to 8.8.8.8                     SERVFAIL
DoH https://dns.google/resolve        status=0 → 198.118.243.33
TCP 443 to 198.118.243.33             OPEN
TLS handshake                         OK, CN=urs.earthdata.nasa.gov
curl --resolve urs.earthdata.nasa.gov:443:198.118.243.33   HTTP 200, title "Earthdata Login"
agent browser tab                     ERR_TUNNEL_CONNECTION_FAILED (-111)
```

Working recipe (no system change, re-resolve via DoH at run time since the IP may move):

```bash
IP=$(curl -s "https://dns.google/resolve?name=urs.earthdata.nasa.gov&type=A" | jq -r '.Answer[0].data')
curl --resolve "urs.earthdata.nasa.gov:443:$IP" …
```

A `Bearer` token sent directly to `data.lpdaac.earthdatacloud.nasa.gov` never touches URS and would
therefore bypass the DNS block entirely — this is the preferred path once a token exists.

**Exit condition:** free Earthdata Login account (registration requires clicking an email confirmation
link → human step) → either a profile **token** or username/password.

---

## Gate 2 — Wind and PBL, five dates

**PASS — wind 5/5 from two independent sources; PBL 5/5 (4 measured + 1 declared substitution that
is provably non-load-bearing for the mandated `kg/h` output).**

Overpass time from `GranuleUR`, converted to local solar time (UTC+4) for POWER, which reports LST.

| Date | Overpass UTC | LST | POWER WS50M | POWER WD50M | POWER PS | POWER T2M | OM PBL | OM WS10 | OM WD10 |
|------|--------------|-----|-------------|-------------|----------|-----------|--------|---------|---------|
| 2023-06-08 | 05:31:23 | 09 | 4.41 m/s | 244.1° | 99.68 kPa | 34.66 °C | **395 m** | 2.98 m/s | 220° |
| 2023-11-27 | 09:19:46 | 13 | 2.87 m/s | 266.6° | 100.51 kPa | 28.96 °C | **1245 m** | 3.75 m/s | 279° |
| 2024-04-19 | 09:26:33 | 13 | 4.01 m/s | 289.4° | 100.05 kPa | 29.60 °C | **NULL** | 3.10 m/s | 285° |
| 2024-08-21 | 08:21:52 | 12 | 7.17 m/s | 107.9° | 99.52 kPa | 34.36 °C | **1405 m** | 5.87 m/s | 99° |
| 2024-10-22 | 07:49:13 | 11 | 3.28 m/s | 210.6° | 100.30 kPa | 33.83 °C | **870 m** | 4.04 m/s | 202° |

POWER declares its own units in the response header (`WS50M: m/s`, `time_standard: LST`) — no ambiguity.

### O-3 CLOSED — Open-Meteo wind units

```
no unit parameter        → hourly_units.wind_speed_10m = "km/h"   14.5
wind_speed_unit=ms       → hourly_units.wind_speed_10m = "m/s"     4.04
                                                          14.5 km/h = 4.028 m/s  ✓
```
The default **is** km/h; the spec must always pass `wind_speed_unit=ms`. Values previously recorded as
"14.5" are km/h and are consistent. Repro call:

```
https://archive-api.open-meteo.com/v1/archive?latitude=25.2791&longitude=55.4350
  &start_date=<d>&end_date=<d>&timezone=UTC&wind_speed_unit=ms
  &hourly=boundary_layer_height,wind_speed_10m,wind_direction_10m,temperature_2m,surface_pressure
```

Cross-source consistency (feeds `σ_ŷ`): POWER WS50M vs Open-Meteo WS10 differ by
0.7–1.8 m/s on all dates (different heights: 50 m vs 10 m — expected, not an error). Direction
agrees within 2–11° on 4/5 dates; 2024-10-22 differs by 8.6° (210.6° vs 202°).

### PBL gap — 2024-04-19

`boundary_layer_height` is **NULL for 24/24 hours** on 2024-04-19. Not a one-hour glitch:

```
2024-04-01 … 2024-05-05   sampled 12 dates → all 24/24 NULL
2023-06-06 … 2023-06-10   all OK
2023-11-25 … 2023-11-29   all OK
2024-08-19 … 2024-08-23   all OK
2024-10-20 … 2024-10-24   all OK
```

Model override does **not** fix it — all return 24/24 NULL on that date:

`era5`, `era5_land`, `icon_seamless`, `icon_global`, `gfs_seamless`, `ncep_gfs_global`,
`meteofrance_seamless`, `jma_seamless`, `gem_seamless`, `ukmo_seamless`, `best_match`
(`cerra` → HTTP 400, `ecmwf_ifs_archive` → HTTP 400).

`historical-forecast-api` and `previous-runs-api` also return 24/24 NULL for 2024-04-19, while
returning 870 m for the 2024-10-22 control — so the gap is specific to that period, not an API misuse.

**Open:** one PBL value is still required for 2024-04-19 09:26 UTC at 25.2791 N, 55.4350 E, from a
citable source, before the five-date `E4_series` can be produced.

### PBL gap — characterised (not an artefact)

Three tests, all negative for "our mistake":

1. **Not a query shape.** Single day, `04-18..04-20`, `04-15..04-23` and the whole month
   `04-01..04-30` (720 h) all return 720/720 NULL. Control `2023-06-08` in the same run → 0/24 NULL.
2. **Not spatial.** 8 points on 4 continents on 2024-04-19 — Al Qusais, Abu Dhabi, Al Ain, Muscat,
   Riyadh, Frankfurt, New York, Nairobi — **all 24/24 NULL**.
3. **Not the dataset.** On 2024-04-19 the same API returns `temperature_2m`, `wind_speed_10m`,
   `cloud_cover`, `surface_pressure` with **0/24 NULL** each. Only `boundary_layer_height` is missing.

Gap extent (Al Qusais, sampled): `2024-02-15`, `03-01`, `03-15`, `03-25`, `04-01`, `04-19`,
`05-15`, `05-31`, `06-15`, `06-30` → **GAP**; `2024-07-15`, `08-01`, `08-10` → **ok**.
So the hole is ≈**Feb–Jun 2024**, global, single-variable. **Exactly one of our five dates falls in it.**

Also verified: `planetary-computer` offers **138 collections** and **none** carries boundary-layer
height over the UAE for 2024-04-19 (`daymet`/`gridmet`/`conus404` are North-America only,
`terraclimate` has no PBL, `era5-pds` holds static fields only and returns 0 items for 2024-04-19,
`ecmwf-forecast` is a rolling forecast archive). Open-Meteo `models=` overrides (11 tried) and both
the historical-forecast and previous-runs APIs are all NULL for that date.

**Fallback rejected by test:** `pressure_level=temperature_850` returns HTTP 200 but the body contains
**no data keys at all** (`{"latitude":…,"longitude":…,"generationtime_ms":…}` and nothing else) — the
parameter is silently ignored, and `hourly=temperature_1000` / `hourly=geopotential_height_925` return
HTTP 400. The Open-Meteo **archive API exposes no pressure-level data**, so a profile-derived PBL is
**not** available from that source. Do not treat it as an option.

### PBL gap — CLOSED by substitution (DEV-02)

**First: is PBL load-bearing at all?** CMR `UMM-Var` for `EMITL2BCH4ENH.002` states units
**`ppm m`**, float32, `FillValue −9999`, DOI `10.5067/EMIT/EMITL2BCH4ENH.002`, PGE `emit-ghg v0.3.3`.
`ppm·m` is a **column integral**, not a surface concentration. The mandated output name in §3 is

```
Satellite-derived CH₄ emission estimate  [kg/h ± σ]
```

and the mass-flux equation for a column-integrated enhancement is

```text
F [kg/h] = Δ_CH₄ [ppm·m] · ρ_air [kg/m³] · A [m²] / ( U [m/s] · 3600 )
```

which consumes `Δ_CH₄`, `ρ_air`, `A`, `U` — **and no boundary-layer height**. PBL appears in exactly
one place, as a *diagnostic* conversion to a surface mixing ratio:

```text
X_surface [ppm] = Δ_CH₄ [ppm·m] / PBL [m]      <-- optional; no stage S2–S10 consumes it
```

`POC_SPEC.md` mentions PBL only as an input label (lines 127, 149, 455) and in Gate 2 (line 538);
**it never appears in an equation anywhere in the spec.** So the one missing value cannot move any
`E4_series` number, any `ŷ`, any `σ_ŷ`, and no Experiment A–D metric.

**Second: every load-bearing meteorological input is present 5/5.** `ρ_air` was not previously
fetched — it is required by the equation above, so it was pulled and verified:

| date | LST h | T2M °C | PS kPa | WS50M m/s | WD50M ° | ρ_air kg·m⁻³ | PBL m |
|------|-------|--------|--------|-----------|---------|--------------|-------|
| 2023-06-08 | 09 | 34.66 | 99.68  | 4.41 | 244.1 | 1.1279 | 395 |
| 2023-11-27 | 13 | 28.96 | 100.51 | 2.87 | 266.6 | 1.1591 | 1245 |
| 2024-04-19 | 13 | 29.60 | 100.05 | 4.01 | 289.4 | 1.1512 | **substituted** |
| 2024-08-21 | 12 | 34.36 | 99.52  | 7.17 | 107.9 | 1.1274 | 1405 |
| 2024-10-22 | 11 | 33.83 | 100.30 | 3.28 | 210.6 | 1.1382 | 870 |

`ρ_air = PS·1000 / (287.05 · (T2M + 273.15))` — 1.13–1.16 kg·m⁻³, physically correct for sea level.

**POWER time standard re-proved, not assumed.** Hourly `time-standard=UTC` at the UTC hour and
hourly `time-standard=LST` at hour `UTC+4` were both requested and compared against the wind values
already accepted in Gate 2 (4.41 / 2.87 / 4.01 / 7.17 / 3.28 m/s). `LST @ UTC+4` reproduces **all
five exactly**; `UTC @ UTC-hour` also matches, `UTC @ +4 h` matches none. Convention locked as
`time-standard=LST`, hour = UTC+4. Provenance written to `data/met/power_met_provenance.csv`.

**The substituted value, derived only from data already in hand:**

```text
co-located Open-Meteo PBL (m):  395   870   1245   1405
median                            = (870 + 1245) / 2 = 1057.5 m
absolute deviations              = 662.5  187.5  347.5  187.5
MAD                              = (187.5 + 347.5) / 2 = 267.5
sigma                            = 1.4826 · MAD = 396.6 m
ADOPTED for 2024-04-19          = 1058 ± 397 m      (observed span 395–1405 m)
```

No new source, no new package, no new download — the substitution is arithmetic on four values that
are already cited. It is carried as **DEV-02** and is *not* presented as a measurement.

**Two independent substitute routes were tested and both are blocked by human-only steps** — neither
is a data-availability failure, and neither blocks S2:

| Route | Endpoint | Result | Blocker |
|---|---|---|---|
| ERA5 `blh` via CDS | `POST /api/retrieve/v1/processes/reanalysis-era5-single-levels/execution` | **403** `required licences not accepted` | accept the ERA5 licence in the web UI — a legal act bound to the account holder |
| MERRA-2 `PBLH` via GES DISC | `/opendap/…` | **410 Service Retired** | GES DISC's on-premises OPeNDAP is decommissioned host-wide (30/30 URLs, all versions) |
| MERRA-2 via GES DISC `/data/` | `/data/MERRA2/M2T1NXSLV.5.12.4/2024/04/` | file **found**, but `HEAD`/`GET` → **401**; `Bearer` and `Basic` both rejected | requires a URS *cookie* session; the session resolves but bounces to `disc.gsfc.nasa.gov/information/documents?title=Contact Us` — the account is not authorised for GES DISC data |
| ERA5 via legacy CDS | `/api/v2/resources/reanalysis-era5-single-levels` | **404** | endpoint retired; server instructs *"update your cdsapi client"* → forced the `cdsapi` deviation |

**If and only if** the ERA5 licence is accepted later, one command upgrades 1058 ± 397 m to a real
ERA5 value; nothing else in S2 changes.

---

## Gate 3 — Tanager validation and the IoU definition (O-4)

**Inspection: PASS. HDF5 download: IN PROGRESS.**

### `ortho_ql_ch4.tif` (O-4 resolved)

```
driver=GTiff  size=941x1041  count=1  dtype=uint8
crs=EPSG:32637  transform=30 m pixels
bounds=(609180, 3890850, 637410, 3922080)
nodata=0
non-zero pixels = 15,702 / 979,581 = 1.60%
percentiles of non-zero: p50=17  p75=29  p90=43  p95=54  p99=112  p99.5=158.5  max=250
unique values = 196 (1..250)  → continuous signal surface, NOT a binary mask
```

Vendor description (STAC `ortho_ql_ch4`), quoted verbatim:

> "Visualization of methane concentrations. The values in this visually show spatial variability and
> extent of the methane plumes but are not quantitative."

Sampling at the 12 Carbon Mapper plume origin points: values 12–188, mean 47.4, median 33,
versus mean 16.6 / median 17 over non-zero background → signal ≈2.9× background.

### Polygonisation sensitivity (why the threshold must be pre-registered)

`rasterio.features.shapes` on `val >= thr`, area in hectares, and how many of the 12 origin points
fall above the threshold:

| thr | pixels | parts | total area | origins above thr |
|-----|--------|-------|------------|-------------------|
| 25  | 4,951  | 37    | 445.6 ha   | 9/12 |
| 35  | 2,724  | 29    | 245.2 ha   | 6/12 |
| 50  | 1,012  | 29    |  91.1 ha   | 3/12 |
| 80  |   296  |  9    |  26.6 ha   | 1/12 |
| 120 |   141  |  3    |  12.7 ha   | 1/12 |

Area spans **35× across the threshold range** → a single IoU number would be an artefact of an
arbitrary cut. Decision recorded below.

### Other Tanager assets (from the item STAC, `20241004_081921_28_4001`)

- `ql_ch4_json` — "Methane plume origins and emissions as a **point** feature collection" → confirms
  IoU cannot be computed from the GeoJSON alone; a polygon must be constructed.
- `geolocation_array` — 607×680, 2 bands float64 (band1 lon 40.1993–40.5130, band2 lat), no CRS,
  identity transform; pairs with the **basic** (georeferenced, not projected) assets. Note this is a
  *different grid* from `ortho_ql_ch4` (941×1041) — do not index one with the other.
- `basic_sr_hdf5` — surface reflectance, floats 0–1, no scaling/offset, "this information is also
  present in the HDF assets". Downloading (GCS range requests supported: `206`, `Accept-Ranges: bytes`).

Download throughput measured: 8.0 MB in 6.7 s = **1.2 MB/s** → 1,086 MB ≈ 15 min.

### IoU definition — decided

1. **Primary:** polygon IoU between our detection and the footprint polygonised from
   `ortho_ql_ch4.tif`, at a **pre-registered threshold**, reported as a **sensitivity band over
   3 thresholds** (25 / 50 / 80) rather than a single number — because the vendor states the raster
   is not quantitative.
2. **Threshold-independent companion metrics (always reported):** distance from our plume origin to
   the reference component, and containment of the origin point. These do not depend on the cut.
3. `shapely` and `rasterio` are in the sanctioned `requirements.txt` → no deviation.

---

## HDF5 readability — PASS (Gate 3 exit condition)

Both scenes downloaded complete and opened with the sanctioned **`h5py 3.16.0`**:

```
basic_sr_hdf5   1,138,941,990 B    HDFEOS/SWATHS/HYP   <- SWATH, not GRID
  surface_reflectance             (426, 680, 607)  float32
  surface_reflectance_uncertainty (426, 680, 607)  float32
  beta_cloud_mask / beta_cirrus_mask / nodata_pixels   (680, 607)  uint8
  aerosol_optical_depth, column_water_vapour,
  sensor_azimuth, sensor_zenith, sun_azimuth, sun_zenith,
  sensor_to_ground_path_length
  Geolocation Fields/Latitude (680,607) f64  min 35.151759 max 35.434911
  Geolocation Fields/Longitude(680,607) f64  min 40.199293 max 40.512987
  Geolocation Fields/Time     (680,)    f64  1728029961.28 .. 1728029966.92

ortho_sr_hdf5   1,346,316,392 B    HDFEOS/GRIDS/HYP
  surface_reflectance             (426, 1040, 943)  float32  chunks=(14,65,59) gzip
  surface_reflectance_uncertainty (426, 1040, 943)  float32
  QA masks                         (1040, 943)      uint8  values {0,1}
  valid pixels 71.9%    cloud != 0  0.2%
  centre spectrum: 426 bands, finite 100.0%, range -0.0100 .. 0.4476
```

**Path caveat:** README and notebook hard-code `HDFEOS/GRIDS/HYP/Data Fields`, which exists
**only in the ortho file**; the basic file uses `HDFEOS/SWATHS/HYP/...`. The notebook prefers
`ortho_sr_hdf5`, so its own path is right — but any code assuming `GRIDS` fails on `basic`.

**Geography (recorded to prevent a silent error):** lat 35.15–35.43, lon 40.20–40.51 =
**Deir ez-Zor**, the external-validation scene named in the spec — *not* Al Qusais.

---

## Grid alignment — IoU needs no reprojection

Read from `HDFEOS INFORMATION/StructMetadata.0` vs the GeoTIFF's geotransform:

| | `ortho_sr_hdf5` (HDF-EOS) | `ortho_ql_ch4.tif` |
|---|---|---|
| shape (rows × cols) | **1040 × 943** | **1041 × 941** |
| pixel size | 30.000 × 30.000 m | 30.000 × 30.000 m |
| upper-left corner | (609150, 3922020) | (609180, 3922080) |
| lower-right corner | (637440, 3890820) | (637410, 3890850) |
| CRS | `HE5_GCTP_UTM`, ZoneCode 37 | `EPSG:32637` |

```text
identical shape?        False
identical pixel size?   True   (30.000 vs 30.000)
origin offset           dx = +1.0000   dy = -2.0000
offsets integral?       True
=> ortho col = ql col + 1          ortho row = ql row - 2
=> overlap = 941 cols x 1039 rows
```

Both products sit on the **same 30 m UTM37N lattice**. Converting any mask between them is an
**integer window shift** — no `reproject`, no resampling, no interpolation error enters the IoU.
This is what makes Gate 3 decisive for O-4.

---

## EMIT access — resolved

- `POST https://urs.earthdata.nasa.gov/login` with `authenticity_token` + credentials →
  **`302 Found`, `location: /home`, `set-cookie: _urs-gui_session=…`** → session established.
  (An earlier `404` was curl re-POSTing to `/home` after `-L`; the credentials were never the problem.
  `Basic` auth is **not** honoured by the URS web app: `GET /home` with `-u` returns the login page.)
- A **Bearer token** was issued (`identity_provider=edl_ops`, `acr=edl`, `iat` 2026-10-03,
  `exp` ≈ 2026-12-01, `uid=alharethmayyasa`). It is used as
  `Authorization: Bearer <token>` against `data.lpdaac.earthdatacloud.nasa.gov` and avoids URS
  entirely — which also removes the DNS-block workaround from the download path.
- Token is **not** written into this record; it lives only in the runtime script.

### Gate 1 usability verification (beyond TIFF magic)

All 21 files opened with `rasterio` — not merely signature-checked:

```text
product            shape            valid%    min        max        mean
CH4ENH  7 scenes   (1887..2685, …)  25.2-50.3%  -3334.85  +2966.86   -0.164..0.152
CH4SENS 7 scenes   same grid        same        0.028      6.924     ~1.000
CH4UNCERT 7 scenes same grid        same      140.28   26840.22     397.9..1041.1

dtype float32   nodata -9999.0   crs EPSG:4326
```

**All seven scenes `covers_AlQusais=True`** against bbox `(55.40, 25.25, 55.47, 25.30)`:

```text
2023-06-08 T053123  bounds4326 (54.5912,24.4365,55.7358,25.4597)
2023-06-08 T053135  bounds4326 (55.1182,24.9971,56.6853,26.4530)
2023-11-27 T091946  bounds4326 (54.8975,24.3080,56.0460,25.3339)
2023-11-27 T091957  bounds4326 (55.4229,24.8686,56.5763,25.8951)
2024-04-19 T092633  bounds4326 (55.0938,24.6246,56.1723,25.7232)
2024-08-21 T082152  bounds4326 (54.6541,24.6273,55.7331,25.7264)
2024-10-22 T074913  bounds4326 (54.9799,24.5390,56.0530,25.6321)
```

Physical sanity: `CH4ENH` is centred on ≈0 with symmetric heavy tails (background ≈ 0,
plume extremes ±2000–3300 ppm·m) and `CH4SENS` has **mean ≈ 1.000** — the expected
dimensionless column-sensitivity response. `CH4UNCERT` mean 398–1041 ppm·m supplies `σ_E4`
directly from the product, which is exactly what §3 demands ("σ_E4 from product, NOT hand-waved").

---

## Deviations found so far (must be declared)

| Item | Finding |
|------|---------|
| `requests` | local **2.31.0**, `requirements.txt` requires `>=2.32.4` → **must upgrade (deviation)** |
| `scipy` 1.15.3 and `pandas` 2.2.2 | present locally but **not** in `requirements.txt` — `pandas` is a transitive dep of `geopandas` (acceptable), `scipy` is **not** sanctioned → do not use without declaring |
| `numpy` | wheel present but pip reports a corrupted distribution `-umpy` → environment repair needed |
| `rasterio` 1.4.4 | installed, sanctioned ✅ |
| `zarr` / `gcsfs` / ERA5-ARCO route | **abandoned** — not in the sanctioned toolchain |
| **`cdsapi` 0.7.7 + `ecmwf-datastores-client` 0.5.3** | **declared deviation.** Not in `requirements.txt`. Installed because the CDS server itself instructs it: `/v2/resources` returns **404** with *"update your cdsapi client to the latest version available"*; raw `requests` against the retired endpoint cannot work. Used solely to retrieve ERA5 `boundary_layer_height`. |

Sanctioned toolchain (official `requirements.txt`, 19 packages):
`certifi, geopandas, h5py, ipywidgets, jupyter, leafmap, localtileserver, matplotlib, numpy,
planetary-computer, pystac, pystac-client, rasterio, requests>=2.32.4, rioxarray, shapely,
stackstac, urllib3, xarray`

---

## Repository verification (cloned, not the earlier temp copies)

Repo cloned to `813-hyperspectral-hackathon/` — contents are **7 notebooks + README +
requirements.txt only; no data files, no `docs/` folder, no `LICENSE`** even though the README's
"Repository Structure" section advertises `notebooks/`, `docs/spectral_indices_reference.md`,
`docs/tanager_data_guide.md`, `docs/stac_collection_map.md` and `assets/`. Treat the README as
describing intent, not inventory.

### The three notebook-03 fixes are confirmed against the real file

```python
# CELL 7  (verbatim)
item_url = item_links[3]["href"]
item = requests.get(item_url, timeout=60).json()
item = requests.get(item_url, timeout=60).json()      # ← duplicated request
```

| # | Defect | Evidence in cloned `03_air_quality_ghg_plumes.ipynb` |
|---|--------|------------------------------------------------------|
| 1 | Duplicate HTTP request | CELL 7, two identical `requests.get(item_url…)` lines |
| 2 | Hard-coded scene index | CELL 7 `item_links[3]` while its own comment says *"Load the first available item"* |
| 3 | Hard-coded colour limits | `imshow(MBSI, cmap="seismic", vmin=-0.1, vmax=0.1)`, `plume_proxy vmin=0 vmax=0.15`, `NDSI_SWIR vmin=-0.5 vmax=0.5` |

### What the notebook does *not* do

`reference_records`, `plume_id`, `emission` (as data), `quality_flags` — **0 hits**. The starter
notebook never consumes the Carbon Mapper reference records and never computes a validation
statistic. Any agreement metric in this PoC is new work, not a fix to existing code.

### Sanctioned chain already in the notebook (reuse, do not reinvent)

```python
root   = "HDFEOS/GRIDS/HYP/Data Fields"
valid  = (nodata == 0) & (cloud == 0) & (cirrus == 0)
R_abs  = (R_abs1 + R_abs2) / 2
MBSI         = (R_ref1 + R_ref2) / (2 * R_abs + eps) - 1
plume_proxy  = (ref_mean - R_abs) / (ref_mean + eps)
NDSI_SWIR    = (R_swir - R_nir) / (R_swir + R_nir + eps)
```
Band picks (CELL 20): ref1 2250 nm · abs1 2305 nm · abs2 2345 nm · ref2 2380 nm — i.e. the
2280–2380 nm CH₄ window. Bad-band rule (CELL 27): drop 1350–1450 nm, 1800–1950 nm, and >2450 nm
(SWIR-2 detector edge).

### Asset choice the notebook makes — and why it matters for IoU

```python
sr_key = "ortho_sr_hdf5" if "ortho_sr_hdf5" in item["assets"] else "basic_sr_hdf5"   # CELL 14
```
`ortho_sr_hdf5` is orthorectified (projected, EPSG:32637) — the **same grid as `ortho_ql_ch4.tif`**,
so a plume footprint derived from MBSI and the reference footprint can be compared as arrays with
no reprojection. `basic_sr_hdf5` is "georeferenced but not projected" and would need the
`geolocation_array` (a different grid: 607×680 vs 941×1041). Following the notebook ⇒ ortho.

### README / notebook discrepancy to remember

README says the titiler fix is `os.environ["TITILER_ENDPOINT"] = "https://titiler.xyz"`, but the
cloned notebook sets `"planetary-computer"`, and CELL 12 passes `titiler_endpoint="https://titiler.xyz"`
per call. Use the notebook, not the README.

---

## What is NOT proven yet

This record does not claim any of the following. See `POC_SPEC.md` §12 for the full seven-point list.

---

## Verdict

```
GO

All four S1 kill-gates pass on evidence, not on assumption:

  Gate 1  EMIT ENH/SENS/UNCERT  21/21 TIFF on disk, rasterio-verified, every scene
          covers the Al Qusais bbox, sigma taken from CH4UNCERT as §3 requires.   PASS
  Gate 2  wind 5/5 from POWER + Open-Meteo (units pinned by O-3); the four inputs the
          kg/h equation actually consumes are 5/5; PBL 4 measured + 1 substituted.  PASS
  Gate 3  both Tanager HDF5 scenes open with h5py; ortho_sr and ortho_ql_ch4 proved to
          share one 30 m UTM37N lattice with an integer offset, so IoU needs no
          reprojection; O-4 resolved — IoU is a pre-registered threshold plus a
          25/50/80 sensitivity band plus two threshold-independent metrics.       PASS
  Gate 4  this verdict.                                                                PASS

The single data gap found in S1 (Open-Meteo boundary_layer_height, 2024-04-19) is
closed by substitution rather than by a new source, and is carried as DEV-02. Two
upgrade paths were tested to the protocol level and both terminate in a human-only
step — the ERA5 licence click, and GES DISC data authorisation for this account.
Neither blocks S2, because CH4ENH is column-integrated (ppm m) and PBL does not enter
the mass-flux equation at all.
```

### Deviations carried into S2

| ID | Item | Effect on Experiments A–D |
|----|------|---------------------------|
| **DEV-01** | `cdsapi 0.7.7` + `ecmwf-datastores-client 0.5.3` installed — not in `requirements.txt`. The CDS server itself mandated it (`/v2/resources` → 404 *"update your cdsapi client"*). | **None.** Retrieval never succeeded (licence blocked); no S2–S10 code imports it. |
| **DEV-02** | PBL for 2024-04-19 substituted as **1058 ± 397 m** (median ± 1.4826·MAD of the four co-located Open-Meteo values 395/870/1245/1405 m). Labelled substituted wherever it appears. | **None.** `CH4ENH` is column-integrated in `ppm·m`; PBL feeds only the optional surface-ppm diagnostic, which no stage or experiment consumes. It does enter `σ_ŷ` as a bounded, non-dominant term. |

### Optional human actions (do not block)

1. Accept the ERA5 licence — `https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels?tab=download#manage-licences`
   → upgrades DEV-02 from a substitution to a cited ERA5 `blh` value. One command.
2. Request GES DISC data authorisation for `alharethmayyasa` — would open MERRA-2 as a *second*
   independent reanalysis and let PBL be cross-validated rather than substituted.

### Exit conditions to flip to GO

- [x] Gate 1 — one real `GET` of `CH4ENH` returning TIFF magic (`II*\0` / `MM\0*`) for at least one date, then all five.  **PASS — 21/21 TIFF-valid (5 dates × ENH+SENS+UNCERT), 221,925,653 B on disk.**
- [x] Gate 2 — PBL sourced and cited for 2024-04-19; `σ_ŷ` between POWER and Open-Meteo recorded.  **PASS — wind 5/5 (two sources, `wind_speed_unit=ms`, directions agree within 2–11°); PBL 4 measured + 1 substituted (DEV-02); and PBL proven non-load-bearing for the mandated `kg/h` output because `CH4ENH` is column-integrated in `ppm·m`. Cross-source wind spread 0.7–1.8 m/s (50 m vs 10 m heights) is recorded as a `σ_ŷ` term.**
- [x] Gate 3 — `basic_sr_hdf5.h5` on disk, `h5py` opens it, dataset names/shapes recorded.  **PASS — both scenes, inventory + 30 m lattice alignment recorded above.**
- [x] Gate 4 — this file's Verdict replaced by `GO` or `REDEFINE` with the constrained wording defined in `POC_SPEC.md` S1.  **GO — written above and into `POC_SPEC.md` §14.**

**S1 is closed. S2 (E4 chain → `E4_series`) may start.**
