"""
Offline check for the LME tracker (lme_watch.py): labelling made-up filings and headlines by LME
type, pulling company names out of headlines, and building the report. No internet needed.
Run from the repo folder:  python examples/test_lme.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd
import yaml
import lme_watch as L

UPTIER = ("Acme Holdings today announced that it has entered into a transaction support agreement with an ad hoc group "
          "of lenders holding 75% of its first lien term loans. Participating lenders will exchange their existing loans "
          "for new super-priority second-out term loans, and provide $250 million of new money first-out term loans. "
          "The transaction improves liquidity and extends the maturity runway.")
DROPDOWN = ("Widget Corp. designated its brand subsidiary as an unrestricted subsidiary and transferred its intellectual "
            "property and trademarks to the new subsidiary, which raised $400 million of new notes. The drop-down "
            "transaction provides liquidity to address near-term maturities.")
DOUBLE = ("FinCo will issue $1.1 billion of new notes, guaranteed by the parent, and lend the proceeds to the parent under "
          "an intercompany loan pledged as collateral, a double-dip structure that improves liquidity.")
NOISE = ("The Company commenced a registered exchange offer for its outstanding notes pursuant to the registration rights "
         "agreement, offering to exchange them for registered notes with identical terms.")
HEALTHY = "BigCo announced the early results of its cash tender offers to purchase any and all of its 4.5% notes due 2030."


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        check.failed += 1


check.failed = 0

r, p, h = L.classify(UPTIER)
check("uptier labelled", p == "uptier" and h["uptier"] >= 3)
check("uptier is distressed", bool(L.DISTRESS.search(UPTIER)))
r, p, h = L.classify(DROPDOWN)
check("drop-down labelled", p == "dropdown")
r, p, h = L.classify(DOUBLE)
check("double-dip labelled", p == "double_dip")
check("A/B exchange is noise", bool(L.NOISE.search(NOISE)))
check("cash tender is noise", bool(L.NOISE.search(HEALTHY)))
check("money parsed", L.biggest_money(DOUBLE) == 1.1e9)

r, p, h = L.classify("Fitch Downgrades Acme Holdings to 'RD' on Distressed Debt Exchange")
check("rating default call", "default_call" in r)
check("company from rating headline", L.headline_company("Fitch Downgrades Acme Holdings to 'RD' on Distressed Debt Exchange") == "Acme Holdings")
check("company from lender headline", L.headline_company("Brightline lenders weigh uptier deal") == "Brightline")
check("company from sponsor-backed headline", L.headline_company("Apollo-Backed Widget Inc. launches drop-down financing") == "Widget Inc")
check("generic headline has no company", L.headline_company("Lenders brace for more uptier fights in 2027") == "")

BOILER = '"Unrestricted Subsidiary" means any Subsidiary designated by the Borrower. "Excluded Lenders" means lenders.'
r, p, h = L.classify(" ".join(L.clean_text(BOILER.split(". "))))
check("credit agreement definitions ignored", r == [])
DIP = "The DIP lenders will be entitled to superpriority administrative expense claim status in the Chapter 11 cases."
check("DIP superpriority is in-court, not uptier", bool(L.IN_COURT.search(DIP)) and "uptier" not in L.classify(DIP)[0])
check("biology priming ignored", L.classify("Priming and activating T cells") [0] == [])
r, p, h = L.classify("The Amendment introduces provisions restricting the Company's ability to undertake certain liability management transactions")
check("LME blocker spotted", p == "blocker")
check("sovereign skipped", bool(L.SOVEREIGN.search("Fitch Keeps Ethiopia at Restricted Default")))

check("private-company headline named", L.headline_company("Modulaire cross-holder group taps PJT amid drop-down talks") == "Modulaire")
check("adjective stripped", L.headline_company("Competing Modulaire co-ops gain traction as restructuring strategies diverge") == "Modulaire")

sents = ["Acme Holdings today announced a deal.", UPTIER.split(". ")[1] + "."]
ev = L.evidence(sents, {"uptier": ["x"]})
check("evidence sentence picked", "super-priority" in ev)

cfg = yaml.safe_load(open(os.path.join(L.ROOT, "lme.yaml")))
rows = [
    {"key": "sec:1", "date": L.TODAY.isoformat(), "company": "Acme Holdings, Inc.", "ticker": "ACME", "cik": "1",
     "source": "SEC 8-K", "types": "uptier,exchange", "primary": "uptier", "confidence": "high", "size_usd": 250e6,
     "evidence": "Participating lenders will exchange their existing loans for new super-priority second-out term loans.",
     "title": "", "url": "https://www.sec.gov/x"},
    {"key": "news:1", "date": L.TODAY.isoformat(), "company": "Acme Holdings", "ticker": "", "cik": "",
     "source": "rating agency (Fitch)", "types": "default_call", "primary": "default_call", "confidence": "medium",
     "size_usd": "", "evidence": "", "title": "Fitch Downgrades Acme Holdings to 'RD'", "url": "https://x"},
    {"key": "news:2", "date": L.TODAY.isoformat(), "company": "", "ticker": "", "cik": "", "source": "news",
     "types": "uptier", "primary": "uptier", "confidence": "low", "size_usd": "", "evidence": "",
     "title": "Lenders brace for more uptier fights", "url": "https://y"},
]
ev, new = L.merge(L.pd.DataFrame(columns=L.COLS), rows)
md = L.report(ev, new, [("news: x", "PASS", "1")], cfg)
check("report first line has date", md.splitlines()[0].endswith(L.TODAY.isoformat()))
check("report groups Acme once", md.count("### Acme Holdings") == 1)
check("report has interview angle", "Interview angle" in md)
check("report has rating section", "Rating agencies calling an LME a default" in md)
check("report has cheat sheet", "30-second cheat sheet" in md)
print(md[:1500])
sys.exit(1 if check.failed else 0)
