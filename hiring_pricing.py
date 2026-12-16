"""
hiring_pricing.py: weekly hiring tracker + pricing page tracker.

WHAT IT DOES, in plain words
    HIRING. Companies hire before they grow and freeze hiring before bad news. Each week, for
    every company with a "jobs:" line (watchlist.yaml + hiring_pricing.yaml), it counts open
    job postings from the company's careers site (Greenhouse, Lever, Ashby: free public feeds),
    and compares with 4 and 12 weeks ago: total openings, new vs removed postings, the mix by
    department (e.g. sales shrinking while engineering grows), and keyword hits in titles.
    Workday careers sites often block GitHub's computers; those are tried once, politely, and
    reported as blocked rather than forced.

    PRICING. Two kinds of source:
      * Online stores on Shopify (e.g. vitacoco.com). Their public product list gives every
        product's price, its "was" price (a discount) and whether it's sold out. Signals:
        price increases (pricing power), more products on discount (weak demand), sold-outs.
      * Any web page (pricing, coverage, news). Saves the text, pulls every $ price and, when
        the page changes, lists the sentences added and removed. On the first run it also
        reads old copies from the Wayback Machine so you start with price history.

OUTPUT (data/hiring_pricing/)
    LATEST.md             weekly summary (goes in the Monday digest email)
    jobs_history.csv      open jobs per company per week
    jobs_departments.csv  openings by department per week
    jobs/<TICKER>.csv     this week's list of postings (used to spot new / removed ones)
    store_prices.csv      every Shopify product price, discount and stock flag, per week
    pages.csv             per page per week: size, prices found, keyword counts, changed?
    pages/<slug>/<date>.txt  a copy of the page text each time it changes
    wayback/<slug>.csv    the page's price history from the Wayback Machine (first run)

Free: runs on GitHub Actions every Monday (.github/workflows/hiring_pricing.yml), no Claude
credits, no keys. On your own computer:  python hiring_pricing.py
"""
import datetime as dt
import difflib
import hashlib
import os
import re
import sys
import time
import traceback

import pandas as pd
import requests
import yaml

from altdata import common, jobs, wayback

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "hiring_pricing")
TODAY = dt.date.today().isoformat()
PRICE = re.compile(r"\$\s?(\d{1,5}(?:,\d{3})*(?:\.\d{2})?)(?![\d])")


def load():
    with open(os.path.join(ROOT, "hiring_pricing.yaml")) as f:
        cfg = yaml.safe_load(f) or {}
    with open(os.path.join(ROOT, "watchlist.yaml")) as f:
        wl = yaml.safe_load(f) or {}
    jb = {}
    pages = {str(k).upper(): list(v or []) for k, v in (cfg.get("pages") or {}).items()}
    for c in wl.get("companies") or []:
        t = str(c.get("ticker", "")).upper()
        if c.get("jobs"):
            jb[t] = c["jobs"]
        for p in c.get("pages") or []:
            p = {"url": p} if isinstance(p, str) else p
            pages.setdefault(t, [])
            if p["url"] not in [x["url"] if isinstance(x, dict) else x for x in pages[t]]:
                pages[t].append(p)
    for t, v in (cfg.get("extra_jobs") or {}).items():
        jb[str(t).upper()] = v
    shop = {str(k).upper(): v for k, v in (cfg.get("shopify") or {}).items()}
    return cfg, jb, pages, shop


def read(name, **kw):
    p = os.path.join(OUT, name)
    if os.path.exists(p) and os.path.getsize(p) > 0:
        return pd.read_csv(p, **kw)
    return pd.DataFrame()


def append(name, df, replace_today=True):
    if df is None or df.empty:
        return
    old = read(name)
    if replace_today and len(old) and "run_date" in old.columns:
        old = old[old["run_date"].astype(str) != TODAY]
    pd.concat([old, df], ignore_index=True).to_csv(os.path.join(OUT, name), index=False)


def slug(url):
    return re.sub(r"[^a-z0-9]+", "_", url.lower().split("//")[-1])[:80].strip("_")


def pct(a, b):
    return None if not b else (a / b - 1) * 100


def fpct(x):
    return "n/a" if x is None or pd.isna(x) else f"{x:+.0f}%"


# ---------------------------------------------------------------------------
# Hiring
# ---------------------------------------------------------------------------
def fetch_jobs(cfg):
    cfg = {"board": cfg} if isinstance(cfg, str) else cfg
    if cfg.get("workday"):
        try:
            return jobs.workday(cfg["workday"]), "workday"
        except Exception as e:
            if "429" in str(e) or "403" in str(e):
                raise RuntimeError("Workday blocks GitHub's computers (answered " +
                                   ("429" if "429" in str(e) else "403") + "); not forced. "
                                   "Run `python hiring_pricing.py` on your Mac to fill this in.")
            raise
    df = jobs.find_board(cfg["board"])
    if df.empty:
        raise RuntimeError(f"no Greenhouse/Lever/Ashby board called '{cfg['board']}'")
    return df, df["source"].iloc[0]


def seed_history(t):
    """Use the weekly watcher's older job counts (data/<TICKER>/jobs_total.csv) as history."""
    p = os.path.join(ROOT, "data", t, "jobs_total.csv")
    if not os.path.exists(p):
        return pd.DataFrame()
    d = pd.read_csv(p)
    return pd.DataFrame({"run_date": d["run_date"], "ticker": t, "source": d.get("source"), "open_jobs": d["open_jobs"]})


def hiring(jb, kw, log):
    out = []
    for t, c in jb.items():
        try:
            df, src = fetch_jobs(c)
        except Exception as e:
            log.append({"step": f"jobs {t}", "ok": False, "note": str(e)[:220]})
            out.append({"ticker": t, "error": str(e)[:220]})
            continue
        path = os.path.join(OUT, "jobs", f"{t}.csv")
        prev = pd.read_csv(path) if os.path.exists(path) else pd.DataFrame()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        df.to_csv(path, index=False)
        key = lambda d: set((d["title"].astype(str) + " | " + d["location"].astype(str)).tolist()) if len(d) else set()
        new, gone = (key(df) - key(prev), key(prev) - key(df)) if len(prev) else (set(), set())
        hist = read("jobs_history.csv")
        if hist.empty or not (hist["ticker"] == t).any():
            hist = pd.concat([hist, seed_history(t)], ignore_index=True)
            if len(hist):
                hist[hist["run_date"].astype(str) != TODAY].to_csv(os.path.join(OUT, "jobs_history.csv"), index=False)
        append("jobs_history.csv", pd.DataFrame([{"run_date": TODAY, "ticker": t, "source": src, "open_jobs": len(df),
                                                  "new_postings": len(new) if len(prev) else None,
                                                  "removed_postings": len(gone) if len(prev) else None}]))
        dep = jobs.summarize(df, top=200)
        if len(dep):
            dep.insert(0, "ticker", t)
            dep.insert(0, "run_date", TODAY)
            depo = read("jobs_departments.csv")
            if len(depo):
                depo = depo[~((depo["run_date"].astype(str) == TODAY) & (depo["ticker"] == t))]
            pd.concat([depo, dep], ignore_index=True).to_csv(os.path.join(OUT, "jobs_departments.csv"), index=False)
        hits = {k: int(df["title"].str.contains(rf"\b{re.escape(k)}\b", case=False, na=False).sum()) for k in kw}
        out.append({"ticker": t, "source": src, "open": len(df), "new": sorted(new), "gone": sorted(gone),
                    "first": prev.empty, "hits": {k: v for k, v in hits.items() if v}})
        log.append({"step": f"jobs {t}", "ok": True, "note": f"{len(df)} open"})
        time.sleep(1)
    return out


def hiring_section(res):
    L = ["## Hiring\n"]
    hist = read("jobs_history.csv")
    deps = read("jobs_departments.csv")
    for r in res:
        t = r["ticker"]
        if "error" in r:
            L.append(f"- **{t}**: {r['error']}")
            continue
        h = hist[hist["ticker"] == t].copy() if len(hist) else pd.DataFrame()
        line = f"- **{t}**: {r['open']} open jobs ({r['source']})"
        if len(h):
            h["d"] = pd.to_datetime(h["run_date"])
            for wk in (4, 12):
                old = h[h["d"] <= pd.Timestamp(TODAY) - pd.Timedelta(weeks=wk)]
                if len(old):
                    o = old.iloc[-1]["open_jobs"]
                    line += f"; {fpct(pct(r['open'], o))} vs {wk} weeks ago ({int(o)})"
        if not r["first"]:
            line += f"; {len(r['new'])} new and {len(r['gone'])} removed this week"
        else:
            line += "; first snapshot of individual postings (new/removed starts next week)"
        L.append(line + ".")
        if len(h) >= 2 and r["open"] <= 0.75 * h.iloc[:-1]["open_jobs"].max():
            L.append(f"  - **Possible hiring freeze:** openings are {fpct(pct(r['open'], h.iloc[:-1]['open_jobs'].max()))} "
                     "below their recent high.")
        if len(deps):
            d = deps[deps["ticker"] == t]
            dates = sorted(d["run_date"].astype(str).unique())
            if len(dates) >= 2:
                a = d[d["run_date"].astype(str) == dates[-1]].set_index("department")["openings"]
                b = d[d["run_date"].astype(str) == dates[0]].set_index("department")["openings"]
                ch = (a.reindex(a.index.union(b.index), fill_value=0) - b.reindex(a.index.union(b.index), fill_value=0))
                ch = ch[ch != 0].sort_values()
                if len(ch):
                    moves = list(ch.head(2).items()) + list(ch.tail(2).items())
                    moves = list(dict(moves).items())
                    L.append(f"  - Department moves since {dates[0]}: " + "; ".join(f"{k} {v:+d}" for k, v in moves))
        for label, items in (("New", r["new"]), ("Removed", r["gone"])):
            if items:
                L.append(f"  - {label}: " + "; ".join(i.split(" | ")[0] for i in items[:6])
                         + (f" (+{len(items) - 6} more)" if len(items) > 6 else ""))
        if r["hits"]:
            L.append("  - Title keywords: " + ", ".join(f"{k} {v}" for k, v in r["hits"].items()))
    return L


# ---------------------------------------------------------------------------
# Shopify stores
# ---------------------------------------------------------------------------
def shopify(site):
    rows, page = [], 1
    while page <= 20:
        r = requests.get(site.rstrip("/") + "/products.json", params={"limit": 250, "page": page},
                         headers={"User-Agent": common.user_agent()}, timeout=45)
        r.raise_for_status()
        prods = r.json().get("products", [])
        if not prods:
            break
        for p in prods:
            for v in p.get("variants", []):
                price = float(v.get("price") or 0)
                was = float(v["compare_at_price"]) if v.get("compare_at_price") else None
                rows.append({"product": p.get("title"), "type": p.get("product_type"),
                             "variant": v.get("title"), "sku": v.get("sku"), "variant_id": v.get("id"),
                             "price": price, "was_price": was if was and was > price else None,
                             "available": bool(v.get("available"))})
        page += 1
        time.sleep(1)
    return pd.DataFrame(rows)


def stores(shop, log):
    L = []
    for t, site in shop.items():
        try:
            df = shopify(site)
        except Exception as e:
            log.append({"step": f"store {t}", "ok": False, "note": str(e)[:200]})
            L.append(f"- **{t}** ({site}): failed ({str(e)[:120]})")
            continue
        log.append({"step": f"store {t}", "ok": True, "note": f"{len(df)} variants"})
        old = read("store_prices.csv")
        prev = pd.DataFrame()
        if len(old):
            o = old[(old["ticker"] == t) & (old["run_date"].astype(str) != TODAY)]
            if len(o):
                prev = o[o["run_date"] == o["run_date"].max()]
        df.insert(0, "ticker", t)
        df.insert(0, "run_date", TODAY)
        if len(old):
            old = old[~((old["run_date"].astype(str) == TODAY) & (old["ticker"] == t))]
        pd.concat([old, df], ignore_index=True).to_csv(os.path.join(OUT, "store_prices.csv"), index=False)
        disc = df["was_price"].notna().mean() * 100 if len(df) else 0
        sold = (~df["available"]).mean() * 100 if len(df) else 0
        line = (f"- **{t}** ({site}): {df['product'].nunique()} products / {len(df)} variants; "
                f"{disc:.0f}% on discount; {sold:.0f}% sold out")
        if len(prev):
            pd_ = prev["was_price"].notna().mean() * 100
            ps_ = (prev["available"].astype(str) == "False").mean() * 100
            line += f" (last time {pd_:.0f}% / {ps_:.0f}%)"
            m = df.merge(prev[["variant_id", "price", "available"]], on="variant_id", how="outer",
                         suffixes=("", "_old"), indicator=True)
            ch = m[(m["_merge"] == "both") & (m["price"] != m["price_old"])]
            L.append(line + ".")
            for _, r in ch.head(8).iterrows():
                L.append(f"  - Price change: {r['product']} ({r['variant']}) ${r['price_old']:.2f} -> ${r['price']:.2f} "
                         f"({fpct(pct(r['price'], r['price_old']))})")
            added = m[m["_merge"] == "left_only"]["product"].dropna().unique()
            gone = m[m["_merge"] == "right_only"]["variant_id"].dropna()
            if len(added):
                L.append("  - New products: " + "; ".join(added[:6]))
            if len(gone):
                names = prev[prev["variant_id"].isin(gone)]["product"].unique()
                L.append("  - Removed products: " + "; ".join(names[:6]))
            if ch.empty and not len(added) and not len(gone):
                L.append("  - No price or product changes since last time.")
        else:
            L.append(line + ". First snapshot; changes show from next week.")
            top = df[df["type"].fillna("").str.len() > 0]
            core = df.sort_values("price", ascending=False).drop_duplicates("product").head(5)
            L.append("  - Sample prices: " + "; ".join(f"{r['product']} ${r['price']:.2f}" for _, r in core.iterrows()))
    return L


# ---------------------------------------------------------------------------
# Web pages
# ---------------------------------------------------------------------------
def page_text(url, css=None):
    from bs4 import BeautifulSoup
    html = common.get(url, headers={"Accept": "text/html"}, timeout=45).text
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "template", "svg"]):
        tag.decompose()
    nodes = soup.select(css) if css else [soup]
    return "\n".join(" ".join(n.get_text(" ").split()) for n in nodes)


def sentences(text):
    parts = re.split(r"(?<=[.!?])\s+|\n", text)
    return [p.strip() for p in parts if len(p.strip()) > 25]


def prices_in(text):
    return sorted({float(x.replace(",", "")) for x in PRICE.findall(text) if float(x.replace(",", "")) >= 0.5})


def pages(pg, log):
    L = []
    old = read("pages.csv")
    rows = []
    for t, plist in pg.items():
        for p in plist:
            p = {"url": p} if isinstance(p, str) else p
            url = p["url"]
            s = slug(url)
            folder = os.path.join(OUT, "pages", s)
            try:
                text = page_text(url, p.get("css"))
            except Exception as e:
                log.append({"step": f"page {url}", "ok": False, "note": str(e)[:200]})
                L.append(f"- **{t}** {url}: failed ({str(e)[:100]})")
                continue
            log.append({"step": f"page {url}", "ok": True, "note": ""})
            h = hashlib.sha1(text.encode()).hexdigest()[:12]
            pr = prices_in(text)
            row = {"run_date": TODAY, "ticker": t, "url": url, "chars": len(text), "text_hash": h,
                   "prices": ", ".join(f"{x:g}" for x in pr[:30]) or None}
            for k in p.get("keywords", []):
                row[f"count: {k}"] = text.lower().count(str(k).lower())
            prev = old[(old["url"] == url) & (old["run_date"].astype(str) != TODAY)].tail(1) if len(old) else pd.DataFrame()
            changed = prev.empty or prev.iloc[0]["text_hash"] != h
            row["changed"] = bool(changed)
            rows.append(row)
            os.makedirs(folder, exist_ok=True)
            earlier = sorted(f for f in os.listdir(folder) if f.endswith(".txt") and not f.startswith(TODAY))
            if changed:
                with open(os.path.join(folder, f"{TODAY}.txt"), "w") as fh:
                    fh.write(text)
            if prev.empty:
                L.append(f"- **{t}** {url}: first snapshot ({len(text):,} characters"
                         + (f"; prices ${', $'.join(row['prices'].split(', ')[:8])}" if row["prices"] else "") + ").")
                L += backfill(url, s, p.get("css"), log)
            elif not changed:
                L.append(f"- **{t}** {url}: unchanged.")
            else:
                L.append(f"- **{t}** {url}: **CHANGED**"
                         + (f"; prices were [{prev.iloc[0]['prices']}] now [{row['prices']}]"
                            if str(prev.iloc[0]["prices"]) != str(row["prices"]) else "") + ".")
                if earlier:
                    before = open(os.path.join(folder, earlier[-1])).read()
                    a, b = sentences(before), sentences(text)
                    diff = list(difflib.ndiff(a, b))
                    add = [d[2:] for d in diff if d.startswith("+ ")]
                    rem = [d[2:] for d in diff if d.startswith("- ")]
                    for lab, items in (("Added", add), ("Removed", rem)):
                        for x in items[:4]:
                            L.append(f"  - {lab}: \"{x[:200]}\"")
            time.sleep(1)
    append("pages.csv", pd.DataFrame(rows))
    return L


def backfill(url, s, css, log):
    """First run only: price history from the Wayback Machine's monthly copies."""
    p = os.path.join(OUT, "wayback", f"{s}.csv")
    if os.path.exists(p):
        return []
    try:
        df = wayback.track(url, start_year=dt.date.today().year - 3, css=css, max_snapshots=24)
    except Exception as e:
        log.append({"step": f"wayback {url}", "ok": False, "note": str(e)[:200]})
        return [f"  - Wayback history: failed ({str(e)[:100]})"]
    os.makedirs(os.path.dirname(p), exist_ok=True)
    df.to_csv(p, index=False)
    log.append({"step": f"wayback {url}", "ok": True, "note": f"{len(df)} snapshots"})
    if df.empty or "prices" not in df.columns:
        return ["  - Wayback history: no saved copies found."]
    d = df.dropna(subset=["prices"])
    if d.empty:
        return [f"  - Wayback history: {len(df)} old copies, no $ prices on them."]
    first, last = d.iloc[0], d.iloc[-1]
    return [f"  - Wayback history: {len(df)} old copies; prices on {pd.Timestamp(first['date']).date()}: "
            f"[{first['prices']}], on {pd.Timestamp(last['date']).date()}: [{last['prices']}] (full list in wayback/{s}.csv)"]


def main():
    cfg, jb, pg, shop = load()
    os.makedirs(OUT, exist_ok=True)
    log = []
    L = [f"# Hiring and pricing pages: {TODAY}\n",
         "Open jobs by company (freezes, department shifts), online-store prices and discounts, "
         "and changes on pricing pages.\n"]
    try:
        L += hiring_section(hiring(jb, cfg.get("title_keywords") or [], log))
    except Exception as e:
        traceback.print_exc()
        log.append({"step": "hiring", "ok": False, "note": str(e)[:200]})
    L.append("\n## Online store prices\n")
    try:
        L += stores(shop, log) or ["- None set up (add a shopify: entry in hiring_pricing.yaml)."]
    except Exception as e:
        traceback.print_exc()
        log.append({"step": "stores", "ok": False, "note": str(e)[:200]})
    L.append("\n## Pricing and info pages\n")
    try:
        L += pages(pg, log) or ["- None set up."]
    except Exception as e:
        traceback.print_exc()
        log.append({"step": "pages", "ok": False, "note": str(e)[:200]})
    ok = sum(1 for l in log if l["ok"])
    bad = [l for l in log if not l["ok"]]
    L.append("\n## Run status\n")
    L.append(f"{ok} steps worked, {len(bad)} failed." + "".join(f"\n- {b['step']}: {b['note']}" for b in bad))
    md = "\n".join(L) + "\n"
    with open(os.path.join(OUT, "LATEST.md"), "w") as f:
        f.write(md)
    print(md)
    if log and all(not l["ok"] for l in log):
        sys.exit(1)


if __name__ == "__main__":
    main()
