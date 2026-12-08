import json, sys, time, urllib.request, urllib.parse

# Netto/Lidl shops in Denmark from OpenStreetMap (Overpass). Writes stores.js as window.STORES
Q = ('[out:json][timeout:90];area["ISO3166-1"="DK"]->.a;'
     '(nwr["shop"="supermarket"]["brand"~"^(Netto|Lidl|Føtex|Bilka|Rema 1000|Meny|SuperBrugsen|Kvickly|Coop 365discount|Aldi)$"](area.a););out center tags;')
URLS = ["https://overpass-api.de/api/interpreter",
        "https://overpass.private.coffee/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter"]


def fetch():
    body = urllib.parse.urlencode({"data": Q}).encode()
    for tries in range(3):
        for u in URLS:
            try:
                rq = urllib.request.Request(u, body, {"User-Agent": "ops-visual-demo/1.0"})
                with urllib.request.urlopen(rq, timeout=120) as r:
                    d = json.loads(r.read().decode("utf-8"))
                print("ok", u, len(d["elements"]))
                return d
            except Exception as e:
                print("fail", u, str(e)[:80])
        time.sleep(20)
    return None


d = fetch()
if not d:
    sys.exit(1)
out = []
for e in d["elements"]:
    t = e.get("tags", {})
    lat = e.get("lat") or e.get("center", {}).get("lat")
    lon = e.get("lon") or e.get("center", {}).get("lon")
    if lat is None:
        continue
    out.append({"b": t["brand"], "n": t.get("name", ""), "lat": round(lat, 5), "lon": round(lon, 5),
                "oh": t.get("opening_hours", ""), "a": t.get("addr:street", "") + " " + t.get("addr:housenumber", "") + " " + t.get("addr:city", "")})
if len(out) < 1000:  # never overwrite a good file with a partial/empty result
    print('too few stores', len(out)); sys.exit(1)
with open("stores.js", "w", encoding="utf-8") as f:
    f.write("window.STORES=" + json.dumps(out, ensure_ascii=False) + ";")
print(len(out), "stores;", sum(1 for s in out if s["oh"]), "with opening_hours")
