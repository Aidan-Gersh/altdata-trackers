"""
Offline check for the government contract awards radar (gov_awards_watch.py): reading a Pentagon
daily contracts page (real paragraphs from Dec. 11, 2026), pulling out the winner, the headline
value, the money obligated now, sole-source / bidder counts and foreign sales, and building the
report. No internet needed. Run from the repo folder:  python examples/test_gov_awards.py
"""
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import gov_awards_watch as G

FAILS = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)


PAGE = """<html><body><div class="content content-wrap"><div class="inside ntext"><div class="body">
<p style="text-align: center;"><strong>AIR FORCE</strong></p>
<p>BAE Systems Information and Electronic Systems Integration Inc., Greenlawn, New York, was awarded a maximum $421,000,000 indefinite-delivery/indefinite quantity contract for Advanced Identification Friend or Foe hardware for F-16 Block 40/42 aircraft. Work will be performed at Greenlawn, New York, and is expected to be completed by December 2037. This contract was a sole source acquisition. Fiscal 2027 aircraft procurement funds in the amount of $22,485,341 are being obligated at time of award. The Air Force Life Cycle Management Center, Hill Air Force Base, Utah, is the contracting activity (FA8232-27-D-B001). &nbsp;<br />
&nbsp;<br />
Keysight Technologies Inc., Colorado Springs, Colorado, has been awarded a maximum $40,250,722 Firm Fixed-Price requirements contract for Versatile Diagnostic Analog Test Station (VDATS) kits. Work will be performed in Colorado Springs, Colorado. This contract was a sole-source acquisition. No funds are being obligated at the time of award. The Air Force Sustainment Center, Robins Air Force Base, Georgia, is the contracting activity (FA8579-27-D-0002). &nbsp;<br />
&nbsp;<br />
Boeing Defense Systems, Oklahoma City, Oklahoma, was awarded a $29,915,190 modification (P00008) to previously awarded task order FA8107-26-F-B001 for the B-52 CERP program. The modification brings the total cumulative face value of the task order to $2,073,920,253 from $2,044,005,063. Fiscal 2027 research, development, test and evaluation funds in the amount of $337,982 are being obligated at time of award. Tinker Air Force Base, Oklahoma, is the contracting activity.&nbsp;</p>
<p style="text-align: center;"><strong>ARMY</strong></p>
<p>Kratos Unmanned Aerial Systems Inc.,* Sacramento, California, was awarded a $310,000,000 undefinitized contract action for target drones. Bids were solicited via the internet with one received. This contract involves Foreign Military Sales to Japan and Australia. Work will be performed in Sacramento, California, with an estimated completion date of Dec. 30, 2028. Fiscal 2027 procurement funds in the amount of $120,000,000 were obligated at the time of the award. Army Contracting Command, Redstone Arsenal, Alabama, is the contracting activity (W31P4Q-27-C-0001).</p>
<p>Electric Boat Corp., Groton, Connecticut, is awarded a $95,500,000 cost-plus-fixed-fee modification to previously awarded contract N00024-24-C-2100 to provide engineering support. This contract was competitively procured with three offers received. Fiscal 2027 shipbuilding funds in the amount of $95,500,000 will be obligated at time of award. Naval Sea Systems Command, Washington, D.C., is the contracting activity.</p>
<p>KBR Wyle Services LLC, Lexington Park, Maryland, was awarded a $305,634,607 cost-no-fee, cost-plus-fixed-fee, firm-fixed-price, indefinite-delivery/indefinite-quantity contract for integration of the Aviation Information Systems Demonstration Kit into the HH60M Black Hawk platform. One bid was solicited with one received. Work locations and funding will be determined with each order, with an estimated completion date of Dec. 9, 2031. Army Contracting Command, Redstone Arsenal, Alabama, is the contracting activity (W58RGZ-27-D-A013).</p>
<p>CORRECTION: The $26,332,688 firm-fixed-price contract (W912CH-27-C-A027) announced on Dec. 3, 2026, to Avon Protection Systems Inc., Cadillac, Michigan, for M51, M53A1 and hood spare items, was actually awarded with an estimated completion date of March 1, 2029.</p>
<p style="text-align: center;"><strong>NAVY</strong></p>
<p>Product Development Associates Inc.,* Burnsville, Minnesota, is awarded a $241,912,212 fixed-price incentive (firm-target) indefinite-delivery/indefinite-quantity contract for the development, integration, and production of hardware solutions for submarine combat systems. This contract includes options which, if exercised, would bring the cumulative value to a maximum $762,591,535. The contract combines purchases for the Navy (93%); the United Kingdom (4%); and the Commonwealth of Australia (3%). Fiscal 2027 other procurement (Navy) funds in the amount of $483,752 will be obligated at time of first task order issuance and will not expire at the end of the current fiscal year. This contract was competitively procured via the System for Award Management website, with three offers received. Naval Undersea Warfare Center Division, Keyport, Washington, is the contracting activity. (N00253-27-D-7001).</p>
<p>Raytheon Co., Tucson, Arizona, is awarded a $13,572,612 firm-fixed-price modification (P00030) to a previously awarded contract (N0002422C5400) for the procurement of seeker-head-assembly spare parts. Fiscal 2027 weapons procurement (Navy) funds in the amount of $13,572,612 will be obligated at the time of award. This contract modification was not competitively procured. Portfolio Acquisition Executive Munitions, Washington, D.C., is the contracting activity.</p>
<p>*Small business</p>
</div></div></div></body></html>"""

chunks = list(G.article_chunks(PAGE))
check("eight awards found, correction skipped", len(chunks) == 8)
check("branch headings read", [c[0] for c in chunks][:4] == ["Air Force", "Air Force", "Air Force", "Army"])

a = [G.parse_award(t) for _, t in chunks]
extra, a = a[5:], a[:5]
check("KBR Wyle: one bid", extra[0]["offers"] == 1 and extra[0]["contractor"] == "KBR Wyle Services LLC")
check("shared buy with UK/Australia = foreign sale", extra[1]["fms"] and "United Kingdom" in extra[1]["fms_buyers"])
check("'options which, if exercised' is not an option exercise", not extra[1]["option"])
check("KBR: funding per order = $0 now", extra[0]["obligated"] == 0)
check("tiny first obligation on a big IDIQ", extra[1]["obligated"] == 483_752 and extra[1]["ceiling"])
check("'not competitively procured' = sole source", extra[2]["sole_source"])
check("winner name (BAE)", a[0]["contractor"] == "BAE Systems Information and Electronic Systems Integration Inc.")
check("headline value", a[0]["value"] == 421_000_000)
check("money obligated now", a[0]["obligated"] == 22_485_341)
check("ceiling recognised", a[0]["ceiling"])
check("sole source", a[0]["sole_source"] and a[1]["sole_source"])
check("no funds obligated = 0", a[1]["obligated"] == 0)
check("contract number", a[0]["contract_no"] == "FA8232-27-D-B001")
check("modification + cumulative value", a[2]["modification"] and a[2]["cumulative"] == 2_073_920_253)
check("small-business star stripped", a[3]["contractor"] == "Kratos Unmanned Aerial Systems Inc." and a[3]["small_business"])
check("one bid received", a[3]["offers"] == 1)
check("undefinitized", a[3]["undefinitized"])
check("foreign military sale + buyers", a[3]["fms"] and "Japan" in a[3]["fms_buyers"])
check("three offers", a[4]["offers"] == 3 and not a[4]["sole_source"])
check("'will be obligated' read", a[4]["obligated"] == 95_500_000)
check("date from link", G.date_from_slug("/News/Contracts/Contract/Article/4674143/contracts-for-dec-11-2026/") == dt.date(2026, 12, 11))
check("date from link (Sept.)", G.date_from_slug("/x/contracts-for-sept-3-2026/") == dt.date(2026, 9, 3))


mm = G.parse_award("Lockheed Martin Corp., Grand Prairie, Texas (W31P4Q-27-D-0001); Kratos Defense Inc., San Diego, California (W31P4Q-27-D-0002); and Anduril Industries Inc., Costa Mesa, California (W31P4Q-27-D-0003), will compete for each order of the $1,000,000,000 firm-fixed-price contract for counter-drone interceptors. Bids were solicited via the internet with nine received. Army Contracting Command, Redstone Arsenal, Alabama, is the contracting activity.")
check("multi-award: three winners read", mm["contractors"] == ["Lockheed Martin Corp.", "Kratos Defense Inc.", "Anduril Industries Inc."])
check("multi-award: value + offers", mm["value"] == 1e9 and mm["offers"] == 9)

# Matching without the internet: a fake SEC list
class FakeMatch(G.TickerMatch):
    def __init__(self, cfg):
        import re
        import pandas as pd
        import warn_watch as W
        sec = pd.DataFrame({"cik": [1, 2, 3], "name": ["KRATOS DEFENSE & SECURITY SOLUTIONS, INC.", "BOEING CO", "KEYSIGHT TECHNOLOGIES, INC."],
                            "ticker": ["KTOS", "BA", "KEYS"], "exchange": ["Nasdaq"] * 3})
        sec["key"] = sec["name"].map(W.norm)
        self.names = dict(zip(sec.ticker, sec.name))
        self.ciks = dict(zip(sec.ticker, sec.cik))
        self.m = W.Matcher(sec, {"aliases": {}, "not_public": []})
        self.aliases = [(re.compile(p), str(t).upper()) for p, t in cfg["aliases"].items()]
        self.blocks = [re.compile(p) for p in cfg["not_public"]]


cfg = G.load()
m = FakeMatch(cfg)
check("alias: Electric Boat -> GD", m("Electric Boat Corp.") == "GD")
check("alias: Kratos subsidiary -> KTOS", m("Kratos Unmanned Aerial Systems Inc.") == "KTOS")
check("automatic: Keysight -> KEYS", m("Keysight Technologies Inc.") == "KEYS")
check("university never matched", m("Johns Hopkins University Applied Physics Laboratory") == "")

for x, t in zip(a, ["BAESY", "KEYS", "BA", "KTOS", "GD"]):
    x.update({"date": "2026-12-11", "agency": "Army", "url": "https://www.war.gov/x", "ticker": t, "multi": False,
              "tickers": t, "move": None, "eightk": None})
facts = {"KTOS": {"revenue": 1.2e9, "name": "Kratos"}, "BA": {"revenue": 7e10, "name": "Boeing"},
         "GD": {"revenue": 5e10, "name": "General Dynamics"}, "KEYS": {"revenue": 5e9, "name": "Keysight"}}
for x in a:
    x["move"] = (0.5, 0.2) if x["ticker"] == "KTOS" else None
    x["signs"] = G.signs_for(x, facts.get(x["ticker"]), cfg, {"KTOS"}, x["move"], "" if x["ticker"] == "KTOS" else None)
check("Kratos award is material (26% of revenue)", any(s.startswith("Material: 26%") for s in a[3]["signs"]))
check("no 8-K + stock flat flagged", "No 8-K filed" in a[3]["signs"] and "Stock flat since award" in a[3]["signs"])
check("BAE ceiling flagged", "Ceiling only (little money now)" in a[0]["signs"])
check("Boeing mod not material", not any(s.startswith("Material") for s in a[2]["signs"]))

mom = [{"ticker": "KTOS", "name": "Kratos", "cur": 9e8, "pri": 6e8, "chg": 50.0, "dep": 75.0}]
md = G.build_report(a, [], mom, facts, ["KTOS", "LMT"], {"KTOS"},
                    [{"step": "test", "ok": True, "note": "offline"}], (dt.date(2025, 9, 17), dt.date(2026, 9, 17)), cfg)
check("report has sections", all(h in md for h in ["## What's new this week", "## Big wins vs company size",
                                                    "## Who is winning more (or less) federal money", "## Run status"]))
check("material line in summary", "**KTOS** won $310m" in md)
check("momentum signs", "Surging" in md and "Gov-dependent" in md)

# the why box finds its signals in this report
try:
    import why
    rules = why.load_rules()
    box = why.explain("gov_awards", md, rules)
    check("why box: material win explained", "Big win vs the company's size" in box)
    check("why box: undisclosed/unpriced explained", "No 8-K and the stock hasn't moved" in box)
    check("why box: surging explained", "Winning a lot more federal money" in box)
except Exception as e:
    check(f"why box ran ({e})", False)

print()
print("ALL PASSED" if not FAILS else f"{len(FAILS)} FAILED: {FAILS}")
sys.exit(1 if FAILS else 0)
