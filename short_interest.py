"""
short_interest.py: SHORT INTEREST tracker (FINRA, updated twice a month).

WHAT IT DOES, in plain words
    "Short interest" = how many shares people have borrowed and sold, betting the price falls.
    Brokers report it to FINRA for every US stock twice a month (positions as of mid-month and
    month-end, published about a week later). Three numbers matter:
      - % of shares outstanding sold short. Above ~10% is a lot; above 20% is "crowded".
      - Days to cover = shares short / average daily volume. How many days of normal trading
        it would take every short to buy back. High (7+) means a good-news surprise can cause
        a "short squeeze" (shorts rushing to buy, pushing the price up even more).
      - The CHANGE since last report. Shorts piling in = smart money may know something;
        shorts covering = the bear case may be cracking.
    Why you care: pitching a SHORT that's already crowded means your idea is "priced in" and
    you carry squeeze risk (judges will ask). Pitching a LONG that's heavily shorted means you
    must explain why the shorts are wrong, and if you're right, the covering adds fuel.

    Every Monday this script:
      1. Gets the newest FINRA short interest for every listed stock.
      2. Detailed table for YOUR names: watchlist.yaml + this week's pitch idea screen +
         red-flag scanner (+ extra_tickers in smartmoney.yaml), with ~6 months of history.
      3. Daily "short volume" for your names (FINRA Reg SHO files): a noisier but DAILY read
         on shorting between the twice-monthly reports.
      4. Market-wide lists: most crowded shorts, shorts piling in, shorts covering.

OUTPUT (data/short_interest/)
    LATEST.md        this week's report (the Monday email shows the top of it)
    reports/<date>.md  every week's report
    history.csv      short interest for your names, every report date (builds a long history)
    market_latest.csv  every listed stock, newest report (open in Excel to sort yourself)
    run_log.csv      PASS/FAIL for each step

Costs nothing: GitHub's free computers (.github/workflows/smart_money.yml), free FINRA + SEC data.
To run by hand:  python short_interest.py
"""
import datetime as dt
import io
import os
import sys
import time
import traceback

import pandas as pd
import requests
import yaml

from altdata import common
from screen import load_shares, load_tickers

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "short_interest")
TODAY = dt.date.today()
RUN_DATE = TODAY.isoformat()
LOG = []
API = "https://api.finra.org/data/group/otcMarket/name/consolidatedShortInterest"
DEBUG = os.environ.get("SI_DEBUG") == "1"

# FINRA's field names -> ours (FINRA has renamed fields before, so we accept several spellings)
FIELDS = {"symbolCode": "ticker", "issueSymbolIdentifier": "ticker", "issueName": "name",
          "settlementDate": "date", "currentShortPositionQuantity": "short",
          "currentShortShareNumber": "short", "previousShortPositionQuantity": "short_prev",
          "previousShortShareNumber": "short_prev", "averageDailyVolumeQuantity": "adv",
          "averageShortShareNumber": "adv", "daysToCoverQuantity": "dtc", "daysToCoverNumber": "dtc",
          "marketClassCode": "market", "marketCategoryCode": "market"}


def log(step, status, note=""):
    print(f"[{status}] {step}: {note}")
    LOG.append({"run_date": RUN_DATE, "step": step, "status": status, "note": str(note)[:300]})


# ---------------------------------------------------------------------------
# 1. FINRA short interest
# ---------------------------------------------------------------------------
def finra(payload):
    """One request to FINRA's free data API (no key needed for public data)."""
    for attempt in range(4):
        r = requests.post(API, json=payload, timeout=120,
                          headers={"Content-Type": "application/json", "Accept": "application/json",
                                   "User-Agent": common.user_agent()})
        if r.status_code in (429, 500, 502, 503, 504):
            time.sleep(5 * (attempt + 1))
            continue
        if r.status_code == 204 or not r.text.strip():
            return pd.DataFrame()
        r.raise_for_status()
        df = pd.DataFrame(r.json())
        if DEBUG and len(df):
            print("FINRA columns:", list(df.columns), "\n", df.head(2).to_dict("records"))
        df = df.rename(columns={k: v for k, v in FIELDS.items() if k in df.columns})
        df = df.loc[:, ~df.columns.duplicated()]
        for c in ["short", "short_prev", "adv", "dtc"]:
            if c in df:
                df[c] = pd.to_numeric(df[c], errors="coerce")
        return df
    r.raise_for_status()


def latest_date(hist=None):
    """The newest settlement date FINRA has published (read off your names' history)."""
    if hist is not None and len(hist) and "date" in hist:
        return str(hist["date"].max())[:10]
    # Fallback: try the usual dates (15th and month-end, moved to a business day) going back
    for back in range(0, 45):
        day = TODAY - dt.timedelta(days=back)
        test = finra({"limit": 1, "compareFilters": [{"compareType": "EQUAL", "fieldName": "settlementDate",
                                                       "fieldValue": day.isoformat()}]})
        if len(test):
            return day.isoformat()
    raise RuntimeError("couldn't find a recent FINRA settlement date")


def whole_market(date):
    """Every security's short interest on one settlement date (FINRA pages 5,000 rows at a time)."""
    frames, off = [], 0
    while True:
        d = finra({"limit": 5000, "offset": off, "dateRangeFilters": [
            {"fieldName": "settlementDate", "startDate": date, "endDate": date}]})
        if d.empty:
            break
        frames.append(d)
        off += len(d)
        if len(d) < 5000 or off > 60000:
            break
        time.sleep(1)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def history_for(tickers, months=7):
    """~7 months of twice-monthly short interest for a list of tickers, in one request."""
    start = (TODAY - dt.timedelta(days=31 * months)).isoformat()
    return finra({"limit": 5000, "domainFilters": [{"fieldName": "symbolCode", "values": list(tickers)}],
                  "dateRangeFilters": [{"fieldName": "settlementDate", "startDate": start,
                                        "endDate": RUN_DATE}]})


# ---------------------------------------------------------------------------
# 2. Daily short sale volume (FINRA Reg SHO files)
# ---------------------------------------------------------------------------
def short_volume(tickers, days=30):
    """Share of each day's trading volume that was a short sale, last ~20 trading days.
    Noisy (market makers short to fill buy orders all day), so look at the TREND, not the level."""
    rows = []
    for back in range(1, days + 1):
        d = TODAY - dt.timedelta(days=back)
        if d.weekday() >= 5:
            continue
        url = f"https://cdn.finra.org/equity/regsho/daily/CNMSshvol{d:%Y%m%d}.txt"
        r = requests.get(url, timeout=60, headers={"User-Agent": common.user_agent()})
        if r.status_code != 200:
            continue    # holiday or not published yet
        df = pd.read_csv(io.StringIO(r.text), sep="|", dtype={"Symbol": str})
        df = df[df["Symbol"].isin(tickers)]
        df["date"] = d
        rows.append(df)
        time.sleep(0.3)
    if not rows:
        return pd.DataFrame()
    df = pd.concat(rows)
    df["ratio"] = df["ShortVolume"] / df["TotalVolume"] * 100
    return df


# ---------------------------------------------------------------------------
# 3. Who to track
# ---------------------------------------------------------------------------
def tracked_names(cfg):
    names = {}
    with open(os.path.join(ROOT, "watchlist.yaml")) as f:
        for c in (yaml.safe_load(f) or {}).get("companies", []):
            if "." not in str(c["ticker"]):
                names[c["ticker"]] = "watchlist"
    for t in cfg.get("extra_tickers") or []:
        names.setdefault(t.upper(), "your list")
    for flag, path, label in [("include_screener", "data/screener/history.csv", "idea screen"),
                              ("include_redflags", "data/redflags/history.csv", "red flags")]:
        p = os.path.join(ROOT, path)
        if cfg.get(flag) and os.path.exists(p):
            h = pd.read_csv(p, dtype=str)
            h = h[h["run_date"] == h["run_date"].max()]
            if label == "red flags" and os.path.exists(os.path.join(ROOT, "data/redflags/ranking_latest.csv")):
                rk = pd.read_csv(os.path.join(ROOT, "data/redflags/ranking_latest.csv"), dtype=str)
                tick = list(rk["ticker"].head(25)) if "ticker" in rk else list(h["ticker"])[:25]
            else:
                tick = list(dict.fromkeys(h["ticker"]))[:40]
            for t in tick:
                if isinstance(t, str) and t.isascii() and " " not in t and "(" not in t:
                    names.setdefault(t.upper(), label)
    return names


# ---------------------------------------------------------------------------
# 4. Report
# ---------------------------------------------------------------------------
def pct(x, signed=False):
    return "?" if pd.isna(x) else (f"{x:+.0f}%" if signed else f"{x:.1f}%")


def mshares(x):
    return "?" if pd.isna(x) else (f"{x / 1e6:,.1f}M" if x >= 1e6 else f"{x / 1e3:,.0f}k")


def trend(series):
    """Tiny text sparkline of the last few reports, oldest -> newest."""
    s = series.dropna().tail(8)
    if len(s) < 2:
        return ""
    lo, hi = s.min(), s.max()
    bars = "▁▂▃▄▅▆▇█"
    return "".join(bars[int((v - lo) / (hi - lo) * 7) if hi > lo else 3] for v in s)


def write_report(date, mk, tracked, hist, sv, cfg, ok):
    L = [f"# Short interest: week of {RUN_DATE}", ""]
    L += [f"Newest FINRA report: positions as of **{date or '?'}** (published twice a month, ~1 week later). "
          "% short = shares sold short / shares outstanding. Days to cover = shares short / average daily volume; "
          "7+ days means a squeeze risk for shorts.", ""]
    if not ok:
        L += ["**The FINRA download FAILED this week** (see run_log.csv).", ""]
    L += ["## Your names", ""]
    if tracked is None or tracked.empty:
        L += ["No data for your names this week.", ""]
    else:
        L += ["| Ticker | Why tracked | % short | Days to cover | Change vs last report | Last ~8 reports | Short vol 5d vs 20d |",
              "|---|---|---|---|---|---|---|"]
        for _, r in tracked.iterrows():
            L.append(f"| {r['ticker']} | {r['why']} | {pct(r.get('si_pct'))} | "
                     f"{'?' if pd.isna(r.get('dtc')) else format(r['dtc'], '.1f')} | {pct(r.get('chg_pct'), True)} | "
                     f"{r.get('spark', '')} | {r.get('sv', '')} |")
        L += ["", "Short vol = share of daily trading that was short sales (FINRA Reg SHO). Its level is always "
              "high (~40-50%) because market makers short to fill orders; a jump of 10+ points vs the 20-day "
              "average is the part worth noticing.", ""]
    if mk is not None and len(mk):
        top = cfg["top_n"]
        crowded = mk[mk["si_pct"] >= cfg["crowded_min_pct"]].sort_values("si_pct", ascending=False).head(top)
        piling = mk[(mk["chg_pct"] >= cfg["piling_in_min_change_pct"]) & (mk["si_pct"] >= cfg["piling_in_min_pct"])]
        piling = piling.sort_values("si_pct_chg_pts", ascending=False).head(top)
        cover = mk[(mk["chg_pct"] <= -cfg["piling_in_min_change_pct"]) & (mk["si_pct_prev"] >= cfg["piling_in_min_pct"])]
        cover = cover.sort_values("si_pct_chg_pts").head(top)
        for title, df, blurb in [
            ("Shorts piling in", piling, "Short interest jumped since the last report. Someone is building a bearish bet: find out why."),
            ("Most crowded shorts", crowded, "The most heavily shorted stocks. As a short pitch: priced in + squeeze risk. As a long: the shorts are your counterparty."),
            ("Shorts covering", cover, "Short interest fell sharply. The bear case may be cracking, or the shorts already won.")]:
            L += [f"## {title}", "", blurb, ""]
            if df.empty:
                L += ["None this report.", ""]
                continue
            L += ["| Ticker | Company | % short | Was | Days to cover | Mkt cap |", "|---|---|---|---|---|---|"]
            for _, r in df.iterrows():
                cap = f"${r['mcap']:,.0f}M" if pd.notna(r.get("mcap")) else "?"
                odd = " ⚠" if pd.notna(r.get("chg_pct")) and r["chg_pct"] > 300 else ""
                L.append(f"| {r['ticker']}{odd} | {str(r.get('name', ''))[:28]} | {pct(r['si_pct'])} | {pct(r['si_pct_prev'])} | "
                         f"{'?' if pd.isna(r['dtc']) else format(r['dtc'], '.1f')} | {cap} |")
            L.append("")
        L += ["⚠ = short interest more than quadrupled in two weeks. Can be real, but check for a data quirk "
              "(share split, index add, convertible bond hedging) before reading anything into it.", ""]
    L += ["---", "Source: FINRA consolidated short interest + Reg SHO daily short volume; shares outstanding "
          "from SEC filings; market caps from Yahoo Finance. Settings: smartmoney.yaml. Full table: "
          "data/short_interest/market_latest.csv."]
    text = "\n".join(L) + "\n"
    os.makedirs(os.path.join(OUT, "reports"), exist_ok=True)
    for p in (os.path.join(OUT, "LATEST.md"), os.path.join(OUT, "reports", f"{RUN_DATE}.md")):
        with open(p, "w") as f:
            f.write(text)
    print(text)


def main():
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(ROOT, "smartmoney.yaml")) as f:
        full = yaml.safe_load(f)
    cfg, min_cap = full["short_interest"], full.get("min_market_cap_musd", 0)
    ok, date, mk, tracked, sv = True, None, pd.DataFrame(), pd.DataFrame(), pd.DataFrame()

    # Shares outstanding (SEC) so short interest can be shown as % of the company
    shares = {}
    try:
        tk = load_tickers()
        sh = load_shares()
        shares = {tk.loc[c, "ticker"]: v for c, v in sh.items() if c in tk.index}
        log("shares outstanding", "PASS", f"{len(shares)} companies")
    except Exception as e:  # noqa: BLE001
        log("shares outstanding", "FAIL", f"{type(e).__name__}: {e}")

    def add_pct(df):
        df["shares_out"] = df["ticker"].map(shares)
        df["si_pct"] = df["short"] / df["shares_out"] * 100
        df["si_pct_prev"] = df["short_prev"] / df["shares_out"] * 100
        df["si_pct_chg_pts"] = df["si_pct"] - df["si_pct_prev"]
        df["chg_pct"] = (df["short"] / df["short_prev"].where(df["short_prev"] > 0) - 1) * 100
        df.loc[df["si_pct"] > 150, ["si_pct", "si_pct_prev", "si_pct_chg_pts"]] = None   # bad share count
        return df

    # Your names: ~7 months of history (also tells us the newest report date)
    names, h_all = tracked_names(cfg), pd.DataFrame()
    try:
        h_all = history_for(list(names))
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        log("FINRA history", "FAIL", f"{type(e).__name__}: {e}")

    # Market-wide
    try:
        date = latest_date(h_all)
        mk = whole_market(date)
        mk = mk[mk["ticker"].isin(shares.keys())] if shares else mk     # listed companies only
        mk = add_pct(mk)
        mk.to_csv(os.path.join(OUT, "market_latest.csv"), index=False)
        log("FINRA market", "PASS", f"{date}: {len(mk)} listed stocks")
        # Market caps only for names that could make a list (Yahoo is slow for thousands)
        liquid = mk[mk["adv"].fillna(0) >= cfg["min_avg_volume"]]
        cand = liquid[(liquid["si_pct"] >= min(cfg["crowded_min_pct"], cfg["piling_in_min_pct"]))
                      | (liquid["si_pct_prev"] >= cfg["piling_in_min_pct"])]
        cand = pd.concat([cand.sort_values("si_pct", ascending=False).head(80),
                          cand.sort_values("si_pct_chg_pts", ascending=False).head(60),
                          cand.sort_values("si_pct_chg_pts").head(60)]).drop_duplicates("ticker")
        import yfinance as yf
        caps = {}
        for t in cand["ticker"]:
            try:
                caps[t] = float(yf.Ticker(t).fast_info["market_cap"]) / 1e6
            except Exception:  # noqa: BLE001
                pass
            time.sleep(0.15)
        cand["mcap"] = cand["ticker"].map(caps)
        mk = cand[cand["mcap"].fillna(0) >= min_cap]
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        log("FINRA market", "FAIL", f"{type(e).__name__}: {e}")
        ok = False

    # Your names, with history
    try:
        h = h_all
        if len(h):
            h = add_pct(h).sort_values(["ticker", "date"])
            p = os.path.join(OUT, "history.csv")
            keep = ["date", "ticker", "short", "short_prev", "adv", "dtc", "shares_out", "si_pct"]
            allh = pd.concat([pd.read_csv(p), h[keep]]) if os.path.exists(p) else h[keep]
            allh["date"] = allh["date"].astype(str).str[:10]
            allh.drop_duplicates(["date", "ticker"], keep="last").sort_values(["ticker", "date"]).to_csv(p, index=False)
            last = h.groupby("ticker").tail(1).set_index("ticker")
            tracked = pd.DataFrame({"ticker": list(names), "why": list(names.values())})
            for c in ["si_pct", "dtc", "chg_pct"]:
                tracked[c] = tracked["ticker"].map(last[c])
            tracked["spark"] = tracked["ticker"].map(lambda t: trend(h[h["ticker"] == t]["short"]))
            tracked = tracked.dropna(subset=["dtc"], how="all")
        log("your names", "PASS", f"{len(tracked)} of {len(names)} have FINRA data")
        sv = short_volume(set(names))
        if len(sv):
            for t in tracked["ticker"]:
                s = sv[sv["Symbol"] == t].sort_values("date")["ratio"]
                if len(s) >= 5:
                    a5, a20 = s.tail(5).mean(), s.tail(20).mean()
                    tracked.loc[tracked["ticker"] == t, "sv"] = f"{a5:.0f}% vs {a20:.0f}%" + (" ⬆" if a5 - a20 >= 10 else "")
        log("short volume", "PASS" if len(sv) else "FAIL", f"{sv['date'].nunique() if len(sv) else 0} days")
        # watchlist first, then highest % short
        tracked["order"] = (tracked["why"] != "watchlist").astype(int)
        tracked = tracked.sort_values(["order", "si_pct"], ascending=[True, False])
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        log("your names", "FAIL", f"{type(e).__name__}: {e}")

    write_report(date, mk, tracked, None, sv, cfg, ok)
    p = os.path.join(OUT, "run_log.csv")
    pd.DataFrame(LOG).to_csv(p, mode="a", index=False, header=not os.path.exists(p))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
