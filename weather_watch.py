"""
weather_watch.py: weather + crop exposure for the companies that depend on crops (weekly, free, keyless).

What it does, in plain English:
  1. For every growing region in weather.yaml (coconut belts for COCO, Brazil coffee for SBUX/BROS,
     West African cocoa for HSY/MDLZ, Midwest corn for TSN...) it downloads daily rain, max/min
     temperature and root-zone soil moisture since 1991 from NASA POWER (free, no key).
  2. It ranks the last 30 days of soil moisture and the last 90 days of rain against the same
     weeks of every year since 1991. "6th percentile" means drier than 94% of years.
  3. It counts heat days and frost nights vs normal, and pulls the next 16 days' forecast
     (Open-Meteo, free) to warn about frost or a dry/wet spell coming.
  4. Big-picture drivers: the El Nino / La Nina state (NOAA), cyclones/floods/droughts near the
     farms (GDACS), and the US Drought Monitor for US regions.
  5. "Priced in?": compares crop stress with the futures price and the exposed stocks' moves.
  6. For coconuts it also reads the satellite tracker's greenness numbers (data/satship/).
  7. Writes data/weather/LATEST.md (why.py adds a "why it matters" box) + history.csv.

Stress score (0-100) per region = the worst of: dryness, heat, frost, (for cocoa) too wet,
halved outside the crop's critical months. It is a ranking tool, not a yield forecast.
"""
import datetime as dt
import math
import os
import re
import sys
import time
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd
import requests
import yaml

OUT = "data/weather"
POWER = "https://power.larc.nasa.gov/api/temporal/daily/point"
METEO = "https://api.open-meteo.com/v1/forecast"
ONI = "https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt"
WEEKLY = "https://www.cpc.ncep.noaa.gov/data/indices/wksst9120.for"
ENSODISC = "https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso_advisory/ensodisc.shtml"
GDACS = "https://www.gdacs.org/xml/rss.xml"
USDM = ("https://usdmdataservices.unl.edu/api/StateStatistics/GetDroughtSeverityStatisticsByAreaPercent"
        "?aoi={st}&startdate={a}&enddate={b}&statisticsType=1")
UA = {"User-Agent": "altdata-watchers student research (GitHub Actions)"}
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def today():
    return pd.Timestamp(dt.date.today())


def load(path="weather.yaml"):
    with open(path) as f:
        return yaml.safe_load(f)


def get(url, tries=3, timeout=120, **kw):
    for attempt in range(tries):
        try:
            r = requests.get(url, headers={**UA, **kw.pop("headers", {})}, timeout=timeout, **kw)
            r.raise_for_status()
            return r
        except Exception:
            if attempt == tries - 1:
                raise
            time.sleep(6 * (attempt + 1))


# ------------------------------------------------------------------ data sources

def power_daily(lat, lon, start, end):
    """NASA POWER daily point data -> DataFrame (date index) with P, TMAX, TMIN, SOIL. -999 = missing."""
    params = {"parameters": "PRECTOTCORR,T2M_MAX,T2M_MIN,GWETROOT", "community": "AG",
              "latitude": lat, "longitude": lon, "start": start.strftime("%Y%m%d"),
              "end": end.strftime("%Y%m%d"), "format": "JSON", "time-standard": "UTC"}
    j = get(POWER, params=params, timeout=180).json()
    p = j["properties"]["parameter"]
    df = pd.DataFrame({"P": p["PRECTOTCORR"], "TMAX": p["T2M_MAX"], "TMIN": p["T2M_MIN"], "SOIL": p["GWETROOT"]})
    df.index = pd.to_datetime(df.index, format="%Y%m%d")
    return df.astype(float).where(lambda d: d > -900)


def forecast16(points):
    """Open-Meteo 16-day forecast for many points at once -> list of DataFrames (P, TMIN, TMAX)."""
    out = []
    for i in range(0, len(points), 50):
        chunk = points[i:i + 50]
        params = {"latitude": ",".join(str(a) for a, _ in chunk), "longitude": ",".join(str(b) for _, b in chunk),
                  "daily": "precipitation_sum,temperature_2m_min,temperature_2m_max", "forecast_days": 16,
                  "timezone": "GMT"}
        j = get(METEO, params=params, timeout=60).json()
        for res in (j if isinstance(j, list) else [j]):
            d = res["daily"]
            out.append(pd.DataFrame({"P": d["precipitation_sum"], "TMIN": d["temperature_2m_min"],
                                     "TMAX": d["temperature_2m_max"]}, index=pd.to_datetime(d["time"])).astype(float))
    return out


def enso():
    """El Nino state: CPC alert status, latest weekly Nino-3.4 anomaly, last ONI values."""
    info = {}
    try:
        m = re.search(r"ENSO Alert System Status:\s*(?:</?[^>]+>\s*)*([^<\n]+)", get(ENSODISC, timeout=60).text)
        info["status"] = m.group(1).strip() if m else None
    except Exception as e:
        info["status_err"] = str(e)[:120]
    try:
        info.update(parse_weekly(get(WEEKLY, timeout=60).text))
    except Exception as e:
        info["weekly_err"] = str(e)[:120]
    try:
        rows = [l.split() for l in get(ONI, timeout=60).text.splitlines()[1:] if l.strip()]
        info["oni"] = [(f"{r[0]} {r[1]}", float(r[3])) for r in rows[-3:]]
    except Exception as e:
        info["oni_err"] = str(e)[:120]
    return info


def parse_weekly(text):
    """CPC weekly SST file: date, then 4 regions x (SST, anomaly). Nino-3.4 anomaly is the 6th number."""
    rows = []
    for l in text.splitlines():
        m = re.match(r"\s*(\d{2}[A-Z]{3}\d{4})(.*)", l)
        if m:
            nums = re.findall(r"-?\d+\.\d", m.group(2))
            if len(nums) >= 8:
                rows.append((dt.datetime.strptime(m.group(1), "%d%b%Y").date(), float(nums[5])))
    if not rows:
        return {}
    return {"week": rows[-1][0], "nino34": rows[-1][1], "nino34_4w": rows[max(0, len(rows) - 5)][1]}


def enso_phase(x):
    if x is None:
        return "unknown"
    if x >= 2.0:
        return "very strong El Nino"
    if x >= 1.5:
        return "strong El Nino"
    if x >= 0.5:
        return "El Nino"
    if x <= -1.5:
        return "strong La Nina"
    if x <= -0.5:
        return "La Nina"
    return "neutral"


def gdacs_events():
    """Active GDACS alerts (cyclones TC, floods FL, droughts DR) with their map point."""
    ns = {"geo": "http://www.w3.org/2003/01/geo/wgs84_pos#", "gdacs": "http://www.gdacs.org"}
    root = ET.fromstring(get(GDACS, timeout=60).content)
    ev = []
    for it in root.iter("item"):
        typ = (it.findtext("gdacs:eventtype", default="", namespaces=ns) or "").strip()
        if typ not in {"TC", "FL", "DR"}:
            continue
        lat = it.findtext("geo:Point/geo:lat", namespaces=ns) or it.findtext("geo:lat", namespaces=ns)
        lon = it.findtext("geo:Point/geo:long", namespaces=ns) or it.findtext("geo:long", namespaces=ns)
        if not lat or not lon:
            continue
        ev.append({"type": typ, "level": (it.findtext("gdacs:alertlevel", default="", namespaces=ns) or "").strip(),
                   "title": (it.findtext("title") or "").strip(), "lat": float(lat), "lon": float(lon),
                   "date": (it.findtext("pubDate") or "")[:16], "link": (it.findtext("link") or "").strip()})
    return ev


def km(a, b):
    (la1, lo1), (la2, lo2) = a, b
    p1, p2, dl = math.radians(la1), math.radians(la2), math.radians(lo2 - lo1)
    c = math.sin(p1) * math.sin(p2) + math.cos(p1) * math.cos(p2) * math.cos(dl)
    return 6371 * math.acos(max(-1, min(1, c)))


def usdm(state, end):
    """US Drought Monitor: % of a state in D1+ (moderate or worse) and D2+ (severe), now and ~4 weeks ago."""
    a = (end - pd.Timedelta(days=45)).strftime("%m/%d/%Y")
    b = end.strftime("%m/%d/%Y")
    r = get(USDM.format(st=state, a=a, b=b), timeout=60, headers={"Accept": "application/json"})
    try:
        rows = r.json()
    except ValueError:
        from io import StringIO
        rows = pd.read_csv(StringIO(r.text)).to_dict("records")
    if not rows:
        return None
    df = pd.DataFrame(rows)
    df.columns = [c.lower() for c in df.columns]
    datecol = next(c for c in ("mapdate", "validstart", "validend") if c in df.columns)
    df["_d"] = pd.to_datetime(df[datecol].astype(str).str[:10], errors="coerce", format="mixed")
    df = df.sort_values("_d")
    cur, old = df.iloc[-1], df.iloc[max(0, len(df) - 5)]
    return {"d1": float(cur["d1"]), "d2": float(cur["d2"]), "d2_old": float(old["d2"]), "date": cur["_d"].date()}


def prices(tickers):
    import yfinance as yf
    px = yf.download(sorted(set(tickers)), period="9mo", interval="1d", auto_adjust=True, progress=False,
                     threads=True)["Close"]
    if isinstance(px, pd.Series):
        px = px.to_frame(tickers[0])
    return px


def ret(px, t, days):
    if px is None or t not in px:
        return None
    s = px[t].dropna()
    if len(s) < 5:
        return None
    base = s[s.index <= s.index[-1] - pd.Timedelta(days=days)]
    return (s.iloc[-1] / base.iloc[-1] - 1) * 100 if len(base) else None


# ------------------------------------------------------------------ the maths (pure functions, tested offline)

def pctile(x, base):
    base = [b for b in base if b is not None and not np.isnan(b)]
    if x is None or np.isnan(x) or len(base) < 8:
        return None
    base = np.array(base)
    return float(100 * ((base < x).sum() + 0.5 * (base == x).sum()) / len(base))


def window_stat(s, end, days, how, k):
    """`how` of series s over the `days` up to `end` shifted back k years (k=0 = now). None if gappy."""
    e = end - pd.DateOffset(years=k)
    w = s[(s.index > e - pd.Timedelta(days=days)) & (s.index <= e)].dropna()
    if len(w) < 0.8 * days:
        return None
    return float(how(w))


def soil_switch(df, look=75, jump=0.08):
    """NASA POWER fills the newest ~2 weeks of soil moisture from a different model (GEOS-IT instead of
    MERRA-2), which shows up as an overnight jump (e.g. 0.92 -> 0.73 on 2 Dec 2026 in Quezon). Returns the
    date of that jump (or None) so we only rank the consistent MERRA-2 part."""
    s = df["SOIL"].dropna().iloc[-look:]
    d = s.diff().abs()
    big = d[d > jump]
    return big.index[-1] if len(big) else None


def metrics(df, region, now=None, soil_cut=None):
    """All the numbers for one region from its daily history. soil_cut = first day of the newer soil model."""
    now = now or today()
    m = {}
    last_p = df["P"].dropna().index.max()
    last_soil = df["SOIL"].dropna().index.max()
    if soil_cut is not None and pd.notna(last_soil) and last_soil >= soil_cut:
        last_soil = soil_cut - pd.Timedelta(days=1)
    m["data_to"] = last_p.date()
    years = range(1, last_p.year - 1990)
    # rain, last 90 days
    r90 = window_stat(df.P, last_p, 90, np.sum, 0)
    b90 = [window_stat(df.P, last_p, 90, np.sum, k) for k in years]
    nb = [b for b in b90 if b is not None]
    m["rain90"] = r90
    m["rain90_pct_normal"] = r90 / np.mean(nb) * 100 if r90 is not None and nb and np.mean(nb) > 0 else None
    m["rain_pctile"] = pctile(r90, b90) if r90 is not None else None
    # root-zone soil moisture, last 30 days
    if pd.notna(last_soil) and (last_p - last_soil).days < 75:
        s30 = window_stat(df.SOIL, last_soil, 30, np.mean, 0)
        m["soil_pctile"] = pctile(s30, [window_stat(df.SOIL, last_soil, 30, np.mean, k) for k in years]) if s30 else None
        m["soil_to"] = last_soil.date()
    else:
        m["soil_pctile"], m["soil_to"] = None, None
    # temperature, last 30 days
    tmean = (df.TMAX + df.TMIN) / 2
    t30 = window_stat(tmean, last_p, 30, np.mean, 0)
    bt = [b for b in (window_stat(tmean, last_p, 30, np.mean, k) for k in years) if b is not None]
    m["temp_anom"] = t30 - np.mean(bt) if t30 is not None and bt else None
    for key, col, thr, op in (("heat", "TMAX", region.get("heat_c"), np.greater_equal),
                              ("frost", "TMIN", region.get("frost_c"), np.less_equal)):
        if thr is None:
            m[f"{key}_days"] = m[f"{key}_normal"] = None
            continue
        cnt = lambda w: op(w, thr).sum()
        m[f"{key}_days"] = window_stat(df[col], last_p, 30, cnt, 0)
        b = [x for x in (window_stat(df[col], last_p, 30, cnt, k) for k in years) if x is not None]
        m[f"{key}_normal"] = float(np.mean(b)) if b else None
    # normal rain for the next 16 days (for the forecast comparison)
    nxt = [window_stat(df.P, now + pd.Timedelta(days=16), 16, np.sum, k) for k in years]
    nxt = [x for x in nxt if x is not None]
    m["normal16"] = float(np.mean(nxt)) if nxt else None
    return m


def add_forecast(m, fc, region):
    if fc is None or fc.empty:
        m["fc_rain_pct"] = m["fc_min"] = m["fc_frost"] = None
        return m
    p = fc.P.sum()
    m["fc_rain_pct"] = p / m["normal16"] * 100 if m.get("normal16") else None
    m["fc_min"] = float(fc.TMIN.min())
    fr = region.get("frost_c")
    m["fc_frost"] = bool(fr is not None and m["fc_min"] <= fr)
    m["fc_frost_day"] = fc.TMIN.idxmin().date() if m["fc_frost"] else None
    return m


def score(m, region, crop, month, off=0.5):
    """0-100 stress score and the reason (the worst factor)."""
    parts = {}
    dry_inputs = [x for x in (m.get("soil_pctile"), m.get("rain_pctile")) if x is not None]
    if dry_inputs:
        dp = float(np.mean(dry_inputs))
        parts["dry"] = float(np.clip((40 - dp) * 2.5, 0, 100))
        if crop.get("wet_risk") and m.get("rain_pctile") is not None:
            parts["wet"] = float(np.clip((m["rain_pctile"] - 85) * 6.7, 0, 100))
    if m.get("heat_days") is not None and m.get("heat_normal") is not None:
        parts["heat"] = float(np.clip((m["heat_days"] - m["heat_normal"]) * 8, 0, 100))
    if m.get("frost_days") is not None:
        f = float(np.clip((m["frost_days"] - (m.get("frost_normal") or 0)) * 25, 0, 100))
        if m.get("fc_frost"):
            f = max(f, 80.0)
        parts["frost"] = f
    if not parts:
        return None, "no data"
    worst = max(parts, key=parts.get)
    in_season = month in region.get("critical", range(1, 13))
    s = round(parts[worst] * (1 if in_season else off))
    return s, (worst if parts[worst] > 0 else "none")


def reason_text(m, worst):
    if worst == "none":
        return "normal"
    if worst == "dry":
        bits = []
        if m.get("soil_pctile") is not None:
            bits.append(f"soil moisture {m['soil_pctile']:.0f}th percentile")
        if m.get("rain90_pct_normal") is not None:
            bits.append(f"90-day rain {m['rain90_pct_normal']:.0f}% of normal")
        return "dry: " + ", ".join(bits) if bits else "dry"
    if worst == "wet":
        return f"wet: 90-day rain {m.get('rain90_pct_normal') or 0:.0f}% of normal (disease risk)"
    if worst == "heat":
        return f"heat: {m['heat_days']:.0f} hot days in 30 vs {m['heat_normal']:.1f} normal"
    if worst == "frost":
        if m.get("fc_frost"):
            return f"frost: forecast low {m['fc_min']:.1f}C"
        return f"frost: {m['frost_days']:.0f} frost nights in 30 vs {m['frost_normal']:.1f} normal"
    return worst


def streak(hist, name, today_score, thr):
    """How many runs in a row (including today) this region has been at/above thr."""
    n = 1 if today_score is not None and today_score >= thr else 0
    if not n or hist is None or hist.empty:
        return n
    h = hist[hist.region == name].sort_values("run_date", ascending=False)
    for s in h.score:
        if pd.notna(s) and s >= thr:
            n += 1
        else:
            break
    return n


def satship_crops(path="data/satship/history.csv"):
    if not os.path.exists(path):
        return {}
    h = pd.read_csv(path)
    h = h[h.kind == "crop"]
    if h.empty:
        return {}
    h = h[h.run_date == h.run_date.max()]
    return {r["name"]: (r["yoy_pct"], r["end"]) for _, r in h.iterrows()}   # yoy_pct = NDVI change for crops


# ------------------------------------------------------------------ report

def f0(x, suf=""):
    return "n/a" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.0f}{suf}"


def fpct(x):
    return "n/a" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:+.0f}%"


def common_switch(data):
    """The soil-model switch date shared by most regions (it is the same date everywhere)."""
    dates = [soil_switch(df) for df in data.values() if df is not None and not df.empty]
    dates = [d for d in dates if d is not None]
    return pd.Series(dates).mode().iloc[0] if dates else None


def build(cfg, data, fcs, info, events, drought, px, hist, now=None, sat=None):
    """data: {region name: daily DataFrame}; fcs: {region name: forecast DataFrame}. Returns (markdown lines, history rows)."""
    now = now or today()
    A = cfg["alerts"]
    off = cfg.get("off_season_factor", 0.5)
    sat = sat or {}
    L, rows, region_lines, crop_rows, stock_rows, cross = [], [], [], [], [], []
    region_table = ["| Crop | Region | Critical now? | Soil moisture pctile | 90-day rain vs normal | Temp vs normal (30d) | "
                    "Heat / frost days (normal) | Next 16 days: rain vs normal, low | Score | Main reason |",
                    "|---|---|---|---|---|---|---|---|---|---|"]
    crop_summ = []
    cut = common_switch(data)
    for crop in cfg["crops"]:
        scores, worst_region = [], (None, -1, "")
        for r in crop["regions"]:
            df = data.get(r["name"])
            if df is None or df.dropna(how="all").empty:
                region_table.append(f"| {crop['name']} | {r['name']} | | | | | | | n/a | data failed |")
                continue
            m = add_forecast(metrics(df, r, now, cut), fcs.get(r["name"]), r)
            s, worst = score(m, r, crop, now.month, off)
            why = reason_text(m, worst)
            scores.append((s or 0, r.get("weight", 1)))
            if s is not None and s > worst_region[1]:
                worst_region = (r["name"], s, why)
            crit = "yes" if now.month in r.get("critical", range(1, 13)) else "no (counts half)"
            hd = "" if m.get("heat_days") is None else f"heat {m['heat_days']:.0f} ({m['heat_normal']:.1f})"
            fd = "" if m.get("frost_days") is None else f"frost {m['frost_days']:.0f} ({m['frost_normal']:.1f})"
            fc = "n/a" if m.get("fc_min") is None else f"{f0(m.get('fc_rain_pct'), '%')}, {m['fc_min']:.1f}C"
            ta = "n/a" if m.get("temp_anom") is None else f"{m['temp_anom']:+.1f}C"
            region_table.append(f"| {crop['name']} | {r['name']} | {crit} | {f0(m.get('soil_pctile'))} | "
                                f"{f0(m.get('rain90_pct_normal'), '%')} | {ta} | {' / '.join(x for x in (hd, fd) if x) or '-'} | "
                                f"{fc} | **{f0(s)}** | {why} |")
            n = streak(hist, r["name"], s, A["region_score"])
            tick = crop.get("hurt", []) + crop.get("helped", []) + crop.get("mixed", [])
            tk = f" ({', '.join(tick)})" if tick else ""
            if s is not None and s >= A["region_score"]:
                region_lines.append(f"- Weather alert: {r['name']} ({crop['name']}) stress {s}/100, {why}{tk}")
                if n >= A["persistent_runs"]:
                    region_lines.append(f"- Persistent stress: {r['name']} ({crop['name']}) stressed {n} Mondays in a row{tk}")
            if m.get("fc_frost"):
                region_lines.append(f"- Frost watch: {r['name']} ({crop['name']}) forecast low {m['fc_min']:.1f}C around "
                                    f"{m['fc_frost_day']:%d %b}{tk}")
            if m.get("fc_rain_pct") is not None and m.get("normal16") and m["normal16"] > 10 and m["fc_rain_pct"] < 25 \
                    and now.month in r.get("critical", []):
                region_lines.append(f"- Dry spell ahead: {r['name']} ({crop['name']}) next 16 days rain "
                                    f"{m['fc_rain_pct']:.0f}% of normal{tk}")
            for e in events:
                d = km(r["at"], (e["lat"], e["lon"]))
                if d <= A["storm_km"] and e["level"] in ("Orange", "Red"):
                    kind = {"TC": "Cyclone", "FL": "Flood", "DR": "Drought"}[e["type"]]
                    region_lines.append(f"- Storm alert: {kind} ({e['level']}) {d:.0f} km from {r['name']} ({crop['name']}): "
                                        f"{e['title'][:90]}{tk}")
            if r.get("satship"):
                hit = next(((k, v) for k, v in sat.items() if r["satship"].lower() in k.lower()), None)
                if hit:
                    ndvi, when = hit[1]
                    wdry = s is not None and worst == "dry" and s >= 40
                    sdry = pd.notna(ndvi) and ndvi <= -0.05
                    verdict = ("both say stress" if wdry and sdry else "weather dry, trees still green (browning lags 1-3 months)"
                               if wdry else "trees browner but weather normal (check cloud/harvest)" if sdry else "both calm")
                    cross.append(f"- Coconut check: {r['name']} weather score {f0(s)}, satellite greenness "
                                 f"{ndvi:+.2f} NDVI vs a year ago ({when}): {verdict}")
            drt = drought.get(r.get("state")) if r.get("state") else None
            rows.append({"crop": crop["name"], "region": r["name"], "score": s, "reason": why, "data_to": m["data_to"],
                         "soil_pctile": m.get("soil_pctile"), "rain_pctile": m.get("rain_pctile"),
                         "rain90_pct_normal": m.get("rain90_pct_normal"), "temp_anom": m.get("temp_anom"),
                         "heat_days": m.get("heat_days"), "frost_days": m.get("frost_days"),
                         "fc_rain_pct": m.get("fc_rain_pct"), "fc_min": m.get("fc_min"),
                         "usdm_d2": drt["d2"] if drt else None})
        if scores:
            w = sum(x[1] for x in scores)
            cs = round(sum(x[0] * x[1] for x in scores) / w)
        else:
            cs = None
        fut = crop.get("futures", [])
        f1 = ret(px, fut[0], 30) if fut else None
        f3 = ret(px, fut[0], 91) if fut else None
        crop_summ.append((crop, cs, worst_region, f1, f3))
    crop_summ.sort(key=lambda x: -(x[1] or 0))

    # ---- big picture
    phase = enso_phase(info.get("nino34"))
    L.append("## Big picture: El Nino / La Nina\n")
    if info.get("nino34") is not None:
        L.append(f"- ENSO: {info.get('status') or 'status n/a'}; weekly Nino-3.4 {info['nino34']:+.1f}C "
                 f"(4 weeks ago {info.get('nino34_4w', float('nan')):+.1f}C, week of {info['week']:%d %b %Y}) = {phase}")
    else:
        L.append(f"- ENSO: {info.get('status') or 'n/a'} (weekly index unavailable this run)")
    if info.get("oni"):
        L.append("- Last 3-month averages (ONI): " + ", ".join(f"{a} {b:+.1f}" for a, b in info["oni"]))
    if "El Nino" in phase:
        L.append("\nWhat El Nino usually does to each crop (the tilt, not a forecast):\n")
        L += [f"- **{c['name']}**: {c['el_nino']}" for c in cfg["crops"] if c.get("el_nino") and c["el_nino"] != "Weak link"]
    L.append("")

    # ---- crops ranked
    L.append("## Crops ranked by weather stress\n")
    L.append("Score 0-100 = weighted average of the crop's growing regions (100 = extreme stress in season). "
             "Futures moves show whether the market has noticed.\n")
    L.append("| Crop | Stress score | Worst region (score, why) | Futures | 1-month | 3-month | Costs rise for | Helped | Weather-to-results lag |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    flags = []
    for crop, cs, (wn, ws, wy), f1, f3 in crop_summ:
        fut = ", ".join(crop.get("futures", [])) or "none traded"
        hurt = ", ".join(crop.get("hurt", [])) or ("mixed: " + ", ".join(crop["mixed"]) if crop.get("mixed") else "-")
        L.append(f"| {crop['name']} | **{f0(cs)}** | {wn or 'n/a'} ({f0(ws)}, {wy}) | {fut} | {fpct(f1)} | {fpct(f3)} | "
                 f"{hurt} | {', '.join(crop.get('helped', [])) or '-'} | {crop.get('lag', '')} |")
        tick = crop.get("hurt", []) + crop.get("helped", []) + crop.get("mixed", [])
        tk = f" ({', '.join(tick)})" if tick else ""
        if cs is not None and cs >= A["crop_score"]:
            flags.append(f"- Crop alert: {crop['name']} weather stress {cs}/100, worst {wn} ({wy}){tk}")
            if crop.get("futures") and f3 is not None and f3 < A["not_priced_futures_pct"]:
                flags.append(f"- Not priced yet? {crop['name']} stress {cs}/100 but {crop['futures'][0]} futures "
                             f"{f3:+.0f}% over 3 months{tk}")
        if cs is not None and cs <= A["calm_score"] and f3 is not None and f3 >= A["rally_futures_pct"]:
            flags.append(f"- Rally without weather: {crop['name']} futures {f3:+.0f}% over 3 months but weather stress only "
                         f"{cs}/100{tk}")
        if cs is not None and cs <= A["calm_score"] and f3 is not None and f3 <= -A["rally_futures_pct"]:
            flags.append(f"- Easing costs: {crop['name']} futures {f3:+.0f}% over 3 months and weather calm ({cs}/100){tk}")
        for t in crop.get("hurt", []) + crop.get("helped", []) + crop.get("mixed", []):
            side = "costs rise when short" if t in crop.get("hurt", []) else "helped when short" if t in crop.get("helped", []) else "mixed"
            stock_rows.append((t, crop["name"], side, cs, ret(px, t, 91), ret(px, "SPY", 91)))
    L.append("")
    L += flags or ["No crop is under broad weather stress this week."]
    L.append("")

    # ---- region alerts
    L.append("## This week's weather alerts\n")
    L += region_lines or ["No growing region crossed an alert line this week."]
    if cross:
        L.append("\n### Coconut: weather vs satellite (with the satellite + shipping tracker)\n")
        L += cross
    L.append("")

    # ---- regions
    L.append("## Every growing region\n")
    L.append("Soil moisture percentile: where the last 30 days rank among the same weeks of every year since 1991 "
             "(under 20 = drought-like, under 10 = severe). Rain = last 90 days as % of the 1991-now average."
             + (f" Soil moisture is ranked up to {cut - pd.Timedelta(days=1):%d %b} because NASA fills the newest days "
                "from a different model that is not comparable with history; rain and temperature run to the latest day."
                if cut is not None else "") + "\n")
    L += region_table
    L.append("")

    # ---- US drought monitor
    if drought:
        L.append("## US Drought Monitor (official, weekly)\n")
        L.append("| State | % in moderate drought or worse (D1+) | % in severe or worse (D2+) | D2+ ~4 weeks ago | Map date |")
        L.append("|---|---|---|---|---|")
        for st, d in sorted(drought.items()):
            if d:
                L.append(f"| {st} | {d['d1']:.0f}% | {d['d2']:.0f}% | {d['d2_old']:.0f}% | {d['date']} |")
                if d["d2"] - d["d2_old"] >= 15:
                    L.append(f"\n- Drought spreading: {st} severe drought area {d['d2_old']:.0f}% -> {d['d2']:.0f}% in ~4 weeks\n")
        L.append("")

    # ---- storms list
    near = []
    for e in events:
        dmin = min((km(r["at"], (e["lat"], e["lon"])), r["name"]) for c in cfg["crops"] for r in c["regions"])
        if dmin[0] <= A["storm_km"] * 2:
            near.append(f"| {e['type']} | {e['level']} | {e['title'][:80]} | {dmin[1]} | {dmin[0]:.0f} km |")
    if near:
        L.append("## Disasters near the farms (GDACS, last few days)\n")
        L.append("| Type | Alert | Event | Nearest region | Distance |\n|---|---|---|---|---|")
        L += near
        L.append("")

    # ---- exposed stocks
    if stock_rows:
        L.append("## Exposed stocks: has the stock already moved?\n")
        L.append("| Ticker | Crop | Link | Crop stress | Stock 3-month | vs S&P 500 (SPY) |")
        L.append("|---|---|---|---|---|---|")
        for t, c, side, cs, r3, spy in stock_rows:
            rel = None if r3 is None or spy is None else r3 - spy
            L.append(f"| [{t}](https://finance.yahoo.com/quote/{t}) | {c} | {side} | {f0(cs)} | {fpct(r3)} | {fpct(rel)} |")
        L.append("")
    return L, rows


LIMITS = """## How to read this (and its limits)

- **Weather is the cause, prices and earnings are the effect, with a lag.** Coconut trees show a drought
  6-18 months later; coffee frost hits next year's crop at once; US corn is decided in July. The
  "lag" column tells you when a stress today could reach a company's gross margin.
- **One point per region.** Each region is one ~50 km NASA grid cell at its center. A local shower or a
  dry pocket can make it unrepresentative; trust a stress that shows in 2+ regions of the same crop.
- **NASA soil moisture can lag a few weeks.** The table shows the data date; rain and temperature are
  usually within a few days. The 16-day forecast is a weather model, and its skill fades after ~7 days.
- **Companies hedge and diversify.** Vita Coco sources from 5+ countries and buys forward; Hershey hedges
  cocoa about a year out. Weather moves THEIR costs slowly; look for stress that persists and spreads.
- **Score = ranking, not a yield forecast.** It says which crop to read about this week.
"""


def main():
    cfg = load()
    os.makedirs(OUT, exist_ok=True)
    now = today()
    start = pd.Timestamp(cfg.get("baseline_start", "1991-01-01"))
    log, data, fcs = [], {}, {}
    regions = [r for c in cfg["crops"] for r in c["regions"]]
    seen = {}
    for r in regions:
        key = tuple(r["at"])
        if key in seen:
            data[r["name"]] = seen[key]
            continue
        try:
            data[r["name"]] = seen[key] = power_daily(r["at"][0], r["at"][1], start, now)
            log.append({"step": f"NASA POWER {r['name']}", "ok": True, "note": f"to {data[r['name']].P.dropna().index.max():%d %b}"})
        except Exception as e:
            log.append({"step": f"NASA POWER {r['name']}", "ok": False, "note": str(e)[:150]})
        time.sleep(1)
    try:
        fl = forecast16([tuple(r["at"]) for r in regions])
        fcs = {r["name"]: f for r, f in zip(regions, fl)}
        log.append({"step": "Open-Meteo 16-day forecast", "ok": True, "note": f"{len(fl)} points"})
    except Exception as e:
        log.append({"step": "Open-Meteo 16-day forecast", "ok": False, "note": str(e)[:150]})
    info = enso()
    log.append({"step": "NOAA ENSO", "ok": "nino34" in info or "status" in info,
                "note": "; ".join(f"{k}: {v}" for k, v in info.items() if k.endswith("_err")) or "ok"})
    try:
        events = gdacs_events()
        log.append({"step": "GDACS disasters", "ok": True, "note": f"{len(events)} cyclone/flood/drought items"})
    except Exception as e:
        events = []
        log.append({"step": "GDACS disasters", "ok": False, "note": str(e)[:150]})
    drought = {}
    for st in sorted({r["state"] for r in regions if r.get("state")}):
        try:
            drought[st] = usdm(st, now)
        except Exception as e:
            log.append({"step": f"US Drought Monitor {st}", "ok": False, "note": str(e)[:150]})
    if drought:
        log.append({"step": "US Drought Monitor", "ok": True, "note": f"{len(drought)} states"})
    px = None
    tick = [t for c in cfg["crops"] for t in c.get("futures", []) + c.get("hurt", []) + c.get("helped", []) + c.get("mixed", [])]
    try:
        px = prices(tick + ["SPY"])
        log.append({"step": "Yahoo prices", "ok": True, "note": f"{px.shape[1]} tickers"})
    except Exception as e:
        log.append({"step": "Yahoo prices", "ok": False, "note": str(e)[:150]})
    hpath = f"{OUT}/history.csv"
    hist = pd.read_csv(hpath) if os.path.exists(hpath) else None
    if hist is not None:
        hist = hist[hist.run_date != now.date().isoformat()]
    body, rows = build(cfg, data, fcs, info, events, drought, px, hist, now, satship_crops())
    L = [f"# Weather + crop exposure: {now.date()}\n",
         "Drought, heat, frost and storms in the places that grow what your companies buy (coconuts for COCO, "
         "coffee, cocoa, sugar, feed grain, wheat, cattle pasture, potatoes, avocados, cotton), ranked against "
         "every year since 1991, with the El Nino state and a check on whether futures and stocks have moved.\n"]
    L += body
    L.append(LIMITS)
    bad = [l for l in log if not l["ok"]]
    L.append("## Run status\n")
    L.append(f"{len(log) - len(bad)} steps worked, {len(bad)} failed." + "".join(f"\n- {b['step']}: {b['note']}" for b in bad))
    L.append("\nSources: NASA POWER (power.larc.nasa.gov; MERRA-2/GEOS weather, IMERG rain), Open-Meteo forecast, "
             "NOAA CPC (ENSO), GDACS (EU JRC/UN), US Drought Monitor (UNL/USDA/NOAA), Yahoo Finance. All free, no keys.")
    if rows:
        h = pd.DataFrame(rows)
        h.insert(0, "run_date", now.date().isoformat())
        h = pd.concat([hist, h], ignore_index=True) if hist is not None else h
        h.to_csv(hpath, index=False)
    md = "\n".join(L) + "\n"
    with open(f"{OUT}/LATEST.md", "w") as f:
        f.write(md)
    print(md)
    if not data:
        sys.exit(1)


if __name__ == "__main__":
    main()
