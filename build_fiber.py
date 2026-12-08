"""Aggregates the open Tjekditnet.dk address-level broadband CSV (CC0, Digitaliseringsstyrelsen)
into ~1 km cells -> fiber.js. Fiber = address has a download_fiber speed."""
import csv, json, math, os, re, sys, time, urllib.request, ssl

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "fiber_raw", "fiber.csv")
OUT = os.path.join(HERE, "fiber.js")
OUT_FINE = os.path.join(HERE, "fiber250.js")
PAGE = "https://tjekditnet.dk/dataudtræk"
LAT_STEP, LON_STEP = 0.01, 0.0175
FLAT, FLON = 0.0025, 0.004375  # ~250 m

def utm32_to_latlon(E, N):
    a, f = 6378137.0, 1 / 298.257222101
    k0, E0 = 0.9996, 500000.0
    e2 = f * (2 - f); ep2 = e2 / (1 - e2)
    x = E - E0; M = N / k0
    mu = M / (a * (1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256))
    e1 = (1 - math.sqrt(1 - e2)) / (1 + math.sqrt(1 - e2))
    p = (mu + (3 * e1 / 2 - 27 * e1 ** 3 / 32) * math.sin(2 * mu) + (21 * e1 ** 2 / 16 - 55 * e1 ** 4 / 32) * math.sin(4 * mu)
         + 151 * e1 ** 3 / 96 * math.sin(6 * mu) + 1097 * e1 ** 4 / 512 * math.sin(8 * mu))
    s, c, t = math.sin(p), math.cos(p), math.tan(p)
    N1 = a / math.sqrt(1 - e2 * s * s); T1 = t * t; C1 = ep2 * c * c
    R1 = a * (1 - e2) / (1 - e2 * s * s) ** 1.5; D = x / (N1 * k0)
    lat = p - (N1 * t / R1) * (D * D / 2 - (5 + 3 * T1 + 10 * C1 - 4 * C1 * C1 - 9 * ep2) * D ** 4 / 24
                               + (61 + 90 * T1 + 298 * C1 + 45 * T1 * T1 - 252 * ep2 - 3 * C1 * C1) * D ** 6 / 720)
    lon = 9.0 + math.degrees((D - (1 + 2 * T1 + C1) * D ** 3 / 6
                              + (5 - 2 * C1 + 28 * T1 - 3 * C1 * C1 + 8 * ep2 + 24 * T1 * T1) * D ** 5 / 120) / c)
    return math.degrees(lat), lon

def num(s):
    return float(s.replace(",", ".")) if s else None

def download():
    html = urllib.request.urlopen(urllib.request.Request(PAGE.encode("idna").decode() if False else urllib.parse.quote(PAGE, safe=":/"),
                                  headers={"User-Agent": "Mozilla/5.0"}), context=ssl.create_default_context()).read().decode("utf-8", "replace")
    m = re.findall(r'href="([^"]*Tekniske_hastigheder_inkl_mobil[^"]*\.csv)"', html)
    if not m:
        sys.exit("CSV link not found on page")
    url = m[0] if m[0].startswith("http") else "https://tjekditnet.dk" + m[0]
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    urllib.request.urlretrieve(url, RAW)
    return url

def build():
    cells = {}; fine = {}
    n = bad = 0
    with open(RAW, encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            e, no = num(r["etrs89koordinat_oest"]), num(r["etrs89koordinat_nord"])
            if e is None or no is None:
                bad += 1; continue
            la, lo = utm32_to_latlon(e, no)
            if not (54.4 < la < 57.9 and 7.8 < lo < 15.3):
                bad += 1; continue
            k = (int(la // LAT_STEP), int(lo // LON_STEP))
            c = cells.setdefault(k, [0, 0, 0])
            c[0] += 1
            kf = (int(la // FLAT), int(lo // FLON)); cf = fine.setdefault(kf, [0, 0, 0]); cf[0] += 1
            if r["download_fiber"]:
                c[1] += 1; cf[1] += 1
            if r["download_kabel_tv"]:
                c[2] += 1; cf[2] += 1
            n += 1
    rows = [[k[0], k[1], v[0], v[1], v[2]] for k, v in sorted(cells.items())]
    if n < 1_500_000 or len(rows) < 10000:
        sys.exit(f"too few rows ({n} addresses, {len(rows)} cells), not writing")
    meta = {"lat": LAT_STEP, "lon": LON_STEP, "addr": n, "fiber": sum(r[3] for r in rows), "cable": sum(r[4] for r in rows), "src": "Digitaliseringsstyrelsen, Tjekditnet.dk (CC0)",
            "built": time.strftime("%Y-%m-%d", time.gmtime())}
    with open(OUT, "w", encoding="utf-8") as fo:
        fo.write("window.FIBER=" + json.dumps({"m": meta, "c": rows}, separators=(",", ":"), ensure_ascii=False) + ";")
    frows = [[k[0], k[1], v[0], v[1], v[2]] for k, v in sorted(fine.items())]
    fmeta = dict(meta, lat=FLAT, lon=FLON)
    with open(OUT_FINE, "w", encoding="utf-8") as fo:
        fo.write("window.FIBER250=" + json.dumps({"m": fmeta, "c": frows}, separators=(",", ":"), ensure_ascii=False) + ";")
    print(len(frows), "fine cells")
    print(meta, len(rows), "cells; skipped", bad)

if __name__ == "__main__":
    if "--download" in sys.argv:
        print("downloaded", download())
    build()
