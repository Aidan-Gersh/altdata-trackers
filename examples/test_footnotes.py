"""Offline self-test for the footnote diff (altdata/footnotes.py + footnote_watch.py). No internet needed.
Run: python examples/test_footnotes.py"""
import os
import sys
import tempfile

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from altdata import footnotes as fn      # noqa: E402

REV_OLD = ("Revenue Recognition. We recognize revenue when control of the promised goods transfers to our customers. "
           "Revenue is measured as the amount of consideration we expect to receive in exchange for the goods. "
           "Our standard payment terms are 30 days and we do not offer financing to customers.")
REV_NEW = ("Revenue Recognition. We recognize revenue when control of the promised goods transfers to our customers. "
           "Revenue is measured as the amount of consideration we expect to receive in exchange for the goods, "
           "net of variable consideration such as rebates. "
           "During the quarter we offered extended payment terms of up to 180 days to certain distributors. "
           "We sold certain accounts receivable to a third-party financial institution under a factoring arrangement.")
SEG = ("Segment Information. The Company has one operating segment. The chief operating decision maker reviews "
       "consolidated results to allocate resources and assess performance across the business.")
DEBT = ("Debt. The Company has a revolving credit facility of $500 million which matures in 2029 and bears "
        "interest at SOFR plus a margin. The Company was in compliance with all covenants as of period end.")
RP = ("Related Party Transactions. During the quarter the Company leased office space from an entity controlled "
      "by our Chief Executive Officer for annual rent payments made on market terms.")


def filing(rev, extra="", debt_amount="500"):
    # inline XBRL: a textblock split across pages with continuedAt, and a policy nested in a note
    return f"""<html><body>
    <ix:header><ix:hidden>hidden stuff that must be ignored</ix:hidden></ix:header>
    <ix:nonNumeric name="us-gaap:SignificantAccountingPoliciesTextBlock" contextRef="c1" continuedAt="cont1">
      <p>Note 2. Summary of Significant Accounting Policies</p>
      <p>Basis of presentation. These statements are prepared under GAAP and include all normal recurring adjustments.</p>
      <ix:nonNumeric name="us-gaap:RevenueRecognitionPolicyTextBlock" contextRef="c1"><p>{rev}</p></ix:nonNumeric>
    </ix:nonNumeric>
    <p>page break text that is not part of any note at all</p>
    <ix:continuation id="cont1"><p>Use of estimates. Management makes estimates that affect amounts reported in these statements.</p></ix:continuation>
    <ix:nonNumeric name="us-gaap:SegmentReportingDisclosureTextBlock" contextRef="c1"><p>{SEG}</p></ix:nonNumeric>
    <ix:nonNumeric name="us-gaap:DebtDisclosureTextBlock" contextRef="c1"><p>{DEBT.replace('500', debt_amount)}</p></ix:nonNumeric>
    {extra}
    </body></html>"""


old_html = filing(REV_OLD)
new_html = filing(REV_NEW, extra=f'<ix:nonNumeric name="us-gaap:RelatedPartyTransactionsDisclosureTextBlock" '
                                 f'contextRef="c1"><p>{RP}</p></ix:nonNumeric>', debt_amount="750")

notes = fn.extract_footnotes(new_html)
assert set(notes) == {"us-gaap:SignificantAccountingPoliciesTextBlock", "us-gaap:RevenueRecognitionPolicyTextBlock",
                      "us-gaap:SegmentReportingDisclosureTextBlock", "us-gaap:DebtDisclosureTextBlock",
                      "us-gaap:RelatedPartyTransactionsDisclosureTextBlock"}, notes.keys()
pol = notes["us-gaap:SignificantAccountingPoliciesTextBlock"]["text"]
assert "Use of estimates" in pol, "continuation was not stitched on"
assert "factoring" not in pol and "control of the promised" not in pol, "nested policy should be cut out of the parent"
assert "page break text" not in pol
assert notes["us-gaap:SignificantAccountingPoliciesTextBlock"]["title"].startswith("Note 2")
assert fn.pretty("us-gaap:RevenueRecognitionPolicyTextBlock") == "Revenue Recognition policy"
assert fn.area_of("us-gaap:RevenueRecognitionPolicyTextBlock")[0] == "revenue"
assert fn.area_of("us-gaap:SegmentReportingDisclosureTextBlock")[0] == "segments"
assert fn.area_of("us-gaap:RelatedPartyTransactionsDisclosureTextBlock")[0] == "related party"
assert fn.area_of("us-gaap:InventoryDisclosureTextBlock")[0] == "reserves"

# fake EDGAR filing table: three 10-Qs, newest first (the 10-K in between must be skipped)
tmp = tempfile.mkdtemp()
pages = {}
ft = []
for i, (form, html) in enumerate([("10-Q", new_html), ("10-K", "<html></html>"), ("10-Q", old_html), ("10-Q", old_html)]):
    url = f"https://example.test/{i}.htm"
    pages[url] = html
    ft.append({"filed": f"2026-0{9 - i}-01", "form": form, "period": f"2026-0{8 - i}-30", "accession": f"acc-{i}", "url": url})
ft = pd.DataFrame(ft)


class FakeResp:
    def __init__(self, text):
        self.text = text


fn.get = lambda url, **kw: FakeResp(pages[url])
fn.time.sleep = lambda s: None
info, items = fn.run_company("TEST", cache_dir=tmp, ftable=ft)
assert info["old_label"].startswith("10-Q") and info["new_id"] == "acc-0", info
by = {it["concept"]: it for it in items}
rev = by["us-gaap:RevenueRecognitionPolicyTextBlock"]
assert rev["status"] == "changed" and rev["baseline"] == 100.0, rev["baseline"]
for tell in ("customers paying later", "selling receivables / supplier finance", "revenue depends on estimates"):
    assert tell in rev["result"]["tells_added"], rev["result"]["tells_added"]
assert by["us-gaap:RelatedPartyTransactionsDisclosureTextBlock"]["status"] == "new"
assert "us-gaap:DebtDisclosureTextBlock" not in by, "a number-only change must not count"
assert "us-gaap:SegmentReportingDisclosureTextBlock" not in by
assert items[0]["score"] >= 20 and items[0]["concept"] in by, [(i["concept"], i["score"]) for i in items]
assert any(w in rev["example"] for w in ("extended payment terms", "factoring", "variable consideration")), rev["example"]
md = fn.to_markdown(rev)
assert "Now mentions" in md and "**New sentences**" in md or "Reworded" in md, md
# cache: second run must not download anything
fn.get = lambda url, **kw: (_ for _ in ()).throw(AssertionError("should use cache"))
info2, items2 = fn.run_company("TEST", cache_dir=tmp, ftable=ft)
assert [i["score"] for i in items2] == [i["score"] for i in items]

# ASU rewrites are marked down
asu = fn.compare_note(SEG, SEG + " As required by ASU 2023-07 we now disclose significant segment expenses "
                                  "regularly provided to the chief operating decision maker.")
assert asu["asu"]
s_asu = fn.score(asu, 1.4, None, "changed")
plain = dict(asu, asu=False)
assert s_asu < fn.score(plain, 1.4, None, "changed")

print("footnote diff self-test passed:", [(i["title"], i["score"]) for i in items])

# a reserve release (real example: Insulet Q3 2026 10-Q) must be caught
t = fn.tells_in(["During the three and nine months ended September 30, 2026, the Company reduced its estimated MDC-related "
                 "warranty liability by $7.0 million and $10.7 million, respectively, to reflect fewer Pod replacements than initially estimated."])
assert "reserve released or built" in t and "an estimate proved wrong" in t, t
assert not fn.tells_in(["The loan contains customary representations and warranties."]).get("warranty")
print("reserve-release check passed")
