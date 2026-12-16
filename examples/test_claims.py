"""Offline tests for the claims trading watch (no internet needed): python examples/test_claims.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import claims_watch as c   # noqa: E402

SAMPLES = [
    # Delaware style (CM/ECF "Transfer of Claim" event)
    ("Transfer of Claim. Transfer Agreement 3001 (e) 2 Transferors: Acme Packaging Supply Co. (Claim No. 412, Amount $48,210.55) "
     "To Argo Partners II, LLC. Filed by Argo Partners II, LLC. (Gold, Matthew)",
     "Acme Packaging Supply", "Argo Partners", "shop", 48210.55, "3001(e)(2)"),
    # New Jersey / New York style
    ("Notice of Transfer of Claim Other than for Security. Transferor: Northern Freight Lines Inc (Amount $1,250,000.00) "
     "To SPCP Group, LLC. Filed by SPCP Group, LLC.",
     "Northern Freight Lines", "SPCP Group (Silver Point)", "fund", 1250000.0, ""),
    ("TRANSFER OF CLAIM 3001(e)(1) from Blue Ridge Electric Cooperative to Contrarian Funds, LLC (Claim Nos. 18, 19) "
     "Filed by Contrarian Funds, LLC",
     "Blue Ridge Electric Cooperative", "Contrarian Capital", "fund", 0.0, "3001(e)(1)"),
    ("Transfer/Assignment of Claim. Transferor: Coastal Staffing LLC To Goldman Sachs Lending Partners LLC (Amount $3,400,000)",
     "Coastal Staffing", "Goldman Sachs", "dealer", 3400000.0, ""),
    ("Notice of Transfer of Claim Pursuant to F.R.B.P. 3001(e)(2). Transferee: Olympus Peak Trade Claims Opportunities Fund I Non-ECI Master LP. "
     "Transferor: Lumen Logistics LLC. Claim No. 2201. Amount $96,000",
     "Lumen Logistics", "Olympus Peak", "fund", 96000.0, "3001(e)(2)"),
]


def test_parse():
    for text, seller, buyer, kind, amt, rule in SAMPLES:
        assert c.is_transfer(text), text
        p = c.parse_transfer(text)
        b, k = c.classify_buyer(p["buyer_raw"])
        assert seller.lower() in p["transferor"].lower(), (p, text)
        assert b == buyer and k == kind, (b, k, p, text)
        assert abs(p["amount"] - amt) < 0.01, (p, text)
        assert p["rule"] == rule, (p, text)


def test_not_transfers():
    for t in ["Order (I) Approving Notification and Hearing Procedures for Certain Transfers of, and Declarations of "
              "Worthlessness With Respect to, Restricted Interests",
              "Motion to Transfer Venue to the District of Delaware",
              "Certificate of Service re: Notice of Transfer of Claim (Filed By Stretto)",
              "Complaint to avoid fraudulent transfer of claims against insiders"]:
        assert not c.is_transfer(t), t


def test_filer_pdf_and_sealed():
    rows = c.enrich([{"key": "x1", "text": "Transfer/Assignment of Claim. Transfer Agreement 3001 (e) 1 Transferors: Name on File "
                      "To SP Multi Claims Holdings, LLC. Filed by Cherokee Acquisition. (Faucher, Lisa)"}], [], {})
    r = rows[0]
    assert r["transferor"] == "(name sealed)" and r["buyer"] == "SP Multi Claims Holdings" and r["buyer_type"] == "shop", r
    r = c.enrich([{"key": "x2", "text": "Transfer of Claim", "pdf_text": "TRANSFER OF CLAIM OTHER THAN FOR SECURITY "
                   "Hain Capital Investors Master Fund, Ltd ... Amount of Claim: $12,500.00 Court Claim # (if known): 77"}], [], {})[0]
    assert r["buyer"] == "Hain Capital" and r["amount"] == 12500.0 and r["claim_nos"] == "77", r
    assert not c.chapter_ok({"chapter": "13"}) and c.chapter_ok({"chapter": 11})
    assert c.doc_row({"description": "Notice of Confirmation of Chapter 13 Plan", "short_description": "Transfer of Claim"}, {}) is None


def test_unknown_buyer_and_view():
    assert c.classify_buyer("Riverbend Special Situations Master Fund LP")[1] == "other_fund"
    import pandas as pd
    today = c.TODAY.isoformat()
    rows = [dict(key=f"k{i}", date=today, buyer="Whitebox Advisors", buyer_type="fund", amount=500000, rule="")
            for i in range(4)] + [dict(key="s1", date=today, buyer="Argo Partners", buyer_type="shop", amount=1000, rule="")]
    v = c.case_view(pd.DataFrame(rows), 120)
    kinds = [f[0] for f in v["flags"]]
    assert "fund" in kinds and "accumulate" in kinds, kinds
    md = c.section_md({"name": "Test Co"}, v, [dict(r, transferor="X", url="u") for r in rows])
    assert "Claims trading: who is buying" in md and "blocking stake" in md


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("all claims tests passed")
