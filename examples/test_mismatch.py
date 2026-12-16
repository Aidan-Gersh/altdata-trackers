"""Offline test for mismatch.py (fake SEC numbers, no network). Run: python examples/test_mismatch.py

Three made-up companies:
  cik 1 "PLANTCO"  builds plants (PP&E +60%) while contract assets fall (Samsung Bio pattern),
                   and its deferred revenue shrinks while sales grow.
  cik 2 "DEBTCO"   pays a much higher rate on its debt and borrows while operating income falls.
  cik 3 "FINECO"   everything moves together: must NOT be flagged.
"""
import datetime as dt
import re
import sys
import tempfile
from pathlib import Path

import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import mismatch  # noqa: E402
import redflags  # noqa: E402

TODAY = dt.date(2026, 12, 15)
mismatch.TODAY = redflags.TODAY = TODAY

# (a year ago, now) per company and XBRL concept
NUM = {
    1: {"Revenues": (400e6, 480e6), "PropertyPlantAndEquipmentNet": (2.0e9, 3.2e9),
        "ContractWithCustomerAssetNetCurrent": (300e6, 270e6), "DeferredRevenueCurrent": (200e6, 150e6),
        "AccountsPayableCurrent": (100e6, 105e6), "CostOfRevenue": (200e6, 230e6)},
    2: {"Revenues": (500e6, 505e6), "LongTermDebt": (2.0e9, 2.6e9), "InterestExpense": (25e6, 60e6),
        "OperatingIncomeLoss": (80e6, 40e6)},
    3: {"Revenues": (500e6, 550e6), "PropertyPlantAndEquipmentNet": (1.0e9, 1.1e9),
        "ContractWithCustomerAssetNetCurrent": (100e6, 110e6), "DeferredRevenueCurrent": (100e6, 110e6),
        "LongTermDebt": (1.0e9, 1.05e9), "InterestExpense": (12e6, 13e6), "OperatingIncomeLoss": (90e6, 99e6)},
}


def fake_frame(taxonomy, concept, unit, code):
    y = int(re.match(r"CY(\d{4})", code).group(1))
    quarterly = bool(re.search(r"Q[123]", code))      # latest quarters: Q3/Q2 2026 vs 2025
    now = y == (2026 if quarterly else 2025)          # annual: FY2025 vs FY2024
    vals = {cik: v[concept][1 if now else 0] for cik, v in NUM.items() if concept in v}
    return pd.Series(vals, dtype=float)


mismatch.FRAME = fake_frame
cfg = yaml.safe_load(open(Path(mismatch.ROOT) / "mismatch.yaml"))
cfg["settings"]["min_public_float"] = 0
flags, tables = mismatch.scan(cfg)
got = set(zip(flags["cik"], flags["pair"]))
assert (1, "ppe_vs_contract_assets") in got, got
assert (1, "deferred_revenue_shrinking") in got, got
assert (2, "interest_rate_jump") in got, got
assert (2, "debt_vs_operating_income") in got, got
assert not any(c == 3 for c, _ in got), f"FINECO should be clean: {got}"

companies = pd.DataFrame({"ticker": ["PLNT", "DEBT", "FINE"], "name": ["PLANTCO INC", "DEBTCO", "FINECO"],
                          "exchange": "NYSE"}, index=[1, 2, 3])
floats = pd.Series({1: 1e9, 2: 1e9, 3: 1e9})
with tempfile.TemporaryDirectory() as tmp:
    mismatch.OUT = tmp
    f, rank = mismatch.build(cfg, flags, companies, floats)
    assert list(rank["ticker"])[:2] and set(rank["ticker"]) == {"PLNT", "DEBT"}
    assert f["new"].all()
    md = mismatch.report(cfg, f, rank, tables, companies, {"FINE", "207940.KS"})
    assert md.startswith(f"# Line-item mismatches: {TODAY}")
    assert "| PLANTCO INC" in md.title() or "Plantco Inc" in md
    assert "Plants growing, contracted work not" in md and "Rate paid on debt jumped" in md
    assert "**FINE**" in md and "207940.KS**: not an SEC filer" in md
    # second run the same day: not NEW again only if seen on an EARLIER day, so still NEW
    f2, _ = mismatch.build(cfg, flags, companies, floats)
    assert len(pd.read_csv(Path(tmp) / "history.csv")) == len(f2)   # same-day rerun replaces, no duplicates
    print(md[:1500])

# why.yaml has a box for this tracker and it matches this report
import why  # noqa: E402
box = why.explain("mismatch", md, why.load_rules(), stats={})
assert "Plants growing" in box and "Rate paid on debt" in box, box
print(f"\nOK: {len(flags)} mismatches on fake data, clean company not flagged, report + why box work.")
