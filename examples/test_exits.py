"""
Offline check for the exit-sign tracker (exits_watch.py): grading made-up 8-Ks and NT filings,
linking a company's signs into a chain, and writing the report. No internet needed.
Run from the repo folder:  python examples/test_exits.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd
import exits_watch as X

FAILS = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)


CFO_BAD = """Item 5.02 Departure of Directors or Certain Officers.
On December 8, 2026, John Smith resigned as Chief Financial Officer of Acme Corp., effective immediately.
The Board has appointed Jane Doe, the Company's Vice President of Finance, as interim Chief Financial Officer while the Company conducts a search.
Mr. Smith has served as Chief Financial Officer since March 2025.
Item 9.01 Financial Statements and Exhibits."""

CFO_GOOD = """Item 5.02 Departure of Directors or Certain Officers.
On December 8, 2026, Mary Major informed the Company of her decision to retire as Chief Financial Officer, effective March 31, 2027.
Ms. Major's decision to retire is not the result of any disagreement with the Company on any matter relating to its operations, policies or practices.
Ms. Major will remain with the Company as an advisor through June 30, 2027 to assist with the transition.
The Board appointed Bob Builder, currently Treasurer, as Chief Financial Officer effective April 1, 2027.
Item 9.01 Financial Statements and Exhibits."""

CFO_APPOINT_ONLY = """Item 5.02 Departure of Directors or Certain Officers.
On December 8, 2026, the Board appointed Sam Lee as Chief Financial Officer of the Company. Mr. Lee previously served as CFO of Beta Inc. from 2015 to 2019.
Item 9.01 Financial Statements and Exhibits."""

AUDITOR = """Item 4.01 Changes in Registrant's Certifying Accountant.
On December 5, 2026, KPMG LLP informed the Audit Committee that it declined to stand for re-election as the Company's independent registered public accounting firm.
The reports of KPMG LLP on the financial statements for fiscal 2025 contained no adverse opinion.
Except for the material weakness described below, there were no reportable events. The material weakness related to revenue recognition controls.
On December 10, 2026, the Audit Committee approved the engagement of Smallville CPAs LLP as the Company's new independent registered public accounting firm.
Item 9.01 Financial Statements and Exhibits."""

NT = """FORM 12b-25 NOTIFICATION OF LATE FILING
PART III — NARRATIVE
State below in reasonable detail why Forms 10-K, 20-F, 11-K, 10-Q could not be filed within the prescribed time period.
The Company is unable to file its Quarterly Report on Form 10-Q without unreasonable effort or expense because the Audit Committee is conducting an independent investigation into certain revenue transactions.
PART IV — OTHER INFORMATION
(3) Is it anticipated that any significant change in results of operations from the corresponding period for the last fiscal year will be reflected by the earnings statements? ☒ Yes ☐ No
"""

NT_ROUTINE = """PART III — NARRATIVE
The Registrant could not complete the filing without unreasonable effort or expense due to the time needed to finalize its financial statements.
PART IV — OTHER INFORMATION
(3) Is it anticipated that any significant change in results ... ☐ Yes ☒ No
"""

g1 = X.grade_finance_exit(CFO_BAD)
g2 = X.grade_finance_exit(CFO_GOOD)
check("bad CFO exit is found", g1 is not None and g1["role"] == "CFO")
check("good CFO exit is found", g2 is not None)
check("bad exit scores higher than a planned retirement", g1 and g2 and g1["severity"] >= g2["severity"] + 4)
check("'effective immediately' tagged", g1 and "effective immediately" in g1["tags"])
check("interim tagged", g1 and "only an interim replacement" in g1["tags"])
check("missing disagreement line tagged", g1 and any("disagreement" in t for t in g1["tags"]))
check("short tenure tagged", g1 and any("under 2 years" in t for t in g1["tags"]))
check("permanent successor tagged", g2 and "permanent successor named" in g2["tags"])
check("appointment-only 8-K is ignored", X.grade_finance_exit(CFO_APPOINT_ONLY) is None)

a = X.grade_auditor_change(AUDITOR, ["Deloitte", "PricewaterhouseCoopers", "Ernst & Young", "KPMG"], ["BDO"])
check("auditor change graded", a is not None)
check("auditor quit tagged", a and "the auditor quit (not fired)" in a["tags"])
check("Big 4 -> small tagged", a and any("Big 4 replaced by a small firm" in t for t in a["tags"]))
check("material weakness reportable event tagged", a and any("material weakness" in t for t in a["tags"]))

n1 = X.grade_late_filing(NT, "NT 10-Q")
n2 = X.grade_late_filing(NT_ROUTINE, "NT 10-Q")
check("NT reason = investigation", n1["reason"] == "restatement or investigation")
check("NT routine reason", n2["reason"].startswith("routine"))
check("investigation NT outranks routine NT", n1["severity"] >= n2["severity"] + 5)
check("significant-change box read as Yes", any("change significantly" in t for t in n1["tags"]))
check("significant-change box read as No", not any("change significantly" in t for t in n2["tags"]))

nr = X.grade_non_reliance("Item 4.02 Non-Reliance on Previously Issued Financial Statements. On December 1, 2026, "
                          "the Company's independent registered public accounting firm advised the Company that the financial "
                          "statements for the year ended December 31, 2025 should no longer be relied upon because of errors in revenue.")
check("non-reliance: auditor told them", any("AUDITOR" in t for t in nr["tags"]))
check("non-reliance: revenue area", any("revenue" in t for t in nr["tags"]))

fy = X.grade_fiscal_year("Item 5.03 Amendments to Articles; Change in Fiscal Year. The Board approved a change in the "
                         "Company's fiscal year end from June 30 to December 31. The Company will file a transition report on Form 10-K.")
check("fiscal year change found", fy is not None and len(fy["tags"]) == 2)
seg = X.grade_segment_change("Effective in the first quarter, the Company realigned its reportable segments into two segments. "
                             "Prior periods have been recast to reflect the change.")
check("segment change found", seg is not None)
check("ASU 2023-07 boilerplate ignored", X.grade_segment_change(
    "We adopted ASU 2023-07, Improvements to Reportable Segment Disclosures, which changed our reportable segment disclosures.") is None)

ev = pd.DataFrame([
    dict(filed="2026-09-10", cik=1, ticker="ACME", company="Acme", public_float=5e8, kind="finance_exit",
         label="Finance or legal chief left", severity=9, url="u1"),
    dict(filed="2026-11-14", cik=1, ticker="ACME", company="Acme", public_float=5e8, kind="late_filing",
         label="Report filed late", severity=8, url="u2"),
    dict(filed="2026-12-05", cik=1, ticker="ACME", company="Acme", public_float=5e8, kind="auditor_change",
         label="Auditor fired or quit", severity=9, url="u3"),
    dict(filed="2026-12-01", cik=2, ticker="BETA", company="Beta", public_float=9e9, kind="segment_change",
         label="Redrew its segments", severity=1, url="u4"),
])
ch = X.build_chains(ev, 180, asof="2026-12-15")
check("chain built for ACME", len(ch) and ch.iloc[0]["ticker"] == "ACME")
check("classic order detected", bool(ch.iloc[0]["classic"]))
check("chain score includes bonuses", ch.iloc[0]["chain_score"] == 9 + 8 + 9 + 3 + 2)
check("single-sign company has 1 kind", int(ch[ch["ticker"] == "BETA"]["kinds"].iloc[0]) == 1)

cfg = X.load_cfg()
ev2 = ev.assign(role="CFO", tags="x", quote="q", form="8-K", accession=["a1", "a2", "a3", "a4"], is_new=True)
md = X.report(cfg, ev2, ch, 120)
check("report has chain table", "| Acme | ACME |" in md and "Exit chains" in md)
check("report first line has a date", md.splitlines()[0].startswith("# Exit signs: 20"))

# --- regressions from the first real run (Dec 2026) ---
NVDA_LIKE = """Item 5.02 Departure of Directors or Certain Officers.
On November 10, 2026, Jensen Huang notified the Board of his resignation as President and Chief Executive Officer, effective immediately. Following Mr. Huang’s resignation, the Board appointed NVIDIA’s Executive Vice President and Chief Financial Officer Colette M. Kress as interim Chief Executive Officer.
Item 9.01"""
check("CEO exit where the CFO is promoted is NOT a CFO exit", X.grade_finance_exit(NVDA_LIKE) is None)
MERGER_LIKE = """Item 5.02 Departure of Directors or Certain Officers.
In connection with the closing of the acquisition, Mark Preblick ceased to serve as Chief Financial Officer of Indivior.
Item 9.01"""
check("officers leaving because of a takeover are ignored", X.grade_finance_exit(MERGER_LIKE) is None)
DIR_NOT = """Item 5.02. Ms. Gil was a director in good standing, and her decision to resign is not because of a disagreement with the Company or the Board on any matter relating to the Company’s operations."""
check("'not because of a disagreement' is not a director dispute", X.grade_director_disagreement(DIR_NOT) is None)
AUD_CLEAN = """Item 4.01. On September 24, 2026, the Audit Committee dismissed Ernst & Young LLP as the Company’s independent registered public accounting firm.
During the two most recent fiscal years there were (i) no “disagreements” (as that term is defined in Item 304(a)(1)(iv) of Regulation S-K) with EY on any matter of accounting principles, and (ii) no “reportable events” (as that term is defined in Item 304(a)(1)(v)).
On September 24, 2026, the Audit Committee approved the engagement of KPMG LLP."""
a2 = X.grade_auditor_change(AUD_CLEAN, ["Ernst & Young", "KPMG"], [])
check("standard 'no disagreements, no reportable events' wording scores low", a2 and a2["severity"] <= 2
      and not any("disagreement" in t or "reportable" in t for t in a2["tags"]))
NT_AUDIT = """PART III — NARRATIVE
The Company is unable to file its Form 10-Q without unreasonable effort or expense because its independent registered public accounting firm requires additional time to complete its review of the interim financial statements.
PART IV"""
check("'auditor needs time to complete its review' is not an investigation",
      X.grade_late_filing(NT_AUDIT, "NT 10-Q")["reason"] != "restatement or investigation")

HEADING_ONLY = """Item 5.03 Amendments to Articles of Incorporation or Bylaws; Change in Fiscal Year.
Change in Fiscal Year.
On August 15, 2026, the Board amended the Company's Bylaws to update the advance notice provisions."""
check("bylaw 8-K with the 5.03 title is not a fiscal year change", X.grade_fiscal_year(HEADING_ONLY) is None)

g_int = X.grade_finance_exit("Item 5.02. Upon Mr. Lentz’s appointment, Joshua Kinsell ceased serving as Chief Financial Officer (Interim) and as the Company’s principal financial officer.")
check("interim CFO stepping aside scores 1", g_int and g_int["severity"] == 1)

print("\nALL PASSED" if not FAILS else f"\n{len(FAILS)} FAILED")
sys.exit(1 if FAILS else 0)
