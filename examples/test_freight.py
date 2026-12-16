"""
Offline check for the freight + trucking tracker (freight_watch.py): makes up fake FMCSA, FRED
and price data, runs every report section and checks the numbers come out right. No internet.
Run from the repo folder:  python examples/test_freight.py
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
import pandas as pd
import freight_watch as F

cfg = F.load()
end = F.today()
days = pd.date_range(end - pd.Timedelta(days=3 * 365), end, freq="D")
t = np.arange(len(days))
# Fake world: grants falling 20% a year, revocations rising, inspections flat, ELP OOS exploding
s = {
    "grants_carrier": pd.Series(400 * (0.8 ** (t / 365)), index=days),
    "revoke_carrier": pd.Series(500 * (1.1 ** (t / 365)), index=days),
    "revoke_final": pd.Series(300.0, index=days),
    "ins_cancel": pd.Series(np.where(days < end - pd.Timedelta(days=200), 100.0, 0.0), index=days),
    "grants_broker": pd.Series(30.0, index=days),
    "revoke_broker": pd.Series(20.0, index=days),
    "new_dot": pd.Series(500.0, index=days),
    "oos_all": pd.Series(60.0, index=days),
    "oos_new_entrant": pd.Series(50.0, index=days),
    "oos_unfit": pd.Series(3.0, index=days),
    "oos_fines": pd.Series(5.0, index=days),
    "insp": pd.Series(10000.0, index=days),
    "insp_voos": pd.Series(1500.0, index=days),
    "crash": pd.Series(400.0, index=days),
    "elp_all": pd.Series(np.where(t > len(t) - 300, 200.0, 5.0), index=days),
    "elp_oos": pd.Series(np.where(t > len(t) - 300, 150.0, 2.0), index=days),
}
cap, m, W = F.capacity_section(s, cfg["lag_days"])
txt = "\n".join(cap)
# until mid-2027 the FMCSA-switch series compare 13 weeks with the 13 weeks before
assert m["grants_carrier"][1] < -1, m["grants_carrier"]
assert m["revoke_carrier"][1] > 0.5, m["revoke_carrier"]
assert "year-over-year not comparable" in txt
assert "Net change in for-hire carriers, last 6 weeks: -" in txt, txt
# a one-off batch week must be smoothed, not counted as an exodus
spike = dict(s); rf = s["revoke_final"].copy(); rf[end - pd.Timedelta(days=30)] = 50000; spike["revoke_final"] = rf
F.NOTES.clear(); _, m2, _ = F.capacity_section(spike, cfg["lag_days"])
assert F.NOTES and abs(m2["revoke_final"][1]) < 20, (F.NOTES, m2["revoke_final"])
assert m["elp_oos"][1] > 1000
assert "Week by week" in txt
# a source that stopped 200 days ago must not show up as a -100% collapse
assert m.get("ins_cancel", (0, 0))[0] > -50, m.get("ins_cancel")

# Carriers: KNX inspections halve, WERN steady with worse maintenance
rows = []
for d in days[-730:]:
    k = 40 if d < end - pd.Timedelta(days=200) else 20
    rows.append({"dot_number": "54283", "insp_date": d.strftime("%Y%m%d"), "count": k, "voos": 2})
    rows.append({"dot_number": "53467", "insp_date": d.strftime("%Y%m%d"), "count": 30,
                 "voos": 2 if d < end - pd.Timedelta(days=200) else 4})
insp = pd.DataFrame(rows)
fleet = pd.DataFrame([{"dot_number": "54283", "legal_name": "SWIFT", "power_units": "9000", "total_drivers": "9000"},
                      {"dot_number": "53467", "legal_name": "WERNER", "power_units": "9863", "total_drivers": "9107"}])
with tempfile.TemporaryDirectory() as tmp:
    F.OUT = tmp
    pd.DataFrame([{"run_date": "2026-12-01", "dot_number": "54283", "power_units": "12940"}]).to_csv(f"{tmp}/carriers.csv", index=False)
    car, rows_out = F.carriers_section(cfg, insp, fleet, W, cfg["lag_days"])
ctext = "\n".join(car)
assert "Carrier activity: KNX trucks inspected -" in ctext, ctext
assert "Maintenance warning: WERN" in ctext, ctext
assert "Fleet filing change: SWIFT" in ctext, ctext

# FRED + stocks + cycle
idx = pd.date_range(end - pd.Timedelta(days=4 * 365), end, freq="MS")
Fd = {"FRGSHPUSM649NCIS": pd.Series(np.linspace(1.2, 1.0, len(idx)), index=idx),
      "FRGEXPUSM649NCIS": pd.Series(np.linspace(3.0, 3.3, len(idx)), index=idx),
      "PCU484121484121": pd.Series(np.linspace(150, 160, len(idx)), index=idx)}
fre, fm = F.fred_section(cfg, Fd)
assert fm["cass_rate"] > 0 and "Cass implied freight rates" in "\n".join(fre)
bd = pd.bdate_range(end - pd.Timedelta(days=400), end)
px = pd.DataFrame({tk: np.linspace(100, 130, len(bd)) for tk in ["SPY", "KNX", "WERN"]}, index=bd)
px["SPY"] = 100.0
stk, sm = F.stocks_section(cfg, px)
assert sm["Truckload"] > 5
cyc = "\n".join(F.cycle(m, fm, sm))
assert "Cycle score:" in cyc and ("TIGHTENING" in cyc or "TURNING" in cyc), cyc
print(cyc)
print(ctext[:1500])
print("ALL FREIGHT TESTS PASSED")
