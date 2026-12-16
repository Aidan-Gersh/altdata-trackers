"""
Offline check for the deal tracker (deals.py): press-release reading (summary, value, price,
DIP size, court, case website, advisors) and the report, with made-up press releases.
No internet needed. Run from the repo folder:  python examples/test_deals.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd
import yaml
import deals as D

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
cfg = yaml.safe_load(open(os.path.join(ROOT, "deals.yaml")))
FIRMS = cfg["advisor_firms"]
TMETA = {t["id"]: t for t in cfg["deal_types"]}

MA = ("NEW YORK, Dec. 8, 2026 /PRNewswire/ -- Acme Corp. (NYSE: ACME) and Widget Holdings, Inc. "
      "(NASDAQ: WDGT) today announced that they have entered into a definitive agreement under which "
      "Acme will acquire Widget for $52.50 per share in cash, representing a transaction valued at "
      "approximately $12.4 billion, including net debt. The deal is expected to generate $300 million "
      "of annual cost synergies. Widget generated revenue of $40 billion last year. "
      "Advisors Goldman Sachs & Co. LLC is serving as exclusive financial advisor to Acme and "
      "Wachtell, Lipton, Rosen & Katz is serving as legal counsel to Acme. J.P. Morgan Securities LLC "
      "is serving as financial advisor to Widget, and Skadden, Arps, Slate, Meagher & Flom LLP is "
      "serving as legal counsel. Forward-looking statements: This release contains forward-looking "
      "statements and Goldman Sachs makes no assurance.")

RX = ("HOUSTON, Dec. 9, 2026 (BUSINESS WIRE) -- Drillco Energy, Inc. (\"Drillco\" or the \"Company\") "
      "today announced that it and certain of its subsidiaries have filed voluntary petitions under "
      "Chapter 11 of the United States Bankruptcy Code in the United States Bankruptcy Court for the "
      "Southern District of Texas. The Company has entered into a Restructuring Support Agreement with "
      "holders of over 80% of its first lien term loan. The Company has received a commitment for $250 "
      "million in debtor-in-possession (\"DIP\") financing from its existing lenders. Kirkland & Ellis "
      "LLP is serving as legal counsel, Evercore is serving as investment banker, and Alvarez & Marsal "
      "is serving as restructuring advisor to the Company. Davis Polk & Wardwell LLP and PJT Partners "
      "are advising the ad hoc group of first lien lenders. Kroll Restructuring Administration LLC is "
      "the claims agent; court filings are available at https://restructuring.ra.kroll.com/drillco. "
      "Smallville Capital Partners LLC is acting as co-financial advisor to the Company.")

# ---- sentences / summary ----
s = D.sentences(MA)
assert any("J.P. Morgan Securities LLC" in x for x in s), "J.P. must not split a sentence"
summ = D.summary_line(s, "Acme")
assert summ.startswith("Acme Corp."), summ
assert "/PRNewswire/" not in summ

# ---- value and price ----
assert D.deal_value(s) == 12.4e9, D.deal_value(s)          # not $40B revenue, not $300M synergies
assert D.per_share(s) == "$52.50/sh all-cash", D.per_share(s)

# ---- advisors (M&A) ----
cr = D.advisor_credits(s, FIRMS)
got = {(f, r, c) for f, r, c, _ in cr}
assert ("Goldman Sachs", "financial", "Acme") in got, got
assert ("Wachtell Lipton", "legal", "Acme") in got, got
assert ("J.P. Morgan", "financial", "Widget") in got, got
assert any(f == "Skadden" and r == "legal" for f, r, c in got), got
assert not any("forward" in x.lower() for *_, x in cr), "forward-looking boilerplate must be ignored"

# ---- RX ----
s2 = D.sentences(RX)
assert D.court(RX) == "Southern District of Texas", D.court(RX)
assert D.case_site(RX) == "https://restructuring.ra.kroll.com/drillco", D.case_site(RX)
assert D.dip_size(s2) == 250e6, D.dip_size(s2)
cr2 = D.advisor_credits(s2, FIRMS)
got2 = {(f, r) for f, r, c, _ in cr2}
for want in [("Kirkland & Ellis", "legal"), ("Evercore", "financial"), ("Alvarez & Marsal", "restructuring"),
             ("Kroll", "claims agent"), ("Smallville Capital Partners LLC", "financial")]:
    assert want in got2, (want, got2)
assert any(f in ("Davis Polk", "PJT Partners") for f, r in got2), got2

# ---- messy firm names ----
odd = D.sentences("Advisors Gray Reed LLP is serving as restructuring counsel to the Company. "
                  "Goldman Sachs is serving as financial advisor to BILL, and BILL, Fenwick & West LLP is "
                  "serving as legal counsel. Jefferies is advising the Committee. Jefferies LLC is acting "
                  "as financial advisor.")
names = {f: r for f, r, c, _ in D.advisor_credits(odd, FIRMS)}
assert "Gray Reed LLP" in names and names["Gray Reed LLP"] == "restructuring", names
assert "Fenwick & West LLP" in names, names
assert names.get("Jefferies") == "financial", names       # specific role wins over "advisor"
assert not D.summary_line(D.sentences("SC 13E3 1 x.htm UNITED STATES SECURITIES AND EXCHANGE COMMISSION "
                                      "WASHINGTON, D.C. 20549 SCHEDULE 13E-3 TRANSACTION STATEMENT filed today."), "X")

# ---- report ----
rows = [
    dict(accession="0001-26-000001", cik=1, company="Drillco Energy, Inc.", filed="2026-12-09", form="8-K",
         group="rx", deal_types="ch11_filing,rsa,dip", ticker="", exchange="", public_float=None,
         liabilities=3.1e9, summary=D.summary_line(s2, "Drillco"), value_usd=None, per_share="",
         dip_usd=250e6, court="Southern District of Texas", case_site="https://restructuring.ra.kroll.com/drillco",
         advisors="; ".join(f"{f} ({r}{', to ' + c if c else ''})" for f, r, c, _ in cr2),
         press_release="https://www.sec.gov/x", first_seen="2026-12-14"),
    dict(accession="0001-26-000002", cik=2, company="Widget Holdings, Inc.", filed="2026-12-08", form="8-K",
         group="ma", deal_types="merger_agreement", ticker="WDGT", exchange="Nasdaq", public_float=9e9,
         liabilities=2e9, summary=summ, value_usd=12.4e9, per_share="$52.50/sh all-cash", dip_usd=None,
         court="", case_site="", advisors="Goldman Sachs (financial, to Acme)", press_release="https://www.sec.gov/y",
         first_seen="2026-12-14"),
]
df = pd.DataFrame(rows, columns=D.DEAL_COLS)
credits = pd.DataFrame([{"date": "2026-12-09", "firm": f, "role": r, "client": c, "group": "rx",
                         "company": "Drillco Energy, Inc.", "deal_types": "ch11_filing", "accession": "0001-26-000001",
                         "sentence": x} for f, r, c, x in cr2])
md = D.report(df, credits, TMETA, [("ch11_filing", "PASS", "1 filings")], "2026-12-06", "2026-12-14",
              cfg["settings"], {1: "2026-11-20"})
assert "## Restructuring deals this week" in md and "Drillco" in md
assert "on distress watch since 2026-11-20" in md
assert "## Big M&A this week ($1.0B+)" in md and "$12.4B" in md
assert "Kirkland & Ellis" in md and "Southern District of Texas" in md
# empty week must not crash
md0 = D.report(pd.DataFrame(columns=D.DEAL_COLS), pd.DataFrame(), TMETA, [], "2026-12-06", "2026-12-14",
               cfg["settings"], {})
assert "_None this week._" in md0
print(md)
print("\nALL DEAL TRACKER CHECKS PASSED")
