"""Offline check for device_clearances.py. Run: python examples/test_device_clearances.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd
import yaml
import device_clearances as dc

cfg = yaml.safe_load((Path(__file__).resolve().parents[1] / "device_clearances.yaml").read_text())
g = cfg["groups"]["PODD"]


def raw(k, who, dev, rec, dec, code):
    return {"k_number": k, "applicant": who, "device_name": dev, "date_received": rec, "decision_date": dec, "product_code": code}


algo = raw("K261461", "Insulet Corporation", "Omnipod 6 algorithm", "2026-05-04", "2026-06-29", "QJI")
row = dc.tidy(algo, "PODD", g["makers"])
assert row["days"] == "56" and row["ticker"] == "PODD"
one = dc.merge(pd.DataFrame(columns=dc.COLS), [row], "2026-12-28", first=True)
wait = {w["label"]: w for w in g["waiting_for"]}
assert len(dc.match(one, wait["Omnipod 6 algorithm"])) == 1
assert len(dc.match(one, wait["Omnipod 6 pump (second filing)"])) == 0      # the algorithm must not count as the pump

pump = dc.tidy(raw("K269999", "Insulet Corporation", "Omnipod 6 ACE Pump (Pod)", "2026-10-01", "2027-01-15", "QFG"), "PODD", g["makers"])
new = dc.tidy(raw("K268888", "Newcomer | Inc", "Patch Pump", "2026-10-01", "2027-01-10", "QFG"), "PODD", g["makers"])
two = dc.merge(one, [row, pump, new], "2027-01-18")
assert dict(zip(two.k_number, two.first_seen))["K261461"] == "history"       # the first run is never "new"
assert len(dc.match(two, wait["Omnipod 6 pump (second filing)"])) == 1
md = dc.report(cfg, two, [("x", True, ""), ("y", False, "openFDA answered 500")], "2027-01-18", False)
assert "NEW clearance:** Insulet (PODD): Omnipod 6 ACE Pump" in md and "Newcomer / Inc" in md and "FAILED y" in md
assert "NEW" not in dc.report(cfg, one, [("x", True, "")], "2026-12-28", False)   # same-day rerun
assert "Omnipod 6 algorithm, cleared" not in md                              # old news is not flagged as new
prof = dc.tidy(raw("K1", "MiniMed", "Outfit profile", "2026-01-01", "2026-02-01", "LZG"), "PODD", g["makers"])
assert len(dc.match(pd.DataFrame([prof]), wait["MiniMed Fit tubeless pump"])) == 0   # "fit" is a whole word
print("device clearances: all checks passed")
