"""
Offline check for the catalyst calendar: date reading, debt note parsing, sentence picking,
history (moved dates) and the report/.ics writing. No internet needed.
Run from the repo folder:  python examples/test_catalysts.py
"""
import datetime as dt
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd
from altdata import catalysts as C
import catalysts_watch as W

C.TODAY = dt.date(2026, 12, 14)
W.RUN = dt.date(2026, 12, 14)


def one(s):
    t = C.find_times(s)
    assert t, f"no time found in: {s}"
    return t[0]["start"], t[0]["end"], t[0]["precision"]


D = dt.date
assert one("PDUFA target action date of March 15, 2027") == (D(2027, 3, 15), D(2027, 3, 15), "exact")
assert one("topline data in the first half of 2027") == (D(2027, 1, 1), D(2027, 6, 30), "window")
assert one("expected to close in the second quarter of 2027") == (D(2027, 4, 1), D(2027, 6, 30), "window")
assert one("readout in Q4'26") == (D(2026, 10, 1), D(2026, 12, 31), "window")
assert one("data expected 2H27") == (D(2027, 7, 1), D(2027, 12, 31), "window")
assert one("launch by mid-2027") == (D(2027, 5, 1), D(2027, 8, 31), "window")
assert one("investor day in September 2027") == (D(2027, 9, 1), D(2027, 9, 30), "window")
assert one("by the end of 2027") == (D(2027, 9, 1), D(2027, 12, 31), "window")
assert one("Sept. 9, 2027") == (D(2027, 9, 9), D(2027, 9, 9), "exact")
assert C.find_times("February 30, 2027") == [] or C.find_times("February 30, 2027")[0]["precision"] != "exact"
# Same sentence with a changed date normalises to the same key (that's how delays are caught)
assert C.strip_times("We expect topline data in the first half of 2027.") == \
       C.strip_times("We expect topline data in the second half of 2027.")
print("dates ok")

text = """The Company has $500 million of 3.250% Senior Notes due 2028 and $300 million of
0.375% Convertible Senior Notes due September 1, 2029. Our 5.0% Senior Notes due 2019 were repaid.
The revolving credit facility, as amended, matures on June 30, 2028 and bears interest at SOFR plus 1.5%."""
ev = C.debt_instruments(text, "TEST", "http://x")
titles = sorted(e["title"] for e in ev)
print(titles)
assert "3.25% Senior Notes due 2028" in titles
assert any(e["title"].startswith("0.375% Convertible Senior Notes due 2029") and e["date"] == D(2029, 9, 1) for e in ev)
assert not any("2019" in t for t in titles)
assert any("Revolving Credit Facility matures" == e["title"] and e["date"] == D(2028, 6, 30) for e in ev)
print("debt ok")

# Guided catalysts: pick sentences from a fake press release
fake = ("<p>The FDA has assigned a PDUFA target action date of March 15, 2027 for our NDA.</p>"
        "<p>We expect to report topline data from the Phase 3 STRIDE trial in the second half of 2027.</p>"
        "<p>The PDUFA date for our prior product was March 1, 2024.</p>"
        "<p>This press release contains forward-looking statements, including about topline data in 2027.</p>")
sents = C.sentences(C.raw_text(fake))
picked = []
for s in sents:
    for cat, (_, rx) in C.GUIDED.items():
        import re
        if re.search(rx, s, re.I) and not C._NOISE.search(s):
            t = [x for x in C.find_times(s) if x["end"] >= C.TODAY]
            if t:
                picked.append((cat, t[0]["text"]))
                break
print(picked)
assert ("FDA decision", "March 15, 2027") in picked
assert ("Clinical data", "second half of 2027") in picked
assert len(picked) == 2
print("guided ok")

# Report, history and .ics with fake events
def fake_events(readout_half):
    e = [C._event("ABC", "Earnings", "Next earnings report", D(2027, 2, 3), detail="test"),
         C._event("ABC", "Debt maturity", "3.25% Senior Notes due 2028", D(2028, 1, 1), D(2028, 12, 31), "year"),
         dict(C._event("ABC", "Clinical data", f"Clinical data: {readout_half} half of 2027",
                       D(2027, 1 if readout_half == "first" else 7, 1), D(2027, 6 if readout_half == "first" else 12, 30 if readout_half == "first" else 31),
                       "window", "We expect topline data ...", "8-K", "http://x"),
              key_text=C.strip_times(f"We expect topline data in the {readout_half} half of 2027"), mentions=2)]
    return pd.DataFrame(e)

with tempfile.TemporaryDirectory() as tmp:
    hp = os.path.join(tmp, "events.csv")
    h, moved, new, gone = W.compare_history(fake_events("first"), hp)
    h.to_csv(hp, index=False)
    assert not moved and not new
    W.RUN = dt.date(2026, 12, 21)
    h, moved, new, gone = W.compare_history(fake_events("second"), hp)
    assert len(moved) == 1 and moved[0]["type"] == "Clinical data", moved
    evs = fake_events("second").to_dict("records")
    rep = W.build_report(evs, {"ABC": pd.DataFrame()}, moved, new, gone, ["ABC sec: boom"], ["ABC"], 60)
    assert rep.startswith("# Catalyst calendar: 2026-12-21")
    assert "LATER by 181 days" in rep, rep
    cal = W.ics(evs)
    assert cal.count("BEGIN:VEVENT") == 2 and "2028" not in cal.split("BEGIN:VEVENT")[1][:200]
    print(rep[:1500])
print("All checks passed.")

# Same bond written two ways collapses to one; investor conference list is picked up
ev = C.debt_instruments("5.875% Senior Unsecured Notes due 2031 and 5.88% Notes due 2031 and 5.875% Convertible Notes due 2031", "T", "u")
assert sorted(e["title"] for e in ev) == ["5.875% Convertible Notes due 2031", "5.875% Senior Unsecured Notes due 2031"], ev
print("dedupe ok")

# Guided search end to end with a fake SEC (no internet)
C.efts_hits = lambda cik, ph, start, **k: [{"filed": "2026-11-05", "form": "8-K", "url": "u1"}]
C.fetch = lambda url: C.raw_text(
    "<p>We expect to report topline data from the VANQUISH-1 trial in the second half of 2027.</p>"
    "<p>Viking management will participate in the following upcoming investor events:</p>"
    "<p>J.P. Morgan Healthcare Conference, January 13, 2027, San Francisco</p>"
    "<p>Some Old Conference, March 3, 2026</p>")
C.time.sleep = lambda s: None
g = C.guided_catalysts(1, "VKTX")
kinds = sorted((e["type"], str(e["date"])) for e in g)
print(kinds)
assert kinds == [("Clinical data", "2027-07-01"), ("Investor conference", "2027-01-13")], kinds
print("guided end-to-end ok")
