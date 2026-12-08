import json, time, urllib.request, urllib.parse, sys

H = "https://dk-api.mastdatabase.co.uk"
OPS = {"4": 0, "6": 1, "7": 2}  # Hi3G (3), TDC (TDC Net/YouSee), Telia-Telenor
TECH = {"6": "L", "7": "N"}  # LTE, NR (5G)


def get(url):
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "ops-visual-demo/1.0"})
            return json.load(urllib.request.urlopen(req, timeout=60))
        except Exception as e:
            print("retry", i, e, file=sys.stderr)
            time.sleep(3 * (i + 1))
    raise SystemExit("mast API failed")


sites = {}
off = 0
total = 0
while True:
    q = {"filter[service_type]": "1", "page[limit]": "5000", "page[offset]": str(off)}
    d = get(H + "/sites?" + urllib.parse.urlencode(q))
    inc = {(i["type"], i["id"]): i["attributes"] for i in d.get("included", [])}
    rows = d["data"]
    for r in rows:
        rel = r["relationships"]
        op = (rel["Operator"]["data"] or {}).get("id")
        te = (rel["Technology"]["data"] or {}).get("id")
        if op not in OPS or te not in TECH:
            continue
        fb = rel["FrequencyBand"]["data"]
        band = inc.get(("frequency-bands", fb["id"]), {}).get("frequencyBand") if fb else None
        a = r["attributes"]
        k = (round(a["lat"], 4), round(a["lon"], 4), OPS[op])
        s = sites.setdefault(k, {"L": set(), "N": set(), "has": set(), "id": a["stationName"], "ad": ((a.get("streetName") or "") + " " + (a.get("houseNumber") or "")).strip() + ", " + ((a.get("postNumber") or "") + " " + (a.get("town") or "")).strip(), "yr": (a.get("startDate") or "")[:4]})
        s["has"].add(TECH[te])
        if band:
            s[TECH[te]].add(band)
        else:
            s[TECH[te]]
    total += len(rows)
    print("fetched", total, file=sys.stderr)
    if len(rows) < 5000:
        break
    off += 5000

out = [[lat, lon, op, int('L' in s['has']), int('N' in s['has']), sorted(s['L']), sorted(s['N']), s['ad'], s['id'], s['yr']] for (lat, lon, op), s in sites.items()]
if len(out) < 3000:
    raise SystemExit("too few towers, not writing")
open("towers.js", "w", encoding="utf-8").write("window.TOWERS=" + json.dumps(out, separators=(",", ":"), ensure_ascii=False) + ";")
print("towers", len(out))
