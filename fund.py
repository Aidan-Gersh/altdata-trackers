"""
fund.py: the PAPER hedge fund. Runs every Monday on GitHub's free computers (no Claude
credits), after the other trackers, and before the 9 AM digest email.

WHAT IT DOES, in plain words
    1. Reads the newest findings of every tracker in this repo (insider clusters, activist 13Ds,
       distress signs, accounting red flags, SEC comment letters, short interest, IPO lock-ups,
       the idea screen, distressed bond prices) and logs each one as a "signal event".
    2. Rebuilds years of the same signals from free sources (fund/history.py) and BACKTESTS them:
       did stocks with each signal beat (or, for short signals, lag) the S&P 500 afterwards?
    3. Scores every stock, picks the strongest longs and shorts, sizes them, applies stop-losses
       and liquidity rules (fund.yaml), and writes down every trade with the reason.
    4. Runs a small corporate-bond sleeve (fund/credit.py) priced from FINRA TRACE.
    5. Tracks the fund against the S&P 500 and high-yield bonds, and shows which signals are
       making or losing the money.

OUTPUT (data/fund/)
    LATEST.md          this week: scoreboard, trades with reasons, holdings, which signals work
    TRADES.md          trade journal (every trade ever, with its reason); trades.csv = same in Excel
    nav.csv            the live track record, one row per week
    live_rebalances.csv  every weekly portfolio (ticker, side, weight, score, signals)
    signal_log.csv     every signal event the trackers have produced
    credit/            bond holdings and bond sleeve value
    backtest/          rebuilt signal history, the event study and the simulated fund
    docs/index.html    the same report as a web page

Run by hand:  python fund.py            (normal weekly run)
              python fund.py --quick    (skip downloading new history; use what's saved)
"""
import argparse
import datetime as dt
import json
import os
import sys
import time
import traceback

import pandas as pd
import yaml

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
from altdata import common   # noqa: E402
from fund import engine, history, live, prices, report   # noqa: E402

OUT = os.path.join(ROOT, "data", "fund")
TODAY = dt.date.today()
STATUS = []


def log(step, ok, note=""):
    st = ok if isinstance(ok, str) else ("PASS" if ok else "FAIL")
    print(f"[{st}] {step}: {note}")
    STATUS.append((step, st, str(note)[:300]))


def load_cfg():
    with open(os.path.join(ROOT, "fund.yaml")) as f:
        return yaml.safe_load(f)


def sec_ticker_list():
    d = common.get_json("https://www.sec.gov/files/company_tickers.json")
    return pd.DataFrame(list(d.values())).rename(columns={"cik_str": "cik"})


def read_csv(name, **kw):
    p = os.path.join(OUT, name)
    return pd.read_csv(p, **kw) if os.path.exists(p) and os.path.getsize(p) > 0 else pd.DataFrame()


def mondays(start, end):
    d = pd.Timestamp(start)
    d += pd.Timedelta(days=(7 - d.weekday()) % 7)
    out = []
    while d <= end:
        out.append(d)
        d += pd.Timedelta(days=7)
    return out


# ---------------------------------------------------------------------------
def update_signal_log(ev):
    """Keep every live signal event forever (so old signals keep fading out correctly)."""
    old = read_csv("signal_log.csv")
    allv = pd.concat([old, ev], ignore_index=True) if len(old) else ev.copy()
    if allv.empty:
        return allv
    allv["date"] = pd.to_datetime(allv["date"], format="mixed").dt.normalize()
    allv = allv.drop_duplicates(["date", "ticker", "signal"], keep="last").sort_values(["date", "ticker"])
    allv.to_csv(os.path.join(OUT, "signal_log.csv"), index=False)
    return allv


def bankrupt_exclusions(hist):
    b = hist[hist["signal"] == "bankrupt"][["ticker", "date"]] if len(hist) else pd.DataFrame(columns=["ticker", "date"])

    def fn(d):
        x = b[(b["date"] <= d) & (b["date"] >= d - pd.Timedelta(weeks=52))]
        return {r.ticker: f"filed for Chapter 11 ({r.date.date()})" for r in x.itertuples()}
    return fn


def holdings_from(reb, close):
    """Rebuild what the live fund holds (and since when / at what price) from the saved portfolios."""
    if reb.empty:
        return {}
    d = reb["date"].max()
    g = reb[(reb["date"] == d) & (reb["ticker"] != "CASH")]
    out = {}
    for r in g.itertuples():
        since = report.held_since(reb, r.ticker, r.side)
        px = None
        if r.ticker in close and since is not None:
            _, px = engine.first_on_or_after(close[r.ticker], since)
        out[r.ticker] = dict(side=r.side, entry_date=since, entry_px=px, weight=float(r.weight))
    return out


def cooldowns_from(trades, cfg):
    out = {}
    if trades.empty or "reason" not in trades:
        return out
    st = trades[trades["reason"].astype(str).str.startswith("stop-loss") & (trades.get("sleeve", "equity") != "credit")]
    for r in st.itertuples():
        until = pd.Timestamp(r.date) + pd.Timedelta(weeks=cfg["equity"].get("cooldown_weeks", 4))
        out[r.ticker] = max(out.get(r.ticker, until), until)
    return out


def window_return(close, t, a, b=None):
    if t not in close:
        return None
    s = close[t].dropna()
    s = s[s.index >= pd.Timestamp(a)]
    if b is not None:
        s = s[s.index <= pd.Timestamp(b)]
    return float(s.iloc[-1] / s.iloc[0] - 1) if len(s) >= 2 else None


# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="don't download new signal history")
    ap.add_argument("--history-minutes", type=float, default=float(os.environ.get("FUND_HISTORY_MINUTES", 60)))
    ap.add_argument("--no-credit", action="store_true")
    args = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    cfg = load_cfg()
    asof = pd.Timestamp(TODAY)
    run = TODAY.isoformat()
    start = pd.Timestamp(cfg["backtest"]["start"])
    t0 = time.time()

    # 1. SEC ticker list (to match bond issuers to stocks)
    sec = None
    try:
        sec = sec_ticker_list()
        log("SEC ticker list", True, f"{len(sec):,} companies")
    except Exception as e:   # noqa: BLE001
        log("SEC ticker list", False, e)

    # 2. live signals from the trackers
    ev_live, excluded, st = live.collect(asof, cfg, sec)
    STATUS.extend(st)
    siglog = update_signal_log(ev_live)
    log("signal log", True, f"{len(ev_live)} events this run, {len(siglog):,} saved in total")

    # 3. history for the backtest
    if not args.quick:
        try:
            st, early = history.build(cfg, budget_minutes=args.history_minutes)
            STATUS.extend(st)
        except Exception as e:   # noqa: BLE001
            log("history rebuild", False, e)
            traceback.print_exc()
    hist = history.load_events()
    log("history events", len(hist) > 0, f"{len(hist):,} events: " +
        ", ".join(f"{k} {v}" for k, v in hist["signal"].value_counts().items()) if len(hist) else "none yet")

    # 4. prices
    live_reb = read_csv("live_rebalances.csv")
    if len(live_reb):
        live_reb["date"] = pd.to_datetime(live_reb["date"], format="mixed")
    tick = set(hist[hist["date"] >= start - pd.Timedelta(days=30)]["ticker"]) if len(hist) else set()
    tick |= set(siglog["ticker"]) if len(siglog) else set()
    tick |= set(live_reb["ticker"]) if len(live_reb) else set()
    tick |= {"SPY", "HYG", "IWM"}
    close, dv = prices.download(tick, (start - pd.Timedelta(days=45)).date())
    log("prices (Yahoo)", "SPY" in close, f"{close.shape[1]:,} of {len(tick):,} tickers, {len(close)} days")
    if "SPY" not in close:
        log("STOPPED", False, "No S&P 500 (SPY) prices from Yahoo this run, so no trades or returns. The signal "
                              "history downloaded so far is saved; just run it again later.")
        report_minimal(cfg, run)
        return
    spy = close["SPY"]
    # Main yardstick for "did the signal work": small caps (Russell 2000 ETF), because the signals
    # fire mostly on small and mid caps and 2023-26 was a mega-cap market. Beating the S&P can just
    # mean "was big tech"; beating small caps means the signal picked better stocks of the same kind.
    iwm = close["IWM"] if "IWM" in close else spy

    # 5. backtest
    horizons = cfg["backtest"]["horizons"]
    sig_all = engine.signal_table(cfg)
    bt_sigs = [k for k, v in cfg["signals"].items() if v.get("backtest")]
    bt_dir = os.path.join(OUT, "backtest")
    os.makedirs(bt_dir, exist_ok=True)
    study = pd.DataFrame()
    bt_perf, bt_spy, bt_iwm, bt_att, nav_bt = {}, {}, {}, pd.DataFrame(), pd.Series(dtype=float)
    extra = {}
    hb = hist[hist["signal"].isin(bt_sigs)] if len(hist) else hist
    if len(hb):
        try:
            fr = engine.forward_returns(hb, close, iwm, horizons, bench2=spy)
            study = engine.event_study(fr, sig_all, horizons)
            study.to_csv(os.path.join(bt_dir, "event_study.csv"), index=False)
            keep = ["date", "ticker", "signal", "strength", "company", "detail", "link"] + \
                   [c for c in fr.columns if c.startswith(("ret_", "xs_", "xspy_"))]
            fr[keep].to_csv(os.path.join(bt_dir, "events_with_returns.csv"), index=False)
            log("event study", True, f"{len(fr):,} events, {int((~fr['missing'].fillna(True).astype(bool)).sum()):,} with prices")
        except Exception as e:   # noqa: BLE001
            log("event study", False, e)
            traceback.print_exc()
        try:
            sig_bt = sig_all.loc[bt_sigs]
            last_px = close.index.max()
            dates = [d for d in mondays(start + pd.Timedelta(days=28), last_px) if d <= last_px]
            reb_bt, act_bt, _, _ = engine.run_decisions(hb, dates, close, dv, bankrupt_exclusions(hist), cfg, sig_bt)
            reb_bt.to_csv(os.path.join(bt_dir, "rebalances.csv"), index=False)
            nav_bt, per_bt = engine.simulate(reb_bt, close, cfg, bench=iwm)
            bt_perf = engine.perf_stats(nav_bt, spy)
            bt_spy = engine.perf_stats(spy.reindex(nav_bt.index).dropna(), spy) if len(nav_bt) else {}
            bt_iwm = engine.perf_stats(iwm.reindex(nav_bt.index).dropna(), spy) if len(nav_bt) else {}
            # each half on its own: where does the return really come from?
            for side, key in (("long", "bt_long"), ("short", "bt_short")):
                part = reb_bt[(reb_bt["side"] == side) | (reb_bt["ticker"] == "CASH")]
                part = pd.concat([part, reb_bt[["date"]].drop_duplicates().assign(ticker="CASH", side="", weight=0.0,
                                                                                    score=0.0, signals="")])
                nv, _ = engine.simulate(part, close, cfg)
                extra[key] = engine.perf_stats(nv, spy)

            yearly = pd.DataFrame({"Fund (sim)": nav_bt, "SPY": spy.reindex(nav_bt.index), "IWM": iwm.reindex(nav_bt.index)})
            yearly = yearly.resample("YE").last()
            first = pd.DataFrame({"Fund (sim)": nav_bt, "SPY": spy.reindex(nav_bt.index), "IWM": iwm.reindex(nav_bt.index)}).iloc[0]
            extra["yearly"] = yearly.div(yearly.shift(1).fillna(first)) - 1
            bt_att = engine.attribution(per_bt)
            if len(per_bt):
                pp = per_bt.copy()
                pp["signals"] = pp["signals"].map(lambda d: ";".join(f"{k}:{v:+.3f}" for k, v in (d or {}).items()))
                pp.to_csv(os.path.join(bt_dir, "positions.csv"), index=False)
                byname = pp.groupby("ticker").agg(contrib=("contrib", "sum"), contrib_xs=("contrib_xs", "sum"),
                                                  weeks=("start", "size"), side=("weight", lambda w: "long" if w.mean() > 0 else "short"),
                                                  best_week=("ret", "max"), worst_week=("ret", "min"),
                                                  first=("start", "min"), signals=("signals", "last")).reset_index()
                extra["winners"] = byname.sort_values("contrib", ascending=False).head(10)
                extra["losers"] = byname.sort_values("contrib").head(10)
            pd.DataFrame({"nav": nav_bt, "spy": spy.reindex(nav_bt.index) / spy.reindex(nav_bt.index).iloc[0]}).to_csv(
                os.path.join(bt_dir, "nav.csv"))
            bt_att.to_csv(os.path.join(bt_dir, "attribution.csv"), index=False)
            log("backtest portfolio", True, f"{len(dates)} weeks, total {bt_perf.get('total', 0):+.1%} vs SPY "
                                            f"{bt_spy.get('total', 0):+.1%}")
        except Exception as e:   # noqa: BLE001
            log("backtest portfolio", False, e)
            traceback.print_exc()

    tilts = engine.tilts_from_study(study, cfg) if cfg["backtest"].get("tilt_live_weights") else {}
    sig_live = engine.signal_table(cfg, tilts)

    # 6. live decision for this week
    trades = read_csv("trades.csv")
    if len(live_reb):
        redo = live_reb["date"] > asof - pd.Timedelta(days=6)        # a re-run in the same week replaces it
        if redo.any():
            log("same-week re-run", "PASS", f"replacing the decision of {live_reb[redo]['date'].max().date()}")
        live_reb = live_reb[~redo]
    if len(trades):
        trades = trades[(pd.to_datetime(trades["date"], format="mixed") <= asof - pd.Timedelta(days=6)) | (trades["sleeve"] == "credit")]
    holdings = holdings_from(live_reb, close)
    cooldown = cooldowns_from(trades, cfg)
    events_all = pd.concat([siglog, hist[hist["signal"] != "bankrupt"]], ignore_index=True) if len(hist) else siglog
    excl = dict(excluded)
    excl.update(bankrupt_exclusions(hist)(asof))
    reb_new, act_new, _, _ = engine.run_decisions(events_all, [asof], close, dv, lambda d: excl, cfg, sig_live,
                                                  holdings, cooldown)
    # rebuild the explanation parts for today's actions (run_decisions flattens them)
    sc_today = engine.score_book(events_all, asof, sig_live).set_index("ticker") if len(events_all) else pd.DataFrame()
    acts_today = []
    for a in act_new.to_dict("records") if len(act_new) else []:
        a["sleeve"] = "equity"
        a["parts"] = sc_today.loc[a["ticker"], "parts"] if a["action"] in ("BUY", "SHORT", "ADD", "TRIM") and a["ticker"] in sc_today.index else []
        if a["action"] in ("SELL", "COVER") and a["ticker"] in holdings:
            h = holdings[a["ticker"]]
            a["entry_date"] = h["entry_date"]
            a["result"] = window_return(close, a["ticker"], h["entry_date"])
            a["result_spy"] = window_return(close, "SPY", h["entry_date"])
        acts_today.append(a)
    live_reb = pd.concat([live_reb, reb_new], ignore_index=True)
    live_reb["date"] = pd.to_datetime(live_reb["date"], format="mixed")
    live_reb.to_csv(os.path.join(OUT, "live_rebalances.csv"), index=False)
    log("live decision", True, f"{(reb_new['side'] == 'long').sum()} longs, {(reb_new['side'] == 'short').sum()} shorts, "
                               f"{len(acts_today)} trades")

    # 7. credit sleeve
    credit_nav, credit_hold = pd.DataFrame(), pd.DataFrame()
    if not args.no_credit and cfg["sleeves"].get("credit", 0) > 0:
        try:
            from fund import credit
            credit_nav, credit_hold, cacts, cst = credit.step(asof, cfg, events_all, sig_live, sec)
            STATUS.extend(cst)
            acts_today += cacts
        except Exception as e:   # noqa: BLE001
            log("credit sleeve", False, e)
            traceback.print_exc()
            p = os.path.join(OUT, "credit", "holdings.csv")
            credit_hold = pd.read_csv(p) if os.path.exists(p) else pd.DataFrame()
            p = os.path.join(OUT, "credit", "nav.csv")
            credit_nav = pd.read_csv(p) if os.path.exists(p) else pd.DataFrame()

    # 8. save the trade journal
    rows = []
    for a in acts_today:
        r = {k: v for k, v in a.items() if k != "parts"}
        r["parts_json"] = json.dumps([{k: (str(v) if k == "date" else v) for k, v in p.items()} for p in a.get("parts", [])])
        r["date"] = str(a["date"])[:10]
        rows.append(r)
    trades = pd.concat([trades, pd.DataFrame(rows)], ignore_index=True) if rows else trades
    trades.to_csv(os.path.join(OUT, "trades.csv"), index=False)
    journal = []
    for r in trades.to_dict("records"):
        r["parts"] = json.loads(r.get("parts_json") or "[]") if isinstance(r.get("parts_json"), str) else []
        for k in ("weight", "prev_weight", "score", "result", "result_spy"):
            if k in r and isinstance(r[k], float) and pd.isna(r[k]):
                r[k] = None
        journal.append(r)

    # 9. live track record
    live_perf, live_png = live_record(cfg, live_reb, close, credit_nav, asof)
    live_att = pd.DataFrame()
    try:
        _, per_live = engine.simulate(live_reb, close, cfg, bench=iwm)
        live_att = engine.attribution(per_live)
    except Exception as e:   # noqa: BLE001
        log("live attribution", False, e)
    bt_png = None
    if len(nav_bt) > 10:
        bt_png = report.chart({"Simulated stock sleeve": nav_bt, "S&P 500 (SPY)": spy.reindex(nav_bt.index),
                               "Small caps (IWM)": iwm.reindex(nav_bt.index)},
                              os.path.join(OUT, "backtest.png"), "Backtest: same rules, fixed weights, after costs")
    log("total run time", True, f"{(time.time() - t0) / 60:.1f} minutes")
    report.write_all(dict(cfg=cfg, run_date=run, status=STATUS, actions_today=acts_today, journal=journal,
                          live_reb=live_reb, close=close, credit_hold=credit_hold, study=study, sigtab_live=sig_live,
                          bt_perf=bt_perf, bt_spy=bt_spy, bt_iwm=bt_iwm, bt_att=bt_att, bt_extra=extra, bt_png=bt_png, live_perf=live_perf,
                          live_png=live_png, live_att=live_att))
    pd.DataFrame(STATUS, columns=["step", "status", "note"]).assign(run_date=run).to_csv(
        os.path.join(OUT, "run_log.csv"), mode="a", index=False,
        header=not os.path.exists(os.path.join(OUT, "run_log.csv")))
    print(f"Done. Report: data/fund/LATEST.md")


def report_minimal(cfg, run):
    """When prices are unavailable: still write LATEST.md so the digest shows what happened."""
    lines = [f"# Paper hedge fund: {run}", "", "## Scoreboard", "",
             "No trades this run: Yahoo Finance didn't return S&P 500 prices. Nothing changed in the book.", "",
             "## Run health", "", "| Step | Status | Note |", "|---|---|---|"]
    lines += [f"| {a} | {b} | {report.cell(c, 160)} |" for a, b, c in STATUS]
    with open(os.path.join(OUT, "LATEST.md"), "w") as f:
        f.write("\n".join(lines) + "\n")


def live_record(cfg, live_reb, close, credit_nav, asof):
    """The real (paper) track record: one row per week since inception."""
    out = {"inception": str(live_reb["date"].min().date()) if len(live_reb) else asof.date().isoformat()}
    if live_reb.empty:
        return out, None
    inc = live_reb["date"].min()
    eq_nav, _ = engine.simulate(live_reb, close, cfg)
    last_close = close["SPY"].dropna().index.max()
    # one point per weekly decision that has a closing price yet, plus the latest close
    pts = sorted({d for d in live_reb["date"] if d <= last_close} | ({last_close} if last_close > inc else set()) | {inc})
    cn = credit_nav.copy()
    if len(cn):
        cn["date"] = pd.to_datetime(cn["date"], format="mixed")
        cn = cn.set_index("date")["nav"]
    se, sc = cfg["sleeves"]["equity"], cfg["sleeves"].get("credit", 0)
    spy, hyg = close["SPY"].dropna(), close["HYG"].dropna() if "HYG" in close else None

    def at(s, d, base=1.0):
        if s is None or len(s) == 0:
            return base
        x = s[s.index <= d]
        return float(x.iloc[-1]) if len(x) else base

    rows = []
    for d in pts:
        e = at(eq_nav, d) / (eq_nav.iloc[0] if len(eq_nav) else 1)
        c = at(cn, d) / (cn.iloc[0] if len(cn) else 1) if len(cn) else 1.0
        rows.append(dict(date=d.date(), fund=se * e + sc * c, equity=e, credit=c,
                         spy=at(spy, d) / at(spy, inc, float("nan")) if len(spy[spy.index >= inc]) else 1.0,
                         hyg=(at(hyg, d) / at(hyg, inc, float("nan"))) if hyg is not None else float("nan")))
    nav = pd.DataFrame(rows)
    nav["spy"] = nav["spy"].fillna(1.0)
    nav["hyg"] = nav["hyg"].fillna(1.0)
    nav["blend"] = 0.8 * nav["spy"] + 0.2 * nav["hyg"]
    nav["fund_value"] = nav["fund"] * cfg["inception_nav"]
    nav.to_csv(os.path.join(OUT, "nav.csv"), index=False)
    last = live_reb[live_reb["date"] == live_reb["date"].max()]
    out.update(points=len(nav), weeks=int((pd.Timestamp(nav["date"].iloc[-1]) - inc).days // 7),
               fund_value=float(nav["fund_value"].iloc[-1]),
               long_gross=float(last.loc[last["weight"] > 0, "weight"].sum()),
               short_gross=float(-last.loc[last["weight"] < 0, "weight"].sum()),
               bonds=int(credit_nav["bonds"].iloc[-1]) if len(credit_nav) else 0)
    for k, col in (("fund", "fund"), ("eq", "equity"), ("cr", "credit"), ("spy", "spy"), ("hyg", "hyg"), ("blend", "blend")):
        out[f"{k}_total"] = float(nav[col].iloc[-1] - 1)
        out[f"{k}_wk"] = float(nav[col].iloc[-1] / nav[col].iloc[-2] - 1) if len(nav) >= 2 else None
    png = None
    if len(nav) >= 2:
        idx = pd.to_datetime(nav["date"], format="mixed")
        png = report.chart({"Fund": pd.Series(nav["fund"].values, idx), "S&P 500 (SPY)": pd.Series(nav["spy"].values, idx),
                            "80/20 SPY/HYG": pd.Series(nav["blend"].values, idx)},
                           os.path.join(OUT, "performance.png"), "Live paper track record")
    return out, png


if __name__ == "__main__":
    main()
