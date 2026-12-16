"""
insider_clusters.py: weekly INSIDER BUYING CLUSTER tracker.

WHAT IT DOES, in plain words
    Insiders (executives and directors) sell stock for lots of reasons: taxes, a house,
    diversifying. They BUY with their own money for one reason: they think it's cheap.
    One insider buying is weak evidence. Several buying in the same week, especially the
    CEO or CFO, is one of the best free long signals there is, because it's hard for them
    all to be wrong about their own business at the same time.

    Every Monday this script:
      1. Downloads every open-market insider purchase filed in the last ~2 weeks (from
         OpenInsider, a free site that tidies up the SEC's Form 4 filings).
      2. Finds CLUSTERS: at least 3 different insiders (or 2 if one is the CEO/CFO) buying
         the same stock within a few days of each other, for real money.
      3. Adds context that makes a cluster stronger or weaker:
           - "Buying the dip": was the stock already down a lot? Insiders buying into a
             falling price is braver (and more informative) than buying after a rally.
           - "Stake up X%": a director buying $100k when they already own $50M is noise; an
             insider who grows their holding by 50% is putting real skin in.
      4. Lists any insider buy OR sell at your watchlist companies (watchlist.yaml).
      5. Keeps a SCOREBOARD: how every past cluster has done since it was flagged, vs the
         S&P 500. After a few months this tells you if the signal actually works.

OUTPUT (data/insiders/)
    LATEST.md        this week's report (the Monday email shows the top of it)
    reports/<date>.md  every week's report, kept forever
    clusters.csv     every cluster ever flagged, with the price on the day (for the scoreboard)
    buys_latest.csv  every qualifying purchase this week, in a spreadsheet
    run_log.csv      PASS/FAIL for each step

Costs nothing: runs on GitHub's free computers (.github/workflows/smart_money.yml).
Thresholds live in smartmoney.yaml. To run by hand:  python insider_clusters.py
"""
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

from altdata import common

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "insiders")
TODAY = dt.date.today()
RUN_DATE = TODAY.isoformat()
LOG = []

BASE = ("http://openinsider.com/screener?s={s}&o=&pl=&ph=&ll=&lh=&fd={fd}&fdr=&td=0&tdr=&fdlyl=&fdlyh="
        "&daysago=&xp={xp}&xs={xs}&vl={vl}&vh=&ocl=&och=&sic1=-1&sicl=100&sich=9999&grp=0&nfl=&nfh=&nil=&nih="
        "&nol=&noh=&v2l=&v2h=&oc2l=&oc2h=&sortcol=0&cnt=1000&page=1")
BOSS = re.compile(r"\bCEO\b|\bCFO\b|Chief Exec|Chief Fin|\bPres\b|President", re.I)


def log(step, status, note=""):
    print(f"[{status}] {step}: {note}")
    LOG.append({"run_date": RUN_DATE, "step": step, "status": status, "note": str(note)[:300]})


def money(x):
    if pd.isna(x):
        return "?"
    return f"${x / 1e6:,.1f}M" if abs(x) >= 1e6 else f"${x / 1e3:,.0f}k"


# ---------------------------------------------------------------------------
# 1. Download insider trades from OpenInsider
# ---------------------------------------------------------------------------
def openinsider(ticker="", days=14, buys=True, sells=False, min_k=0):
    """One OpenInsider screener page as a table. days must be one of the site's choices
    (1, 2, 3, 4, 5, 7, 14, 30, 60, 90, 180, 365...)."""
    url = BASE.format(s=ticker, fd=days, xp=int(buys), xs=int(sells), vl=int(min_k) or "")
    html = requests.get(url, headers={"User-Agent": common.user_agent()}, timeout=60).text
    if "tinytable" not in html:     # no table on the page = no trades
        return pd.DataFrame()
    try:
        df = pd.read_html(io.StringIO(html), attrs={"class": "tinytable"}, flavor="lxml")[0]
    except (ValueError, ImportError):
        return pd.DataFrame()
    df.columns = [str(c).replace("\xa0", " ").strip() for c in df.columns]
    ren = {"Filing Date": "filed", "Trade Date": "traded", "Ticker": "ticker", "Company Name": "company",
           "Insider Name": "insider", "Title": "title", "Trade Type": "type", "Price": "price",
           "Qty": "qty", "Owned": "owned", "ΔOwn": "own_chg", "Value": "value"}
    df = df.rename(columns=ren)
    for c in ["price", "qty", "owned", "value"]:
        if c in df:
            df[c] = pd.to_numeric(df[c].astype(str).str.replace(r"[^\d.\-]", "", regex=True), errors="coerce")
    if "own_chg" in df:
        txt = df["own_chg"].astype(str)
        df["own_chg_pct"] = pd.to_numeric(txt.str.replace(r"[^\d.\-]", "", regex=True), errors="coerce")
        df.loc[txt.str.contains("New", case=False), "own_chg_pct"] = 999   # brand-new holder
    df["filed"] = pd.to_datetime(df["filed"], errors="coerce")
    df["traded"] = pd.to_datetime(df["traded"], errors="coerce")
    df["ticker"] = df["ticker"].astype(str).str.upper().str.strip()
    if "company" not in df:
        df["company"] = ""
    return df


# ---------------------------------------------------------------------------
# 2. Find clusters
# ---------------------------------------------------------------------------
def find_clusters(buys, cfg):
    """A cluster = enough different insiders buying the same stock within a short window,
    with at least one of those buys filed this week (so each cluster shows up once)."""
    week_start = pd.Timestamp(TODAY - dt.timedelta(days=cfg["lookback_days"]))
    out = []
    for t, g in buys.groupby("ticker"):
        if g["filed"].max() < week_start:
            continue
        g = g.sort_values("traded")
        latest = g["traded"].max()
        w = g[g["traded"] >= latest - pd.Timedelta(days=cfg["cluster_window_days"])]
        people = w.groupby("insider").agg(title=("title", "first"), value=("value", "sum"),
                                          own=("own_chg_pct", "max"))
        n = len(people)
        has_boss = people["title"].astype(str).str.contains(BOSS).any()
        total = people["value"].sum()
        need = cfg["min_insiders_with_ceo_cfo"] if has_boss else cfg["min_insiders"]
        if n < need or total < cfg["min_total_usd"]:
            continue
        titles = ", ".join(sorted({str(x) for x in people["title"]})[:6])
        out.append(dict(ticker=t, company=w["company"].iloc[0], n_insiders=n, total_usd=total,
                        has_ceo_cfo=has_boss, titles=titles,
                        avg_price=(w["value"].sum() / w["qty"].sum()) if w["qty"].sum() else None,
                        first_trade=w["traded"].min().date(), last_trade=latest.date(),
                        max_stake_up_pct=people["own"].max()))
    return pd.DataFrame(out)


def big_stake_buys(buys, cfg, skip):
    """Single insiders who grew their holding a lot (not already part of a cluster)."""
    week_start = pd.Timestamp(TODAY - dt.timedelta(days=cfg["lookback_days"]))
    b = buys[(buys["filed"] >= week_start) & (buys["own_chg_pct"] >= cfg["big_stake_increase_pct"])
             & (buys["value"] >= 100000) & ~buys["ticker"].isin(skip)]
    return b.sort_values("value", ascending=False)


# ---------------------------------------------------------------------------
# 3. Prices: market cap, how far the stock had fallen, and the scoreboard
# ---------------------------------------------------------------------------
def market_caps(tickers):
    import yfinance as yf
    out = {}
    for t in tickers:
        try:
            out[t] = float(yf.Ticker(t).fast_info["market_cap"]) / 1e6
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.2)
    return out


def price_history(tickers, period="2y"):
    import yfinance as yf
    tickers = sorted(set(tickers) | {"SPY"})
    px = yf.download(tickers, period=period, interval="1d", auto_adjust=True, progress=False, threads=True)
    px = px["Close"] if isinstance(px.columns, pd.MultiIndex) else px[["Close"]].rename(columns={"Close": tickers[0]})
    return px.dropna(how="all")


def ret(px, t, days):
    if t not in px or px[t].dropna().empty:
        return None
    s = px[t].dropna()
    past = s[s.index <= s.index[-1] - pd.Timedelta(days=days)]
    return (s.iloc[-1] / past.iloc[-1] - 1) * 100 if len(past) else None


def scoreboard(hist, px, weeks):
    """How every cluster flagged in the last N weeks has done since (vs SPY)."""
    rows = []
    cut = pd.Timestamp(TODAY - dt.timedelta(weeks=weeks))
    for _, r in hist.iterrows():
        d = pd.Timestamp(r["run_date"])
        if d < cut or d.date() >= TODAY or r["ticker"] not in px:
            continue
        s, spy = px[r["ticker"]].dropna(), px["SPY"].dropna()
        s0, spy0 = s[s.index <= d], spy[spy.index <= d]
        if s0.empty or spy0.empty:
            continue
        stock = (s.iloc[-1] / s0.iloc[-1] - 1) * 100
        bench = (spy.iloc[-1] / spy0.iloc[-1] - 1) * 100
        rows.append(dict(ticker=r["ticker"], flagged=r["run_date"], stock=stock, spy=bench, excess=stock - bench))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 4. Watchlist activity
# ---------------------------------------------------------------------------
def watchlist_tickers():
    with open(os.path.join(ROOT, "watchlist.yaml")) as f:
        wl = yaml.safe_load(f) or {}
    return [c["ticker"] for c in wl.get("companies", []) if "." not in str(c.get("ticker", ""))]


def watchlist_trades(tickers):
    frames = []
    for t in tickers:
        try:
            df = openinsider(t, days=30, buys=True, sells=True)
            if len(df):
                frames.append(df)
        except Exception as e:  # noqa: BLE001
            log(f"watchlist {t}", "FAIL", e)
        time.sleep(1)
    return pd.concat(frames) if frames else pd.DataFrame()


# ---------------------------------------------------------------------------
# 5. Report
# ---------------------------------------------------------------------------
def write_report(clusters, singles, wl, board, cfg, ok):
    L = [f"# Insider buying clusters: week of {RUN_DATE}", ""]
    L += ["Several insiders buying their own stock in the same week, with their own money. "
          "The strongest are CEO/CFO buys, big increases in their own stake, and buys after the stock "
          "already fell. Leads, not answers: check whether the price drop has a reason they can't fix.", ""]
    if not ok:
        L += ["**The insider download FAILED this week** (see run_log.csv). Nothing below is current.", ""]
    L += ["## Clusters this week", ""]
    if clusters.empty:
        L += ["No clusters met the bar this week (it's normal to have quiet weeks).", ""]
    else:
        L += ["| Ticker | Company | Insiders | Total bought | Who | Stock 3m | Off 52w high | Biggest stake increase | Mkt cap |",
              "|---|---|---|---|---|---|---|---|---|"]
        for _, r in clusters.iterrows():
            stake = "new holder" if r["max_stake_up_pct"] == 999 else (
                f"+{r['max_stake_up_pct']:.0f}%" if pd.notna(r["max_stake_up_pct"]) else "?")
            fmt = lambda v: f"{v:+.0f}%" if pd.notna(v) else "?"  # noqa: E731
            L.append(f"| [{r['ticker']}](http://openinsider.com/{r['ticker']}) | {str(r['company'])[:30]} | "
                     f"{r['n_insiders']}{' (incl. CEO/CFO)' if r['has_ceo_cfo'] else ''} | {money(r['total_usd'])} | "
                     f"{r['titles'][:40]} | {fmt(r.get('ret_3m'))} | {fmt(r.get('off_high'))} | {stake} | "
                     f"{'$' + format(r['mcap'], ',.0f') + 'M' if pd.notna(r.get('mcap')) else '?'} |")
        L.append("")
    L += ["## Single insiders making a big bet", "",
          f"One insider growing their own holding by {cfg['big_stake_increase_pct']}%+ (not already in a cluster above).", ""]
    if singles.empty:
        L += ["None this week.", ""]
    else:
        L += ["| Ticker | Insider | Title | Bought | Stake up | Price |", "|---|---|---|---|---|---|"]
        for _, r in singles.head(12).iterrows():
            stake = "new holder" if r["own_chg_pct"] == 999 else f"+{r['own_chg_pct']:.0f}%"
            L.append(f"| [{r['ticker']}](http://openinsider.com/{r['ticker']}) | {str(r['insider'])[:25]} | "
                     f"{str(r['title'])[:20]} | {money(r['value'])} | {stake} | ${r['price']:,.2f} |")
        L.append("")
    L += ["## Your watchlist: insider trades in the last 30 days", ""]
    if wl is None or wl.empty:
        L += ["No insider buys or sells at your watchlist companies in the last 30 days.", ""]
    else:
        L += ["| Ticker | Filed | Insider | Title | Buy/Sell | Value | Stake change |", "|---|---|---|---|---|---|---|"]
        for _, r in wl.sort_values("filed", ascending=False).head(20).iterrows():
            kind = "BUY" if str(r.get("type", "")).startswith("P") else "sell"
            L.append(f"| {r['ticker']} | {r['filed']:%b %d} | {str(r['insider'])[:25]} | {str(r['title'])[:20]} | "
                     f"{kind} | {money(abs(r['value']))} | {r.get('own_chg', '')} |")
        L += ["", "Sells are usually routine (taxes, pre-planned 10b5-1 sales). A sell matters when it's "
              "the CEO/CFO, a big share of their stake, or several people at once.", ""]
    L += ["## Scoreboard: does this signal work?", ""]
    if board is None or board.empty:
        L += ["Starts filling in next week: every cluster is saved with its price, then tracked vs the S&P 500.", ""]
    else:
        hit = (board["excess"] > 0).mean() * 100
        L += [f"{len(board)} clusters flagged in the last {cfg['scoreboard_weeks']} weeks: average "
              f"{board['stock'].mean():+.1f}% vs S&P 500 {board['spy'].mean():+.1f}% "
              f"(beat the market {hit:.0f}% of the time).", "",
              "| Ticker | Flagged | Since | S&P 500 | Excess |", "|---|---|---|---|---|"]
        for _, r in board.sort_values("excess", ascending=False).head(15).iterrows():
            L.append(f"| {r['ticker']} | {r['flagged']} | {r['stock']:+.1f}% | {r['spy']:+.1f}% | {r['excess']:+.1f}% |")
        L.append("")
    L += ["---", "Source: SEC Form 4 filings via OpenInsider; prices from Yahoo Finance. "
          "Thresholds: smartmoney.yaml. Full table of buys: data/insiders/buys_latest.csv."]
    text = "\n".join(L) + "\n"
    os.makedirs(os.path.join(OUT, "reports"), exist_ok=True)
    for p in (os.path.join(OUT, "LATEST.md"), os.path.join(OUT, "reports", f"{RUN_DATE}.md")):
        with open(p, "w") as f:
            f.write(text)
    print(text)


def append_csv(df, name):
    p = os.path.join(OUT, name)
    if os.path.exists(p):
        old = pd.read_csv(p)
        old = old[old["run_date"] != RUN_DATE]       # re-running the same day replaces, not duplicates
        df = pd.concat([old, df], ignore_index=True)
    df.to_csv(p, index=False)
    return df


def main():
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(ROOT, "smartmoney.yaml")) as f:
        full = yaml.safe_load(f)
    cfg, min_cap = full["insiders"], full.get("min_market_cap_musd", 0)

    ok, buys = True, pd.DataFrame()
    try:
        buys = openinsider(days=14, buys=True, min_k=cfg["min_trade_usd"] / 1000)
        buys = buys[buys["type"].astype(str).str.startswith("P")]   # P = open-market purchase
        log("download buys", "PASS", f"{len(buys)} purchases filed in the last 14 days")
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        log("download buys", "FAIL", f"{type(e).__name__}: {e}")
        ok = False

    clusters = find_clusters(buys, cfg) if len(buys) else pd.DataFrame()
    singles = big_stake_buys(buys, cfg, set(clusters["ticker"]) if len(clusters) else set()) if len(buys) else pd.DataFrame()

    # Market cap filter + price context
    hist_path = os.path.join(OUT, "clusters.csv")
    hist = pd.read_csv(hist_path) if os.path.exists(hist_path) else pd.DataFrame(columns=["run_date", "ticker"])
    names = list(clusters["ticker"]) if len(clusters) else []
    names += list(singles["ticker"].unique()) if len(singles) else []
    px = pd.DataFrame()
    try:
        caps = market_caps(sorted(set(names)))
        if len(clusters):
            clusters["mcap"] = clusters["ticker"].map(caps)
            clusters = clusters[clusters["mcap"].isna() | (clusters["mcap"] >= min_cap)]
        if len(singles):
            singles = singles[singles["ticker"].map(caps).fillna(min_cap) >= min_cap]
        px = price_history(names + list(hist["ticker"].dropna().unique()))
        if len(clusters):
            clusters["ret_3m"] = [ret(px, t, 91) for t in clusters["ticker"]]
            clusters["off_high"] = [((px[t].dropna().iloc[-1] / px[t].dropna().iloc[-252:].max() - 1) * 100)
                                    if t in px and px[t].notna().any() else None for t in clusters["ticker"]]
            clusters["price_at_flag"] = [px[t].dropna().iloc[-1] if t in px and px[t].notna().any() else None
                                         for t in clusters["ticker"]]
        log("prices", "PASS", f"{len(px.columns)} tickers")
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        log("prices", "FAIL", f"{type(e).__name__}: {e}")

    # Rank: CEO/CFO first, then number of insiders, then dollars
    if len(clusters):
        clusters = clusters.sort_values(["has_ceo_cfo", "n_insiders", "total_usd"], ascending=False)
        out = clusters.copy()
        out.insert(0, "run_date", RUN_DATE)
        hist = append_csv(out, "clusters.csv")
    log("clusters", "PASS" if ok else "FAIL", f"{len(clusters)} clusters, {len(singles)} big single bets")
    if len(buys):
        buys.to_csv(os.path.join(OUT, "buys_latest.csv"), index=False)

    board = None
    try:
        if len(px) and len(hist):
            board = scoreboard(hist, px, cfg["scoreboard_weeks"])
    except Exception as e:  # noqa: BLE001
        log("scoreboard", "FAIL", e)

    wl = None
    try:
        tick = watchlist_tickers()
        wl = watchlist_trades(tick)
        log("watchlist", "PASS", f"{len(wl)} trades at {', '.join(tick)}")
    except Exception as e:  # noqa: BLE001
        log("watchlist", "FAIL", e)

    write_report(clusters, singles, wl, board, cfg, ok)
    pd.DataFrame(LOG).to_csv(os.path.join(OUT, "run_log.csv"), mode="a", index=False,
                             header=not os.path.exists(os.path.join(OUT, "run_log.csv")))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
