"""
Offline check for the weather + crop exposure tracker (weather_watch.py): makes up 36 years of fake
weather where one coconut region is in a severe drought and one coffee region gets a frost forecast,
then checks the scores, alert lines and the "why it matters" box. No internet.
Run from the repo folder:  python examples/test_weather.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
import pandas as pd
import weather_watch as W

cfg = W.load()
now = pd.Timestamp("2026-12-14")
days = pd.date_range("1991-01-01", now - pd.Timedelta(days=3), freq="D")
rng = np.random.default_rng(0)


def fake(dry=False, seed=0):
    r = np.random.default_rng(seed)
    p = r.gamma(0.6, 8, len(days))
    soil = 0.6 + 0.1 * np.sin(np.arange(len(days)) / 365 * 2 * np.pi) + r.normal(0, 0.02, len(days))
    if dry:  # last 120 days: almost no rain, soil drying
        p[-120:] *= 0.1
        soil[-120:] -= 0.3
    return pd.DataFrame({"P": p, "TMAX": 30 + r.normal(0, 2, len(days)), "TMIN": 18 + r.normal(0, 2, len(days)),
                         "SOIL": soil}, index=days)


data, fcs = {}, {}
for i, c in enumerate(cfg["crops"]):
    for j, r in enumerate(c["regions"]):
        data[r["name"]] = fake(dry=r["name"].startswith("Quezon") or r["name"].startswith("Davao"), seed=i * 10 + j)
        fcs[r["name"]] = pd.DataFrame({"P": [0.5] * 16, "TMIN": [12.0] * 16, "TMAX": [28.0] * 16},
                                      index=pd.date_range(now, periods=16))
fcs["Sul de Minas, Brazil (arabica)"].loc[:, "TMIN"] = 1.0       # frost forecast

info = {"status": "El Nino Advisory", "week": now.date(), "nino34": 2.3, "nino34_4w": 2.1,
        "oni": [("ASO 2026", 1.9), ("SON 2026", 2.1), ("OND 2026", 2.2)]}
events = [{"type": "TC", "level": "Orange", "title": "Tropical cyclone TEST-26", "lat": 13.0, "lon": 123.0,
           "date": "", "link": ""}]
drought = {"TX": {"d1": 40.0, "d2": 30.0, "d2_old": 10.0, "date": now.date()}}
idx = pd.date_range(now - pd.Timedelta(days=250), now, freq="B")
px = pd.DataFrame({t: np.linspace(100, 100, len(idx)) for t in
                   ["KC=F", "CC=F", "SB=F", "OJ=F", "ZC=F", "ZS=F", "ZW=F", "LE=F", "CT=F", "SPY", "COCO", "SBUX"]},
                  index=idx)
px["CC=F"] = np.linspace(60, 100, len(idx))                       # cocoa rally, calm weather
hist = pd.DataFrame({"run_date": ["2026-11-30", "2026-12-07"], "region": ["Quezon, Philippines"] * 2,
                     "score": [80, 75]})
sat = {"Quezon coconut belt (Philippines)": (-0.08, "2026-12-12")}

# soil model switch: a fake overnight jump 10 days ago must be detected and cut
sw = fake(seed=99); sw.iloc[-10:, sw.columns.get_loc("SOIL")] -= 0.25
assert W.soil_switch(sw) == sw.index[-10], W.soil_switch(sw)
ms = W.metrics(sw, cfg["crops"][0]["regions"][0], now, W.soil_switch(sw))
assert ms["soil_to"] == (sw.index[-11]).date() and ms["soil_pctile"] > 10, ms

# pure maths
m = W.metrics(data["Quezon, Philippines"], cfg["crops"][0]["regions"][0], now)
assert m["soil_pctile"] is not None and m["soil_pctile"] < 5, m
assert m["rain90_pct_normal"] < 30, m
s, worst = W.score(m, cfg["crops"][0]["regions"][0], cfg["crops"][0], 12)
assert worst == "dry" and s >= 90, (s, worst)
assert W.enso_phase(2.3) == "very strong El Nino" and W.enso_phase(-0.7) == "La Nina"
assert 3 < W.km((0, 0), (0, 0.05)) < 7

L, rows = W.build(cfg, data, fcs, info, events, drought, px, hist, now, sat)
md = "\n".join(L)
print(md[:3500])
must = ["Weather alert: Quezon, Philippines (Coconut) stress", "Persistent stress: Quezon, Philippines (Coconut) stressed 3 Mondays",
        "Crop alert: Coconut weather stress", "Frost watch: Sul de Minas", "Storm alert: Cyclone (Orange)",
        "Coconut check: Quezon, Philippines", "both say stress", "Rally without weather: Cocoa futures +",
        "Drought spreading: TX", "very strong El Nino", "| Coconut | **"]
for x in must:
    assert x in md, x
assert len(rows) == sum(len(c["regions"]) for c in cfg["crops"])

# why box
import why
rules = why.load_rules()
box = why.explain("weather", "# Weather + crop exposure: 2026-12-14\n\nintro\n\n" + md, rules)
print(box)
for x in ["coconut", "Frost", "Rally"]:
    assert x.lower() in box.lower(), x
print("\nOK: weather tracker offline test passed")
