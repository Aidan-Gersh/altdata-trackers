"""
redflags.py: the weekly short-idea red-flag scanner.

WHAT IT DOES, in plain words
    Most winning competition pitches are shorts, and most good shorts start with a company
    whose numbers or behavior look "off". This script looks for those signs across every
    listed US company, every Monday:

    1. EVENTS (SEC full-text search, last ~week): auditor quit or was replaced, CFO left,
       past numbers restated, report filed late, stock exchange warning about a late report,
       internal investigation, SEC Wells notice or subpoena, company responding to a short
       seller, material weakness in controls. (List and weights: redflags.yaml.)
    2. ACCOUNTING (SEC XBRL "frames", every company's latest quarter): receivables growing
       much faster than sales (customers not paying, or sales pulled forward), inventory
       growing much faster than sales (product not selling), and profit that doesn't turn
       into cash.
    3. INSIDERS (OpenInsider): clusters of executives selling, or a CEO/CFO dumping a big
       part of their stake.

    Each company gets a score = sum of the weights of its different signs. Companies with
    signs in two or three of these groups go to the top, because one red flag is common
    and three at once rarely is.

OUTPUT
    data/redflags/LATEST.md        this week's ranked shortlist (read this first)
    data/redflags/reports/         every past week's report
    data/redflags/history.csv      every flag ever found, so you can see what's NEW
    data/redflags/ranking_latest.csv   this week's ranking as a spreadsheet
    data/redflags/run_log.csv      which checks worked (PASS) or broke (FAIL) each week

It uses no Claude credits and no API keys (just the ALTDATA_CONTACT name+email the SEC
asks for). GitHub runs it every Monday (.github/workflows/redflags.yml). To run it yourself:
    python redflags.py                  # normal weekly run
    python redflags.py --days 30        # look back further for events (good first run)
    python redflags.py --only events    # just one group: events, accounting or insiders
"""
import argparse
import datetime as dt
import io
import os
import re
import time
import traceback

import pandas as pd
import requests
import yaml

from altdata import common
from altdata.langdiff import fetch_text

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "redflags")
EFTS = "https://efts.sec.gov/LATEST/search-index"
TODAY = dt.date.today()
LISTED = ["NYSE", "Nasdaq", "NYSE American", "NYSE MKT", "CBOE", "NYSE Arca"]

FLAGS = []    # one dict per (company, sign) found this week
STATUS = []   # (check, PASS/FAIL, note) for run_log.csv


def flag(cik, group, signal, label, weight, detail, link, filed=None, severity=0.0):
    """severity: only used to sort within a table (e.g. how much 'days of sales' rose)."""
    FLAGS.append({"cik": int(cik), "group": group, "signal": signal, "label": label,
                  "weight": weight, "detail": detail, "link": link, "filed": filed,
                  "severity": float(severity)})


def log(check, ok, note):
    STATUS.append((check, ok, note))
    print(f"[{ok}] {check}: {note}")


# ---------------------------------------------------------------------------
# Shared lookups: who is listed, how big they are
# ---------------------------------------------------------------------------
def load_companies():
    """Every listed company the SEC knows: cik -> ticker, name, exchange."""
    data = common.get_json("https://www.sec.gov/files/company_tickers_exchange.json")
    df = pd.DataFrame(data["data"], columns=data["fields"])
    df = df[df["exchange"].isin(LISTED)].drop_duplicates("cik")   # first ticker = common stock
    df["ticker"] = df["ticker"].str.upper()
    return df.set_index("cik")


def frame(taxonomy, concept, unit, period):
    """SEC 'frames': ONE number per company for ONE line item and ONE period, for every
    company at once. e.g. frame('us-gaap','Revenues','USD','CY2026Q3') = everyone's Q3 revenue.
    Periods ending in I (CY2026Q3I) are balance-sheet snapshots on the quarter's last day."""
    try:
        d = common.get_json(f"https://data.sec.gov/api/xbrl/frames/{taxonomy}/{concept}/{unit}/{period}.json", tries=2)
    except requests.HTTPError:
        return pd.Series(dtype=float)   # that line item/period doesn't exist (yet)
    finally:
        time.sleep(0.15)                # stay far below the SEC's 10 requests/second limit
    df = pd.DataFrame(d.get("data", []))
    if df.empty:
        return pd.Series(dtype=float)
    return df.drop_duplicates("cik", keep="last").set_index("cik")["val"]


def load_public_float():
    """cik -> public float in $ (market value held by outsiders, from each 10-K cover page)."""
    out = pd.Series(dtype=float)
    for year in (TODAY.year - 2, TODAY.year - 1, TODAY.year):      # older first, newer overwrites
        for q in (1, 2, 3, 4):
            s = frame("dei", "EntityPublicFloat", "USD", f"CY{year}Q{q}I")
            out = s.combine_first(out) if len(out) else s
    return out


def recent_quarters(n=2):
    """Calendar quarters (year, q), newest first, that ended at least 50 days ago (so most
    companies have filed their 10-Q for it)."""
    out, d = [], TODAY - dt.timedelta(days=50)
    y, q = d.year, (d.month - 1) // 3 + 1
    q_end = (pd.Timestamp(dt.date(y, 3 * q, 1)) + pd.offsets.MonthEnd(0)).date()
    if q_end > d:
        y, q = (y, q - 1) if q > 1 else (y - 1, 4)
    for _ in range(n):
        out.append((y, q))
        y, q = (y, q - 1) if q > 1 else (y - 1, 4)
    return out


def money(x):
    if x is None or pd.isna(x):
        return "n/a"
    x = float(x)
    sign = "-" if x < 0 else ""
    x = abs(x)
    if x >= 1e9:
        return f"{sign}${x/1e9:.1f}B"
    if x >= 1e6:
        return f"{sign}${x/1e6:.0f}M"
    return f"{sign}${x/1e3:.0f}K"


# ---------------------------------------------------------------------------
# 1. Events: SEC full-text search
# ---------------------------------------------------------------------------
def fts(query, forms, start, end, max_hits):
    """Every filing between start and end containing the query (or every filing of those
    forms, if query is None). One row per document hit."""
    params = {"forms": forms, "dateRange": "custom", "startdt": start, "enddt": end}
    if query:
        params["q"] = query
    rows, frm, total = [], 0, 0
    while frm < max_hits:
        params["from"] = frm
        data = common.get_json(EFTS, params=params)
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
                "accession": adsh, "cik": cik,
                "form": s.get("form") or s.get("file_type") or "",
                "filed": s.get("file_date"),
                "items": ",".join(s.get("items") or []),
                "doc_type": (s.get("file_type") or "").upper(),
                "doc_url": f"https://www.sec.gov/Archives/edgar/data/{cik}/{adsh.replace('-', '')}/{fname}",
                "url": f"https://www.sec.gov/Archives/edgar/data/{cik}/{adsh.replace('-', '')}/{adsh}-index.htm",
            })
        frm += len(hits)
        if frm >= total:
            break
        time.sleep(0.25)
    return pd.DataFrame(rows), total


def run_events(cfg, days, companies, floats):
    st = cfg["settings"]
    start = (TODAY - dt.timedelta(days=days)).isoformat()
    end = TODAY.isoformat()
    found = {}   # signal id -> set of ciks (to apply "replaces")
    rows_by_sig = {}
    for sig in cfg["events"]:
        try:
            queries = sig.get("query")
            queries = queries if isinstance(queries, list) else [queries]
            frames, totals, capped = [], 0, False
            for q in queries:
                cap = sig.get("max_hits", st.get("max_hits_per_signal", 400))
                df, total = fts(q, sig["forms"], start, end, cap)
                totals += total
                capped = capped or total > len(df)
                frames.append(df)
                time.sleep(0.3)
            df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
            if len(df) and sig.get("items"):
                want = set(sig["items"])
                df = df[df["items"].apply(lambda s: bool(want & set(str(s).split(","))))]
            if len(df):
                # Contracts (EX-10 loan/employment agreements, EX-4 indentures...) are full of
                # boilerplate like "resignation" and "material weakness"; ignore hits there.
                df = df[~df["doc_type"].str.match(r"EX-(10|4|3|2|1)\b")]
                df = df[~df["form"].str.endswith("/A")]          # amendments are mostly noise
                df = df.sort_values("filed", ascending=False).drop_duplicates("cik")
                df = df[df["cik"].isin(big_enough(companies, floats, st))]
            n_found = len(df)
            if len(df) and sig.get("confirm"):
                df = confirm(df, sig, st.get("max_reads_per_signal", 150))
            rows_by_sig[sig["id"]] = df
            found[sig["id"]] = set(df["cik"]) if len(df) else set()
            note = f"{len(df)} companies ({totals} raw search hits"
            note += f", {n_found} listed and big enough, {n_found - len(df)} dropped after reading the filing)" \
                if sig.get("confirm") and sig.get("required", True) else ")"
            if capped:
                note += " CAPPED: raise max_hits"
            log(f"event:{sig['id']}", "PASS", note)
        except Exception as e:  # noqa: BLE001  (one broken search shouldn't stop the rest)
            log(f"event:{sig['id']}", "FAIL", f"{type(e).__name__}: {e}"[:200])
            traceback.print_exc()

    for sig in cfg["events"]:
        df = rows_by_sig.get(sig["id"])
        if df is None or df.empty:
            continue
        drop = set()
        for other in cfg["events"]:                 # e.g. "auditor resigned" replaces "changed auditor"
            if other.get("replaces") == sig["id"]:
                drop |= found.get(other["id"], set())
        for _, r in df[~df["cik"].isin(drop)].iterrows():
            detail = f"{r['form']} filed {str(r['filed'])[:10]}"
            if r.get("quote"):
                detail += f': "{r["quote"]}"'
            flag(r["cik"], "Events", sig["id"], sig["label"], sig.get("weight", 1),
                 detail, r["url"], str(r["filed"])[:10])


def big_enough(companies, floats, st):
    """CIKs of listed companies whose public float clears the bar in redflags.yaml."""
    ciks = set(companies.index)
    if st.get("min_public_float"):
        ciks &= set(floats[floats >= st["min_public_float"]].index)
    return ciks


def sentences_of(text):
    """Split a filing into sentences (paragraph breaks first, so headings and cover-page
    checkboxes don't get glued onto the next sentence)."""
    out = []
    for para in text.split("\n"):
        para = re.sub(r"\s+", " ", para).strip()
        out += re.split(r"(?<=[.;])\s+(?=[A-Z(\"“])", para)
    return [x for x in out if 25 <= len(x) <= 700]


def confirm(df, sig, max_reads):
    """Read each matching filing and find the sentence that proves the sign (every regex in
    `confirm` must match the same sentence). That sentence is quoted in the report. If the
    signal says required: true (default), filings with no such sentence are dropped: e.g. an
    8-K where the CFO is mentioned but someone else resigned."""
    pats = [re.compile(p, re.I) for p in sig["confirm"]]
    nots = [re.compile(p, re.I) for p in sig.get("exclude", [])]
    required = sig.get("required", True)
    keep, quotes = [], []
    for i, (_, r) in enumerate(df.iterrows()):
        if i >= max_reads:                       # safety cap: keep the rest unread
            keep.append(True)
            quotes.append("")
            continue
        quote = ""
        try:
            for sent in sentences_of(fetch_text(r["doc_url"])):
                if all(p.search(sent) for p in pats) and not any(p.search(sent) for p in nots):
                    quote = quote or sent.strip()          # first match, but prefer a real
                    if len(sent) >= 60:                    # sentence over a short heading
                        quote = sent.strip()
                        break
        except Exception as e:  # noqa: BLE001  (can't read it: keep it, unquoted)
            print(f"  could not read {r['doc_url']}: {e}")
            keep.append(True)
            quotes.append("")
            continue
        if len(quote) > 300:
            quote = quote[:297] + "..."
        keep.append(bool(quote) or not required)
        quotes.append(quote.replace("|", "/").replace("[", "(").replace("]", ")"))
    df = df.assign(quote=quotes)
    return df[keep]


# ---------------------------------------------------------------------------
# 2. Accounting: XBRL frames for every company
# ---------------------------------------------------------------------------
REV_CONCEPTS = ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues",
                "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet"]


def pick(concepts, period, taxonomy="us-gaap"):
    """First concept wins for each company (companies use different names for the same line)."""
    out = pd.Series(dtype=float)
    for c in reversed(concepts):                    # preferred concept goes last and overwrites
        s = frame(taxonomy, c, "USD", period)
        out = s.combine_first(out) if len(out) else s
    return out


def run_accounting(cfg):
    acfg = cfg["accounting"]
    rows = {}
    for y, q in reversed(recent_quarters(2)):       # older quarter first, newer overwrites
        rev_now = pick(REV_CONCEPTS, f"CY{y}Q{q}")
        rev_ago = pick(REV_CONCEPTS, f"CY{y - 1}Q{q}")
        ar_now = pick(["AccountsReceivableNetCurrent", "ReceivablesNetCurrent"], f"CY{y}Q{q}I")
        ar_ago = pick(["AccountsReceivableNetCurrent", "ReceivablesNetCurrent"], f"CY{y - 1}Q{q}I")
        inv_now = pick(["InventoryNet"], f"CY{y}Q{q}I")
        inv_ago = pick(["InventoryNet"], f"CY{y - 1}Q{q}I")
        df = pd.concat({"rev": rev_now, "rev_ago": rev_ago, "ar": ar_now, "ar_ago": ar_ago,
                        "inv": inv_now, "inv_ago": inv_ago}, axis=1)
        df = df[(df["rev"] >= acfg["min_quarter_revenue"]) & (df["rev_ago"] > 0)]
        df["quarter"] = f"Q{q} {y}"
        for cik, r in df.iterrows():
            rows[cik] = r
    if not rows:
        log("accounting", "FAIL", "no XBRL data returned")
        return pd.DataFrame()
    df = pd.DataFrame.from_dict(rows, orient="index")
    df["rev_g"] = (df["rev"] / df["rev_ago"] - 1) * 100
    n_ar = n_inv = 0
    for key, now, ago, label, what in (
            ("receivables", "ar", "ar_ago", "Receivables growing faster than sales", "Receivables"),
            ("inventory", "inv", "inv_ago", "Inventory growing faster than sales", "Inventory")):
        k = acfg[key]
        g = (df[now] / df[ago] - 1) * 100
        gap = g - df["rev_g"]
        days_up = ((df[now] / df["rev"]) / (df[ago] / df["rev_ago"]) - 1) * 100
        hit = (df[ago] > 0) & (g >= k["min_growth_pct"]) & (gap >= k["min_gap_pct"]) \
            & (days_up >= k.get("min_days_increase_pct", 0)) \
            & (df[now] >= 0.05 * df["rev"])         # ignore tiny balances
        for cik in df.index[hit]:
            r = df.loc[cik]
            days_now = r[now] / r["rev"] * 91
            days_ago = r[ago] / r["rev_ago"] * 91
            w = k["weight"] + (1 if gap[cik] >= 2 * k["min_gap_pct"] else 0)
            flag(cik, "Accounting", key, label, w,
                 f"{r['quarter']}: {what} {g[cik]:+.0f}% vs revenue {r['rev_g']:+.0f}% YoY "
                 f"({days_ago:.0f} -> {days_now:.0f} days of sales)",
                 f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={int(cik)}&type=10-Q",
                 severity=days_up[cik])
            n_ar += key == "receivables"
            n_inv += key == "inventory"
    log("accounting:receivables", "PASS", f"{n_ar} flagged of {df['ar'].notna().sum()} companies with data")
    log("accounting:inventory", "PASS", f"{n_inv} flagged of {df['inv'].notna().sum()} companies with data")

    # Profit that doesn't turn into cash: last full calendar year with most 10-Ks filed.
    year = TODAY.year - 1 if TODAY.month >= 4 else TODAY.year - 2
    k = acfg["cash_conversion"]
    ni = frame("us-gaap", "NetIncomeLoss", "USD", f"CY{year}")
    cfo = frame("us-gaap", "NetCashProvidedByUsedInOperatingActivities", "USD", f"CY{year}")
    both = pd.concat({"ni": ni, "cfo": cfo}, axis=1).dropna()
    # Banks' and insurers' operating cash flow swings with loans and policy reserves, so the
    # test means nothing for them: drop anyone reporting insurance or bank-interest lines.
    fin = set()
    for c in ("PolicyholderBenefitsAndClaimsIncurredNet", "PremiumsEarnedNet",
              "InterestAndDividendIncomeOperating", "NoninterestIncome"):
        fin |= set(frame("us-gaap", c, "USD", f"CY{year}").index)
    both = both[~both.index.isin(fin)]
    both = both[(both["ni"] >= 50e6) & (both["cfo"] < k["max_cfo_to_net_income"] * both["ni"])]
    for cik, r in both.iterrows():
        w = k["weight"] + (1 if r["cfo"] < 0 else 0)
        flag(cik, "Accounting", "cash_conversion", "Profit not turning into cash", w,
             f"FY{year}: net income {money(r['ni'])} but operating cash flow {money(r['cfo'])}",
             f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={int(cik)}&type=10-K",
             severity=(r["ni"] - r["cfo"]) / r["ni"] * 100)
    log("accounting:cash_conversion", "PASS", f"{len(both)} flagged (FY{year}, net income >= $50M)")


# ---------------------------------------------------------------------------
# 3. Insider selling: OpenInsider (reads SEC Form 4s)
# ---------------------------------------------------------------------------
def run_insiders(cfg, companies):
    k = cfg["insiders"]
    fd = 7 if k["lookback_days"] <= 7 else 14 if k["lookback_days"] <= 14 else 30
    url = ("http://openinsider.com/screener?s=&o=&pl=&ph=&ll=&lh=&fd={fd}&fdr=&td=0&tdr=&fdlyl=&fdlyh="
           "&daysago=&xs=1&vl={vl}&vh=&ocl=&och=&sic1=-1&sicl=100&sich=9999&grp=0&nfl=&nfh=&nil=&nih="
           "&nol=&noh=&v2l=&v2h=&oc2l=&oc2h=&sortcol=0&cnt=1000&page={page}")
    pages = []
    for page in range(1, 6):                  # 1,000 rows per page; a busy fortnight has more
        html = requests.get(url.format(fd=fd, vl=int(k["min_trade_usd"] / 1000), page=page),
                            headers={"User-Agent": common.user_agent()}, timeout=60).text
        try:
            p = pd.read_html(io.StringIO(html), attrs={"class": "tinytable"})[0]
        except ValueError:                    # no table = past the last page
            break
        pages.append(p)
        if len(p) < 1000:
            break
        time.sleep(1)
    df = pd.concat(pages, ignore_index=True)
    df.columns = [str(c).replace("\xa0", " ").strip() for c in df.columns]
    df = df.rename(columns={"Insider Name": "insider", "Title": "title", "Ticker": "ticker",
                            "Company Name": "company", "Value": "value", "Filing Date": "filed",
                            "ΔOwn": "own_chg", "Trade Type": "type"})
    df["value"] = pd.to_numeric(df["value"].astype(str).str.replace(r"[^\d.]", "", regex=True), errors="coerce")
    df["own_chg"] = pd.to_numeric(df.get("own_chg", pd.Series(dtype=str)).astype(str)
                                  .str.replace(r"[^\d.\-]", "", regex=True), errors="coerce")
    df["filed"] = pd.to_datetime(df["filed"], errors="coerce")
    df = df[df["filed"] >= pd.Timestamp(TODAY - dt.timedelta(days=k["lookback_days"]))]
    df["ticker"] = df["ticker"].astype(str).str.upper().str.strip()
    df["boss"] = df["title"].astype(str).str.contains(r"\bCEO\b|\bCFO\b|Chief Exec|Chief Fin", case=False)

    t2cik = {t: c for c, t in companies["ticker"].items()}
    n = 0
    for t, g in df.groupby("ticker"):
        total = g["value"].sum()
        insiders = g["insider"].nunique()
        boss_cut = g.loc[g["boss"], "own_chg"].min()            # most negative % change by CEO/CFO
        big_cut = pd.notna(boss_cut) and boss_cut <= -k["big_stake_cut_pct"]
        if total < k["min_total_usd"] or not (insiders >= k["min_insiders"] or big_cut):
            continue
        if t not in t2cik:
            continue
        titles = ", ".join(sorted(set(map(str, g["title"])))[:5])
        w = k["weight"] + (insiders >= k["min_insiders"]) + bool(big_cut) + (total >= 10e6)
        detail = f"{insiders} insider(s) sold {money(total)} ({titles})"
        if big_cut:
            detail += f"; a CEO/CFO cut their stake {boss_cut:.0f}%"
        flag(t2cik[t], "Insiders", "insider_selling", "Insider selling cluster", int(w), detail,
             f"http://openinsider.com/{t}", str(g["filed"].max().date()))
        n += 1
    log("insiders", "PASS", f"{n} companies ({len(df)} qualifying sales)")


# ---------------------------------------------------------------------------
# Ranking and report
# ---------------------------------------------------------------------------
def build(cfg, companies, floats):
    st = cfg["settings"]
    if not FLAGS:
        return pd.DataFrame(), pd.DataFrame()
    f = pd.DataFrame(FLAGS)
    f = f[f["cik"].isin(companies.index)].copy()                    # listed companies only
    f["ticker"] = f["cik"].map(companies["ticker"])
    f["company"] = f["cik"].map(companies["name"]).str.title()
    f["public_float"] = f["cik"].map(floats)
    if st.get("min_public_float"):
        f = f[f["public_float"].fillna(0) >= st["min_public_float"]]
    # Blank-check shells (SPACs) change auditors and file late routinely; drop them.
    f = f[~f["company"].str.contains(r"\bAcquisition (?:Corp|Co\b|Company|Inc|Ltd)", case=False, regex=True)]
    f["run_date"] = TODAY.isoformat()

    hist_path = os.path.join(OUT, "history.csv")
    hist = pd.read_csv(hist_path) if os.path.exists(hist_path) else pd.DataFrame(columns=["ticker", "signal", "run_date"])
    hist = hist[hist["run_date"].astype(str) < TODAY.isoformat()]   # a re-run replaces today's rows
    seen = set(zip(hist["ticker"], hist["signal"]))
    f["new"] = [(t, s) not in seen for t, s in zip(f["ticker"], f["signal"])]
    first = hist.groupby("ticker")["run_date"].min().to_dict() if len(hist) else {}
    keep = ["run_date", "ticker", "cik", "company", "group", "signal", "label", "weight", "detail", "link", "filed"]
    pd.concat([hist, f[keep]], ignore_index=True).to_csv(hist_path, index=False)

    rank = []
    for t, g in f.groupby("ticker"):
        g = g.sort_values("weight", ascending=False)
        rank.append({"ticker": t, "company": g["company"].iloc[0], "public_float": g["public_float"].iloc[0],
                     "score": int(g["weight"].sum()), "groups": g["group"].nunique(),
                     "group_names": ", ".join(sorted(set(g["group"]))),
                     "signs": "; ".join(g["label"]), "new": bool(g["new"].any()),
                     "first_flagged": first.get(t, TODAY.isoformat())})
    rank = pd.DataFrame(rank).sort_values(["groups", "score", "public_float"], ascending=False)
    rank.to_csv(os.path.join(OUT, "ranking_latest.csv"), index=False)
    return f, rank


def report(cfg, f, rank, days, watch):
    top_n = cfg["settings"].get("top_n", 25)
    start = (TODAY - dt.timedelta(days=days)).isoformat()
    L = [f"# Short-idea red flags: {TODAY}", "",
         f"Events from SEC filings {start} to {TODAY}; accounting from each company's latest 10-Q; "
         f"insider sales filed in the last {cfg['insiders']['lookback_days']} days. Listed US companies "
         f"with public float of at least {money(cfg['settings'].get('min_public_float', 0))}. "
         "Score = sum of the weights of a company's signs (see redflags.yaml). "
         "**NEW** = first time this company showed this sign.", ""]
    if rank.empty:
        return "\n".join(L + ["_Nothing flagged this week._", ""] + status_lines())

    def row(r):
        return (f"| {r['company']}{' **NEW**' if r['new'] else ''} | {r['ticker']} | {money(r['public_float'])} "
                f"| {r['score']} | {r['group_names']} | {r['signs']} |")

    hdr = ["| Company | Ticker | Public float | Score | Groups | Signs |", "|---|---|---|---|---|---|"]
    serious = set(f.loc[(f["group"] == "Events") & (f["weight"] >= 8), "ticker"])
    stacked = rank[(rank["groups"] >= 2) | rank["ticker"].isin(serious)].sort_values(["score", "public_float"], ascending=False)
    L += ["## Best short leads this week", "",
          "Signs in two or more groups (events, accounting, insiders), or one very serious sign "
          "(restatement, auditor quitting). Highest score first. "
          "Start here.", ""]
    L += (hdr + [row(r) for _, r in stacked.head(top_n).iterrows()]) if len(stacked) else ["_None this week._"]
    L.append("")

    if len(stacked):
        L += ["### What's behind each lead", ""]
        for _, r in stacked.head(top_n).iterrows():
            L.append(f"**{r['company']} ({r['ticker']})**")
            for _, x in f[f["ticker"] == r["ticker"]].sort_values("weight", ascending=False).iterrows():
                L.append(f"- {x['label']}: {x['detail']} ([source]({x['link']}))")
            L.append("")

    if watch:
        mine = rank[rank["ticker"].isin(watch)]
        L += ["## Your watchlist", ""]
        L += (hdr + [row(r) for _, r in mine.iterrows()]) if len(mine) else ["_No red flags on your watchlist names._"]
        L.append("")

    for group, title, blurb in (
            ("Events", "Events this week", "One row per company and sign, most serious first."),
            ("Accounting", "Accounting red flags", "From the latest quarter. \"Days of sales\" = "
             "the balance divided by a day's revenue; rising means cash is getting stuck."),
            ("Insiders", "Insider selling", "Sales are much weaker evidence than buys (people sell for taxes, "
             "houses, planned 10b5-1 programs). Matters most next to other signs or when a CEO/CFO dumps a big stake.")):
        g = f[f["group"] == group].sort_values(["weight", "severity", "public_float"], ascending=False)
        L += [f"## {title} ({len(g)})", "", blurb, ""]
        if g.empty:
            L += ["_None._", ""]
            continue
        L += ["| Company | Ticker | Public float | Sign | Detail |", "|---|---|---|---|---|"]
        for _, x in g.head(top_n * 2 if group == "Events" else top_n).iterrows():
            L.append(f"| {x['company']}{' **NEW**' if x['new'] else ''} | {x['ticker']} | {money(x['public_float'])} "
                     f"| {x['label']} | [{x['detail']}]({x['link']}) |")
        if len(g) > (top_n * 2 if group == "Events" else top_n):
            L.append(f"\n_Plus {len(g) - (top_n * 2 if group == 'Events' else top_n)} more in ranking_latest.csv / history.csv._")
        L.append("")

    L += ["## What to do with a lead", "",
          "1. Open the source filing and read the actual paragraph (the scanner only knows the words matched).",
          "2. Ask Claude to run the **forensic-lead-hunter** skill on the ticker: it checks whether the line items "
          "tell the same story (e.g. receivables vs revenue vs cash flow).",
          "3. Check short interest and borrow cost before getting attached: a crowded short is a weaker pitch.",
          "4. If it holds up, **consensus-variant-view** finds what the Street is missing, and **pitch-coach** runs the pitch.", ""]
    return "\n".join(L + status_lines())


def status_lines():
    L = ["## Did every check work?", "", "| Check | Status | Note |", "|---|---|---|"]
    L += [f"| {c} | {ok} | {n} |" for c, ok, n in STATUS]
    return L + [""]


def watchlist_tickers():
    try:
        with open(os.path.join(ROOT, "watchlist.yaml")) as fh:
            w = yaml.safe_load(fh) or {}
        items = w.get("companies", w) if isinstance(w, dict) else w
        return {str(c.get("ticker", "")).upper() for c in items if isinstance(c, dict)}
    except Exception:  # noqa: BLE001
        return set()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--days", type=int, help="days back to search for events (default from redflags.yaml)")
    ap.add_argument("--only", choices=["events", "accounting", "insiders"])
    a = ap.parse_args()
    with open(os.path.join(ROOT, "redflags.yaml")) as fh:
        cfg = yaml.safe_load(fh)
    days = a.days or cfg["settings"].get("days_back", 8)
    os.makedirs(os.path.join(OUT, "reports"), exist_ok=True)

    companies = load_companies()
    try:
        floats = load_public_float()
        log("public float lookup", "PASS", f"{len(floats)} companies")
    except Exception as e:  # noqa: BLE001
        floats = pd.Series(dtype=float)
        log("public float lookup", "FAIL", str(e)[:200])

    for name, fn in (("events", lambda: run_events(cfg, days, companies, floats)),
                     ("accounting", lambda: run_accounting(cfg)),
                     ("insiders", lambda: run_insiders(cfg, companies))):
        if a.only and a.only != name:
            continue
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            log(name, "FAIL", f"{type(e).__name__}: {e}"[:200])
            traceback.print_exc()

    f, rank = build(cfg, companies, floats)
    md = report(cfg, f, rank, days, watchlist_tickers())
    for p in (os.path.join(OUT, "LATEST.md"), os.path.join(OUT, "reports", f"{TODAY}.md")):
        with open(p, "w") as fh:
            fh.write(md)
    with open(os.path.join(OUT, "run_log.csv"), "a") as fh:
        if fh.tell() == 0:
            fh.write("run_date,check,status,note\n")
        for c, ok, n in STATUS:
            fh.write(f"{TODAY},{c},{ok},\"{str(n).replace(chr(34), chr(39))}\"\n")
    print(f"\n{len(rank)} companies flagged. Report: data/redflags/LATEST.md")


if __name__ == "__main__":
    main()
