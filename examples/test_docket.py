"""Offline tests for the docket reader (no internet needed): python examples/test_docket.py"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import docket as d   # noqa: E402


def test_kinds_and_filers():
    e = "Objection of the Ad Hoc Group of Second Lien Noteholders to Debtors' Motion for Entry of Interim and Final Orders Authorizing Debtor-in-Possession Financing Filed by Ad Hoc Group of Second Lien Noteholders (Smith, Jane)"
    assert d.kind_of(e) == "objection"
    assert d.target_of(e) == "dip", d.target_of(e)
    assert d.filer_party(e) == "Ad Hoc Group of Second Lien Noteholders", d.filer_party(e)
    e2 = "Official Committee of Unsecured Creditors' Objection to Bidding Procedures Motion"
    assert d.kind_of(e2) == "objection" and d.target_of(e2) == "sale"
    assert d.filer_party(e2) == "Official Committee of Unsecured Creditors", d.filer_party(e2)
    assert d.kind_of("Declaration of John Doe, Chief Restructuring Officer, in Support of Chapter 11 Petitions and First Day Pleadings") == "first_day_decl"
    assert d.kind_of("Declaration of Kroll Restructuring Administration LLC Regarding the Solicitation and Tabulation of Votes") == "vote"
    assert d.kind_of("Order Confirming the Joint Prepackaged Chapter 11 Plan") == "confirm_order"
    assert d.filer_party("Motion to Extend Time Filed by Debtor Acme Corp.") == "Debtors"


def test_paperwork_and_headers():
    assert d.PAPERWORK.match("Certificate of Service re: Notice of Hearing; objection deadline Filed by Stretto")
    s = d.sentences("The DIP has a roll-up. Case 26-90222-elm11 Doc 20 Filed 12/10/26 Entered 12/10/26 03:22:19 Desc Main Document Page 18 of 72 19 The lenders agreed to fund it quickly.")
    assert not any("Desc Main" in x for x in s), s
    t = d.dip_terms([{"s": "A new money term loan facility of $9.0 million, with a separate fee.", "tags": ["dip"], "kind": "court"},
                     {"s": "The DIP includes a roll-up of $20 million of prepetition debt.", "tags": ["dip"], "kind": "court"}])
    assert t["Roll-up"][0] == "$20m", t
    t = d.dip_terms([{"s": "A new money DIP facility of $9.0 million, with no roll-up of any prepetition debt.", "tags": ["dip"], "kind": "court"}])
    assert t["Roll-up"][0] == "none", t


def test_parties():
    t = ("The Ad Hoc Group of First Lien Lenders and the Official Committee of Unsecured Creditors disagree. "
         "The U.S. Trustee objected.")
    ps = d.parties_in(t)
    assert "Ad Hoc Group of First Lien Lenders" in ps, ps
    assert "Unsecured creditors' committee (UCC)" in ps and "U.S. Trustee" in ps, ps
    ps = d.parties_in("The deal is blocked by a lawsuit from lender CoBank ACB and private equity firm GTCR.")
    assert "CoBank ACB" in ps and "GTCR" in ps, ps


def test_votes():
    text = """Class Description Number Accepting Number Rejecting Amount Accepting Amount Rejecting Result
Class 3 First Lien Claims 45 (100.00%) 0 (0.00%) $1,234,567,890 (100.00%) $0 (0.00%) Accept
Class 4 Second Lien Notes Claims 10 (40.00%) 15 (60.00%) $100,000 (55.00%) $81,818 (45.00%) Reject
Class 5 General Unsecured 12 90.5% 70.2%"""
    v = {x["class"]: x for x in d.parse_votes(text)}
    assert v["3"]["result"] == "Accept" and v["3"]["amt_accept_pct"] == 100.0, v["3"]
    assert v["4"]["result"] == "Reject" and v["4"]["num_accept_pct"] == 40.0 and v["4"]["amt_accept_pct"] == 55.0, v["4"]
    assert v["5"]["result"] == "Accept" and v["5"]["amt_accept_pct"] == 70.2, v["5"]


def test_dip_and_support():
    sents = [{"s": s, "tags": d.tag(s), "kind": "sec", "url": "u"} for s in [
        "Getty says about $1.6bn of funded debt and bankruptcy financing ranks ahead of common stock.",
        "The Company obtained a $250 million debtor-in-possession financing facility, including $100 million of new money and a roll-up of $150 million of prepetition loans.",
        "The DIP Facility bears interest at Term SOFR plus 8.00% per annum.",
        "The RSA is supported by holders of approximately 89% of the aggregate outstanding principal amount of the first lien term loans.",
    ]]
    t = d.dip_terms(sents)
    assert t["Size"][0] == "$250m", t["Size"]
    assert t["New money"][0] == "$250m" or t["New money"][1]["s"].startswith("The Company"), t["New money"]
    assert "Pricing" in t
    s = d.support_level(sents)
    assert s and s[0]["pct"] == 89.0 and "first lien term loans" in s[0]["of"], s


def test_names():
    assert d.name_words("Altice USA") == ["altice", "usa"]
    assert not d.ment([d.name_words("Altice USA")], "Altice International talks continue")
    assert d.ment([["brightspeed"]], "Most of Brightspeed’s loans trade at 66")


def test_inject():
    with tempfile.TemporaryDirectory() as t:
        p = os.path.join(t, "case.md")
        open(p, "w").write("# X\n\n## Bonds\n\nb\n\n## Timeline: the road\n\nt\n")
        d.inject(p, "## Court docket: who is fighting whom\n\nv1")
        d.inject(p, "## Court docket: who is fighting whom\n\nv2")
        s = open(p).read()
        assert s.count("docket:start") == 1 and "v2" in s and "v1" not in s, s
        assert s.index("Court docket") < s.index("## Timeline"), s


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("all docket tests passed")
