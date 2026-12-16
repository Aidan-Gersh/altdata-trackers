"""
supplychain.py: who a company sells to, buys from and competes with, read straight out of
its SEC filings, plus who ELSE names the company in their own filings.

WHY THIS IS USEFUL FOR A PITCH
    Second-order plays. If Vita Coco says Costco is 20%+ of its sales, then anything that
    happens at Costco hits Vita Coco. If a supplier's 10-K says one customer went from 12% to
    19% of its revenue, that customer is ordering a lot more (or the supplier lost everyone
    else). These links sit in footnotes nobody re-reads every year, so changes slip by.

WHERE EACH PIECE COMES FROM (all free, from the SEC)
    1. Customer / supplier concentration, from the XBRL tags hidden inside the 10-K and 10-Q
       (the same numbers as the "major customers" footnote, but machine-readable): who,
       what % of revenue / receivables / purchases, for which period. Most reliable piece.
    2. Customers, suppliers, competitors and partners, from the 10-K text: every sentence that
       talks about customers/suppliers/competition, and the company names in it. Names that
       match a listed company get their ticker. This part is a "smart guess" from wording, so
       always read the evidence sentence before you put it on a slide.
    3. "Named by": other companies whose 10-K/10-Q text mentions this company (SEC full-text
       search). These are often its customers, suppliers or rivals, seen from the other side.
    4. Changes: this year's 10-K vs last year's: counterparties that appeared or vanished,
       and concentration % moves.

HOW TO RUN
    python supply_chain_watch.py --only COCO      (see supply_chain_watch.py)
"""
import datetime as dt
import os
import re
import time
import warnings

import pandas as pd
from bs4 import BeautifulSoup

from .common import get, get_json
from . import langdiff as L

# ---------------------------------------------------------------------------
# 1. The SEC's list of every listed company, for turning names into tickers
# ---------------------------------------------------------------------------
SUFFIXES = {"inc", "incorporated", "corp", "corporation", "co", "company", "companies", "ltd", "limited",
            "plc", "llc", "lp", "l p", "holdings", "holding", "group", "the", "sa", "nv", "ag", "se", "de",
            "trust", "ltda", "spa", "bv", "gmbh", "asa", "ab", "oyj", "kk", "pte", "pty", "s a", "n v", "new"}

# Words that start with a capital letter in 10-Ks but are never a counterparty.
STOP = set("""
a an and as at by for from in into of on or the to with our we us its it their they this that these those
such other certain each any all some many most more one two three four five first second third
item items part note notes table contents page form annual report quarterly current fiscal year years
quarter quarters month months week weeks january february march april may june july august september
october november december monday tuesday wednesday thursday friday
company companies business customer customers client clients supplier suppliers vendor vendors
distributor distributors retailer retailers wholesaler wholesalers partner partners competitor competitors
manufacturer manufacturers product products service services brand brands segment segments
revenue revenues sales net gross total income operating cost costs expense expenses
agreement agreements credit facility loan notes senior term revolving
act acts law laws regulation regulations rule rules securities exchange commission sec fda ftc cms
irs doj epa usda nasdaq nyse gaap ifrs board directors officer officers chief executive financial
united states america american north south east west europe european asia asian pacific latin china
chinese japan canada canadian mexico brazil india korea germany uk u.s us u.s. kingdom
thailand philippines sri lanka vietnam indonesia malaysia singapore taiwan australia france italy spain
netherlands ireland switzerland israel africa middle emea apac americas international global domestic
california texas florida new york massachusetts ohio michigan illinois washington
brazilian malaysian thai filipino philippine indonesian vietnamese mexican indian korean japanese german
french italian spanish british irish swiss dutch israeli african australian sri lankan ecuadorian
additionally further furthermore therefore moreover accordingly consequently since although failure
federal state government medicare medicaid
covid pandemic risk risks factors factor see also however although because if when while
new old large small major significant key primary principal
we're it's i ii iii iv v vi
""".split())

# A phrase ending in one of these is a document, deal or security, not a company.
BAD_LAST = set("""stock shares notes note agreement agreements transaction transactions acquisition acquisitions
act acts plan plans program programs facility facilities report reports policy policies standard standards
rule rules regulation regulations directive law laws code date dates period offering offerings merger
amendment amendments settlement litigation lawsuit lawsuits case cases matter matters award awards
units unit warrants warrant preferred common class series index portfolio""".split())

UNLISTED_BAD_LAST = {"agency", "authority", "commission", "administration", "ministry", "officer", "president",
                     "director", "certification", "council", "bureau", "office", "court", "congress", "parliament"}

# Filler stripped from the start/end of a capitalised phrase ("The Coca-Cola Company" -> "Coca-Cola").
LEAD = set("""a an and as at by for from in into of on or the to with our we us its it their they this that
these those such other certain each any all some if when while although however additionally further
furthermore therefore moreover also see under during after before""".split())

# Short / everyday names that would otherwise not match their SEC titles.
ALIASES = {
    "costco": "COST", "walmart": "WMT", "wal-mart": "WMT", "sam's club": "WMT", "sams club": "WMT",
    "target": "TGT", "kroger": "KR", "amazon": "AMZN", "amazon.com": "AMZN", "apple": "AAPL",
    "home depot": "HD", "lowe's": "LOW", "lowes": "LOW", "best buy": "BBY", "cvs": "CVS",
    "cvs health": "CVS", "walgreens": "WBA", "mckesson": "MCK", "cardinal health": "CAH",
    "cencora": "COR", "amerisourcebergen": "COR", "unitedhealth": "UNH", "optum": "UNH",
    "express scripts": "CI", "cigna": "CI", "dollar general": "DG", "dollar tree": "DLTR",
    "publix": None, "h-e-b": None, "heb": None, "aldi": None, "trader joe's": None,
    "microsoft": "MSFT", "google": "GOOGL", "alphabet": "GOOGL", "meta": "META", "facebook": "META",
    "nvidia": "NVDA", "tsmc": "TSM", "taiwan semiconductor": "TSM", "samsung": None, "foxconn": None,
    "pepsico": "PEP", "pepsi": "PEP", "coca-cola": "KO", "coke": "KO", "keurig dr pepper": "KDP",
    "unfi": "UNFI", "united natural foods": "UNFI", "sysco": "SYY", "us foods": "USFD",
    "boeing": "BA", "lockheed martin": "LMT", "raytheon": "RTX", "rtx": "RTX", "general dynamics": "GD",
    "northrop grumman": "NOC", "medtronic": "MDT", "abbott": "ABT", "dexcom": "DXCM", "tandem": "TNDM",
}

_TICKERS = None


def norm(name):
    """'Costco Wholesale Corp.' -> 'costco wholesale'. Used to compare names."""
    s = name.lower().replace("&", " and ").replace("’", "'")
    s = re.sub(r"/[a-z]{2}/?$", " ", s)          # SEC titles like 'ACME INC /DE/'
    s = re.sub(r"[^a-z0-9' \-.]", " ", s)
    s = s.replace(".", " ")
    toks = [t.strip("-'") for t in s.split()]
    toks = [t for t in toks if t]
    while toks and toks[-1] in SUFFIXES:
        toks.pop()
    while toks and toks[0] == "the":
        toks.pop(0)
    return " ".join(toks)


def ticker_table():
    """[(ticker, cik, title)] for every SEC-listed company, biggest companies first."""
    global _TICKERS
    if _TICKERS is None:
        data = get_json("https://www.sec.gov/files/company_tickers.json")
        _TICKERS = [(v["ticker"].upper(), int(v["cik_str"]), v["title"]) for v in data.values()]
    return _TICKERS


GENERIC_FIRST = {"general", "american", "united", "first", "national", "international", "global", "advanced",
                 "applied", "southern", "northern", "western", "eastern", "central", "pacific", "atlantic",
                 "standard", "universal", "digital", "power", "energy", "health", "royal", "new", "great"}


def short_name(title):
    """The shortest distinctive part of a company name: 'KRATOS DEFENSE & SECURITY SOLUTIONS, INC.'
    -> 'Kratos'; 'Vita Coco Company' -> 'Vita Coco'; 'General Dynamics Corp' -> 'General Dynamics'.
    Government and patent records spell the rest of the name in many different ways."""
    words = [w for w in norm(title or "").split() if w != "and"]
    if not words:
        return ""
    keep = words[:1] if len(words[0]) >= 5 and words[0] not in GENERIC_FIRST else words[:2]
    return " ".join(w.capitalize() for w in keep)


class NameIndex:
    """Looks up a company name (as written in a filing) in the SEC list of listed companies."""

    def __init__(self):
        self.prefix, self.by_ticker, self.by_cik, self.cik_of = {}, {}, {}, {}
        for t, cik, title in ticker_table():
            self.by_ticker.setdefault(t, (t, title))
            self.cik_of.setdefault(t, cik)
            self.by_cik.setdefault(cik, (t, title))
            toks = norm(title).split()
            for k in range(1, len(toks) + 1):
                # setdefault: the list is sorted biggest-first, so a shared prefix goes to the biggest
                self.prefix.setdefault(" ".join(toks[:k]), (t, title))

    def match(self, name):
        """-> (ticker, sec_title) or (None, None)."""
        n = norm(name)
        if not n or len(n) < 3:
            return None, None
        if n in ALIASES:
            t = ALIASES[n]
            return (t, self.by_ticker.get(t, (t, t))[1]) if t else (None, None)
        toks = n.split()
        if len(toks) == 1 and (len(n) < 4 or n in STOP):
            return None, None
        hit = self.prefix.get(n)
        return hit if hit else (None, None)


# ---------------------------------------------------------------------------
# 2. Getting the filings
# ---------------------------------------------------------------------------
def periodic_filings(ticker, n_10k=3, n_10q=3):
    """The last few 10-Ks (or 20-F / 40-F for foreign filers) and 10-Qs, newest first."""
    ft = L.filings_table(ticker)
    annual = ft[ft["form"].isin(["10-K", "20-F", "40-F"])].head(n_10k)
    qs = ft[ft["form"] == "10-Q"].head(n_10q)
    return pd.concat([annual, qs]).sort_values("filed", ascending=False).reset_index(drop=True)


def fetch_html(url):
    time.sleep(0.25)    # stay under the SEC's 10 requests/second
    return get(url, timeout=90).text


# ---------------------------------------------------------------------------
# 3. Concentration from the hidden XBRL tags (most reliable)
# ---------------------------------------------------------------------------
def _camel_words(local):
    local = re.sub(r"Member$", "", local)
    local = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", local)
    return local.replace("_", " ").strip()


BENCHMARK_LABELS = [
    (r"Revenue|Sales", "revenue"),
    (r"Receivable", "receivables"),
    (r"CostOfGoods|CostOfRevenue|Purchase|Inventory|Payable", "purchases/payables"),
]


def _benchmark(member):
    for pat, lab in BENCHMARK_LABELS:
        if re.search(pat, member or ""):
            return lab
    return _camel_words((member or "").split(":")[-1]).lower() or "?"


def xbrl_concentration(html):
    """
    Every 'concentration risk %' and every number tagged with a major customer / supplier,
    from a 10-K/10-Q's inline XBRL. Returns rows: who, benchmark (revenue / receivables /
    purchases), kind (customer / supplier / ...), period_end, months, pct or usd, concept.
    """
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        soup = BeautifulSoup(html, "lxml")
    contexts = {}
    for c in soup.find_all(re.compile(r"^(xbrli:)?context$")):
        dims = {}
        for m in c.find_all(re.compile(r"^(xbrldi:)?explicitmember$")):
            dims[m.get("dimension", "")] = m.get_text(strip=True)
        for m in c.find_all(re.compile(r"^(xbrldi:)?typedmember$")):
            dims[m.get("dimension", "")] = m.get_text(" ", strip=True)
        start = c.find(re.compile(r"^(xbrli:)?startdate$"))
        end = c.find(re.compile(r"^(xbrli:)?enddate$")) or c.find(re.compile(r"^(xbrli:)?instant$"))
        contexts[c.get("id")] = {"dims": dims, "start": start.get_text(strip=True) if start else None,
                                 "end": end.get_text(strip=True) if end else None}
    rows, notes = [], {}
    for f in soup.find_all(re.compile(r"^ix:nonfraction$")):
        concept = f.get("name", "")
        ctx = contexts.get(f.get("contextref"))
        if not ctx:
            continue
        dims = ctx["dims"]
        who_axes = {a: m for a, m in dims.items()
                    if re.search(r"customer|vendor|supplier|payor|payer|distributor|retailer|counterpart|partner|collaborat",
                                 a + " " + m, re.I)
                    and not re.search(r"ConcentrationRisk", a)}
        is_pct = concept.endswith("ConcentrationRiskPercentage1") or concept.endswith("ConcentrationRiskPercentage")
        if not is_pct and not who_axes:
            continue
        if not is_pct and not re.search(r"Revenue|Sales|Receivable|Purchase", concept):
            continue    # e.g. 'customer relationships' intangible assets: not a concentration number
        txt = f.get_text(strip=True).replace(",", "").replace("$", "")
        try:
            val = float(txt) if txt not in ("", "-", "—") else 0.0
        except ValueError:
            continue
        val *= 10 ** int(f.get("scale", "0") or 0)
        if f.get("sign") == "-":
            val = -val
        bench = next((m for a, m in dims.items() if re.search(r"ConcentrationRisk(By)?Benchmark", a)), "")
        kind = next((m for a, m in dims.items() if "ConcentrationRiskByType" in a), "")
        who_member = next(iter(who_axes.values()), "")
        other = [m for a, m in dims.items() if a not in who_axes and "ConcentrationRisk" not in a]
        other_dims = "; ".join(_camel_words(m.split(":")[-1]) for m in other)
        who = _camel_words(who_member.split(":")[-1]) if who_member else ""
        if not who and other:
            who = _camel_words(other[0].split(":")[-1])
        months = None
        if ctx["start"] and ctx["end"]:
            months = round((pd.Timestamp(ctx["end"]) - pd.Timestamp(ctx["start"])).days / 30.4)
        tbl = f.find_parent("table")
        note = ""
        if tbl is not None:
            if id(tbl) not in notes:
                prev = tbl.find_previous(string=re.compile(r"[A-Za-z]{4}.*[A-Za-z]{4}"))
                notes[id(tbl)] = re.sub(r"\s+", " ", str(prev)).strip()[:220] if prev else ""
            note = notes[id(tbl)]
        if os.environ.get("SUPPLY_DEBUG") == "1" and is_pct:
            tr = f.find_parent("tr")
            prev = note
            print("XBRL-DEBUG", concept, f.get("contextref"), dims, ctx["start"], ctx["end"], txt,
                  "| row:", (tr.get_text(" ", strip=True)[:120] if tr else ""),
                  "| before table:", (str(prev).strip()[:160] if prev else ""))
        rows.append({
            "who": who or "(unnamed)",
            "benchmark": _benchmark(bench) if bench else ("revenue" if re.search("Revenue|Sales", concept) else _camel_words(concept.split(":")[-1]).lower()),
            "kind": _camel_words(kind.split(":")[-1]).lower().replace(" concentration risk", "") if kind else
                    ("customer" if re.search("customer|payor|payer|distributor|retailer", who_member, re.I) else
                     "supplier" if re.search("vendor|supplier", who_member, re.I) else ""),
            "period_end": ctx["end"], "months": months,
            "pct": round(val * 100, 1) if is_pct and abs(val) <= 1.5 else (round(val, 1) if is_pct else None),
            "usd": None if is_pct else val,
            "concept": concept.split(":")[-1],
            "member": who_member,
            "other_dims": other_dims if who_member else "",
            "note": note,
        })
    df = pd.DataFrame(rows)
    if len(df):
        df = df.drop_duplicates(["who", "benchmark", "kind", "period_end", "months", "concept", "pct", "usd", "other_dims"])
    return df


# ---------------------------------------------------------------------------
# 4. Customers / suppliers / competitors / partners from the 10-K text
# ---------------------------------------------------------------------------
RELATIONS = {
    "customer": re.compile(r"\b(customers?|clients?|distributors?|retailers?|wholesalers?|retail partners?|"
                           r"accounted for|largest accounts?|purchasers?|payors?|payers?|sell(s|ing)? (to|through)|"
                           r"sold (to|through)|club stores?|channel partners?)\b", re.I),
    "supplier": re.compile(r"\b(suppliers?|vendors?|sourced?|sourcing|co-?packers?|co-?manufactur\w*|"
                           r"contract manufactur\w*|manufactured (for us )?by|single[- ]source\w*|sole[- ]source\w*|"
                           r"purchase[sd]? (\w+ ){0,6}from|third[- ]party manufactur\w*|raw materials?|"
                           r"supply agreements?|supplied by|foundr(y|ies)|licensors?)\b", re.I),
    "competitor": re.compile(r"\b(compet(e|es|ing|itor|itors|ition|itive)|rivals?|market share)\b", re.I),
    "partner": re.compile(r"\b(partner(ship)?s?|collaborat\w+|joint ventures?|alliances?|licens(e|ed|ing) agreements?|"
                          r"co-?promot\w+|integrat(es|ed|ion) with)\b", re.I),
}
LIST_CONTEXT = re.compile(r"\b(such as|including|include[sd]?|namely|e\.g\.|for example|like|among others|"
                          r"which are|consist(s|ing)? of|competitors? (are|is)|compete with|compete against)\b", re.I)
PCT_OF_SALES = re.compile(r"(\d{1,3}(?:\.\d+)?)\s?(?:%|percent)\s+(?:and\s+\d{1,3}(?:\.\d+)?\s?(?:%|percent)\s+)?of\s+"
                          r"(?:our\s+|the\s+company'?s\s+|its\s+)?(?:total\s+|consolidated\s+|net\s+|gross\s+)*"
                          r"(sales|revenues?|net revenues?|accounts receivable|receivables|purchases)", re.I)
CAPS = re.compile(r"(?<![\w.])(?:[A-Z][\w'’.\-]*|[A-Z]{2,})(?:\s+(?:&\s+|and\s+(?=[A-Z][a-z]+\s+(?:Co\.|Company\b|Inc\b)))?(?:[A-Z][\w'’.\-]*|of\b|de\b))*")


def candidate_names(sentence):
    """Company-looking phrases in a sentence: runs of Capitalised Words that aren't filler."""
    out = []
    for m in CAPS.finditer(sentence):
        phrase = m.group(0).strip(" .,'’-")
        phrase = re.sub(r"['’]s$", "", phrase)
        phrase = re.sub(r"\s+(of|de)$", "", phrase)
        toks = phrase.split()
        # drop leading filler like "The", "Our", "In"
        while toks and toks[0].lower().strip(".") in LEAD:
            toks.pop(0)
        while toks and toks[-1].lower().strip(".") in LEAD | SUFFIXES:
            toks.pop()
        if not toks:
            continue
        phrase = " ".join(toks)
        if len(phrase) < 3 or len(toks) > 6 or re.fullmatch(r"[\d.,%$]+", phrase):
            continue
        if all(t.lower().strip(".,") in STOP | SUFFIXES for t in toks):
            continue
        if re.fullmatch(r"(Item|Note|Part)\s+\w+", phrase):
            continue
        if toks[-1].lower().strip(".,") in BAD_LAST:
            continue
        if all(p in STOP for t in toks for p in t.lower().strip(".,").split("-")):
            continue
        out.append(phrase)
    return out


def text_relationships(text, own_names, index, own_ticker=None):
    # Words the filing also uses in lower case ('consumer', 'market', 'private label') are
    # ordinary words, not company names. Real names (Costco, Harmless Harvest) never are.
    lower_words = set(re.findall(r"(?<![A-Za-z])[a-z][a-z'’\-]+", text))
    """
    Read the 10-K text and return one row per (relation, counterparty) with how many sentences
    support it and the clearest evidence sentence. Only keeps names that either match a listed
    company, or appear in a 'such as X, Y and Z' style list / a '% of sales' sentence.
    """
    own = {norm(n) for n in own_names if n}
    found = {}
    for s in L.sentences(text):
        if len(s) > 1500:
            continue
        rels = [r for r, rx in RELATIONS.items() if rx.search(s)]
        if not rels:
            continue
        listy = bool(LIST_CONTEXT.search(s))
        pct = PCT_OF_SALES.search(s)
        first_word = re.match(r"[\W\d]*([A-Za-z][\w'’.\-]*)", s)
        first_word = first_word.group(1) if first_word else ""
        for name in candidate_names(s):
            n = norm(name)
            toks = [t.lower().strip(".,'’") for t in name.split()]
            if n not in ALIASES and toks and all(t in lower_words or t in STOP for t in toks):
                continue
            if len(toks) == 1 and name == first_word and n not in ALIASES:
                continue
            if not n or any(n == o or n.startswith(o + " ") or o.startswith(n + " ") for o in own):
                continue
            tic, title = index.match(name)
            if own_ticker and tic == own_ticker:
                continue
            if tic and len(toks) == 1 and re.fullmatch(r"[A-Z]{4}F", tic):
                continue    # one word matched to a foreign OTC listing ('Tier', 'Zealand'): too loose
            if not tic and toks[-1] in UNLISTED_BAD_LAST:
                continue    # regulators and job titles, not counterparties
            if not tic and re.fullmatch(r"[A-Z0-9&]{2,6}", name):
                continue    # unlisted acronyms are almost always regulators, laws or channels (DSD, CGMP)
            if not tic and not (listy or pct):
                continue
            if not tic and (len(n.split()) == 1 and len(n) < 4):
                continue
            for r in rels:
                if r == "customer" and not pct and RELATIONS["competitor"].search(s) and not re.search(r"\bcustomers?\b", s, re.I):
                    continue
                key = (r, tic or n)
                row = found.setdefault(key, {"relation": r, "name": name, "ticker": tic or "", "sec_title": title or "",
                                             "sentences": 0, "evidence": "", "pct_sentence": False,
                                             "in_list": False})
                row["in_list"] = row["in_list"] or listy
                row["sentences"] += 1
                better = (pct and not row["pct_sentence"]) or (not row["evidence"]) or \
                         (listy and len(s) < len(row["evidence"]) and not row["pct_sentence"])
                if better:
                    row["evidence"] = L._clip(s, 350) if hasattr(L, "_clip") else s[:350]
                    row["pct_sentence"] = bool(pct)
    df = pd.DataFrame(found.values())
    if df.empty:
        return df
    # a name that only shows up once, unlisted, in a long generic sentence is usually noise
    df = df[(df["ticker"] != "") | (df["sentences"] >= 2) | df["pct_sentence"] | df["in_list"]]
    return df.sort_values(["relation", "sentences"], ascending=[True, False]).reset_index(drop=True)


def text_concentration(text):
    """Sentences that say 'X accounted for N% of net sales' (customers) or '% of purchases' (suppliers)."""
    rows = []
    for s in L.sentences(text):
        if len(s) > 1200:
            continue
        for m in PCT_OF_SALES.finditer(s):
            if not re.search(r"customer|client|distributor|retailer|wholesaler|supplier|vendor|payor|payer|"
                             r"accounted for|represented|largest", s, re.I):
                continue
            if re.search(r"\b(increase|decrease|grew|growth|declined?|margin|tax|interest rate)\b", s[max(0, m.start() - 60):m.start()], re.I):
                continue
            rows.append({"pct": float(m.group(1)), "benchmark": m.group(2).lower(), "evidence": s[:400]})
    df = pd.DataFrame(rows)
    return df.drop_duplicates() if len(df) else df


# ---------------------------------------------------------------------------
# 5. Who names this company in THEIR filings (the other side of the relationship)
# ---------------------------------------------------------------------------
def named_by(phrase, own_cik=None, days=400, forms="10-K,10-Q,20-F,8-K", index=None):
    """Companies whose recent filings mention the phrase (SEC full-text search), most mentions first."""
    from .edgar import full_text_search
    start = (dt.date.today() - dt.timedelta(days=days)).isoformat()
    hits = full_text_search(f'"{phrase}"', forms=forms, start=start, max_hits=400)
    if hits.empty:
        return hits
    if own_cik:
        hits = hits[hits["cik"] != own_cik]
    if hits.empty:
        return hits
    g = (hits.sort_values("filed", ascending=False)
         .groupby("cik")
         .agg(company=("company", "first"), filings=("file", "count"), last_filed=("filed", "max"),
              forms=("form", lambda x: ", ".join(sorted(set(x)))), in_exhibit=("exhibit", "any"),
              url=("url", "first"))
         .reset_index())
    if index is not None:
        g["ticker"] = [index.by_cik.get(int(c), ("", ""))[0] if pd.notna(c) else "" for c in g["cik"]]
    g["company"] = g["company"].str.replace(r"(\s*\([^)]*\))+\s*$", "", regex=True).str.strip()
    g["last_filed"] = pd.to_datetime(g["last_filed"]).dt.date.astype(str)
    return g.sort_values(["filings", "last_filed"], ascending=False).reset_index(drop=True)
