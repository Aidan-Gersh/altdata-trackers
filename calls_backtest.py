"""
calls_backtest.py: does the earnings call lie detector actually predict stock moves?

Plain English: we go back in time, score thousands of past calls exactly the way the weekly
report does (each call vs. that company's previous 8 calls), then check how each stock did
over the next 1 and 3 months compared with the S&P 500. If the tool works, high-score calls
(management suddenly evasive) should be followed by worse returns than low-score calls.

This is run by hand (Actions > "Earnings call lie detector backtest" > Run workflow). It takes
30 to 60 minutes of free GitHub time. Output: data/calls/BACKTEST.md and backtest_calls.csv.

    python calls_backtest.py --symbols 1500 --start 2023-01-01
"""
import argparse
import datetime as dt
import os
import random
import time

import numpy as np
import pandas as pd

from altdata import calls

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "calls")
PRICES_URL = f"{calls.DATASET}/data/US/stock_prices.parquet"


def load_prices(symbols, start):
    """Daily closes from the same free dataset (falls back to Yahoo if that fails)."""
    import duckdb
    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs;")
    try:
        cols = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM '{PRICES_URL}'").fetchall()]
        print("price columns:", cols, flush=True)
        date_col = next(c for c in cols if "date" in c.lower())
        close_col = next((c for c in cols if c.lower() in ("close", "adj_close", "adjclose")), None) \
            or next(c for c in cols if "close" in c.lower())
        syms = sorted(set(symbols) | {"SPY"})
        frames = []
        for i in range(0, len(syms), 500):
            chunk = syms[i:i + 500]
            frames.append(con.execute(
                f"SELECT symbol, {date_col} AS d, {close_col} AS c FROM '{PRICES_URL}' "
                f"WHERE symbol IN ({','.join('?' * len(chunk))}) AND {date_col} >= ?", chunk + [start]).fetchdf())
        px = pd.concat(frames)
        px["d"] = pd.to_datetime(px["d"])
        wide = px.pivot_table(index="d", columns="symbol", values="c").sort_index()
        if "SPY" not in wide:
            raise RuntimeError("SPY missing from dataset prices")
        return wide
    except Exception as e:  # noqa: BLE001
        print("dataset prices failed, using Yahoo:", e, flush=True)
        import yfinance as yf
        syms = sorted(set(symbols) | {"SPY"})
        parts = []
        for i in range(0, len(syms), 200):
            d = yf.download([s.replace(".", "-") for s in syms[i:i + 200]], start=start, progress=False,
                            auto_adjust=True, threads=True)["Close"]
            parts.append(d)
            time.sleep(2)
        wide = pd.concat(parts, axis=1)
        wide.columns = [c.replace("-", ".") for c in wide.columns]
        return wide


def fwd_returns(wide, sym, date, horizons=(21, 63)):
    if sym not in wide:
        return {}
    s, spy = wide[sym], wide["SPY"]
    after = s.index[s.index > pd.Timestamp(date)]
    if len(after) < 2:
        return {}
    i0 = s.index.get_loc(after[0])        # first close after the call (no peeking at call-day close)
    out = {}
    for h in horizons:
        j = i0 + h
        if j >= len(s) or pd.isna(s.iloc[i0]) or pd.isna(s.iloc[j]):
            continue
        r = s.iloc[j] / s.iloc[i0] - 1
        rs = spy.iloc[j] / spy.iloc[i0] - 1
        out[f"ret{h}"] = r
        out[f"xret{h}"] = r - rs
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbols", type=int, default=1500, help="random sample of companies (0 = all)")
    ap.add_argument("--start", default="2023-01-01", help="score calls from this date on")
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    t0 = time.time()
    path = calls.download(os.path.join(os.environ.get("RUNNER_TEMP", "/tmp"), "calls.parquet"))
    src = calls.Source(path)
    idx = src.index()
    idx = idx[idx.n_paras >= calls.MIN_PARAS]
    end = (dt.date.today() - dt.timedelta(days=95)).isoformat()      # need 63 trading days after
    hist_start = (dt.date.fromisoformat(args.start) - dt.timedelta(days=3 * 365)).isoformat()
    syms = sorted(idx[(idx.report_date >= args.start) & (idx.report_date <= end)].symbol.unique())
    if args.symbols and len(syms) > args.symbols:
        syms = sorted(random.Random(args.seed).sample(syms, args.symbols))
    sub = idx[idx.symbol.isin(syms) & (idx.report_date >= hist_start) & (idx.report_date <= end)]
    print(f"{len(syms)} companies, {len(sub)} calls to score", flush=True)

    rows = []
    keys = [(r.symbol, int(r.fiscal_year), int(r.fiscal_quarter)) for r in sub.itertuples()]
    meta = sub.set_index(["symbol", "fiscal_year", "fiscal_quarter"]).report_date.to_dict()
    for i in range(0, len(keys), 400):
        for k, paras in src.transcripts(keys[i:i + 400]).items():
            try:
                m, _ = calls.score_call(paras)
            except Exception:  # noqa: BLE001
                continue
            if m:
                rows.append({"symbol": k[0], "fiscal_year": k[1], "fiscal_quarter": k[2], "report_date": meta[k]} | m)
        print(f"  scored {min(i + 400, len(keys))}/{len(keys)} ({time.time() - t0:.0f}s)", flush=True)
    df = pd.DataFrame(rows)
    df = pd.concat([calls.shift_scores(g) for _, g in df.groupby("symbol")], ignore_index=True)
    df = df[(df.report_date >= args.start) & df.shift_score.notna()]
    print(f"{len(df)} calls with a shift score", flush=True)

    wide = load_prices(df.symbol.unique(), args.start)
    fr = [fwd_returns(wide, r.symbol, r.report_date) for r in df.itertuples()]
    df = pd.concat([df.reset_index(drop=True), pd.DataFrame(fr)], axis=1).dropna(subset=["xret63"])
    # trim crazy outliers (penny-stock spikes, bad prices) so one name can't drive the averages
    for c in ("xret21", "xret63"):
        lo, hi = df[c].quantile([0.01, 0.99])
        df[c] = df[c].clip(lo, hi)
    df["bucket"] = pd.qcut(df.shift_score.rank(method="first"), 5, labels=["1 (most forthcoming)", "2", "3", "4", "5 (most evasive)"])
    keep = ["symbol", "fiscal_year", "fiscal_quarter", "report_date", "shift_score", "evasion_pct", "drivers",
            "xret21", "xret63"] + list(calls.SIGNALS)
    df[[c for c in keep if c in df]].to_csv(os.path.join(OUT, "backtest_calls.csv"), index=False)
    write_report(df, args, time.time() - t0)


def write_report(df, args, secs):
    def pct(x):
        return f"{100 * x:+.2f}%"
    g = df.groupby("bucket", observed=True)
    L = [f"# Earnings call lie detector backtest: {dt.date.today().isoformat()}", "",
         f"{len(df):,} past calls from {df.symbol.nunique():,} randomly chosen US companies, {args.start} onward, "
         "each scored exactly like the weekly report (vs. that company's previous 8 calls). Returns are vs. the "
         "S&P 500 (SPY), starting at the first close AFTER the call, so no peeking. Extremes trimmed at the 1st/99th percentile.", "",
         "## Do evasive calls lead to worse stock returns?", "",
         "| Shift score group | Calls | Avg score | Next 1 month vs S&P | Next 3 months vs S&P | % beating S&P (3 mo) |",
         "|---|---|---|---|---|---|"]
    for b, x in g:
        L.append(f"| {b} | {len(x):,} | {x.shift_score.mean():.0f} | {pct(x.xret21.mean())} | {pct(x.xret63.mean())} | "
                 f"{100 * (x.xret63 > 0).mean():.0f}% |")
    top, bot = df[df.bucket.astype(str).str.startswith("5")], df[df.bucket.astype(str).str.startswith("1")]
    spread = bot.xret63.mean() - top.xret63.mean()
    se = np.sqrt(top.xret63.var() / len(top) + bot.xret63.var() / len(bot))
    t = spread / se if se else float("nan")
    L += ["", f"**Most forthcoming minus most evasive, 3 months: {pct(spread)} (t-stat {t:.1f}; above ~2 means "
          "unlikely to be luck).**", ""]
    hi = df[df.shift_score >= df.shift_score.quantile(0.9)]
    L += [f"Top 10% of shift scores (shift score 90+ in the weekly report): {len(hi):,} calls, next 3 months vs S&P "
          f"{pct(hi.xret63.mean())} on average, {100 * (hi.xret63 > 0).mean():.0f}% beat the S&P.", ""]
    L += ["## Levels, not changes: sort all calls into fifths by each raw measure", "",
          "Same test, but on how high each measure is in absolute terms (not vs. the company's own history). "
          "t-stat = fifth 5 minus fifth 1; with 13 measures tested, treat anything under about 3 as possibly luck.", "",
          "| Measure | Fifth 1 (lowest) | 2 | 3 | 4 | Fifth 5 (highest) | t-stat |", "|---|---|---|---|---|---|---|"]
    for k, (sign, w, label) in calls.SIGNALS.items():
        if k not in df:
            continue
        x = df[[k, "xret63"]].dropna()
        if len(x) < 500:
            continue
        b = pd.qcut(x[k].rank(method="first"), 5, labels=False)
        means = x.groupby(b).xret63.mean()
        a5, a1 = x[b == 4].xret63, x[b == 0].xret63
        tt = (a5.mean() - a1.mean()) / np.sqrt(a5.var() / len(a5) + a1.var() / len(a1))
        L.append(f"| {label} | " + " | ".join(pct(v) for v in means) + f" | {tt:+.1f} |")
    L.append("")
    L += ["## Which single signals carry the information?", "",
          "Correlation between each measure's change vs. the company's own history (z-score) and the next 3 months "
          "vs S&P. Negative = when this goes up, the stock tends to do worse. Rank correlation, so outliers don't dominate.", "",
          "| Signal | Correlation with 3-month return | Calls |", "|---|---|---|"]
    for k, (sign, w, label) in calls.SIGNALS.items():
        z = "z_" + k
        if z in df:
            d = df[[z, "xret63"]].dropna()
            if len(d) > 200:
                rho = d[z].rank().corr(d.xret63.rank())     # Spearman rank correlation, no scipy needed
                L.append(f"| {label} (`{k}`) | {rho:+.3f} | {len(d):,} |")
    L += ["", "## How to read this", "",
          "- Correlations of 0.02 to 0.05 sound tiny but are normal for real stock signals over thousands of calls; "
          "a weekly signal with a reliable spread of 1 to 2% a quarter would interest a hedge fund.",
          "- If a signal's sign is the wrong way round (positive), consider lowering its weight in `SIGNALS` in "
          "`altdata/calls.py`. Re-run this backtest after any change. Don't over-tune: the more you tweak to fit the "
          "past, the less it will work in the future.",
          "- Biases to mention to a judge: only companies still in the dataset today (survivorship), and free price "
          "data that may not adjust for every split (the 1%/99% trim limits the damage).", "",
          f"Run took {secs / 60:.0f} minutes. Every call with its score and returns: `data/calls/backtest_calls.csv`.", ""]
    with open(os.path.join(OUT, "BACKTEST.md"), "w") as f:
        f.write("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
