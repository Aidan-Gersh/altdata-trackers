"""
retail_watch.py: DAILY retail price, discount and stock-out tracker.

WHAT IT DOES, in plain words
    Every morning it reads the public product lists of brand online stores (and, once you add
    free keys, Kroger grocery shelves and Best Buy), and keeps a diary of every price, every
    "was $X" markdown and every "sold out" flag. Comparing days shows things the company only
    reports months later:
      * LIST PRICE raised on many items  -> pricing power (or cost inflation being passed on)
      * MORE ITEMS MARKED DOWN, deeper   -> demand is soft or inventory is too high (margin risk)
      * MORE ITEMS SOLD OUT, for longer  -> supply problems, or demand running ahead of plan
      * ITEMS DROPPED / LAUNCHED         -> range cuts (clearing out) or new products
    Each brand is also compared with its PEERS (private brands too, as a control group), so a
    whole-category promotion is not mistaken for one brand's problem.

WHERE THE DATA COMES FROM (all free, all polite)
    * Shopify stores: the public <site>/products.json list most consumer brands publish.
    * WooCommerce stores: the public Store API (<site>/wp-json/wc/store/v1/products).
    * Any other brand site: product pages you list; we read the schema.org "Product" data that
      sites embed for Google Shopping (price + availability).
    * Kroger (optional, free key): Kroger's official developer API gives shelf price, promo
      price and in-stock level at real stores. Great for grocery brands (Vita Coco, Celsius...).
    * Best Buy (optional, free key): Best Buy's official API (price, sale, sold out online).
    Before reading any site we read its robots.txt and skip anything it disallows. We send our
    honest name tag (no pretending to be a browser). Big retailers whose terms ban robots
    (Amazon, Walmart, Target, Costco) are never scraped; use their official APIs instead.

OUTPUT (data/retail_prices/)
    LATEST.md           daily report (flags first, then a scoreboard; in the Monday email)
    daily_summary.csv   one row per store per day: items, % marked down, depth, % sold out,
                        list-price index and effective-price index (100 = first day)
    changes.csv         every individual change: price up/down, markdown start/end, sold out,
                        restock, new item, removed item
    latest/<store>.csv  today's full product list for each store (yesterday's is compared)
    wayback/<store>.csv history rebuilt from the Wayback Machine's saved copies (first run)
    kroger_daily.csv / bestbuy_daily.csv   the same idea for the retailer APIs

Free: runs on GitHub Actions every day (.github/workflows/retail.yml), no Claude credits.
On your own computer:  python retail_watch.py
"""
import datetime as dt
import json
import math
import os
import re
import sys
import time
import traceback
from urllib.parse import urlparse

import pandas as pd
import requests
import yaml

from altdata import common

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "retail_prices")
TODAY = dt.date.today().isoformat()
UA = {"User-Agent": common.user_agent()}

# Sites whose terms of use forbid robots: never scraped, whatever the config says.
NO_ROBOTS = ("amazon.", "walmart.", "target.com", "costco.", "kroger.com", "bestbuy.com",
             "instacart.", "samsclub.", "wholefoodsmarket.", "cvs.com", "walgreens.")


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def load():
    with open(os.path.join(ROOT, "retail.yaml")) as f:
        return yaml.safe_load(f) or {}


def read(name):
    p = os.path.join(OUT, name)
    if os.path.exists(p) and os.path.getsize(p) > 0:
        return pd.read_csv(p)
    return pd.DataFrame()


def append(name, df):
    """Add today's rows to a history file (replacing any earlier run today)."""
    if df is None or df.empty:
        return
    old = read(name)
    if len(old) and "run_date" in old.columns:
        keys = set(df["store"]) if "store" in df.columns else None
        drop = old["run_date"].astype(str) == TODAY
        if keys is not None and "store" in old.columns:
            drop &= old["store"].isin(keys)
        old = old[~drop]
    pd.concat([old, df], ignore_index=True).to_csv(os.path.join(OUT, name), index=False)


def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", str(s).lower()).strip("_")[:60]


def f0(x, d=0, sign=False):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    return f"{x:+.{d}f}" if sign else f"{x:.{d}f}"


# ---------------------------------------------------------------------------
# robots.txt (we follow it; Python's built-in reader ignores * wildcards, so this one handles them)
# ---------------------------------------------------------------------------
_ROBOTS = {}


def _robots(host):
    if host in _ROBOTS:
        return _ROBOTS[host]
    rules, delay = [], 0.0
    try:
        r = requests.get(f"https://{host}/robots.txt", headers=UA, timeout=20)
        if r.status_code >= 500:
            rules = [("disallow", "/")]          # server trouble: stay away today
        elif r.status_code < 400:
            groups, cur, agents, last_was_agent = [], None, [], False
            for raw in r.text.splitlines():
                line = raw.split("#", 1)[0].strip()
                if ":" not in line:
                    continue
                k, v = [x.strip() for x in line.split(":", 1)]
                k = k.lower()
                if k == "user-agent":
                    if not last_was_agent:
                        cur = {"agents": [], "rules": [], "delay": 0.0}
                        groups.append(cur)
                    cur["agents"].append(v.lower())
                    last_was_agent = True
                    continue
                last_was_agent = False
                if cur is None:
                    continue
                if k in ("allow", "disallow") and v:
                    cur["rules"].append((k, v))
                elif k == "crawl-delay":
                    try:
                        cur["delay"] = float(v)
                    except ValueError:
                        pass
            mine = [g for g in groups if any(a and a != "*" and a in "altdata-toolkit" for a in g["agents"])]
            star = [g for g in groups if "*" in g["agents"]]
            for g in (mine or star):
                rules += g["rules"]
                delay = max(delay, g["delay"])
    except requests.RequestException:
        rules = [("disallow", "/")]
    _ROBOTS[host] = (rules, min(delay, 10.0))
    return _ROBOTS[host]


def robots_ok(url):
    """True if robots.txt lets a generic robot read this URL (longest matching rule wins)."""
    u = urlparse(url)
    path = (u.path or "/") + (("?" + u.query) if u.query else "")
    rules, _ = _robots(u.netloc)
    best, verdict = -1, True
    for kind, pat in rules:
        rx = re.escape(pat).replace(r"\*", ".*")
        if rx.endswith(r"\$"):
            rx = rx[:-2] + "$"
        if not re.match(rx, path):
            continue
        if len(pat) > best or (len(pat) == best and kind == "allow"):
            best, verdict = len(pat), kind == "allow"
    return verdict


def polite_get(url, params=None, **kw):
    u = urlparse(url)
    full = url + ("?" + "&".join(f"{k}={v}" for k, v in params.items()) if params else "")
    if any(b in u.netloc for b in NO_ROBOTS):
        raise PermissionError(f"{u.netloc}'s terms ban robots; not scraped (use its official API)")
    if not robots_ok(full):
        raise PermissionError(f"robots.txt on {u.netloc} disallows {u.path}; skipped")
    time.sleep(max(1.0, _robots(u.netloc)[1]))
    r = requests.get(url, params=params, headers={**UA, **kw.pop("headers", {})}, timeout=kw.pop("timeout", 45), **kw)
    r.raise_for_status()
    return r


# ---------------------------------------------------------------------------
# Readers: each returns one row per item/variant
#   variant_id, product, variant, type, price, was_price (None if not marked down), available, url
# ---------------------------------------------------------------------------
def shopify_rows(prods, site):
    rows = []
    for p in prods:
        for v in p.get("variants", []):
            price = float(v.get("price") or 0)
            was = float(v["compare_at_price"]) if v.get("compare_at_price") else None
            rows.append({"variant_id": str(v.get("id")), "product": p.get("title"),
                         "variant": v.get("title"), "type": p.get("product_type") or "",
                         "price": price, "was_price": was if was and was > price else None,
                         "available": bool(v.get("available")), "created": str(p.get("created_at") or "")[:10],
                         "url": f"{site.rstrip('/')}/products/{p.get('handle')}"})
    return rows


def read_shopify(site, max_pages=12):
    rows = []
    for page in range(1, max_pages + 1):
        r = polite_get(site.rstrip("/") + "/products.json", params={"limit": 250, "page": page})
        prods = r.json().get("products", [])
        if not prods:
            break
        rows += shopify_rows(prods, site)
        if len(prods) < 250:
            break
    return pd.DataFrame(rows)


def read_woo(site, max_pages=10):
    rows = []
    for page in range(1, max_pages + 1):
        r = polite_get(site.rstrip("/") + "/wp-json/wc/store/v1/products", params={"per_page": 100, "page": page})
        prods = r.json()
        if not isinstance(prods, list) or not prods:
            break
        for p in prods:
            pr = p.get("prices") or {}
            div = 10 ** int(pr.get("currency_minor_unit", 2) or 2)
            price = int(pr.get("price") or 0) / div
            reg = int(pr.get("regular_price") or 0) / div
            rows.append({"variant_id": str(p.get("id")), "product": p.get("name"), "variant": "",
                         "type": ", ".join(c.get("name", "") for c in p.get("categories", [])[:2]),
                         "price": price, "was_price": reg if reg > price else None,
                         "available": bool(p.get("is_in_stock")), "created": "", "url": p.get("permalink")})
        if len(prods) < 100:
            break
    return pd.DataFrame(rows)


def _ld_products(obj):
    if isinstance(obj, list):
        for o in obj:
            yield from _ld_products(o)
    elif isinstance(obj, dict):
        t = obj.get("@type")
        if t == "Product" or (isinstance(t, list) and "Product" in t):
            yield obj
        for k in ("@graph", "hasVariant", "mainEntity"):
            if k in obj:
                yield from _ld_products(obj[k])


def read_jsonld(urls):
    """Brand sites that aren't Shopify/Woo: read the schema.org Product data on each page."""
    from bs4 import BeautifulSoup
    rows = []
    for url in urls:
        soup = BeautifulSoup(polite_get(url, headers={"Accept": "text/html"}).text, "html.parser")
        for tag in soup.find_all("script", type="application/ld+json"):
            try:
                data = json.loads(tag.string or "")
            except (json.JSONDecodeError, TypeError):
                continue
            for p in _ld_products(data):
                offers = p.get("offers") or {}
                offers = offers if isinstance(offers, list) else [offers]
                for i, o in enumerate(offers):
                    price = o.get("price") or o.get("lowPrice")
                    if price in (None, ""):
                        continue
                    rows.append({"variant_id": f"{url}#{o.get('sku') or p.get('sku') or i}",
                                 "product": p.get("name"), "variant": o.get("name") or "", "type": "",
                                 "price": float(str(price).replace(",", "")), "was_price": None,
                                 "available": "InStock" in str(o.get("availability", "")) or "LimitedAvailability" in str(o.get("availability", "")),
                                 "created": "", "url": url})
    return pd.DataFrame(rows).drop_duplicates("variant_id") if rows else pd.DataFrame()


def sitemap_products(site, n=40):
    """Find product pages from the site's sitemap (the list of pages a site gives search engines)."""
    from bs4 import BeautifulSoup
    seen, todo, urls = set(), [site.rstrip("/") + "/sitemap.xml"], []
    while todo and len(seen) < 8:
        sm = todo.pop(0)
        if sm in seen:
            continue
        seen.add(sm)
        try:
            soup = BeautifulSoup(polite_get(sm).text, "html.parser")
        except Exception:
            continue
        locs = [l.get_text(strip=True) for l in soup.find_all("loc")]
        if soup.find("sitemapindex"):
            todo += [l for l in locs if "product" in l.lower()] or locs[:3]
        else:
            urls += [l for l in locs if re.search(r"/(products?|p|shop)/", l)]
    return sorted(set(urls))[:n]       # sorted = the same sample of items every day


def read_store(s):
    site, plat = s.get("site"), s.get("platform", "auto")
    tried = []
    if site and plat in ("auto", "shopify"):
        try:
            return read_shopify(site), "shopify"
        except Exception as e:
            tried.append(f"shopify: {str(e)[:90]}")
    if site and plat in ("auto", "woo"):
        try:
            df = read_woo(site)
            if len(df):
                return df, "woocommerce"
            tried.append("woocommerce: empty")
        except Exception as e:
            tried.append(f"woocommerce: {str(e)[:90]}")
    if site and plat in ("auto", "sitemap") and not s.get("urls"):
        try:
            s["urls"] = sitemap_products(site, int(s.get("sample", 40)))
            if not s["urls"]:
                tried.append("sitemap: no product pages found")
        except Exception as e:
            tried.append(f"sitemap: {str(e)[:90]}")
    if s.get("urls"):
        try:
            df = read_jsonld(s["urls"])
            if len(df):
                return df, "product pages"
            tried.append("product pages: no schema.org price found")
        except Exception as e:
            tried.append(f"product pages: {str(e)[:90]}")
    raise RuntimeError("; ".join(tried) or "nothing to read (add site: or urls:)")


# ---------------------------------------------------------------------------
# Comparing today with yesterday
# ---------------------------------------------------------------------------
def mark_core(df, exclude, include=None):
    text = (df["product"].fillna("") + " " + df["type"].fillna("")).str.lower()
    core = ~text.str.contains(exclude, regex=True) if exclude else pd.Series(True, index=df.index)
    if include:
        core &= text.str.contains(include.lower(), regex=True)
    df["core"] = core & (df["price"] > 0)
    return df


def metrics(df):
    c = df[df["core"]]
    if c.empty:
        return {}
    md = c["was_price"].notna()
    depth = ((c["was_price"] - c["price"]) / c["was_price"])[md].mean() * 100 if md.any() else 0.0
    return {"items": len(c), "products": c["product"].nunique(), "markdown_pct": md.mean() * 100,
            "markdown_depth_pct": depth, "soldout_pct": (~c["available"].astype(bool)).mean() * 100,
            "median_price": c["price"].median()}


def chain(prev, cur, col):
    """Average % change in price of the SAME items (so new/removed items don't distort it)."""
    m = cur[cur["core"]].merge(prev, on="variant_id", suffixes=("", "_old"))
    if col == "list_price" and len(m):
        # A markdown starting or ending is a promotion, not a list price change: only compare
        # items that were marked down on both days or on neither.
        m = m[m["was_price"].isna() == m["was_price_old"].isna()]
    if m.empty:
        return 0.0, 0
    a = m[col].astype(float)
    b = m[col + "_old"].astype(float)
    ok = (a > 0) & (b > 0)
    if not ok.any():
        return 0.0, 0
    lr = (a[ok] / b[ok]).apply(math.log).clip(-0.7, 0.7)
    return float(lr.mean()), int(ok.sum())


def diff_events(prev, cur, store, ticker):
    ev = []
    if prev.empty:
        return ev
    m = cur.merge(prev, on="variant_id", how="outer", suffixes=("", "_old"), indicator=True)

    def add(r, kind, old="", new=""):
        ev.append({"run_date": TODAY, "store": store, "ticker": ticker, "variant_id": r["variant_id"],
                   "product": r["product"] if isinstance(r["product"], str) else r.get("product_old"),
                   "variant": r["variant"] if isinstance(r.get("variant"), str) else r.get("variant_old", ""),
                   "core": bool(r["core"]) if r["_merge"] != "right_only" else bool(r.get("core_old")),
                   "event": kind, "old": old, "new": new})

    for _, r in m.iterrows():
        if r["_merge"] == "left_only":
            add(r, "new_item", "", r["price"])
            continue
        if r["_merge"] == "right_only":
            add(r, "removed_item", r["price_old"], "")
            continue
        p, po = float(r["price"]), float(r["price_old"])
        md, mdo = pd.notna(r["was_price"]), pd.notna(r["was_price_old"])
        lst = float(r["was_price"]) if md else p              # the "regular" price
        lsto = float(r["was_price_old"]) if mdo else po
        if md == mdo and abs(lst - lsto) > 0.009:
            add(r, "list_up" if lst > lsto else "list_down", lsto, lst)
        elif md == mdo and abs(p - po) > 0.009:
            add(r, "price_up" if p > po else "price_down", po, p)
        if md and not mdo:
            add(r, "markdown_start", po, p)
            if lst > po * 1.01:          # "was $12, now $9" when it sold at $10 yesterday
                add(r, "was_inflated", po, lst)
        elif mdo and not md:
            add(r, "markdown_end", po, p)
            if p > lsto * 1.01:
                add(r, "list_up", lsto, p)
        a, ao = bool(r["available"]), str(r["available_old"]) == "True" or r["available_old"] is True
        if ao and not a:
            add(r, "sold_out")
        elif a and not ao:
            add(r, "restock")
    return ev


# ---------------------------------------------------------------------------
# Wayback Machine backfill: history before day one (first run per store)
# ---------------------------------------------------------------------------
def backfill(name, site, exclude, include, n=12):
    host = site.rstrip("/").split("//")[-1]
    bare = host[4:] if host.startswith("www.") else host
    rows = []
    for h in dict.fromkeys([host, bare, "www." + bare]):
        try:
            j = common.get_json("https://web.archive.org/cdx/search/cdx", timeout=60, params={
                "url": f"{h}/products.json*", "output": "json", "filter": "statuscode:200",
                "from": str(dt.date.today().year - 3), "fl": "timestamp,original", "limit": 3000})
        except Exception:
            continue
        rows += j[1:] if j else []
        time.sleep(1)
    if not rows:
        return pd.DataFrame()
    snaps = pd.DataFrame(rows, columns=["timestamp", "original"])
    # first page of the list only (no page=2, 3...), one copy per month
    snaps = snaps[~snaps["original"].str.contains(r"page=(?:[2-9]|\d\d)", regex=True)]
    snaps["month"] = snaps["timestamp"].str[:6]
    snaps = snaps.sort_values("timestamp").drop_duplicates("month")
    snaps["date"] = pd.to_datetime(snaps["timestamp"], format="%Y%m%d%H%M%S")
    snaps["snapshot_url"] = "https://web.archive.org/web/" + snaps["timestamp"] + "id_/" + snaps["original"]
    if snaps.empty:
        return pd.DataFrame()
    snaps = snaps.iloc[[round(i) for i in pd.Series(range(n)) * (len(snaps) - 1) / max(n - 1, 1)]].drop_duplicates() \
        if len(snaps) > n else snaps
    out, prev, li, ei = [], None, 100.0, 100.0
    for _, s in snaps.iterrows():
        try:
            r = requests.get(s["snapshot_url"], headers=UA, timeout=60)
            df = pd.DataFrame(shopify_rows(r.json().get("products", []), site))
        except Exception:
            continue
        if df.empty:
            continue
        df = mark_core(df, exclude, include)
        df["list_price"] = df[["price", "was_price"]].max(axis=1)
        if prev is not None:
            li *= math.exp(chain(prev, df, "list_price")[0])
            ei *= math.exp(chain(prev, df, "price")[0])
        out.append({"date": s["date"].date().isoformat(), **metrics(df), "list_index": li, "effective_index": ei})
        prev = df[["variant_id", "price", "was_price", "list_price"]]
        time.sleep(2)
    return pd.DataFrame(out)


# ---------------------------------------------------------------------------
# Brand stores
# ---------------------------------------------------------------------------
def run_stores(cfg, log):
    stores = cfg.get("stores") or {}
    exclude = cfg.get("exclude") or ""
    summ, events, status = [], [], []
    os.makedirs(os.path.join(OUT, "latest"), exist_ok=True)
    hist = read("daily_summary.csv")
    backfills_left = int(cfg.get("wayback_backfills_per_run", 4))
    for name, s in stores.items():
        s = {"site": s} if isinstance(s, str) else dict(s)
        ticker = str(s.get("ticker", "private"))
        try:
            df, plat = read_store(s)
        except Exception as e:
            log.append({"step": f"store {name}", "ok": False, "note": str(e)[:220]})
            status.append({"store": name, "ticker": ticker, "error": str(e)[:220]})
            continue
        df = mark_core(df, s.get("exclude", exclude), s.get("include"))
        df["list_price"] = df[["price", "was_price"]].max(axis=1)
        path = os.path.join(OUT, "latest", f"{slug(name)}.csv")
        prev = pd.read_csv(path, dtype={"variant_id": str}) if os.path.exists(path) else pd.DataFrame()
        if len(prev) and prev["run_date"].astype(str).iloc[0] == TODAY:   # re-run today: compare with older copy
            prev = pd.read_csv(path + ".prev", dtype={"variant_id": str}) if os.path.exists(path + ".prev") else pd.DataFrame()
        # How long each item has been sold out
        since = dict(zip(prev["variant_id"], prev.get("soldout_since", pd.Series(dtype=str)))) if len(prev) else {}
        df["soldout_since"] = [None if a else (since.get(v) if isinstance(since.get(v), str) else TODAY)
                               for v, a in zip(df["variant_id"], df["available"])]
        ev = diff_events(prev, df, name, ticker)
        events += ev
        h = hist[hist["store"] == name] if len(hist) else pd.DataFrame()
        h = h[h["run_date"].astype(str) != TODAY] if len(h) else h
        li = float(h.iloc[-1]["list_index"]) if len(h) else 100.0
        ei = float(h.iloc[-1]["effective_index"]) if len(h) else 100.0
        if len(prev):
            li *= math.exp(chain(prev, df, "list_price")[0])
            ei *= math.exp(chain(prev, df, "price")[0])
        row = {"run_date": TODAY, "store": name, "ticker": ticker, "group": s.get("group", ""),
               "role": "peer" if ticker.lower() == "private" or s.get("peer") else "company",
               "platform": plat, "has_markdowns": plat in ("shopify", "woocommerce"), **metrics(df), "list_index": round(li, 3), "effective_index": round(ei, 3)}
        summ.append(row)
        if len(prev):
            os.replace(path, path + ".prev") if prev["run_date"].astype(str).iloc[0] != TODAY else None
        df.insert(0, "run_date", TODAY)
        df.to_csv(path, index=False)
        log.append({"step": f"store {name}", "ok": True, "note": f"{plat}, {len(df)} items"})
        # Wayback history on the first day we see a Shopify store
        wb = os.path.join(OUT, "wayback", f"{slug(name)}.csv")
        if plat == "shopify" and not os.path.exists(wb) and backfills_left > 0 and cfg.get("wayback", True):
            backfills_left -= 1
            try:
                b = backfill(name, s["site"], s.get("exclude", exclude), s.get("include"))
                os.makedirs(os.path.dirname(wb), exist_ok=True)
                (b if len(b) else pd.DataFrame(columns=["date"])).to_csv(wb, index=False)
                log.append({"step": f"wayback {name}", "ok": True, "note": f"{len(b)} old copies"})
            except Exception as e:
                log.append({"step": f"wayback {name}", "ok": False, "note": str(e)[:160]})
    append("daily_summary.csv", pd.DataFrame(summ))
    append("changes.csv", pd.DataFrame(events))
    return status


# ---------------------------------------------------------------------------
# Kroger (official API, free key) and Best Buy (official API, free key)
# ---------------------------------------------------------------------------
def kroger(cfg, log):
    kc = cfg.get("kroger") or {}
    cid, sec = os.environ.get("KROGER_CLIENT_ID"), os.environ.get("KROGER_CLIENT_SECRET")
    if not kc:
        return []
    if not (cid and sec):
        return ["- Waiting on a free Kroger developer key (secrets KROGER_CLIENT_ID + KROGER_CLIENT_SECRET; "
                "steps in RETAIL_PRICES.md). Once added: shelf price, promo price and in-stock level at "
                f"{len(kc.get('zips', []))} real Kroger-family stores, every day."]
    tok = requests.post("https://api.kroger.com/v1/connect/oauth2/token", auth=(cid, sec),
                        data={"grant_type": "client_credentials", "scope": "product.compact"}, timeout=30)
    tok.raise_for_status()
    H = {**UA, "Authorization": f"Bearer {tok.json()['access_token']}", "Accept": "application/json"}
    locs = []
    for z in kc.get("zips", []):
        r = requests.get("https://api.kroger.com/v1/locations", headers=H,
                         params={"filter.zipCode.near": z, "filter.limit": 1}, timeout=30)
        if r.ok and r.json().get("data"):
            d = r.json()["data"][0]
            locs.append((d["locationId"], f"{d.get('chain', '')} {d.get('address', {}).get('city', '')}".strip()))
        time.sleep(0.5)
    rows = []
    for q in kc.get("searches", []):
        for loc, lname in locs:
            for start in (1, 51):
                r = requests.get("https://api.kroger.com/v1/products", headers=H, timeout=30,
                                 params={"filter.term": q["term"], "filter.locationId": loc,
                                         "filter.limit": 50, "filter.start": start})
                if not r.ok:
                    log.append({"step": f"kroger {q['term']}", "ok": False, "note": f"HTTP {r.status_code}"})
                    break
                data = r.json().get("data", [])
                for p in data:
                    it = (p.get("items") or [{}])[0]
                    pr = it.get("price") or {}
                    if not pr.get("regular"):
                        continue
                    rows.append({"run_date": TODAY, "category": q["term"], "location": lname,
                                 "brand": p.get("brand") or "", "product": p.get("description"),
                                 "size": it.get("size"), "regular": pr.get("regular"),
                                 "promo": pr.get("promo") if pr.get("promo") and pr.get("promo") < pr.get("regular") else None,
                                 "stock": (it.get("inventory") or {}).get("stockLevel", "")})
                if len(data) < 50:
                    break
                time.sleep(0.3)
    df = pd.DataFrame(rows)
    if df.empty:
        log.append({"step": "kroger", "ok": False, "note": "no products returned"})
        return ["- Kroger: no products returned."]
    log.append({"step": "kroger", "ok": True, "note": f"{len(df)} shelf rows at {len(locs)} stores"})
    df.to_csv(os.path.join(OUT, "kroger_latest.csv"), index=False)
    watch = {str(b).lower(): t for t, bl in (kc.get("brands") or {}).items() for b in bl}
    df["b"] = df["brand"].str.lower()
    g = df.groupby(["category", "b"]).agg(brand=("brand", "first"), items=("product", "size"),
                                          stores=("location", "nunique"),
                                          promo_pct=("promo", lambda x: x.notna().mean() * 100),
                                          oos_pct=("stock", lambda x: (x == "TEMPORARILY_OUT_OF_STOCK").mean() * 100),
                                          low_pct=("stock", lambda x: (x == "LOW").mean() * 100),
                                          med_price=("regular", "median")).reset_index()
    g["ticker"] = g["b"].map(watch).fillna("")
    g.insert(0, "run_date", TODAY)
    g = g.rename(columns={"category": "store"})       # 'store' column lets append() replace today's rows
    append("kroger_daily.csv", g.drop(columns="b"))
    L = [f"Kroger-family shelves today ({len(locs)} stores: {', '.join(n for _, n in locs)}):", "",
         "| Category | Brand | Ticker | Items | On promo | Out of stock | Low stock | Median shelf price |",
         "|---|---|---|---:|---:|---:|---:|---:|"]
    for _, r in g.sort_values(["store", "items"], ascending=[True, False]).groupby("store").head(8).iterrows():
        L.append(f"| {r['store']} | {r['brand']} | {r['ticker']} | {r['items']} | {r['promo_pct']:.0f}% | "
                 f"{r['oos_pct']:.0f}% | {r['low_pct']:.0f}% | ${r['med_price']:.2f} |")
    hist = read("kroger_daily.csv")
    for _, r in g[g["ticker"] != ""].iterrows():
        h = hist[(hist["store"] == r["store"]) & (hist["brand"].str.lower() == r["b"])]
        old = h[pd.to_datetime(h["run_date"]) <= pd.Timestamp(TODAY) - pd.Timedelta(days=7)]
        if len(old):
            o = old.iloc[-1]
            if r["promo_pct"] - o["promo_pct"] >= 15:
                L.append(f"- Kroger promo jump ({r['ticker']}): {r['brand']} on promo on {r['promo_pct']:.0f}% of shelf items vs {o['promo_pct']:.0f}% a week ago.")
            if r["oos_pct"] - o["oos_pct"] >= 10:
                L.append(f"- Kroger out-of-stock jump ({r['ticker']}): {r['brand']} out of stock on {r['oos_pct']:.0f}% of shelf items vs {o['oos_pct']:.0f}% a week ago.")
        # private label gap: same category, store brands
        pl = g[(g["store"] == r["store"]) & g["b"].isin([x.lower() for x in kc.get("store_brands", [])])]
        if len(pl):
            gap = (r["med_price"] / pl["med_price"].median() - 1) * 100
            L.append(f"- Store-brand price gap ({r['ticker']}): {r['brand']} {r['store']} median ${r['med_price']:.2f} "
                     f"vs Kroger's own brands ${pl['med_price'].median():.2f} ({gap:+.0f}%).")
    return L


def bestbuy(cfg, log):
    bc = cfg.get("bestbuy") or {}
    key = os.environ.get("BESTBUY_API_KEY")
    if not bc:
        return []
    if not key:
        return ["- Waiting on a free Best Buy developer key (secret BESTBUY_API_KEY; steps in RETAIL_PRICES.md). "
                f"Once added: price, sale and online sold-out flags for {', '.join(bc.get('manufacturers', {}))}."]
    rows = []
    for t, mf in (bc.get("manufacturers") or {}).items():
        for page in range(1, 6):
            r = requests.get(f"https://api.bestbuy.com/v1/products(manufacturer={mf}&active=true)", headers=UA, timeout=30,
                             params={"apiKey": key, "format": "json", "pageSize": 100, "page": page,
                                     "show": "sku,name,regularPrice,salePrice,onSale,onlineAvailability,orderable"})
            if not r.ok:
                log.append({"step": f"bestbuy {t}", "ok": False, "note": f"HTTP {r.status_code}"})
                break
            j = r.json()
            for p in j.get("products", []):
                rows.append({"ticker": t, **p})
            if page >= j.get("totalPages", 1):
                break
            time.sleep(0.4)
    df = pd.DataFrame(rows)
    if df.empty:
        return ["- Best Buy: no products returned."]
    log.append({"step": "bestbuy", "ok": True, "note": f"{len(df)} products"})
    df["disc"] = (1 - df["salePrice"] / df["regularPrice"]).where(df["onSale"].astype(bool)) * 100
    g = df.groupby("ticker").agg(items=("sku", "size"), on_sale_pct=("onSale", lambda x: x.astype(bool).mean() * 100),
                                 avg_discount=("disc", "mean"),
                                 soldout_online_pct=("onlineAvailability", lambda x: (~x.astype(bool)).mean() * 100)).reset_index()
    g.insert(0, "run_date", TODAY)
    append("bestbuy_daily.csv", g.rename(columns={"ticker": "store"}).assign(ticker=g["ticker"]))
    L = ["| Ticker | Items at Best Buy | On sale | Avg discount when on sale | Sold out online |", "|---|---:|---:|---:|---:|"]
    for _, r in g.iterrows():
        L.append(f"| {r['ticker']} | {r['items']} | {r['on_sale_pct']:.0f}% | {f0(r['avg_discount'])}% | {r['soldout_online_pct']:.0f}% |")
    return L


# ---------------------------------------------------------------------------
# The report
# ---------------------------------------------------------------------------
def ago(h, days):
    """The row from about `days` ago (closest on or before), else None."""
    d = h[pd.to_datetime(h["run_date"]) <= pd.Timestamp(TODAY) - pd.Timedelta(days=days)]
    return d.iloc[-1] if len(d) else None


def flags_and_table(cfg):
    hist = read("daily_summary.csv")
    ch = read("changes.csv")
    if hist.empty:
        return [], []
    hist = hist.sort_values("run_date")
    today = hist[hist["run_date"].astype(str) == TODAY]
    wk = ch[pd.to_datetime(ch["run_date"]) > pd.Timestamp(TODAY) - pd.Timedelta(days=7)] if len(ch) else ch
    if len(wk) and "core" in wk.columns:
        wk = wk[wk["core"].astype(str) == "True"]
    th = cfg.get("thresholds") or {}
    F, T = [], []
    # Product pages (schema.org) show today's price but not the "was" price, so those stores
    # can't say what's marked down: they're left out of markdown comparisons.
    if "has_markdowns" not in today.columns:
        today = today.assign(has_markdowns=today["platform"].isin(["shopify", "woocommerce"]))
    md_ok = today["has_markdowns"].astype(str) == "True"
    T += ["| Store | Ticker | Group | Core items | Marked down | Avg markdown | Sold out | List price, 30d | "
          "Price paid, 30d | Markdowns vs 7d ago |",
          "|---|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for _, r in today.sort_values(["group", "role", "store"]).iterrows():
        h = hist[hist["store"] == r["store"]]
        w, m = ago(h, 7), ago(h, 30)
        base = m if m is not None else h.iloc[0]
        lchg = (r["list_index"] / base["list_index"] - 1) * 100
        echg = (r["effective_index"] / base["effective_index"] - 1) * 100
        since = "" if m is not None else f" (since {base['run_date']})"
        dmd = r["markdown_pct"] - w["markdown_pct"] if w is not None else None
        tick = r["ticker"] if r["role"] == "company" else f"peer ({r['ticker']})" if r["ticker"] != "private" else "private peer"
        known = str(r["has_markdowns"]) == "True"
        mdp, mdd = (f"{r['markdown_pct']:.0f}%", f"{r['markdown_depth_pct']:.0f}%") if known else ("n/a", "n/a")
        if not known:
            dmd = None
        T.append(f"| {r['store']} | {tick} | {r['group']} | {int(r['items'])} | {mdp} | "
                 f"{mdd} | {r['soldout_pct']:.0f}% | {lchg:+.1f}%{since} | {echg:+.1f}%{since} | "
                 f"{f0(dmd, 0, True)} pts |")
        who = f"**{r['store']}** ({r['ticker']})" if r["role"] == "company" else f"**{r['store']}** (private peer)"
        e = wk[wk["store"] == r["store"]] if len(wk) else pd.DataFrame()
        # 1. list price increases = pricing power
        up = e[e["event"] == "list_up"] if len(e) else e
        if len(up) >= max(3, th.get("list_up_share", 0.1) * r["items"]):
            avg = ((up["new"].astype(float) / up["old"].astype(float) - 1) * 100).mean()
            F.append(f"- {who}: list prices raised on {len(up)} core items this week (avg {avg:+.0f}%).")
        dn = e[e["event"] == "list_down"] if len(e) else e
        if len(dn) >= max(3, th.get("list_up_share", 0.1) * r["items"]):
            avg = ((dn["new"].astype(float) / dn["old"].astype(float) - 1) * 100).mean()
            F.append(f"- {who}: list prices CUT on {len(dn)} core items this week (avg {avg:+.0f}%).")
        wi = e[e["event"] == "was_inflated"] if len(e) else e
        if len(wi) >= 3:
            F.append(f"- {who}: {len(wi)} new markdowns show a \"was\" price ABOVE what the item sold for the day before "
                     "(the discount looks bigger than it is).")
        # 2. markdowns
        if dmd is not None and dmd >= th.get("markdown_jump_pts", 10):
            F.append(f"- {who}: markdowns jumped to {r['markdown_pct']:.0f}% of core items from {w['markdown_pct']:.0f}% a week ago "
                     f"(avg markdown {r['markdown_depth_pct']:.0f}%).")
        if dmd is not None and dmd <= -th.get("markdown_jump_pts", 10):
            F.append(f"- {who}: markdowns pulled back to {r['markdown_pct']:.0f}% of core items from {w['markdown_pct']:.0f}% a week ago.")
        peers = today[(today["group"] == r["group"]) & (today["store"] != r["store"]) & md_ok]
        pm = peers["markdown_pct"].median() if len(peers) >= 2 else None
        if r["role"] == "company" and known and pm is not None and r["markdown_pct"] - pm >= th.get("vs_peers_pts", 15):
            F.append(f"- {who}: discounting more than peers: {r['markdown_pct']:.0f}% of core items marked down vs a "
                     f"{pm:.0f}% median for {len(peers)} {r['group']} peers ({', '.join(peers['store'])}).")
        # 3. stock-outs
        dso = r["soldout_pct"] - w["soldout_pct"] if w is not None else None
        if dso is not None and dso >= th.get("soldout_jump_pts", 10):
            F.append(f"- {who}: sold-outs jumped to {r['soldout_pct']:.0f}% of core items from {w['soldout_pct']:.0f}% a week ago.")
        lat = os.path.join(OUT, "latest", f"{slug(r['store'])}.csv")
        if os.path.exists(lat):
            d = pd.read_csv(lat)
            d = d[(d["core"].astype(str) == "True") & d["soldout_since"].notna()]
            first = str(hist[hist["store"] == r["store"]]["run_date"].min())
            long_ = d[pd.to_datetime(d["soldout_since"]) <= pd.Timestamp(TODAY) - pd.Timedelta(days=th.get("long_soldout_days", 14))]
            if len(long_):
                names = "; ".join(long_["product"].astype(str).unique()[:5])
                F.append(f"- {who}: {len(long_)} core items sold out for {th.get('long_soldout_days', 14)}+ days: {names}.")
            elif len(d) and first == TODAY:
                pass
        # 4. range changes
        gone = e[e["event"] == "removed_item"] if len(e) else e
        if len(gone) >= max(3, 0.1 * r["items"]):
            F.append(f"- {who}: {len(gone)} core items removed from the store this week: "
                     + "; ".join(gone["product"].astype(str).unique()[:5]) + ".")
        new = e[e["event"] == "new_item"] if len(e) else e
        if len(new) >= 3:
            F.append(f"- {who}: {len(new)} new core items launched this week: " + "; ".join(new["product"].astype(str).unique()[:5]) + ".")
    return F, T


def wayback_lines():
    L = []
    folder = os.path.join(OUT, "wayback")
    if not os.path.isdir(folder):
        return L
    for f in sorted(os.listdir(folder)):
        b = pd.read_csv(os.path.join(folder, f))
        if len(b) < 2 or "markdown_pct" not in b.columns:
            continue
        a, z = b.iloc[0], b.iloc[-1]
        L.append(f"- {f[:-4]}: {a['date']} -> {z['date']} ({len(b)} saved copies): marked down {a['markdown_pct']:.0f}% -> "
                 f"{z['markdown_pct']:.0f}%, sold out {a['soldout_pct']:.0f}% -> {z['soldout_pct']:.0f}%, "
                 f"list prices {z['list_index'] - 100:+.0f}% on the same items.")
    return L


def main():
    cfg = load()
    os.makedirs(OUT, exist_ok=True)
    log = []
    status = []
    try:
        status = run_stores(cfg, log)
    except Exception as e:
        traceback.print_exc()
        log.append({"step": "stores", "ok": False, "note": str(e)[:200]})
    F, T = flags_and_table(cfg)
    first = read("daily_summary.csv")
    days = first["run_date"].nunique() if len(first) else 0
    L = [f"# Retail prices and stock-outs: {TODAY}\n",
         "Daily prices, markdowns (\"was $X\") and sold-out flags on brand online stores and retailer APIs, "
         "compared with yesterday, a week ago, 30 days ago and with peers. "
         f"History: {days} day(s) of daily data so far.\n",
         "## What moved\n"]
    L += F or ["- Nothing crossed a threshold today." + (" (Changes start showing after the second daily run.)" if days < 2 else "")]
    L += ["", "## Scoreboard (core items only: merch, gift cards and bundles left out)\n"]
    L += T or ["- No store data yet."]
    L.append("\n_List price = the \"regular\" price (pricing power). Price paid = after markdowns (promotion). "
             "Both are averages over the same items, so new or dropped items don't distort them._")
    wb = wayback_lines()
    if wb:
        L += ["", "## Longer history from the Wayback Machine (first page of each store's product list)\n"] + wb
    L += ["", "## Kroger shelves (official API)\n"]
    try:
        L += kroger(cfg, log) or ["- Off on purpose: Kroger's rules ban saving its prices as a history (see RETAIL_PRICES.md)."]
    except Exception as e:
        traceback.print_exc()
        log.append({"step": "kroger", "ok": False, "note": str(e)[:200]})
        L.append(f"- Kroger failed today: {str(e)[:150]}")
    L += ["", "## Best Buy (official API)\n"]
    try:
        L += bestbuy(cfg, log) or ["- Off on purpose: Best Buy's rules ban keeping its data over 72 hours (see RETAIL_PRICES.md)."]
    except Exception as e:
        traceback.print_exc()
        log.append({"step": "bestbuy", "ok": False, "note": str(e)[:200]})
        L.append(f"- Best Buy failed today: {str(e)[:150]}")
    if status:
        L += ["", "## Stores we could not read\n"]
        L += [f"- {s['store']} ({s['ticker']}): {s['error']}" for s in status]
    ok = sum(1 for l in log if l["ok"])
    bad = [l for l in log if not l["ok"]]
    L += ["", "## Run status\n", f"{ok} steps worked, {len(bad)} failed."]
    md = "\n".join(L) + "\n"
    with open(os.path.join(OUT, "LATEST.md"), "w") as f:
        f.write(md)
    print(md)
    print("\n".join(f"{l['step']}: {'ok' if l['ok'] else 'FAILED'} {l['note']}" for l in log))
    if log and not any(l["ok"] for l in log):
        sys.exit(1)


if __name__ == "__main__":
    main()
