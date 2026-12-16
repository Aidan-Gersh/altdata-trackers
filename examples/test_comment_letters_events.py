"""Offline self-test for comment_letters.py and events_calendar.py (no internet needed).
Run: python examples/test_comment_letters_events.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import comment_letters as CL      # noqa: E402
import events_calendar as EC      # noqa: E402

letter = ("Re: Acme Corp\nForm 10-K for the Fiscal Year Ended December 31, 2025\n"
          "1. We note you recognize marketplace revenue on a gross basis. Please tell us how you evaluated principal "
          "versus agent considerations under ASC 606.\n"
          "2. Please revise your non-GAAP reconciliation to begin with net income, consistent with Item 10(e) of Regulation S-K.\n")
c = CL.classify(letter, "UPLOAD")
assert c["reviewed"] == "10-K", c
assert "Revenue recognition" in c["topics"] and "Non-GAAP" in c["topics"], c
assert c["n_comments"] == 2 and not c["closing"], c
assert c["quotes"].startswith("Please tell us"), c

no_review = CL.classify("This is to advise you that we have not reviewed and will not review your registration statement.", "UPLOAD")
assert no_review["closing"], no_review

reply = CL.classify("We respectfully submit that our segment presentation under ASC 280 is appropriate. "
                    "In future filings, we will expand our discussion of revenue recognition.", "CORRESP")
assert reply["pushback"] == 1 and reply["concedes"], reply

d = EC.no_year_dates("will host its Investor Day on March 4 in New York", "2026-12-01")
assert d and str(d[0]["start"]) == "2027-03-04", d
assert EC.is_spac({"companyName": "Football Manager SPAC Inc.", "proposedTickerSymbol": "FBLLU", "proposedSharePrice": "10.00"})
assert not EC.is_spac({"companyName": "Bending Spoons S.p.A.", "proposedTickerSymbol": "BSP", "proposedSharePrice": "29.00"})
print("comment letters + event calendar self-test: OK")
