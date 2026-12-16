"""
distress.py: the weekly distressed-company watcher (restructuring practice cases).

WHAT IT DOES, in plain words
    1. For each warning sign in distress_signals.yaml (bankruptcy filing, skipped coupon,
       forbearance, going-concern warning, debt exchange offer...), it asks the SEC's free
       full-text search for every filing from the last week that contains that phrase.
    2. It groups the hits by company and adds up a "distress score" (more different signs =
       higher score).
    3. It looks up each company's ticker, exchange and public float (the market value of
       shares held by outside investors, a rough size measure) from free SEC files.
    4. It writes a ranked digest to data/distress/LATEST.md and keeps every hit forever in
       data/distress/signals.csv, so you can see when a company first started flashing.

It uses no Claude credits and no API keys (just the ALTDATA_CONTACT name+email the SEC asks
for). GitHub runs it every Monday (.github/workflows/distress.yml). To run it yourself:
    python distress.py                 # normal weekly run
    python distress.py --days 30       # look back further (good for a first run)
    python distress.py --only chapter11,rsa   # just some signals

It is separate from watch.py on purpose: watch.py follows companies you already picked;
this one goes looking for new companies in trouble.
"""
import argparse
import datetime as dt
import os
import re
import sys
import time
import traceback

import pandas as pd
import yaml

from altdata.common import get_json

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "distress")
EFTS = "https://efts.sec.gov/LATEST/search-index"


# ---------------------------------------------------------------------------
# 1. Searching SEC full text
# ---------------------------------------------------------------------------
def search(query, forms, start, end, max_hits=400):
    """Every filing between start and end containing the query. One row per document hit."""
    params = {"q": query, "forms": forms, "dateRange": "custom", "startdt": start, "enddt": end}
    rows, frm, total = [], 0, 0
    while frm < max_hits:
        params["from"] = frm
        data = get_json(EFTS, params=params)
        hits = data.get("hits", {}).get("hits", [])
        total = data.get("hits", {}).get("total", {}).get("value", 0)
        if not hits:
            break
        for h in hits:
            s = h["_source"]
            adsh, fname = h["_id"].split(":", 1)
            ciks = s.get("ciks") or []
            if not ciks:
                continue
            cik = int(ciks[0])
            rows.append({
                "accession": adsh,
                "cik": cik,
                "company": _clean_name((s.get("display_names") or [""])[0]),
                "form": s.get("form") or s.get("file_type") or "",
                "filed": s.get("file_date"),
                "items": ",".join(s.get("items") or []),
                "file": fname,
                "doc_type": (s.get("file_type") or "").upper(),
                "exhibit": (s.get("file_type") or "").upper().startswith("EX"),
                "url": f"https://www.sec.gov/Archives/edgar/data/{cik}/{adsh.replace('-', '')}/{fname}",
            })
        frm += len(hits)
        if frm >= total:
            break
        time.sleep(0.25)   # stay far below the SEC's 10 requests/second limit
    return pd.DataFrame(rows), total


def _clean_name(display):
    """'Spirit Airlines, Inc.  (SAVE)  (CIK 0001498710)' -> 'Spirit Airlines, Inc.'"""
    return re.sub(r"\s*\(.*$", "", display).strip()


# ---------------------------------------------------------------------------
# 2. Company facts: ticker, exchange, size
# ---------------------------------------------------------------------------
def ticker_table():
    """cik -> (ticker, exchange) for every listed company the SEC knows."""
    data = get_json("https://www.sec.gov/files/company_tickers_exchange.json")
    out = {}
    for cik, name, ticker, exch in data["data"]:
        out.setdefault(int(cik), (ticker, exch or ""))   # first ticker = usually the common stock
    return out


def public_float_table(today):
    """
    cik -> public float in $ (from each company's latest 10-K cover page). One SEC request
    covers every company ("frames" API). Tries the most recent mid-year date first.
    """
    out = {}
    # Companies measure float at the end of THEIR second quarter, which can be any calendar
    # quarter, so check each quarter of the last ~2 years, newest first.
    for year in (today.year, today.year - 1, today.year - 2):
        for q in (4, 3, 2, 1):
            try:
                data = get_json(f"https://data.sec.gov/api/xbrl/frames/dei/EntityPublicFloat/USD/CY{year}Q{q}I.json", tries=1)
            except Exception:
                continue   # that quarter doesn't exist yet
            for d in data.get("data", []):
                out.setdefault(int(d["cik"]), d["val"])   # newest wins (filled first)
            time.sleep(0.2)
    return out


def fmt_money(x):
    if x is None or pd.isna(x):
        return "n/a"
    x = float(x)
    if x >= 1e9:
        return f"${x/1e9:.1f}B"
    if x >= 1e6:
        return f"${x/1e6:.0f}M"
    return f"${x/1e3:.0f}K"


# ---------------------------------------------------------------------------
# 3. The weekly run
# ---------------------------------------------------------------------------
def run(days=None, only=None):
    with open(os.path.join(ROOT, "distress_signals.yaml")) as f:
        cfg = yaml.safe_load(f)
    st = cfg.get("settings", {})
    days = days or st.get("days_back", 8)
    today = dt.date.today()
    start = (today - dt.timedelta(days=days)).isoformat()
    end = today.isoformat()
    signals = [s for s in cfg["signals"] if not only or s["id"] in only]

    os.makedirs(os.path.join(OUT, "reports"), exist_ok=True)
    status = []   # (signal, PASS/FAIL, note)

    # --- search every signal ---
    frames = []
    for sig in signals:
        try:
            df, total = search(sig["query"], sig["forms"], start, end, st.get("max_hits_per_signal", 400))
            n_raw = len(df)
            if len(df) and sig.get("items"):
                want = set(sig["items"])
                df = df[df["items"].apply(lambda s: bool(want & set(str(s).split(","))))]
            if len(df) and not sig.get("include_contracts"):
                # Loan agreements (EX-10) and bond indentures (EX-4) contain phrases like
                # "grace period" and "event of default" as standard boilerplate, so a hit there
                # means nothing. Keep only the main filing and press releases (EX-99).
                df = df[~df["doc_type"].str.match(r"EX-(10|4|3|2|1)\b")]
            if len(df):
                df = df[~df["form"].str.endswith("/A")]          # amendments are mostly noise
                # one row per filing: prefer the main document over exhibits
                df = df.sort_values("exhibit").drop_duplicates("accession")
                df.insert(0, "signal", sig["id"])
                frames.append(df)
            note = f"{len(df)} filings ({total} raw search hits"
            note += f", {n_raw} fetched)" if total > n_raw else ")"
            if total > n_raw:
                note += " CAPPED: raise max_hits_per_signal"
            status.append((sig["id"], "PASS", note))
            print(f"[PASS] {sig['id']}: {note}")
        except Exception as e:
            status.append((sig["id"], "FAIL", f"{type(e).__name__}: {e}"[:200]))
            print(f"[FAIL] {sig['id']}: {e}")
            traceback.print_exc()
        time.sleep(0.5)

    hits = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(
        columns=["signal", "accession", "cik", "company", "form", "filed", "items", "file", "exhibit", "url"])

    # --- add ticker / exchange / size ---
    try:
        tick = ticker_table()
    except Exception as e:
        tick = {}
        status.append(("ticker lookup", "FAIL", str(e)[:200]))
    try:
        floats = public_float_table(today)
    except Exception as e:
        floats = {}
        status.append(("public float lookup", "FAIL", str(e)[:200]))
    hits["ticker"] = hits["cik"].map(lambda c: tick.get(int(c), ("", ""))[0])
    hits["exchange"] = hits["cik"].map(lambda c: tick.get(int(c), ("", ""))[1])
    hits["public_float"] = hits["cik"].map(lambda c: floats.get(int(c)))
    # Blank-check shells (SPACs) use words like "transaction support agreement" and "going
    # concern" routinely when doing a merger, so they're dropped.
    hits = hits[~hits["company"].str.contains(r"\bAcquisition (?:Corp|Co\b|Company|Inc|Ltd)", case=False, regex=True)]
    if st.get("listed_only", True) and tick:
        hits = hits[hits["exchange"].isin(["NYSE", "Nasdaq", "NYSE American", "NYSE MKT", "CBOE", "NYSE Arca"])]

    # --- history: keep every hit, remember when we first saw it ---
    hist_path = os.path.join(OUT, "signals.csv")
    hist = pd.read_csv(hist_path, dtype={"accession": str}) if os.path.exists(hist_path) else pd.DataFrame()
    hits = hits.copy()
    hits["first_seen"] = end
    if len(hist):
        seen = set(zip(hist["signal"], hist["accession"]))
        hits["is_new"] = [(s, a) not in seen for s, a in zip(hits["signal"], hits["accession"])]
        new_rows = hits[hits["is_new"]].drop(columns=["is_new"])
        merged = pd.concat([hist, new_rows], ignore_index=True)
        first_flag = hist.groupby("cik")["first_seen"].min().to_dict()
    else:
        hits["is_new"] = True
        merged = hits.drop(columns=["is_new"])
        first_flag = {}
    merged.to_csv(hist_path, index=False)

    # --- rank companies ---
    weights = {s["id"]: s.get("weight", 1) for s in cfg["signals"]}
    labels = {s["id"]: s["label"] for s in cfg["signals"]}
    meanings = {s["id"]: " ".join(str(s.get("meaning", "")).split()) for s in cfg["signals"]}
    companies = []
    for cik, g in hits.groupby("cik"):
        sigs = sorted(set(g["signal"]), key=lambda s: -weights.get(s, 1))
        companies.append({
            "cik": int(cik),
            "company": g["company"].iloc[0],
            "ticker": g["ticker"].iloc[0],
            "exchange": g["exchange"].iloc[0],
            "public_float": g["public_float"].iloc[0],
            "score": sum(weights.get(s, 1) for s in sigs),
            "signals": sigs,
            "new": bool(g["is_new"].any()),
            "first_flagged": first_flag.get(int(cik), end),
            "rows": g.sort_values("filed", ascending=False),
        })
    companies.sort(key=lambda c: (-c["score"], -(c["public_float"] or 0)))

    # also save this week's ranking as a CSV (open in Excel)
    pd.DataFrame([{k: (", ".join(v) if k == "signals" else v) for k, v in c.items() if k != "rows"}
                  for c in companies]).to_csv(os.path.join(OUT, "ranking_latest.csv"), index=False)

    md = report(companies, status, labels, meanings, start, end)
    for p in (os.path.join(OUT, "LATEST.md"), os.path.join(OUT, "reports", f"{end}.md")):
        with open(p, "w") as f:
            f.write(md)
    with open(os.path.join(OUT, "run_log.csv"), "a") as f:
        if f.tell() == 0:
            f.write("run_date,signal,status,note\n")
        for s, ok, note in status:
            f.write(f"{end},{s},{ok},\"{note.replace(chr(34), chr(39))}\"\n")
    print(f"\n{len(companies)} companies flagged. Report: data/distress/LATEST.md")
    return companies, status


# ---------------------------------------------------------------------------
# 4. The digest
# ---------------------------------------------------------------------------
def report(companies, status, labels, meanings, start, end):
    L = [f"# Distressed company watch: {end}", "",
         f"Filings from {start} to {end}, searched in SEC full text. "
         f"{len(companies)} listed companies showed at least one warning sign. "
         "Ranked by distress score (sum of the weights of their different signs; "
         "see distress_signals.yaml). **NEW** = first time this filing was flagged.", ""]

    big = [c for c in companies if c["score"] >= 7 or len(c["signals"]) >= 2]
    small = [c for c in companies if c not in big]

    L += ["## Best practice cases this week", "",
          "Companies with a serious sign (bankruptcy, skipped coupon, RSA, acceleration, "
          "forbearance) or two or more different signs. Bigger public float = more likely "
          "to have public bonds, analyst coverage and enough info to build a full case.", ""]
    if not big:
        L += ["_None this week._", ""]
    L += ["| # | Company | Ticker | Public float | Score | Signs | First flagged |",
          "|---|---|---|---|---|---|---|"] if big else []
    for i, c in enumerate(big, 1):
        L.append(f"| {i} | {c['company']}{' **NEW**' if c['new'] else ''} | {c['ticker']} ({c['exchange']}) | "
                 f"{fmt_money(c['public_float'])} | {c['score']} | "
                 f"{'; '.join(labels.get(s, s) for s in c['signals'])} | {c['first_flagged']} |")
    L.append("")

    L += ["### The filings behind each case", ""]
    for c in big:
        L.append(f"**{c['company']} ({c['ticker']})**")
        for _, r in c["rows"].iterrows():
            filed = str(r["filed"])[:10]
            L.append(f"- {filed} {r['form']}: {labels.get(r['signal'], r['signal'])} "
                     f"([filing]({r['url']}))")
        L.append("")

    L += ["## Watch list (one milder sign)", "",
          "Mostly going-concern warnings, late filings and delisting notices. Worth a glance if "
          "the company is big or you know it.", ""]
    if small:
        L += ["| Company | Ticker | Public float | Sign | Filing |", "|---|---|---|---|---|"]
        for c in sorted(small, key=lambda c: -(c["public_float"] or 0))[:60]:
            r = c["rows"].iloc[0]
            L.append(f"| {c['company']}{' **NEW**' if c['new'] else ''} | {c['ticker']} | "
                     f"{fmt_money(c['public_float'])} | {labels.get(c['signals'][0], '')} | "
                     f"[{r['form']} {str(r['filed'])[:10]}]({r['url']}) |")
        if len(small) > 60:
            L.append(f"\n_{len(small) - 60} more in data/distress/ranking_latest.csv._")
    else:
        L.append("_None this week._")
    L.append("")

    L += ["## What each sign means", ""]
    for sid, lab in labels.items():
        L.append(f"- **{lab}**: {meanings.get(sid, '')}")
    L.append("")

    L += ["## How to turn a case into practice", "",
          "1. Open the newest 10-Q/10-K: write down the debt stack (each loan and bond, its "
          "amount, rate, maturity, secured or not), cash, and last twelve months EBITDA.",
          "2. Find the maturity wall and liquidity runway (cash + undrawn revolver vs. cash burn "
          "and coupons due).",
          "3. Read the credit agreement covenants (exhibit 10.x) for LME room: baskets for "
          "unrestricted subsidiaries, non-pro-rata exchanges, how many lenders are needed to amend.",
          "4. Build the waterfall: what is the business worth, and which class is the fulcrum "
          "(the first class that doesn't get paid in full)?",
          "5. Ask Claude to run the restructuring-analysis skill or pitch-coach on it.", ""]

    L += ["## Run status", "", "| Check | Status | Note |", "|---|---|---|"]
    for s, ok, note in status:
        L.append(f"| {s} | {ok} | {note} |")
    L.append("")
    return "\n".join(L)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--days", type=int, help="how many days back to search (default from yaml)")
    ap.add_argument("--only", help="comma-separated signal ids, e.g. chapter11,rsa")
    a = ap.parse_args()
    companies, status = run(a.days, set(a.only.split(",")) if a.only else None)
    # Fail the GitHub run (red X, email) only if EVERY search failed, e.g. SEC blocked us.
    if status and all(ok == "FAIL" for _, ok, _ in status):
        sys.exit(1)
