"""
claims_watch.py: the CLAIMS TRADING WATCH for the restructuring war room.

WHAT IT DOES, in plain words
    When a company is in Chapter 11, its creditors hold "claims" (IOUs). Many sell them early
    for cash. Whenever a claim changes hands, the buyer has to file a notice on the court
    docket (Bankruptcy Rule 3001(e), "Transfer of Claim Other Than for Security"). Those
    notices are public, free and mostly ignored, and they say WHO SOLD, WHO BOUGHT, the claim
    number and often the dollar amount.

    This script collects those notices and answers:
        - Which cases are claims trading in, and is it speeding up?
        - Who is buying: routine trade-claim shops (Argo, Cherokee, Hain...), bank trading
          desks, or real distressed funds (Silver Point, Contrarian, Owl Creek...)?
        - Is one buyer piling into one case (a possible plan-vote blocking stake)?
    and, for every case, WHY that is likely happening and WHAT IT MEANS for you.

SOURCES (all free; no Claude credits, no AI)
    1. CourtListener (Free Law Project's free copy of PACER court records), using the
       COURTLISTENER_TOKEN repo secret: a market-wide sweep of every recent claim-transfer
       notice in the big bankruptcy courts, plus a per-case search for each war room case.
    2. The court RSS feeds (same feeds the Chapter 11 tracker reads), for same-day notices.
    3. Docket entries the docket reader (docket.py) already saved, at zero extra cost.

OUTPUT
    data/claims/transfers.csv      every claim transfer found (kept forever, deduplicated)
    data/claims/LATEST.md          this week's view (Monday email + Pitch HQ)
    data/claims/<slug>.json        per war room case (for Pitch HQ / later tools)
    data/warroom/cases/<slug>.md   gets a "Claims trading: who is buying" section

    python claims_watch.py            # normal run (after warroom.py and docket.py)
    python claims_watch.py --offline  # no internet: rebuild from the saved transfers only
"""
import argparse
import datetime as dt
import glob
import json
import os
import re
import sys
import time

import pandas as pd
import requests
import yaml
from bs4 import BeautifulSoup

import docket as D
import warroom as W

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "claims")
WAR = os.path.join(ROOT, "data", "warroom")
TODAY = dt.date.today()
COLS = ["key", "source", "court", "case_name", "case_number", "slug", "date", "entry", "rule", "transferor",
        "buyer", "buyer_raw", "buyer_type", "filed_by", "amount", "n_claims", "claim_nos", "text", "url", "first_seen"]

# ===========================================================================
# 1. Reading one docket line
# ===========================================================================
IS_TRANSFER = re.compile(r"transfer(?:/assignment)?\s+of\s+claims?|assignment\s+of\s+claims?|3001\s*\(\s*e\s*\)|"
                         r"transfer\s+agreement|evidence\s+of\s+transfer|notice\s+of\s+transfer", re.I)
NOT_TRANSFER = re.compile(r"worthlessness|restricted interests|equity securities|transfers? of (?:common )?stock|"
                          r"net operating loss|\bNOLs?\b|transfer of (?:venue|case)|fraudulent transfer|"
                          r"wire transfer|transfer of (?:funds|assets|title|property|ownership)", re.I)
RULE = re.compile(r"3001\s*\(\s*e\s*\)\s*\(?\s*([1-4])", re.I)
CLAIM_NO = re.compile(r"Claim\s*(?:No\.?|Number|Nos\.?|#)\s*:?\s*#?\s*(\d{1,6})", re.I)
AMOUNT = re.compile(r"(?:Amount|amt\.?|in the (?:amount|sum) of)\s*:?\s*\$\s?([\d,]+(?:\.\d{1,2})?)", re.I)
DOLLARS = re.compile(r"\$\s?([\d,]{3,}(?:\.\d{1,2})?)")
ENDING = r"(?=\s*\(|\s*;|\.\s|\.$|\s+Filed\b|\s+\[|\s+re:|\s+Re:|\s*$)"
TRANSFEROR = [
    re.compile(r"Transferors?\s*:\s*(?P<x>.+?)(?=\s+To\s*:?\s|\s*\((?:Claim|Amount|Sched)|\s*;|\s+Filed\b|$)", re.I),
    re.compile(r"\bfrom\s*:?\s+(?P<x>[A-Z0-9][^()]{2,90}?)\s+to\s*:?\s+[A-Z0-9]", 0),
]
TRANSFEREE = [
    re.compile(r"Transferees?\s*:\s*(?P<y>.+?)" + ENDING, re.I),
    re.compile(r"\bTo\s*:?\s+(?P<y>[A-Z0-9][^();\[\]]{2,90}?)" + ENDING, 0),
]
FILED_BY = re.compile(r"Filed\s+by\s+(?:Transferee\s+)?(?P<y>[A-Z0-9][^();\[\]]{2,90}?)" + ENDING, re.I)
FILLER = re.compile(r"\b(?:transferee|transferor|assignee|assignor|creditor|the|as agent|as assignee of)\b", re.I)
SUFFIX = re.compile(r"[\s,]+(?:L\.?\s?L\.?\s?C|L\.?\s?P|Inc|Ltd|LTD|Corp|Co|N\.?A|L\.?L\.?P|S\.?A\.?R\.?L|Limited|SPV|Fund)\.?$", re.I)

# Who the buyers are. (regex, short name, type). Types:
#   shop   = trade-claim specialist: buys vendors' claims at a discount, small tickets, every case
#   fund   = distressed / credit hedge fund that underwrites recoveries (the interesting ones)
#   dealer = bank or broker trading desk (often the middleman for a fund)
BUYERS = [
    (r"argo partners", "Argo Partners", "shop"), (r"cherokee debt", "Cherokee Debt Acquisition", "shop"),
    (r"hain capital", "Hain Capital", "shop"), (r"cherokee acquisition", "Cherokee Debt Acquisition", "shop"), (r"bradford capital", "Bradford Capital", "shop"),
    (r"fair harbor", "Fair Harbor Capital", "shop"), (r"\basm capital", "ASM Capital", "shop"),
    (r"tannor", "Tannor Capital", "shop"), (r"\bcrg (?:financial|partners)", "CRG Financial", "shop"),
    (r"sierra (?:liquidity|bay)", "Sierra Liquidity", "shop"), (r"liquidity solutions", "Liquidity Solutions", "shop"),
    (r"\btrc (?:master|partners)", "TRC Partners", "shop"), (r"united states debt recovery|usdr", "US Debt Recovery", "shop"),
    (r"debt acquisition (?:company|group) of america|\bdaca\b", "Debt Acquisition Co. of America", "shop"),
    (r"claims recovery group", "Claims Recovery Group", "shop"), (r"revenue management", "Revenue Management", "shop"),
    (r"\bvonwin", "VonWin Capital", "shop"), (r"\bspcp group", "SPCP Group (Silver Point)", "fund"),
    (r"whitebox", "Whitebox Advisors", "fund"), (r"contrarian", "Contrarian Capital", "fund"),
    (r"olympus peak", "Olympus Peak", "fund"), (r"owl creek", "Owl Creek", "fund"),
    (r"silver point", "Silver Point", "fund"), (r"davidson kempner|\bdk (?:partners|trading)", "Davidson Kempner", "fund"),
    (r"anchorage", "Anchorage Capital", "fund"), (r"oaktree", "Oaktree", "fund"), (r"apollo", "Apollo", "fund"),
    (r"centerbridge", "Centerbridge", "fund"), (r"elliott (?:associates|international|management)", "Elliott", "fund"),
    (r"monarch (?:master|alternative|capital)", "Monarch", "fund"), (r"canyon (?:capital|value|partners|distressed)", "Canyon", "fund"),
    (r"king street", "King Street", "fund"), (r"solus", "Solus", "fund"), (r"mudrick", "Mudrick", "fund"),
    (r"marathon (?:asset|master|distressed|credit)", "Marathon", "fund"), (r"brigade", "Brigade", "fund"),
    (r"diameter", "Diameter", "fund"), (r"glendon", "Glendon", "fund"), (r"arena (?:investors|special|origination)", "Arena", "fund"),
    (r"knighthead", "Knighthead", "fund"), (r"redwood (?:master|capital|opportunity)", "Redwood Capital", "fund"),
    (r"aurelius", "Aurelius", "fund"), (r"saba capital", "Saba", "fund"), (r"baupost", "Baupost", "fund"),
    (r"attestor", "Attestor", "fund"), (r"bardin hill", "Bardin Hill", "fund"), (r"fortress", "Fortress", "fund"),
    (r"cyrus capital", "Cyrus", "fund"), (r"halcyon", "Halcyon", "fund"), (r"värde|varde", "Varde", "fund"),
    (r"taconic", "Taconic", "fund"), (r"carval", "CarVal", "fund"), (r"\bhbk\b", "HBK", "fund"),
    (r"sculptor", "Sculptor", "fund"), (r"phoenix investment|phoenix holdings", "Phoenix", "fund"),
    (r"pimco|pacific investment", "PIMCO", "fund"), (r"blackrock", "BlackRock", "fund"),
    (r"blue torch", "Blue Torch", "fund"), (r"stonehill", "Stonehill", "fund"), (r"axonic", "Axonic", "fund"),
    (r"newtyn", "Newtyn", "fund"), (r"\bpentwater", "Pentwater", "fund"), (r"caspian", "Caspian", "fund"),
    (r"goldman sachs", "Goldman Sachs", "dealer"), (r"jpmorgan|j\.?\s?p\.? morgan", "JPMorgan", "dealer"),
    (r"morgan stanley", "Morgan Stanley", "dealer"), (r"citigroup|citibank|\bciti\b", "Citi", "dealer"),
    (r"barclays", "Barclays", "dealer"), (r"jefferies", "Jefferies", "dealer"), (r"deutsche bank", "Deutsche Bank", "dealer"),
    (r"bank of america|merrill lynch|bofa", "Bank of America", "dealer"), (r"\bubs\b", "UBS", "dealer"),
    (r"nomura", "Nomura", "dealer"), (r"wells fargo", "Wells Fargo", "dealer"), (r"mizuho", "Mizuho", "dealer"),
    (r"seaport global", "Seaport Global", "dealer"), (r"imperial capital", "Imperial Capital", "dealer"),
    (r"oppenheimer", "Oppenheimer", "dealer"), (r"cantor fitzgerald", "Cantor Fitzgerald", "dealer"),
]
BUYER_RE = [(re.compile(p, re.I), n, t) for p, n, t in BUYERS]
FUNDISH = re.compile(r"master fund|opportunit|special situations|distressed|credit (?:partners|fund|opportunities)|"
                     r"capital (?:partners|management|master)|\bfund\b|\bL\.?P\.?$|investors|holdings", re.I)
TYPE_LABEL = {"shop": "trade-claim shop", "fund": "distressed fund", "dealer": "bank desk",
              "other_fund": "other fund / SPV", "other": "other / unknown"}


def clean(s):
    return D.clean(s)


def tidy_name(s):
    s = clean(re.sub(r"\s*\((?:[^()]*)\)", "", s or ""))
    s = FILLER.sub(" ", s)
    s = re.sub(r"\s+", " ", s).strip(" ,.;:-")
    for _ in range(2):
        s = SUFFIX.sub("", s).strip(" ,.;:-")
    return s[:80]


def classify_buyer(raw):
    """'Argo Partners II, LLC' -> ('Argo Partners', 'shop')."""
    for rx, name, kind in BUYER_RE:
        if rx.search(raw or ""):
            return name, kind
    name = tidy_name(raw)
    if not name:
        return "", "other"
    return name, ("other_fund" if FUNDISH.search(raw or "") else "other")


def is_transfer(text):
    t = text or ""
    return (bool(IS_TRANSFER.search(t)) and not NOT_TRANSFER.search(t)
            and not re.match(r"\s*(?:certificate|affidavit|declaration) of (?:service|mailing|publication)", t, re.I))


def parse_transfer(text):
    """One docket description -> who sold, who bought, how much. Fields may be blank."""
    t = clean(text)
    out = {"rule": "", "transferor": "", "buyer_raw": "", "amount": 0.0, "n_claims": 0, "claim_nos": ""}
    m = RULE.search(t)
    if m:
        out["rule"] = f"3001(e)({m.group(1)})"
    elif re.search(r"3001\s*\(\s*e\s*\)", t):
        out["rule"] = "3001(e)"
    for rx in TRANSFEROR:
        m = rx.search(t)
        if m:
            out["transferor"] = tidy_name(m.group("x"))
            break
    tail = t[m.end():] if m else t
    for rx in TRANSFEREE:
        m2 = rx.search(tail) or (rx.search(t) if rx.pattern.startswith("Transferee") else None)
        if m2:
            out["buyer_raw"] = clean(m2.group("y"))
            break
    if not out["buyer_raw"]:
        m3 = FILED_BY.search(t)
        if m3 and not AGENTS.search(m3.group("y")):
            out["buyer_raw"] = clean(m3.group("y"))
    nums = CLAIM_NO.findall(t)
    out["claim_nos"] = ";".join(dict.fromkeys(nums))
    amts = [float(a.replace(",", "")) for a in AMOUNT.findall(t)]
    if not amts:
        amts = [float(a.replace(",", "")) for a in DOLLARS.findall(t)][:1]
    out["amount"] = round(sum(amts), 2)
    out["n_claims"] = max(len(set(nums)), len(amts), 1)
    return out


# ===========================================================================
# 2. Collecting notices
# ===========================================================================
Q_TRANSFER = '("transfer of claim" OR "transfer of claims" OR "3001(e)" OR "assignment of claim") NOT worthlessness'
PDF_CACHE = os.path.join(OUT, "cache", "pdf.json")
PDF_STATE = {"read": 0, "max": 15}
AGENTS = re.compile(r"debtor|claims agent|kroll|stretto|epiq|omni|verita|kurtzman|donlin|\bbmc\b|ra global", re.I)


def doc_row(d, dk):
    """One CourtListener document (nested in a docket result, or flat) -> a notice row, or None."""
    desc = clean(d.get("description") or "")
    short = clean(d.get("short_description") or "")
    text = desc if is_transfer(desc) else (short if is_transfer(short) and not desc else "")
    if not text:
        return None
    return {"key": f"cl|{d.get('id') or (dk.get('docket_id'), d.get('entry_number'))}", "source": "CourtListener",
            "court": dk.get("court_id", ""), "case_name": clean(dk.get("caseName") or ""),
            "case_number": dk.get("docketNumber", ""), "docket_id": dk.get("docket_id"),
            "date": (d.get("entry_date_filed") or "")[:10], "entry": d.get("entry_number") or "", "text": text[:500],
            "url": "https://www.courtlistener.com" + (d.get("absolute_url") or ""),
            "pdf": (D.CL_STORAGE + d["filepath_local"]) if d.get("filepath_local") else ""}


def chapter_ok(dk):
    return str(dk.get("chapter") or "11") in ("11", "15", "")


def cl_dockets(q, court, pages):
    """Docket-level search (type=r): each Chapter 11 docket with up to 3 matching transfer notices."""
    params = {"type": "r", "q": q, "court": court, "order_by": "entry_date_filed desc"}
    dockets, nxt = [], None
    for p in range(pages):
        j = D.cl_get("search/", params) if p == 0 else (D.cl_get(nxt.replace(D.CL, ""), None) if nxt else None)
        if j is None:
            break
        for dk in j.get("results", []):
            if not chapter_ok(dk):
                continue
            rows = [r for r in (doc_row(d, dk) for d in dk.get("recap_documents") or []) if r]
            dockets.append({"dk": dk, "rows": rows, "more": bool(dk.get("more_docs"))})
        nxt = j.get("next")
        print(f"   docket page {p + 1}: {len(j.get('results', []))} dockets, {len(dockets)} Chapter 11 kept")
        if not nxt:
            break
    return dockets


def cl_docket_notices(dk, start, pages=2):
    """All transfer notices on one docket (type=rd, 20 a page)."""
    params = {"type": "rd", "order_by": "entry_date_filed desc",
              "q": f"docket_id:{dk.get('docket_id')} AND {Q_TRANSFER} AND entry_date_filed:[{start}T00:00:00Z TO *]"}
    rows, nxt = [], None
    for p in range(pages):
        j = D.cl_get("search/", params) if p == 0 else (D.cl_get(nxt.replace(D.CL, ""), None) if nxt else None)
        if j is None:
            break
        rows += [r for r in (doc_row(d, dk) for d in j.get("results", [])) if r]
        nxt = j.get("next")
        if not nxt:
            break
    return rows


def cl_sweep(days, pages, courts, deep):
    """Every recent claim-transfer notice in the big courts, grouped by case; the busiest cases get a full count."""
    start = (TODAY - dt.timedelta(days=days)).isoformat()
    dockets = cl_dockets(f"{Q_TRANSFER} AND entry_date_filed:[{start}T00:00:00Z TO *]", courts, pages)
    rows = []
    busy = sorted([x for x in dockets if x["more"]], key=lambda x: -len(x["rows"]))[:deep]
    for x in dockets:
        got = cl_docket_notices(x["dk"], start) if x in busy and D.CL_STATE["ok"] is not False else []
        rows += got or x["rows"]
    return rows


def cl_case(case, days):
    """Transfer notices for one war room case (all its jointly administered dockets)."""
    nw = W.words(case["name"])[:2]
    if not nw:
        return []
    court = D.COURT_IDS.get((case.get("court") or "").lower().strip(), "") or D.BIG_COURTS
    start = (TODAY - dt.timedelta(days=days)).isoformat()
    dockets = cl_dockets(f'caseName:("{" ".join(nw)}") AND {Q_TRANSFER} AND entry_date_filed:[{start}T00:00:00Z TO *]',
                         court, 1)
    rows = []
    for x in dockets:
        if not W.mentions(nw, x["dk"].get("caseName") or ""):
            continue
        rows += (cl_docket_notices(x["dk"], start) if x["more"] else []) or x["rows"]
    return rows


def pdf_names(rows):
    """Bare 'Transfer of Claim' lines don't name the buyer; the 1-3 page notice itself does. Read a few free copies."""
    cache = D.load_json(PDF_CACHE, {}) or {}
    for r in rows:
        if r.get("pdf_text") or not r.get("pdf"):
            continue
        k = r["key"]
        if k not in cache and D.ONLINE and PDF_STATE["read"] < PDF_STATE["max"] and not re.search(r"\bTo\b", r["text"]):
            blob, err = D.get(r["pdf"], binary=True, tries=1, timeout=40)
            PDF_STATE["read"] += 1
            cache[k] = clean(D.pdf_text(blob, max_pages=4))[:4000] if blob else ""
        r["pdf_text"] = cache.get(k, "")
    os.makedirs(os.path.dirname(PDF_CACHE), exist_ok=True)
    D.save_json(PDF_CACHE, cache)
    return rows


def from_pdf(t):
    """Buyer / seller / amount from the text of a transfer notice (official form B2100A)."""
    out = {}
    m = re.search(r"Name of Transferee\s*:?\s*(.{3,120}?)\s+Name of Transferor\s*:?\s*(.{3,120}?)\s+(?:Name and Address|Court Claim|Amount)", t, re.I)
    if m:
        out["buyer_raw"], out["transferor"] = clean(m.group(1)), tidy_name(m.group(2))
    else:
        for rx, name, kind in BUYER_RE:     # a known buyer anywhere in the notice
            if rx.search(t):
                out["buyer_raw"] = name
                break
    a = re.search(r"Amount of Claim(?: Transferred)?\s*:?\s*\$\s?([\d,]+(?:\.\d{1,2})?)", t, re.I)
    if a:
        out["amount"] = float(a.group(1).replace(",", ""))
    c = re.search(r"Court Claim\s*#?\s*\(if known\)\s*:?\s*(\d{1,6})|Claim No\.?\s*:?\s*(\d{1,6})", t, re.I)
    if c:
        out["claim_nos"] = c.group(1) or c.group(2)
    return out


def rss_rows(courts):
    """Same-day Chapter 11 transfer notices from the courts' free RSS feeds (they count trading; names are in the PDF)."""
    rows = []
    for code in courts:
        r, err = D.get(f"https://ecf.{code}.uscourts.gov/cgi-bin/rss_outside.pl", tries=2, timeout=40)
        if r is None:
            print(f"   RSS {code}: {err}")
            continue
        soup = BeautifulSoup(r.content, "xml")
        for it in soup.find_all("item"):
            title = clean(it.title.text if it.title else "")
            desc = clean(it.description.text if it.description else "")
            if not is_transfer(desc) or not re.search(r"Chapter:\s*(11|15)\b", desc):
                continue                  # Chapter 13 = people's cases (car loans, credit cards): skip
            m = re.match(r"\s*(\d{1,2}:)?(\d{2}-\d{3,6})(-\w*)?\s*(.*)", title)
            no, name = (m.group(2), m.group(4).strip()) if m else ("", title)
            when = TODAY.isoformat()
            try:
                when = D.parsedate_to_datetime(it.pubDate.text).date().isoformat()
            except Exception:
                pass
            link = clean(it.link.text if it.link else "")
            ent = re.search(r">(\d+)</a>\)?\s*$", it.description.text if it.description else "")
            rows.append({"key": f"rss|{code}|{no}|{ent.group(1) if ent else desc[:60]}", "source": "court RSS",
                         "court": code, "case_name": name, "case_number": no, "date": when,
                         "entry": ent.group(1) if ent else "", "text": re.sub(r"^.*?\[", "[", desc)[:300], "url": link})
        time.sleep(1)
    return rows


def docket_cache_rows():
    """Transfer notices already sitting in the docket reader's saved CourtListener pulls."""
    rows = []
    for p in glob.glob(os.path.join(ROOT, "data", "docket", "cache", "cl", "case_*.json")):
        got = D.load_json(p, {}) or {}
        dk = got.get("docket") or {}
        for e in got.get("entries", []):
            if is_transfer(e.get("desc", "")):
                rows.append({"key": f"cl|{e.get('id')}", "source": "CourtListener", "court": dk.get("court", ""),
                             "case_name": dk.get("name", ""), "case_number": dk.get("number", ""), "date": e.get("date", ""),
                             "entry": e.get("entry") or "", "text": e.get("desc", "")[:500], "url": e.get("url", "")})
    return rows


# ===========================================================================
# 3. Matching to war room cases and scoring
# ===========================================================================
def war_cases(cfg):
    p = os.path.join(WAR, "cases.csv")
    if not os.path.exists(p):
        return []
    rows = W.read_csv(p).to_dict("records")
    rows = [{k: ("" if str(v) == "nan" else v) for k, v in r.items()} for r in rows]
    live = [r for r in rows if str(r.get("stage")) in ("ch11", "confirmed", "rsa")]
    live.sort(key=lambda r: (str(r.get("featured")).lower() != "true", -float(r.get("score") or 0)))
    return live


def match_slug(name, cases, aliases):
    for c in cases:
        names = [c["name"]] + list(aliases.get(c["name"], []))
        if any(W.mentions(D.name_words(n)[:2], name) for n in names if D.name_words(n)):
            return c["slug"]
    return ""


def enrich(rows, cases, aliases):
    out = []
    pdfs = D.load_json(PDF_CACHE, {}) or {}
    for r in rows:
        p = parse_transfer(r["text"])
        ptxt = r.get("pdf_text") or pdfs.get(r["key"], "")
        if ptxt and not p["buyer_raw"]:
            p.update({k: v for k, v in from_pdf(ptxt).items() if v})
        if re.fullmatch(r"(?i)redacted|name on file|confidential|\[?sealed\]?", p["transferor"] or ""):
            p["transferor"] = "(name sealed)"
        buyer, kind = classify_buyer(p["buyer_raw"])
        f = FILED_BY.search(r["text"] or "")
        filer = clean(f.group("y")) if f and not AGENTS.search(f.group("y")) else ""
        if kind in ("other", "other_fund") and filer:   # "To SP Multi Claims Holdings. Filed by Cherokee Acquisition"
            fname, fkind = classify_buyer(filer)
            if fkind in ("shop", "fund", "dealer"):
                kind = fkind
                buyer = buyer or fname
        r = {k: v for k, v in r.items() if k not in ("pdf_text", "pdf", "docket_id")}
        r = dict(r, **p, buyer=buyer, buyer_type=kind, filed_by=filer)
        r["slug"] = r.get("slug") or match_slug(r.get("case_name", ""), cases, aliases)
        out.append(r)
    return out


def merge(old, new):
    df = pd.DataFrame(new, columns=COLS) if new else pd.DataFrame(columns=COLS)
    if len(df):
        df["first_seen"] = TODAY.isoformat()
    both = pd.concat([old, df], ignore_index=True) if len(old) else df
    if not len(both):
        return both, 0
    # keep the first time we saw a notice, but refresh the parsed fields from the newest code
    first = both.groupby("key")["first_seen"].min()
    both = both.drop_duplicates("key", keep="last").copy()
    both["first_seen"] = both["key"].map(first)
    return both.sort_values(["date", "key"], ascending=[False, True]), len(set(df["key"]) - set(old["key"] if len(old) else []))


def money(x):
    x = float(x or 0)
    if x >= 1e9:
        return f"${x / 1e9:.1f}bn"
    if x >= 1e6:
        return f"${x / 1e6:.1f}m"
    if x >= 1e3:
        return f"${x / 1e3:.0f}k"
    return f"${x:,.0f}" if x else "n/a"


def case_view(df, days, recent_days=30):
    """Numbers + flags for one case's transfers."""
    d = df[df["date"] >= (TODAY - dt.timedelta(days=days)).isoformat()].copy()
    if not len(d):
        return None
    d["amount"] = pd.to_numeric(d["amount"], errors="coerce").fillna(0)
    rec = d[d["date"] >= (TODAY - dt.timedelta(days=recent_days)).isoformat()]
    prior = d[(d["date"] < (TODAY - dt.timedelta(days=recent_days)).isoformat())
              & (d["date"] >= (TODAY - dt.timedelta(days=2 * recent_days)).isoformat())]
    named = d[d["buyer"].astype(str).str.len() > 0]
    by = (named.groupby(["buyer", "buyer_type"]).agg(n=("key", "count"), amt=("amount", "sum"), last=("date", "max"))
          .reset_index().sort_values(["n", "amt"], ascending=False))
    types = named["buyer_type"].value_counts().to_dict()
    v = {"n": len(d), "n_recent": len(rec), "n_prior": len(prior), "amount": float(d["amount"].sum()),
         "n_amount": int((d["amount"] > 0).sum()), "buyers": by.to_dict("records"), "types": types,
         "last": d["date"].max(), "first": d["date"].min(), "rules": d["rule"].value_counts().to_dict(), "flags": []}
    top = v["buyers"][0] if v["buyers"] else None
    funds = [b for b in v["buyers"] if b["buyer_type"] == "fund"]
    if funds:
        v["flags"].append(("fund", "Distressed fund buying", ", ".join(b["buyer"] for b in funds[:4])))
    if top and (top["n"] >= 3 or top["amt"] >= 1_000_000) and len(named) >= 3:
        share = top["n"] / max(len(named), 1)
        v["flags"].append(("accumulate", "One buyer piling in",
                           f"{top['buyer']} ({TYPE_LABEL.get(top['buyer_type'], '')}): {top['n']} of {len(named)} named "
                           f"transfers ({share:.0%}), {money(top['amt'])} disclosed"))
    if v["n_recent"] >= 5 and v["n_recent"] >= 2 * max(v["n_prior"], 1):
        v["flags"].append(("surge", "Trading speeding up", f"{v['n_recent']} in the last {recent_days} days vs {v['n_prior']} before"))
    if any(b["buyer_type"] == "dealer" for b in v["buyers"]):
        v["flags"].append(("dealer", "Bank desks in the flow",
                           ", ".join(b["buyer"] for b in v["buyers"] if b["buyer_type"] == "dealer")[:120]))
    if types and set(types) <= {"shop", "other"}:
        v["flags"].append(("shops", "Only trade-claim shops", ", ".join(b["buyer"] for b in v["buyers"][:3])))
    return v


WHY_FLAG = {
    "fund": (
        "Likely why: (1) the fund thinks the claim will recover more than the price it paid (it has done the "
        "waterfall and sees value the sellers don't); (2) it wants votes in a class to shape the plan; (3) it is "
        "building a position in the class likely to get the equity (the fulcrum).",
        "So what: a fund buying unsecured claims is a vote of confidence in unsecured recoveries. Find which class "
        "the claims sit in and compare with the plan's recovery estimate; a big gap is a pitchable view."),
    "accumulate": (
        "Likely why: (1) building a blocking stake: a class accepts a plan only with 2/3 of the dollars and more than "
        "half of the holders voting, so owning just over 1/3 of the dollars lets one buyer veto it; (2) a cheap entry "
        "into the reorganized equity; (3) a shop running a volume program (many small claims, low conviction).",
        "So what: check the class size in the claims register or disclosure statement. If the buyer is near 1/3, "
        "expect them at the negotiating table (better treatment for their class, or a holdout fight)."),
    "surge": (
        "Likely why: (1) a plan or disclosure statement just gave a recovery estimate, so claims are easier to price; "
        "(2) the claims bar date passed, so filed claims are now tradeable under Rule 3001(e)(2); (3) vendors cashing "
        "out before year end or because the case is dragging.",
        "So what: buyers are paying for the recovery the plan implies. If you think the plan's numbers are too "
        "rosy (or too low), that disagreement is the trade."),
    "dealer": (
        "Likely why: the bank is usually a middleman (riskless principal): it buys from the seller and passes the "
        "claim to a fund client, so the real buyer shows up in a later transfer from the bank.",
        "So what: watch for the next notice moving the claim from the bank to a fund; that names the real buyer."),
    "shops": (
        "Likely why: vendors want cash now rather than waiting months for a plan payout; trade-claim shops buy at a "
        "discount to the expected recovery and diversify across many cases.",
        "So what: routine liquidity, weak signal on its own. The discount shops pay is not public, but steady buying "
        "means they expect unsecured creditors to get something."),
    "quiet": (
        "Likely why: (1) a prepack that pays trade creditors in full (nothing worth selling); (2) the case is too new "
        "(claims trade after schedules or the bar date); (3) CourtListener has not copied the notices yet.",
        "So what: no read-through. Check the plan's treatment of general unsecured claims: 'unimpaired' explains the silence."),
}


# ===========================================================================
# 4. Writing it up
# ===========================================================================
def section_md(case, v, rows):
    L = ["## Claims trading: who is buying", ""]
    if not v:
        why, so = WHY_FLAG["quiet"]
        L += [f"No claim transfer notices (Rule 3001(e)) found for this case yet.", "", f"> {why}", f"> {so}", ""]
        return "\n".join(L)
    L.append(f"**{v['n']} claim transfers** since {v['first']} ({v['n_recent']} in the last 30 days); "
             f"{money(v['amount'])} disclosed across {v['n_amount']} notices. Latest: {v['last']}.")
    mix = ", ".join(f"{TYPE_LABEL.get(k, k)} {n}" for k, n in sorted(v["types"].items(), key=lambda x: -x[1]))
    if mix:
        L.append(f"Buyer mix: {mix}.")
    L.append("")
    for k, title, detail in v["flags"]:
        why, so = WHY_FLAG[k]
        L += [f"- **{title}:** {detail}", f"  - {why}", f"  - {so}"]
    if v["flags"]:
        L.append("")
    if v["buyers"]:
        L += ["| Buyer | Type | Transfers | $ disclosed | Latest |", "|---|---|---|---|---|"]
        for b in v["buyers"][:8]:
            L.append(f"| {b['buyer']} | {TYPE_LABEL.get(b['buyer_type'], '')} | {b['n']} | {money(b['amt'])} | {b['last']} |")
        L.append("")
    L += ["Latest notices:", ""]
    for r in rows[:6]:
        who = f"{r['transferor'] or 'seller not shown'} -> {r['buyer'] or 'buyer not shown'}"
        amt = f", {money(r['amount'])}" if float(r["amount"] or 0) else ""
        L.append(f"- {r['date']}: {who}{amt} {('(' + r['rule'] + ')') if r['rule'] else ''} [docket]({r['url']})")
    L += ["", "_Rule 3001(e)(2) = a filed proof of claim changed hands; (e)(1) = a claim on the debtor's schedules. "
          "Amounts are face value, not the price paid (prices are private)._", ""]
    return "\n".join(L)


START, END = "<!-- claims:start -->", "<!-- claims:end -->"


def inject(case_path, section):
    if not os.path.exists(case_path):
        return False
    md = open(case_path, encoding="utf-8").read()
    md = re.sub(re.escape(START) + r".*?" + re.escape(END) + r"\n*", "", md, flags=re.S)
    block = f"{START}\n{section}\n{END}\n\n"
    for anchor in ("## Timeline", "## Advisors", "## Newsletter coverage", "## Headlines", "## What to watch next"):
        i = md.find("\n" + anchor)
        if i >= 0:
            md = md[: i + 1] + block + md[i + 1:]
            break
    else:
        md = md.rstrip() + "\n\n" + block
    with open(case_path, "w", encoding="utf-8") as f:
        f.write(md)
    return True


def latest_md(df, cases, views, days, health):
    rec = df[df["date"] >= (TODAY - dt.timedelta(days=days)).isoformat()].copy()
    rec["amount"] = pd.to_numeric(rec["amount"], errors="coerce").fillna(0)
    L = [f"# Claims trading watch ({TODAY.isoformat()})", "",
         "Who is buying bankruptcy claims, read from the free court notices every buyer must file (Bankruptcy Rule "
         "3001(e)). Trade-claim shops buying is routine; distressed funds buying, or one buyer piling into one case, "
         "is the signal. Amounts are face value; the prices paid are private.", ""]
    L += [f"## War room cases", ""]
    any_case = False
    for c in cases:
        v = views.get(c["slug"])
        if not v:
            continue
        any_case = True
        flags = "; ".join(t for _, t, _ in v["flags"]) or "routine"
        top = v["buyers"][0]["buyer"] if v["buyers"] else "n/a"
        L.append(f"- **{c['name']}**: {v['n']} transfers ({v['n_recent']} in 30 days), {money(v['amount'])} disclosed, "
                 f"top buyer {top}. Signals: {flags}. [case file](../warroom/cases/{c['slug']}.md)")
    if not any_case:
        L.append("- No transfer notices found yet for the live war room cases.")
    L.append("")
    flag_lines = []
    for c in cases:
        v = views.get(c["slug"])
        for k, title, detail in (v or {}).get("flags", []):
            if k != "shops":
                why, so = WHY_FLAG[k]
                flag_lines += [f"- {title}: {c['name']} ({detail})", f"  - {so}"]
    if flag_lines:
        L += ["## Signals worth a look", ""] + flag_lines + [""]

    L += [f"## Most active buyers, all courts (last {days} days)", ""]
    named = rec[rec["buyer"].astype(str).str.len() > 0]
    if len(named):
        g = (named.groupby(["buyer", "buyer_type"])
             .agg(n=("key", "count"), amt=("amount", "sum"),
                  cases=("case_name", lambda s: "; ".join(list(dict.fromkeys(W.key(x).title() for x in s if x))[:4])))
             .reset_index().sort_values(["n", "amt"], ascending=False))
        L += ["| Buyer | Type | Transfers | $ disclosed | Cases |", "|---|---|---|---|---|"]
        for _, b in g.head(15).iterrows():
            L.append(f"| {b['buyer']} | {TYPE_LABEL.get(b['buyer_type'], '')} | {b['n']} | {money(b['amt'])} | {b['cases']} |")
    else:
        L.append("- No named buyers found in this window.")
    L.append("")

    L += [f"## Most traded cases, all courts (last {days} days)", ""]
    if len(rec):
        rec["case"] = rec["case_name"].map(lambda x: W.key(x).title() if x else "unknown")
        g = (rec.groupby("case").agg(n=("key", "count"), amt=("amount", "sum"),
                                     funds=("buyer_type", lambda s: int((s == "fund").sum())),
                                     court=("court", "first"), in_war=("slug", lambda s: any(bool(x) for x in s)))
             .reset_index().sort_values("n", ascending=False))
        L += ["| Case | Court | Transfers | $ disclosed | Fund buys | In war room |", "|---|---|---|---|---|---|"]
        for _, r in g.head(12).iterrows():
            L.append(f"| {r['case']} | {r['court']} | {r['n']} | {money(r['amt'])} | {r['funds']} | {'yes' if r['in_war'] else 'no'} |")
        L += ["", "_A busy case that is not in the war room yet is a candidate: pin it in warroom.yaml._"]
    else:
        L.append("- No transfer notices in this window.")
    L.append("")
    L += ["---", "_Health: " + " · ".join(f"{k} {v}" for k, v in health.items()) + "._", ""]
    return "\n".join(L)


# ===========================================================================
# 5. Run
# ===========================================================================
def run(offline=False, debug=False):
    D.ONLINE = not offline
    cfg = W.load_cfg()
    aliases = cfg.get("aliases", {})
    days = int(cfg.get("claims_days", 120))
    sweep_days = int(cfg.get("claims_sweep_days", 21))
    os.makedirs(OUT, exist_ok=True)
    cases = war_cases(cfg)[: int(cfg.get("claims_cases", 8))]
    print(f"Claims watch: {len(cases)} live court cases")
    health = {}
    # CourtListener's free account allows 125 calls a DAY, shared with the docket reader (up to 45) and
    # other trackers. docket.py's helper stops at 45 calls per run; start this run's counter so it
    # stops after claims_max_calls instead.
    D.CL_STATE["calls"] = max(0, 45 - int(cfg.get("claims_max_calls", 25)))
    raw = docket_cache_rows()
    health["docket-reader notices"] = len(raw)
    if not offline:
        with open(os.path.join(ROOT, "credit.yaml")) as f:
            courts = list((yaml.safe_load(f) or {}).get("bankruptcy", {}).get("courts", {}) or {})
        r = rss_rows(courts)
        health["court RSS notices"] = len(r)
        raw += r
        s = cl_sweep(sweep_days, int(cfg.get("claims_sweep_pages", 4)), D.BIG_COURTS, int(cfg.get("claims_sweep_deep", 6)))
        health["CourtListener sweep"] = len(s)
        raw += s
        n_case = 0
        for c in [c for c in cases if c.get("stage") in ("ch11", "confirmed")]:
            got = cl_case(c, days)
            for g in got:
                g["slug"] = c["slug"]
            print(f"   {c['name']}: {len(got)} transfer notices")
            n_case += len(got)
            raw += got
            if D.CL_STATE["ok"] is False:
                break
        health["CourtListener per-case"] = n_case
        health["CourtListener calls"] = D.CL_STATE["calls"] - max(0, 45 - int(cfg.get("claims_max_calls", 25)))
        health["CourtListener"] = ("working" if D.CL_STATE["ok"] else
                                   f"not reachable ({D.CL_STATE['err'] or 'no calls'})")
    if debug:
        with open(os.path.join(OUT, "debug_samples.txt"), "w", encoding="utf-8") as f:
            for r in raw[:80]:
                f.write(r["text"] + "\n---\n")
    if not offline and D.CL_STATE["ok"] is False and "rate" in D.CL_STATE["err"]:
        try:   # say why CourtListener refused (the run log shows it), so a quota problem is easy to spot
            tok = os.environ.get("COURTLISTENER_TOKEN", "").strip()
            r = requests.get(D.CL + "search/", params={"type": "r", "q": "test"}, timeout=30,
                             headers={"Authorization": f"Token {tok}"} if tok else {})
            print(f"   CourtListener says: HTTP {r.status_code}, Retry-After {r.headers.get('Retry-After')}, {r.text[:200]!r}")
            health["CourtListener retry-after"] = r.headers.get("Retry-After") or "n/a"
        except requests.RequestException:
            pass
    if not offline:
        raw = pdf_names(raw)
        health["notice PDFs read"] = PDF_STATE["read"]
    rows = enrich(raw, cases, aliases)
    p = os.path.join(OUT, "transfers.csv")
    old = W.read_csv(p) if os.path.exists(p) else pd.DataFrame(columns=COLS)
    old = old.reindex(columns=COLS).fillna("")
    if len(old):   # re-read old notices with the newest parser (so fixes apply to history)
        redo = enrich(old.to_dict("records"), cases, aliases)
        old = pd.DataFrame(redo, columns=COLS).fillna("")
    df, n_new = merge(old, rows)
    df = df.reindex(columns=COLS).fillna("")
    df.to_csv(p, index=False)
    health["new notices"] = n_new
    health["notices kept"] = len(df)
    named = (df["buyer"].astype(str).str.len() > 0).sum() if len(df) else 0
    health["buyer named"] = f"{named}/{len(df)}"

    views = {}
    for c in cases:
        sub = df[df["slug"] == c["slug"]].sort_values("date", ascending=False)
        v = case_view(sub, days) if len(sub) else None
        views[c["slug"]] = v
        sec = section_md(c, v, sub.to_dict("records"))
        inject(os.path.join(WAR, "cases", f"{c['slug']}.md"), sec)
        D.save_json(os.path.join(OUT, f"{c['slug']}.json"),
                    {"slug": c["slug"], "name": c["name"], "date": TODAY.isoformat(), "view": v,
                     "why": {k: WHY_FLAG[k] for k, _, _ in (v or {}).get("flags", [])},
                     "latest": sub.head(10).to_dict("records")})
    md = latest_md(df, cases, views, max(sweep_days, 30), health)
    with open(os.path.join(OUT, "LATEST.md"), "w", encoding="utf-8") as f:
        f.write(md)
    os.makedirs(os.path.join(OUT, "reports"), exist_ok=True)
    with open(os.path.join(OUT, "reports", f"{TODAY.isoformat()}.md"), "w", encoding="utf-8") as f:
        f.write(md)
    print(" · ".join(f"{k} {v}" for k, v in health.items()))
    return df, views


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--offline", action="store_true", help="no internet: rebuild from saved transfers only")
    ap.add_argument("--debug", action="store_true", help="also save raw notice text to data/claims/debug_samples.txt")
    a = ap.parse_args()
    run(offline=a.offline, debug=a.debug)
    sys.exit(0)
