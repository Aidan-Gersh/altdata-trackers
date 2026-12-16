"""
earnings.py: the EARNINGS SEASON TRACKER. For every company you follow, after each earnings
report it answers the four questions a pitch judge asks first:

    1. Did they beat?        EPS and revenue vs the Wall Street consensus going into the print
    2. What about guidance?  Management's new forecast vs their previous forecast, and vs consensus
    3. How did the stock take it?   1-day move vs the market, how that compares with its usual
                                    earnings move, and the drift over the following week
    4. What's next?          Upcoming report dates, consensus, whether analysts have been
                             raising or cutting numbers, and the move the options market expects

It uses no Claude credits: plain Python on GitHub's free computers
(.github/workflows/earnings.yml, weekdays before the Monday digest email). Free data only:
    * Yahoo Finance via the free "yfinance" library: report dates, EPS estimates and actuals,
      revenue/EPS consensus, estimate revisions, quarterly revenue, prices, options
    * SEC EDGAR: the earnings press release itself (8-K item 2.02, exhibit 99.1), for guidance

WHY THE "SNAPSHOTS" MATTER
    Yahoo shows today's consensus, not what it was the day before a report. So every run saves
    the consensus to data/earnings/consensus_snapshots.csv. After a report, the tracker uses the
    LAST snapshot taken before the report as "what the Street expected". The first time a company
    reports after you add it, the EPS comparison still works (Yahoo keeps EPS history), but the
    revenue and guidance-vs-consensus comparisons need one snapshot from before the report.

WHICH COMPANIES
    Everything in watchlist.yaml, plus extra_tickers in earnings.yaml (peers, ideas).

OUTPUT (in data/earnings/)
    LATEST.md                   this run's report (also goes into the Monday digest email)
    reports/<date>.md           every report, kept forever
    results.csv                 one row per company per earnings report (open in Excel)
    consensus_snapshots.csv     consensus EPS/revenue on every run date (the time series)
    run_log.csv                 PASS/FAIL per company per run

HOW TO RUN BY HAND (from this folder in Terminal; GitHub does it for you)
    python earnings.py
    python earnings.py --only PODD,COCO
"""
import argparse
import datetime as dt
import os
import sys
import time
import traceback

import pandas as pd
import yaml

from altdata import guidance
from altdata.common import get, get_json

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "earnings")
TODAY = dt.date.today()
RUN_DATE = TODAY.isoformat()
LOG = []


def log(ticker, status, note=""):
    print(f"[{status}] {ticker}: {note}")
    LOG.append({"run_date": RUN_DATE, "ticker": ticker, "status": status, "note": str(note)[:400]})


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
def load_config():
    with open(os.path.join(ROOT, "earnings.yaml")) as f:
        cfg = yaml.safe_load(f) or {}
    with open(os.path.join(ROOT, "watchlist.yaml")) as f:
        wl = yaml.safe_load(f) or {}
    skip = {str(t).upper() for t in cfg.get("skip_tickers") or []}
    tickers = []
    for c in wl.get("companies") or []:
        t = str(c.get("ticker", "")).upper()
        if t and t not in skip and t not in tickers and c.get("earnings", True):
            tickers.append(t)
    for t in cfg.get("extra_tickers") or []:
        t = str(t).upper()
        if t not in skip and t not in tickers:
            tickers.append(t)
    cfg["tickers"] = tickers
    return cfg


def is_us(ticker):
    return "." not in ticker or ticker.endswith((".A", ".B"))


def benchmark_for(ticker, cfg):
    marks = cfg.get("benchmarks") or {"": "SPY"}
    for suffix, b in marks.items():
        if suffix and ticker.endswith(suffix):
            return b
    return marks.get("", "SPY")


# ---------------------------------------------------------------------------
# Small helpers for numbers and text
# ---------------------------------------------------------------------------
def num(x):
    try:
        x = float(x)
        return None if pd.isna(x) else x
    except (TypeError, ValueError):
        return None


def pct(x, signed=True, digits=1):
    if x is None:
        return "n/a"
    return f"{x * 100:+.{digits}f}%" if signed else f"{x * 100:.{digits}f}%"


CUR = {"": "$"}      # ticker -> currency symbol/code, filled in as companies are processed


def money(x, cur="$"):
    """Raw currency amount -> $1.23B / $456M (or 1.23B KRW for foreign companies)."""
    if x is None:
        return "n/a"
    a, pre, post = abs(x), (cur if cur == "$" else ""), ("" if cur == "$" else f" {cur}")
    if a >= 1e12:
        return f"{pre}{x / 1e12:,.2f}T{post}"
    if a >= 1e9:
        return f"{pre}{x / 1e9:,.2f}B{post}"
    if a >= 1e6:
        return f"{pre}{x / 1e6:,.0f}M{post}"
    return f"{pre}{x:,.0f}{post}"


def eps(x, cur="$"):
    if x is None:
        return "n/a"
    return f"${x:.2f}" if cur == "$" else f"{x:,.2f} {cur}"


def to_et(ts):
    """Any timestamp -> naive New York time."""
    ts = pd.Timestamp(ts)
    if ts.tzinfo is not None:
        ts = ts.tz_convert("America/New_York").tz_localize(None)
    return ts


def timing_of(ts):
    """Before the open / after the close / during market hours, from an ET timestamp."""
    if ts is None:
        return "unknown"
    hm = ts.hour * 60 + ts.minute
    if hm == 0:
        return "unknown"
    if hm < 9 * 60 + 30:
        return "before open"
    if hm >= 16 * 60:
        return "after close"
    return "during market"


# ---------------------------------------------------------------------------
# 1. Yahoo Finance data for one company
# ---------------------------------------------------------------------------
def yahoo(ticker):
    import yfinance as yf
    t = yf.Ticker(ticker)
    d = {"t": t}

    def grab(name, fn):
        try:
            d[name] = fn()
        except Exception as e:      # one missing piece shouldn't sink the rest
            d[name] = None
            d.setdefault("errors", []).append(f"{name}: {type(e).__name__}")

    grab("dates", lambda: t.get_earnings_dates(limit=16))
    grab("history", lambda: t.earnings_history)
    grab("eps_est", lambda: t.earnings_estimate)
    grab("rev_est", lambda: t.revenue_estimate)
    grab("trend", lambda: t.eps_trend)
    grab("revisions", lambda: t.eps_revisions)
    grab("income", lambda: t.quarterly_income_stmt)
    grab("calendar", lambda: t.calendar)
    # The end date of each estimate period ("0q" = the quarter not yet reported). yfinance
    # drops it from the tables above, so read it from the raw data it already downloaded.
    grab("end_dates", lambda: {i["period"]: i.get("endDate") for i in
                               t._analysis._fetch_earnings_trend().get("trend", [])})
    return d


def snapshot_rows(ticker, y, next_report):
    """Today's consensus for this company, one row per period (0q, +1q, 0y, +1y)."""
    rows = []
    ee, re_ = y.get("eps_est"), y.get("rev_est")
    ends = y.get("end_dates") or {}
    for period in ["0q", "+1q", "0y", "+1y"]:
        r = {"run_date": RUN_DATE, "ticker": ticker, "next_report": next_report, "period": period,
             "end_date": ends.get(period)}
        if isinstance(ee, pd.DataFrame) and period in ee.index:
            e = ee.loc[period]
            r.update(eps_avg=num(e.get("avg")), eps_low=num(e.get("low")), eps_high=num(e.get("high")),
                     eps_n=num(e.get("numberOfAnalysts")), eps_year_ago=num(e.get("yearAgoEps")))
        if isinstance(re_, pd.DataFrame) and period in re_.index:
            e = re_.loc[period]
            r.update(rev_avg=num(e.get("avg")), rev_low=num(e.get("low")), rev_high=num(e.get("high")),
                     rev_n=num(e.get("numberOfAnalysts")), rev_year_ago=num(e.get("yearAgoRevenue")))
        if len(r) > 5:
            rows.append(r)
    return rows


def report_dates(y):
    """Yahoo's earnings dates as a table: when (ET), estimate, actual, surprise. Newest first."""
    df = y.get("dates")
    if not isinstance(df, pd.DataFrame) or df.empty:
        return pd.DataFrame(columns=["when", "eps_est", "eps_act", "surprise"])
    out = pd.DataFrame({
        "when": [to_et(i) for i in df.index],
        "eps_est": [num(v) for v in df.get("EPS Estimate", pd.Series(index=df.index))],
        "eps_act": [num(v) for v in df.get("Reported EPS", pd.Series(index=df.index))],
        "surprise": [num(v) for v in df.get("Surprise(%)", pd.Series(index=df.index))],
    })
    return out.sort_values("when", ascending=False).reset_index(drop=True)


# ---------------------------------------------------------------------------
# 2. SEC: the earnings press releases (8-K item 2.02)
# ---------------------------------------------------------------------------
def sec_releases(ticker, n=2):
    """The last n earnings 8-Ks with filing time and press-release URL, newest first."""
    from altdata.edgar import cik_for
    from altdata.langdiff import exhibit_991_url
    cik = cik_for(ticker)
    r = get_json(f"https://data.sec.gov/submissions/CIK{cik:010d}.json")["filings"]["recent"]
    df = pd.DataFrame({"filed": r["filingDate"], "form": r["form"], "items": r.get("items"),
                       "accession": r["accessionNumber"], "doc": r["primaryDocument"],
                       "accepted": r.get("acceptanceDateTime")})
    df = df[(df["form"] == "8-K") & df["items"].fillna("").str.contains("2.02", regex=False)].head(n)
    out = []
    for _, row in df.iterrows():
        base = f"https://www.sec.gov/Archives/edgar/data/{cik}/{row['accession'].replace('-', '')}/"
        row = row.copy()
        row["base"], row["url"] = base, base + row["doc"]
        try:
            url = exhibit_991_url(row)
        except Exception:
            url = row["url"]
        # EDGAR's acceptance time is UTC (checked: Insulet's 7:00 AM ET release shows 12:01Z)
        acc = row["accepted"]
        when = to_et(pd.Timestamp(acc)) if acc else pd.Timestamp(row["filed"])
        out.append({"filed": row["filed"], "when": when, "release_url": url})
        time.sleep(0.3)
    return out


# ---------------------------------------------------------------------------
# 3. Prices and the stock's reaction
# ---------------------------------------------------------------------------
def download_prices(tickers):
    import yfinance as yf
    px = yf.download(sorted(set(tickers)), period="4y", interval="1d", auto_adjust=True,
                     progress=False, threads=True)
    close = px["Close"] if isinstance(px.columns, pd.MultiIndex) else px[["Close"]].rename(columns={"Close": tickers[0]})
    close.index = pd.to_datetime(close.index).tz_localize(None).normalize()
    # Yahoo sometimes drops a ticker from a big batch: retry those one at a time
    for t in sorted(set(tickers)):
        if t not in close.columns or close[t].dropna().empty:
            for attempt in range(3):
                time.sleep(2 + 3 * attempt)
                one = yf.Ticker(t).history(period="4y", interval="1d", auto_adjust=True)
                if not one.empty:
                    s = one["Close"]
                    s.index = pd.to_datetime(s.index).tz_localize(None).normalize()
                    close = close.join(s.rename(t), how="outer") if t not in close.columns else close.assign(**{t: s})
                    break
            else:
                log(t, "WARN", "no prices from Yahoo this run")
    return close


def reaction(close, bench, when, timing):
    """
    The move on the first full trading day after the news, vs the benchmark.
    Before the open / during the day: that same day. After the close: the next trading day.
    Returns dict or None.
    """
    s = close.dropna()
    if s.empty or when is None:
        return None
    day = pd.Timestamp(when).normalize()
    after = s.index[s.index > day] if timing == "after close" else s.index[s.index >= day]
    if len(after) == 0:
        return None
    rday = after[0]
    before = s.index[s.index < rday]
    if len(before) == 0:
        return None
    pday = before[-1]
    out = {"reaction_day": rday.date().isoformat(), "move_1d": s[rday] / s[pday] - 1}
    b = bench.dropna() if bench is not None else pd.Series(dtype=float)
    if rday in b.index and pday in b.index:
        out["bench_1d"] = b[rday] / b[pday] - 1
        out["rel_1d"] = out["move_1d"] - out["bench_1d"]
    later = s.index[s.index > rday]
    if len(later) >= 4:
        out["drift_5d"] = s[later[3]] / s[rday] - 1      # the 4 trading days after the reaction day
    out["since"] = s.iloc[-1] / s[pday] - 1
    return out


def usual_move(close, past):
    """Average absolute 1-day earnings move over past reports [(when, timing), ...]."""
    moves = []
    for when, timing in past:
        r = reaction(close, None, when, timing if timing != "unknown" else "before open")
        if r:
            moves.append(abs(r["move_1d"]))
    return (sum(moves) / len(moves), len(moves)) if moves else (None, 0)


def implied_move(y, after_day):
    """At-the-money straddle price / stock price for the first expiry after the report."""
    t = y["t"]
    exps = [e for e in (t.options or []) if pd.Timestamp(e) >= pd.Timestamp(after_day)]
    if not exps:
        return None
    ch = t.option_chain(exps[0])
    spot = num(t.fast_info["last_price"])
    if not spot:
        return None

    def mid(df):
        df = df.assign(d=(df["strike"] - spot).abs()).sort_values("d")
        r = df.iloc[0]
        b, a = num(r.get("bid")) or 0, num(r.get("ask")) or 0
        return (b + a) / 2 if b > 0 and a > 0 else num(r.get("lastPrice")) or 0, r["strike"]
    c, ks = mid(ch.calls)
    p, kp = mid(ch.puts)
    if not c or not p:
        return None
    return {"implied": (c + p) / spot, "expiry": exps[0]}


# ---------------------------------------------------------------------------
# 4. Putting one company together
# ---------------------------------------------------------------------------
def pre_report_snapshot(snaps, ticker, report_day):
    """The last consensus snapshot taken strictly before the report day."""
    if snaps is None or snaps.empty:
        return None
    s = snaps[(snaps["ticker"] == ticker) & (snaps["run_date"] < report_day.date().isoformat())]
    if s.empty:
        return None
    last = s["run_date"].max()
    return s[s["run_date"] == last].set_index("period")


def quarter_end(y, report_day, pre):
    h = y.get("history")
    if isinstance(h, pd.DataFrame) and not h.empty:
        q = [pd.Timestamp(i) for i in h.index if pd.Timestamp(i) < report_day and (report_day - pd.Timestamp(i)).days < 120]
        if q:
            return max(q)
    if pre is not None and "0q" in pre.index and isinstance(pre.loc["0q", "end_date"], str):
        return pd.Timestamp(pre.loc["0q", "end_date"])
    return None


def actual_revenue(y, qend, eps_act):
    """
    Revenue for the quarter just reported. Yahoo's full income statement can take a few weeks
    to update, so fall back to Yahoo's quick quarterly chart, which updates within a day or so.
    The chart only counts if its latest quarter's EPS equals the EPS just reported (so we never
    pass off last quarter's revenue as this quarter's).
    """
    inc = y.get("income")
    if isinstance(inc, pd.DataFrame) and not inc.empty and qend is not None:
        for row in ["Total Revenue", "Operating Revenue"]:
            if row in inc.index:
                for col in inc.columns:
                    if abs((pd.Timestamp(col) - qend).days) <= 10 and num(inc.loc[row, col]):
                        return num(inc.loc[row, col])
    try:
        e = y["t"]._analysis._fetch(["earnings"])["quoteSummary"]["result"][0]["earnings"]
        if os.environ.get("EARNINGS_DEBUG"):
            import json
            os.makedirs(os.path.join(OUT, "_debug"), exist_ok=True)
            with open(os.path.join(OUT, "_debug", f"{y['t'].ticker}_earnings.json"), "w") as f:
                json.dump(e, f, indent=1, default=str)
        fc, ec = e["financialsChart"]["quarterly"], e["earningsChart"]["quarterly"]

        def raw(v):          # Yahoo sends either 1.23 or {"raw": 1.23, "fmt": "1.23"}
            return num(v.get("raw") if isinstance(v, dict) else v)
        if fc and ec and fc[-1]["date"] == ec[-1]["date"] and eps_act is not None:
            chart_eps = raw(ec[-1].get("actual"))
            if chart_eps is not None and abs(chart_eps - eps_act) <= 0.011 + abs(eps_act) * 0.002:
                return raw(fc[-1].get("revenue"))
    except Exception:
        pass
    return None


def consensus_for(item, pre, now_est):
    """
    Street number for the same metric/period as a guidance item.
    Returns (value in the guidance's units, label) or (None, None).
    """
    if item["metric"] not in ("revenue", "EPS") or item["unit"] not in ("$M", "$"):
        return None, None
    col = "rev_avg" if item["metric"] == "revenue" else "eps_avg"
    scale = 1e6 if item["metric"] == "revenue" else 1.0

    def pick(table, periods, src):
        if table is None:
            return None, None
        for p in periods:
            if p in table.index and col in table.columns and num(table.loc[p, col]) is not None:
                end = str(table.loc[p, "end_date"]) if "end_date" in table.columns else ""
                if item["period"] == "full year" and item["year"] and item["year"] not in end[:4]:
                    continue
                return num(table.loc[p, col]) / scale, src
        return None, None

    if item["period"] == "quarter":
        v, src = pick(pre, ["+1q"], "Street before the report")
        return (v, src) if v is not None else pick(now_est, ["0q"], "Street now (already updated)")
    if item["period"] == "full year":
        if not item["year"]:
            return None, None
        v, src = pick(pre, ["0y", "+1y"], "Street before the report")
        return (v, src) if v is not None else pick(now_est, ["0y", "+1y"], "Street now (already updated)")
    return None, None


def run_company(ticker, cfg, close, snaps):
    y = yahoo(ticker)
    dates = report_dates(y)
    now = pd.Timestamp.now(tz="America/New_York").tz_localize(None)
    res = {"ticker": ticker, "y": y}

    # Snapshot today's consensus (labelled with the next report date if known)
    future = dates[(dates["when"] >= now.normalize()) & dates["eps_act"].isna()]
    nxt = future["when"].min() if not future.empty else None
    if nxt is None and isinstance(y.get("calendar"), dict) and y["calendar"].get("Earnings Date"):
        nxt = pd.Timestamp(y["calendar"]["Earnings Date"][0])
    res["next"] = nxt
    cur = "$"
    for k in ("eps_est", "rev_est"):
        tb = y.get(k)
        if isinstance(tb, pd.DataFrame) and "currency" in tb.columns and len(tb):
            c = str(tb["currency"].iloc[0])
            cur = "$" if c in ("USD", "", "nan", "None") else c
            break
    res["cur"] = cur
    res["snap"] = snapshot_rows(ticker, y, nxt.date().isoformat() if nxt is not None else "")
    now_est = pd.DataFrame(res["snap"]).set_index("period") if res["snap"] else None
    res["now_est"] = now_est

    # The latest report: Yahoo's date/EPS, cross-checked with the SEC 8-K
    past = dates[(dates["when"] <= now) & dates["eps_act"].notna()]
    ylast = past.iloc[0] if not past.empty else None
    rel = []
    if is_us(ticker):
        try:
            rel = sec_releases(ticker, 2)
        except Exception as e:
            log(ticker, "WARN", f"SEC press releases: {type(e).__name__}: {e}")
    when, source = None, ""
    if ylast is not None:
        when, source = ylast["when"], "Yahoo"
    if rel:
        sw = rel[0]["when"]
        if when is None or (sw - when).days > 4:
            when, source = sw, "SEC 8-K"         # SEC newer (Yahoo hasn't updated yet)
        elif abs((sw.normalize() - when.normalize()).days) <= 4 and timing_of(when) == "unknown":
            when = sw                             # Yahoo has the day; the 8-K has the time
    if when is None:
        res["latest"] = None
        res["usual"] = (None, 0)
        return res
    timing = timing_of(when)
    L = {"report_date": when.date().isoformat(), "when": when, "timing": timing, "date_source": source,
         "yahoo_time": str(ylast["when"]) if ylast is not None else "", "sec_time": str(rel[0]["when"]) if rel else ""}

    # EPS vs estimate (Yahoo keeps this history, so it works from day one)
    if ylast is not None and abs((ylast["when"].normalize() - when.normalize()).days) <= 4:
        L.update(eps_est=ylast["eps_est"], eps_act=ylast["eps_act"],
                 eps_surprise=(ylast["surprise"] / 100) if ylast["surprise"] is not None else None)
    if L.get("eps_surprise") is None and L.get("eps_est") and L.get("eps_act") is not None:
        L["eps_surprise"] = (L["eps_act"] - L["eps_est"]) / abs(L["eps_est"])

    # Revenue vs the consensus we saved before the report
    pre = pre_report_snapshot(snaps, ticker, when.normalize())
    qend = quarter_end(y, when.normalize(), pre)
    L["quarter_end"] = qend.date().isoformat() if qend is not None else ""
    L["rev_act"] = actual_revenue(y, qend, L.get("eps_act"))
    if pre is not None and "0q" in pre.index:
        ok = True
        end = pre.loc["0q", "end_date"]
        if qend is not None and isinstance(end, str) and end:
            ok = abs((pd.Timestamp(end) - qend).days) <= 15
        if ok:
            L["rev_est"] = num(pre.loc["0q", "rev_avg"]) if "rev_avg" in pre.columns else None
            L["rev_est_date"] = pre["run_date"].iloc[0]
            if L.get("eps_est") is None and "eps_avg" in pre.columns:
                L["eps_est"] = num(pre.loc["0q", "eps_avg"])
    if L.get("rev_est") and L.get("rev_act"):
        L["rev_surprise"] = L["rev_act"] / L["rev_est"] - 1

    # The stock's reaction, and its usual earnings move
    bench = benchmark_for(ticker, cfg)
    s = close[ticker] if ticker in close.columns else pd.Series(dtype=float)
    b = close[bench] if bench in close.columns else None
    r = reaction(s, b, when, timing if timing != "unknown" else "before open")
    if r:
        L.update(r)
    older = past[past["when"] < when.normalize() - pd.Timedelta(days=20)].head(8)
    um, n = usual_move(s, [(w, timing_of(w)) for w in older["when"]])
    L["usual_move"], L["usual_n"] = um, n
    res["usual"] = (um, n)
    res["bench"] = bench

    # Guidance from the press release, vs last quarter's and vs the Street
    L["guidance"], L["guide_rows"] = "", []
    if rel and abs((rel[0]["when"].normalize() - when.normalize()).days) <= 4:
        L["release_url"] = rel[0]["release_url"]
        try:
            lines = guidance.release_lines(get(rel[0]["release_url"], timeout=60).text)
            if os.environ.get("EARNINGS_DEBUG"):      # test runs: keep the text to check the parser
                os.makedirs(os.path.join(OUT, "_debug"), exist_ok=True)
                with open(os.path.join(OUT, "_debug", f"{ticker}.txt"), "w") as f:
                    f.write("\n".join(lines))
            new_items = guidance.extract(lines)
            old_items = []
            if len(rel) > 1:
                time.sleep(0.3)
                old_items = guidance.extract(guidance.release_lines(get(rel[1]["release_url"], timeout=60).text))
                L["prior_release_url"] = rel[1]["release_url"]
            rows = guidance.compare(new_items, old_items)
            adj_eps = {(r["item"]["period"], r["item"]["period_label"]) for r in rows
                       if r["item"]["metric"] == "EPS" and r["item"]["adjusted"]}
            for row in rows:
                it = row["item"]
                if it["metric"] == "EPS" and not it["adjusted"] and (it["period"], it["period_label"]) in adj_eps:
                    row["street"], row["street_src"] = None, None   # Street EPS is adjusted: compare like with like
                    continue
                v, src = consensus_for(row["item"], pre, now_est)
                row["street"], row["street_src"] = v, src
                if v:
                    row["vs_street"] = row["item"]["mid"] / v - 1
                    if abs(row["vs_street"]) > 0.4:     # too far apart: almost surely a mis-read line
                        row["street"], row["vs_street"] = None, None
            L["guide_rows"] = rows
            L["guidance"] = guide_summary(rows)
        except Exception as e:
            log(ticker, "WARN", f"guidance: {type(e).__name__}: {e}")
    res["latest"] = L
    return res


ORDER = {"revenue": 0, "EPS": 1, "EBITDA": 2, "operating income": 3, "free cash flow": 4}


def guide_summary(rows):
    """Short text for the summary table, e.g. 'FY2027 revenue raised; Q4 revenue -2.1% vs Street'."""
    rows = sorted(rows, key=lambda r: (ORDER.get(r["item"]["metric"], 9), r["item"]["period"] != "full year"))
    bits = []
    for r in rows:
        if r["change"] in ("raised", "lowered", "narrowed", "widened") and len(bits) < 2:
            bits.append(f"{guidance.label(r['item'])} {r['change']}")
    for r in rows:     # only the clean comparison (consensus saved before the report) goes in the summary
        if r.get("vs_street") is not None and r.get("street_src") == "Street before the report" and len(bits) < 3:
            bits.append(f"{guidance.label(r['item'])} {pct(r['vs_street'])} vs Street")
            break
    if not bits:
        if any(r["change"] == "maintained" for r in rows):
            bits.append("maintained")
        elif rows:
            bits.append("given (see detail)")
    return "; ".join(bits)


# ---------------------------------------------------------------------------
# 5. Upcoming reports
# ---------------------------------------------------------------------------
def upcoming(res, cfg):
    nxt = res.get("next")
    if nxt is None:
        return None
    days = (nxt.normalize() - pd.Timestamp(TODAY)).days
    if days < 0 or days > int(cfg.get("upcoming_days", 21)):
        return None
    y, est = res["y"], res.get("now_est")
    u = {"cur": res.get("cur", "$"), "ticker": res["ticker"], "date": nxt.date().isoformat(), "timing": timing_of(nxt), "days": days}
    if est is not None and "0q" in est.index:
        u["eps_est"] = num(est.loc["0q"].get("eps_avg"))
        u["rev_est"] = num(est.loc["0q"].get("rev_avg"))
        ya = num(est.loc["0q"].get("rev_year_ago"))
        u["rev_growth"] = (u["rev_est"] / ya - 1) if u.get("rev_est") and ya else None
    tr = y.get("trend")
    if isinstance(tr, pd.DataFrame) and "0q" in tr.index:
        cur, ago = num(tr.loc["0q"].get("current")), num(tr.loc["0q"].get("30daysAgo"))
        ago90 = num(tr.loc["0q"].get("90daysAgo"))
        u["rev30"] = (cur / ago - 1) if cur is not None and ago else None
        u["rev90"] = (cur / ago90 - 1) if cur is not None and ago90 else None
    rv = y.get("revisions")
    if isinstance(rv, pd.DataFrame) and "0q" in rv.index:
        u["up30"] = num(rv.loc["0q"].get("upLast30days"))
        u["down30"] = num(rv.loc["0q"].get("downLast30days", rv.loc["0q"].get("downLast30Days")))
    try:
        im = implied_move(y, nxt.normalize() + pd.Timedelta(days=1 if timing_of(nxt) == "after close" else 0))
        if im:
            u.update(im)
    except Exception:
        pass
    u["usual"], u["usual_n"] = res.get("usual", (None, 0))
    return u


# ---------------------------------------------------------------------------
# 6. Writing the report
# ---------------------------------------------------------------------------
def beat_text(act, est, surprise, fmt):
    if act is None:
        return "n/a"
    if est is None or surprise is None:
        return f"{fmt(act)} (no estimate)"
    word = "beat" if surprise > 0.005 else "miss" if surprise < -0.005 else "in line"
    return f"{fmt(act)} vs {fmt(est)} ({word} {pct(surprise)})"


def move_text(L):
    if L.get("move_1d") is None:
        return "n/a"
    t = pct(L["move_1d"])
    if L.get("rel_1d") is not None:
        t += f" ({pct(L['rel_1d'])} vs mkt)"
    return t


def to_markdown(results, ups, cfg, failed):
    new_days = int(cfg.get("new_within_days", 7))
    cutoff = pd.Timestamp(TODAY) - pd.Timedelta(days=new_days)
    lat = [r for r in results if r.get("latest")]
    lat.sort(key=lambda r: r["latest"]["when"], reverse=True)
    fresh = [r for r in lat if r["latest"]["when"] >= cutoff]

    md = [f"# Earnings season tracker: {RUN_DATE}", ""]
    md.append(f"_{len(fresh)} of {len(results)} tracked companies reported in the last {new_days} days. "
              "Beat/miss is vs the Wall Street consensus going into the print; guidance is management's "
              "own forecast vs last quarter's. Free data (Yahoo Finance, SEC), no Claude credits._")
    md.append("")
    md.append("## Latest reports")
    md.append("")
    if lat:
        md.append("| | Ticker | Reported | EPS (actual vs est) | Revenue (actual vs est) | Guidance | Stock, 1 day | Usual move |")
        md.append("|---|---|---|---|---|---|---|---|")
        for r in lat:
            L = r["latest"]
            c = r.get("cur", "$")
            mark = "**NEW**" if L["when"] >= cutoff else ""
            usual = f"±{L['usual_move'] * 100:.1f}%" if L.get("usual_move") is not None else "n/a"
            big = ""
            if L.get("usual_move") and L.get("move_1d") is not None and abs(L["move_1d"]) > 1.5 * L["usual_move"]:
                big = " **big**"
            md.append(f"| {mark} | {r['ticker']} | {L['report_date']} ({L['timing']}) | "
                      f"{beat_text(L.get('eps_act'), L.get('eps_est'), L.get('eps_surprise'), lambda x: eps(x, c))} | "
                      f"{beat_text(L.get('rev_act'), L.get('rev_est'), L.get('rev_surprise'), lambda x: money(x, c))} | "
                      f"{L.get('guidance') or '-'} | {move_text(L)}{big} | {usual} |")
    else:
        md.append("No earnings reports found for the tracked companies.")
    md.append("")

    md.append(f"## Coming up (next {cfg.get('upcoming_days', 21)} days)")
    md.append("")
    if ups:
        md.append("| Ticker | Date | When | EPS est | EPS est, 30-day change | Revenue est (y/y) | Analysts up / down (30d) | Options imply | Usual move |")
        md.append("|---|---|---|---|---|---|---|---|---|")
        for u in sorted(ups, key=lambda u: u["date"]):
            rg = f" ({pct(u['rev_growth'])})" if u.get("rev_growth") is not None else ""
            updown = (f"{int(u['up30'] or 0)} / {int(u['down30'] or 0)}"
                      if u.get("up30") is not None or u.get("down30") is not None else "n/a")
            im = f"±{u['implied'] * 100:.1f}%" if u.get("implied") else "n/a"
            us = f"±{u['usual'] * 100:.1f}%" if u.get("usual") else "n/a"
            md.append(f"| {u['ticker']} | {u['date']} ({u['days']}d) | {u['timing']} | {eps(u.get('eps_est'), u['cur'])} | "
                      f"{pct(u.get('rev30'))} | {money(u.get('rev_est'), u['cur'])}{rg} | {updown} | {im} | {us} |")
        md.append("")
        md.append("_Options imply = at-the-money straddle / stock price for the first expiry after the report: "
                  "the move the options market is pricing. Bigger than the usual move = the market expects a "
                  "bigger surprise than normal._")
    else:
        md.append("No tracked company reports in this window. Dates come from Yahoo and are sometimes "
                  "estimates until the company confirms them.")
    md.append("")

    md.append("## Company detail")
    md.append("")
    for r in lat:
        L = r["latest"]
        c = r.get("cur", "$")
        md.append(f"### {r['ticker']}: reported {L['report_date']} ({L['timing']})")
        md.append("")
        if L.get("quarter_end"):
            md.append(f"- Quarter ended {L['quarter_end']}.")
        md.append(f"- **EPS:** {beat_text(L.get('eps_act'), L.get('eps_est'), L.get('eps_surprise'), lambda x: eps(x, c))}")
        if L.get("rev_est"):
            md.append(f"- **Revenue:** {beat_text(L.get('rev_act'), L.get('rev_est'), L.get('rev_surprise'), lambda x: money(x, c))} "
                      f"(consensus as saved on {L.get('rev_est_date')})")
        else:
            md.append(f"- **Revenue:** {money(L.get('rev_act'), c)}. No consensus saved from before this report "
                      "(tracking started after it); next quarter will have one.")
        if L.get("move_1d") is not None:
            line = (f"- **Stock:** {pct(L['move_1d'])} on {L['reaction_day']}")
            if L.get("bench_1d") is not None:
                line += f" (market {pct(L['bench_1d'])}, so {pct(L['rel_1d'])} relative to {r.get('bench')})"
            if L.get("usual_move") is not None:
                line += f"; its usual earnings move is ±{L['usual_move'] * 100:.1f}% (last {L['usual_n']} reports)"
            if L.get("drift_5d") is not None:
                line += f"; the next 4 trading days added {pct(L['drift_5d'])}"
            line += f"; {pct(L.get('since'))} since the report."
            md.append(line)
        rows = L.get("guide_rows") or []
        if rows:
            md.append("- **Guidance** (read automatically from the press release; check the quote):")
            md.append("")
            md.append("| Metric | New guide | Prior guide | Change | Street | Guide vs Street |")
            md.append("|---|---|---|---|---|---|")
            rows = sorted(rows, key=lambda x: (ORDER.get(x["item"]["metric"], 9), x["item"]["period"]))
            for g in rows[:12]:
                st = ""
                if g.get("street") is not None:
                    st = (f"${g['street'] / 1000:,.2f}B" if g["item"]["unit"] == "$M" and g["street"] >= 1000
                          else f"${g['street']:,.0f}M" if g["item"]["unit"] == "$M" else f"${g['street']:.2f}")
                    st += f" ({g['street_src']})"
                md.append(f"| {guidance.label(g['item'])} | {guidance.fmt(g['item'])} | "
                          f"{guidance.fmt(g['old']) if g['old'] else '-'} | {g['change']} | {st or '-'} | "
                          f"{pct(g['vs_street']) if g.get('vs_street') is not None else '-'} |")
            md.append("")
            md.append("  Where it was written:")
            shown = set()
            for g in rows[:12]:
                q = g["item"]["text"]
                if q not in shown:
                    shown.add(q)
                    md.append(f"  > {q}")
            md.append("")
        elif L.get("release_url"):
            md.append("- **Guidance:** none found in the press release (some companies only guide on the call).")
        if L.get("release_url"):
            link = f"- [Press release]({L['release_url']})"
            if L.get("prior_release_url"):
                link += f" · [prior quarter's]({L['prior_release_url']})"
            md.append(link)
        md.append("")

    if failed:
        md.append("## Problems this run")
        md.append("")
        for t, e in failed:
            md.append(f"- {t}: {e}")
        md.append("")

    md.append("## How to read this")
    md.append("")
    md.append("- **Beat/miss** uses the consensus from just before the report. A beat that still sends the "
              "stock down usually means guidance or a key metric disappointed: read the guidance row.")
    md.append("- **Stock, 1 day** is the first full trading day after the news (next day for after-close "
              "reports). **big** = more than 1.5x the stock's usual earnings move.")
    md.append("- **Guide vs Street**: the midpoint of the new guidance vs analysts' number for the same "
              "period. A raise that is still below the Street is really a cut.")
    md.append("- **EPS est, 30-day change**: analysts raising numbers into a print sets a higher bar.")
    md.append("- Full history: `data/earnings/results.csv` and `consensus_snapshots.csv` (open in Excel).")
    return "\n".join(md) + "\n"


# ---------------------------------------------------------------------------
# 7. Main
# ---------------------------------------------------------------------------
def append_csv(path, rows, keys):
    new = pd.DataFrame(rows)
    if new.empty:
        return
    new = new.astype(object).where(new.notna(), "").astype(str).replace({"None": "", "nan": ""})
    if os.path.exists(path):
        old = pd.read_csv(path, dtype=str, keep_default_na=False)
        new = pd.concat([old, new], ignore_index=True)
    new = new.drop_duplicates(subset=keys, keep="last")
    new.to_csv(path, index=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="comma-separated tickers")
    args = ap.parse_args()
    cfg = load_config()
    tickers = cfg["tickers"]
    if args.only:
        tickers = [t.strip().upper() for t in args.only.split(",")]
    os.makedirs(os.path.join(OUT, "reports"), exist_ok=True)

    snap_path = os.path.join(OUT, "consensus_snapshots.csv")
    snaps = pd.read_csv(snap_path, dtype={"run_date": str, "end_date": str}) if os.path.exists(snap_path) else None
    if snaps is not None:
        snaps = snaps[snaps["run_date"] < RUN_DATE]     # today's own rows don't count as "before"

    marks = {benchmark_for(t, cfg) for t in tickers}
    try:
        close = download_prices(tickers + sorted(marks))
        log("prices", "PASS", f"{close.shape[1]} series")
    except Exception as e:
        close = pd.DataFrame()
        log("prices", "FAIL", f"{type(e).__name__}: {e}")

    results, ups, failed, snap_rows, result_rows = [], [], [], [], []
    for t in tickers:
        try:
            r = run_company(t, cfg, close, snaps)
            results.append(r)
            snap_rows += r.get("snap") or []
            u = upcoming(r, cfg)
            if u:
                ups.append(u)
            L = r.get("latest")
            if L:
                keep = {k: v for k, v in L.items() if k not in ("guide_rows", "when")}
                keep["ticker"], keep["currency"], keep["last_updated"] = t, r.get("cur", "$"), RUN_DATE
                result_rows.append(keep)
            errs = r["y"].get("errors") or []
            log(t, "PASS", (f"latest {L['report_date']}" if L else "no report found") +
                (f"; missing: {', '.join(errs)}" if errs else ""))
        except Exception as e:
            traceback.print_exc()
            failed.append((t, f"{type(e).__name__}: {e}"))
            log(t, "FAIL", f"{type(e).__name__}: {e}")
        time.sleep(1)

    append_csv(snap_path, snap_rows, ["run_date", "ticker", "period"])
    append_csv(os.path.join(OUT, "results.csv"), result_rows, ["ticker", "report_date"])
    md = to_markdown(results, ups, cfg, failed)
    for p in [os.path.join(OUT, "LATEST.md"), os.path.join(OUT, "reports", f"{RUN_DATE}.md")]:
        with open(p, "w") as f:
            f.write(md)
    append_csv(os.path.join(OUT, "run_log.csv"), LOG, ["run_date", "ticker", "status", "note"])
    print(md)
    if tickers and len(failed) == len(tickers):
        sys.exit(1)


if __name__ == "__main__":
    main()
