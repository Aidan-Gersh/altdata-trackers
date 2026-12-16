"""
Offline self-test for the contracts + patents tracker (no internet needed).
Runs twice with fake data and checks that week 2 reports the new contract, the contract that
grew, the new subcontract and the newly granted patent.
Run:  python examples/test_contracts_patents.py
"""
import os
import sys
import tempfile

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from altdata import contracts as C  # noqa: E402
from altdata import supplychain as S  # noqa: E402
import contracts_patents_watch as W  # noqa: E402

S._TICKERS = [("ACME", 1, "ACME DEFENSE CORP")]
WEEK = {"n": 0}


def awards(name, **kw):
    rows = [{"Award ID": "A1", "Recipient Name": "ACME DEFENSE", "Award Amount": 5e6 if WEEK["n"] == 0 else 9e6,
             "Start Date": "2026-01-01", "End Date": "2027-01-01", "Awarding Agency": "Department of Defense",
             "Awarding Sub Agency": "Department of the Army", "Description": "RADAR SUSTAINMENT", "link": "https://x/a1"}]
    if WEEK["n"] == 1:
        rows.append({**rows[0], "Award ID": "A2", "Award Amount": 42e6, "Description": "NEW SENSOR PRODUCTION",
                     "Awarding Sub Agency": "Department of the Navy", "link": "https://x/a2"})
    return pd.DataFrame(rows)


def subs(name, **kw):
    rows = [{"Sub-Award ID": "S1", "Sub-Awardee Name": "ACME DEFENSE", "Sub-Award Date": "2026-05-01",
             "Sub-Award Amount": 1e6, "Awarding Agency": "DOD", "Prime Award ID": "P1",
             "Prime Recipient Name": "LOCKHEED MARTIN", "Sub-Award Description": "ANTENNAS"}]
    if WEEK["n"] == 1:
        rows.append({**rows[0], "Sub-Award ID": "S2", "Prime Recipient Name": "RTX CORP", "Sub-Award Amount": 3e6})
    return pd.DataFrame(rows)


def quarters(name, **kw):
    return pd.DataFrame([{"fiscal_year": 2025 + i // 4, "quarter": i % 4 + 1, "obligated_usd": 10e6 * (1 + i / 4)} for i in range(8)])


def apps(name, **kw):
    rows = [{"application": "17/000001", "title": "Phased array radar", "applicant": "ACME DEFENSE CORP",
             "filed": "2025-03-01", "published": "2025-09-01", "granted": "" if WEEK["n"] == 0 else "2026-12-09",
             "patent_no": "" if WEEK["n"] == 0 else "12345678", "status": "Patented Case", "cpc": "G01S7/02;H01Q3/26"},
            {"application": "16/000002", "title": "Old antenna", "applicant": "ACME DEFENSE CORP", "filed": "2019-01-01",
             "published": "2020-07-01", "granted": "2021-05-01", "patent_no": "11000000", "status": "Patented Case", "cpc": "H01Q1/27"}]
    return pd.DataFrame(rows), 2


C.recent_awards, C.subawards, C.obligations_by_quarter = awards, subs, quarters
C.patent_applications = apps
C.recent_grants = lambda name, **kw: (pd.DataFrame(), 0)
C.patent_counts_by_year = lambda name, field, **kw: pd.DataFrame([{"year": 2025, field: 3}, {"year": 2026, field: 1}])
os.environ["USPTO_API_KEY"] = "test"

with tempfile.TemporaryDirectory() as tmp:
    for week in range(2):
        WEEK["n"] = week
        W.RUN = pd.Timestamp("2026-12-07").date() + pd.Timedelta(days=7 * week)
        sys.argv = ["contracts_patents_watch.py", "--only", "ACME", "--out", tmp]
        W.main()
    rep = open(os.path.join(tmp, "ACME.md")).read()
    latest = open(os.path.join(tmp, "LATEST.md")).read()
    checks = {
        "new contract": "New contract: $42.0M from Department of Defense (Department of the Navy)" in rep,
        "contract grew": "Contract grew $5.0M -> $9.0M" in rep,
        "new subcontract": "New subcontract from prime **RTX CORP**" in rep,
        "patent granted": "Patent granted 2026-12-09: Phased array radar (US 12345678)" in rep,
        "quarter yoy": "last 4 fiscal quarters: **$95.0M** vs $55.0M the 4 quarters before (+73%)" in rep,
        "fy label": "| FY2026 | Q4 | $27.5M |" in rep,
        "cpc mix": "| G01S | 50% | 0% | +50 |" in rep,
        "summary date line": latest.splitlines()[0] == "# Government contracts and patents: 2026-12-14",
        "summary news": "**ACME**" in latest,
    }
    print(rep)
    print("\n".join(f"{'OK ' if v else 'FAIL'} {k}" for k, v in checks.items()))
    if not all(checks.values()):
        sys.exit(1)
