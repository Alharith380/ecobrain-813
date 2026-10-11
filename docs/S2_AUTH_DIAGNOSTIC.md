# S2 Auth Diagnostic — Earthdata / LP DAAC access to `EMITL2BCH4PLM.002`

**Purpose.** Isolate exactly which link in the Earthdata retrieval chain fails, state precisely which
credential is required, and confirm whether the existing session is sufficient. No bypass was
attempted at any point. No token was requested from the user during this diagnostic.

**Verdict in one line.** CMR discovery and URS credential authentication both succeed; the chain
breaks at exactly one place — the **OAuth authorization step** (`/oauth/authorize`) — and the binary
download is therefore never reached.

---

## 1. The retrieval chain, staged

Four distinct links must all succeed. Each was exercised independently and in order.

| # | Stage | Endpoint | Result | Evidence |
|---|-------|----------|--------|----------|
| 1 | **CMR granule discovery** | `cmr.earthdata.nasa.gov/search/granules.json` | **PASS** | HTTP 200, `CMR-Hits: 5` |
| 1b | Data host reachable | `data.lpdaac.earthdatacloud.nasa.gov` | **PASS** | HTTP 302 → `urs.earthdata.nasa.gov/oauth/authorize?client_id=…` |
| 2 | **URS credential auth** | `urs.earthdata.nasa.gov/login` → `/profile` | **PASS** | `/profile` returns "Earthdata User Profile", no password field |
| 3 | **OAuth authorization** | `urs.earthdata.nasa.gov/oauth/authorize` | **FAIL ← failure point** | HTTP 200 but body is the Earthdata **login page**, 8,317 B, `text/html` |
| 4 | Binary download | `…/lp-prod-protected/…/EMIT_L2B_CH4PLM_002_*.tif` | **NEVER REACHED** | returns the same 8,317 B HTML, magic `3c21444f` (`<!D`) |

The stage-3 response is the decisive observation. The request *succeeds* at the HTTP layer and the
session cookie is present, yet the endpoint re-serves an interactive login page instead of issuing an
authorization code. No `code=` parameter ever appears in the redirect chain.

## 2. The credential that is actually required

Stated exactly, because "log in to Earthdata" is not sufficient:

> An **EDL application token** — a signed Bearer JWT with the `edl_ops` scope — issued for the LP DAAC
> OAuth client **`FtSFfbOeuxDcdf4px-elGw`**; **or** an EDL session that the `/oauth/authorize`
> endpoint will honour.

Username + password authenticates the *user* (stage 2 passes) but does **not** satisfy the LP DAAC
OAuth authorization step (stage 3 fails). These are two different grants and the session proves only
the first.

A previously-held Bearer token was tested and rejected with `{"error":"invalid_token"}` on a URL
proven to work. It is well-formed and unexpired (`uid alharethmayyasa`, `exp` 2026-12-02, decodes
cleanly), so the failure is a **signature** problem, not an expiry or scope problem — most likely a
transcription error in the signature segment when it was copied into context. It is not recoverable
locally; no cached copy exists anywhere on disk.

## 3. Session forensics

- Cookies obtained after a successful credential login: `_urs-gui_session`, `f5_cspm`, `urs_guid_ops`,
  `urs_user_already_logged`.
- `GET /home` → "Earthdata User Profile". The session is genuinely authenticated.
- `GET /oauth/authorize?client_id=FtSFfbOeuxDcdf4px-elGw&…` → login page, with the interstitial
  *"You are already logged in, and we are redirecting you back to the previous site."*
- A `curl` cookie jar also fails to retain `_urs-gui_session`, so the failure is not an artefact of
  the Python client.

Conclusion: the session is valid but is **not accepted by the OAuth authorization endpoint**. This is
an Earthdata-side authorization-grant behaviour, not a client bug and not something to work around.

## 4. Local network note

`urs.earthdata.nasa.gov` does not resolve from this host (`SERVFAIL`). DNS-over-HTTPS resolves it to
`198.118.243.33`, and `s2_fetch_plm.py` monkey-patches `socket.getaddrinfo` to use that address while
still sending the correct SNI/hostname. This is a resolver workaround only — it is **not** an
authentication bypass, and it did not get the request past stage 3.

---

## 5. What was already on disk — and a self-inflicted contamination

This is the most important finding in this document, and it was **my own error**, not NASA's.

`s2_fetch_plm.py` wrote any HTTP 200 response body to disk without checking what it was. When the
LP DAAC endpoint re-serves the Earthdata login page it answers **HTTP 200 with HTML**. The result:

```
data/emit/EMITL2BCH4PLM.002/EMIT_L2B_CH4PLM_002_20230608T053135_000357/
    EMIT_L2B_CH4PLM_002_20230608T053135_000357.tif        9,876 B   <-- HTML login page
    EMIT_L2B_CH4PLMMETA_002_20230608T053135_000357.json   9,886 B   <-- HTML login page
    … (10 files total, all 8,317–9,886 B, all starting with "<!D")
```

**Ten Earthdata login pages were sitting in the product tree wearing `.tif` and `.json` extensions.**
A downstream stage reading `EMIT_L2B_CH4PLM_002_*.tif` would have consumed a web page as a plume
mask and produced confident nonsense.

Actions taken:

1. All 10 files moved to `data/emit/_quarantine_html_not_data/`, preserving relative paths. The
   quarantine directory name states plainly that its contents are **not data**.
2. Empty granule directories removed. `data/emit/EMITL2BCH4PLM.002/` now contains **0 files**.
3. `s2_fetch_plm.py` hardened: it now checks payload **magic bytes against the file extension**
   (`II`/`MM` for `.tif`, `{`/`[` for `.json`) and refuses to write anything that fails the check,
   reporting `REFUSED` instead. A 200 response can no longer create a fake data file.
4. All 21 `EMITL2BCH4ENH.002` TIFFs verified intact (12.5 MB ENH, 11.2 MB SENS, 11.2 MB UNCERT).

---

## 6. What the official `CH4PLM` product actually is

Retrieved from CMR `umm_json`, which requires **no authentication at all**. This is authoritative
product documentation and it materially changes how the product must be used.

- Collection title: **"EMIT L2B Estimated Methane Plume Complexes 60 m V002"** — the 60 m figure
  matches the measured ENH pixel size of 54.57 × 60.26 m.
- The product is delivered in **three** parts (EMIT ATBD §5):
  1. `EMITL2BCH4PLM` — 1-band cloud-optimised GeoTIFF,
  2. `EMITL2BCH4PLMMETA` — **GeoJSON** carrying plume metadata.
- The abstract describes it as providing plume complexes **in ppm·m with uncertainty data**, and:
  > "The EMITL2BCH4PLM data product will only be generated where methane plume complexes have been
  > identified."

**Therefore `CH4PLM` is not a binary mask.** It is a plume-complex raster in the same units as
`CH4ENH` (ppm·m), plus a GeoJSON. It cannot be silently substituted for the local detection mask,
and it would be wrong to treat it as one. What it *can* do is state authoritatively **where EMIT's own
detector placed plume complexes** — which is exactly the adjudication S2 needs.

### 6.1 Five granules exist, matching the spec

| Plume ID | Timestamp (UTC) | Matches spec §1.2 |
|---|---|---|
| 000357 | 2023-06-08T05:31:35 | ✔ |
| 001976 | 2023-11-27T09:19:46 | ✔ |
| 003523 | 2024-04-19T09:26:33 | ✔ |
| 003589 | 2024-08-21T08:21:52 | ✔ |
| 003701 | 2024-10-22T07:49:13 | ✔ |

One granule per overpass date. Total ≈ 44 kB across all ten files.

### 6.2 The browse PNG is genuinely public — and is not data

`lp-prod-public` is **unauthenticated**. The browse image downloaded with zero credentials:

```
EMIT_L2B_CH4PLM_002_20230608T053135_000357.png   3,863 B   HTTP 200
```

Parsed with the standard library only (no new package):

- `IHDR`: **64 × 34** pixels, 8-bit, colortype 2, non-interlaced
- Chunks: `IHDR`, `tRNS`, `IDAT`, `IEND` — **no `tEXt`, no `iTXt`, no georeferencing tags**
- **205 distinct colours**, viridis-like ramp
- Colour histogram: 29.7 % black, 21.2 % `(13,8,135)`, 1.15 % `(240,249,33)` (brightest)

This is a **64 × 34 thumbnail with no spatial reference**. It cannot adjudicate 54.6 × 60.3 m pixels
at a specific location. It is retained as evidence of what the product looks like, and is explicitly
**not** used to derive a mask or a geometry. The `.tif` and `.json` siblings are **404** in the public
bucket — only the browse image is exposed.

---

## 7. Summary of the authentication failure

| Question | Answer |
|---|---|
| Which credential is required? | EDL **application token** (Bearer JWT, `edl_ops` scope) for LP DAAC client `FtSFfbOeuxDcdf4px-elGw`, or a session the `/oauth/authorize` endpoint accepts |
| Is the existing session sufficient for `CH4PLM`? | **No.** It authenticates the user but is not honoured by the OAuth authorization endpoint |
| Exact failure point | **Stage 3, OAuth `/oauth/authorize`** — returns the login page (HTTP 200, `text/html`, 8,317 B) instead of an authorization code |
| Was CMR discovery reached? | Yes — works anonymously, HTTP 200, 5 granules |
| Was the binary download reached? | **No.** Never; no product bytes can arrive while stage 3 fails |
| Was any bypass attempted? | **No.** |
| Is any usable `CH4PLM` data on disk? | **No.** Zero genuine bytes. The 10 files that existed were login pages, now quarantined |

The blocker is external, reproducible, and entirely on the credential side of the chain.
