"""
catalysts.py: find the dates when the market will LEARN something about a company.

A pitch is stronger when it can say "the market finds out on March 4" instead of
"eventually". Judges always ask "what's the catalyst, and when?". This file collects
those dates for one ticker, from free sources only:

    WHAT                          WHERE IT COMES FROM (all free, no keys)
    next earnings date            Yahoo Finance (yfinance), cross-checked against the company's
                                  own earnings 8-Ks a year ago (a date later than usual is a
                                  classic warning sign)
    ex-dividend / dividend date   Yahoo Finance
    debt maturities               SEC XBRL "maturity wall" (principal due in each of the next 5
                                  years) + every "x% Senior Notes due 20XX" named in the 10-K/10-Q
                                  + credit facility / term loan maturity dates
    IPO lock-up expiry            the IPO prospectus (424B4) on SEC EDGAR: pricing date + the
                                  lock-up length written in it (usually 180 days)
    annual meeting                the latest proxy (DEF 14A); next year's estimated if passed
    FDA decision (PDUFA) dates,   the company's own filings and press releases (SEC full-text
    advisory committees, trial    search), read sentence by sentence: any sentence with a
    data readouts, NDA/BLA        catalyst word AND a future time ("PDUFA date of March 15,
    submissions, investor days,   2027", "topline data in the first half of 2027", "expected
    deal closings                 to close in Q2 2027") becomes an event, with the quote as proof
    trial completion dates        ClinicalTrials.gov: primary completion date of active Phase 2/3
                                  studies (data usually comes 1-6 months later)

Every event has a "how sure" label:
    exact      a specific day the company or exchange stated
    estimated  calculated (lock-up = pricing + 180 days, earnings from last year's pattern)
    window     a period management guided to ("first half of 2027")
    year       only a year is known (bond maturities)

Used by catalysts_watch.py (the weekly GitHub run). To try one ticker yourself:
    python -m altdata.catalysts PODD
"""
import datetime as dt
import html as _html
import os
import re
import sys
import time
from collections import Counter

import pandas as pd

from .common import get, get_json

TODAY = dt.date.today()

# =============================================================================
# 1. Reading time expressions ("first half of 2027") into date windows
# =============================================================================
_MONTH_NAMES = ["january", "february", "march", "april", "may", "june", "july", "august",
                "september", "october", "november", "december"]
_MON = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?"
_ORD = {"first": 1, "1st": 1, "second": 2, "2nd": 2, "third": 3, "3rd": 3, "fourth": 4, "4th": 4}
_YR = r"((?:19|20)\d\d)"
_YR2 = r"((?:20)?\d\d)"     # 2027 or 27
_YRN = r"(?:19|20)\d\d"     # a year, not captured


def _month_num(s):
    s = s.lower().rstrip(".")[:3]
    return [m[:3] for m in _MONTH_NAMES].index(s) + 1


def _year(s):
    y = int(s)
    return y + 2000 if y < 100 else y


def _month_end(y, m):
    return (dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1))


def _win(y, m1, m2):
    return dt.date(y, m1, 1), _month_end(y, m2)


# Each pattern: (regex, function(match) -> (start, end, precision, label)). Order matters:
# the most specific patterns go first and a span already matched is not matched again.
_PATTERNS = [
    # March 15, 2027 / Mar. 15 2027 / 15 March 2027
    (re.compile(rf"\b({_MON})\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+{_YR}\b", re.I),
     lambda m: (dt.date(int(m.group(3)), _month_num(m.group(1)), int(m.group(2))),) * 2 + ("exact", m.group(0))),
    (re.compile(rf"\b(\d{{1,2}})\s+({_MON})\s+{_YR}\b", re.I),
     lambda m: (dt.date(int(m.group(3)), _month_num(m.group(2)), int(m.group(1))),) * 2 + ("exact", m.group(0))),
    # first quarter of (fiscal) 2027 / fourth calendar quarter 2026
    (re.compile(rf"\b(first|second|third|fourth|1st|2nd|3rd|4th)\s+(?:calendar\s+|fiscal\s+)?quarter\s+(?:of\s+)?(?:(?:the\s+)?(fiscal)\s+(?:year\s+)?)?{_YR}\b", re.I),
     lambda m: _win(int(m.group(3)), 3 * _ORD[m.group(1).lower()] - 2, 3 * _ORD[m.group(1).lower()]) + ("window", m.group(0))),
    # Q1 2027 / Q1'27 / 1Q27 / 1Q 2027
    (re.compile(rf"\bQ([1-4])\s*(?:of\s+)?(?:FY\s*)?['’]?{_YR2}\b", re.I),
     lambda m: _win(_year(m.group(2)), 3 * int(m.group(1)) - 2, 3 * int(m.group(1))) + ("window", m.group(0))),
    (re.compile(rf"\b([1-4])Q\s*['’]?{_YR2}\b", re.I),
     lambda m: _win(_year(m.group(2)), 3 * int(m.group(1)) - 2, 3 * int(m.group(1))) + ("window", m.group(0))),
    # first half of 2027 / second half 2026 / 1H27 / H1 2027
    (re.compile(rf"\b(first|second|1st|2nd)\s+half\s+(?:of\s+)?(?:(?:the\s+)?fiscal\s+(?:year\s+)?)?{_YR}\b", re.I),
     lambda m: _win(int(m.group(2)), 1 if _ORD[m.group(1).lower()] == 1 else 7, 6 if _ORD[m.group(1).lower()] == 1 else 12) + ("window", m.group(0))),
    (re.compile(rf"\b([12])H\s*['’]?{_YR2}\b|\bH([12])\s*['’]?{_YR2}\b", re.I),
     lambda m: (lambda h, y: _win(y, 1 if h == 1 else 7, 6 if h == 1 else 12))(
         int(m.group(1) or m.group(3)), _year(m.group(2) or m.group(4))) + ("window", m.group(0))),
    # mid-2027 / middle of 2027
    (re.compile(rf"\b(?:mid-?|middle\s+of\s+)(?:calendar\s+|fiscal\s+)?{_YR}\b", re.I),
     lambda m: _win(int(m.group(1)), 5, 8) + ("window", m.group(0))),
    # early 2027 / beginning of 2027
    (re.compile(rf"\b(?:early|beginning\s+of)\s+(?:calendar\s+|fiscal\s+)?{_YR}\b", re.I),
     lambda m: _win(int(m.group(1)), 1, 4) + ("window", m.group(0))),
    # late 2027 / end of 2027 / year-end 2027 / by the end of 2027
    (re.compile(rf"\b(?:late|(?:the\s+)?end\s+of|year[- ]end)\s+(?:calendar\s+|fiscal\s+)?{_YR}\b", re.I),
     lambda m: _win(int(m.group(1)), 9, 12) + ("window", m.group(0))),
    # March 2027 (a month)
    (re.compile(rf"\b({_MON})\s+(?:of\s+)?{_YR}\b", re.I),
     lambda m: _win(int(m.group(2)), _month_num(m.group(1)), _month_num(m.group(1))) + ("window", m.group(0))),
    # in 2027 / during 2027 (whole year, weakest)
    (re.compile(rf"\b(?:in|during|by)\s+(?:calendar\s+|fiscal\s+(?:year\s+)?)?{_YR}\b", re.I),
     lambda m: _win(int(m.group(1)), 1, 12) + ("year", m.group(0))),
]


def find_times(text):
    """
    Every time expression in a sentence, as dicts with start/end dates, precision and the
    words matched. Example: "topline data in the first half of 2027" ->
    [{'start': 2027-01-01, 'end': 2027-06-30, 'precision': 'window', 'text': 'first half of 2027'}]
    """
    taken, out = [], []
    for rx, fn in _PATTERNS:
        for m in rx.finditer(text):
            if any(m.start() < e and m.end() > s for s, e in taken):
                continue
            try:
                start, end, prec, label = fn(m)
            except (ValueError, IndexError):     # "February 30" and other junk
                continue
            taken.append((m.start(), m.end()))
            out.append({"start": start, "end": end, "precision": prec, "text": label.strip(), "pos": m.start()})
    return sorted(out, key=lambda x: x["pos"])


def strip_times(text):
    """The sentence with every date/quarter/half removed (used to recognise the SAME sentence
    next week even after the company changes the date in it, i.e. a delay)."""
    for rx, _ in _PATTERNS:
        text = rx.sub(" ", text)
    text = re.sub(r"\d[\d,.]*", " ", text.lower())
    return re.sub(r"[^a-z]+", " ", text).strip()


# =============================================================================
# 2. Small SEC helpers
# =============================================================================
def raw_text(html):
    """Fast HTML -> text that KEEPS tables (debt notes are often only named inside tables)."""
    html = re.sub(r"(?is)<(script|style|ix:header)[^>]*>.*?</\1>", " ", html)
    html = re.sub(r"(?i)<br\s*/?>|</(p|div|tr|li|h\d)>", "\n", html)
    text = _html.unescape(re.sub(r"<[^>]+>", " ", html)).replace("\xa0", " ")
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    return re.sub(r"\n\s*\n+", "\n", text)


def fetch(url):
    time.sleep(0.2)    # stay far below the SEC's 10 requests/second
    return raw_text(get(url, timeout=90).text)


def sentences(text):
    out = []
    for para in text.split("\n"):
        for s in re.split(r"(?<=[.!?;])\s+(?=[A-Z\"“(•])", para.strip()):
            s = s.strip(" •-–—")
            if 6 <= len(s.split()) <= 120:
                out.append(s)
    return out


def _event(ticker, typ, title, start, end=None, precision="exact", detail="", source="", url=""):
    return {"ticker": ticker, "type": typ, "title": title, "date": pd.Timestamp(start).date(),
            "date_end": pd.Timestamp(end or start).date(), "precision": precision,
            "detail": detail, "source": source, "url": url}


# =============================================================================
# 3. Earnings and dividends
# =============================================================================
def yahoo_calendar(ticker):
    """Next earnings date and dividend dates from Yahoo Finance. Returns a list of events."""
    import yfinance as yf
    cal = yf.Ticker(ticker).calendar or {}
    ev = []
    eds = [d for d in (cal.get("Earnings Date") or []) if d]
    if eds:
        eds = sorted(pd.Timestamp(d).date() for d in eds)
        exact = len(eds) == 1 or eds[0] == eds[-1]
        extra = []
        cur = "$" if not re.search(r"\.[A-Z]{1,3}$", ticker) else ""
        unit = "M" if cur else "M (local currency)"
        if cal.get("Earnings Average"):
            extra.append(f"Street EPS est. {cal['Earnings Average']:.2f}")
        if cal.get("Revenue Average"):
            extra.append(f"revenue est. {cur}{cal['Revenue Average'] / 1e6:,.0f}{unit}")
        ev.append(_event(ticker, "Earnings", "Next earnings report", eds[0], eds[-1],
                         "estimated" if exact else "window",
                         ("Yahoo's date: may be Yahoo's own estimate until the company announces it, so confirm "
                          "on the investor relations page. " if exact else
                          "Yahoo shows a range: not announced yet. ") + "; ".join(extra),
                         "Yahoo Finance", f"https://finance.yahoo.com/quote/{ticker}"))
    for key, name in (("Ex-Dividend Date", "Ex-dividend date"), ("Dividend Date", "Dividend paid")):
        d = cal.get(key)
        if d and pd.Timestamp(d).date() >= TODAY - dt.timedelta(days=3):
            ev.append(_event(ticker, "Dividend", name, d, source="Yahoo Finance",
                             url=f"https://finance.yahoo.com/quote/{ticker}"))
    return ev


def earnings_pattern(ftable, ticker):
    """
    Estimate the next earnings date from when the company reported a year earlier
    (8-K item 2.02 dates + 364 days, which keeps the same weekday). Returns an event or None.
    """
    rel = ftable[(ftable["form"] == "8-K") & ftable["items"].fillna("").str.contains("2.02", regex=False)]
    if rel.empty:
        return None
    dates = sorted(pd.to_datetime(rel["filed"]).dt.date)
    future = [d + dt.timedelta(days=364) for d in dates if d + dt.timedelta(days=364) >= TODAY - dt.timedelta(days=2)]
    if not future:
        return None
    nxt = min(future)
    ago = nxt - dt.timedelta(days=364)
    return _event(ticker, "Earnings", "Next earnings report (from last year's timing)", nxt,
                  precision="estimated",
                  detail=f"Reported the same quarter last year on {ago:%b %d, %Y}; same weekday a year later.",
                  source="SEC 8-K item 2.02 history",
                  url=rel[pd.to_datetime(rel["filed"]).dt.date == ago]["url"].iloc[0])


# =============================================================================
# 4. Debt maturities
# =============================================================================
_XBRL_BUCKETS = [
    ("LongTermDebtMaturitiesRepaymentsOfPrincipalInNextTwelveMonths", 1),
    ("LongTermDebtMaturitiesRepaymentsOfPrincipalInYearTwo", 2),
    ("LongTermDebtMaturitiesRepaymentsOfPrincipalInYearThree", 3),
    ("LongTermDebtMaturitiesRepaymentsOfPrincipalInYearFour", 4),
    ("LongTermDebtMaturitiesRepaymentsOfPrincipalInYearFive", 5),
    ("LongTermDebtMaturitiesRepaymentsOfPrincipalAfterYearFive", 6),
]


def maturity_wall(cik):
    """
    Principal due in each of the next 5 fiscal years (+ 'after year 5'), from the latest
    10-K's XBRL data. Returns a DataFrame (fiscal_year, due_musd) or an empty one.
    """
    facts = get_json(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json")
    gaap = facts.get("facts", {}).get("us-gaap", {})
    rows = []
    for concept, n in _XBRL_BUCKETS:
        pts = [p for p in gaap.get(concept, {}).get("units", {}).get("USD", []) if p.get("form", "").startswith("10-K")]
        if pts:
            p = max(pts, key=lambda p: (p["end"], p.get("filed", "")))
            rows.append({"n": n, "fy_end": p["end"], "due_musd": p["val"] / 1e6, "filed": p.get("filed")})
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    latest = df["fy_end"].max()           # keep only the newest 10-K's set
    df = df[df["fy_end"] == latest].sort_values("n")
    base = pd.Timestamp(latest)
    df["fiscal_year"] = [f"FY{(base + pd.DateOffset(years=n)).year}" if n < 6 else
                         f"after FY{(base + pd.DateOffset(years=5)).year}" for n in df["n"]]
    df["as_of"] = latest
    return df[["fiscal_year", "due_musd", "as_of"]].reset_index(drop=True)


_NOTE_RE = re.compile(
    r"(\d{1,2}(?:\.\d{1,4})?)\s?%\s+"
    r"((?:(?:Convertible|Exchangeable|Senior|Secured|Unsecured|Subordinated|Second[- ]Lien|First[- ]Lien|"
    r"Lien|Guaranteed|Fixed[- ]Rate|Green|Sustainability[- ]Linked|PIK|Toggle|Cash)\s+)*)"
    r"(Notes|Debentures|Bonds)\s+due\s+(?:(" + _MON + r")\s+(\d{1,2}),?\s+)?" + _YR, re.I)
_FACILITY_RE = re.compile(
    r"((?:revolving\s+credit|credit|term\s+loan|ABL|asset[- ]based)\s+(?:facility|agreement|loan)s?|term\s+loan\s+[A-Z]\b)"
    r"[^.;]{0,250}?\b(?:matur\w*|expir\w*|terminat\w*|due)\s+(?:on\s+|in\s+)?(" + _MON + r"\s+\d{1,2},?\s+" + _YRN + r")",
    re.I)


def debt_instruments(text, ticker, url):
    """Every named bond/note and credit facility maturity in a filing's text."""
    notes = {}
    for m in _NOTE_RE.finditer(text):
        coupon, kind, noun, mon, day, yr = m.groups()
        yr = int(yr)
        if yr < TODAY.year or yr > TODAY.year + 40:
            continue
        kind = re.sub(r"\s+", " ", kind or "").strip().title()
        name = f"{float(coupon):g}% {kind + ' ' if kind else ''}{noun.title()} due {yr}"
        # Same bond written two ways (5.875% in the text, 5.88% in a table): one entry.
        key = f"{round(float(coupon) + 1e-9, 2):.2f}|{'conv' if 'Conv' in kind or 'Exch' in kind else ''}|{yr}"
        if key in notes and len(name) <= len(notes[key]["title"]) and not (mon and day):
            continue
        if mon and day:
            try:
                d = dt.date(yr, _month_num(mon), int(day))
            except ValueError:
                d = None
        else:
            d = None
        if key not in notes or d or notes[key]["precision"] != "exact":
            notes[key] = _event(ticker, "Debt maturity", name, d or dt.date(yr, 1, 1), d or dt.date(yr, 12, 31),
                                "exact" if d else "year",
                                "Convertible: watch dilution / refinancing before this date." if "convert" in key else
                                "Refinancing usually starts 12-24 months before maturity.",
                                "SEC filing text", url)
    for m in _FACILITY_RE.finditer(text):
        what, when = m.group(1), m.group(2)
        t = find_times(when)
        if not t or t[0]["end"] < TODAY:
            continue
        name = re.sub(r"\s+", " ", what).strip().title() + " matures"
        key = name.lower() + str(t[0]["start"])
        notes.setdefault(key, _event(ticker, "Debt maturity", name, t[0]["start"], precision="exact",
                                     detail=m.group(0)[:300], source="SEC filing text", url=url))
    return list(notes.values())


# =============================================================================
# 5. IPO lock-up expiry and annual meeting
# =============================================================================
def lockup(ftable, ticker, lookback_days=420):
    """If the company IPO'd recently, when do insiders' shares unlock?"""
    p = ftable[ftable["form"].isin(["424B4", "424B1"])].copy()
    p["filed_d"] = pd.to_datetime(p["filed"]).dt.date
    p = p[p["filed_d"] >= TODAY - dt.timedelta(days=lookback_days)]
    out = []
    for _, row in p.head(2).iterrows():
        text = fetch(row["url"])
        lens = Counter()
        for s in sentences(text):
            if re.search(r"lock[- ]?up", s, re.I):
                for n in re.findall(r"\b(\d{2,3})\s*days\b", s):
                    if 30 <= int(n) <= 400:
                        lens[int(n)] += 1
        if not lens:
            continue
        n = lens.most_common(1)[0][0]
        priced = row["filed_d"] - dt.timedelta(days=1)    # prospectus is dated the pricing day
        d = priced + dt.timedelta(days=n)
        if d >= TODAY - dt.timedelta(days=7):
            out.append(_event(ticker, "Lock-up expiry", f"{n}-day lock-up ends (offering priced ~{priced:%b %d, %Y})",
                              d, precision="estimated",
                              detail="Insiders and pre-IPO holders can sell after this. Check the prospectus for "
                                     "early-release triggers (e.g. after an earnings report if the stock is up).",
                              source=f"SEC {row['form']}", url=row["url"]))
    return out


def annual_meeting(ftable, ticker):
    p = ftable[ftable["form"] == "DEF 14A"]
    if p.empty:
        return []
    row = p.iloc[0]
    head = fetch(row["url"])[:40000]
    m = re.search(r"annual\s+meeting[^.]{0,250}?\b(?:held|be\s+held|take\s+place)[^.]{0,120}?("
                  + _MON + r"\s+\d{1,2},?\s+" + _YRN + r")", head, re.I | re.S)
    if not m:
        return []
    t = find_times(m.group(1))
    if not t:
        return []
    d = t[0]["start"]
    if d >= TODAY:
        return [_event(ticker, "Annual meeting", "Annual shareholder meeting", d, detail="Votes, proposals, activist slates.",
                       source="SEC DEF 14A", url=row["url"])]
    nxt = d + dt.timedelta(days=364)
    if nxt >= TODAY:
        return [_event(ticker, "Annual meeting", "Annual shareholder meeting (estimated from last year)",
                       nxt, precision="estimated", detail=f"Last one was {d:%b %d, %Y}. Nomination deadlines for activists "
                       "are usually 90-120 days before.", source="SEC DEF 14A", url=row["url"])]
    return []


# =============================================================================
# 6. Guided catalysts in the company's own words
# =============================================================================
# category: (SEC full-text search phrases, regex a sentence must match)
GUIDED = {
    "FDA decision": (['"PDUFA"', '"target action date"'],
                     r"PDUFA|target action date|goal date"),
    "FDA advisory committee": (['"advisory committee meeting"'],
                               r"advisory committee"),
    "Regulatory submission": (['"NDA submission"', '"BLA submission"', '"submit an NDA"', '"submit a BLA"', '"510(k) submission"'],
                              r"\b(s?NDA|s?BLA|MAA|510\(k\)|PMA|De Novo)\b"),
    "Clinical data": (['"topline data"', '"top-line data"', '"topline results"', '"data readout"'],
                      r"top[- ]?line|readout|read[- ]out|interim (analysis|data)"),
    "Investor day": (['"investor day"', '"capital markets day"', '"analyst day"'],
                     r"investor day|capital markets day|analyst day|investor event"),
    "Deal closing": (['"expected to close"', '"expected to be completed"'],
                     r"expected to (close|be completed|be consummated)|anticipate[sd]? (closing|completing)|closing is expected"),
    "Product launch": (['"expect to launch"', '"expected to launch"', '"commercial launch"'],
                       r"\blaunch"),
}
# Things that look like catalysts but aren't (legal boilerplate, past events).
_NOISE = re.compile(r"\b(was|were|had been|has been|occurred|held on|completed on|closed on|received)\b.{0,40}$|"
                    r"forward-looking statements|incorporated by reference|exhibit \d", re.I)


def efts_hits(cik, phrase, start, forms="8-K,10-Q,10-K,6-K", max_hits=40):
    data = get_json("https://efts.sec.gov/LATEST/search-index",
                    params={"q": phrase, "forms": forms, "dateRange": "custom", "ciks": f"{cik:010d}",
                            "startdt": start, "enddt": TODAY.isoformat()})
    out = []
    for h in data.get("hits", {}).get("hits", [])[:max_hits]:
        s = h["_source"]
        adsh, fname = h["_id"].split(":", 1)
        out.append({"filed": s.get("file_date"), "form": s.get("form") or s.get("file_type"),
                    "url": f"https://www.sec.gov/Archives/edgar/data/{cik}/{adsh.replace('-', '')}/{fname}"})
    return out


def guided_catalysts(cik, ticker, lookback_days=240, max_docs=14, categories=None):
    """
    Search the company's own filings and press releases from the last ~8 months for catalyst
    words, then keep sentences that also name a FUTURE date or period. The newest mention of
    each catalyst wins (so if they pushed a date, you see the new one and the old one is
    reported as 'moved' by the weekly run).
    """
    start = (TODAY - dt.timedelta(days=lookback_days)).isoformat()
    docs = {}
    cats = {k: v for k, v in GUIDED.items() if not categories or k in categories}
    for cat, (phrases, _) in cats.items():
        for ph in phrases:
            for h in efts_hits(cik, ph, start):
                docs.setdefault(h["url"], h)
            time.sleep(0.15)
    ranked = sorted(docs.values(), key=lambda h: h["filed"] or "", reverse=True)[:max_docs]
    found, failed = {}, []
    for h in ranked:
        try:
            text = fetch(h["url"])
        except Exception as e:     # noqa: BLE001
            failed.append(f"{h['url']}: {e}")
            continue
        if os.environ.get("CATALYST_DEBUG"):
            print(f"   DEBUG doc {h['form']} {h['url']} chars={len(text)} sentences={len(sentences(text))}")
            print("   DEBUG head:", re.sub(r"\s+", " ", text[:300]))
        lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
        for i, ln in enumerate(lines):
            if not re.search(r"(upcoming|following|will (present|participate)).{0,100}(investor|conference|event|meeting)s?\b.{0,60}:\s*$", ln, re.I):
                continue
            for item in lines[i + 1:i + 9]:
                ts = [t for t in find_times(item) if t["precision"] == "exact" and t["end"] >= TODAY]
                if not ts or len(item) > 300:
                    continue
                key = ("Investor conference", strip_times(item)[:120])
                if key not in found:
                    found[key] = dict(_event(ticker, "Investor conference", f"Presents: {item[:110]}", ts[0]["start"],
                                             precision="exact", detail=item, source=f"{h['form']} filed {h['filed']}",
                                             url=h["url"]), mentions=1, key_text=key[1])
        for s in sentences(text):
            for cat, (_, rx) in cats.items():
                if not re.search(rx, s, re.I) or _NOISE.search(s):
                    continue
                if os.environ.get("CATALYST_DEBUG"):
                    print(f"   DEBUG [{cat}] times={[t['text'] for t in find_times(s)]} :: {s[:300]}")
                times = [t for t in find_times(s) if t["end"] >= TODAY and t["start"] <= TODAY + dt.timedelta(days=1100)]
                if not times:
                    continue
                t = min(times, key=lambda t: ({"exact": 0, "window": 1, "year": 2}[t["precision"]], t["start"]))
                key = (cat, strip_times(s)[:120])
                if key in found:                    # older filing saying the same thing
                    found[key]["mentions"] += 1
                    continue
                quote = s if len(s) <= 400 else s[:400] + "..."
                found[key] = dict(_event(ticker, cat, f"{cat}: {t['text']}", t["start"], t["end"], t["precision"],
                                         quote, f"{h['form']} filed {h['filed']}", h["url"]),
                                  mentions=1, key_text=key[1])
                break    # one category per sentence
    # Collapse the same catalyst + same window said in different words.
    best = {}
    for e in found.values():
        k = (e["type"], e["date"], e["date_end"])
        if k not in best or e["mentions"] > best[k]["mentions"]:
            best[k] = e
    print(f"   guided: {len(docs)} filings matched, read {len(ranked) - len(failed)}, "
          f"{len(found)} dated sentences, {len(best)} catalysts")
    if failed and len(failed) == len(ranked):
        raise RuntimeError(f"could not read any of {len(failed)} filings, e.g. {failed[0][:150]}")
    return list(best.values())


# =============================================================================
# 7. Clinical trials nearing completion
# =============================================================================
ACTIVE = {"RECRUITING", "ACTIVE_NOT_RECRUITING", "ENROLLING_BY_INVITATION", "NOT_YET_RECRUITING"}


def trial_completions(sponsor, ticker, months_ahead=24, all_phases=False):
    from .gov import clinical_trials
    df = clinical_trials(sponsor=sponsor, max_studies=500)
    out = []
    if df.empty:
        return out
    for _, r in df.iterrows():
        if r["status"] not in ACTIVE or not r["primary_completion"]:
            continue
        if not all_phases and not re.search(r"PHASE[23]", r["phase"] or ""):
            continue
        pc = str(r["primary_completion"])
        d0 = pd.Timestamp(pc).date()
        d1 = d0 if len(pc) == 10 else _month_end(d0.year, d0.month)
        if d1 < TODAY or d0 > TODAY + dt.timedelta(days=30 * months_ahead):
            continue
        phase = (r["phase"] or "").replace("PHASE", "Phase ").replace("NA", "Device/other") or "Study"
        out.append(_event(ticker, "Trial completion", f"{phase} primary completion: {r['title'][:90]}",
                          d0, d1, "exact" if len(pc) == 10 else "window",
                          f"{r['nct_id']}, {r['status'].replace('_', ' ').lower()}, enrollment {r['enrollment']}. "
                          "Results usually 1-6 months after primary completion.",
                          "ClinicalTrials.gov", f"https://clinicaltrials.gov/study/{r['nct_id']}"))
    return out


# =============================================================================
# 8. Market-wide dates (computed, no download)
# =============================================================================
def third_friday(y, m):
    d = dt.date(y, m, 15)
    return d + dt.timedelta(days=(4 - d.weekday()) % 7)


def market_dates(months_ahead=6):
    out = []
    y, m = TODAY.year, TODAY.month
    for _ in range(months_ahead + 1):
        if m in (3, 6, 9, 12):
            d = third_friday(y, m)
            if d >= TODAY:
                out.append(_event("MARKET", "Index rebalance", "S&P quarterly rebalance + quad witching (after close)", d,
                                  detail="Index adds/drops announced ~1-2 weeks before take effect now; heavy volume.",
                                  source="computed (third Friday of Mar/Jun/Sep/Dec)"))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


# =============================================================================
# 9. Everything for one ticker
# =============================================================================
def collect(ticker, cfg=None, log=print):
    """
    All catalysts for one ticker. cfg (optional dict) can hold:
        sponsor: "Insulet Corporation"   (ClinicalTrials.gov sponsor name)
        skip: [guided, debt, ...]         (sections to leave out)
    Returns (events, maturity_wall_df, errors). One failing source never stops the others.
    """
    cfg = cfg or {}
    skip = set(cfg.get("skip") or [])
    events, errors, wall = [], [], pd.DataFrame()

    def attempt(name, fn):
        if name in skip:
            return None
        try:
            return fn()
        except Exception as e:     # noqa: BLE001 (keep going no matter what)
            errors.append(f"{ticker} {name}: {type(e).__name__}: {str(e)[:200]}")
            log(f"  ! {name} failed: {e}")
            return None

    yh = attempt("yahoo", lambda: yahoo_calendar(ticker)) or []
    events += yh

    is_sec = not re.search(r"\.[A-Z]{1,3}$", ticker) or ticker.upper().endswith((".A", ".B"))
    cik = attempt("sec_lookup", lambda: __import__("altdata.edgar", fromlist=["cik_for"]).cik_for(ticker)) if is_sec else None
    if cik:
        from .langdiff import filings_table
        ft = attempt("sec_filings", lambda: filings_table(ticker))
        if ft is not None and len(ft):
            pat = attempt("earnings_pattern", lambda: earnings_pattern(ft, ticker))
            if pat:
                yahoo_e = [e for e in yh if e["type"] == "Earnings"]
                if not yahoo_e:
                    events.append(pat)
                else:
                    diff = (yahoo_e[0]["date"] - pat["date"]).days
                    if diff >= 7:
                        yahoo_e[0]["detail"] += (f" LATER than usual: last year's timing points to {pat['date']:%b %d} "
                                                 f"({diff} days earlier). Late reports can signal trouble.")
                        yahoo_e[0]["flag"] = "late vs. last year"
                    elif diff <= -7:
                        yahoo_e[0]["detail"] += f" Earlier than last year's pattern ({pat['date']:%b %d})."
            events += attempt("lockup", lambda: lockup(ft, ticker)) or []
            events += attempt("annual_meeting", lambda: annual_meeting(ft, ticker)) or []

            def debt():
                out = []
                for form in ("10-K", "10-Q"):
                    rows = ft[ft["form"] == form]
                    if len(rows):
                        url = rows.iloc[0]["url"]
                        out += debt_instruments(fetch(url), ticker, url)
                seen, uniq = set(), []
                for e in out:
                    k = e["title"].lower()
                    if k not in seen:
                        seen.add(k)
                        uniq.append(e)
                return uniq
            events += attempt("debt", debt) or []
        w = attempt("debt", lambda: maturity_wall(cik))
        if w is not None:
            wall = w
        events += attempt("guided", lambda: guided_catalysts(cik, ticker, categories=cfg.get("categories"))) or []
    if cfg.get("sponsor"):
        events += attempt("trials", lambda: trial_completions(cfg["sponsor"], ticker,
                                                              all_phases=bool(cfg.get("all_trial_phases")))) or []
    for e in cfg.get("manual") or []:
        try:
            events.append(_event(ticker, e.get("type", "Manual"), e["title"], e["date"], e.get("date_end"),
                                 e.get("precision", "exact"), e.get("note", ""), "you (catalysts.yaml)", e.get("url", "")))
        except Exception as ex:   # noqa: BLE001
            errors.append(f"{ticker} manual event {e}: {ex}")
    return events, wall, errors


if __name__ == "__main__":
    t = sys.argv[1] if len(sys.argv) > 1 else "PODD"
    ev, wall, errs = collect(t)
    df = pd.DataFrame(ev).sort_values("date")
    print(df[["date", "precision", "type", "title"]].to_string(index=False))
    print(wall.to_string(index=False) if len(wall) else "(no XBRL maturity table)")
    print("\n".join(errs))
