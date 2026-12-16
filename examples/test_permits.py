"""Offline test for permits_watch.py (no network). Run: python examples/test_permits.py"""
import datetime as dt
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import permits_watch as pw  # noqa: E402

# name matching ignores spaces/punctuation but respects word edges
assert pw.matches(["Boot Barn"], "BOOTBARN - Katy TX") == "Boot Barn"
assert pw.matches(["CAVA"], "Cavalry Court") is None
assert pw.matches(["Dutch Bros"], "Dutch Bros Coffee - Duncanville (TX1914)")
# opening / remodel / closure labels
assert pw.kind_of("Interior finish-out for new tenant") == "opening/new build"
assert pw.kind_of("demolish interior, remove signage, vacant starbucks") == "closure/demolition"
assert pw.kind_of("store remodel", "") == "remodel"
assert pw.kind_of("whatever", "New construction") == "opening/new build"

T = pw.common.today()
d = lambda n: (T - dt.timedelta(days=n)).isoformat()  # noqa: E731
rows = []
for i in range(12):   # 12 Dutch Bros projects this quarter, 4 a year ago
    rows.append(dict(source="tabs", where="Texas (TABS)", ticker="BROS", theme="", matched="name: Dutch Bros", number=f"T{i}",
                     name=f"Dutch Bros TX{i}", date=d(5 + i), start=(T + dt.timedelta(days=60)).isoformat(),
                     cost="650000", work="New construction", kind="opening/new build", city="Austin", url="u"))
for i in range(4):
    rows.append(dict(source="tabs", where="Texas (TABS)", ticker="BROS", theme="", matched="name: Dutch Bros", number=f"Y{i}",
                     name=f"Dutch Bros TX9{i}", date=d(370 + i), cost="600000", work="New construction", kind="opening/new build", city="Waco", url="u"))
rows.append(dict(source="tabs", where="Texas (TABS)", ticker="", theme="data_center", matched="name: data center", number="DC1",
                 name="Big Data Center", date=d(3), cost="250000000", work="New construction", kind="opening/new build", city="Temple", url="u"))
for i in range(3):
    rows.append(dict(source="city", where="Chicago", ticker="SBUX", theme="", matched="name: Starbucks", number=f"C{i}",
                     name="demolish interior of vacant starbucks", date=d(10 + i), work="WRECKING", kind="closure/demolition", url="u"))
df = pd.DataFrame(rows)
for c in pw.COLS:
    if c not in df.columns:
        df[c] = ""
df = df[pw.COLS].astype(str)
df["first_seen"] = T.isoformat()
cfg = pw.load()
md = pw.report(cfg, df, pd.DataFrame(), pd.DataFrame(), [{"step": "x", "ok": True, "note": "ok"}], first_run=False)
assert md.startswith(f"# Permit and construction radar: {T}")
assert "- Pipeline up: BROS registered 12 Texas projects in the last 13 weeks vs 4 a year earlier (+200%)" in md, md
assert "- Big project: Data centers $250.0M" in md
assert "- Closures or demolitions: SBUX has 3 permits" in md
assert "★" in md
# the why-it-matters box finds these signals
import why  # noqa: E402
box = why.explain("permits", md, why.load_rules(), stats={})
for title in ("Texas opening pipeline accelerating", "Big new project", "closures"):
    assert title.lower() in box.lower(), (title, box)
print("OK: matching, labels, report and why box work.")

# ---- the whole main() path, twice (first run, then a second week), with the internet faked
import os, tempfile  # noqa: E401,E402
fake = [dict(r, kind=r["kind"]) for r in rows]
pw.pull_tabs = lambda cfg, since, log: ([r for r in fake if r["source"] == "tabs"], None)
pw.pull_cities = lambda cfg, since, log: [r for r in fake if r["source"] == "city"]
pw.pull_echo = lambda cfg, log: [dict(ticker="TSLA", registry_id="1", name="TESLA GIGA TEXAS", street="1 Tesla Rd",
                                      city="Austin", state="TX", naics="336111", air="", water="", waste="", status="ok",
                                      penalties="$0", inspections="1")]
here = os.getcwd()
with tempfile.TemporaryDirectory() as tmp:
    pw.OUT = tmp
    sys.argv = ["permits_watch.py"]
    pw.main()
    first = pd.read_csv(f"{tmp}/projects.csv", dtype=str, keep_default_na=False)
    assert len(first) == len(rows), len(first)
    fake.append(dict(source="tabs", where="Texas (TABS)", ticker="CPRT", theme="", matched="name: Copart", number="NEW1",
                     name="Copart Yard Expansion", date=d(1), cost="30000000", work="New construction",
                     kind="opening/new build", city="Houston", url="u"))
    pw.pull_echo = lambda cfg, log: []   # EPA throttled: last week's list is reused
    pw.main()
    md = open(f"{tmp}/LATEST.md").read()
    assert "★" in md and "Copart Yard Expansion" in md and "TESLA GIGA TEXAS" in md
print("OK: full run twice (backfill, then a new week) works.")
