"""
warroom.py: the live restructuring war room.

WHAT IT DOES, in plain words
    Every weekday it looks at everything the other trackers already found (bankruptcy dockets,
    bankruptcy headlines, SEC 8-Ks for Chapter 11 / DIP / RSA / debt exchanges, distressed bond
    prices, rating changes, your newsletters) and works out which BIG distressed situations are
    live right now. For each one it builds a CASE FILE, the way a restructuring analyst would
    before a first meeting:

        1. Snapshot        who, what stage (stressed / LME / RSA / in Chapter 11 / confirmed),
                           court, case website, size
        2. Capital structure  every debt tranche the company tagged in its latest 10-Q/10-K
                           (amount, coupon, maturity), ranked by seniority, with leverage
                           "through" each tranche (debt / EBITDA) and the bond price next to it
        3. Financials      revenue, EBITDA, interest, cash, cash burn, liquidity runway (SEC XBRL)
        4. Bonds           every traded bond (FINRA TRACE) and what the price says about
                           recovery; a market-implied guess at the FULCRUM security
        5. Ratings         Moody's / S&P per bond + rating-action headlines
        6. Timeline        the road to here: going-concern warnings, late filings, CFO exits,
                           auditor changes, forbearances, defaults, the petition, DIP, RSA,
                           docket milestones and headlines, all in date order
        7. Advisors        who advises the company and who advises the creditor groups
        8. Newsletters     every Pari Passu / PETITION / course email that mentions the case
        9. Interview brief a one-page "talk about it cold" sheet: 30-second version, the
                           numbers to memorize, likely interviewer questions, blanks for YOUR
                           view (fill them in before you read the Street's)

    It keeps 2-3 FEATURED cases (the biggest, freshest, best-covered ones), and keeps a case
    featured while it is still moving, so you always have a few live cases you know cold.
    Pin or hide cases in warroom.yaml.

SOURCES (all free, no Claude credits, no API keys)
    Files the other trackers already saved in this repo (nothing is downloaded twice):
        data/deals/deals.csv + advisors.csv, data/distress/signals.csv, data/bankruptcy/docket.csv
        + news.csv, data/bonds/prices.csv + issuers_latest.csv, data/ratings/actions.csv,
        newsletters/CASES.md + newsletters/library/
    Plus, for public companies only: the SEC's free data (data.sec.gov filing history,
    companyfacts XBRL numbers, and the latest 10-Q/10-K document itself for the debt table),
    and Yahoo Finance for the stock price.

OUTPUT (data/warroom/)
    LATEST.md        featured cases + every tracked case (also in the Monday digest email)
    cases/<slug>.md  one case file per tracked case (the deep dive + interview brief)
    captables/       each case's capital structure as a CSV (open in Excel)
    cases.csv        index of every case ever tracked, with stage, size and score
    featured.csv     which cases were featured on which day
    cache/           saved SEC results so nothing is re-downloaded until a new 10-Q/10-K
    reports/         every past LATEST.md

    python warroom.py               # normal run
    python warroom.py --offline     # no internet: build from the saved tracker files only
    python warroom.py --dry-run     # print LATEST.md, save nothing
"""
import argparse
import datetime as dt
import glob
import json
import math
import os
import re
import sys
import time

import pandas as pd
import requests
import yaml

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(DATA, "warroom")
CASES_DIR = os.path.join(OUT, "cases")
CAP_DIR = os.path.join(OUT, "captables")
CACHE = os.path.join(OUT, "cache")
TODAY = dt.date.today()

SESSION = requests.Session()
SEC_OK = True          # flipped off by --offline


# ===========================================================================
# 0. Small helpers
# ===========================================================================
STOP = set("""inc corp corporation llc l l c lp l p ltd limited plc holdings holding hldgs group co company
et al the international intermediate parent topco holdco opco usa us of and sa s a nv n v bv ag se
debtors debtor llp fin finance financing""".split())


def words(name):
    """'The Children's Place, Inc.' -> ['childrens', 'place'] (lower case, no filler words)."""
    s = re.sub(r"[\u2019'`]", "", str(name).lower())
    s = re.sub(r"[^a-z0-9&]+", " ", s)
    return [w for w in s.split() if w not in STOP]


def key(name):
    """Short id used to match the same company across sources (first two real words)."""
    w = words(name)
    return " ".join(w[:2]) if w else str(name).lower().strip()


def slugify(name):
    return re.sub(r"[^a-z0-9]+", "-", key(name)).strip("-")[:40] or "case"


def mentions(name_words, text):
    """True if every word of the company's short name appears as a whole word in text."""
    if not name_words:
        return False
    t = " " + re.sub(r"[^a-z0-9&]+", " ", re.sub(r"[\u2019'`]", "", str(text).lower())) + " "
    if len(name_words) == 1 and len(name_words[0]) < 4:
        return False      # 3-letter names (e.g. "qvc") are matched only through aliases
    return all(f" {w} " in t for w in name_words)


def bond_match(case_words, issuer):
    """FINRA abbreviates issuer names (CSC HLDGS, AZUL SECD FIN). Match word by word, allowing
    an abbreviation to be the start of the full word (SYS ~ systems)."""
    iw = words(issuer)
    if not case_words or not iw:
        return False
    # the first word must match exactly, unless the name has a second word that also matches
    # (otherwise "LIVE NATION" would match "LiveWire")
    if iw[0] != case_words[0] and not (len(case_words) >= 2 and len(iw[0]) >= 3 and case_words[0].startswith(iw[0])):
        return False
    for w in case_words[1:3]:
        if not any(x == w or (len(x) >= 3 and (w.startswith(x) or x.startswith(w))) for x in iw):
            return False
    return True


def nice(name):
    """'COMMUNITY HEALTH SYSTEMS INC' -> 'Community Health Systems'; 'Getty Images Holdings, Inc.' -> 'Getty Images Holdings'."""
    n = str(name).strip()
    if n.isupper() and len(n) > 4:
        n = " ".join(w if len(w) <= 3 and w not in ("INC", "THE", "AND", "LTD", "CO") else w.title() for w in n.split())
    n = re.sub(r",?\s+(Inc\.?|INC\.?|Corp\.?|Corporation|LLC|L\.L\.C\.|Ltd\.?|PLC|plc|Co\.?)$", "", n).strip(" ,")
    return n


def money(x, digits=None):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return ""
    if math.isnan(x):
        return ""
    a = abs(x)
    sign = "-" if x < 0 else ""
    if a >= 1e9:
        return f"{sign}${a / 1e9:.{1 if digits is None else digits}f}bn"
    if a >= 1e6:
        return f"{sign}${a / 1e6:.{0 if digits is None else digits}f}m"
    if a >= 1e3:
        return f"{sign}${a / 1e3:.0f}k"
    return f"{sign}${a:.0f}"


def num(x):
    try:
        v = float(x)
        return None if math.isnan(v) else v
    except (TypeError, ValueError):
        return None


def cell(s, n=120):
    s = re.sub(r"\s+", " ", str(s if s is not None else "")).replace("|", "/").strip()
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def read_csv(path):
    if not os.path.exists(path):
        return pd.DataFrame()
    try:
        return pd.read_csv(path, dtype=str).fillna("")
    except Exception as e:
        print("could not read", path, e)
        return pd.DataFrame()


def days_ago(d):
    try:
        return (TODAY - dt.date.fromisoformat(str(d)[:10])).days
    except ValueError:
        return 9999


def load_cfg():
    p = os.path.join(ROOT, "warroom.yaml")
    cfg = {}
    if os.path.exists(p):
        with open(p) as f:
            cfg = yaml.safe_load(f) or {}
    cfg.setdefault("featured_count", 3)
    cfg.setdefault("case_files", 15)
    cfg.setdefault("sec_deep_dives", 25)
    cfg.setdefault("active_days", 60)
    cfg.setdefault("min_featured_size_usd", 250e6)
    cfg.setdefault("news_min_headlines", 3)
    cfg.setdefault("news_min_size_usd", 100e6)
    cfg.setdefault("min_case_size_usd", 100e6)
    cfg.setdefault("bond_case_min_bonds", 3)
    cfg.setdefault("bond_case_max_median_price", 70)
    for k in ("pin", "hide", "watch"):
        cfg[k] = cfg.get(k) or []
    cfg["aliases"] = cfg.get("aliases") or {}
    return cfg


# ===========================================================================
# 1. SEC access (data.sec.gov + single documents on www.sec.gov work from GitHub runners)
# ===========================================================================
def sec_get(url, as_json=False, tries=3):
    if not SEC_OK:
        return None
    ua = f"altdata-watchers warroom {os.environ.get('ALTDATA_CONTACT', 'student research')}"
    for i in range(tries):
        try:
            r = SESSION.get(url, timeout=60, headers={"User-Agent": ua, "Accept-Encoding": "gzip, deflate"})
            time.sleep(0.15)                      # SEC asks for <= 10 requests per second
            if r.status_code in (429, 500, 502, 503):
                time.sleep(2 * (i + 1))
                continue
            if r.status_code != 200:
                print(f"  SEC {r.status_code}: {url}")
                return None
            return r.json() if as_json else r.text
        except Exception as e:
            print("  SEC error", url, e)
            time.sleep(2)
    return None


_TICKERS = None


def sec_companies():
    """name key -> (cik, ticker, exchange, title) for every SEC-listed company."""
    global _TICKERS
    if _TICKERS is not None:
        return _TICKERS
    _TICKERS = {}
    j = sec_get("https://www.sec.gov/files/company_tickers_exchange.json", as_json=True)
    if j:
        for cik, name, ticker, exch in j.get("data", []):
            k = key(name)
            if k not in _TICKERS or (exch and not _TICKERS[k][2]):
                _TICKERS[k] = (int(cik), ticker, exch or "", name)
    return _TICKERS


def cache_load(name):
    p = os.path.join(CACHE, name)
    if os.path.exists(p):
        try:
            with open(p) as f:
                return json.load(f)
        except Exception:
            pass
    return None


def cache_save(name, obj):
    os.makedirs(CACHE, exist_ok=True)
    with open(os.path.join(CACHE, name), "w") as f:
        json.dump(obj, f, indent=1, default=str)


# ---------------------------------------------------------------------------
# 1a. Filing history -> the "road to here" timeline
# ---------------------------------------------------------------------------
ITEM_MEANING = {
    "1.03": ("Bankruptcy filed (8-K item 1.03)", 5),
    "2.04": ("Debt default / acceleration triggered (8-K item 2.04)", 4),
    "3.01": ("Exchange delisting notice (8-K item 3.01)", 3),
    "4.01": ("Auditor changed (8-K item 4.01)", 3),
    "4.02": ("Past financials can't be relied on (8-K item 4.02)", 4),
    "2.05": ("Layoffs / restructuring charges (8-K item 2.05)", 2),
    "2.06": ("Asset write-down (8-K item 2.06)", 2),
    "1.02": ("Material contract terminated (8-K item 1.02)", 2),
    "5.02": ("Executive or director change (8-K item 5.02)", 1),
}
FORM_MEANING = {
    "NT 10-K": ("Late annual report (NT 10-K)", 4),
    "NT 10-Q": ("Late quarterly report (NT 10-Q)", 3),
    "25-NSE": ("Stock delisted from the exchange (Form 25)", 3),
    "15-12B": ("Deregistered with the SEC (Form 15)", 2),
    "15-12G": ("Deregistered with the SEC (Form 15)", 2),
    "SC 13D": ("Someone filed a 13D (5%+ stake with intent)", 2),
    "SCHEDULE 13D": ("Someone filed a 13D (5%+ stake with intent)", 2),
    "SC TO-I": ("Company tender / exchange offer (SC TO-I)", 2),
    "T-3": ("Exchange-offer indenture qualified (Form T-3): a debt swap", 3),
}


def filing_history(cik):
    """The company's filings from data.sec.gov: timeline events + latest 10-Q/10-K + profile."""
    j = sec_get(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json", as_json=True)
    if not j:
        return None
    r = j.get("filings", {}).get("recent", {})
    n = len(r.get("form", []))
    events, periodic = [], None
    start = (TODAY - dt.timedelta(days=730)).isoformat()
    first_bk = None
    for i in range(n):
        form, filed = r["form"][i], r["filingDate"][i]
        if filed < start:
            continue
        acc, doc = r["accessionNumber"][i], r["primaryDocument"][i]
        url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc.replace('-', '')}/{doc}"
        if form in ("10-Q", "10-K", "20-F", "40-F", "10-KT") and periodic is None and r.get("isInlineXBRL", [1] * n)[i]:
            periodic = {"form": form, "filed": filed, "accession": acc, "doc": doc, "url": url,
                        "period": r.get("reportDate", [""] * n)[i]}
        if form in FORM_MEANING:
            what, w = FORM_MEANING[form]
            events.append({"date": filed, "what": what, "weight": w, "source": "SEC", "link": url})
        if form.startswith("8-K"):
            items = [x.strip() for x in str(r.get("items", [""] * n)[i]).split(",") if x.strip()]
            for it in items:
                if it in ITEM_MEANING:
                    what, w = ITEM_MEANING[it]
                    events.append({"date": filed, "what": what, "weight": w, "source": "SEC 8-K", "link": url})
                    if it == "1.03":
                        first_bk = min(first_bk or filed, filed)
            if "1.01" in items:
                events.append({"date": filed, "what": "Material agreement signed (8-K item 1.01)", "weight": 1,
                               "source": "SEC 8-K", "link": url, "_101": True})
    # material agreements are everyday noise, so keep them only in the 90 days around a bankruptcy
    # filing or in the last 90 days (forbearances, RSAs, DIP loans, exchange agreements)
    keep = []
    for e in events:
        if e.pop("_101", False):
            near_bk = first_bk and abs((dt.date.fromisoformat(e["date"]) - dt.date.fromisoformat(first_bk)).days) <= 90
            if not (near_bk or days_ago(e["date"]) <= 90):
                continue
        keep.append(e)
    profile = {"name": j.get("name", ""), "sic": j.get("sicDescription", ""), "tickers": j.get("tickers", []),
               "exchanges": j.get("exchanges", []), "state": j.get("stateOfIncorporation", ""),
               "fiscal_year_end": j.get("fiscalYearEnd", "")}
    return {"events": keep, "periodic": periodic, "profile": profile}


# ---------------------------------------------------------------------------
# 1b. Financial totals from XBRL companyfacts (TTM revenue / EBITDA / interest, cash, debt)
# ---------------------------------------------------------------------------
CONCEPTS = {
    "revenue": ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
                "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet"],
    "op_income": ["OperatingIncomeLoss"],
    "da": ["DepreciationDepletionAndAmortization", "DepreciationAndAmortization",
           "DepreciationAmortizationAndAccretionNet", "Depreciation"],
    "interest": ["InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt", "InterestPaidNet"],
    "cfo": ["NetCashProvidedByUsedInOperatingActivities"],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"],
    "net_income": ["NetIncomeLoss", "ProfitLoss"],
    "impair_all": ["AssetImpairmentCharges", "GoodwillAndIntangibleAssetImpairment", "ImpairmentOfLongLivedAssetsHeldForUse"],
    "impair_gw": ["GoodwillImpairmentLoss"],
    "impair_int": ["ImpairmentOfIntangibleAssetsExcludingGoodwill", "ImpairmentOfIntangibleAssetsIndefinitelivedExcludingGoodwill"],
}
INSTANT = {
    "cash": ["CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", "Cash"],
    "debt": ["LongTermDebt", "DebtLongtermAndShorttermCombinedAmount", "LongTermDebtAndCapitalLeaseObligations",
             "DebtInstrumentCarryingAmount"],
    "debt_nc": ["LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations"],
    "debt_c": ["LongTermDebtCurrent", "DebtCurrent", "LongTermDebtAndCapitalLeaseObligationsCurrent"],
    "liabilities": ["Liabilities"],
    "assets": ["Assets"],
    "lsts": ["LiabilitiesSubjectToCompromise"],
    "equity": ["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"],
}


def _points(facts, concept):
    for tax in ("us-gaap", "ifrs-full"):
        info = facts.get("facts", {}).get(tax, {}).get(concept)
        if info:
            unit = "USD" if "USD" in info["units"] else next(iter(info["units"]))
            return [p for p in info["units"][unit] if p.get("form", "").startswith(("10-", "20-", "40-"))]
    return []


def latest_instant(facts, names):
    best = None
    for c in names:
        for p in _points(facts, c):
            if "start" in p:
                continue
            if best is None or (p["end"], p["filed"]) > (best["end"], best["filed"]):
                best = p
        if best:
            return best["val"], best["end"]
    return None, None


def ttm(facts, names):
    """Trailing-twelve-month value from 10-K/10-Q facts: last full year + this year's YTD - last
    year's YTD (cash-flow items are only reported year-to-date, so this works for both)."""
    for c in names:
        pts = [p for p in _points(facts, c) if "start" in p]
        if not pts:
            continue
        by = {}
        for p in pts:
            k = (p["start"], p["end"])
            if k not in by or p["filed"] > by[k]["filed"]:
                by[k] = p
        rows = []
        for (s, e), p in by.items():
            d = (dt.date.fromisoformat(e) - dt.date.fromisoformat(s)).days
            rows.append((e, s, d, p["val"]))
        rows.sort(reverse=True)
        e, s, d, v = rows[0]
        if 350 <= d <= 380:
            return v, e
        fy = [r for r in rows if 350 <= r[2] <= 380 and r[0] < e]
        if not fy:
            continue
        fy_e, _, _, fy_v = fy[0]
        prior = [r for r in rows if abs(r[2] - d) <= 10 and 350 <= (dt.date.fromisoformat(e) - dt.date.fromisoformat(r[0])).days <= 380]
        if prior:
            return fy_v + v - prior[0][3], e
        return fy_v, fy_e
    return None, None


def financial_totals(cik):
    facts = sec_get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{int(cik):010d}.json", as_json=True)
    if not facts:
        return {}
    t = {}
    for k, names in CONCEPTS.items():
        t[k], t[k + "_end"] = ttm(facts, names)
    for k, names in INSTANT.items():
        t[k], t[k + "_end"] = latest_instant(facts, names)
    sh = facts.get("facts", {}).get("dei", {}).get("EntityCommonStockSharesOutstanding")
    if sh:
        p = max(sh["units"]["shares"], key=lambda p: (p["end"], p["filed"]))
        t["shares"] = p["val"]
    if t.get("debt") is None and (t.get("debt_nc") or t.get("debt_c")):
        t["debt"] = (t.get("debt_nc") or 0) + (t.get("debt_c") or 0)
        t["debt_end"] = t.get("debt_nc_end") or t.get("debt_c_end")
    if t.get("op_income") is not None and t.get("da") is not None:
        # EBITDA adds back write-downs too: an impairment is an accounting charge, not cash
        imp = max(t.get("impair_all") or 0, (t.get("impair_gw") or 0) + (t.get("impair_int") or 0))
        t["impairments"] = imp
        t["ebitda"] = t["op_income"] + t["da"] + imp
    if t.get("cfo") is not None:
        t["fcf"] = t["cfo"] - (t.get("capex") or 0)
    return {k: v for k, v in t.items() if v is not None}


# ---------------------------------------------------------------------------
# 1c. Debt tranches from the latest 10-Q/10-K (inline XBRL inside the document itself)
# ---------------------------------------------------------------------------
DEBT_AXES = re.compile(r"DebtInstrumentAxis|LongtermDebtTypeAxis|LineOfCreditFacilityAxis|ShortTermDebtTypeAxis|"
                       r"CreditFacilityAxis|DebtAxis|NotesAxis|BorrowingsAxis|LoanAxis|FacilityAxis|TermLoanAxis", re.I)
OK_EXTRA_AXES = re.compile(r"FairValueByMeasurementBasisAxis|MeasurementBasisAxis|FairValueByFairValueHierarchyLevelAxis|"
                           r"LegalEntityAxis|ConsolidatedEntitiesAxis|BorrowerAxis|IssuerAxis|SubsidiariesAxis|"
                           r"ConsolidationItemsAxis|DebtInstrumentIssuerAxis", re.I)
ENTITY_AXES = re.compile(r"LegalEntityAxis|ConsolidatedEntitiesAxis|BorrowerAxis|IssuerAxis|SubsidiariesAxis|DebtInstrumentIssuerAxis", re.I)
DEBTISH = re.compile(r"Debt|Notes|Loan|Borrow|LineOfCredit|Convertible|Facility", re.I)
AMOUNT = ["DebtInstrumentCarryingAmount", "LongTermDebt", "LongTermDebtGross", "DebtAndCapitalLeaseObligations",
          "LongTermDebtAndCapitalLeaseObligations", "DebtInstrumentPrincipalOutstanding",
          "SecuredDebt", "UnsecuredDebt", "SeniorNotes", "ConvertibleNotesPayable", "ConvertibleDebt",
          "ConvertibleDebtNoncurrent", "NotesPayable", "LoansPayable", "LineOfCredit", "LongTermLineOfCredit",
          "SecuredLongTermDebt", "UnsecuredLongTermDebt", "OtherLongTermDebt", "DebtorInPossessionFinancingAmountArranged",
          "LongTermDebtNoncurrent", "DebtCurrent", "LongTermDebtCurrent", "ShortTermBorrowings"]
FIELDS = {
    "face_issued": ["DebtInstrumentFaceAmount"],
    "rate": ["DebtInstrumentInterestRateStatedPercentage"],
    "eff_rate": ["DebtInstrumentInterestRateEffectivePercentage"],
    "spread": ["DebtInstrumentBasisSpreadOnVariableRate1"],
    "fair_value": ["LongTermDebtFairValue", "DebtInstrumentFairValue", "ConvertibleDebtFairValueDisclosures"],
    "capacity": ["LineOfCreditFacilityMaximumBorrowingCapacity", "DebtInstrumentMaximumBorrowingCapacity"],
    "available": ["LineOfCreditFacilityRemainingBorrowingCapacity"],
    "conv_price": ["DebtInstrumentConvertibleConversionPrice1"],
    "unamortized": ["DebtInstrumentUnamortizedDiscountPremiumAndDebtIssuanceCostsNet", "DebtInstrumentUnamortizedDiscount"],
}
CTX_RE = re.compile(r"<(?:\w+:)?context\b[^>]*?\bid=\"([^\"]+)\"[^>]*>(.*?)</(?:\w+:)?context>", re.S | re.I)
MEM_RE = re.compile(r"<(?:\w+:)?explicitMember[^>]*dimension=\"([^\"]+)\"[^>]*>\s*([^<\s]+)\s*<", re.I)
TYPED_RE = re.compile(r"<(?:\w+:)?typedMember[^>]*dimension=\"([^\"]+)\"", re.I)
DATE_RE = re.compile(r"<(?:\w+:)?(instant|endDate)>\s*([\d-]{10})\s*<", re.I)
FACT_RE = re.compile(r"<ix:(nonFraction|nonNumeric)\b([^>]*)>(.*?)</ix:\1>", re.S | re.I)
ATTR_RE = re.compile(r"([\w:\-]+)=\"([^\"]*)\"")


def parse_contexts(html):
    ctx = {}
    for cid, body in CTX_RE.findall(html):
        dims = MEM_RE.findall(body)
        if TYPED_RE.search(body):
            dims.append(("typed", "typed"))
        dates = DATE_RE.findall(body)
        ctx[cid] = {"dims": dims, "date": max(d for _, d in dates) if dates else ""}
    return ctx


def fact_value(attrs, inner):
    text = re.sub(r"<[^>]+>", "", inner).strip()
    fmt = attrs.get("format", "")
    if "zero" in fmt or text in ("-", "—", "–", ""):
        v = 0.0
    else:
        t = text.replace(",", "").replace(" ", "")
        if "numcommadecimal" in fmt.replace("-", ""):
            t = text.replace(".", "").replace(" ", "").replace(",", ".")
        try:
            v = float(re.sub(r"[^\d.]", "", t) or "nan")
        except ValueError:
            return None
    v *= 10 ** int(attrs.get("scale", "0") or 0)
    if attrs.get("sign") == "-":
        v = -v
    return v


def humanize_member(m):
    """us-gaap:SeniorNotesDue2029Member -> 'Senior Notes Due 2029' (used when no label file)."""
    m = m.split(":")[-1]
    m = re.sub(r"Member$", "", m)
    m = re.sub(r"(?<=[a-z])(?=[A-Z0-9])|(?<=[0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", m)
    m = re.sub(r"\bPercent\b", "%", m)
    return m.strip()


def member_labels(cik, accession):
    """Human labels for the company's own XBRL members ('7.875% Senior Notes due 2029')."""
    folder = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}/"
    idx = sec_get(folder + "index.json", as_json=True)
    if not idx:
        return {}
    names = [i["name"] for i in idx.get("directory", {}).get("item", [])]
    lab = [n for n in names if n.endswith("_lab.xml")] or [n for n in names if n.endswith(".xsd")]
    if not lab:
        return {}
    x = sec_get(folder + lab[0])
    if not x:
        return {}
    locs = {m.group(2): m.group(1) for m in re.finditer(
        r"<(?:\w+:)?loc\b[^>]*xlink:href=\"[^\"#]*#([^\"]+)\"[^>]*xlink:label=\"([^\"]+)\"", x)}
    locs.update({m.group(1): m.group(2) for m in re.finditer(
        r"<(?:\w+:)?loc\b[^>]*xlink:label=\"([^\"]+)\"[^>]*xlink:href=\"[^\"#]*#([^\"]+)\"", x)})
    arcs = {}
    for m in re.finditer(r"<(?:\w+:)?labelArc\b([^>]*)/?>", x):
        a = dict(ATTR_RE.findall(m.group(1)))
        if a.get("xlink:from") and a.get("xlink:to"):
            arcs.setdefault(a["xlink:from"], []).append(a["xlink:to"])
    labels = {}
    for m in re.finditer(r"<(?:\w+:)?label\b([^>]*)>(.*?)</(?:\w+:)?label>", x, re.S):
        a = dict(ATTR_RE.findall(m.group(1)))
        if a.get("xlink:role", "").endswith("/label") or "xlink:role" not in a:
            labels.setdefault(a.get("xlink:label"), re.sub(r"\s+", " ", m.group(2)).strip())
    out = {}
    for loclab, el in locs.items():
        for to in arcs.get(loclab, []):
            if to in labels:
                out[el] = re.sub(r"\s*\[Member\]\s*$", "", labels[to]).strip()
                break
    return out


def debt_tranches(html, labels=None):
    """Every debt instrument the company tagged in the document, at the balance-sheet date."""
    labels = labels or {}
    ctx = parse_contexts(html)
    rows = {}
    global LAST_DIAG
    diag = {}
    for kind, attr_s, inner in FACT_RE.findall(html):
        a = dict(ATTR_RE.findall(attr_s))
        name = a.get("name", "").split(":")[-1]
        c = ctx.get(a.get("contextRef", ""))
        if DEBTISH.search(name) and kind.lower() == "nonfraction":
            k = name + " | " + (" + ".join(sorted(d.split(":")[-1] for d, _ in c["dims"])) if c and c["dims"] else "(no axis)")
            diag[k] = diag.get(k, 0) + 1
        if not c or not c["dims"]:
            continue
        debt_dims = [(d, m) for d, m in c["dims"] if DEBT_AXES.search(d)]
        other = [(d, m) for d, m in c["dims"] if not DEBT_AXES.search(d)]
        if not debt_dims or any(not OK_EXTRA_AXES.search(d) for d, _ in other):
            continue
        fair = any("FairValue" in m or "EstimateOfFairValue" in m for _, m in other)
        ents = [m for d, m in other if ENTITY_AXES.search(d)]
        member = debt_dims[0][1] if len(debt_dims) == 1 else " / ".join(m for _, m in debt_dims)
        if ents:
            member = member + " @ " + ents[0]
        r = rows.setdefault(member, {"member": member, "facts": {}})
        if kind.lower() == "nonnumeric":
            if name in ("DebtInstrumentMaturityDate", "DebtInstrumentMaturityDateDescription", "LineOfCreditFacilityExpirationDate1"):
                r.setdefault("maturity", re.sub(r"<[^>]+>", "", inner).strip()[:40])
            continue
        v = fact_value(a, inner)
        if v is None:
            continue
        if fair and name in ("LongTermDebt", "DebtInstrumentCarryingAmount", "LongTermDebtFairValue", "DebtInstrumentFairValue"):
            name = "LongTermDebtFairValue"
        r["facts"].setdefault(name, {})
        prev = r["facts"][name].get(c["date"])
        r["facts"][name][c["date"]] = v if prev is None else max(prev, v)
    # balance-sheet date = latest date that carries an amount
    dates = sorted({d for r in rows.values() for n in AMOUNT for d in r["facts"].get(n, {})})
    bs_date = dates[-1] if dates else ""
    LAST_DIAG = dict(sorted(diag.items(), key=lambda x: -x[1])[:60])
    # the same instrument tagged with and without an issuer: keep the version without the issuer
    plain = {m for m in rows if " @ " not in m}
    rows = {m: r for m, r in rows.items() if " @ " not in m or m.split(" @ ")[0] not in plain}
    out = []
    for member, r in rows.items():
        f = r["facts"]
        amt, amt_name = None, ""
        for n in AMOUNT:
            if bs_date in f.get(n, {}):
                amt, amt_name = f[n][bs_date], n
                break
        inst, _, ent = member.partition(" @ ")
        parts = [labels.get(m.replace(":", "_"), humanize_member(m)) for m in inst.split(" / ")]
        generic = re.compile(r"^(senior (secured )?notes|notes|line of credit|letter of credit|secured debt|term loan|"
                             r"revolving credit facility|convertible (senior )?notes|debt|long.term debt)$", re.I)
        specific = [p_ for p_ in parts if not generic.match(p_)]
        name_ = max(specific, key=len) if specific else " / ".join(parts)
        if len(specific) < len(parts) and specific and not re.search(r"note|loan|facility|credit|debenture|bond", name_, re.I):
            name_ = " / ".join(parts)
        if ent:
            name_ += f" ({labels.get(ent.replace(':', '_'), humanize_member(ent))})"
        row = {"tranche": name_,
               "member": member, "amount": amt, "amount_concept": amt_name, "maturity": r.get("maturity", "")}
        for k, names in FIELDS.items():
            for n in names:
                if f.get(n):
                    d = bs_date if bs_date in f[n] else max(f[n])
                    row[k] = f[n][d]
                    break
        if row.get("amount") is None and row.get("capacity") is None and row.get("face_issued") is None:
            continue
        if row.get("rate") is not None and row["rate"] < 1:      # 0.07875 -> 7.875
            row["rate"] = round(row["rate"] * 100, 4)
        if row.get("spread") is not None and row["spread"] < 1:
            row["spread"] = round(row["spread"] * 100, 4)
        out.append(row)
    for r in out:
        r["seniority"], r["rank"] = seniority(r["tranche"])
        if not r["maturity"]:
            r["maturity"] = maturity_year(r["tranche"])
        if r.get("rate") is None:
            m = re.search(r"(\d{1,2}(?:\.\d{1,4})?)\s?%", r["tranche"])
            if m:
                r["rate"] = float(m.group(1))
    # drop parent buckets whose amount equals the sum of other rows (e.g. "Senior Notes" total)
    out.sort(key=lambda r: (r["rank"], -(r.get("amount") or 0)))
    return out, bs_date


DEBT_ROW = re.compile(r"notes?\b|debentures|term loan|credit (?:facility|agreement)|revolv|\babl\b|asset.based|"
                      r"convertible|bonds?\b|loan\b|secured|\bdip\b|debtor.in.possession|first lien|second lien|facility", re.I)
NOT_TRANCHE = re.compile(r"^\s*(total|less|net\b|proceeds|repayments?|payments?|issuance of|unamortized|current (portion|maturities)|long.term debt,? net|"
                         r"debt issuance|discount|premium|fair value|interest|accrued|amortization|deferred|subtotal|"
                         r"principal amount|carrying|gross|outstanding|finance lease liabilit|other$)", re.I)


STATS_ROW = re.compile(r"\b(size|utilization|highest|average|maximum|minimum|availability|available|weighted|"
                       r"capacity|rate|commitment fee|ratio|covenant)\b", re.I)


def _num_cell(t):
    t = t.replace("$", "").replace(",", "").replace("\u2014", "").replace("\u2013", "").strip()
    neg = t.startswith("(")
    t = t.strip("() ")
    if not re.fullmatch(r"\d+(?:\.\d+)?", t):
        return None
    v = float(t)
    return -v if neg else v


def html_debt_table(html):
    """Fallback when the company didn't tag each tranche in XBRL: read the debt table itself.
    Picks the table with the most debt-looking rows; amount = the first number in each row
    (the current period). The scale comes from '(in millions)' / '(in thousands)' near the table."""
    from bs4 import BeautifulSoup
    best, best_n = None, 0
    for m in re.finditer(r"<table\b.*?</table>", html, re.S | re.I):
        block = m.group(0)
        if not re.search(r"notes|term loan|credit facility|debentures", block, re.I):
            continue
        text = re.sub(r"<[^>]+>", " ", block)
        if not re.search(r"20[2-6]\d", text) or re.search(r"operating activities|net cash", text, re.I):
            continue
        soup = BeautifulSoup(block, "lxml")
        rows = []
        for tr in soup.find_all("tr"):
            cells = [re.sub(r"\s+", " ", td.get_text(" ")).strip() for td in tr.find_all(["td", "th"])]
            cells = [c for c in cells if c and c not in ("$", ")", "%")]
            if len(cells) < 2:
                continue
            label = cells[0]
            nums = [v for v in (_num_cell(c) for c in cells[1:]) if v is not None]
            if not nums or not DEBT_ROW.search(label) or NOT_TRANCHE.search(label) or STATS_ROW.search(label) or len(label) > 160:
                continue
            rows.append((label, nums[0]))
        n = len(rows)
        if n > best_n:
            before = re.sub(r"<[^>]+>", " ", html[max(0, m.start() - 4000):m.start()])
            best, best_n = (rows, text + " " + before[-1500:]), n
    if not best or best_n < 2:
        return []
    rows, ctx = best
    low = ctx.lower()
    scale = 1e6 if "in millions" in low or "millions of" in low else (1e3 if "in thousands" in low or "thousands of" in low else 1e6)
    out, seen = [], set()
    for label, v in rows:
        if v <= 0 or label in seen:
            continue
        seen.add(label)
        r = {"tranche": label, "member": "", "amount": v * scale, "amount_concept": "debt table (HTML)", "maturity": ""}
        m = re.search(r"(\d{1,2}(?:\.\d{1,4})?)\s?%", label)
        if m:
            r["rate"] = float(m.group(1))
        r["maturity"] = maturity_year(label)
        r["seniority"], r["rank"] = seniority(label)
        out.append(r)
    out.sort(key=lambda r: (r["rank"], -(r.get("amount") or 0)))
    return out


LAST_DIAG = {}
PARSER_VERSION = 5      # bump after changing the cap table code: the next run re-reads every case once
SENIORITY = [   # checked in this order; the first match wins
    (r"debtor.in.possession|\bdip\b", "DIP (super-priority)", 0),
    (r"asset.based|\ba ?b ?l\b|revolv|line of credit|securitization|receivables (?:facility|loan)|\babs\b", "Revolver / ABL", 1),
    (r"convertible|exchangeable", "Convertible", 5),
    (r"subordinat|\bpik\b|holdco", "Subordinated / HoldCo", 6),
    (r"unsecured", "Senior unsecured", 4),
    (r"second.lien|2nd lien|junior (?:lien|priority)|third.lien|1\.5.lien", "2nd lien", 3),
    (r"first.lien|1st lien|super.?priority|priority (?:term|notes)|term loan|\btlb\b|(?<!un)secured|credit (?:facility|agreement)", "1st lien / secured", 2),
    (r"junior", "Subordinated / HoldCo", 6),
    (r"senior notes|notes|debentures|bonds", "Senior unsecured", 4),
    (r"finance lease|capital lease|equipment|mortgage|financing obligation|sale.leaseback", "Leases / other secured", 2),
]


def maturity_year(label):
    """'9.75% Senior Notes due 2027' -> 2027. A bare year is often the issue year ('2025 Term Loans'), so
    only a year after 'due' / 'maturing' / an apostrophe counts."""
    m = re.search(r"(?:due|maturing|matures|expiring)\s*(?:in\s*)?(?:\w+\s+)?(20[2-6]\d)|'(\d\d)\b|Due\s?(20[2-6]\d)", label, re.I)
    if not m:
        return ""
    return m.group(1) or m.group(3) or ("20" + m.group(2))


def seniority(label):
    s = label.lower()
    for pat, name, rank in SENIORITY:
        if re.search(pat, s):
            return name, rank
    return "Other debt", 4


def deep_dive(cik, refresh=False):
    """Everything from the SEC for one company, cached until a new 10-Q/10-K appears."""
    hist = filing_history(cik)
    cached = cache_load(f"sec_{int(cik)}.json") or {}
    if not hist:
        return cached or {}
    per = hist["periodic"]
    out = {"events": hist["events"], "profile": hist["profile"], "periodic": per}
    if per and not refresh and cached.get("periodic", {}).get("accession") == per["accession"] and "tranches" in cached \
            and cached.get("parser") == PARSER_VERSION:
        out.update({k: cached[k] for k in ("tranches", "bs_date", "totals") if k in cached})
        print(f"  cap table cached ({per['form']} {per['filed']})")
    else:
        out["totals"] = financial_totals(cik)
        out["tranches"], out["bs_date"] = [], ""
        if per:
            html = sec_get(per["url"])
            if html:
                labels = member_labels(cik, per["accession"])
                out["tranches"], out["bs_date"] = debt_tranches(html, labels)
                out["diag"] = LAST_DIAG
                funded = sum(r.get("amount") or 0 for r in out["tranches"])
                try:
                    tab = html_debt_table(html)
                except Exception as e:
                    print("  debt table read failed:", e)
                    tab = []
                tab_sum = sum(r["amount"] for r in tab)
                liab = (out.get("totals") or {}).get("liabilities") or 0
                # the scale ("in millions" / "in thousands") is a guess: never trust a table bigger than
                # all of the company's liabilities, try a 1,000x smaller scale first
                if liab and tab_sum > 1.3 * liab:
                    for r in tab:
                        r["amount"] /= 1000
                    tab_sum /= 1000
                    if tab_sum > 1.3 * liab:
                        tab, tab_sum = [], 0
                # use the printed debt table when XBRL tags miss most of the debt
                if tab and tab_sum > 1.2 * funded:
                    keep_fac = [r for r in out["tranches"] if not r.get("amount") and r.get("capacity")]
                    out["tranches"] = tab + keep_fac
                    out["captable_source"] = "debt table in the filing (HTML)"
                    print(f"  using the HTML debt table: {len(tab)} lines, {money(tab_sum)}")
                else:
                    out["captable_source"] = "XBRL tags"
                print(f"  {len(out['tranches'])} debt lines from {per['form']} {per['filed']} ({len(labels)} labels)")
        out["parser"] = PARSER_VERSION
        cache_save(f"sec_{int(cik)}.json", out)
    return out


def stock_snapshot(ticker):
    if not SEC_OK or not ticker:
        return {}
    try:
        import yfinance as yf
        h = yf.Ticker(ticker).history(period="1y", auto_adjust=False)
        if h is None or h.empty:
            return {}
        c = h["Close"].dropna()
        return {"price": float(c.iloc[-1]), "high_52w": float(c.max()), "low_52w": float(c.min()),
                "chg_1m": float(c.iloc[-1] / c.iloc[max(0, len(c) - 22)] - 1) if len(c) > 1 else None,
                "date": str(c.index[-1].date())}
    except Exception as e:
        print("  price skipped", ticker, e)
        return {}


# ===========================================================================
# 2. Finding the cases (from the other trackers' saved files)
# ===========================================================================
STAGES = {  # id: (label, rank, base score)
    "emerged": ("Emerged / sold", 6, 8),
    "confirmed": ("Plan confirmed", 5, 18),
    "ch11": ("In Chapter 11", 4, 40),
    "rsa": ("RSA signed (deal agreed before court)", 3, 32),
    "lme": ("Out-of-court LME / exchange", 2, 26),
    "stressed": ("Stressed (warning signs)", 1, 12),
    "watch": ("On your watch list", 0, 10),
}
DEAL_LABEL = {"ch11_filing": "Chapter 11 filing", "dip": "DIP financing", "rsa": "restructuring support agreement",
              "plan_confirmed": "plan confirmed / emerged", "debt_exchange": "debt exchange", "lme": "liability management",
              "lme_language": "LME terms"}
SUMMARY_PRIORITY = {"ch11_filing": 0, "rsa": 1, "debt_exchange": 2, "lme": 2, "dip": 3, "plan_confirmed": 4}
DEAL_STAGE = {"ch11_filing": "ch11", "dip": "ch11", "plan_confirmed": "confirmed", "rsa": "rsa",
              "debt_exchange": "lme", "lme": "lme", "lme_language": "lme"}
LME_STRONG = {"uptier", "dropdown", "double_dip", "default_call"}
LME_LABEL = {"uptier": "uptier (priming exchange)", "dropdown": "drop-down (asset transfer)", "double_dip": "double-dip",
             "exchange": "distressed exchange", "amend_extend": "amend & extend", "coop": "lender co-op / fight",
             "default_call": "rating agency default call (SD / RD / LD)"}
SIZE_RE = re.compile(r"\$\s?(\d+(?:\.\d+)?)\s*(billion|bn|b\b|million|mm|m\b)", re.I)
NEWS_NAME_PATTERNS = [
    re.compile(r"^\s*(?:[A-Z][\w&.\-]*[\u2019']s\s+)?([A-Z0-9][\w&.,'\u2019\- ]{1,50}?)\s+(?:Inc\.?\s+|Corp\.?\s+|LLC\s+|PLC\s+)?"
               r"(?:files?|filed|enters?|seeks?|commences?|launches|voluntarily|secures)\b.{0,40}(?:chapter 11|bankruptcy|dip)", re.I),
    re.compile(r"^\s*(?:Case Summary:\s*|Filing Alert:\s*)?([A-Z0-9][\w&.,'\u2019\- ]{1,50}?)\s+(?:PLC\s+|Inc\.?\s+)?Chapter 11\b(?!\s+Bankruptcy Protection)"),
]
BAD_NAME = re.compile(r"^(a|an|this|the|these|six|five|four|three|two|owner|update|daily|weekly|what|how|why|court|"
                      r"judge|another|more|several|filing alert|case summary|pr news|ten)\b", re.I)


def news_company(title):
    for pat in NEWS_NAME_PATTERNS:
        m = pat.match(title)
        if m:
            name = m.group(1).strip(" ,.-")
            name = re.sub(r"^[\w&.]+[-\s](?:backed|owned|controlled|led)\s+", "", name, flags=re.I)   # "Apollo-Backed Brightspeed"
            if BAD_NAME.match(name) or len(name) < 3:
                continue
            ws = name.split()
            if len(ws) > 5 or not all(w[0].isupper() or w[0].isdigit() or w in ("&", "of", "and", "de") for w in ws):
                continue
            return name
    return ""


def headline_size(title):
    best = 0
    for n, unit in SIZE_RE.findall(title):
        v = float(n) * (1e9 if unit.lower().startswith("b") else 1e6)
        best = max(best, v)
    return best


class Case:
    def __init__(self, name):
        self.name = nice(name)
        self.key = key(name)
        self.words = words(name)
        self.aliases = []
        self.ticker = self.cik = self.exchange = ""
        self.sources = set()
        self.stage = "watch"
        self.size = 0.0
        self.events = []          # {date, what, source, link, weight}
        self.deals = []
        self.headlines = []
        self.court = self.case_site = ""
        self.dip = 0.0
        self.summary = ""
        self.summary_rank = 99
        self.press = ""
        self.sec = {}
        self.bonds = pd.DataFrame()
        self.ratings = []
        self.advisors = []
        self.newsletters = []
        self.docket = []
        self.lmes = []            # liability management exercises found by lme_watch.py
        self.stock = {}
        self.pinned = False
        self.score = 0.0
        self.featured = False

    @property
    def slug(self):
        return slugify(self.name)

    def set_stage(self, st):
        if STAGES[st][1] > STAGES[self.stage][1]:
            self.stage = st

    def add_event(self, date, what, source, link="", weight=2):
        if date:
            self.events.append({"date": str(date)[:10], "what": what, "source": source, "link": link, "weight": weight})

    def last_event(self):
        ds = [e["date"] for e in self.events if e["date"] <= TODAY.isoformat()]
        return max(ds) if ds else ""

    def matches(self, text):
        return mentions(self.words[:3] if len(self.words) >= 2 else self.words, text) or \
            any(mentions(words(a), text) for a in self.aliases)


def discover(cfg):
    cases = {}

    def get(name, ticker="", cik=""):
        k = key(name)
        for c in cases.values():                  # same company already there?
            if k == c.key or (ticker and ticker == c.ticker) or (cik and str(cik) == str(c.cik)) or k in [key(a) for a in c.aliases]:
                return c
        c = Case(name)
        for canon, al in cfg["aliases"].items():
            if key(canon) == k or k in [key(a) for a in al]:
                c.name = canon if key(canon) != k else c.name
                c.aliases = [a for a in al] + [canon]
        cases[k] = c
        return c

    # --- SEC 8-Ks for Chapter 11 / DIP / RSA / plan / exchanges (deals.py)
    deals = read_csv(os.path.join(DATA, "deals", "deals.csv"))
    if not deals.empty:
        rx = deals[deals["group"] == "rx"].sort_values("filed")
        # plain cash tender offers by healthy companies are not restructurings
        cash_tender = rx["deal_types"].eq("debt_exchange") & rx["summary"].str.contains("cash tender offer", case=False) \
            & ~rx["summary"].str.contains(r"exchange offer|exchange the|new .{0,30}notes", case=False)
        rx = rx[~cash_tender]
        names = {key(n): n for n in rx["company"]}
        # pass 1: a parent's 8-K about its subsidiary's bankruptcy (Harley-Davidson -> LiveWire) belongs
        # to the subsidiary's case, so find the "about someone else" rows first
        owner = {}
        for i, d in rx.iterrows():
            others = [n for k, n in names.items() if k != key(d["company"]) and mentions(words(n)[:2], d["summary"][:300])]
            owner[i] = others[0] if others else None
        for i, d in rx.iterrows():
            name, summ = d["company"], d["summary"]
            about = owner[i]
            c = get(about) if about else get(name, d["ticker"], d["cik"])
            if not about:
                c.ticker = c.ticker or d["ticker"]
                c.cik = c.cik or d["cik"]
                c.exchange = c.exchange or d["exchange"]
                c.size = max(c.size, num(d["liabilities"]) or 0)
            c.sources.add("SEC 8-K")
            types = [t for t in d["deal_types"].split(",") if t]
            for t in types:
                if t in DEAL_STAGE:
                    c.set_stage(DEAL_STAGE[t])
            c.court = c.court or d["court"]
            c.case_site = c.case_site or d["case_site"]
            if about:
                c.dip_other = max(getattr(c, "dip_other", 0), num(d["dip_usd"]) or 0)
            else:
                c.dip = max(c.dip, num(d["dip_usd"]) or 0)
            pr = min([SUMMARY_PRIORITY.get(t, 9) for t in types] or [9])
            if summ and len(summ) > 60 and not summ.startswith("Such documents") and "Form 11-MOR" not in summ \
                    and not re.search(r"reported (?:financial )?results", summ[:250], re.I) and pr <= c.summary_rank:
                c.summary, c.press, c.summary_rank = summ, d["press_release"], pr
            label = ", ".join(DEAL_LABEL.get(t, t.replace("_", " ")) for t in types)
            who = f" (filed by {nice(name)})" if about else ""
            c.add_event(d["filed"], f"8-K: {label}{who}", "SEC 8-K", d["press_release"], 4)
            c.deals.append(d.to_dict())
    # --- Chapter 11 8-Ks found by the distress watcher
    sig = read_csv(os.path.join(DATA, "distress", "signals.csv"))
    if not sig.empty:
        for _, s in sig[sig["signal"].isin(["chapter11", "acceleration", "forbearance", "exchange_offer", "tsa", "grace_period"])].iterrows():
            c = get(s["company"], s["ticker"], s["cik"])
            c.ticker, c.cik = c.ticker or s["ticker"], c.cik or s["cik"]
            c.sources.add("distress watcher")
            c.set_stage({"chapter11": "ch11", "tsa": "rsa", "exchange_offer": "lme"}.get(s["signal"], "stressed"))
    # --- liability management exercises (lme_watch.py): uptiers, drop-downs, double-dips, exchanges.
    # SEC filings and strong headlines (aggressive LME type or a rating agency default call) start a
    # case; weaker headlines only add to a case that already exists.
    lme = read_csv(os.path.join(DATA, "lme", "events.csv"))
    if not lme.empty:
        lme = lme[(lme["company"] != "") & (lme["date"].map(days_ago) <= 120)].sort_values("date")
        for _, e in lme.iterrows():
            existing = next((c for c in cases.values() if c.key == key(e["company"]) or (e["ticker"] and e["ticker"] == c.ticker)
                             or c.matches(e["company"])), None)
            strong = e["confidence"] in ("high", "medium") and (e["source"].startswith("SEC") or e["primary"] in LME_STRONG)
            if not existing and not strong:
                continue
            c = existing or get(e["company"], e["ticker"], e["cik"])
            c.ticker, c.cik = c.ticker or e["ticker"], c.cik or e["cik"]
            c.sources.add("LME tracker")
            c.set_stage("lme")
            c.lmes.append(e.to_dict())
            if e["evidence"] and c.summary_rank > 2:
                c.summary, c.press, c.summary_rank = cell(e["evidence"], 300), e["url"], 2
            c.size = max(c.size, num(e["size_usd"]) or 0) if not e["source"].startswith("SEC") else c.size
            c.add_event(e["date"], f"LME: {LME_LABEL.get(e['primary'], e['primary'])}" + (f" ({cell(e['title'], 80)})" if e["title"] else ""),
                        "LME tracker", e["url"], 4)
    # --- big bankruptcy headlines (catches private companies: Brightspeed, LIV Golf...)
    news = read_csv(os.path.join(DATA, "bankruptcy", "news.csv"))
    if not news.empty:
        news = news[news["published"].map(days_ago) <= 45]
        groups = {}
        for _, n in news.iterrows():
            nm = news_company(n["title"])
            if nm:
                g = groups.setdefault(key(nm), {"name": nm, "titles": set(), "size": 0})
                g["titles"].add(n["title"][:70].lower())
                g["size"] = max(g["size"], headline_size(n["title"]))
        for k, g in groups.items():
            known = k in cases or any(k == key(a) for c in cases.values() for a in c.aliases)
            if known or g["size"] >= cfg["news_min_size_usd"] or len(g["titles"]) >= max(5, cfg["news_min_headlines"]) \
                    or (len(g["titles"]) >= cfg["news_min_headlines"] and g["size"] > 0):
                c = get(g["name"])
                c.sources.add("headlines")
                c.set_stage("ch11")
                c.size = max(c.size, g["size"])
    # --- big distressed bond complexes (FINRA): stressed even without a filing
    iss = read_csv(os.path.join(DATA, "bonds", "issuers_latest.csv"))
    if not iss.empty:
        iss["n"] = pd.to_numeric(iss["distressed_bonds"], errors="coerce").fillna(0)
        iss["med"] = pd.to_numeric(iss["median_price"], errors="coerce").fillna(100)
        big = iss[(iss["n"] >= cfg["bond_case_min_bonds"]) & (iss["med"] <= cfg["bond_case_max_median_price"])
                  & ~iss["industry"].str.match(r"^(HLCF|MUNI|EDU|GOVT|BANK)")]
        # a long, low-coupon bond from a healthy company can trade at 50-60 just because rates rose,
        # so a bond complex only counts as distressed with a junk (CCC-ish) rating or a 12%+ yield
        pr = read_csv(os.path.join(DATA, "bonds", "prices.csv"))
        ylds = {}
        if not pr.empty:
            pr = pr[pr["run_date"] == pr["run_date"].max()]
            pr["yield"] = pd.to_numeric(pr["yield"], errors="coerce")
            ylds = pr.groupby("issuer")["yield"].median().to_dict()
        junk = re.compile(r"^(Caa|Ca|C$|CCC|CC|C$|D|SD|RD|LD)")
        big = big[big.apply(lambda b: bool(junk.match(str(b["moodys"])) or junk.match(str(b["sp"])))
                            or (ylds.get(b["issuer"]) or 0) >= 12, axis=1)]
        for _, b in big.sort_values("n", ascending=False).head(12).iterrows():
            hit = [c for c in cases.values() if bond_match(c.words, b["issuer"]) or any(bond_match(words(a), b["issuer"]) for a in c.aliases)]
            c = hit[0] if hit else get(b["issuer"].title())
            c.sources.add("distressed bonds")
            c.set_stage("stressed")
    # --- your manual watch list
    for w in cfg["watch"]:
        w = w if isinstance(w, dict) else {"name": w}
        c = get(w["name"], w.get("ticker", ""), w.get("cik", ""))
        c.ticker = c.ticker or w.get("ticker", "")
        c.cik = c.cik or str(w.get("cik", "") or "")
        c.aliases += [a for a in w.get("aliases", []) or [] if a not in c.aliases]
        c.sources.add("warroom.yaml")
    hide = [key(h) for h in cfg["hide"]]
    pins = [key(p) for p in cfg["pin"]]
    out = []
    for c in cases.values():
        if c.key in hide:
            continue
        c.pinned = c.key in pins or any(key(a) in pins for a in c.aliases)
        out.append(c)
    return out


# ===========================================================================
# 3. Filling in each case from the saved tracker files
# ===========================================================================
def enrich_local(cases):
    docket = read_csv(os.path.join(DATA, "bankruptcy", "docket.csv"))
    news = read_csv(os.path.join(DATA, "bankruptcy", "news.csv"))
    ratings = read_csv(os.path.join(DATA, "ratings", "actions.csv"))
    adv = read_csv(os.path.join(DATA, "deals", "advisors.csv"))
    sig = read_csv(os.path.join(DATA, "distress", "signals.csv"))
    prices = read_csv(os.path.join(DATA, "bonds", "prices.csv"))
    snap = read_csv(os.path.join(DATA, "bonds", "ratings_snapshot.csv"))
    nl = newsletter_index()
    sig_label = {"going_concern": "Going-concern doubt in a filing", "forbearance": "Forbearance agreement with lenders",
                 "late_filing": "Late filing notice", "delisting_notice": "Exchange delisting notice",
                 "grace_period": "Used a grace period on an interest payment", "acceleration": "Debt accelerated",
                 "strategic_alternatives": "Exploring strategic alternatives", "covenant_waiver": "Covenant waiver / amendment",
                 "exchange_offer": "Debt exchange offer", "tsa": "Transaction support agreement",
                 "chapter11": "Chapter 11 filing (8-K)", "cooperation_agreement": "Creditor cooperation agreement"}
    issuer_names = prices["issuer"].unique().tolist() if not prices.empty else []
    for c in cases:
        if not docket.empty:
            hit = docket[docket["case_name"].map(c.matches)]
            for _, d in hit.iterrows():
                c.add_event(d["entry_date"], f"Docket: {d['label']}", f"court ({d['court']})", d["link"], 3)
                c.docket.append(d.to_dict())
                if d["category"] in ("petition", "first_day", "dip"):
                    c.set_stage("ch11")
                if "confirm" in d["label"].lower():
                    c.set_stage("confirmed")
        if not news.empty:
            hit = news[news["title"].map(c.matches)].copy()
            hit["norm"] = hit["title"].str.lower().str.slice(0, 60)
            hit = hit.drop_duplicates("norm").sort_values("published", ascending=False)
            for _, n in hit.iterrows():
                c.headlines.append({"date": n["published"], "title": n["title"], "outlet": n["outlet"], "url": n["url"]})
                c.size = max(c.size, headline_size(n["title"]) if re.search(c.words[0] if c.words else "^$", n["title"].lower()) else 0)
                if re.search(r"\b(emerges?|exits?|completes? (?:its )?restructuring)\b", n["title"], re.I):
                    c.set_stage("emerged")
            for n in c.headlines:
                m = re.search(r"\$\s?(\d+(?:\.\d+)?)\s*(billion|bn|b\b|million|mm|m\b)[^.]{0,25}\bDIP\b|\bDIP\b[^.$]{0,30}\$\s?(\d+(?:\.\d+)?)\s*(billion|bn|b\b|million|mm|m\b)", n["title"], re.I)
                if m and not c.cik:
                    v, u = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
                    c.dip = max(c.dip, float(v) * (1e9 if u.lower().startswith("b") else 1e6))
            for n in c.headlines[:6]:
                c.add_event(n["date"], f"News: {n['title']}", n["outlet"] or "news", n["url"], 2)
        if not ratings.empty:
            hit = ratings[ratings["company"].map(c.matches) | ratings["title"].map(c.matches)]
            for _, r in hit.iterrows():
                c.ratings.append(r.to_dict())
                c.add_event(r["published"], f"Rating: {r['agency']} {r['action']} {r['new_rating']}".strip(), r["agency"], r["url"], 3)
        if not adv.empty:
            hit = adv[adv["company"].map(c.matches) | (adv["company"].map(key) == c.key)]
            c.advisors = hit.drop_duplicates(["firm", "role", "client"]).to_dict("records")
        if not sig.empty:
            hit = sig[(sig["cik"] == str(c.cik)) if c.cik else sig["company"].map(c.matches)]
            for _, s in hit.iterrows():
                c.add_event(s["filed"], sig_label.get(s["signal"], s["signal"]), "SEC filing", s["url"], 3)
        if issuer_names:
            mine = [i for i in issuer_names if bond_match(c.words, i) or any(bond_match(words(a), i) for a in c.aliases)]
            if mine:
                b = prices[prices["issuer"].isin(mine)].copy()
                for col in ("price", "yield", "coupon"):
                    b[col] = pd.to_numeric(b[col], errors="coerce")
                runs = sorted(b["run_date"].unique())
                cur = b[b["run_date"] == runs[-1]].copy()
                if len(runs) > 1:
                    prev = b[b["run_date"] == runs[-2]].set_index("cusip")["price"]
                    cur["wk_chg"] = cur["cusip"].map(prev)
                    cur["wk_chg"] = cur["price"] - cur["wk_chg"]
                    first_low = b[b["price"] < 80].groupby("cusip")["run_date"].min()
                    cur["first_below_80"] = cur["cusip"].map(first_low)
                c.bonds = cur.sort_values(["maturity", "coupon"])
                if (cur["price"] < 80).any() and c.stage == "watch":
                    c.set_stage("stressed")
                c.sources.add("bond prices")
        if not snap.empty and c.bonds.empty:
            hit = snap[snap["issuerName"].map(lambda i: bond_match(c.words, i))]
            c.ratings += [{"agency": "Moody's / S&P (issuer)", "action": "current", "new_rating": f"{r['moodys']} / {r['sp']}",
                           "published": "", "title": r["issuerName"], "url": ""} for _, r in hit.head(3).iterrows()]
        c.newsletters = [n for n in nl if c.matches(n["title"]) or c.matches(n["case"]) or (c.words and n["body_hits"](c))]
        if c.newsletters:
            c.sources.add("newsletters")
            for n in c.newsletters[:5]:
                c.add_event(n["date"], f"Newsletter: {n['title']}", n["source"], n["path"], 1)


def newsletter_index():
    """Every newsletter piece in the library, with a cheap 'does it mention X' test."""
    out = []
    lib = os.path.join(ROOT, "newsletters", "library")
    for p in sorted(glob.glob(os.path.join(lib, "*", "*.md")), reverse=True):
        try:
            with open(p, errors="replace") as f:
                text = f.read()
        except OSError:
            continue
        first = text.splitlines()[0] if text else ""
        title = re.sub(r"^#\s*", "", first)
        title = re.sub(r"^(PariPassu|PP|Pari Passu)\s*[:|-]\s*", "", title)
        date = re.match(r"(\d{4}-\d{2}-\d{2})", os.path.basename(p))
        src = os.path.basename(os.path.dirname(p)).replace("-", " ").title()
        if re.search(r"welcome|trial|subscription|resources after|getting your firm|unlock", title, re.I):
            continue
        low = re.sub(r"[\u2019'`]", "", text.lower())
        low = " " + re.sub(r"[^a-z0-9&]+", " ", low) + " "

        def body_hits(case, low=low):
            ws = case.words[:2]
            if not ws or (len(ws) == 1 and len(ws[0]) < 5):
                return False
            phrase = " " + " ".join(ws) + " "
            return low.count(phrase) >= 2 or any(low.count(" " + " ".join(words(a)[:2]) + " ") >= 2 for a in case.aliases if words(a))
        out.append({"title": title, "case": title, "date": date.group(1) if date else "", "source": src,
                    "path": os.path.relpath(p, ROOT), "body_hits": body_hits})
    return out


# ===========================================================================
# 4. Scoring + featured cases
# ===========================================================================
def score(c, prev_featured, cfg):
    label, rank, base = STAGES[c.stage]
    s = base
    s += 10 * math.log10(max(c.size, 1e7) / 1e7)                       # $1bn = +20, $10bn = +30
    last = c.last_event()
    s += 25 * math.exp(-days_ago(last) / 21) if last else 0             # fresh news counts most
    s += 8 if c.newsletters else 0
    s += 6 if not c.bonds.empty else 0
    s += 5 if c.cik else 0
    s += min(len(c.headlines), 10)
    s += 6 if c.advisors else 0
    if c.key in prev_featured and days_ago(last) <= cfg["active_days"]:
        s += 12                                                          # keep a case featured while it moves
    if c.pinned:
        s += 1000
    return round(s, 1)


def pick_featured(cases, cfg):
    ok = [c for c in cases if c.pinned or (
        c.stage in ("ch11", "rsa", "lme", "confirmed")
        and days_ago(c.last_event()) <= cfg["active_days"]
        and c.size >= cfg["min_featured_size_usd"])]
    ok.sort(key=lambda c: -c.score)
    feat = ok[: int(cfg["featured_count"])]
    for c in feat:
        c.featured = True
    return feat


# ===========================================================================
# 5. Analysis: cap table, fulcrum, brief
# ===========================================================================
def cap_table(c):
    """Rows of the capital structure with leverage through each tranche + matched bond prices."""
    sec = c.sec or {}
    rows = [dict(r) for r in sec.get("tranches", []) if (r.get("amount") or 0) > 0 or r.get("capacity")]
    # drop roll-up rows ("Senior Notes" = sum of the individual notes) and duplicates
    amounts = [r.get("amount") or 0 for r in rows]
    keep = []
    for i, r in enumerate(rows):
        a = r.get("amount") or 0
        others = sum(x for j, x in enumerate(amounts) if j != i and rows[j]["rank"] == r["rank"])
        is_total = a > 0 and others > 0 and abs(others - a) / a < 0.02 and not re.search(r"\d", r["tranche"])
        dup = any(abs((k.get("amount") or 0) - a) < 1 and k["tranche"] == r["tranche"] for k in keep)
        if not is_total and not dup:
            keep.append(r)
    rows = keep
    if c.dip and not any(r["rank"] == 0 for r in rows):
        rows.insert(0, {"tranche": "DIP loan (new money, from the 8-K)", "amount": c.dip, "seniority": "DIP (super-priority)",
                        "rank": 0, "maturity": "", "member": ""})
    # bond prices next to the tranche they belong to (same coupon and maturity year)
    b = c.bonds
    for r in rows:
        r["price"] = None
        if b is None or b.empty:
            continue
        m = b.copy()
        if r.get("rate"):
            m = m[(m["coupon"] - float(r["rate"])).abs() < 0.02]
        yr = re.search(r"(20\d\d)", str(r.get("maturity", "")) + " " + r["tranche"])
        if yr:
            m = m[m["maturity"].str.startswith(yr.group(1))]
        if (r.get("rate") or yr) and not m.empty:
            r["price"] = float(m["price"].median())
            r["bonds_matched"] = len(m)
    ebitda = (sec.get("totals") or {}).get("ebitda")
    cum = 0.0
    for r in sorted(rows, key=lambda r: r["rank"]):
        cum += r.get("amount") or 0
        r["cum_debt"] = cum
        r["turns"] = round(cum / ebitda, 1) if ebitda and ebitda > 0 else None
    return sorted(rows, key=lambda r: (r["rank"], -(r.get("amount") or 0)))


def fulcrum(c, rows):
    """Where the market thinks value runs out, from bond prices (rough, and said so)."""
    priced = [r for r in rows if r.get("price") is not None]
    b = c.bonds
    extra = ""
    if priced and b is not None and not b.empty:
        cheap = b[b["price"] < 80]
        matched_px = {round(r["price"], 1) for r in priced}
        cheap = cheap[~cheap["price"].round(1).isin(matched_px)]
        if not cheap.empty:
            ex = cheap.sort_values("price").iloc[0]
            extra = (f" Not matched to a tranche: the {ex['coupon']:.2f}% bond due {str(ex['maturity'])[:4]} at **{ex['price']:.0f}** "
                     f"(and {len(cheap) - 1} more under 80): find its lien in the debt note; if it is junior, that is the fulcrum.")
    if priced:
        for r in sorted(priced, key=lambda r: r["rank"]):
            if r["price"] < 80:
                return (f"**{r['tranche']}** ({r['seniority']}) trades at **{r['price']:.0f}**: the most senior tranche "
                        f"the market prices below 80, so the likeliest fulcrum (it gets the new equity).") + extra
        return ("Every tranche matched to a bond trades at 80+: the market thinks that debt is covered." + extra) if extra else \
            "Every priced tranche trades at 80+: the market thinks the debt is mostly covered, so the fulcrum is equity or the lowest tranche."
    if b is not None and not b.empty:
        lo, hi = b["price"].min(), b["price"].max()
        if hi - lo >= 25:
            return (f"The company's bonds trade from **{lo:.0f}** to **{hi:.0f}**: a wide spread like that means the "
                    "market sees a clear line between covered and impaired debt. Match each bond to its lien to find the fulcrum.")
        zone = "deep out of the money" if hi < 20 else ("fulcrum zone (partial recovery)" if hi < 80 else "covered")
        return f"All bonds trade between **{lo:.0f}** and **{hi:.0f}**: the market reads them as {zone}."
    return "No traded bond prices yet: work it out from the cap table and an EV estimate (EBITDA x a peer multiple)."


TYPICAL_NEXT = {
    "ch11": [("First-day hearing: interim DIP + cash collateral + wages approved", 3),
             ("U.S. Trustee forms the unsecured creditors' committee (UCC)", 14),
             ("Second-day hearing: FINAL DIP order (challenge period for liens starts)", 30),
             ("Claims bar date (deadline for creditors to file claims)", 75),
             ("Disclosure statement hearing, then solicitation of votes", 60),
             ("Plan confirmation hearing (pre-packs: 30-60 days; free-fall: 6-18 months)", 120)],
    "rsa": [("Launch of solicitation / Chapter 11 filing to implement the RSA", 14),
            ("RSA milestones: DIP order, DS approval, confirmation (check the RSA's dates)", 45)],
    "lme": [("Exchange / LME settles; watch for lawsuits from excluded lenders", 14),
            ("Next maturity or interest date: does the runway now reach it?", 60),
            ("Ratings: agencies often mark an LME as 'selective default' (SD / LD)", 10)],
    "confirmed": [("Effective date: plan consummated, new equity issued", 30),
                  ("Post-emergence: new board, new capital structure, maybe relisting", 90)],
    "stressed": [("Next 10-Q/10-K: going-concern language? covenant headroom?", 45),
                 ("Advisors hired (Kirkland, PJT, Houlihan...) = a deal is coming", 30),
                 ("Interest payment dates: a missed coupon starts a 30-day grace period", 30)],
}


def debt_total(t, rows):
    """Total debt: the balance sheet figure, or the sum of the tranches if that is bigger (after a
    filing, debt moves into 'liabilities subject to compromise' and the debt line can read 0)."""
    tr = sum(r.get("amount") or 0 for r in rows if r["rank"] > 0)
    return max(t.get("debt") or 0, tr) or None


def petition_date(c):
    ds = [e["date"] for e in c.events if re.search(r"1\.03|petition|ch11 filing|chapter 11 filing", e["what"], re.I)]
    return min(ds) if ds else ""


def brief(c, rows, t):
    """The one-page 'talk about it cold' interview sheet."""
    prof = (c.sec or {}).get("profile", {})
    stage = STAGES[c.stage][0]
    ind = prof.get("sic", "").lower()
    pdate = petition_date(c)
    debt = debt_total(t, rows)
    ebitda, cash, rev = t.get("ebitda"), t.get("cash"), t.get("revenue")
    lev = f"{debt / ebitda:.1f}x" if debt and ebitda and ebitda > 0 else ("negative EBITDA" if ebitda is not None and ebitda <= 0 else "")
    lines = []
    s = f"**{c.name}**" + (f" ({c.ticker})" if c.ticker else "")
    s += f", a {ind} company," if ind else ""
    if c.stage == "ch11":
        s += f" filed for Chapter 11" + (f" on {pdate}" if pdate else "") + (f" in the {c.court}" if c.court else "") + "."
    elif c.stage == "rsa":
        s += " signed a restructuring support agreement (the main creditors pre-agreed a deal)."
    elif c.stage == "lme":
        s += " did an out-of-court liability management exercise (debt swap / extension) to buy time."
    elif c.stage == "confirmed":
        s += " got its Chapter 11 plan confirmed."
    elif c.stage == "emerged":
        s += " has emerged from (or sold itself in) Chapter 11."
    else:
        s += " shows distress signals (bond prices, filings) but has not restructured yet."
    lines.append(s)
    nums = []
    if debt:
        nums.append(f"about **{money(debt)}** of debt")
    if ebitda is not None:
        nums.append(f"**{money(ebitda)}** of LTM EBITDA" + (f" (**{lev}** leverage)" if lev and "x" in lev else ""))
    if cash is not None:
        nums.append(f"**{money(cash)}** of cash")
    if nums:
        lines.append("It came in with " + ", ".join(nums) + ".")
    if c.dip:
        lines.append(f"It raised a **{money(c.dip)} DIP loan**: new money that ranks ahead of everyone else; whoever provides it usually steers the case.")
    if getattr(c, "dip_other", 0) and not c.dip:
        lines.append(f"A related company's 8-K mentions **{money(c.dip_other)}** of DIP financing (check who is lending it: a parent or buyer as DIP lender often wants the assets).")
    if c.summary:
        lines.append(f"In its own words: \"{cell(c.summary, 300)}\"")
    elif c.headlines:
        lines.append(f"Latest headline: \"{cell(c.headlines[0]['title'], 200)}\" ({c.headlines[0]['outlet']}, {c.headlines[0]['date']}).")
    out = ["### The 30-second version", "", " ".join(lines), ""]
    # numbers to memorize
    mem = []
    if rev is not None:
        mem.append(f"LTM revenue {money(rev)}")
    if ebitda is not None:
        mem.append(f"LTM EBITDA {money(ebitda)}")
    if debt:
        mem.append(f"total debt {money(debt)}")
    if lev:
        mem.append(f"leverage {lev}")
    if t.get("interest") and ebitda:
        mem.append(f"interest coverage {ebitda / t['interest']:.1f}x")
    if t.get("fcf") is not None:
        mem.append(f"LTM free cash flow {money(t['fcf'])}")
    if c.dip:
        mem.append(f"DIP {money(c.dip)}")
    if not c.bonds.empty:
        mem.append(f"bonds {c.bonds['price'].min():.0f}-{c.bonds['price'].max():.0f} cents")
    if mem:
        out += ["### Numbers to know cold", "", "; ".join(mem) + ".", ""]
    if rows or not c.bonds.empty:
        out += ["### Where the value breaks", "", fulcrum(c, rows), ""]
    # who
    if c.advisors:
        comp = [a for a in c.advisors if not re.search(r"group|committee|lender|holder|ad hoc|creditor|sponsor|purchaser|buyer", a.get("client", ""), re.I)]
        cred = [a for a in c.advisors if a not in comp]
        out += ["### Who's at the table", ""]
        if comp:
            out.append("- Company side: " + "; ".join(f"{a['firm']} ({a['role']})" for a in comp[:6]))
        if cred:
            out.append("- Other side: " + "; ".join(f"{a['firm']} ({a['role']}, to {a['client']})" for a in cred[:6]))
        out.append("")
    # questions
    fq = rows and [r for r in rows if r.get("price") is not None]
    qs = [f"Walk me through what went wrong at {c.name}. (Cause: operations, the capital structure, or both?)",
          f"What is the fulcrum security at {c.name}, and how would you value it?",
          "Would you rather own the DIP or the " + next((r["tranche"] for r in rows if r["rank"] > 0 and (r.get("amount") or 0) > 0), "senior debt") + "? Why?",
          "Why this court / why now? What did the company try before filing (or before this deal)?",
          "What recovery would you expect for unsecured creditors, and what drives it?"]
    if c.stage == "lme":
        qs[3] = "Who won and who lost in the LME? Was it pro rata? Could the excluded lenders sue?"
    if c.stage == "stressed":
        qs[2] = "How much runway does it have, and what is the next maturity or covenant test?"
    if fq:
        r = fq[0]
        qs.append(f"The {r['tranche']} trades at {r['price']:.0f}. What is the market saying, and do you agree?")
    out += ["### Questions an interviewer could ask you", ""] + [f"{i + 1}. {q}" for i, q in enumerate(qs)] + [""]
    out += ["### Your view (write it BEFORE reading the Street's)", "",
            "- What went wrong, in one sentence: ______",
            "- Fulcrum security and why: ______",
            "- Recovery guess for the unsecureds (cents): ______",
            "- What I'd buy (DIP / 1L / 2L / unsecured / nothing) and why: ______",
            "- One thing the market may be missing: ______", ""]
    return out


# ===========================================================================
# 6. Writing the case files and LATEST.md
# ===========================================================================
def link(text, url):
    return f"[{cell(text, 140)}]({url})" if url else cell(text, 140)


def rel_from_case(path):
    """Links from data/warroom/cases/*.md back to repo files."""
    return "../../../" + path if path and not path.startswith("http") else path


def lme_section(c):
    """Liability management history from lme_watch.py, with the plain-English explainer for the main type."""
    try:
        from lme_watch import TYPES as LT
    except Exception:
        LT = {}
    L = ["## Liability management (LME) history", "",
         "Out-of-court debt moves found by the LME tracker (data/lme/). Who got primed and who was left out is the "
         "first thing an interviewer will ask.", "", "| Date | Type | What the source says |", "|---|---|---|"]
    seen = set()
    for e in sorted(c.lmes, key=lambda e: e.get("date", ""), reverse=True):
        k = (e.get("date"), e.get("primary"), (e.get("title") or e.get("evidence") or "")[:50])
        if k in seen:
            continue
        seen.add(k)
        txt = e.get("evidence") or e.get("title") or ""
        L.append(f"| {e.get('date', '')} | {LME_LABEL.get(e.get('primary'), e.get('primary'))} | "
                 f"{link(cell(txt, 260), e.get('url', ''))} ({cell(e.get('source', ''), 40)}) |")
        if len(seen) >= 10:
            break
    L.append("")
    main = [e.get("primary") for e in c.lmes if e.get("primary") in LT]
    for t in dict.fromkeys(sorted(main, key=lambda t: (t not in LME_STRONG or t == "default_call", t))):
        L.append(f"**{LT[t]['label']}:** {LT[t]['what']} _Interview angle:_ {LT[t]['angle']}")
        L.append("")
        break
    L.append("Full primer with the landmark cases (Serta, Mitel, J.Crew, Incora, Trinseo...): LME.md in the repo.")
    L.append("")
    return L


def case_file(c, rows):
    t = (c.sec or {}).get("totals", {}) or {}
    prof = (c.sec or {}).get("profile", {}) or {}
    per = (c.sec or {}).get("periodic") or {}
    L = [f"# {c.name}: restructuring case file ({TODAY.isoformat()})", ""]
    tag = "**FEATURED** · " if c.featured else ""
    L.append(f"{tag}Stage: **{STAGES[c.stage][0]}** · Size: **{money(c.size) or 'n/a'}**"
             + (f" · Ticker: **{c.ticker}**" if c.ticker else "") + (f" · Court: {c.court}" if c.court else "")
             + (f" · [Case website (free docket + first-day declaration)]({c.case_site})" if c.case_site else ""))
    L.append("")
    L.append(f"_Built automatically from free sources: {', '.join(sorted(c.sources))}"
             + (", SEC XBRL" if c.sec.get("totals") else "") + ". Check numbers against the filings before you use them._")
    L.append("")
    L += ["## Interview brief", ""] + brief(c, rows, t)

    if c.lmes:
        L += lme_section(c)
    L += ["## Capital structure", ""]
    if rows:
        src = (f"in the debt note of the {per.get('form', '')} filed {per.get('filed', '')}" if per else "in SEC filings") + \
            (f" (read from the {c.sec.get('captable_source')})" if c.sec.get("captable_source") else "")
        L.append(f"Every debt line the company tagged {src} ([document]({per.get('url', '')}))"
                 + (f", balance at {c.sec.get('bs_date')}" if c.sec.get("bs_date") else "") + ". Seniority is read from the name, so check it against the credit agreements. "
                 "Turns = debt down to and including that tranche / LTM EBITDA: where the turns pass a fair EV/EBITDA multiple is where value runs out.")
        L.append("")
        L.append("| Tranche | Ranks as | Amount | Coupon | Maturity | Turns thru | Bond price | Fair value (filing) |")
        L.append("|---|---|---|---|---|---|---|---|")
        for r in rows:
            amt = money(r.get("amount")) if r.get("amount") else (f"{money(r.get('capacity'))} facility" if r.get("capacity") else "")
            cpn = f"{r['rate']:.3f}%".rstrip("0").rstrip(".") + "%" if r.get("rate") else (f"S+{r['spread']:.2f}%" if r.get("spread") else "")
            cpn = cpn.replace("%%", "%")
            fv = money(r.get("fair_value")) if r.get("fair_value") else ""
            L.append(f"| {cell(r['tranche'], 70)} | {r['seniority']} | {amt} | {cpn} | {cell(r.get('maturity', ''), 20)} | "
                     f"{r['turns'] if r.get('turns') is not None else ''}{'x' if r.get('turns') is not None else ''} | "
                     f"{'**%.0f**' % r['price'] if r.get('price') is not None else ''} | {fv} |")
        L.append("")
        L.append("**Market read:** " + fulcrum(c, rows))
        L.append("")
    elif c.cik:
        L += ["No debt table was tagged in the latest 10-Q/10-K (or the company files without inline XBRL). "
              "Use the debt footnote of the latest filing" + (f" ([here]({per['url']}))" if per.get("url") else "") + ".", ""]
    else:
        L += (["Private company (no SEC filings) doing an out-of-court LME: the capital structure is in rating agency "
               "reports (Fitch / S&P / Moody's press releases are free) and the newsletters below.", ""] if c.stage == "lme" else
              ["Private company (no SEC filings): the capital structure is in the first-day declaration on the "
               "case website" + (f" ({c.case_site})" if c.case_site else "") + " and in the newsletters below.", ""])
        if not c.bonds.empty:
            L += ["**Market read:** " + fulcrum(c, rows), ""]

    if t:
        L += ["## Financial snapshot (SEC XBRL, last twelve months)", ""]
        items = [("Revenue", t.get("revenue")), ("EBITDA (operating income + D&A + write-downs)", t.get("ebitda")),
                 ("Operating income", t.get("op_income")), ("Write-downs added back (impairments)", t.get("impairments") or None), ("Interest expense", t.get("interest")),
                 ("Net income", t.get("net_income")), ("Cash from operations", t.get("cfo")),
                 ("Capex", t.get("capex")), ("Free cash flow (CFO - capex)", t.get("fcf")),
                 ("Cash", t.get("cash")), ("Total debt (balance sheet)", t.get("debt")), ("Total liabilities", t.get("liabilities")),
                 ("Liabilities subject to compromise", t.get("lsts")), ("Shareholders' equity", t.get("equity"))]
        L.append("| Item | Value |")
        L.append("|---|---|")
        for k, v in items:
            if v is not None:
                L.append(f"| {k} | {money(v)} |")
        e, d, cash, fcf = t.get("ebitda"), debt_total(t, rows), t.get("cash"), t.get("fcf")
        if e and d and e > 0:
            L.append(f"| Debt / EBITDA | {d / e:.1f}x |")
            if cash is not None:
                L.append(f"| Net debt / EBITDA | {(d - cash) / e:.1f}x |")
        if e and t.get("interest"):
            L.append(f"| EBITDA / interest | {e / t['interest']:.1f}x |")
        if fcf is not None and fcf < 0 and cash:
            L.append(f"| Liquidity runway at this burn | ~{12 * cash / -fcf:.0f} months |")
        L.append("")
        L.append(f"_Period ends: income items {t.get('revenue_end') or t.get('op_income_end') or ''}, balance sheet {t.get('cash_end') or t.get('debt_end') or ''}._")
        L.append("")
    if c.stock:
        s = c.stock
        L += ["## Stock", "",
              f"Last **${s['price']:.2f}** ({s['date']}), 52-week range ${s['low_52w']:.2f} to ${s['high_52w']:.2f}"
              + (f", 1-month change {s['chg_1m'] * 100:+.0f}%" if s.get("chg_1m") is not None else "")
              + (f", market cap ~{money(s['price'] * t['shares'])}" if t.get("shares") else "")
              + ". In Chapter 11, old equity is usually wiped out; a stock still trading above zero is an option on a surprise.", ""]

    if not c.bonds.empty:
        L += ["## Bonds (FINRA TRACE, latest weekly prices)", "",
              "Price = cents on the dollar. Rule of thumb: 90+ = expected to be paid; 70-90 = stressed; 20-70 = fulcrum zone (partial recovery, likely to get the new equity); below 20 = out of the money.", "",
              "| Issuer | Coupon | Maturity | Price | Yield | Wk chg | Moody's / S&P | Last trade |", "|---|---|---|---|---|---|---|---|"]
        for _, b in c.bonds.head(25).iterrows():
            y = f"{b['yield']:.0f}%" if pd.notna(b["yield"]) and b["yield"] < 1000 else ""
            wk = f"{b['wk_chg']:+.1f}" if "wk_chg" in b and pd.notna(b.get("wk_chg")) else ""
            cpn = f"{b['coupon']:.3f}%" if pd.notna(b["coupon"]) else ""
            cv = " (convertible)" if str(b.get("convertible", "")).lower() == "true" else ""
            L.append(f"| {cell(b['issuer'], 40)} | {cpn}{cv} | {b['maturity']} | **{b['price']:.1f}** | {y} | {wk} | "
                     f"{b['moodys'] or '-'} / {b['sp'] or '-'} | {b['last_trade']} |")
        if len(c.bonds) > 25:
            L.append(f"| … {len(c.bonds) - 25} more in data/bonds/prices.csv | | | | | | | |")
        L.append("")
    if c.ratings:
        L += ["## Ratings", ""]
        for r in sorted(c.ratings, key=lambda r: r.get("published", ""), reverse=True)[:8]:
            L.append(f"- {r.get('published', '')} {r.get('agency', '')}: {r.get('action', '')} {r.get('new_rating', '')} "
                     + (f"({link(r.get('title', ''), r.get('url', ''))})" if r.get("title") else ""))
        L.append("")

    ev = sorted(c.events + (c.sec or {}).get("events", []), key=lambda e: e["date"], reverse=True)
    seen, tl = set(), []
    for e in ev:
        k = (e["date"], e["what"][:60])
        if k in seen:
            continue
        seen.add(k)
        tl.append(e)
    if tl:
        L += ["## Timeline: the road to here (newest first)", "",
              "Read it bottom-up: the early warnings (going concern, late filings, executive exits, auditor changes, "
              "forbearance, grace periods) usually come 3-12 months before the filing. That lead time is the forensic edge.", "",
              "| Date | What happened | Source |", "|---|---|---|"]
        for e in tl[:45]:
            what = link(e["what"], rel_from_case(e["link"])) if e.get("link") else cell(e["what"], 140)
            L.append(f"| {e['date']} | {what} | {cell(e['source'], 30)} |")
        L.append("")
    if c.advisors:
        L += ["## Advisors (from the press releases)", "", "| Firm | Role | Client | Date |", "|---|---|---|---|"]
        for a in c.advisors[:20]:
            L.append(f"| {a['firm']} | {a['role']} | {cell(a.get('client', ''), 60) or c.name} | {a.get('date', '')} |")
        L.append("")
    if c.newsletters:
        L += ["## Newsletter coverage (your library)", ""]
        for n in c.newsletters[:12]:
            L.append(f"- {n['date']} · {n['source']}: [{cell(n['title'], 110)}]({rel_from_case(n['path'])})")
        L.append("")
    if c.headlines:
        L += ["## Headlines", ""]
        for h in c.headlines[:12]:
            L.append(f"- {h['date']} · {cell(h['outlet'], 30)}: [{cell(h['title'], 130)}]({h['url']})")
        L.append("")
    nxt = TYPICAL_NEXT.get(c.stage, [])
    if nxt:
        base = dt.date.fromisoformat(petition_date(c)) if c.stage == "ch11" and petition_date(c) else None
        L += ["## What to watch next (typical timing, not a schedule)", ""]
        for what, d in nxt:
            when = f" (around {(base + dt.timedelta(days=d)).isoformat()})" if base else ""
            L.append(f"- {what}{when}")
        L.append("")
    if c.press:
        L += [f"Source press release: {c.press}", ""]
    return "\n".join(L)


def latest_md(cases, feat, new_keys, cfg, health):
    L = [f"# Restructuring war room: {TODAY.isoformat()}", ""]
    L.append(f"The live restructuring cases worth knowing cold for interviews and pitches. {len(feat)} featured, "
             f"{len(cases)} tracked. Each case has a full case file (cap table, bond prices, timeline, advisors, "
             "newsletter coverage, interview brief) in data/warroom/cases/. Pin or hide cases in warroom.yaml.")
    L.append("")
    L += ["## Featured cases", ""]
    if not feat:
        L += ["No case passed the featured filter this week (big, live, moving). See all cases below.", ""]
    for c in feat:
        t = (c.sec or {}).get("totals", {}) or {}
        L.append(f"### [{c.name}](cases/{c.slug}.md){' (' + c.ticker + ')' if c.ticker else ''}: {STAGES[c.stage][0]}")
        L.append("")
        bits = [f"Size **{money(c.size)}**" if c.size else "", f"DIP **{money(c.dip)}**" if c.dip else "",
                f"court {c.court}" if c.court else "",
                f"debt **{money(debt_total(t, cap_table(c)))}**" if debt_total(t, cap_table(c)) else "",
                f"debt/EBITDA **{debt_total(t, cap_table(c)) / t['ebitda']:.1f}x**" if debt_total(t, cap_table(c)) and t.get("ebitda") and t["ebitda"] > 0 else "",
                f"bonds **{c.bonds['price'].min():.0f}-{c.bonds['price'].max():.0f}**" if not c.bonds.empty else "",
                f"{len(c.newsletters)} newsletter piece{'s' if len(c.newsletters) > 1 else ''}" if c.newsletters else "",
                f"last news {c.last_event()}"]
        L.append("- " + " · ".join(b for b in bits if b))
        if c.summary:
            L.append(f"- {cell(c.summary, 260)}")
        if c.advisors:
            L.append("- Advisors: " + "; ".join(f"{a['firm']} ({a['role']})" for a in c.advisors[:5]))
        L.append(f"- Prep: open the [case file](cases/{c.slug}.md), fill in \"Your view\", then read the newsletters.")
        L.append("")
    newc = [c for c in cases if c.key in new_keys]
    if newc:
        L += ["## New this run", "", "| Case | Stage | Size | Why it's here |", "|---|---|---|---|"]
        for c in newc[:15]:
            L.append(f"| {c.name} | {STAGES[c.stage][0]} | {money(c.size)} | {', '.join(sorted(c.sources))} |")
        L.append("")
    L += ["## Every tracked case", "", "| Case | Stage | Size | Last event | Bonds | Newsletters | Score |", "|---|---|---|---|---|---|---|"]
    for c in cases[:40]:
        nm = f"[{cell(c.name, 40)}](cases/{c.slug}.md)" if getattr(c, "has_file", False) else cell(c.name, 40)
        bonds = f"{c.bonds['price'].min():.0f}-{c.bonds['price'].max():.0f}" if not c.bonds.empty else ""
        L.append(f"| {'★ ' if c.featured else ''}{nm}{' (' + c.ticker + ')' if c.ticker else ''} | {STAGES[c.stage][0]} | "
                 f"{money(c.size)} | {c.last_event()} | {bonds} | {len(c.newsletters) or ''} | {c.score:.0f} |")
    L.append("")
    L += ["## How it works", "",
          "Cases come from the other trackers (SEC 8-Ks for Chapter 11 / DIP / RSA / exchanges, bankruptcy headlines, "
          "big distressed bond complexes, your warroom.yaml watch list). Score = stage + size + how fresh the news is + "
          "coverage (newsletters, bonds, advisors); a featured case stays featured while it keeps moving. "
          "Featured cases must be $" + f"{cfg['min_featured_size_usd'] / 1e6:.0f}m+ and active in the last {cfg['active_days']} days.", "",
          "Run health: " + "; ".join(f"{k}: {v}" for k, v in health), ""]
    return "\n".join(L)


# ===========================================================================
# 7. Main
# ===========================================================================
def run(offline=False, dry=False, refresh=False):
    global SEC_OK
    SEC_OK = not offline
    cfg = load_cfg()
    health = []
    cases = discover(cfg)
    print(f"{len(cases)} candidate cases")
    # SEC identity for cases without a CIK (private names stay private)
    if SEC_OK:
        comp = sec_companies()
        for c in cases:
            if not c.cik:
                hit = comp.get(c.key) or next((comp[key(a)] for a in c.aliases if key(a) in comp), None)
                if hit:
                    c.cik, c.ticker, c.exchange = str(hit[0]), c.ticker or hit[1], hit[2]
        health.append(("SEC company list", "ok" if comp else "FAILED"))
    enrich_local(cases)
    prev = read_csv(os.path.join(OUT, "cases.csv"))
    prev_feat = set(prev[prev.get("featured", pd.Series(dtype=str)) == "True"]["key"]) if not prev.empty and "key" in prev else set()
    for c in cases:
        c.score = score(c, prev_feat, cfg)
    cases.sort(key=lambda c: -c.score)
    # SEC deep dives for the top public cases
    n_ok = 0
    for c in [c for c in cases if c.cik][: int(cfg["sec_deep_dives"])]:
        print(f"SEC: {c.name} (CIK {c.cik})")
        c.sec = deep_dive(c.cik, refresh=refresh) if SEC_OK else (cache_load(f"sec_{int(c.cik)}.json") or {})
        if c.sec:
            n_ok += 1
            for e in c.sec.get("events", []):
                if "1.03" in e["what"]:
                    c.set_stage("ch11")
            liab = (c.sec.get("totals") or {}).get("liabilities")
            c.size = max(c.size, liab or 0)
            if not c.ticker and c.sec.get("profile", {}).get("tickers"):
                c.ticker = c.sec["profile"]["tickers"][0]
            c.stock = stock_snapshot(c.ticker)
    health.append(("SEC deep dives", n_ok))
    # a debt exchange or tender by a healthy company (low leverage, bonds near par) is not a restructuring
    for c in cases:
        if c.stage == "lme" and c.sec:
            t = c.sec.get("totals") or {}
            d, e = debt_total(t, cap_table(c)), t.get("ebitda")
            cheap = not c.bonds.empty and (c.bonds["price"] < 80).any()
            if d and e and e > 0 and d / e < 3 and not cheap:
                print(f"  {c.name}: leverage {d / e:.1f}x and no cheap bonds -> not a restructuring, dropped")
                c.stage = "watch"
    # small stressed micro-caps (from the distress watcher) are noise here: keep stressed / watch
    # cases only when they are big enough or you asked for them
    small = float(cfg.get("min_case_size_usd", 100e6))
    cases = [c for c in cases if c.pinned or "warroom.yaml" in c.sources or c.stage not in ("stressed", "watch")
             or (c.stage == "stressed" and (c.size >= small or "distressed bonds" in c.sources))]
    for c in cases:
        c.score = score(c, prev_feat, cfg)
    cases.sort(key=lambda c: -c.score)
    feat = pick_featured(cases, cfg)
    health.append(("cases", len(cases)))
    old_keys = set(prev["key"]) if not prev.empty and "key" in prev else set()
    new_keys = {c.key for c in cases} - old_keys

    files = [c for c in cases if c.featured] + [c for c in cases if not c.featured][: max(0, int(cfg["case_files"]) - len(feat))]
    written = {}
    for c in files:
        rows = cap_table(c)
        written[c.slug] = (case_file(c, rows), rows)
        c.has_file = True
    md = latest_md(cases, feat, new_keys, cfg, health)
    if dry:
        print(md)
        if feat:
            print("\n\n" + written[feat[0].slug][0][:6000])
        return cases
    for d in (OUT, CASES_DIR, CAP_DIR, os.path.join(OUT, "reports")):
        os.makedirs(d, exist_ok=True)
    for slug, (text, rows) in written.items():
        with open(os.path.join(CASES_DIR, f"{slug}.md"), "w") as f:
            f.write(text)
        if rows:
            pd.DataFrame(rows).drop(columns=["member"], errors="ignore").to_csv(os.path.join(CAP_DIR, f"{slug}.csv"), index=False)
    with open(os.path.join(OUT, "LATEST.md"), "w") as f:
        f.write(md)
    with open(os.path.join(OUT, "reports", f"{TODAY.isoformat()}.md"), "w") as f:
        f.write(md)
    # index (history kept: cases that drop out keep their last row)
    rows = []
    for c in cases:
        rows.append({"key": c.key, "slug": c.slug, "name": c.name, "ticker": c.ticker, "cik": c.cik, "stage": c.stage,
                     "size_usd": c.size, "dip_usd": c.dip, "court": c.court, "case_site": c.case_site,
                     "last_event": c.last_event(), "score": c.score, "featured": c.featured,
                     "sources": "; ".join(sorted(c.sources)),
                     "bond_names": "; ".join([c.name] + [a for a in c.aliases if a != c.name]),
                     "first_seen": TODAY.isoformat(), "last_seen": TODAY.isoformat()})
    idx = pd.DataFrame(rows)
    if not prev.empty and "key" in prev:
        first = prev.set_index("key")["first_seen"].to_dict()
        idx["first_seen"] = idx["key"].map(lambda k: first.get(k, TODAY.isoformat()))
        idx = pd.concat([idx, prev[~prev["key"].isin(idx["key"])].assign(featured=False)], ignore_index=True)
    idx.to_csv(os.path.join(OUT, "cases.csv"), index=False)
    fh = os.path.join(OUT, "featured.csv")
    hist = read_csv(fh)
    add = pd.DataFrame([{"date": TODAY.isoformat(), "key": c.key, "name": c.name, "stage": c.stage, "score": c.score} for c in feat])
    if not hist.empty:
        hist = hist[hist["date"] != TODAY.isoformat()]
    pd.concat([hist, add], ignore_index=True).to_csv(fh, index=False)
    log = read_csv(os.path.join(OUT, "run_log.csv"))
    entry = pd.DataFrame([{"run": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), **{k: v for k, v in health}}])
    pd.concat([log, entry], ignore_index=True).to_csv(os.path.join(OUT, "run_log.csv"), index=False)
    print(f"Saved {len(written)} case files, {len(feat)} featured: {', '.join(c.name for c in feat)}")
    return cases


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--offline", action="store_true", help="no internet: use saved tracker files + cache only")
    ap.add_argument("--dry-run", action="store_true", help="print the report, save nothing")
    ap.add_argument("--refresh", action="store_true", help="re-download SEC data even if cached")
    a = ap.parse_args()
    run(offline=a.offline, dry=a.dry_run, refresh=a.refresh)
    sys.exit(0)
