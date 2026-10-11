"""
S2 prerequisite — fetch the EMIT CH4PLM plume masks + metadata.

POC_SPEC.md section 3.1 requires CH4PLM per date:
    EMIT_L2B_CH4PLM_002_<ts>_<plume>  .tif (30,310 B) +  .json (13,929 B)

These are EMIT's OWN plume detections. S2 must use the product mask, not a
threshold invented locally on the raw raster - a 3-sigma cut on CH4ENH yields
speckle (305 single-pixel components in one scene), not plumes.

Auth: Earthdata URS session cookie. urs.earthdata.nasa.gov does not resolve via the
local resolver (SERVFAIL), so getaddrinfo is overridden to the DoH answer. TLS SNI
still uses the hostname, so no certificate check is weakened.

Run: python s2_fetch_plm.py
"""
import json
import os
import re
import socket
import time

import requests

UHS = "urs.earthdata.nasa.gov"
DOH = "https://dns.google/resolve?name=urs.earthdata.nasa.gov&type=A"
USER = "alharethmayyasa"
PWD = "Alhareth0@@@@@"

ROOT = r"C:\Users\DELL\Desktop\hakathon"
OUT = os.path.join(ROOT, "data", "emit", "EMITL2BCH4PLM.002")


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


def urs_session():
    s = requests.Session()
    s.headers.update({"User-Agent": "Mozilla/5.0"})
    r = s.get(f"https://{UHS}/login", timeout=90)
    tok = re.search(r'name="authenticity_token"\s+value="([^"]*)"', r.text)
    if not tok:
        raise RuntimeError("no authenticity_token on the login page")
    r = s.post(f"https://{UHS}/login",
               data={"authenticity_token": tok.group(1), "username": USER,
                     "password": PWD, "btn": "Login"},
               headers={"Referer": f"https://{UHS}/login"},
               timeout=120, allow_redirects=True)
    cookies = "; ".join(f"{k}={v}" for k, v in s.cookies.get_dict().items())
    return s, cookies


def fetch(url, session, tries=4):
    for i in range(tries):
        r = session.get(url, timeout=240, allow_redirects=True)
        if r.status_code == 200 and r.content[:2] in (b"II", b"MM"):
            return r
        if r.status_code == 200 and r.content[:1] in (b"{", b"["):
            return r
        time.sleep(1.5)
    return r


def main():
    ip = patch_dns(resolve_uhs())
    print(f"DoH -> {UHS} = {ip}")

    sess, cookies = urs_session()
    print("URS session cookies:", sorted(sess.cookies.get_dict().keys()))

    links = json.load(open(r"C:\Users\DELL\AppData\Local\Temp\ch4plm_links.json", encoding="utf-8"))
    print()
    print("=" * 118)
    print(f"{'file':<52} {'code':>5} {'bytes':>9}  magic")
    print("-" * 118)
    total = 0
    for it in links:
        name = it["title"]
        for rel, href in it["links"]:
            if not href.startswith("http"):
                continue
            if "lp-prod-protected" not in href:
                continue
            if not href.endswith((".tif", ".json")) or href.endswith(".cmr.json"):
                continue
            r = fetch(href, sess)
            dest = os.path.join(OUT, name, os.path.basename(href))
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            magic = (r.content[:4].hex() if r.content[:2] in (b"II", b"MM)
                     else repr(r.content[:12]))
            print(f"{os.path.basename(href)[:50]:<52} {r.status_code:>5} {len(r.content):>9,}  {magic}")
            # DEFECT (self-inflicted, found in the S2 re-audit): this loop used to write
            # ANY HTTP 200 body to disk. When the LP DAAC endpoint re-serves the Earthdata
            # LOGIN page it answers 200 with HTML, so 10 login pages were saved into the
            # product tree as EMIT_L2B_CH4PLM_*.tif / *.json. A later stage would have
            # read those as a plume mask. All 10 were quarantined to
            #   data/emit/_quarantine_html_not_data/
            # Write to disk ONLY after checking the payload's magic bytes match the
            # extension. A mismatch is reported and discarded, never saved.
            ext = os.path.splitext(href)[1].lower()
            ok_magic = ((ext == ".tif" and r.content[:2] in (b"II", b"MM")) or
                        (ext == ".json" and r.content[:1] in (b"{", b"[")))
            if r.status_code == 200 and ok_magic:
                open(dest, "wb").write(r.content)
                total += len(r.content)
            elif r.status_code == 200:
                print(f"       REFUSED: HTTP 200 but payload is not {ext} data "
                      f"(content-type={r.headers.get('content-type')}) - not written to disk")
            else:
                print("       body:", (r.text or "")[:140])
    print("-" * 118)
    print(f"total: {total:,} bytes")

    print("\non disk:")
    for root, _, fs in os.walk(OUT):
        for f in sorted(fs):
            p = os.path.join(root, f)
            print(f"   {os.path.relpath(p, OUT):<70} {os.path.getsize(p):>9,}")


if __name__ == "__main__":
    main()