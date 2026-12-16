"""Offline tests for the restructuring war room (no internet needed): python examples/test_warroom.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import warroom as w   # noqa: E402

IXBRL = '''<html><body><ix:header><ix:resources>
<xbrli:context id="c1"><xbrli:entity><xbrli:identifier>1</xbrli:identifier><xbrli:segment>
<xbrldi:explicitMember dimension="us-gaap:DebtInstrumentAxis">acme:TermLoanBMember</xbrldi:explicitMember>
</xbrli:segment></xbrli:entity><xbrli:period><xbrli:instant>2026-09-30</xbrli:instant></xbrli:period></xbrli:context>
<xbrli:context id="c2"><xbrli:entity><xbrli:identifier>1</xbrli:identifier><xbrli:segment>
<xbrldi:explicitMember dimension="us-gaap:DebtInstrumentAxis">acme:SeniorNotesDue2029Member</xbrldi:explicitMember>
</xbrli:segment></xbrli:entity><xbrli:period><xbrli:instant>2026-09-30</xbrli:instant></xbrli:period></xbrli:context>
<xbrli:context id="c3"><xbrli:entity><xbrli:identifier>1</xbrli:identifier><xbrli:segment>
<xbrldi:explicitMember dimension="us-gaap:DebtInstrumentAxis">acme:SeniorNotesDue2029Member</xbrldi:explicitMember>
</xbrli:segment></xbrli:entity><xbrli:period><xbrli:startDate>2026-01-01</xbrli:startDate><xbrli:endDate>2026-09-30</xbrli:endDate></xbrli:period></xbrli:context>
<xbrli:context id="c4"><xbrli:entity><xbrli:identifier>1</xbrli:identifier><xbrli:segment>
<xbrldi:explicitMember dimension="us-gaap:LineOfCreditFacilityAxis">us-gaap:RevolvingCreditFacilityMember</xbrldi:explicitMember>
</xbrli:segment></xbrli:entity><xbrli:period><xbrli:instant>2026-09-30</xbrli:instant></xbrli:period></xbrli:context>
<xbrli:context id="c5"><xbrli:entity><xbrli:identifier>1</xbrli:identifier><xbrli:segment>
<xbrldi:explicitMember dimension="us-gaap:DebtInstrumentAxis">acme:TermLoanBMember</xbrldi:explicitMember>
<xbrldi:explicitMember dimension="dei:LegalEntityAxis">acme:SubMember</xbrldi:explicitMember>
</xbrli:segment></xbrli:entity><xbrli:period><xbrli:instant>2026-09-30</xbrli:instant></xbrli:period></xbrli:context>
</ix:resources></ix:header>
<td><ix:nonFraction name="us-gaap:DebtInstrumentCarryingAmount" contextRef="c1" unitRef="usd" scale="6" decimals="-6">1,250.0</ix:nonFraction></td>
<td><ix:nonFraction name="us-gaap:DebtInstrumentCarryingAmount" contextRef="c2" unitRef="usd" scale="6" decimals="-6">500</ix:nonFraction></td>
<td><ix:nonFraction name="us-gaap:DebtInstrumentInterestRateStatedPercentage" contextRef="c3" unitRef="pure" scale="-2">7.875</ix:nonFraction></td>
<td><ix:nonFraction name="us-gaap:LineOfCredit" contextRef="c4" unitRef="usd" format="ixt:fixed-zero">—</ix:nonFraction></td>
<td><ix:nonFraction name="us-gaap:LineOfCreditFacilityMaximumBorrowingCapacity" contextRef="c4" unitRef="usd" scale="6">300</ix:nonFraction></td>
<td><ix:nonFraction name="us-gaap:DebtInstrumentCarryingAmount" contextRef="c5" unitRef="usd" scale="6">999</ix:nonFraction></td>
</body></html>'''


def test_tranches():
    rows, date = w.debt_tranches(IXBRL, {"acme_SeniorNotesDue2029Member": "7.875% Senior Notes due 2029"})
    assert date == "2026-09-30", date
    by = {r["tranche"]: r for r in rows}
    assert by["Term Loan B"]["amount"] == 1.25e9 and by["Term Loan B"]["rank"] == 2, by["Term Loan B"]
    n = by["7.875% Senior Notes due 2029"]
    assert n["amount"] == 5e8 and abs(n["rate"] - 7.875) < 1e-6 and n["seniority"] == "Senior unsecured", n
    r = by["Revolving Credit Facility"]
    assert r["amount"] == 0 and r["capacity"] == 3e8 and r["rank"] == 1, r
    assert [x["tranche"] for x in rows][0] == "Revolving Credit Facility"   # most senior first


def test_html_table():
    html = """<p>(in millions)</p><table><tr><td></td><td>September 30, 2026</td><td>December 31, 2025</td></tr>
<tr><td>Senior Secured Term Loan due 2027</td><td>$</td><td>1,234.5</td><td>$</td><td>1,300</td></tr>
<tr><td>9.75% Senior Notes due 2027</td><td>300</td><td>300</td></tr>
<tr><td>Less: unamortized discount</td><td>(12)</td><td>(15)</td></tr>
<tr><td>Total debt</td><td>1,522</td><td>1,585</td></tr></table>"""
    rows = w.html_debt_table(html)
    assert [r["tranche"] for r in rows] == ["Senior Secured Term Loan due 2027", "9.75% Senior Notes due 2027"], rows
    assert rows[0]["amount"] == 1.2345e9 and rows[1]["rate"] == 9.75


def test_names():
    assert w.key("The Children's Place, Inc.") == "childrens place"
    assert w.nice("COMMUNITY HEALTH SYSTEMS INC") == "Community Health Systems"
    assert w.bond_match(w.words("Community Health Systems"), "CHS COMMUNITY HEALTH SYS INC") is False   # first word differs
    assert w.bond_match(w.words("Getty Images"), "GETTY IMAGES INC")
    assert not w.bond_match(w.words("LiveWire Group"), "LIVE NATION ENTMT INC")
    assert not w.bond_match(w.words("Childrens Place"), "CHILDRENS HOSP PHILADELPHIA")
    assert w.news_company("Brightspeed files for Chapter 11 with $2.5B DIP financing") == "Brightspeed"
    assert w.news_company("Apollo’s Brightspeed Files Chapter 11 Amid Costly Fiber Rollout") == "Brightspeed"
    assert w.news_company("A Family-Owned Chicago Restaurant Seeks Chapter 11 Bankruptcy Protection") == ""
    assert w.headline_size("Brightspeed files for Chapter 11 with $2.5B DIP financing") == 2.5e9


def test_ttm():
    facts = {"facts": {"us-gaap": {"OperatingIncomeLoss": {"units": {"USD": [
        {"start": "2025-01-01", "end": "2025-12-31", "val": 100, "form": "10-K", "filed": "2026-02-20"},
        {"start": "2025-01-01", "end": "2025-09-30", "val": 70, "form": "10-Q", "filed": "2025-11-01"},
        {"start": "2026-01-01", "end": "2026-09-30", "val": 40, "form": "10-Q", "filed": "2026-11-01"}]}}}}}
    v, end = w.ttm(facts, ["OperatingIncomeLoss"])
    assert v == 70 and end == "2026-09-30", (v, end)   # 100 + 40 - 70


def test_offline_run():
    cases = w.run(offline=True, dry=True)
    assert cases, "no cases found from the saved tracker files"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("all war room tests passed")
