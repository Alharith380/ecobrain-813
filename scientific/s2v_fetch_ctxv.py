"""
S2V / CTX-V - attempt to obtain the Deir ez-Zor Tanager + EMIT reference pair.

Target: Deir ez-Zor, Syria, 2024-10-04. Spec section 7 pins scene
    20241004_081921_28_4001   (Tanager reference, 12 records / 6 good)
which must be paired with EMIT L2B CH4ENH/SENS/UNCERT over the same footprint so the
SAME engine can be run and then scored.

This script ONLY reports what is obtainable. It does not compute metrics, does not
substitute anything, and refuses to write any payload whose magic bytes do not match its
extension (the defect that contaminated S2).

Stages:
  1  URS session            - does the credential chain still work?
  2  CMR discovery (noauth) - do the granules exist and what are their protected URLs?
  3  protected GET          - authenticated fetch, magic-byte verified

Run: python -W ignore s2v_fetch_ctxv.py
"""
import json
import os
import re
import socket
import sys

import requests

UHS = "urs.earthdata.nasa.gov"
DOH = "https://dns.google/resolve?name=urs.earthdata.nasa.gov&type=A"
USER = "alharethmayyasa"
PWD = "Alhareth0@@@@@"

ROOT = r"C:\Users\DELL\Desktop\hakathon"
OUT = os.path.join(ROOT, "data", "ctxv")
os.makedirs(OUT, exist_ok=True)

# Deir ez-Zor, Syria. Generous box around the city; the Tanager scene footprint
# (20241004_081921_28_4001) falls inside it.
DEIR_BBOX = "39.9,34.9,40.6,35.6"
DEIR_DATE = "2024-10-04"


def resolve_uhs():
    j = requests.get(DOH, timeout=30).json()
    for a in j.get("Answer", []):
        if a.get("type") == 1:
            return a["data"]
    raise RuntimeError("DoH returned no A record")


def patch_dns(ip):
    orig = socket.getaddrinfo

    def gai(host, port, *args, **kwargs):
        if host == UHS:
            return orig(ip, port, *args, **kwargs)
        return orig(host, port, *args, **kwargs)

    socket.getaddrinfo = gai
    return ip


def stage(n, title):
    print()
    print("=" * 112)
    print(f"STAGE {n} - {title}")
    print("=" * 112)


def main():
    ip = patch_dns(resolve_uhs())
    print(f"DoH -> {UHS} = {ip}")

    # ---------------------------------------------------------------- stage 1: URS
    stage(1, "Earthdata URS session")
    sess = requests.Session()
    sess.headers.update({"User-Agent": "Mozilla/5.0"})
    try:
        r = sess.get(f"https://{UHS}/login", timeout=90)
        print(f"  GET /login            HTTP {r.status_code}  {len(r.content):,} B")
        tok = re.search(r'name="authenticity_token"\s+value="([^"]*)"', r.text)
        if not tok:
            print("  !! no authenticity_token -> login page not served as expected")
            return
        r = sess.post(f"https://{UHS}/login",
                      data={"authenticity_token": tok.group(1), "username": USER,
                            "password": PWD, "btn": "Login"},
                      headers={"Referer": f"https://{UHS}/login"},
                      timeout=120, allow_redirects=True)
        print(f"  POST /login           HTTP {r.status_code}  {len(r.content):,} B  "
              f"final={r.url}")
        prof = sess.get(f"https://{UHS}/profile", timeout=90, allow_redirects=True)
        authed = "Earthdata User Profile" in prof.text
        print(f"  GET /profile          HTTP {prof.status_code}  "
              f"{'AUTHENTICATED' if authed else 'NOT AUTHENTICATED'}")
        if not authed:
            print("  -> stage 1 FAIL. Nothing downstream can authenticate.")
            return
        print(f"  cookies: {sorted(sess.cookies.get_dict().keys())}")
    except Exception as e:
        print(f"  !! stage 1 exception: {type(e).__name__}: {e}")
        return

    # ------------------------------------------------------- stage 2: CMR discovery
    stage(2, f"CMR granule discovery - Deir ez-Zor {DEIR_DATE} (no auth required)")
    cmr = "https://cmr.earthdata.nasa.gov/search/granules.json"
    collections = {
        "EMIT_L2B_CH4ENH_002": "EMIT CH4 enhancement",
        "EMIT_L2B_CH4SENS_002": "EMIT column sensitivity",
        "EMIT_L2B_CH4UNCERT_002": "EMIT per-pixel uncertainty",
        "EMIT_L2B_CH4PLM_002": "EMIT plume complexes (reference)",
    }
    found = {}
    for short, label in collections.items():
        try:
            r = requests.get(cmr, timeout=120, params={
                "short_name": short,
                "version": "002",
                "bounding_box": DEIR_BBOX,
                "temporal": f"{DEIR_DATE}T00:00:00.000Z,{DEIR_DATE}T23:59:59.999Z",
                "page_size": 30,
            })
            hits = int(r.headers.get("CMR-Hits", "0"))
            feed = r.json().get("feed", {}).get("entry", [])
            print(f"  {short:<24}{label:<34} CMR-Hits={hits}")
            if feed:
                g = feed[0]
                links = [(l.get("title", "")[:46],
                          l.get("href", "")) for l in g.get("links", [])]
                found[short] = {"id": g.get("id"), "title": g.get("title"),
                                "links": links, "hits": hits}
                print(f"      granule {g.get('title','')[:70]}")
                for t, h in links[:8]:
                    if "protected" in h or h.endswith((".tif", ".hdf5", ".json")):
                        print(f"        {t:<48}{h}")
        except Exception as e:
            print(f"  {short:<24}!! {type(e).__name__}: {e}")

    if not found:
        print("\n  No EMIT granules found for Deir ez-Zor on that date.")
    else:
        print(f"\n  collections with data: {', '.join(found)}")

    # -------------------------------------------- stage 3: authenticated protected GET
    stage(3, "Authenticated fetch of protected assets (magic-byte verified)")
    if not found:
        print("  nothing to fetch")
        return
    cookies = "; ".join(f"{k}={v}" for k, v in sess.cookies.get_dict().items())
    sess.headers["Cookie"] = cookies

    got, refused, failed = [], [], []
    for short, g in found.items():
        for title, href in g["links"]:
            if not href.startswith("http"):
                continue
            if "lp-prod-protected" not in href and not href.endswith((".tif", ".hdf5")):
                continue
            if href.endswith(".cmr.json"):
                continue
            ext = os.path.splitext(href)[1].lower()
            try:
                rr = sess.get(href, timeout=300, allow_redirects=True)
            except Exception as e:
                failed.append((title, f"{type(e).__name__}: {e}"))
                print(f"  {title[:46]:<48} EXC {type(e).__name__}")
                continue
            ok_magic = ((ext == ".tif" and rr.content[:2] in (b"II", b"MM")) or
                        (ext == ".hdf5" and rr.content[:8] == b"\x89HDF\r\n\x1a\n") or
                        (ext == ".json" and rr.content[:1] in (b"{", b"[")))
            ctype = rr.headers.get("content-type", "?")
            head = repr(rr.content[:16])
            print(f"  {title[:46]:<48} HTTP {rr.status_code} {len(rr.content):>10,} B  "
                  f"{ctype[:26]:<28}{head[:18]}")
            if rr.status_code == 200 and ok_magic:
                dest = os.path.join(OUT, f"{short}_{os.path.basename(href)}")
                with open(dest, "wb") as fh:
                    fh.write(rr.content)
                got.append(dest)
                print(f"       SAVED {os.path.basename(dest)}")
            elif rr.status_code == 200:
                refused.append(title)
                print(f"       REFUSED: HTTP 200 but payload is not {ext} data "
                      f"- NOT written to disk")
            else:
                failed.append((title, f"HTTP {rr.status_code}"))
                body = (rr.text or "")[:120].replace("\n", " ")
                print(f"       body: {body}")

    stage(4, "RESULT")
    print(f"  saved     : {len(got)}")
    print(f"  refused   : {len(refused)}   (HTTP 200 login page - the S2 contamination mode)")
    print(f"  failed    : {len(failed)}")
    for t, why in failed[:8]:
        print(f"     - {t[:50]:<52}{why}")
    if not got:
        print("\n  CTX-V scoring remains BLOCKED. No reference asset could be retrieved.")
    else:
        print("\n  reference assets retrieved - CTX-V scoring may proceed.")


if __name__ == "__main__":
    main()
