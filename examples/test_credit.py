"""Offline tests for the credit trackers (no internet needed): python examples/test_credit.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bankruptcy_watch as b   # noqa: E402
import ratings_watch as r     # noqa: E402
import bond_watch as bw       # noqa: E402

RSS = b'''<?xml version="1.0"?><rss version="2.0"><channel>
<item><title>26-11234 Acme Holdings, Inc.</title><link>https://ecf.deb.uscourts.gov/x</link>
<description>[Voluntary Petition (Chapter 11)] Chapter 11 Voluntary Petition Non-Individual.</description>
<pubDate>Mon, 14 Dec 2026 23:10:00 GMT</pubDate></item>
<item><title>26-50000 John Smith</title><link>l</link>
<description>[Voluntary Petition (Chapter 11)] Chapter 11 Voluntary Petition Individual.</description></item>
<item><title>26-11234 Acme Holdings, Inc.</title><link>l</link>
<description>[Motion to Approve Debtor in Possession Financing] Motion for Interim and Final Orders Authorizing Postpetition Financing</description></item>
</channel></rss>'''


def test_rss():
    rows = b.parse_pacer_rss(RSS, "deb")
    assert [x["label"] for x in rows] == ["Chapter 11 petition", "DIP loan motion"], rows
    assert rows[0]["case_number"] == "26-11234" and rows[0]["entry_date"] == "2026-12-14"


def test_classify():
    assert b.classify("[Order] Final Order (I) Authorizing the Debtors to Obtain Postpetition Financing")[1] == "DIP loan approved (final order)"
    assert b.classify("Declaration of Jane Doe in Support of Chapter 11 Petitions and First Day Motions")[0] == "first_day"
    assert b.classify("Notice of appearance")[0] is None


def test_headlines():
    cases = {
        "Fitch Downgrades Acme Corp to 'B-'; Outlook Negative": ("Fitch", "Downgrade", "Acme Corp", "B-"),
        "Moody's downgrades Spirit Airlines' CFR to Caa2": ("Moody's", "Downgrade", "Spirit Airlines", "Caa2"),
        "Warner Bros. Discovery cut to junk by S&P": ("S&P", "Downgrade to junk", "Warner Bros. Discovery", ""),
        "Moody's places Intel's ratings on review for downgrade": ("Moody's", "Watch / review for downgrade", "Intel", ""),
        "Stocks rally as S&P 500 hits record": ("S&P", "", "", ""),
    }
    for t, want in cases.items():
        assert r.parse_headline(t) == want, (t, r.parse_headline(t))


def test_rating_direction():
    assert bw.direction("B3", "Caa1", bw.MD_SCALE) == "Downgrade"
    assert bw.direction("CCC+", "B-", bw.SP_SCALE) == "Upgrade"


def test_junk():
    assert bw.is_junk("CCC+", bw.SP_SCALE, "BB+") and not bw.is_junk("BBB+", bw.SP_SCALE, "BB+")
    assert bw.is_junk("B1", bw.MD_SCALE, "Ba1") and not bw.is_junk("A3", bw.MD_SCALE, "Ba1")


def test_structured_notes():
    assert bw.STRUCTURED_NOTES.search("BOFA FIN LLC") and bw.STRUCTURED_NOTES.search("BARCLAYS BK PLC")
    assert not bw.STRUCTURED_NOTES.search("CABLE ONE INC")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
