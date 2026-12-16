"""
screen.py: the weekly PITCH IDEA SCREEN. Every Monday it scans the whole US market for
situations that often turn into good stock pitches, and writes a ranked shortlist.

It uses no Claude credits: it's plain Python running on GitHub's free computers
(see .github/workflows/screen.yml). Only free public data is used:
  * SEC EDGAR (official filings): earnings reports, spinoff filings, activist stakes,
    and company financials (revenue, shares outstanding)
  * OpenInsider (a free site that tidies up SEC insider-trade filings)
  * Yahoo Finance prices, through the free "yfinance" library

THE FOUR SCREENS (what they look for, and why each is a classic pitch starting point)
  1. Insider buying    Several executives/directors buying their own stock with their own
                       money in the same week. Insiders sell for many reasons, but buy for one.
  2. Earnings drops    Stocks that fell hard after reporting earnings. Sometimes the market
                       over-reacts to one bad number: a possible long. Sometimes it's the
                       first crack: a possible short.
  3. Beaten-down       Stock near its 52-week low and far off its high, yet revenue is still
     growers           growing. Either the market knows something the numbers don't show yet,
                       or it's mispriced. Both are worth an hour.
  4. Special           New spinoff filings (Form 10), spinoff announcements (8-K), and new
     situations        activist stakes (Schedule 13D). Forced selling and catalysts.

Names that show up in more than one screen rank highest.

OUTPUT (in data/screener/)
    LATEST.md              this week's shortlist (read this first)
    reports/<date>.md      every week's shortlist, kept forever
    history.csv            every flag ever raised, so you can see repeat offenders
    run_log.csv            PASS/FAIL for each screen, each week

HOW TO RUN BY HAND (from this folder in Terminal; GitHub does it for you on Mondays)
    python screen.py
    python screen.py --only insiders,specials      # just some screens

Tweak the thresholds in screener.yaml, not here.
"""
import argparse
import datetime as dt
import io
import os
import re
import sys
import time
import traceback

import pandas as pd
import requests
import yaml

from altdata import common, edgar

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "screener")
TODAY = dt.date.today()
RUN_DATE = TODAY.isoformat()

LOG = []          # (screen, status, note) for run_log.csv
FLAGS = []        # one dict per flag: ticker, company, screen, score, detail, link


def log(screen, status, note=""):
    print(f"[{status}] {screen}: {note}")
    LOG.append({"run_date": RUN_DATE, "screen": screen, "status": status, "note": str(note)[:300]})


def flag(ticker, company, screen, score, detail, link=""):
    FLAGS.append({"ticker": ticker, "company": company, "screen": screen,
                  "score": score, "detail": detail, "link": link})


# ---------------------------------------------------------------------------
# Shared data: ticker list, market caps, revenue growth, prices
# ---------------------------------------------------------------------------
def load_tickers():
    """SEC's official list of every listed company: CIK number -> ticker, name, exchange."""
    data = common.get_json("https://www.sec.gov/files/company_tickers_exchange.json")
    df = pd.DataFrame(data["data"], columns=data["fields"])
    df = df[df["exchange"].isin(["NYSE", "Nasdaq", "NYSE American", "CBOE"])]
    df = df.drop_duplicates("cik")            # first ticker = main share class
    df["ticker"] = df["ticker"].str.upper()
    return df.set_index("cik")


def recent_quarters(n=6):
    """Calendar quarters (year, q), newest first, that ended at least 50 days ago (so most
    companies have filed their 10-Q for it)."""
    out, d = [], TODAY - dt.timedelta(days=50)
    y, q = d.year, (d.month - 1) // 3 + 1
    # step back one if this quarter hasn't ended yet as of d
    q_end = dt.date(y, 3 * q, 1) + pd.offsets.MonthEnd(0)
    if q_end.date() > d:
        y, q = (y, q - 1) if q > 1 else (y - 1, 4)
    for _ in range(n):
        out.append((y, q))
        y, q = (y, q - 1) if q > 1 else (y - 1, 4)
    return out


def frame(taxonomy, concept, unit, period):
    """SEC 'frames': ONE number per company for ONE line item and ONE period, for every
    company at once. e.g. frame('us-gaap','Revenues','USD','CY2026Q3') = everyone's Q3 revenue."""
    try:
        d = common.get_json(f"https://data.sec.gov/api/xbrl/frames/{taxonomy}/{concept}/{unit}/{period}.json")
    except requests.HTTPError:
        return pd.Series(dtype=float)
    df = pd.DataFrame(d.get("data", []))
    if df.empty:
        return pd.Series(dtype=float)
    return df.drop_duplicates("cik", keep="last").set_index("cik")["val"]


def load_shares():
    """Shares outstanding for every company (latest report wins). Price x shares = market cap."""
    shares = pd.Series(dtype=float)
    for y, q in reversed(recent_quarters(3) + [(TODAY.year, (TODAY.month - 1) // 3 + 1)]):
        s = frame("dei", "EntityCommonStockSharesOutstanding", "shares", f"CY{y}Q{q}I")
        shares = s.combine_first(shares) if len(shares) else s
        time.sleep(0.2)
    return shares


REV_CONCEPTS = ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues",
                "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet"]


def load_revenue_growth():
    """Latest quarter revenue vs. the same quarter a year earlier, for every company.
    Uses the newest quarter a company has filed (out of the last two)."""
    rows = {}
    for y, q in reversed(recent_quarters(2)):       # older first, newer overwrites
        for concept in reversed(REV_CONCEPTS):      # preferred concept overwrites
            now = frame("us-gaap", concept, "USD", f"CY{y}Q{q}")
            ago = frame("us-gaap", concept, "USD", f"CY{y - 1}Q{q}")
            time.sleep(0.2)
            both = pd.concat([now.rename("rev"), ago.rename("rev_year_ago")], axis=1).dropna()
            both = both[both["rev_year_ago"] > 0]
            for cik, r in both.iterrows():
                rows[cik] = {"rev": r["rev"], "rev_year_ago": r["rev_year_ago"], "quarter": f"Q{q} {y}"}
    df = pd.DataFrame.from_dict(rows, orient="index")
    if len(df):
        df["rev_growth_pct"] = (df["rev"] / df["rev_year_ago"] - 1) * 100
    return df


def load_prices(tickers, period="1y"):
    """Daily closing prices from Yahoo Finance (free, via yfinance). One column per ticker."""
    import yfinance as yf
    tickers = sorted(set(t for t in tickers if isinstance(t, str) and t))
    frames = []
    for i in range(0, len(tickers), 200):
        chunk = tickers[i:i + 200]
        for attempt in range(3):
            try:
                px = yf.download(chunk, period=period, interval="1d", auto_adjust=True,
                                 progress=False, threads=True, group_by="column")
                close = px["Close"] if "Close" in px else px
                if isinstance(close, pd.Series):
                    close = close.to_frame(chunk[0])
                frames.append(close)
                break
            except Exception as e:  # noqa: BLE001  (Yahoo hiccup: wait and retry)
                print(f"  prices chunk {i}: {e}; retrying")
                time.sleep(10 * (attempt + 1))
        time.sleep(1)
    if not frames:
        return pd.DataFrame()
    out = pd.concat(frames, axis=1)
    out = out.loc[:, ~out.columns.duplicated()]
    out.index = pd.to_datetime(out.index).tz_localize(None)
    return out.dropna(axis=1, how="all")


def yahoo(t):
    return f"https://finance.yahoo.com/quote/{t}"


# ---------------------------------------------------------------------------
# Screen 1: insider buying
# ---------------------------------------------------------------------------
def insiders_openinsider(cfg):
    days = cfg["lookback_days"]
    fd = 7 if days <= 7 else 14
    url = ("http://openinsider.com/screener?s=&o=&pl=&ph=&ll=&lh=&fd={fd}&fdr=&td=0&tdr=&fdlyl=&fdlyh="
           "&daysago=&xp=1&vl={vl}&vh=&ocl=&och=&sic1=-1&sicl=100&sich=9999&grp=0&nfl=&nfh=&nil=&nih="
           "&nol=&noh=&v2l=&v2h=&oc2l=&oc2h=&sortcol=0&cnt=1000&page=1").format(fd=fd, vl=int(cfg["min_trade_usd"] / 1000))
    html = requests.get(url, headers={"User-Agent": common.user_agent()}, timeout=60).text
    tables = pd.read_html(io.StringIO(html), attrs={"class": "tinytable"})
    df = tables[0]
    df.columns = [str(c).replace("\xa0", " ").strip() for c in df.columns]
    df = df.rename(columns={"Insider Name": "insider", "Title": "title", "Ticker": "ticker",
                            "Company Name": "company", "Value": "value", "Filing Date": "filed"})
    df["value"] = pd.to_numeric(df["value"].astype(str).str.replace(r"[^\d.\-]", "", regex=True), errors="coerce")
    df["filed"] = pd.to_datetime(df["filed"], errors="coerce")
    df = df[df["filed"] >= pd.Timestamp(TODAY - dt.timedelta(days=days))]
    return df[["ticker", "company", "insider", "title", "value", "filed"]]


def screen_insiders(cfg):
    df = insiders_openinsider(cfg)
    source = "OpenInsider"
    if df.empty:
        log("insiders", "PASS", f"{source}: no qualifying buys")
        return
    g = df.groupby("ticker").agg(company=("company", "first"), n=("insider", "nunique"),
                                 total=("value", "sum"),
                                 titles=("title", lambda s: ", ".join(sorted(set(map(str, s)))[:5])))
    g = g[g["total"] >= cfg["min_total_usd"]].sort_values(["n", "total"], ascending=False)
    for t, r in g.iterrows():
        ceo_cfo = bool(re.search(r"\bCEO\b|\bCFO\b|Chief Exec|Chief Fin|Pres", r["titles"], re.I))
        score = 2 + (r["n"] >= 3) + ceo_cfo + (r["total"] >= 1_000_000)
        detail = f"{r['n']} insider(s) bought ${r['total'] / 1e6:,.2f}M ({r['titles']})"
        flag(t, r["company"], "Insider buying", int(score), detail, f"http://openinsider.com/{t}")
    log("insiders", "PASS", f"{source}: {len(g)} companies")


# ---------------------------------------------------------------------------
# Screen 2: big drops after earnings
# ---------------------------------------------------------------------------
def earnings_reporters(cfg, tickers):
    """Companies that filed an earnings 8-K (Item 2.02 = 'Results of Operations') lately."""
    start = (TODAY - dt.timedelta(days=cfg["lookback_days"])).isoformat()
    hits = edgar.full_text_search('"Item 2.02"', forms="8-K", start=start, end=RUN_DATE, max_hits=4000)
    if hits.empty:
        return hits
    hits = hits.dropna(subset=["cik"]).sort_values("filed").drop_duplicates("cik")
    hits["cik"] = hits["cik"].astype(int)
    return hits[hits["cik"].isin(tickers.index)]


def screen_earnings(cfg, tickers, prices, hits):
    if hits is None or hits.empty:
        log("earnings", "PASS", "no earnings 8-Ks found")
        return
    spy = prices.get("SPY")
    n = 0
    for _, h in hits.iterrows():
        t = tickers.loc[h["cik"], "ticker"]
        if t not in prices or spy is None:
            continue
        s = prices[t].dropna()
        before = s[s.index < h["filed"]]
        if len(before) < 5 or s.empty:
            continue
        p0, p1 = before.iloc[-1], s.iloc[-1]
        sp0, sp1 = spy[spy.index < h["filed"]].iloc[-1], spy.dropna().iloc[-1]
        move = (p1 / p0 - 1) * 100
        rel = move - (sp1 / sp0 - 1) * 100
        if rel <= cfg["max_reaction_pct"]:
            n += 1
            score = 2 + (rel <= -20)
            flag(t, tickers.loc[h["cik"], "name"], "Earnings drop", score,
                 f"{move:+.0f}% since earnings 8-K on {h['filed']:%b %d} ({rel:+.0f}% vs S&P 500)", h["url"])
    log("earnings", "PASS", f"{len(hits)} reports checked, {n} big drops")


# ---------------------------------------------------------------------------
# Screen 3: beaten-down stocks whose revenue is still growing
# ---------------------------------------------------------------------------
def screen_beaten(cfg, tickers, prices, growth):
    n = 0
    growth = growth.sort_values("rev_growth_pct", ascending=False)
    for cik, g in growth.iterrows():
        if cik not in tickers.index or g["rev"] < cfg["min_quarterly_revenue_musd"] * 1e6:
            continue
        if g["rev_growth_pct"] < cfg["min_revenue_growth_pct"]:
            continue
        t = tickers.loc[cik, "ticker"]
        if t not in prices:
            continue
        s = prices[t].dropna()
        if len(s) < 150:
            continue
        hi, lo, last = s.max(), s.min(), s.iloc[-1]
        off_high = (last / hi - 1) * 100
        above_low = (last / lo - 1) * 100
        if off_high <= cfg["max_off_high_pct"] and above_low <= cfg["max_above_low_pct"]:
            n += 1
            score = 2 + (g["rev_growth_pct"] >= 25)
            flag(t, tickers.loc[cik, "name"], "Beaten-down grower", score,
                 f"{off_high:.0f}% off 52-wk high, {above_low:.0f}% above low; revenue {g['rev_growth_pct']:+.0f}% YoY ({g['quarter']})",
                 yahoo(t))
    log("beaten", "PASS", f"{n} names")


# ---------------------------------------------------------------------------
# Screen 4: spinoffs and activists
# ---------------------------------------------------------------------------
def fts_forms(forms, start, query=None, max_hits=500):
    """SEC full-text search filtered by form type only. Returns one row per filing with ALL the
    companies on it (for a 13D: the target company and the investor)."""
    params = {"forms": forms, "dateRange": "custom", "startdt": start, "enddt": RUN_DATE}
    if query:
        params["q"] = query
    rows, frm = [], 0
    while frm < max_hits:
        params["from"] = frm
        data = common.get_json("https://efts.sec.gov/LATEST/search-index", params=params)
        hits = data.get("hits", {}).get("hits", [])
        if not hits:
            break
        for h in hits:
            src = h["_source"]
            adsh = h["_id"].split(":", 1)[0]
            ciks = [int(c) for c in src.get("ciks", [])]
            names = [re.sub(r"\s*\(.*$", "", n).strip() for n in src.get("display_names", [])]
            rows.append(dict(adsh=adsh, form=src.get("form") or src.get("file_type"), filed=pd.Timestamp(src.get("file_date")),
                             ciks=ciks, names=names,
                             link=f"https://www.sec.gov/Archives/edgar/data/{ciks[0] if ciks else 0}/{adsh.replace('-', '')}/{adsh}-index.htm"))
        frm += len(hits)
        if frm >= data.get("hits", {}).get("total", {}).get("value", 0):
            break
        time.sleep(0.3)
    df = pd.DataFrame(rows)
    return df.drop_duplicates("adsh") if len(df) else df


def screen_specials(cfg, tickers):
    n = 0
    start = (TODAY - dt.timedelta(days=cfg["lookback_days"])).isoformat()

    def search(forms, fallback_query):
        try:
            return fts_forms(forms, start)
        except Exception:  # noqa: BLE001  (if the SEC insists on search words, give it some)
            return fts_forms(forms, start, query=fallback_query)

    # (a) Form 10: a new company registering its shares, usually a spinoff about to happen
    f10 = search("10-12B,10-12G", '"distribution"')
    for _, r in f10.iterrows():
        cik = r["ciks"][0] if r["ciks"] else None
        name = r["names"][0] if r["names"] else "?"
        if re.search(r"acquisition|capital corp|blank check|SPAC", name, re.I):
            continue   # blank-check shells, not real spinoffs
        t = tickers.loc[cik, "ticker"] if cik in tickers.index else f"(new) {name[:20]}"
        flag(t, name, "Spinoff (Form 10)", 3, f"{r['form']} filed {r['filed']:%b %d}: new company registering shares",
             r["link"])
        n += 1
    # (b) Schedule 13D: someone bought 5%+ and may push for change. Each 13D names both the
    #     investor and the target company; the target is the one with a stock ticker.
    d13 = search("SC 13D,SCHEDULE 13D", '"purpose of transaction"')
    for _, r in d13.iterrows():
        if str(r["form"]).endswith("/A"):
            continue   # amendments = updates to old stakes; we want NEW ones
        pairs = list(zip(r["ciks"], r["names"]))
        tgt = [(c, nm) for c, nm in pairs if c in tickers.index]
        if not tgt:
            continue
        investors = [nm for c, nm in pairs if c != tgt[0][0]]
        flag(tickers.loc[tgt[0][0], "ticker"], tgt[0][1], "Activist 13D", 3,
             f"New 5%+ stake with intent to influence, filed {r['filed']:%b %d} by {', '.join(investors[:2]) or 'an investor'}",
             r["link"])
        n += 1
    # (c) 8-Ks that talk about a spinoff / separation (announcements)
    try:
        hits = edgar.full_text_search('"spin-off" OR "spinoff" OR "separation into two"', forms="8-K",
                                      start=start, end=RUN_DATE, max_hits=300)
        for cik, grp in hits.dropna(subset=["cik"]).groupby("cik"):
            cik = int(cik)
            if cik in tickers.index:
                flag(tickers.loc[cik, "ticker"], tickers.loc[cik, "name"], "Spinoff mention (8-K)", 1,
                     "8-K mentions a spin-off (read it: could be planned, completed, or just boilerplate)",
                     grp.iloc[0]["url"])
                n += 1
    except Exception as e:  # noqa: BLE001
        print(f"  spinoff 8-K search failed: {e}")
    log("specials", "PASS", f"{n} flags")


# ---------------------------------------------------------------------------
# Write the report
# ---------------------------------------------------------------------------
WHY = {
    "Insider buying": "Insiders sell for many reasons but buy for one. Ask: what do they see that the market doesn't? Check if the buy came right after a selloff.",
    "Earnings drop": "Read the call transcript. Is the drop about one quarter (possible over-reaction long) or the first crack in the story (possible short)?",
    "Beaten-down grower": "Revenue is still growing but the stock is near its lows. Find what the market fears (margins? guidance? a competitor?) and test whether it's real.",
    "Spinoff (Form 10)": "Spinoffs are often sold blindly by index funds and parent holders who don't want them. Read the Form 10 for the new company's standalone numbers.",
    "Activist 13D": "An investor bought 5%+ and plans to push for change. Read Item 4 of the 13D for their demands; that's your catalyst.",
    "Spinoff mention (8-K)": "May be a newly announced separation. Confirm it's real and not boilerplate before spending time.",
}


def yahoo_mcaps(tickers):
    """Market cap from Yahoo for the few flagged names the SEC data didn't cover ($ millions)."""
    out = {}
    try:
        import yfinance as yf
    except ImportError:
        return out
    for t in tickers[:150]:
        try:
            out[t] = float(yf.Ticker(t).fast_info["market_cap"]) / 1e6
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.3)
    return out


def write_report(tickers, prices, shares, cfg):
    os.makedirs(os.path.join(OUT, "reports"), exist_ok=True)
    df = pd.DataFrame(FLAGS)
    hist_path = os.path.join(OUT, "history.csv")
    hist = pd.read_csv(hist_path) if os.path.exists(hist_path) else pd.DataFrame()
    lines = [f"# Pitch idea screen: week of {RUN_DATE}", "",
             "Free weekly scan of the whole US market. Names in more than one screen rank highest. "
             "These are leads, not answers: each one needs the forensic work before it's a pitch.", ""]
    if df.empty:
        lines += ["_No flags this week (or every screen failed: see run_log.csv)._"]
    else:
        # market cap filter (unknown market caps are kept, marked "?")
        t2cik = {v: k for k, v in tickers["ticker"].items()}

        def mcap(t):
            cik = t2cik.get(t)
            if cik is None or cik not in shares.index or t not in prices:
                return None
            last = prices[t].dropna()
            return float(shares[cik] * last.iloc[-1] / 1e6) if len(last) else None
        df["mcap_musd"] = df["ticker"].map(mcap)
        missing = [t for t in df.loc[df["mcap_musd"].isna(), "ticker"].unique() if not t.startswith("(")]
        df["mcap_musd"] = df["mcap_musd"].fillna(df["ticker"].map(yahoo_mcaps(missing)))
        df = df[df["mcap_musd"].isna() | (df["mcap_musd"] >= cfg["min_market_cap_musd"])]
        if not hist.empty:
            seen = hist[hist["run_date"] != RUN_DATE].groupby("ticker")["run_date"].apply(lambda s: ", ".join(sorted(set(s))[-3:]))
        else:
            seen = pd.Series(dtype=str)

        tot = df.groupby("ticker").agg(company=("company", "first"), score=("score", "sum"),
                                       screens=("screen", lambda s: " + ".join(sorted(set(s)))),
                                       n=("screen", "nunique"), mcap=("mcap_musd", "first"))
        tot = tot.sort_values(["n", "score", "mcap"], ascending=False).head(cfg["shortlist_size"])
        lines += ["## Shortlist", "", "| # | Ticker | Company | Mkt cap | Screens | Score | Flagged before |",
                  "|---|---|---|---|---|---|---|"]
        for i, (t, r) in enumerate(tot.iterrows(), 1):
            cap = f"${r['mcap'] / 1000:,.1f}B" if pd.notna(r["mcap"]) else "?"
            lines.append(f"| {i} | [{t}]({yahoo(t)}) | {str(r['company'])[:40]} | {cap} | {r['screens']} | {r['score']} | {seen.get(t, '')} |")
        lines.append("")
        for screen in WHY:
            sub = df[df["screen"] == screen].sort_values("score", ascending=False)
            if sub.empty:
                continue
            lines += [f"## {screen} ({len(sub)})", "", f"_Why it matters: {WHY[screen]}_", ""]
            for _, r in sub.head(40).iterrows():
                link = f" ([source]({r['link']}))" if r["link"] else ""
                lines.append(f"- **{r['ticker']}** {str(r['company'])[:45]}: {r['detail']}{link}")
            if len(sub) > 40:
                lines.append(f"- ...and {len(sub) - 40} more in history.csv")
            lines.append("")
        df.insert(0, "run_date", RUN_DATE)
        hist = pd.concat([hist[hist.get("run_date", pd.Series(dtype=str)) != RUN_DATE] if not hist.empty else hist, df])
        hist.to_csv(hist_path, index=False)
    status = "; ".join(f"{l['screen']} {l['status']}" for l in LOG)
    lines += ["---", f"Screens run: {status}. Thresholds live in screener.yaml."]
    text = "\n".join(lines) + "\n"
    for p in (os.path.join(OUT, "LATEST.md"), os.path.join(OUT, "reports", f"{RUN_DATE}.md")):
        with open(p, "w") as f:
            f.write(text)
    log_path = os.path.join(OUT, "run_log.csv")
    old = pd.read_csv(log_path) if os.path.exists(log_path) else pd.DataFrame()
    pd.concat([old, pd.DataFrame(LOG)]).to_csv(log_path, index=False)
    print(text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="insiders,earnings,beaten,specials")
    which = set(ap.parse_args().only.split(","))
    with open(os.path.join(ROOT, "screener.yaml")) as f:
        cfg = yaml.safe_load(f)

    def step(name, fn, default=None):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001  one broken screen shouldn't stop the others
            traceback.print_exc()
            log(name, "FAIL", f"{type(e).__name__}: {e}")
            return default

    tickers = step("tickers", load_tickers)
    if tickers is None:
        write_report(pd.DataFrame(columns=["ticker", "name"]), pd.DataFrame(), pd.Series(dtype=float), cfg)
        sys.exit(1)
    shares = step("shares", load_shares, pd.Series(dtype=float))
    growth = step("revenue", load_revenue_growth, pd.DataFrame()) if "beaten" in which else pd.DataFrame()

    # Prices: everything with meaningful revenue (for screen 3), plus SPY as the benchmark.
    universe = ["SPY"]
    if len(growth):
        big = growth[growth["rev"] >= cfg["beaten_down_growers"]["min_quarterly_revenue_musd"] * 1e6].index
        universe += list(tickers.loc[tickers.index.intersection(big), "ticker"])
    reporters = None
    if "earnings" in which:
        reporters = step("earnings search", lambda: earnings_reporters(cfg["earnings_drops"], tickers))
        if reporters is not None and len(reporters):
            universe += list(tickers.loc[reporters["cik"], "ticker"])
    prices = step("prices", lambda: load_prices(universe), pd.DataFrame())
    log("prices", "PASS" if len(prices.columns) > 1 else "FAIL", f"{len(prices.columns)} tickers")

    if "insiders" in which:
        step("insiders", lambda: screen_insiders(cfg["insider_buying"]))
    if "earnings" in which:
        step("earnings", lambda: screen_earnings(cfg["earnings_drops"], tickers, prices, reporters))
    if "beaten" in which and len(growth):
        step("beaten", lambda: screen_beaten(cfg["beaten_down_growers"], tickers, prices, growth))
    if "specials" in which:
        step("specials", lambda: screen_specials(cfg["special_situations"], tickers))
    write_report(tickers, prices, shares, cfg)


if __name__ == "__main__":
    main()
