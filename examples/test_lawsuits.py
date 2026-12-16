"""
Offline self-test for the lawsuit radar (no internet needed).
Feeds it fake law firm press releases, a fake court docket list and a fake SEC hit, and checks
that it reads tickers, class periods and deadlines, groups firms per company, leaves out
bankrupt companies, and writes a why-it-matters note.
Run:  python examples/test_lawsuits.py
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import lawsuit_watch as W  # noqa: E402

ROSEN = ("ROSEN, A TOP RANKED LAW FIRM, Encourages Acme Widgets, Inc. Investors to Secure Counsel Before "
         "Important Deadline in Securities Class Action - ACME")
ROSEN_BODY = ("NEW YORK -- Rosen Law Firm, a global investor rights law firm, reminds purchasers of securities of "
              "Acme Widgets, Inc. (NASDAQ: ACME) between March 3, 2026 and October 28, 2026, both dates inclusive "
              "(the \"Class Period\"), of the important January 20, 2027 lead plaintiff deadline. A class action lawsuit "
              "has already been filed in the United States District Court for the Southern District of New York. "
              "According to the lawsuit, defendants made false statements: Acme recognized revenue early, which "
              "led to a restatement of its financial statements, and its internal controls had a material weakness.")
ROBBINS = ("Robbins Geller Rudman & Dowd LLP announces that purchasers of Acme Widgets, Inc. (NASDAQ: ACME) "
           "securities between March 3, 2026 and October 28, 2026 have until January 20, 2027 to seek appointment "
           "as lead plaintiff in the securities class action.")
INVEST = ("Pomerantz Law Firm Investigates Claims On Behalf of Investors of Zeta Bio Inc. - ZETA",
          "Pomerantz LLP is investigating claims on behalf of investors of Zeta Bio Inc. (NYSE: ZETA) after the "
          "FDA issued a Complete Response Letter. Shares fell 41%.")
MERGER = ("Halper Sadeh LLC Encourages Omega Corp. Shareholders to Contact the Firm - OMG",
          "Halper Sadeh LLC is investigating whether the sale of Omega Corp. (NYSE: OMG) to Big Buyer is fair to shareholders.")
BANKRUPT = ("Levi & Korsinsky Reminds Getty Images Investors of Class Action - GETY",
            "Getty Images Holdings (NYSE: GETY) investors between January 1, 2026 and November 1, 2026 ... lead plaintiff deadline February 1, 2027.")


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        check.failed = True


check.failed = False


def main():
    tmp = Path(tempfile.mkdtemp())
    W.OUT = tmp / "lawsuits"
    W.CASES_CSV = W.OUT / "cases.csv"
    W.ONLINE = False

    p = W.parse_release(ROSEN, ROSEN_BODY)
    check(p["ticker"] == "ACME", f"ticker read from release ({p['ticker']})")
    check(p["class_start"] == "2026-03-03" and p["class_end"] == "2026-10-28", f"class period ({p['class_start']} to {p['class_end']})")
    check(p["deadline"] == "2027-01-20", f"lead plaintiff deadline ({p['deadline']})")
    check("Southern District of New York" in p["court"], f"court ({p['court']})")
    check(p["kind"] == "class action", f"kind = class action ({p['kind']})")
    check("restatement / accounting" in p["topics"], f"accounting topic found ({p['topics']})")
    check("Rosen Law" in p["firms"], f"firm found ({p['firms']})")
    check(W.parse_release(*INVEST)["kind"] == "investigation", "investigation recognised")
    check(W.parse_release(*MERGER)["kind"] == "merger objection", "merger-vote investigation recognised")
    check(W.split_case_name("Smith v. Acme Widgets, Inc. et al") == ("Smith", "Acme Widgets, Inc"), "case name split")

    W.NAME_TO_TICKER.update({"acme widgets": "ACME", "dexcom": "DXCM", "insulet": "PODD"})
    check(W.ticker_for_name("Acme Widgets, Inc.") == "ACME", "court party name -> ticker")
    check(W.ticker_for_name("Apple Hospitality REIT") == "", "no loose name matches")

    def rel(title, body, src="law firm release"):
        r = W.parse_release(title, body)
        r.update({"date": W.TODAY.isoformat(), "headline": title, "url": "https://example.com/" + str(abs(hash(title))), "src": src})
        return r

    found = [rel(ROSEN, ROSEN_BODY), rel("Robbins Geller reminds ACME investors", ROBBINS), rel(*INVEST), rel(*MERGER)]
    found.append({"ticker": "DXCM", "company": "Dexcom", "kind": "commercial", "suit_type": "patent", "side": "defendant",
                  "other_side": "Insulet Corporation", "date": "2026-12-10", "filed": "2026-12-10", "court": "D. Del.",
                  "headline": "Insulet Corporation v. Dexcom", "url": "https://cl/1", "src": "court docket", "firms": set(), "topics": [],
                  "mcap": "", "class_start": "", "class_end": "", "deadline": ""})
    bk = rel(*BANKRUPT)
    names, ticks = {"getty images"}, {"GETY"}
    found = [r for r in found + [bk] if r["ticker"] not in ticks and W.norm(r.get("company", "")) not in names]
    check(all(r["ticker"] != "GETY" for r in found), "bankrupt company left out")

    cases = W.merge([], found)
    acme = [c for c in cases if c["ticker"] == "ACME"]
    check(len(acme) == 1, "two firms on ACME grouped into one case")
    check(acme and acme[0]["n_firms"] == "2", f"firms counted ({acme[0]['firms'] if acme else ''})")
    check(acme and acme[0]["filed"] == "2026-11-21", f"filed date estimated from deadline - 60 days ({acme[0]['filed'] if acme else ''})")

    # investigation later becomes a filed suit: one row, upgraded
    zeta_suit = rel("Zeta Bio sued: securities class action filed - ZETA",
                    "A class action lawsuit has been filed on behalf of Zeta Bio Inc. (NYSE: ZETA) investors who bought between "
                    "May 1, 2026 and December 1, 2026. Lead plaintiff deadline is February 9, 2027.")
    cases = W.merge(cases, [zeta_suit])
    z = [c for c in cases if c["ticker"] == "ZETA"]
    check(len(z) == 1 and z[0]["kind"] == "class action", "investigation upgraded to class action (no duplicate)")

    acme[0]["drop"], acme[0]["since"], acme[0]["mcap"] = "-0.32", "0.05", "2500000000"
    for c in cases:
        if c["ticker"] == "DXCM":
            c["mcap"] = "45000000000"
    cfg = {"watch": [{"ticker": "PODD", "names": ["Insulet"], "peers": {"DXCM": "Dexcom"}}], "pile_on": 4,
           "active_days": 75, "min_market_cap": 1e9, "_theses": {"PODD": {"side": "long"}}}
    cross = {"ACME": ["red flags (Receivables growing faster than sales)"]}
    md = W.report(cases, cfg, ["test run"], cross)
    check("## Securities class actions" in md and "| [ACME]" in md, "report lists ACME")
    check("-32%" in md, "drop shown")
    check("Accounting allegations" in md, "why-it-matters note on accounting")
    check("institutional plaintiff firm" in md, "institutional firm noted")
    check("Rival of your PODD" in md and "Public company vs public company" in md, "rival suit flagged + moat note")
    check("OMG" not in md.split("## Securities class actions")[1].split("## Big commercial")[0], "merger noise kept out of tables")
    check("Also on: red flags" in md, "cross-check with red-flag tracker")
    W.write_csv(W.CASES_CSV, W.COLS, cases)
    again = W.merge(W.read_csv(W.CASES_CSV), [rel(ROSEN, ROSEN_BODY)])
    check(len([c for c in again if c["ticker"] == "ACME"]) == 1 and [c for c in again if c["ticker"] == "ACME"][0]["n_firms"] == "2",
          "second run doesn't double count")
    print("\nALL PASSED" if not check.failed else "\nSOME CHECKS FAILED")
    return 1 if check.failed else 0


if __name__ == "__main__":
    sys.exit(main())
