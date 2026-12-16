"""
Offline self-test for the distress contagion map (no internet needed).
Fakes one Chapter 11 company ("Acme Retail") and three filings that mention it: a supplier for
whom it is 14% of revenue, a REIT where it is a big tenant, and a rival. Checks that each one is
read into the right channel and lands in the report.   Run:  python examples/test_contagion.py
"""
import os
import sys
import tempfile
from pathlib import Path

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from altdata import edgar as E  # noqa: E402
from altdata import supplychain as S  # noqa: E402
import contagion as C  # noqa: E402

S._TICKERS = [("ACMEQ", 111, "Acme Retail Holdings, Inc."), ("WIDG", 222, "Widget Makers Corp"),
              ("MALL", 333, "Mall Properties REIT Inc"), ("RIVL", 444, "Rival Stores Inc"),
              ("BDCX", 555, "Example Capital BDC Inc")]

DOCS = {
    "https://www.sec.gov/Archives/edgar/data/222/1/widg-10k.htm":
        "<html><body><ix:header>hidden facts Acme Retail</ix:header><p>Our business.</p><p>Sales to Acme Retail "
        "accounted for approximately 14% of our net sales in fiscal 2025 and 22% of accounts receivable.</p>"
        "<p>We issued 7.5% Senior Notes due 2030.</p><p>Ms. Smith previously served as Vice President of Finance at "
        "Acme Retail, where she ran the customer service division.</p></body></html>",
    "https://www.sec.gov/Archives/edgar/data/333/1/mall-10k.htm":
        "<html><body><p>Our largest tenants include Acme Retail, which represented 6.1% of annualized base "
        "rent as of December 31, 2025.</p></body></html>",
    "https://www.sec.gov/Archives/edgar/data/444/1/rivl-10q.htm":
        "<html><body><p>We compete with Acme Retail, Target and Walmart for customers.</p></body></html>",
    "https://www.sec.gov/Archives/edgar/data/555/1/bdcx-10q.htm":
        "<html><body><table><tr><td>Acme Retail Holdings</td><td>First lien term loan</td><td>S+</td><td>5.00</td>"
        "<td>%</td><td>11/2029</td><td>12,500</td><td>12,300</td><td>9,225</td><td>2.1</td><td>%</td></tr></table></body></html>",
}


def fake_fts(query, forms=None, start=None, max_hits=300, **kw):
    assert '"Acme Retail"' in query, query
    rows = []
    for url in DOCS:
        cik = int(url.split("/data/")[1].split("/")[0])
        rows.append({"company": S._TICKERS[[t[1] for t in S._TICKERS].index(cik)][2] + f" (CIK {cik})",
                     "cik": cik, "form": "10-Q" if "10q" in url else "10-K", "filed": pd.Timestamp("2026-11-01"),
                     "period": None, "file": url.rsplit("/", 1)[1], "exhibit": False, "url": url})
    # the debtor's own filing must be dropped
    rows.append({"company": "Acme Retail Holdings, Inc.", "cik": 111, "form": "10-K", "filed": pd.Timestamp("2026-10-01"),
                 "period": None, "file": "own.htm", "exhibit": False, "url": "https://x/own.htm"})
    return pd.DataFrame(rows)


E.full_text_search = fake_fts
S.fetch_html = lambda url: DOCS[url]

tmp = Path(tempfile.mkdtemp())
(tmp / "warroom").mkdir()
pd.DataFrame([{"key": "acme retail", "slug": "acme", "name": "Acme Retail Holdings", "ticker": "ACMEQ",
               "cik": 111, "stage": "ch11", "size_usd": 9e8}]).to_csv(tmp / "warroom" / "cases.csv", index=False)
C.DATA = tmp
C.OUT = tmp / "contagion"
C.load_cfg = lambda *a, **k: {"max_names": 5, "docs_per_name": 10}

md = C.run()
print(md)

m = pd.read_csv(C.OUT / "mentions.csv")
best = C.best_rows(m).set_index("exposed_ticker")
assert best.loc["WIDG", "channel"] == "Customer" and float(best.loc["WIDG", "pct"]) == 14.0, best.loc["WIDG"]
assert best.loc["MALL", "channel"] == "Tenant" and float(best.loc["MALL", "pct"]) == 6.1, best.loc["MALL"]
assert best.loc["RIVL", "channel"] == "Competitor", best.loc["RIVL"]
assert best.loc["BDCX", "channel"] == "Lender" and str(best.loc["BDCX", "big"]) == "True", best.loc["BDCX"]
assert "marked at 75% of cost" in best.loc["BDCX", "exposure"] and float(best.loc["BDCX", "pct"]) == 2.1, best.loc["BDCX"]
assert not m["evidence"].str.contains("Vice President").any(), "career mentions must be dropped"
# one-word names must look like a company name ('Kingsway Corp'), not a ship or a mine
assert C.phrase_regex("Kingsway", strict=True).search("the STI Kingsway vessel") is None
assert C.phrase_regex("Kingsway", strict=True).search("loans to Kingsway Financial Corp.") is None
assert C.phrase_regex("Kingsway", strict=True).search("sales to Kingsway Corp. were 12%")
assert "ACMEQ" not in best.index, "the debtor's own filing should be skipped"
assert "| Widget Makers Corp | WIDG | Customer | 14% of revenue; 22% of receivables | ★ Yes |" in md
assert "## Possible winners" in md and "Rival Stores" in md
assert "NEW Customer: Widget Makers Corp (WIDG)" in md
assert "503(b)(9)" in md
assert "hidden facts" not in md

# second run: nothing new, filings not re-read
S.fetch_html = lambda url: (_ for _ in ()).throw(AssertionError("should use the cache"))
md2 = C.run()
assert "Nothing new since last week" in md2 and "Widget Makers Corp" in md2
print("\nOK: contagion map self-test passed", file=sys.stderr)
