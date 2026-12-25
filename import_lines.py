"""
import_lines.py: FDA import shipments tracker (free "bill of lading" data for FDA-regulated goods).

What it does, in plain English:
  1. The FDA publishes every import line it reviews (food, drugs, devices, cosmetics) in one
     big file per month: foreign maker's legal name + country, product, port, dates, the
     customs broker who filed it, and what FDA decided (released, held, refused).
     List of files: https://datadashboard.fda.gov/oii/cd/imports-shipment-details.htm
  2. For each monthly file we don't have yet, it downloads it (500-800 MB, ~15 min), reads it
     row by row, and keeps only small summaries in the repo:
       data/import_lines/months/<YYYY-MM>/watch.csv   lines for your names' makers + products
       data/import_lines/months/<YYYY-MM>/makers.csv  the 8,000 biggest makers that month
       data/import_lines/months/<YYYY-MM>/meta.json   weeks covered, rows, FDA decisions seen
  3. Writes data/import_lines/LATEST.md: per name, lines per week vs the prior 3 months and a
     year ago, new or vanished products, held/refused lines, share of the product category;
     a market-wide "biggest movers" screen; and Eurostat EU import data (fresher mirror data).

Run modes (the GitHub workflow uses all three):
  python import_lines.py --plan            prints the months still to fetch (JSON list)
  python import_lines.py --month 2026-11   fetches and summarises one month
  python import_lines.py --report          builds LATEST.md from what's saved

Counts are ENTRY LINES, not dollars or kilos: a volume proxy. No key, no Claude credits.
"""
import collections
import csv
import io
import json
import os
import re
import sys
import tempfile
import time
import zipfile

import pandas as pd
import requests
import yaml

from altdata import common

OUT = "data/import_lines"
BASE = "https://datadashboard.fda.gov"
INDEX = BASE + "/content/sdata/shipment-data.json"
UA = {"User-Agent": "altdata-watchers/1.0 (free student research tracker; weekly; github.com)"}


def load():
    with open("import_lines.yaml") as f:
        return yaml.safe_load(f)


# ----------------------------------------------------------------------------- step 1: plan
def available():
    """{'2026-11': url, ...} for every monthly file the FDA lists, newest first."""
    j = requests.get(INDEX, headers=UA, timeout=60).json()
    out = {}
    for y in j["data"]:
        for m in y["months"]:
            out[f"{int(y['year'])}-{int(m['id']):02d}"] = BASE + m["url"]
    return dict(sorted(out.items(), reverse=True))


def have():
    d = f"{OUT}/months"
    return {m for m in os.listdir(d) if os.path.exists(f"{d}/{m}/meta.json")} if os.path.isdir(d) else set()


def plan(limit=None):
    cfg = load()
    avail = list(available())
    first = not have()
    n = limit or (cfg.get("backfill_months", 13) if first else cfg.get("weekly_new_months", 2))
    window = avail[:max(n, cfg.get("backfill_months", 13))]
    todo = [m for m in window if m not in have()][:n]
    print(json.dumps(todo))
    return todo


# ----------------------------------------------------------------------------- step 2: one month
def compile_rules(cfg):
    rules = []
    for t, w in cfg["watch"].items():
        rx = lambda xs: re.compile("|".join(f"(?:{x})" for x in xs)) if xs else None
        rules.append({"ticker": t, "maker": rx(w.get("makers", [])), "peer": rx(w.get("peers", [])),
                      "product": rx(w.get("products", [])),
                      "pcountries": set(w.get("product_countries", []) or [])})
    return rules


def download(url, path, tries=3):
    for a in range(tries):
        try:
            with requests.get(url, headers=UA, stream=True, timeout=120) as r:
                r.raise_for_status()
                with open(path, "wb") as f:
                    for c in r.iter_content(1 << 20):
                        f.write(c)
            return
        except Exception as e:
            print(f"download try {a + 1} failed: {e}")
            time.sleep(30 * (a + 1))
    raise RuntimeError(f"could not download {url}")


def month(label):
    cfg = load()
    url = available()[label]
    rules = compile_rules(cfg)
    tmp = os.path.join(tempfile.gettempdir(), f"fda-{label}.zip")
    t0 = time.time()
    if not os.path.exists(tmp):
        download(url, tmp)
    print(f"{label}: downloaded {os.path.getsize(tmp) / 1e6:.0f} MB in {time.time() - t0:.0f}s")

    makers = collections.Counter()           # (fei, name, iso) -> lines
    maker_ind = {}                            # (fei, name, iso) -> industry code (first 2 chars)
    watch = collections.Counter()             # (ticker, role, fei, name, iso, origin, pcode, pdesc, disp) -> lines
    dispositions = collections.Counter()
    weeks, rows, first, last = [], 0, None, None
    maker_cache, prod_cache = {}, {}

    z = zipfile.ZipFile(tmp)
    for info in z.infolist():
        if not info.filename.lower().endswith(".csv"):
            continue
        weeks.append(os.path.splitext(os.path.basename(info.filename))[0])
        with z.open(info) as fh:
            rd = csv.reader(io.TextIOWrapper(fh, encoding="latin1", newline=""))
            hdr = next(rd)
            ix = {h.strip(): i for i, h in enumerate(hdr)}
            i_arr, i_sub, i_org = ix["Arrival Date"], ix["Submission Date"], ix["Country Of Origin"]
            i_pc, i_pd, i_fei = ix["Product Code"], ix["Product Code Description"], ix["Manufacturer FEI Number"]
            i_nm, i_iso, i_disp = ix["Manufacturer Legal Name"], ix["Manufacturer ISO Country Code"], ix["Final Disposition Activity Description"]
            for r in rd:
                if len(r) <= i_disp:
                    continue
                rows += 1
                key = (r[i_fei], r[i_nm].strip(), r[i_iso])
                makers[key] += 1
                if key not in maker_ind:
                    maker_ind[key] = r[i_pc][:2]
                disp = r[i_disp].strip()
                dispositions[disp] += 1
                d = r[i_sub][:10]
                if d:
                    first = d if first is None or d < first else first
                    last = d if last is None or d > last else last
                # which of your names does this line belong to? (cached per maker / product)
                mk = maker_cache.get(key)
                if mk is None:
                    up = key[1].upper()
                    mk = [(ru["ticker"], "maker") for ru in rules if ru["maker"] and ru["maker"].search(up)] + \
                         [(ru["ticker"], "peer") for ru in rules if ru["peer"] and ru["peer"].search(up)]
                    maker_cache[key] = mk
                pk = prod_cache.get(r[i_pc])
                if pk is None:
                    up = r[i_pd].upper()
                    pk = [ru for ru in rules if ru["product"] and ru["product"].search(up)]
                    prod_cache[r[i_pc]] = pk
                hits = list(mk)
                for ru in pk:
                    if not ru["pcountries"] or r[i_org] in ru["pcountries"] or r[i_iso] in ru["pcountries"]:
                        hits.append((ru["ticker"], "product"))
                for t, role in set(hits):
                    watch[(t, role, *key, r[i_org], r[i_pc], r[i_pd].strip(), disp)] += 1
        print(f"  {info.filename}: running total {rows:,} rows")
    os.remove(tmp)

    d = f"{OUT}/months/{label}"
    os.makedirs(d, exist_ok=True)
    top = makers.most_common(8000)
    pd.DataFrame([(f, n, i, maker_ind.get((f, n, i), ""), c) for (f, n, i), c in top],
                 columns=["fei", "maker", "iso", "industry", "lines"]).to_csv(f"{d}/makers.csv", index=False)
    pd.DataFrame([(*k, c) for k, c in watch.items()],
                 columns=["ticker", "role", "fei", "maker", "iso", "origin", "pcode", "product", "disposition", "lines"]
                 ).sort_values(["ticker", "role", "lines"], ascending=[True, True, False]).to_csv(f"{d}/watch.csv", index=False)
    meta = {"month": label, "weeks": len(weeks), "week_files": weeks, "rows": rows, "first_date": first,
            "last_date": last, "makers": len(makers), "dispositions": dict(dispositions.most_common(40)),
            "source": url, "fetched": str(common.today())}
    with open(f"{d}/meta.json", "w") as f:
        json.dump(meta, f, indent=1)
    print(f"{label}: {rows:,} lines, {len(weeks)} weeks ({first} to {last}), {len(makers):,} makers, "
          f"{len(watch)} watch rows, {time.time() - t0:.0f}s total")


# ----------------------------------------------------------------------------- step 3: report
def kind(disp):
    """Group FDA's final decision text into released / held / refused / other."""
    d = (disp or "").upper()
    if "REFUS" in d:
        return "refused"
    if any(k in d for k in ("DETAIN", "HOLD", "SAMPL", "EXAM", "RECOND")):
        return "held"
    if any(k in d for k in ("PROCEED", "RELEASE", "MPRO", "MAY PROCEED")):
        return "released"
    return "other"


def pct(a, b):
    return None if not b else (a / b - 1) * 100


def fp(x):
    return "n/a" if x is None or pd.isna(x) else f"{x:+.0f}%"


def mlabel(m):
    return pd.Period(m, "M").strftime("%b %Y")


def load_months():
    d = f"{OUT}/months"
    meta, watch, makers = {}, [], []
    for m in sorted(have()):
        with open(f"{d}/{m}/meta.json") as f:
            meta[m] = json.load(f)
        for name, bucket in (("watch.csv", watch), ("makers.csv", makers)):
            p = f"{d}/{m}/{name}"
            if os.path.exists(p) and os.path.getsize(p) > 0:
                x = pd.read_csv(p, dtype={"fei": str, "pcode": str})
                x["month"] = m
                bucket.append(x)
    cat = lambda b: pd.concat(b, ignore_index=True) if b else pd.DataFrame()
    return meta, cat(watch), cat(makers)


def norm(name):
    """One key per company however its legal name is typed: 'CB COCONUTS CO.LTD.' = 'CB Coconuts Co Ltd'."""
    n = re.sub(r"[^A-Z0-9 ]", " ", str(name).upper())
    n = re.sub(r"\b(CO|COMPANY|LTD|LIMITED|INC|CORP|CORPORATION|SDN|BHD|PLC|LLC|SA|AG|GMBH|KG|THE)\b", " ", n)
    return re.sub(r"\s+", " ", n).strip()


def tidy(df):
    """Merge spellings of the same maker: keys become the most common spelling."""
    if not len(df):
        return df
    df = df.copy()
    df["key"] = df["maker"].map(norm)
    best = df.groupby(["key", "maker"])["lines"].sum().reset_index().sort_values("lines").drop_duplicates("key", keep="last")
    df["maker"] = df["key"].map(dict(zip(best.key, best.maker)))
    return df


def per_week(series, meta):
    """lines -> lines per week (FDA files cover 4 or 5 weeks)."""
    return {m: v / max(1, meta[m]["weeks"]) for m, v in series.items() if m in meta}


def compare(pw, months):
    """latest vs prior-3 average vs same month a year ago."""
    if not months:
        return None, None, None, None
    cur = months[-1]
    now = pw.get(cur, 0)
    prior = [pw.get(m, 0) for m in months[-4:-1]]
    avg3 = sum(prior) / len(prior) if prior else None
    ya = (pd.Period(cur, "M") - 12).strftime("%Y-%m")
    yago = pw.get(ya) if ya in months else None
    return now, avg3, yago, ya


def name_section(t, w, wdf, meta, months):
    L = [f"\n## {w.get('label', t)} ({t})\n"]
    x = tidy(wdf[wdf.ticker == t]) if len(wdf) else pd.DataFrame()
    if not len(x):
        return L + ["No matching import lines yet (or no months fetched yet)."]
    cur = months[-1]
    ya = (pd.Period(cur, "M") - 12).strftime("%Y-%m")

    # 1. the company's own makers
    own = x[x.role == "maker"]
    L.append("**Shipments by the company's own plants** (lines per week; latest file vs prior 3 files and vs a year ago):\n")
    if len(own):
        for (maker, iso), g in own.groupby(["maker", "iso"]):
            pw = per_week(g.groupby("month")["lines"].sum(), meta)
            now, avg3, yago, _ = compare(pw, months)
            if now < 0.5 and (avg3 or 0) < 0.5:
                continue      # tiny one-off shipments under another legal name
            L.append(f"- {maker} [{iso}]: {now:.1f} lines/week in {mlabel(cur)} vs {avg3 or 0:.1f} prior 3 months "
                     f"({fp(pct(now, avg3))}); year ago {'n/a' if yago is None else f'{yago:.1f}'} ({fp(pct(now, yago))})")
        hist = per_week(own.groupby("month")["lines"].sum(), meta)
        L.append("\nMonthly history (lines/week, all own plants): " +
                 ", ".join(f"{mlabel(m)} {hist.get(m, 0):.1f}" for m in months[-13:]))

        # new / vanished products: the CDMO "which client's drug is shipping" read
        pm = own.groupby(["product", "month"])["lines"].sum().unstack(fill_value=0)
        new = [p for p in pm.index if pm.loc[p].get(cur, 0) > 0 and pm.loc[p, [m for m in months[:-1] if m in pm.columns]].sum() == 0] if len(months) > 1 else []
        gone = [p for p in pm.index if pm.loc[p].get(cur, 0) == 0 and pm.loc[p, [m for m in months[-4:-1] if m in pm.columns]].sum() >= 6]
        L.append("\nProducts shipped in the latest file (lines): " +
                 "; ".join(f"{p} ({int(pm.loc[p].get(cur, 0))})" for p in pm[cur].sort_values(ascending=False).index[:12]
                           if pm.loc[p].get(cur, 0) > 0) if cur in pm.columns else "\nNo own-plant lines in the latest file.")
        for p in new:
            L.append(f"- NEW product: {p} ({int(pm.loc[p, cur])} lines in {mlabel(cur)}; none in earlier files)")
        for p in gone:
            L.append(f"- VANISHED product: {p} (shipped in the prior 3 files, none in {mlabel(cur)})")
        bad = own[own.disposition.map(kind).isin(["held", "refused"])]
        bad = bad[bad.month == cur]
        for (k, p), g in bad.groupby([bad.disposition, "product"]):
            L.append(f"- FDA held or refused: {int(g.lines.sum())} lines of {p} ({k}) in {mlabel(cur)}")
    else:
        L.append("None of the company's plants appear in the fetched files.")

    # 2. peers side by side
    peers = x[x.role == "peer"]
    if len(peers):
        L.append("\n**Peers** (lines per week):\n")
        L.append(f"| Maker | Country | {mlabel(cur)} | prior 3 avg | vs prior 3 | vs year ago |")
        L.append("|---|---|---|---|---|---|")
        rows = []
        for (maker, iso), g in peers.groupby(["maker", "iso"]):
            pw = per_week(g.groupby("month")["lines"].sum(), meta)
            now, avg3, yago, _ = compare(pw, months)
            if now < 0.5 and (avg3 or 0) < 0.5:
                continue
            rows.append((now, f"| {maker} | {iso} | {now:.1f} | {avg3 or 0:.1f} | {fp(pct(now, avg3))} | {fp(pct(now, yago))} |"))
        L += [r for _, r in sorted(rows, reverse=True)[:12]]

    # 3. the product category: who ships it, share change
    cat = x[x.role == "product"]
    if len(cat):
        L.append(f"\n**The whole category** ({', '.join(w.get('products', []))}"
                 f"{' from ' + ', '.join(w['product_countries']) if w.get('product_countries') else ''}): share of lines by maker\n")
        tot = per_week(cat.groupby("month")["lines"].sum(), meta)
        now, avg3, yago, _ = compare(tot, months)
        L.append(f"Category volume: {now:.1f} lines/week in {mlabel(cur)}, {fp(pct(now, avg3))} vs prior 3 months, {fp(pct(now, yago))} vs a year ago.\n")
        prev = [m for m in months[-4:-1]]
        by = cat.groupby(["maker", "iso", "month"])["lines"].sum().unstack(fill_value=0)
        share_now = by.get(cur, pd.Series(0, index=by.index)) / max(1, by.get(cur, pd.Series(0)).sum()) * 100
        pv = by[[m for m in prev if m in by.columns]].sum(axis=1) if prev else pd.Series(0, index=by.index)
        share_then = pv / max(1, pv.sum()) * 100
        L.append(f"| Maker | Country | share | share then | lines {mlabel(cur)} |")
        L.append("|---|---|---|---|---|")
        for (maker, iso) in [k for k in share_now.sort_values(ascending=False).index if by.loc[k].get(cur, 0) > 0][:12]:
            L.append(f"| {maker} | {iso} | {share_now[(maker, iso)]:.0f}% | {share_then.get((maker, iso), 0):.0f}% | "
                     f"{int(by.loc[(maker, iso)].get(cur, 0))} |")
        newm = [k for k in by.index if by.loc[k].get(cur, 0) >= 5 and (by.loc[k, [m for m in months[:-1] if m in by.columns]].sum() if len(months) > 1 else 1) == 0]
        for maker, iso in newm[:8]:
            L.append(f"- NEW maker in the category: {maker} [{iso}] ({int(by.loc[(maker, iso), cur])} lines in {mlabel(cur)})")
    return L


def movers(mk, meta, months, cfg):
    L = ["\n## Market-wide: makers whose US shipments jumped or collapsed\n"]
    if len(months) < 4 or not len(mk):
        return L + ["Needs at least 4 monthly files (backfill still running)."]
    c = cfg.get("movers", {})
    cur, prev = months[-1], months[-4:-1]
    w = {m: meta[m]["weeks"] for m in months}
    piv = mk[mk.month.isin([cur] + prev)].pivot_table(index=["maker", "iso", "industry"], columns="month", values="lines", aggfunc="sum")
    piv = piv.dropna()   # only makers in the top list every month, so a drop is real, not "fell off the list"
    now = piv[cur] / w[cur]
    base = sum(piv[m] / w[m] for m in prev) / len(prev)
    df = pd.DataFrame({"now": now, "base": base})
    skip = {str(i) for i in c.get("exclude_industries", [])}
    df = df[[str(k[2]) not in skip for k in df.index]]
    df = df[(df.base >= c.get("min_lines_per_week", 25)) | (df.now >= c.get("min_lines_per_week", 25))]
    df["chg"] = (df.now / df.base - 1) * 100
    n = c.get("top_n", 12)
    L.append(f"Lines per week in {mlabel(cur)} vs the prior 3 files; makers with at least "
             f"{c.get('min_lines_per_week', 25)} lines/week" + (f", leaving out industries {', '.join(map(str, c.get('exclude_industries', [])))} (cosmetics, housewares, gadgets: thousands of tiny online-seller shipments)" if c.get("exclude_industries") else "") + f". Industry = FDA industry code (e.g. 57 = biologics, "
             f"80/73/74/78 = devices, 20-24 = fruit/veg/nuts, 29 = soft drinks/water, 53 = cosmetics, 56/60-66 = drugs).\n")
    for title, part in (("Biggest jumps", df[df.chg > 0].sort_values("chg", ascending=False).head(n)),
                        ("Biggest drops", df[df.chg < 0].sort_values("chg").head(n))):
        L.append(f"**{title}**\n")
        L.append("| Maker | Country | Industry | lines/week | prior 3 avg | change |")
        L.append("|---|---|---|---|---|---|")
        for (maker, iso, ind), r in part.iterrows():
            L.append(f"| {maker} | {iso} | {ind} | {r.now:.0f} | {r.base:.0f} | {r.chg:+.0f}% |")
        L.append("")
    return L


def eurostat_section(cfg, log):
    L = ["\n## Fresher mirror data: EU customs (Eurostat)\n",
         "EU imports by origin country, monthly, about 2.5 months behind (fresher than UN Comtrade's ~12 months for Korea)."]
    start = (pd.Period(common.today(), "M") - 26).strftime("%Y-%m")
    for fl in cfg.get("eurostat", []):
        try:
            vals = {}
            for ind in ("VALUE_IN_EUROS", "QUANTITY_IN_100KG"):
                u = ("https://ec.europa.eu/eurostat/api/comext/dissemination/statistics/1.0/data/DS-045409"
                     f"?format=JSON&lang=en&freq=M&reporter={fl.get('reporter', 'EU27_2020')}&partner={fl['partner']}"
                     f"&product={fl['product']}&flow=1&indicators={ind}&sinceTimePeriod={start}")
                j = requests.get(u, headers=UA, timeout=90).json()
                tix = j["dimension"]["time"]["category"]["index"]
                inv = {v: k for k, v in tix.items()}
                vals[ind] = {inv[int(k)]: v for k, v in j.get("value", {}).items()}
            s = pd.Series(vals["VALUE_IN_EUROS"]).sort_index()
            q = pd.Series(vals["QUANTITY_IN_100KG"]).reindex(s.index) * 100
            if not len(s):
                raise RuntimeError("no values returned")
            last3, ya3 = s.iloc[-3:].sum(), s.iloc[-15:-12].sum() if len(s) >= 15 else None
            L.append(f"\n**{fl['label']}** ({fl.get('ticker', '')})\n")
            L.append(f"Latest month: {pd.Period(s.index[-1], 'M').strftime('%b %Y')}. "
                     f"Last 3 months EUR {last3 / 1e6:,.0f}m, {fp(pct(last3, ya3))} vs a year ago.")
            L.append("Monthly (EUR m; EUR per kg): " + ", ".join(
                f"{pd.Period(m, 'M').strftime('%b %y')} {v / 1e6:,.0f}" + (f" ({v / q[m]:,.0f}/kg)" if q.get(m) else "")
                for m, v in s.iloc[-8:].items()))
            log.append({"step": f"Eurostat {fl['product']} from {fl['partner']}", "ok": True, "note": f"{len(s)} months"})
        except Exception as e:
            log.append({"step": f"Eurostat {fl['product']} from {fl['partner']}", "ok": False, "note": str(e)[:150]})
    return L


def report():
    cfg = load()
    log = []
    meta, wdf, mk = load_months()
    months = sorted(meta)
    L = [f"# FDA import shipments: {common.today()}\n",
         "Free 'bill of lading' data for FDA-regulated goods: every US import line of food, drugs, devices and "
         "cosmetics, with the foreign maker's name, product, port and FDA's decision. Counts are entry lines "
         "(a volume proxy), per week so 4- and 5-week files compare fairly."]
    if months:
        m = meta[months[-1]]
        wk = m.get("week_files") or []
        span = f"{wk[0]} to {wk[-1]}" if wk else f"{m['weeks']} weeks"
        L.append(f"\nLatest month with data: {mlabel(months[-1])} (FDA file {span}, latest submission {m['last_date']}, "
                 f"{m['rows']:,} lines, {m['makers']:,} makers). Files loaded: {len(months)} "
                 f"({mlabel(months[0])} to {mlabel(months[-1])}).")
    else:
        L.append("\nNo monthly files fetched yet: the first run downloads them (about 15 minutes each).")
    for t, w in cfg["watch"].items():
        L += name_section(t, w, wdf, meta, months)
    L += movers(mk, meta, months, cfg)
    L += eurostat_section(cfg, log)
    try:
        avail = list(available())
        missing = [m for m in avail[:cfg.get("backfill_months", 13)] if m not in meta]
        log.append({"step": "FDA file list", "ok": True,
                    "note": f"newest file {avail[0]}; not fetched yet: {', '.join(missing) or 'none'}"})
    except Exception as e:
        log.append({"step": "FDA file list", "ok": False, "note": str(e)[:150]})
    if months:
        disp = collections.Counter()
        for m in months:
            disp.update(meta[m].get("dispositions", {}))
        log.append({"step": "FDA decisions seen", "ok": True,
                    "note": "; ".join(f"{k or '(blank)'} {v:,}" for k, v in disp.most_common(6))})
    bad = [l for l in log if not l["ok"]]
    L.append("\n## Run status\n")
    L.append(f"{len(log) - len(bad)} steps worked, {len(bad)} failed." +
             "".join(f"\n- {b['step']}: {b['note']}" for b in bad) +
             "".join(f"\n- {l['step']}: {l['note']}" for l in log if l["ok"]))
    L.append("\nSources: FDA Data Dashboard, Imports Shipment Details (monthly files); Eurostat Comext DS-045409.")
    md = "\n".join(L) + "\n"
    os.makedirs(OUT, exist_ok=True)
    with open(f"{OUT}/LATEST.md", "w") as f:
        f.write(md)
    print(md)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--plan"]:
        plan(int(a[1]) if len(a) > 1 and a[1].isdigit() else None)
    elif a[:1] == ["--month"]:
        month(a[1])
    else:
        report()
