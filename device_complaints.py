"""
device_complaints.py: weekly FDA device complaint (MAUDE) tracker for medical-device names.

WHAT IT DOES, in plain words
    When a medical device fails or hurts someone, the maker (and sometimes a doctor or patient)
    must file a report with the FDA. These go into a public database called MAUDE. The FDA's
    free openFDA website lets anyone count them. A rising count can show a product problem
    months before the company talks about it (or before a recall).

    For each company (device_complaints.yaml + watchlist.yaml "fda_devices"):
      1. Counts reports per month for the whole maker (all its products) and for each brand.
      2. Splits the last 3 full months by type (death / injury / malfunction) and by the
         "product problem" code the FDA assigns (e.g. "Occlusion", "Adhesion"), and compares
         each with the same 3 months a year earlier. The fastest-rising problems are the leads.
      3. Divides reports by revenue (from SEC filings) so growth in users alone doesn't look
         like a quality problem: "reports per $1M of sales".
      4. Runs the same numbers for rivals (the "peers"), as a control group.

    IMPORTANT CAVEATS (say these if a judge asks):
      * Report counts are not failure rates. Makers sometimes file in batches, and a new
        product, a label change or an FDA rule change can move counts with no real problem.
      * Insulet files most reports itself, so a jump can also mean better complaint capture.
      * Use it as a lead to dig into (Reddit, app reviews, recalls), not as proof by itself.

OUTPUT (data/device_complaints/)
    LATEST.md         the weekly summary (goes in the Monday digest email)
    monthly.csv       reports per month for every company, brand and peer (refreshed each week,
                      because the FDA keeps adding late reports to old months)
    problems.csv      last-3-months vs year-ago counts by event type and product problem
    history.csv       each week's total, so you can see how much old months get revised

Free: runs on GitHub Actions every Monday (.github/workflows/device_complaints.yml), no Claude
credits, no API key (openFDA allows ~1,000 keyless requests a day; this uses ~60).
On your own computer:  python device_complaints.py
"""
import argparse
import datetime as dt
import os
import sys
import time
import traceback

import pandas as pd
import requests
import yaml

from altdata import common, edgar

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "device_complaints")
TODAY = dt.date.today()
API = "https://api.fda.gov/device/event.json"


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
def load_settings():
    with open(os.path.join(ROOT, "device_complaints.yaml")) as f:
        cfg = yaml.safe_load(f) or {}
    with open(os.path.join(ROOT, "watchlist.yaml")) as f:
        wl = yaml.safe_load(f) or {}
    comps = {str(k).upper(): dict(v or {}) for k, v in (cfg.get("companies") or {}).items()}
    for c in wl.get("companies") or []:
        t = str(c.get("ticker", "")).upper()
        devs = c.get("fda_devices")
        if not devs:
            continue
        devs = devs if isinstance(devs, list) else [devs]
        comps.setdefault(t, {})
        have = comps[t].setdefault("devices", [])
        for d in devs:
            if d not in have:
                have.append(d)
    return comps, cfg.get("peers") or {}, int(cfg.get("months", 36))


# ---------------------------------------------------------------------------
# openFDA helpers
# ---------------------------------------------------------------------------
def q_for(manufacturer=None, brand=None):
    """The openFDA search phrase for a maker or a brand."""
    if brand:
        return f'device.brand_name:"{brand}"'
    return f'device.manufacturer_d_name:"{manufacturer}"'


def fda_count(search, field, start, end, limit=1000):
    """Ask openFDA to count reports by one field between two dates. [] if nothing matches."""
    params = {"search": f"{search} AND date_received:[{start:%Y%m%d} TO {end:%Y%m%d}]",
              "count": field, "limit": limit}
    if os.environ.get("OPENFDA_API_KEY"):
        params["api_key"] = os.environ["OPENFDA_API_KEY"].strip()
    for attempt in range(4):
        r = requests.get(API, params=params, headers={"User-Agent": common.user_agent()}, timeout=60)
        if r.status_code == 404:      # openFDA answers 404 when nothing matches
            return []
        if r.status_code in (429, 500, 502, 503) and attempt < 3:
            time.sleep(5 * (attempt + 1))
            continue
        if r.status_code == 403 and "API_KEY_MISSING" in r.text:
            # openFDA lets each internet address make ~1,000 keyless requests a day. GitHub's
            # computers share addresses, so that allowance is often used up by strangers.
            raise RuntimeError("openFDA's free keyless allowance for GitHub's shared computers is used up. "
                               "Fix: add the free OPENFDA_API_KEY secret (see DEVICE_COMPLAINTS.md).")
        if r.status_code != 200:
            raise RuntimeError(f"openFDA answered {r.status_code}: {r.text[:300]}")
        time.sleep(0.4)
        return r.json().get("results", [])


def monthly_counts(search, months):
    """Reports per calendar month, newest last. Pulled in ~10-month chunks (the API caps a
    date count at 1,000 days per answer)."""
    start = (TODAY.replace(day=1) - pd.DateOffset(months=months)).date()
    rows = []
    a = start
    while a <= TODAY:
        b = min((pd.Timestamp(a) + pd.DateOffset(days=299)).date(), TODAY)
        rows += fda_count(search, "date_received", a, b)
        a = b + dt.timedelta(days=1)
    if not rows:
        return pd.Series(dtype=float)
    df = pd.DataFrame(rows)
    df["month"] = pd.to_datetime(df["time"]).dt.to_period("M")
    s = df.groupby("month")["count"].sum()
    full = pd.period_range(s.index.min(), pd.Period(TODAY, "M"), freq="M")
    return s.reindex(full, fill_value=0)


def windows():
    """Last 3 complete months, and the same 3 months a year earlier."""
    last_full = pd.Period(TODAY, "M") - 1
    now = (last_full - 2, last_full)
    ago = (now[0] - 12, now[1] - 12)
    return now, ago


def span(p):
    return p[0].start_time.date(), p[1].end_time.date()


def label(p):
    return f"{p[0].strftime('%b %Y')}-{p[1].strftime('%b %Y')}" if p[0].year != p[1].year \
        else f"{p[0].strftime('%b')}-{p[1].strftime('%b %Y')}"


def breakdown(search, field, now, ago, limit=40):
    """Counts by a field (event type, product problem) now vs a year ago."""
    a = {r["term"]: r["count"] for r in fda_count(search, field, *span(now), limit=limit)}
    b = {r["term"]: r["count"] for r in fda_count(search, field, *span(ago), limit=limit)}
    df = pd.DataFrame({"now": pd.Series(a, dtype=float), "year_ago": pd.Series(b, dtype=float)}).fillna(0)
    return df.sort_values("now", ascending=False)


def window_sum(s, w):
    if s is None or s.empty:
        return 0
    return int(s[(s.index >= w[0]) & (s.index <= w[1])].sum())


def pct(a, b):
    if not b:
        return None
    return (a / b - 1) * 100


def fpct(x):
    return "n/a" if x is None else f"{x:+.0f}%"


# ---------------------------------------------------------------------------
# Revenue (to turn counts into "reports per $1M of sales")
# ---------------------------------------------------------------------------
def quarterly_revenue(ticker):
    if not ticker or "." in ticker:
        return None
    try:
        r = edgar.financial_series(ticker, "Revenues")
    except Exception as e:
        print(f"  revenue for {ticker} unavailable: {e}")
        return None
    r["q"] = r["end"].dt.to_period("Q")
    return r.set_index("q")["Revenues"]


def per_revenue(monthly, rev):
    """Reports per $1M of revenue, by calendar quarter (only quarters with both numbers)."""
    if rev is None or monthly is None or monthly.empty:
        return pd.DataFrame()
    q = monthly.groupby(monthly.index.asfreq("Q")).sum()
    # drop the current (incomplete) quarter
    q = q[q.index < pd.Period(TODAY, "Q")]
    df = pd.DataFrame({"reports": q, "revenue": rev}).dropna()
    if df.empty:
        return df
    df["per_$1M"] = df["reports"] / (df["revenue"] / 1e6)
    return df.tail(8)


# ---------------------------------------------------------------------------
# Analysis for one maker
# ---------------------------------------------------------------------------
def analyze(name, ticker, manufacturer, devices, months, log, deep=True):
    res = {"name": name, "ticker": ticker, "series": {}}
    now, ago = windows()
    res["now"], res["ago"] = now, ago
    search = q_for(manufacturer=manufacturer) if manufacturer else None
    try:
        if search:
            res["series"]["ALL PRODUCTS"] = monthly_counts(search, months)
        for d in devices or []:
            res["series"][d] = monthly_counts(q_for(brand=d), months)
        log.append({"who": name, "step": "monthly counts", "ok": True, "note": ""})
    except Exception as e:
        traceback.print_exc()
        log.append({"who": name, "step": "monthly counts", "ok": False, "note": str(e)[:200]})
        return res
    main = res["series"].get("ALL PRODUCTS")
    if main is None and res["series"]:   # no maker name given: add the brands together
        main = pd.concat(list(res["series"].values())).groupby(level=0).sum()
        res["series"]["ALL PRODUCTS"] = main
    res["total_now"] = window_sum(main, now)
    res["total_ago"] = window_sum(main, ago)
    res["growth"] = pct(res["total_now"], res["total_ago"])
    # spike test: last complete month vs the 12 months before it
    last_full = now[1]
    if main is not None and len(main) > 14:
        prior = main[(main.index < last_full) & (main.index >= last_full - 12)]
        lm = main.get(last_full, 0)
        sd = prior.std() or 1
        res["last_month"] = (last_full, int(lm), float((lm - prior.mean()) / sd), float(prior.mean()))
    rev = quarterly_revenue(ticker)
    res["per_rev"] = per_revenue(main, rev)
    if rev is not None and len(rev) >= 5:
        res["rev_growth"] = pct(rev.iloc[-1], rev.get(rev.index[-1] - 4, None) or 0)
        res["rev_q"] = rev.index[-1]
    if deep and (search or devices):
        s = search or " OR ".join(q_for(brand=d) for d in devices)
        s = f"({s})"
        try:
            res["types"] = breakdown(s, "event_type.exact", now, ago, limit=10)
            res["problems"] = breakdown(s, "product_problems.exact", now, ago, limit=60)
            res["patient"] = breakdown(s, "patient.patient_problems.exact", now, ago, limit=40)
            log.append({"who": name, "step": "problem breakdown", "ok": True, "note": ""})
        except Exception as e:
            traceback.print_exc()
            log.append({"who": name, "step": "problem breakdown", "ok": False, "note": str(e)[:200]})
    return res


def risers(df, top=6, min_now=30):
    """Problems whose SHARE of all reports rose the most vs a year ago."""
    if df is None or df.empty:
        return pd.DataFrame()
    d = df.copy()
    d = d[~d.index.str.lower().isin(["no known impact or consequence to patient", "no clinical signs, symptoms or conditions",
                                     "no patient involvement", "insufficient information", "no consequences or impact to patient",
                                     "appropriate clinical signs, symptoms, conditions term / code not available",
                                     "no code available", "unknown (for use when the device problem is not known)"])]
    tn, ta = df["now"].sum() or 1, df["year_ago"].sum() or 1
    d["share_now"] = d["now"] / tn * 100
    d["share_ago"] = d["year_ago"] / ta * 100
    d["share_change"] = d["share_now"] - d["share_ago"]
    d["growth"] = [pct(a, b) for a, b in zip(d["now"], d["year_ago"])]
    d = d[(d["now"] >= min_now) & (d["share_change"] > 0)]
    return d.sort_values("share_change", ascending=False).head(top)


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------
def company_section(r, peers):
    L = []
    t = r["ticker"]
    now, ago = r["now"], r["ago"]
    L.append(f"## {r['name']} ({t})\n")
    if "total_now" not in r:
        L.append("Couldn't reach the FDA this week (see run status).\n")
        return L
    line = (f"**{r['total_now']:,} reports in {label(now)}**, {fpct(r['growth'])} vs {label(ago)} "
            f"({r['total_ago']:,}).")
    if r.get("rev_growth") is not None:
        gap = (r["growth"] or 0) - r["rev_growth"]
        verdict = ("complaints are growing much faster than sales" if gap > 15 else
                   "complaints are growing slower than sales" if gap < -15 else "complaints are roughly in line with sales")
        line += f" Revenue grew {fpct(r['rev_growth'])} YoY in the last reported quarter ({r['rev_q']}): {verdict}."
    L.append(line + "\n")
    if r.get("last_month"):
        p, n, z, avg = r["last_month"]
        flag = " **Unusually high.**" if z >= 2 else (" Unusually low." if z <= -2 else "")
        L.append(f"- Latest full month ({p.strftime('%b %Y')}): {n:,} reports vs a 12-month average of {avg:,.0f} "
                 f"({z:+.1f} standard deviations).{flag}")
    ty = r.get("types")
    if ty is not None and not ty.empty:
        parts = [f"{k} {int(v.now):,} ({fpct(pct(v.now, v.year_ago))})" for k, v in ty.iterrows()]
        L.append("- By type, last 3 months (vs a year ago): " + "; ".join(parts))
    # brand split
    brands = [k for k in r["series"] if k != "ALL PRODUCTS"]
    if brands:
        parts = []
        for b in brands:
            a_, b_ = window_sum(r["series"][b], now), window_sum(r["series"][b], ago)
            parts.append(f"{b} {a_:,} ({fpct(pct(a_, b_))})")
        L.append("- By brand: " + "; ".join(parts) + ". (Brands shift as users upgrade; the maker total is the fairer trend.)")
    pr = r.get("per_rev")
    if pr is not None and len(pr):
        cells = " | ".join(str(q) for q in pr.index)
        vals = " | ".join(f"{v:.1f}" for v in pr["per_$1M"])
        L.append("\nReports per $1M of revenue, by quarter:\n")
        L.append(f"| | {cells} |\n|---|" + "---|" * len(pr) + f"\n| {t} | {vals} |")
    rs = risers(r.get("problems"))
    if len(rs):
        L.append("\n**Fastest-rising product problems** (share of all problem codes, last 3 months vs a year ago):\n")
        L.append("| Problem | Reports now | A year ago | Share now | Share then |\n|---|---|---|---|---|")
        for k, v in rs.iterrows():
            L.append(f"| {k} | {int(v.now):,} | {int(v.year_ago):,} | {v.share_now:.1f}% | {v.share_ago:.1f}% |")
    rp = risers(r.get("patient"), top=4, min_now=20)
    if len(rp):
        L.append("\nFastest-rising patient problems: " + "; ".join(
            f"{k} {int(v.now):,} ({v.share_ago:.1f}% -> {v.share_now:.1f}% of codes)" for k, v in rp.iterrows()))
    if peers:
        L.append("\n**Rivals (control group):** if they rose just as much, it's probably not company-specific.\n")
        L.append("| Company | Last 3 months | Year ago | Change | Revenue growth (last qtr) |\n|---|---|---|---|---|")
        L.append(f"| **{r['name']}** | {r['total_now']:,} | {r['total_ago']:,} | {fpct(r['growth'])} | {fpct(r.get('rev_growth'))} |")
        for p in peers:
            if "total_now" not in p:
                L.append(f"| {p['name']} | failed | | | |")
                continue
            L.append(f"| {p['name']} | {p['total_now']:,} | {p['total_ago']:,} | {fpct(p['growth'])} | {fpct(p.get('rev_growth'))} |")
        others = [p["growth"] for p in peers if p.get("growth") is not None]
        if others and r.get("growth") is not None:
            med = sorted(others)[len(others) // 2]
            if r["growth"] - med > 25:
                L.append(f"\n{t}'s complaints rose {r['growth'] - med:.0f} points more than the typical rival: "
                         "worth digging into (app reviews, Reddit, recalls, the 10-Q's warranty/returns lines).")
            elif r["growth"] - med < -25:
                L.append(f"\n{t}'s complaints rose {med - r['growth']:.0f} points LESS than the typical rival.")
    L.append("")
    return L


def write_outputs(results, peer_results, log):
    os.makedirs(OUT, exist_ok=True)
    rows, prob = [], []
    for r in results + [p for ps in peer_results.values() for p in ps]:
        for k, s in r.get("series", {}).items():
            for m, v in s.items():
                rows.append({"company": r["name"], "ticker": r["ticker"], "series": k, "month": str(m), "reports": int(v)})
        for kind in ("types", "problems", "patient"):
            d = r.get(kind)
            if d is not None and not d.empty:
                for term, v in d.iterrows():
                    prob.append({"run_date": TODAY.isoformat(), "company": r["name"], "kind": kind, "term": term,
                                 "window": label(r["now"]), "now": int(v.now), "year_ago": int(v.year_ago)})
    pd.DataFrame(rows).to_csv(os.path.join(OUT, "monthly.csv"), index=False)
    pp = os.path.join(OUT, "problems.csv")
    old = pd.read_csv(pp) if os.path.exists(pp) and os.path.getsize(pp) > 5 else pd.DataFrame()
    if len(old):
        old = old[old["run_date"] != TODAY.isoformat()]
    pd.concat([old, pd.DataFrame(prob)], ignore_index=True).to_csv(pp, index=False)
    hp = os.path.join(OUT, "history.csv")
    hist = pd.read_csv(hp) if os.path.exists(hp) and os.path.getsize(hp) > 5 else pd.DataFrame()
    new = pd.DataFrame([{"run_date": TODAY.isoformat(), "company": r["name"], "window": label(r["now"]),
                         "reports": r.get("total_now"), "year_ago": r.get("total_ago")}
                        for r in results + [p for ps in peer_results.values() for p in ps]])
    if len(hist):
        hist = hist[hist["run_date"] != TODAY.isoformat()]
    pd.concat([hist, new], ignore_index=True).to_csv(hp, index=False)

    L = [f"# FDA device complaints (MAUDE): {TODAY.isoformat()}\n",
         "Adverse-event reports filed with the FDA for your device names, compared with a year ago, "
         "with sales and with rivals. A lead, not proof: counts move with batch filing and rule changes too.\n"]
    for r in results:
        L += company_section(r, peer_results.get(r["ticker"], []))
    ok = sum(1 for l in log if l["ok"])
    bad = [l for l in log if not l["ok"]]
    L.append("## Run status\n")
    L.append(f"{ok} steps worked, {len(bad)} failed." + "".join(f"\n- {b['who']} / {b['step']}: {b['note']}" for b in bad))
    L.append("\nData: openFDA device adverse events (api.fda.gov), date the FDA received the report. "
             "Revenue: SEC XBRL. Full monthly numbers in monthly.csv.")
    with open(os.path.join(OUT, "LATEST.md"), "w") as f:
        f.write("\n".join(L) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="comma-separated tickers from the settings")
    a = ap.parse_args()
    comps, peers, months = load_settings()
    if a.only:
        keep = {x.strip().upper() for x in a.only.split(",")}
        comps = {k: v for k, v in comps.items() if k in keep}
    log, results, peer_results = [], [], {}
    for t, c in comps.items():
        name = c.get("name") or t
        print(f"== {name}")
        results.append(analyze(name, t, c.get("manufacturer"), c.get("devices"), months, log))
        peer_results[t] = []
        for p in peers.get(t) or []:
            print(f"   peer {p['name']}")
            peer_results[t].append(analyze(p["name"], p.get("ticker"), p.get("manufacturer"), p.get("devices"),
                                           months, log, deep=False))
    write_outputs(results, peer_results, log)
    print(open(os.path.join(OUT, "LATEST.md")).read())
    if log and all(not l["ok"] for l in log) and not any("OPENFDA_API_KEY" in l["note"] for l in log):
        sys.exit(1)   # a missing key is reported in LATEST.md instead of failing the run


if __name__ == "__main__":
    main()
