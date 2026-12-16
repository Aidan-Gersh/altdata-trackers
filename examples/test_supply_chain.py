"""
Offline self-test for the supply chain map (no internet needed).
Fakes two years of 10-Ks for a made-up coconut water company and checks that the report
finds Costco's share of sales going up, a new supplier, a dropped competitor and a new
company naming it.   Run:  python examples/test_supply_chain.py
"""
import os
import sys
import tempfile

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from altdata import supplychain as S  # noqa: E402
import supply_chain_watch as W  # noqa: E402

S._TICKERS = [("COST", 909832, "COSTCO WHOLESALE CORP /NEW"), ("WMT", 104169, "Walmart Inc."),
              ("PEP", 77476, "PEPSICO INC"), ("KO", 21344, "COCA COLA CO"), ("COCO", 1482981, "Vita Coco Company, Inc."),
              ("CELH", 1341766, "Celsius Holdings, Inc."), ("TGT", 27419, "TARGET CORP")]


def ten_k(year, costco_pct, prior_pct, supplier, competitors):
    ctx = lambda cid, y: (f'<xbrli:context id="{cid}"><xbrli:entity><xbrli:segment>'
                          '<xbrldi:explicitMember dimension="srt:MajorCustomersAxis">coco:CostcoMember</xbrldi:explicitMember>'
                          '<xbrldi:explicitMember dimension="us-gaap:ConcentrationRiskBenchmarkAxis">us-gaap:RevenueFromContractWithCustomerProductAndServiceBenchmarkMember</xbrldi:explicitMember>'
                          '<xbrldi:explicitMember dimension="us-gaap:ConcentrationRiskByTypeAxis">us-gaap:CustomerConcentrationRiskMember</xbrldi:explicitMember>'
                          f'</xbrli:segment></xbrli:entity><xbrli:period><xbrli:startDate>{y}-01-01</xbrli:startDate>'
                          f'<xbrli:endDate>{y}-12-31</xbrli:endDate></xbrli:period></xbrli:context>')
    return f"""<html><body><div style="display:none"><ix:header><ix:resources>{ctx('c1', year)}{ctx('c0', year - 1)}
    </ix:resources></ix:header></div>
    <p>Item 1. Business</p>
    <p>Our largest customer, Costco Wholesale Corporation, accounted for
    <ix:nonFraction name="us-gaap:ConcentrationRiskPercentage1" contextRef="c1" scale="-2">{costco_pct}</ix:nonFraction>% and
    <ix:nonFraction name="us-gaap:ConcentrationRiskPercentage1" contextRef="c0" scale="-2">{prior_pct}</ix:nonFraction>% of our net sales in {year} and {year - 1}, respectively.</p>
    <p>We sell our products to club stores and mass retailers, including Walmart and Target, across the country.</p>
    <p>We compete with large beverage companies such as {competitors} in the coconut water category.</p>
    <p>Our coconut water is produced by third-party co-packers, including {supplier}, under supply agreements that renew annually.</p>
    </body></html>"""


DOCS = {
    "a1": ten_k(2025, 21, 19, "Thai Agri Foods", "PepsiCo, The Coca-Cola Company and Harmless Harvest"),
    "a0": ten_k(2024, 19, 18, "Siam Coco Packers", "PepsiCo, The Coca-Cola Company, Harmless Harvest and Zico Beverages"),
}


def fake_filings(ticker, n_10k=3, n_10q=3):
    return pd.DataFrame([
        {"form": "10-K", "filed": "2026-02-27", "period": "2025-12-31", "accession": "a1", "url": "a1"},
        {"form": "10-K", "filed": "2025-02-28", "period": "2024-12-31", "accession": "a0", "url": "a0"}])


RUN_NO = {"n": 0}


def fake_named_by(phrase, own_cik=None, days=400, forms=None, index=None):
    rows = [{"cik": "909832", "company": "COSTCO WHOLESALE CORP", "filings": 2, "last_filed": "2026-10-01",
             "forms": "10-K", "in_exhibit": False, "url": "https://example.com/1", "ticker": "COST"}]
    if RUN_NO["n"] > 0:
        rows.append({"cik": "1341766", "company": "Celsius Holdings, Inc.", "filings": 1, "last_filed": "2026-12-01",
                     "forms": "8-K", "in_exhibit": True, "url": "https://example.com/2", "ticker": "CELH"})
    return pd.DataFrame(rows)


S.periodic_filings = fake_filings
S.fetch_html = lambda url: DOCS[url]
S.named_by = fake_named_by

with tempfile.TemporaryDirectory() as tmp:
    for run in range(2):
        RUN_NO["n"] = run
        W.RUN = pd.Timestamp("2026-12-07").date() + pd.Timedelta(days=7 * run)
        sys.argv = ["supply_chain_watch.py", "--only", "COCO", "--out", tmp]
        W.main()
    rep = open(os.path.join(tmp, "COCO.md")).read()
    latest = open(os.path.join(tmp, "LATEST.md")).read()
    checks = {
        "Costco concentration 19 -> 21": "19% -> 21%" in rep,
        "full evidence sentence": "21% and 19% of our net sales in 2025 and 2024, respectively." in rep,
        "Costco annual history": "2024: 19%, 2025: 21%" in rep,
        "customers Walmart/Target": "| Walmart | WMT |" in rep and "| Target | TGT |" in rep,
        "competitor PepsiCo listed": "| PepsiCo | PEP |" in rep,
        "unlisted competitor Harmless Harvest": "Harmless Harvest" in rep,
        "new supplier Thai Agri Foods": "New supplier in the 2026-02-27 10-K vs 2025-02-28: **Thai Agri Foods**" in rep,
        "dropped competitor Zico": "Zico" in rep and "No longer named as competitor" in rep,
        "new filer Celsius": "Newly naming COCO in its filings: **Celsius Holdings, Inc.** (CELH)" in rep,
        "own name not a counterparty": "| Vita Coco |" not in rep,
        "summary date line": latest.splitlines()[0].startswith("# Supply chain map: 20"),
        "summary biggest customer": "| COCO | Costco" in latest,
    }
    bad = [k for k, v in checks.items() if not v]
    print(rep)
    print("\n".join(f"{'OK ' if v else 'FAIL'} {k}" for k, v in checks.items()))
    if bad:
        sys.exit(1)
