"""
Offline check for the macro dashboard (macro.py): makes up fake FRED and Yahoo data, runs the
whole pipeline (changes, percentiles, cross-checks, fed futures, report) and checks the report
looks right. No internet needed. Run from the repo folder:  python examples/test_macro.py
"""
import datetime as dt
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
import pandas as pd
import macro as M

rng = np.random.default_rng(0)
cfg = M.load_cfg()
end = pd.Timestamp(M.RUN)


def fake(code, freq):
    idx = pd.date_range(end - pd.Timedelta(days=365 * 6), end, freq=freq)
    base = {"DGS10": 4.2, "DGS2": 3.9, "BAMLH0A0HYM2": 3.0, "UNRATE": 4.2, "CPIAUCSL": 300, "PAYEMS": 158000,
            "ICSA": 230000, "T10Y3M": 0.4, "DFF": 3.6, "DFII10": 1.9}.get(code, 50)
    walk = np.cumsum(rng.normal(0, 0.01, len(idx))) * base * 0.05
    if code in ("CPIAUCSL", "PAYEMS"):
        walk = np.linspace(0, base * 0.2, len(idx))
    return pd.Series(base + walk, index=idx)


def fake_fred(code, start):
    freq = "MS" if code in ("CPIAUCSL", "CPILFESL", "PCEPILFE", "UNRATE", "PAYEMS", "RSAFS", "UMCSENT") else \
           "QS" if code in ("DRTSCILM", "DRCCLACBS") else "W-THU" if code in ("ICSA", "MORTGAGE30US") else "B"
    return fake(code, freq)


def fake_yf(codes, period="6y"):
    idx = pd.date_range(end - pd.Timedelta(days=365 * 6), end, freq="B")
    df = pd.DataFrame({c: 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.01, len(idx)))) for c in codes}, index=idx)
    for c in codes:
        if c.startswith("ZQ"):
            df[c] = 100 - 3.6 + np.linspace(0, 0.002, len(idx)) * (1 + list(codes).index(c) % 8)
    return df


M.fetch_fred = fake_fred
M.fetch_yf = fake_yf
M.bankruptcy_counts = lambda weeks=13: pd.DataFrame({"week_ending": [M.RUN - dt.timedelta(days=7 * i) for i in range(13)][::-1],
                                                     "companies": [2] * 9 + [4, 5, 4, 6], "names": ["Acme Corp"] * 13})
M.fomc_dates = lambda: [{"date": M.RUN + dt.timedelta(days=2), "event": "FOMC rate decision + new dot plot (SEP)", "source": "Federal Reserve"}]
M.ics_events = lambda url, source, keep: [{"date": M.RUN + dt.timedelta(days=5), "event": "Consumer Price Index (8:30 AM ET)", "source": source}]

import yfinance  # noqa: E402
yfinance.Ticker = lambda t: type("T", (), {"info": {"trailingPE": 25.0}})()

d, sectors, fed, spy_pe, bk, cal, failures = M.collect(cfg)
assert len(d) == len(cfg["series"]), (len(d), failures)
assert not failures, failures
assert len(fed) == cfg["fed_futures_months"] and abs(fed["vs_now_bp"]).max() < 200, fed
assert len(sectors) == len(cfg["sectors"])
assert d["cpi"]["compare"] == "prior release" and d["t10y"]["compare"] == "1w"
assert d["payrolls"]["freq"] == "monthly" and d["sloos"]["freq"] == "quarterly"
checks = M.cross_checks(d, sectors, bk, spy_pe)
assert any("Sahm" in c for c in checks) and any("equity risk premium" in c for c in checks), checks
report = M.build_report(d, sectors, fed, bk, cal, checks, failures)
first = report.splitlines()[0]
assert first.startswith("# ") and M.RUN.isoformat() in first, first
for must in ["## What moved this week", "## 30-second market rundown", "## Rates", "## Credit", "## Economy",
             "fed funds futures", "## Sector scoreboard", "## Bankruptcy filings", "FOMC rate decision", "| 10-year Treasury |"]:
    assert must in report, must
assert "nan" not in report.lower().replace("financ", ""), "a nan slipped into the report"

# Saving + "NEW release" detection on a second run.
with tempfile.TemporaryDirectory() as tmp:
    M.OUT = tmp
    M.save(d, report, sectors, fed, bk)
    h = pd.read_csv(os.path.join(tmp, "history.csv"))
    h["run_date"] = (M.RUN - dt.timedelta(days=7)).isoformat()
    h.loc[h["id"] == "cpi", "obs_date"] = "2000-01-01"
    h.to_csv(os.path.join(tmp, "history.csv"), index=False)
    M.mark_new_releases(d, os.path.join(tmp, "history.csv"))
    assert d["cpi"].get("new") is True and not d["unrate"].get("new")
    assert open(os.path.join(tmp, "LATEST.md")).readline().startswith("# Macro")

print(report)
print("ALL MACRO TESTS PASSED")
