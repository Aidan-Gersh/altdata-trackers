"""
satship_watch.py: free satellite pictures + ship tracking for your names (weekly, keyless).

What it does, in plain English:
  1. SHIPS (IMF PortWatch, built from ship radio beacons called AIS): for each chokepoint
     (Suez, Panama, Hormuz...) and port in satship.yaml it downloads daily ship counts and
     estimated tonnes, then compares the last 28 days with the same 28 days a year ago.
     Fewer ships through Bab el-Mandeb = longer routes = higher freight bills; fewer ships
     loading in Manila = less coconut water leaving the Philippines.
  2. SITES (Sentinel-2 satellite, free on Amazon's cloud): finds the clearest picture of
     each site from the last ~6 weeks and from the same time a year ago, saves a
     side-by-side picture (data/satship/img/), and measures how much of the site changed.
     Construction, new roofs and cleared land show up as "changed pixels".
  3. CROPS: same pictures over coconut farm areas; greenness (NDVI) now vs a year ago.
  4. Writes data/satship/LATEST.md (with a "why it matters" box from why.yaml) + CSV history.

No keys, no Claude credits. Honest limits are listed at the bottom of every report.
"""
import datetime as dt
import io
import os
import sys
import time

import numpy as np
import pandas as pd
import requests
import yaml

OUT = "data/satship"
IMG = f"{OUT}/img"
PW = "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services"
STAC = "https://earth-search.aws.element84.com/v1/search"
UA = {"User-Agent": "altdata-watchers student research (GitHub Actions)"}
CLEAR = {2, 4, 5, 6, 7, 11}   # Sentinel-2 scene classes that are NOT cloud, cloud shadow or snow... (2 = dark area)
TODAY = dt.date.today()


def load():
    with open("satship.yaml") as f:
        return yaml.safe_load(f)


# ------------------------------------------------------------------ ships (PortWatch)

def arcgis(service, where, fields, order="date", tries=3):
    """Ask one PortWatch table for rows; pages through results 2,000 at a time."""
    rows, offset = [], 0
    while True:
        params = {"where": where, "outFields": fields, "orderByFields": order, "returnGeometry": "false",
                  "resultOffset": offset, "resultRecordCount": 2000, "f": "json"}
        for attempt in range(tries):
            try:
                r = requests.get(f"{PW}/{service}/FeatureServer/0/query", params=params, headers=UA, timeout=120)
                j = r.json()
                if "error" in j:
                    raise RuntimeError(str(j["error"])[:200])
                break
            except Exception:
                if attempt == tries - 1:
                    raise
                time.sleep(5 * (attempt + 1))
        feats = [f["attributes"] for f in j.get("features", [])]
        rows += feats
        if not j.get("exceededTransferLimit") or not feats:
            return pd.DataFrame(rows)
        offset += len(feats)


def since_clause(days=400):
    return f"date >= DATE '{(TODAY - dt.timedelta(days=days)).isoformat()}'"


def compare(df, col, end, days):
    """Sum of `col` over the last `days` up to `end` vs the same window a year earlier."""
    now = df[(df.date > end - pd.Timedelta(days=days)) & (df.date <= end)][col].sum()
    ago_end = end - pd.Timedelta(days=364)       # 52 weeks back keeps the weekday mix equal
    ago = df[(df.date > ago_end - pd.Timedelta(days=days)) & (df.date <= ago_end)][col].sum()
    prev = df[(df.date > end - pd.Timedelta(days=2 * days)) & (df.date <= end - pd.Timedelta(days=days))][col].sum()
    pct = lambda a, b: (a / b - 1) * 100 if b else None
    return now, pct(now, ago), pct(now, prev)


def fmt_pct(x):
    return "n/a" if x is None or pd.isna(x) else f"{x:+.0f}%"


def ships(cfg, log, L, hist):
    days = int(cfg.get("lookback_days", 28))
    a = cfg.get("alerts", {})
    # Chokepoints
    names = cfg.get("chokepoints", [])
    try:
        cp = arcgis("Daily_Chokepoints_Data", since_clause(),
                    "date,portname,n_total,n_container,n_tanker,n_dry_bulk,capacity")
        cp["date"] = pd.to_datetime(cp["date"])
        end = cp["date"].max()
        L.append(f"\n## Chokepoints (ships passing, last {days} days to {end:%d %b %Y})\n")
        L.append("| Chokepoint | Ships | vs year ago | vs prior 28d | Container ships vs yr ago | Tankers vs yr ago | Tonnage vs yr ago |")
        L.append("|---|---|---|---|---|---|---|")
        flags = []
        for n in names:
            d = cp[cp.portname == n]
            if d.empty:
                log.append({"step": f"chokepoint {n}", "ok": False, "note": "name not found in PortWatch"})
                continue
            tot, yoy, mom = compare(d, "n_total", end, days)
            _, cyoy, _ = compare(d, "n_container", end, days)
            _, tyoy, _ = compare(d, "n_tanker", end, days)
            _, capyoy, _ = compare(d, "capacity", end, days)
            L.append(f"| {n} | {tot:,.0f} | {fmt_pct(yoy)} | {fmt_pct(mom)} | {fmt_pct(cyoy)} | {fmt_pct(tyoy)} | {fmt_pct(capyoy)} |")
            hist.append({"kind": "chokepoint", "name": n, "end": end.date(), "count": tot, "yoy_pct": yoy, "prior_pct": mom})
            if yoy is not None and abs(yoy) >= a.get("chokepoint_pct", 25):
                flags.append(f"- Chokepoint alert: {n} transits {yoy:+.0f}% vs a year ago (last {days} days)")
        L += [""] + flags if flags else []
        log.append({"step": "PortWatch chokepoints", "ok": True, "note": f"data to {end:%Y-%m-%d}"})
    except Exception as e:
        log.append({"step": "PortWatch chokepoints", "ok": False, "note": str(e)[:200]})

    # Ports
    try:
        names = [p["name"] for p in cfg.get("ports", [])]
        quoted = ",".join("'" + n.replace("'", "''") + "'" for n in names)
        ids = arcgis("PortWatch_ports_database", f"portname IN ({quoted})", "portid,portname,ISO3", order="portid")
        idmap = {r.portname: r.portid for r in ids.itertuples()}
        L.append(f"\n## Ports (ships calling + estimated tonnes, last {days} days vs a year ago)\n")
        L.append("| Port | Why it's here | Ship calls | Calls vs yr ago | Tonnes in vs yr ago | Tonnes out vs yr ago | Container out vs yr ago | Data to |")
        L.append("|---|---|---|---|---|---|---|---|")
        flags = []
        for p in cfg.get("ports", []):
            pid = idmap.get(p["name"])
            if not pid:
                log.append({"step": f"port {p['name']}", "ok": False, "note": "name not found in PortWatch ports list"})
                continue
            d = arcgis("Daily_Ports_Data", f"portid = '{pid}' AND {since_clause()}",
                       "date,portcalls,portcalls_container,import,export,export_container")
            if d.empty:
                log.append({"step": f"port {p['name']}", "ok": False, "note": "no daily rows"})
                continue
            d["date"] = pd.to_datetime(d["date"])
            end = d["date"].max()
            calls, cyoy, _ = compare(d, "portcalls", end, days)
            _, iyoy, _ = compare(d, "import", end, days)
            _, eyoy, _ = compare(d, "export", end, days)
            _, ecyoy, _ = compare(d, "export_container", end, days)
            L.append(f"| {p['name']} ({p.get('ticker', '')}) | {p.get('why', '')} | {calls:,.0f} | {fmt_pct(cyoy)} | "
                     f"{fmt_pct(iyoy)} | {fmt_pct(eyoy)} | {fmt_pct(ecyoy)} | {end:%d %b} |")
            hist.append({"kind": "port", "name": p["name"], "end": end.date(), "count": calls, "yoy_pct": cyoy,
                         "import_yoy": iyoy, "export_yoy": eyoy})
            lim = a.get("port_pct", 25)
            moves = [(label, v) for label, v in (("ship calls", cyoy), ("tonnes exported", eyoy), ("tonnes imported", iyoy))
                     if v is not None and abs(v) >= lim]
            if moves:            # one line per port: its biggest move
                label, v = max(moves, key=lambda m: abs(m[1]))
                flags.append(f"- Port alert: {p['name']} {label} {v:+.0f}% vs a year ago ({p.get('ticker', '')})")
            time.sleep(0.5)
        L += [""] + flags if flags else []
        log.append({"step": "PortWatch ports", "ok": True, "note": f"{len(idmap)} ports found"})
    except Exception as e:
        log.append({"step": "PortWatch ports", "ok": False, "note": str(e)[:200]})

    # Countries
    try:
        isos = [c["iso3"] for c in cfg.get("countries", [])]
        if isos:
            q = ",".join(f"'{i}'" for i in isos)
            d = arcgis("Daily_Trade_Data_REG", f"ISO3 IN ({q}) AND {since_clause(60)}",
                       "ISO3,date,import_container_30MA_yoy_doy,export_container_30MA_yoy_doy,"
                       "portcalls_container_30MA_yoy_doy,shipment_30MA_yoy_doy")
            d["date"] = pd.to_datetime(d["date"])
            L.append("\n## Whole-country container trade (30-day average vs same days a year ago)\n")
            L.append("| Country | Container exports | Container imports | Container ship calls | Data to |")
            L.append("|---|---|---|---|---|")
            for c in cfg.get("countries", []):
                x = d[d.ISO3 == c["iso3"]].sort_values("date")
                if x.empty:
                    continue
                r = x.iloc[-1]
                f = lambda v: "n/a" if pd.isna(v) else f"{float(v) * (100 if abs(float(v)) < 5 else 1):+.0f}%"
                L.append(f"| {c['name']} ({c.get('ticker', '')}) | {f(r.export_container_30MA_yoy_doy)} | "
                         f"{f(r.import_container_30MA_yoy_doy)} | {f(r.portcalls_container_30MA_yoy_doy)} | {r.date:%d %b} |")
            log.append({"step": "PortWatch countries", "ok": True, "note": f"{d.ISO3.nunique()} countries"})
    except Exception as e:
        log.append({"step": "PortWatch countries", "ok": False, "note": str(e)[:200]})


# ------------------------------------------------------------------ satellite (Sentinel-2)

def stac_items(bbox, start, end, max_cloud=60):
    body = {"collections": ["sentinel-2-l2a"], "bbox": bbox, "limit": 50,
            "datetime": f"{start.isoformat()}T00:00:00Z/{end.isoformat()}T23:59:59Z",
            "query": {"eo:cloud_cover": {"lt": max_cloud}}}
    r = requests.post(STAC, json=body, headers=UA, timeout=90)
    r.raise_for_status()
    items = r.json().get("features", [])
    return sorted(items, key=lambda it: it["properties"].get("eo:cloud_cover", 100))


def read_band(href, bbox, shape=None):
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.warp import transform_bounds
    from rasterio.windows import from_bounds
    with rasterio.open(href) as src:
        b = transform_bounds("EPSG:4326", src.crs, *bbox)
        w = from_bounds(*b, transform=src.transform)
        if shape is None:
            shape = (max(1, int(round(w.height))), max(1, int(round(w.width))))
        bands = src.count if href.endswith("TCI.tif") else 1
        a = src.read(list(range(1, bands + 1)), window=w, out_shape=(bands, *shape),
                     boundless=True, fill_value=0, resampling=Resampling.nearest)
    return a if bands > 1 else a[0]


def grid(bbox):
    """Rows x columns of 10 m pixels covering the box (same for every picture of that box)."""
    w, s_, e, n = bbox
    h = (n - s_) * 111_320 / 10
    wd = (e - w) * 111_320 * np.cos(np.radians((n + s_) / 2)) / 10
    return max(1, int(round(h))), max(1, int(round(wd)))


def best_scene(bbox, center, half_window, min_clear=0.6, prefer_date=None):
    """Clearest picture within +-half_window days of center: returns dict of arrays or None.
    With prefer_date, tries the pictures closest to that date first (same season = fair compare)."""
    items = stac_items(bbox, center - dt.timedelta(days=half_window), min(center + dt.timedelta(days=half_window), TODAY))
    if prefer_date:
        # clean pictures (under 15% cloud) closest to the date first, then hazier ones
        items = sorted(items, key=lambda i: (i["properties"].get("eo:cloud_cover", 100) >= 15,
                                             abs((dt.date.fromisoformat(i["properties"]["datetime"][:10]) - prefer_date).days)))
    shape = grid(bbox)
    for it in items[:8]:
        A, P = it["assets"], it["properties"]
        # Newer Sentinel-2 files store reflectance +1000; remove it so greenness math is right
        off = 1000.0 if (str(P.get("s2:processing_baseline", "0")) >= "04.00"
                         and not P.get("earthsearch:boa_offset_applied", False)) else 0.0
        try:
            red = read_band(A["red"]["href"], bbox, shape).astype("float32")
            scl = read_band(A["scl"]["href"], bbox, shape)
            valid = red > 0
            clear = np.isin(scl, list(CLEAR)) & valid
            frac = clear.sum() / max(1, valid.size)
            if frac < min_clear:
                continue
            nir = np.clip(read_band(A["nir"]["href"], bbox, shape).astype("float32") - off, 0, None)
            red = np.clip(red - off, 0, None)
            tci = read_band(A["visual"]["href"], bbox, shape)
            return {"date": it["properties"]["datetime"][:10], "id": it["id"], "red": red, "nir": nir,
                    "scl": scl, "clear": clear, "tci": tci, "clear_frac": frac, "offset": off}
        except Exception:
            continue
    return None


def ndvi(s):
    with np.errstate(divide="ignore", invalid="ignore"):
        v = (s["nir"] - s["red"]) / (s["nir"] + s["red"])
    return np.where(s["clear"], v, np.nan)


def changed_share(new, old):
    """Share of the site that clearly changed. Brightness is compared after dividing each picture
    by its own typical brightness (so haze or a sunnier day doesn't count as change), and a pixel
    only counts if most of its neighbours changed too (so speckle and edges don't count)."""
    both = new["clear"] & old["clear"]
    n1, n0 = ndvi(new), ndvi(old)
    r1 = new["red"] / max(np.median(new["red"][both]), 1) if both.any() else new["red"]
    r0 = old["red"] / max(np.median(old["red"][both]), 1) if both.any() else old["red"]
    dabs = np.abs(new["red"] - old["red"])      # reflectance x 10,000
    # changed = clearly brighter/darker (roof, concrete, bare soil) or green<->bare, AND a real
    # absolute move, so dark forest pixels that flicker in winter light don't count
    raw = (((np.abs(r1 - r0) > 0.5) & (dabs > 400)) | ((np.abs(n1 - n0) > 0.3) & (dabs > 300))) & both
    pad = np.pad(raw.astype(int), 1)
    near = sum(pad[1 + dy:pad.shape[0] - 1 + dy, 1 + dx:pad.shape[1] - 1 + dx]
               for dy in (-1, 0, 1) for dx in (-1, 0, 1))
    solid = raw & (near >= 6)
    return solid.sum() / max(1, both.sum()) * 100


def side_by_side(old, new, path, title):
    from PIL import Image, ImageDraw
    a, b = Image.fromarray(np.moveaxis(old["tci"], 0, -1)), Image.fromarray(np.moveaxis(new["tci"], 0, -1))
    scale = 520 / max(a.width, 1)
    size = (int(a.width * scale), int(a.height * scale))
    a, b = a.resize(size, Image.LANCZOS), b.resize(size, Image.LANCZOS)
    gap, top = 12, 26
    img = Image.new("RGB", (a.width + b.width + gap, a.height + top), "white")
    img.paste(a, (0, top))
    img.paste(b, (a.width + gap, top))
    d = ImageDraw.Draw(img)
    d.text((4, 6), f"Year ago: {old['date']}", fill="black")
    d.text((a.width + gap + 4, 6), f"Latest clear: {new['date']}   ({title})", fill="black")
    img.save(path, "JPEG", quality=80, optimize=True)


def slug(s):
    return "".join(c.lower() if c.isalnum() else "_" for c in s).strip("_")[:40]


def satellite(cfg, log, L, hist):
    a = cfg.get("alerts", {})
    os.makedirs(IMG, exist_ok=True)
    if cfg.get("sites"):
        L.append("\n## Sites from space (Sentinel-2, 10 m pixels)\n")
        L.append("| Site | Latest clear picture | Year-ago picture | Site changed | Green share now | Green share yr ago | Picture |")
        L.append("|---|---|---|---|---|---|---|")
        flags = []
        for s in cfg["sites"]:
            try:
                new = best_scene(s["bbox"], TODAY - dt.timedelta(days=21), 21)
                if not new:
                    new = best_scene(s["bbox"], TODAY - dt.timedelta(days=45), 45)
                if not new:
                    L.append(f"| {s['name']} ({s['ticker']}) | no clear picture in 90 days (clouds) | | | | | |")
                    continue
                d0 = dt.date.fromisoformat(new["date"]) - dt.timedelta(days=365)
                old = best_scene(s["bbox"], d0, 30, prefer_date=d0)
                n1 = ndvi(new)
                green_now = np.nanmean(n1 > 0.4) * 100
                if old:
                    n0 = ndvi(old)
                    chg = changed_share(new, old)
                    green_old = np.nanmean(n0 > 0.4) * 100
                    pic = f"img/{slug(s['name'])}.jpg"
                    side_by_side(old, new, f"{OUT}/{pic}", s["name"])
                    L.append(f"| {s['name']} ({s['ticker']}) | {new['date']} | {old['date']} | {chg:.0f}% of pixels | "
                             f"{green_now:.0f}% | {green_old:.0f}% | [compare]({pic}) |")
                    hist.append({"kind": "site", "name": s["name"], "end": new["date"], "count": None,
                                 "yoy_pct": chg, "green_now": green_now, "green_old": green_old})
                    if chg >= a.get("site_change_pct", 8):
                        flags.append(f"- Site change: {s['name']} ({s['ticker']}), {chg:.0f}% of the site changed vs a year ago")
                else:
                    L.append(f"| {s['name']} ({s['ticker']}) | {new['date']} | none clear | n/a | {green_now:.0f}% | n/a | |")
                if s.get("note"):
                    L.append(f"|  ↳ _{s['note']}_ | | | | | | |")
            except Exception as e:
                log.append({"step": f"site {s['name']}", "ok": False, "note": str(e)[:200]})
        L += [""] + flags if flags else []
        log.append({"step": "Sentinel-2 sites", "ok": True, "note": f"{len(cfg['sites'])} sites"})

    if cfg.get("crops"):
        L.append("\n## Crop areas from space (greenness = NDVI, 0 = bare, 0.8 = lush)\n")
        L.append("| Area | Latest clear | Greenness now | Year ago | Change | Cloud-free share used |")
        L.append("|---|---|---|---|---|---|")
        flags = []
        for c in cfg["crops"]:
            try:
                new = best_scene(c["bbox"], TODAY - dt.timedelta(days=30), 30, min_clear=0.4) \
                    or best_scene(c["bbox"], TODAY - dt.timedelta(days=60), 60, min_clear=0.3)
                if not new:
                    L.append(f"| {c['name']} ({c['ticker']}) | no clear picture in 120 days (tropical clouds) | | | | |")
                    continue
                d0 = dt.date.fromisoformat(new["date"]) - dt.timedelta(days=365)
                old = best_scene(c["bbox"], d0, 30, min_clear=0.3, prefer_date=d0)
                n1 = ndvi(new)
                veg = n1 > 0.2              # ignore water, roads, towns
                g1 = float(np.nanmean(n1[veg])) if veg.any() else float("nan")
                if old:
                    n0 = ndvi(old)
                    veg0 = n0 > 0.2
                    g0 = float(np.nanmean(n0[veg0])) if veg0.any() else float("nan")
                    delta = g1 - g0
                    L.append(f"| {c['name']} ({c['ticker']}) | {new['date']} (vs {old['date']}) | {g1:.2f} | {g0:.2f} | "
                             f"{delta:+.2f} | {new['clear_frac'] * 100:.0f}% |")
                    hist.append({"kind": "crop", "name": c["name"], "end": new["date"], "count": g1, "yoy_pct": delta})
                    if delta <= -a.get("crop_ndvi_drop", 0.05):
                        flags.append(f"- Crop alert: {c['name']} greenness {delta:+.2f} NDVI vs a year ago ({c['ticker']})")
                else:
                    L.append(f"| {c['name']} ({c['ticker']}) | {new['date']} | {g1:.2f} | none clear | n/a | {new['clear_frac'] * 100:.0f}% |")
            except Exception as e:
                log.append({"step": f"crop {c['name']}", "ok": False, "note": str(e)[:200]})
        L += [""] + flags if flags else []
        log.append({"step": "Sentinel-2 crops", "ok": True, "note": f"{len(cfg['crops'])} areas"})


# ------------------------------------------------------------------ report

LIMITS = """
## Honest limits (read before quoting any of this in a pitch)

- **Ships (PortWatch):** counts come from AIS radio beacons; tonnes are IMF *estimates* from ship size
  and draft, not customs records. A port's number mixes every product, so a coconut port moving fewer
  tonnes can be a different commodity. Use it as weather (freight, congestion, disruption), and confirm
  products with US customs data (data/customs/) and Korea exports (data/korea_exports/).
- **Samsung Biologics and Insulet ship by air**, so their ports are context only. Their satellite
  sites are the useful part.
- **Satellite pictures:** 10 m pixels see buildings, cleared land, roofs and full vs empty lots,
  not cars, trucks or people. "Site changed" also picks up seasons (trees, snow, shadows) and haze;
  open the side-by-side picture before believing a number. Tropical crop areas are cloudy for months
  in the wet season, so some weeks show no clear picture.
- **Greenness (NDVI)** falls with drought but also with harvest, replanting and season; the year-ago
  comparison removes most of the season. Coconut trees respond to drought with a 6-12+ month lag in nuts.
- **Not built yet (needs a free login):** NASA Black Marble night lights (factory/city activity at
  night) needs a free NASA Earthdata token; Sentinel-1 radar (sees through clouds) is the next upgrade.
"""


def main():
    cfg = load()
    os.makedirs(OUT, exist_ok=True)
    log, hist = [], []
    L = [f"# Satellite + shipping: {TODAY}\n",
         "Free ship tracking (IMF PortWatch, from AIS beacons) and satellite pictures (Sentinel-2) for your "
         "names: chokepoints and ports that set freight costs and show export volumes, and pictures of plants "
         "and crop areas compared with a year ago."]
    ships(cfg, log, L, hist)
    satellite(cfg, log, L, hist)
    L.append(LIMITS)
    bad = [l for l in log if not l["ok"]]
    L.append("## Run status\n")
    L.append(f"{len(log) - len(bad)} steps worked, {len(bad)} failed." + "".join(f"\n- {b['step']}: {b['note']}" for b in bad)
             + "".join(f"\n- {l['step']}: {l['note']}" for l in log if l["ok"]))
    L.append("\nSources: IMF PortWatch (portwatch.imf.org, AIS data from UN Global Platform); Copernicus "
             "Sentinel-2 L2A via Element 84 Earth Search on AWS Open Data. All free, no keys.")
    if hist:
        h = pd.DataFrame(hist)
        h.insert(0, "run_date", TODAY.isoformat())
        path = f"{OUT}/history.csv"
        h = pd.concat([pd.read_csv(path), h], ignore_index=True) if os.path.exists(path) else h
        h.drop_duplicates(["run_date", "kind", "name"], keep="last").to_csv(path, index=False)
    md = "\n".join(L) + "\n"
    with open(f"{OUT}/LATEST.md", "w") as f:
        f.write(md)
    print(md)
    if len(bad) == len(log):
        sys.exit(1)


if __name__ == "__main__":
    main()
