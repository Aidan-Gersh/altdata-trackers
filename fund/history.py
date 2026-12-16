"""
history.py: rebuilds YEARS of past signal events from free sources, so the backtest can test
whether each signal actually made money before we trust it with (paper) capital.

Which signals can be rebuilt, and how:
    insider_cluster  OpenInsider screener, month by month (open-market purchases >= $25k), then
                     the same cluster rule as insider_clusters.py (3+ insiders, or 2 with the
                     CEO/CFO, within 10 days, $200k+). Event date = the filing date that completed
                     the cluster (the day the market could first know).
    activist_13d /   SEC full-text search for original Schedule 13D filings; known activist names
    stake_13d        from smartmoney.yaml.
    distress         SEC full-text search with the phrases in distress_signals.yaml (Chapter 11
                     filers become "do not trade" exclusions instead of shorts).
    accounting_redflag  SEC full-text search with the "events" in redflags.yaml (restatements,
                     auditor resignations, CFO exits, late filings, investigations...).
    comment_letter   SEC comment letters (form UPLOAD). Proxy: a company getting its 2nd (or 3rd+)
                     letter within a year, i.e. the SEC didn't accept the first answer.
    lockup_expiry    Nasdaq's free IPO calendar: priced IPOs of $50M+, lock-up assumed 180 days.
    exit_*           The exit-sign tracker's searches (exits.yaml "backtest:"): finance chief leaving
                     "effective immediately" / with an interim / retiring, Big 4 auditor out, auditor
                     quit, restatement, late 10-K / 10-Q, late filing citing a review, fiscal year
                     change, segment recast. exit_chain = a finance exit followed within 180 days by a
                     late filing, restatement or auditor exit (event date = the follow-on filing).
    analyst_sour /   The earnings call scorer's own backtest file (data/calls/backtest_calls.csv,
    analyst_warm     12k+ calls since 2023) plus its weekly cache. Nothing to download.

Each (signal, month) is downloaded once and saved in data/fund/backtest/, so later runs only
fetch the newest month. A time budget stops the first big download partway; the next run
continues where it stopped.

KNOWN BIASES (printed in the report too):
    * Survivorship: Yahoo has no prices for most delisted companies, and the SEC ticker list only
      has companies listed today. Bankrupt or acquired companies mostly drop out, which HURTS
      short signals in the test (their biggest winners vanish).
    * Text search finds the words, it doesn't read the filing; some hits are boilerplate.
"""
import datetime as dt
import os
import re
import sys
import time
import traceback

import pandas as pd
import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from altdata import common   # noqa: E402

OUT = os.path.join(ROOT, "data", "fund", "backtest")
EFTS = "https://efts.sec.gov/LATEST/search-index"
COLS = ["date", "ticker", "signal", "strength", "company", "detail", "link", "source"]
EXTRA = ["bankrupt"]        # pseudo-signal: Chapter 11 filers (exclusion list)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def months_between(start, end):
    y, m = start.year, start.month
    while (y, m) <= (end.year, end.month):
        yield y, m
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def month_bounds(y, m):
    a = dt.date(y, m, 1)
    b = (dt.date(y + 1, 1, 1) if m == 12 else dt.date(y, m + 1, 1)) - dt.timedelta(days=1)
    return a, b


def fts(forms, start, end, query=None, max_hits=3000):
    """SEC full-text search: one row per document hit, with every company named on it."""
    params = {"forms": forms, "dateRange": "custom", "startdt": str(start), "enddt": str(end)}
    if query:
        params["q"] = query
    rows, frm = [], 0
    while frm < max_hits:
        params["from"] = frm
        data = common.get_json(EFTS, params=params, tries=4)
        hits = data.get("hits", {}).get("hits", [])
        total = data.get("hits", {}).get("total", {}).get("value", 0)
        if not hits:
            break
        for h in hits:
            s = h["_source"]
            adsh, fname = h["_id"].split(":", 1)
            ciks = [int(c) for c in (s.get("ciks") or [])]
            if not ciks:
                continue
            rows.append(dict(accession=adsh, ciks=ciks,
                             names=[re.sub(r"\s*\(.*$", "", n).strip() for n in (s.get("display_names") or [])],
                             form=s.get("form") or s.get("file_type") or "", filed=s.get("file_date"),
                             items=",".join(s.get("items") or []), doc_type=(s.get("file_type") or "").upper(),
                             url=f"https://www.sec.gov/Archives/edgar/data/{ciks[0]}/{adsh.replace('-', '')}/{adsh}-index.htm"))
        frm += len(hits)
        if frm >= total:
            break
        time.sleep(0.2)
    return pd.DataFrame(rows)


_TICK = None


def sec_tickers():
    """cik -> (ticker, name) for listed companies (the SEC's current list)."""
    global _TICK
    if _TICK is None:
        d = common.get_json("https://www.sec.gov/files/company_tickers_exchange.json")
        df = pd.DataFrame(d["data"], columns=d["fields"])
        df = df[df["exchange"].isin(["NYSE", "Nasdaq", "NYSE American", "NYSE MKT", "CBOE", "NYSE Arca"])]
        _TICK = df.drop_duplicates("cik").set_index("cik")
    return _TICK


def _ev(rows):
    df = pd.DataFrame(rows, columns=COLS)
    if len(df):
        df["date"] = pd.to_datetime(df["date"], errors="coerce", format="mixed").dt.normalize()
        df = df.dropna(subset=["date"])
    return df


def _filter_docs(df, items=None, contracts=False):
    if df.empty:
        return df
    if items:
        want = set(items)
        df = df[df["items"].apply(lambda s: bool(want & set(str(s).split(","))))]
    if not contracts:
        df = df[~df["doc_type"].str.match(r"EX-(10|4|3|2|1)\b")]
    return df[~df["form"].astype(str).str.endswith("/A")]


# ---------------------------------------------------------------------------
# 1. Insider clusters (OpenInsider)
# ---------------------------------------------------------------------------
OI = ("http://openinsider.com/screener?s=&o=&pl=&ph=&ll=&lh=&fd=-1&fdr={a}+-+{b}&td=0&tdr=&fdlyl=&fdlyh="
      "&daysago=&xp=1&xs=0&vl=25&vh=&ocl=&och=&sic1=-1&sicl=100&sich=9999&grp=0&nfl=&nfh=&nil=&nih="
      "&nol=&noh=&v2l=&v2h=&oc2l=&oc2h=&sortcol=0&cnt=1000&page={p}")
BOSS = re.compile(r"\bCEO\b|\bCFO\b|Chief Exec|Chief Fin|\bPres\b|President", re.I)


def openinsider_range(a, b):
    import io
    import requests
    frames = []
    for p in range(1, 8):
        url = OI.format(a=a.strftime("%m/%d/%Y"), b=b.strftime("%m/%d/%Y"), p=p)
        df = None
        for attempt in range(3):
            html = requests.get(url, headers={"User-Agent": common.user_agent()}, timeout=90).text
            if "tinytable" not in html:
                break
            try:
                df = pd.read_html(io.StringIO(html), attrs={"class": "tinytable"}, flavor="lxml")[0]
                break
            except ValueError:          # page came back cut off: wait and ask again
                time.sleep(15 * (attempt + 1))
        if df is None:
            if "tinytable" in html:
                raise RuntimeError("OpenInsider returned a broken page 3 times")
            break
        df.columns = [str(c).replace("\xa0", " ").strip() for c in df.columns]
        frames.append(df)
        if len(df) < 1000:
            break
        time.sleep(1.0)
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)
    df = df.rename(columns={"Filing Date": "filed", "Trade Date": "traded", "Ticker": "ticker", "Company Name": "company",
                            "Insider Name": "insider", "Title": "title", "Price": "price", "Qty": "qty", "Value": "value"})
    for c in ["price", "qty", "value"]:
        df[c] = pd.to_numeric(df[c].astype(str).str.replace(r"[^\d.\-]", "", regex=True), errors="coerce")
    df["filed"] = pd.to_datetime(df["filed"], errors="coerce", format="mixed")
    df["traded"] = pd.to_datetime(df["traded"], errors="coerce", format="mixed")
    df["ticker"] = df["ticker"].astype(str).str.upper().str.strip()
    return df.dropna(subset=["filed", "traded"])


def insider_month(y, m, cfg):
    a, b = month_bounds(y, m)
    buys = openinsider_range(a - dt.timedelta(days=20), b)
    if buys.empty:
        return _ev([])
    buys = buys[buys["value"].abs() >= cfg.get("min_trade_usd", 25000)]
    rows = []
    for t, g in buys.groupby("ticker"):
        g = g.sort_values("filed")
        last_event = None
        for r in g[(g["filed"].dt.date >= a) & (g["filed"].dt.date <= b)].itertuples():
            if last_event is not None and (r.filed - last_event).days < 30:
                continue
            w = g[(g["traded"] >= r.traded - pd.Timedelta(days=cfg.get("cluster_window_days", 10)))
                  & (g["traded"] <= r.traded + pd.Timedelta(days=3)) & (g["filed"] <= r.filed)]
            people = w.groupby("insider").agg(title=("title", "first"), value=("value", "sum"))
            n = len(people)
            boss = people["title"].astype(str).str.contains(BOSS).any()
            total = people["value"].sum()
            need = cfg.get("min_insiders_with_ceo_cfo", 2) if boss else cfg.get("min_insiders", 3)
            if n < need or total < cfg.get("min_total_usd", 200000):
                continue
            strength = 0.45 + 0.15 * max(0, n - 2) + 0.2 * boss + 0.1 * (total >= 1e6)
            rows.append([r.filed, t, "insider_cluster", min(1, strength), r.company,
                         f"{n} insiders bought ${total / 1e6:.2f}M (CEO/CFO: {'yes' if boss else 'no'}).",
                         f"http://openinsider.com/{t}", "history"])
            last_event = r.filed
    return _ev(rows)


# ---------------------------------------------------------------------------
# 2. 13D stakes
# ---------------------------------------------------------------------------
def thirteen_d_month(y, m, known):
    a, b = month_bounds(y, m)
    try:
        df = fts("SC 13D,SCHEDULE 13D", a, b)
    except Exception:   # noqa: BLE001  (the SEC sometimes insists on search words)
        df = fts("SC 13D,SCHEDULE 13D", a, b, query='"purpose of transaction"')
    if df.empty:
        return _ev([])
    df = df[~df["form"].astype(str).str.endswith("/A")].drop_duplicates("accession")
    tk = sec_tickers()
    rows = []
    for r in df.itertuples():
        tgt = [(c, n) for c, n in zip(r.ciks, r.names) if c in tk.index]
        if not tgt:
            continue
        inv = "; ".join(n for c, n in zip(r.ciks, r.names) if c != tgt[0][0])[:120]
        hit = next((k for k in known if re.search(r"\b" + re.escape(k), inv, re.I)), None)
        sig, st = ("activist_13d", 1.0) if hit else ("stake_13d", 0.7)
        rows.append([r.filed, tk.loc[tgt[0][0], "ticker"], sig, st, tgt[0][1],
                     f"{hit or inv} filed a 13D on {tgt[0][1].rstrip('.')}.", r.url, "history"])
    return _ev(rows)


# ---------------------------------------------------------------------------
# 3 + 4. Distress and accounting red flags (SEC full-text search)
# ---------------------------------------------------------------------------
def phrase_month(y, m, sigs, signal_id, scale, contracts_key="include_contracts"):
    """Search every phrase for one month. Saves ONE ROW PER FILING (company, sign, date); the
    company's score is built up filing by filing later (cumulate_scores), so an event never uses
    a filing from later in the month (no hindsight)."""
    a, b = month_bounds(y, m)
    tk = sec_tickers()
    hits = []
    for s in sigs:
        qs = s.get("query")
        qs = qs if isinstance(qs, list) else [qs]
        for q in qs:
            df = fts(s["forms"], a, b, query=q, max_hits=s.get("max_hits", 1000))
            df = _filter_docs(df, s.get("items"), s.get(contracts_key, False))
            if df.empty:
                continue
            df["cik"] = df["ciks"].str[0]
            df["sig"] = s["id"]
            df["w"] = s.get("weight", 1)
            hits.append(df[["cik", "sig", "w", "filed", "url"]])
            time.sleep(0.2)
    if not hits:
        return _ev([])
    h = pd.concat(hits).sort_values("filed").drop_duplicates(["cik", "sig"])
    h = h[h["cik"].isin(tk.index)]
    rows = []
    for r in h.itertuples():
        t, name = tk.loc[r.cik, "ticker"], tk.loc[r.cik, "name"]
        if signal_id == "distress" and r.sig == "chapter11":
            rows.append([r.filed, t, "bankrupt", 1.0, name, "chapter11", r.url, "history"])
        else:
            # strength holds the sign's raw weight for now; cumulate_scores turns it into 0-1
            rows.append([r.filed, t, signal_id, float(r.w), name, r.sig, r.url, "history"])
    return _ev(rows)


def cumulate_scores(df, scale):
    """Per company per month: walk through its filings in date order, adding each new sign's
    weight. Each filing date becomes an event whose strength = score so far / scale."""
    if df.empty:
        return df
    df = df.sort_values("date")
    df["ym"] = df["date"].dt.to_period("M")
    out = []
    for (t, ym), g in df.groupby(["ticker", "ym"], sort=False):
        total, signs = 0.0, []
        for d, gd in g.groupby("date", sort=True):
            for r in gd.itertuples():
                if r.detail not in signs:
                    signs.append(r.detail)
                    total += float(r.strength)
            last = gd.iloc[-1]
            out.append([d, t, last["signal"], min(1.0, total / scale), last["company"],
                        f"Score {total:g}: {', '.join(x.replace('_', ' ') for x in signs)}.", last["link"], "history"])
    return pd.DataFrame(out, columns=COLS)


# ---------------------------------------------------------------------------
# 4b. Exit signs (exits.yaml "backtest:" list): one row per company per sign per month
# ---------------------------------------------------------------------------
def exits_month(y, m, sigs):
    a, b = month_bounds(y, m)
    tk = sec_tickers()
    hits = []
    for s in sigs:
        qs = s.get("query")
        qs = qs if isinstance(qs, list) else [qs]
        for q in qs:
            df = fts(s["forms"], a, b, query=q, max_hits=s.get("max_hits", 1000))
            df = _filter_docs(df, s.get("items"))
            if df.empty:
                continue
            df["cik"] = df["ciks"].str[0]
            df["sig"] = s["id"]
            hits.append(df[["cik", "sig", "filed", "url"]])
            time.sleep(0.2)
    if not hits:
        return _ev([])
    h = pd.concat(hits).sort_values("filed").drop_duplicates(["cik", "sig"])
    h = h[h["cik"].isin(tk.index)]
    rows = [[r.filed, tk.loc[r.cik, "ticker"], r.sig, 1.0, tk.loc[r.cik, "name"], r.sig, r.url, "history"]
            for r in h.itertuples()]
    return _ev(rows)


FINANCE_EXITS = {"exit_cfo_immediate", "exit_cfo_interim", "cfo_departure"}
FOLLOW_ONS = {"exit_late_10k", "exit_late_10q", "exit_late_review", "exit_nonreliance", "exit_auditor_quit",
              "exit_auditor_big4_out", "auditor_resigned", "auditor_change", "non_reliance"}


def exit_chains(rows, days=180):
    """A finance chief leaves, then within `days` the company files late, restates or loses its
    auditor. One event per finance exit, dated at the FIRST follow-on (when the chain is complete)."""
    if rows.empty:
        return _ev([])
    rows = rows.sort_values("date")
    out = []
    for t, g in rows.groupby("ticker"):
        ex = g[g["detail"].isin(FINANCE_EXITS)]
        fo = g[g["detail"].isin(FOLLOW_ONS)]
        if ex.empty or fo.empty:
            continue
        used = set()
        for e in ex.itertuples():
            nxt = fo[(fo["date"] > e.date) & (fo["date"] <= e.date + pd.Timedelta(days=days))]
            if nxt.empty:
                continue
            f = nxt.iloc[0]
            if f["date"] in used:
                continue
            used.add(f["date"])
            out.append([f["date"], t, "exit_chain", 1.0, f["company"],
                        f"{e.detail.replace('_', ' ')} on {e.date:%Y-%m-%d}, then {f['detail'].replace('_', ' ')}",
                        f["link"], "history"])
    return _ev(out)


# ---------------------------------------------------------------------------
# 5. SEC comment letters (repeat letters within a year)
# ---------------------------------------------------------------------------
def letters_month(y, m):
    """Raw list of SEC staff letters (UPLOAD) in one month (turned into events later, because
    'second letter within a year' needs the earlier months too)."""
    a, b = month_bounds(y, m)
    df = fts("UPLOAD", a, b, max_hits=9000)
    if df.empty:
        return pd.DataFrame(columns=["filed", "cik", "url"])
    df = df.drop_duplicates("accession")
    df["cik"] = df["ciks"].str[0]
    return df[["filed", "cik", "url"]]


def letters_to_events(letters):
    tk = sec_tickers()
    L = letters[letters["cik"].isin(tk.index)].copy()
    L["filed"] = pd.to_datetime(L["filed"], format="mixed")
    rows = []
    for cik, g in L.sort_values("filed").groupby("cik"):
        dates = list(g["filed"])
        for i, d in enumerate(dates):
            n = sum(1 for x in dates[:i + 1] if (d - x).days <= 365)
            if n >= 2:
                rows.append([d, tk.loc[cik, "ticker"], "comment_letter", 0.7 if n == 2 else 1.0, tk.loc[cik, "name"],
                             f"SEC letter #{n} within a year.", g["url"].iloc[i], "history"])
    return _ev(rows)


# ---------------------------------------------------------------------------
# 6. IPO lock-ups (Nasdaq IPO calendar)
# ---------------------------------------------------------------------------
def lockup_month(y, m, min_musd=50):
    """IPOs PRICED in month (y, m); the lock-up event is 180 days later (2 weeks before expiry)."""
    from events_calendar import nasdaq_month, is_spac, _num, _date
    d = nasdaq_month(y, m)
    rows = []
    for r in d.get("priced", []):
        if is_spac(r):
            continue
        pd_ = _date(r.get("pricedDate"))
        amt = (_num(r.get("dollarValueOfSharesOffered")) or 0) / 1e6
        if not pd_ or amt < min_musd:
            continue
        exp = pd_ + dt.timedelta(days=180)
        rows.append([exp - dt.timedelta(days=14), r.get("proposedTickerSymbol"), "lockup_expiry", 0.8, r.get("companyName"),
                     f"IPO priced {pd_} (${amt:,.0f}M); 180-day lock-up ends ~{exp}.", "https://www.nasdaq.com/market-activity/ipos",
                     "history"])
    return _ev(rows)


# ---------------------------------------------------------------------------
# The builder: fetch missing months, within a time budget
# ---------------------------------------------------------------------------
def build(cfg, budget_minutes=40, log=print, only=None):
    os.makedirs(OUT, exist_ok=True)
    start = pd.Timestamp(cfg["backtest"]["start"]).date()
    today = dt.date.today()
    done_p = os.path.join(OUT, "months_done.csv")
    done = pd.read_csv(done_p) if os.path.exists(done_p) else pd.DataFrame(columns=["job", "month", "fetched", "rows"])
    with open(os.path.join(ROOT, "smartmoney.yaml")) as f:
        sm = yaml.safe_load(f)
    known = sm.get("activists", {}).get("known_activists", [])
    with open(os.path.join(ROOT, "distress_signals.yaml")) as f:
        dist = yaml.safe_load(f)["signals"]
    with open(os.path.join(ROOT, "redflags.yaml")) as f:
        rf = yaml.safe_load(f)
    rf_events = [e for e in rf.get("events", []) if e.get("query")]
    try:
        with open(os.path.join(ROOT, "exits.yaml")) as f:
            ex_sigs = yaml.safe_load(f).get("backtest") or []
    except OSError:
        ex_sigs = []

    jobs = {
        "insider_cluster": lambda y, m: insider_month(y, m, sm.get("insiders", {})),
        "thirteen_d": lambda y, m: thirteen_d_month(y, m, known),
        # "_v2": one row per filing (the first version summed a whole month up front)
        "distress_v2": lambda y, m: phrase_month(y, m, dist, "distress", 15),
        "accounting_redflag_v2": lambda y, m: phrase_month(y, m, rf_events, "accounting_redflag", 10),
        "letters": letters_month,
        # lock-ups: IPOs priced up to 7 months before the start can expire inside the window
        "lockup_expiry": lockup_month,
        # v2: fiscal-year searches no longer match the Item 5.03 title on every bylaw 8-K
        "exit_signs_v2": lambda y, m: exits_month(y, m, ex_sigs),
    }
    t0 = time.time()
    status = []
    stopped_early = False
    for job, fn in jobs.items():
        if only and job not in only:
            continue
        p = os.path.join(OUT, f"raw_{job}.csv")
        have = pd.read_csv(p) if os.path.exists(p) else pd.DataFrame()
        jstart = start - dt.timedelta(days=210) if job == "lockup_expiry" else (start - dt.timedelta(days=370) if job == "letters" else start)
        n_new, n_fail = 0, 0
        for y, m in months_between(jstart, today):
            key = f"{y}-{m:02d}"
            _, mend = month_bounds(y, m)
            prev = done[(done["job"] == job) & (done["month"] == key)]
            if len(prev) and pd.Timestamp(prev["fetched"].iloc[-1]).date() >= mend + dt.timedelta(days=7):
                continue      # final: fetched well after the month ended
            if time.time() - t0 > budget_minutes * 60:
                stopped_early = True
                break
            try:
                df = fn(y, m)
                df["month"] = key
                if len(have) and "month" in have:
                    have = have[have["month"] != key]
                have = pd.concat([have, df], ignore_index=True)
                done = pd.concat([done[~((done["job"] == job) & (done["month"] == key))],
                                  pd.DataFrame([dict(job=job, month=key, fetched=today.isoformat(), rows=len(df))])])
                n_new += 1
            except Exception as e:   # noqa: BLE001
                n_fail += 1
                log(f"[FAIL] history {job} {key}: {type(e).__name__}: {e}")
                if n_fail <= 2:
                    traceback.print_exc()
                if n_fail >= 6:
                    break
        have.to_csv(p, index=False)
        done.to_csv(done_p, index=False)
        status.append((f"history: {job}", "PASS" if n_fail < 6 else "FAIL",
                       f"{n_new} months fetched, {n_fail} failed, {len(have)} rows saved"))
        log(f"history {job}: {n_new} months fetched, {n_fail} failed, {len(have)} rows")
        if stopped_early:
            status.append(("history: time budget", "PASS", "stopped early; the next run continues"))
            break
    return status, stopped_early


def load_events():
    """All rebuilt history as signal events (+ the 'bankrupt' pseudo-events)."""
    frames = []
    for job in ["insider_cluster", "thirteen_d", "lockup_expiry"]:
        p = os.path.join(OUT, f"raw_{job}.csv")
        if os.path.exists(p):
            df = pd.read_csv(p)
            if len(df):
                frames.append(df[COLS])
    for job, sid, scale in (("distress_v2", "distress", 15), ("accounting_redflag_v2", "accounting_redflag", 10)):
        p = os.path.join(OUT, f"raw_{job}.csv")
        if not os.path.exists(p):
            p = os.path.join(OUT, f"raw_{job[:-3]}.csv")       # older format, until v2 is downloaded
            if os.path.exists(p):
                frames.append(pd.read_csv(p)[COLS])
            continue
        df = pd.read_csv(p)
        if len(df):
            df["date"] = pd.to_datetime(df["date"], format="mixed", errors="coerce")
            df = df.dropna(subset=["date"])
            frames.append(df[df["signal"] == "bankrupt"][COLS])
            frames.append(cumulate_scores(df[df["signal"] == sid].copy(), scale))
    p = os.path.join(OUT, "raw_exit_signs_v2.csv")
    if os.path.exists(p):
        X = pd.read_csv(p)
        if len(X):
            X["date"] = pd.to_datetime(X["date"], format="mixed", errors="coerce")
            X = X.dropna(subset=["date"])
            frames.append(X[COLS])
            try:   # chains also use the red-flag history's CFO exits, auditor and restatement rows
                rp = os.path.join(OUT, "raw_accounting_redflag_v2.csv")
                R = pd.read_csv(rp) if os.path.exists(rp) else pd.DataFrame(columns=COLS)
                R["date"] = pd.to_datetime(R["date"], format="mixed", errors="coerce")
                R = R[R["detail"].isin(FINANCE_EXITS | FOLLOW_ONS)].dropna(subset=["date"])
                frames.append(exit_chains(pd.concat([X[COLS], R[COLS]], ignore_index=True)))
            except Exception as e:   # noqa: BLE001
                print("exit chains failed:", e)
    p = os.path.join(OUT, "raw_letters.csv")
    if os.path.exists(p):
        L = pd.read_csv(p)
        if len(L):
            try:
                frames.append(letters_to_events(L))
            except Exception as e:   # noqa: BLE001
                print("letters -> events failed:", e)
    # Analyst mood: no download needed. The earnings call backtest (calls_backtest.py) already
    # scored 12k+ past calls; each call is ranked only against calls held before it (no hindsight).
    try:
        from fund import live
        cfg_mood = {}
        try:
            with open(os.path.join(ROOT, "fund.yaml")) as f:
                cfg_mood = (yaml.safe_load(f) or {}).get("analyst_mood", {})
        except Exception:   # noqa: BLE001
            pass
        frames.append(live.mood_events(live.mood_table(cfg_mood), cfg_mood, source="history")[COLS])
    except Exception as e:   # noqa: BLE001
        print("analyst mood history failed:", e)
    if not frames:
        return pd.DataFrame(columns=COLS)
    ev = pd.concat(frames, ignore_index=True)
    ev["date"] = pd.to_datetime(ev["date"], errors="coerce", format="mixed").dt.normalize()
    ev["ticker"] = ev["ticker"].astype(str).str.upper().str.strip()
    ev = ev.dropna(subset=["date"])
    ev = ev[ev["ticker"].str.match(r"^[A-Z][A-Z0-9.\-]{0,6}$")]
    return ev.drop_duplicates(["date", "ticker", "signal"]).reset_index(drop=True)
