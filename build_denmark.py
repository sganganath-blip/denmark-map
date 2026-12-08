"""Denmark demo: fetch live public data (DMI, Energinet) and write denmark\\data.js for index.html.
Stores are DEMO points (real cities, fictional stores) - the page says so."""
import datetime as dt, json, os, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DMI = "https://opendataapi.dmi.dk/v2"
ENI = "https://api.energidataservice.dk"
UA = {"User-Agent": "ops-visual-demo"}


def get(url):
    import time
    for n in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code != 429 or n == 3:
                raise
            time.sleep(min(90, int(e.headers.get("Retry-After") or 15) + 2))


def iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def main():
    now = dt.datetime.now(dt.timezone.utc)
    out = {"built": iso(now), "errors": []}

    try:  # latest wind per station, last 30 min
        j = get(f"{DMI}/metObs/collections/observation/items?parameterId=wind_speed&limit=1000&datetime={iso(now - dt.timedelta(minutes=30))}/..")
        latest = {}
        for f in j["features"]:
            p = f["properties"]
            if p["stationId"] not in latest or p["observed"] > latest[p["stationId"]]["t"]:
                latest[p["stationId"]] = {"id": p["stationId"], "lon": f["geometry"]["coordinates"][0],
                                          "lat": f["geometry"]["coordinates"][1], "v": p["value"], "t": p["observed"]}
        out["wind"] = list(latest.values())
    except Exception as e:
        out["wind"] = []; out["errors"].append("DMI wind: %s" % e)

    try:  # latest 1-hour rain per station, last 2 h (DMI reports hourly)
        j = get(f"{DMI}/metObs/collections/observation/items?parameterId=precip_past1h&limit=1000&datetime={iso(now - dt.timedelta(minutes=120))}/..")
        latest = {}
        for f in j["features"]:
            p = f["properties"]
            if p["stationId"] not in latest or p["observed"] > latest[p["stationId"]]["t"]:
                latest[p["stationId"]] = {"id": p["stationId"], "lon": f["geometry"]["coordinates"][0],
                                          "lat": f["geometry"]["coordinates"][1], "v": p["value"], "t": p["observed"]}
        out["rain"] = list(latest.values())
    except Exception as e:
        out["rain"] = []; out["errors"].append("DMI rain: %s" % e)

    try:  # lightning, last 3 h
        j = get(f"{DMI}/lightningdata/collections/observation/items?limit=2000&sortorder=observed,DESC&datetime={iso(now - dt.timedelta(hours=3))}/..")
        out["lightning"] = [{"lon": f["geometry"]["coordinates"][0], "lat": f["geometry"]["coordinates"][1],
                             "t": f["properties"]["observed"]} for f in j["features"]]
    except Exception as e:
        out["lightning"] = []; out["errors"].append("DMI lightning: %s" % e)

    try:  # national grid, newest minute
        j = get(f"{ENI}/dataset/PowerSystemRightNow?limit=1&sort=Minutes1UTC%20desc")
        out["grid"] = j["records"][0]
    except Exception as e:
        out["grid"] = None; out["errors"].append("Energinet grid: %s" % e)

    try:  # price now for DK1 / DK2
        q = urllib.parse.urlencode({
            "start": (now - dt.timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M"),
            "end": (now + dt.timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M"),
            "filter": json.dumps({"PriceArea": ["DK1", "DK2"]}), "sort": "TimeUTC asc", "limit": 20})
        recs = get(f"{ENI}/dataset/DayAheadPrices?{q}")["records"]
        price = {}
        for r in recs:
            if r["TimeUTC"] <= now.strftime("%Y-%m-%dT%H:%M:%S"):
                price[r["PriceArea"]] = r
        out["price"] = price
    except Exception as e:
        out["price"] = {}; out["errors"].append("Energinet price: %s" % e)

    try:  # price curve DK1/DK2: 6 h back to end of tomorrow
        import time; time.sleep(8)
        q = urllib.parse.urlencode({
            "start": (now - dt.timedelta(hours=6)).strftime("%Y-%m-%dT%H:%M"),
            "end": (now + dt.timedelta(hours=44)).strftime("%Y-%m-%dT%H:%M"),
            "filter": json.dumps({"PriceArea": ["DK1", "DK2"]}), "sort": "TimeUTC asc", "limit": 400})
        out["curve"] = [{"t": r["TimeUTC"], "a": r["PriceArea"], "dkk": r["DayAheadPriceDKK"]}
                        for r in get(f"{ENI}/dataset/DayAheadPrices?{q}")["records"]]
    except Exception as e:
        out["curve"] = []; out["errors"].append("Energinet curve: %s" % e)

    try:  # grid history, last 3 h, one-minute steps
        time.sleep(8)
        recs = get(f"{ENI}/dataset/PowerSystemRightNow?limit=180&sort=Minutes1UTC%20desc")["records"]
        out["hist"] = [{"t": r["Minutes1UTC"], "off": r["OffshoreWindPower"], "on": r["OnshoreWindPower"],
                        "sun": r["SolarPower"], "ex": r["Exchange_Sum"], "co2": r["CO2Emission"],
                        "prod": r["OffshoreWindPower"] + r["OnshoreWindPower"] + r["SolarPower"] + r["ProductionGe100MW"] + r["ProductionLt100MW"]} for r in reversed(recs)]
    except Exception as e:
        out["hist"] = []; out["errors"].append("Energinet history: %s" % e)

    tmp = os.path.join(HERE, "data.js.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("window.DK=" + json.dumps(out, ensure_ascii=False) + ";")
    os.replace(tmp, os.path.join(HERE, "data.js"))
    print(out["built"], "wind", len(out["wind"]), "lightning", len(out["lightning"]), "errors", out["errors"])


if __name__ == "__main__":
    main()

