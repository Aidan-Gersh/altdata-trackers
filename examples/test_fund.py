"""
Offline check for the paper hedge fund (fund.py + fund/). No internet needed.
  1. Engine math on made-up prices where we KNOW which signals work: the event study and the
     simulated fund must find it, sizes must respect the caps, stop-losses must fire.
  2. The whole weekly run (fund.main) against the real tracker files in data/, with Yahoo,
     the SEC, OpenInsider and FINRA replaced by fakes, writing into a temp folder.
Run from the repo folder:  python examples/test_fund.py
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
import pandas as pd
import yaml

from fund import engine

rng = np.random.default_rng(7)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
cfg = yaml.safe_load(open(os.path.join(ROOT, "fund.yaml")))

# ---------------------------------------------------------------------------
# 1. engine on synthetic data
# ---------------------------------------------------------------------------
idx = pd.bdate_range("2023-01-02", "2026-12-11")
tick = [f"T{i:02d}" for i in range(60)]
rets = pd.DataFrame(rng.normal(0.0003, 0.015, (len(idx), len(tick))), index=idx, columns=tick)
spy_r = pd.Series(rng.normal(0.0003, 0.01, len(idx)), index=idx)
events = []
for k in range(400):
    t = tick[rng.integers(0, 60)]
    d = idx[rng.integers(30, len(idx) - 130)]
    sig = ["insider_cluster", "distress", "stake_13d"][k % 3]
    events.append(dict(date=d, ticker=t, signal=sig, strength=0.9, company=t, detail=f"fake {sig}", link="http://x", source="t"))
    p = idx.get_loc(d) + 2
    if sig == "insider_cluster":       # works: +6% over the next ~40 days
        rets.iloc[p:p + 40, rets.columns.get_loc(t)] += 0.0015
    elif sig == "distress":            # works for a short: -6%
        rets.iloc[p:p + 40, rets.columns.get_loc(t)] -= 0.0015
    # stake_13d: pure noise
ev = pd.DataFrame(events)
close = 50 * (1 + rets).cumprod()
close["SPY"] = 400 * (1 + spy_r).cumprod()
dv = close * 1e6        # everyone is liquid
sig = engine.signal_table(cfg)

fr = engine.forward_returns(ev, close, close["SPY"], [5, 21, 63])
st = engine.event_study(fr, sig, [5, 21, 63]).set_index("signal")
print(st[["events", "edge_21", "edge_63", "t_63", "hit_63"]].round(3))
assert st.loc["insider_cluster", "edge_63"] > 0.02 and st.loc["insider_cluster", "t_63"] > 2, "insider signal should work"
assert st.loc["distress", "edge_63"] > 0.02 and st.loc["distress", "t_63"] > 2, "distress short should work (signed +)"
assert abs(st.loc["stake_13d", "t_63"]) < 3, "noise signal should show no strong edge"
tilts = engine.tilts_from_study(st.reset_index(), cfg)
print("tilts", tilts)
assert tilts["insider_cluster"] > 1 and tilts["distress"] > 1

# sizing caps
w = engine.cap_weights(pd.Series({"A": 5, "B": 1, "C": 1, "D": 1}), 1.0, 0.08)
assert abs(w.max() - 0.08) < 1e-9 and w.sum() <= 1.0 + 1e-9
w = engine.cap_weights(pd.Series({f"X{i}": 1 + i for i in range(20)}), 1.0, 0.08)
assert abs(w.sum() - 1.0) < 1e-6 and w.max() <= 0.08 + 1e-9, w

# weekly decisions + NAV
dates = [d for d in pd.date_range("2023-02-06", "2026-12-07", freq="W-MON")]
reb, acts, hold, cd = engine.run_decisions(ev, dates, close, dv, lambda d: {}, cfg, sig)
assert len(reb) and set(reb["side"]) >= {"long", "short"}
g = reb[reb["ticker"] != "CASH"].groupby(["date", "side"])["weight"].sum()
assert g.xs("long", level=1).max() <= cfg["equity"]["long_gross"] + 1e-6
assert (-g.xs("short", level=1)).max() <= cfg["equity"]["short_gross"] + 1e-6
nav, per = engine.simulate(reb, close, cfg)
ps = engine.perf_stats(nav, close["SPY"])
att = engine.attribution(per)
print({k: round(v, 3) if isinstance(v, float) else v for k, v in ps.items()})
print(att)
assert ps["total"] > 0.05, "a fund built on two working signals should make money"
assert att.set_index("signal").loc["insider_cluster", "contrib_pct"] > 0
assert set(acts["action"]) >= {"BUY", "SHORT", "SELL", "COVER"}

# stop-loss: a held long that crashed must be sold with a stop-loss reason
crash = close.copy()
crash.loc[crash.index >= "2026-06-01", "T00"] *= 0.5
held = {"T00": dict(side="long", entry_date=pd.Timestamp("2026-05-04"), entry_px=float(close.loc["2026-05-04", "T00"]), weight=0.05)}
e2 = pd.DataFrame([dict(date=pd.Timestamp("2026-05-01"), ticker="T00", signal="insider_cluster", strength=1, company="",
                        detail="x", link="", source="t")])
tg, ac, cd2 = engine.decide(pd.Timestamp("2026-06-08"), engine.score_book(e2, pd.Timestamp("2026-06-08"), sig), crash, dv, held, {}, {}, cfg)
assert any(a["action"] == "SELL" and a["reason"].startswith("stop-loss") for a in ac), ac
assert "T00" in cd2
print("engine checks passed")

# ---------------------------------------------------------------------------
# 2. the whole weekly run, offline
# ---------------------------------------------------------------------------
import importlib.util                 # noqa: E402
spec = importlib.util.spec_from_file_location("fund_runner", os.path.join(ROOT, "fund.py"))
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)
from fund import history, prices, report, credit   # noqa: E402

tmp = tempfile.mkdtemp()
R.OUT = report.OUT = os.path.join(tmp, "fund")
history.OUT = os.path.join(tmp, "fund", "backtest")
credit.OUT = os.path.join(tmp, "fund", "credit")
report.ROOT = tmp
os.makedirs(history.OUT, exist_ok=True)

# fake history: the synthetic events above, renamed onto real tickers from the live trackers
from fund import live   # noqa: E402
ev_live, _, _ = live.collect(pd.Timestamp("2026-12-15"), cfg)
real = sorted(set(ev_live["ticker"]))[:60]
ren = dict(zip(tick, real))
hist = ev.assign(ticker=ev["ticker"].map(ren), source="history")
hist.to_csv(os.path.join(history.OUT, "raw_insider_cluster.csv"), index=False)
history.build = lambda *a, **k: ([("history: fake", "PASS", "offline test")], False)
R.sec_ticker_list = lambda: pd.DataFrame({"cik": [1], "ticker": ["HTZ"], "title": ["Hertz Global Holdings, Inc"]})


def fake_download(tickers, start, **k):
    allt = sorted(set(tickers) | {"SPY", "HYG"})
    c = pd.DataFrame(index=close.index)
    for i, t in enumerate(allt):
        src = close.columns[i % 60]
        c[t] = close[src].values * (1 + 0.01 * i)
    c["SPY"] = close["SPY"].values
    for t in list(ren.values()):
        c[t] = close[[k for k, v in ren.items() if v == t][0]].values
    ext = pd.bdate_range(c.index[-1] + pd.Timedelta(days=1), "2026-12-14")
    c = pd.concat([c, pd.DataFrame(np.nan, index=ext, columns=c.columns)]).ffill()
    return c, c * 1e6


prices.download = fake_download
R.prices = prices
sys.argv = ["fund.py", "--no-credit"]
R.TODAY = pd.Timestamp("2026-12-15").date()
R.main()
latest = open(os.path.join(tmp, "fund", "LATEST.md")).read()
print(latest[latest.find("The whole strategy"):][:2500])
assert latest.startswith("# Paper hedge fund: 2026-12-15")
for must in ("## Scoreboard", "## This week's trades", "## What the fund holds now", "Which signals actually work",
             "Insider buying cluster", "Why this signal matters", "Exit plan"):
    assert must in latest, must
assert os.path.exists(os.path.join(tmp, "fund", "TRADES.md"))
assert os.path.exists(os.path.join(tmp, "docs", "index.html"))
reb1 = pd.read_csv(os.path.join(tmp, "fund", "live_rebalances.csv"))
assert len(reb1)

# a week later: the fund marks its positions and trades again
R.TODAY = pd.Timestamp("2026-12-22").date()
_dl = fake_download


def later(tickers, start, **k):
    c, d = _dl(tickers, start)
    ext = pd.bdate_range(c.index[-1] + pd.Timedelta(days=1), "2026-12-21")
    c = pd.concat([c, pd.DataFrame(np.nan, index=ext, columns=c.columns)]).ffill() * 1.0
    c.iloc[-5:] = c.iloc[-5:] * np.linspace(1.0, 1.03, 5)[:, None]
    return c, c * 1e6


prices.download = later
R.STATUS.clear()
R.main()
latest = open(os.path.join(tmp, "fund", "LATEST.md")).read()
nav = pd.read_csv(os.path.join(tmp, "fund", "nav.csv"))
print(nav)
assert len(nav) >= 2 and "Since inception" in latest, latest[:1500]

# analyst mood: ranked without hindsight, sour calls -> short signal with a readable reason
from fund import live as L   # noqa: E402
mt = L.mood_table(cfg.get("analyst_mood"))
assert mt["report_date"].is_monotonic_increasing and mt["mood_pct"].between(0, 100).all()
# a call's percentile must not change if LATER calls are added (no peeking at the future)
cut = mt["report_date"].iloc[len(mt) // 2]
early = mt[mt["report_date"] < cut]
import numpy as np   # noqa: E402,F811
tone_e = early["analyst_tone"].to_numpy()
i = len(early) - 1
ref = np.sort(mt.loc[mt["report_date"] < early["report_date"].iloc[i], "analyst_tone"].to_numpy())
lo, hi = np.searchsorted(ref, tone_e[i]), np.searchsorted(ref, tone_e[i], side="right")
assert abs(100 * (lo + 0.5 * (hi - lo)) / len(ref) - early["mood_pct"].iloc[i]) < 0.1
me = L.mood_events(mt, cfg.get("analyst_mood"))
assert set(me["signal"]) == {"analyst_sour", "analyst_warm"}
s_ = me[me["signal"] == "analyst_sour"]
assert 0.15 < len(s_) / len(mt) < 0.25, len(s_) / len(mt)
assert s_["detail"].str.contains("sourer than").all() and s_["strength"].between(0.5, 1).all()
hev = history.load_events()
assert (hev["signal"] == "analyst_sour").sum() > 1000, "analyst mood history should load from data/calls"
print("analyst mood checks passed:", len(mt), "calls,", len(s_), "sour")

print("\nALL FUND CHECKS PASSED")
