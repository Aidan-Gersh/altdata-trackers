"""
lawsuit_watch.py: the LAWSUIT RADAR. New securities class actions and big commercial suits
against public companies that are NOT in bankruptcy, each with a "why it matters" note.

What it does, in plain English (weekdays on GitHub's free computers, no Claude credits):
  1. Reads the press releases plaintiff law firms put out ("Rosen Law Firm reminds ACME
     investors of the lead plaintiff deadline"). They name the ticker, the class period (the
     dates the company allegedly misled investors) and the deadline. Found through Bing and
     Google News RSS, then each release is opened to read the details.
  2. Searches CourtListener (free copy of the federal court system, PACER) for new securities
     cases and big commercial suits (antitrust, patent, fraud, trade secrets) where a public
     company is a party. Uses the COURTLISTENER_TOKEN secret.
  3. Searches SEC filings for companies disclosing that they have been sued (8-Ks).
  4. Groups everything by company, looks up the stock drop the suit is about (Yahoo prices),
     drops companies already in bankruptcy, and writes a why-it-matters note per case.
Output: data/lawsuits/LATEST.md (+ cases.csv history). Settings: lawsuits.yaml. Guide: LAWSUITS.md.

    python lawsuit_watch.py            # normal run
    python lawsuit_watch.py --offline  # rebuild the report from saved history only (no internet)
"""
import argparse
import csv
import datetime as dt
import json
import os
import re
import sys
import time
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import requests
import yaml

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "data" / "lawsuits"
CASES_CSV = OUT / "cases.csv"
TODAY = dt.date.today()
DEBUG = os.environ.get("LAWSUIT_DEBUG") == "1"
ONLINE = True
CL = "https://www.courtlistener.com/api/rest/v4/"
UA = f"altdata-watchers lawsuit radar {os.environ.get('ALTDATA_CONTACT', 'student research')}"
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": UA})

COLS = ["key", "ticker", "company", "kind", "filed", "class_start", "class_end", "deadline", "court",
        "firms", "n_firms", "topics", "other_side", "suit_type", "side", "sources", "links", "headline",
        "drop", "since", "mcap", "first_seen", "last_seen"]


# ===========================================================================
# 1. Small helpers
# ===========================================================================
def clean(s):
    return re.sub(r"\s+", " ", str(s or "")).strip()


def cell(s, n=120):
    s = clean(s).replace("|", "/")
    return s if len(s) <= n else s[: n - 1] + "…"


def read_csv(path):
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv(path, cols, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def num(x, default=None):
    try:
        v = float(x)
        return default if v != v else v
    except (TypeError, ValueError):
        return default


def get(url, params=None, headers=None, tries=2, timeout=40):
    if not ONLINE:
        return None, "offline"
    err = ""
    for i in range(tries):
        try:
            r = SESSION.get(url, params=params, headers=headers or {}, timeout=timeout)
            if r.status_code in (429, 500, 502, 503, 504):
                err = f"HTTP {r.status_code}"
                time.sleep(4 * (i + 1))
                continue
            if r.status_code != 200:
                return None, f"HTTP {r.status_code}"
            return r, ""
        except requests.RequestException as e:
            err = type(e).__name__
            time.sleep(3)
    return None, err


MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
DATE = rf"(?:{MONTHS})\.?\s+\d{{1,2}},?\s+\d{{4}}"


def to_date(s):
    s = clean(s).replace(",", "").replace(".", "")
    for fmt in ("%B %d %Y", "%b %d %Y"):
        try:
            return dt.datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            pass
    return ""


# ===========================================================================
# 2. Company names <-> tickers (SEC's list of every listed company)
# ===========================================================================
SUFFIX = re.compile(r"\b(?:the|inc|incorporated|corp|corporation|co|company|ltd|limited|plc|holdings?|group|"
                    r"sa|nv|ag|se|llc|lp|l\.?p|n\.?v|s\.?a|class [ab]|common stock|ordinary shares|adr|ads|et al)\b")
TICKERS = {}       # ticker -> (cik, title)
NAME_TO_TICKER = {}


def norm(name):
    s = clean(name).lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = SUFFIX.sub(" ", s)
    return re.sub(r"\s+", " ", s).strip()


def load_tickers():
    cache = OUT / "cache" / "company_tickers.json"
    data = None
    if cache.exists() and (time.time() - cache.stat().st_mtime) < 6 * 86400:
        data = json.loads(cache.read_text())
    else:
        r, err = get("https://www.sec.gov/files/company_tickers.json")
        if r is not None:
            data = r.json()
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps(data))
        elif cache.exists():
            data = json.loads(cache.read_text())
    for v in (data or {}).values():
        t = v["ticker"].upper()
        TICKERS.setdefault(t, (int(v["cik_str"]), v["title"]))
        n = norm(v["title"])
        if n and n not in NAME_TO_TICKER:         # first listed = main share class
            NAME_TO_TICKER[n] = t
    return bool(data)


def ticker_for_name(name):
    """Strict name match: exact after removing Inc/Corp/etc. Avoids 'Apple Hospitality' -> AAPL."""
    n = norm(name)
    if not n or len(n) < 3:
        return ""
    if n in NAME_TO_TICKER:
        return NAME_TO_TICKER[n]
    words = n.split()
    for k in range(len(words) - 1, 1, -1):       # "acme widgets international" -> "acme widgets"
        t = NAME_TO_TICKER.get(" ".join(words[:k]))
        if t:
            return t
    return ""


# ===========================================================================
# 3. Reading a law firm press release
# ===========================================================================
EXCH = r"(?:NASDAQ|Nasdaq|NYSE|NYSE American|NYSE MKT|AMEX|OTC[A-Z]*|NasdaqGS|NasdaqGM|NasdaqCM|CBOE)"
TICKER_RE = re.compile(rf"\(?\b{EXCH}\s*:\s*\"?([A-Z][A-Z0-9]{{0,4}}(?:\.[A-Z])?)\b")
TITLE_TAIL = re.compile(r"\s[-–—]\s*([A-Z][A-Z0-9]{0,4}(?:\.[A-Z])?)\s*$")
CLASS_RE = re.compile(rf"(?:between|from)\s+({DATE})\s*(?:,|and|through|to|-|–)\s*(?:and\s+)?({DATE})", re.I)
DEADLINE_RE = re.compile(rf"(?:deadline|no later than|on or before|have until|by)\D{{0,60}}?({DATE})|({DATE})\s+(?:lead plaintiff )?deadline", re.I)
COURT_RE = re.compile(r"(?:United States|U\.S\.) District Court for the ((?:Northern|Southern|Eastern|Western|Central|Middle)?\s*District of [A-Z][a-zA-Z ]+?)(?=[,.;(]| and | on | under | captioned| alleging| styled|$)")
COMPANY_RE = re.compile(rf"([A-Z][\w&.,'’\- ]{{1,70}}?)\s*\(\s*(?:\"[^\"]+\"\s*or\s*\"[^\"]+\"\s*)?(?:\"the Company\"\s*or\s*)?{EXCH}\s*:")

# Plaintiff firms. "Institutional" firms file for pension funds and drop weak cases; "volume"
# firms advertise almost every stock drop; "merger" firms mostly chase deal votes.
FIRMS = {
    "institutional": ["Robbins Geller", "Bernstein Litowitz", "Labaton", "Kessler Topaz", "Saxena White",
                      "Bleichmar Fonti", "Hagens Berman", "Berger Montague", "Scott+Scott", "Scott & Scott",
                      "Grant & Eisenhofer", "Cohen Milstein", "Lieff Cabraser", "Motley Rice", "Block & Leviton",
                      ],
    "volume": ["Rosen Law", "Pomerantz", "Levi & Korsinsky", "Faruqi", "Bragar Eagel", "Schall Law", "Gross Law",
               "Portnoy Law", "Bronstein, Gewirtz", "Bronstein Gewirtz", "Howard G. Smith", "Frank R. Cruz",
               "Kirby McInerney", "Bernstein Liebhard", "Johnson Fistel", "Holzer & Holzer", "DJS Law",
               "Hall Law", "Edelson Lechtzin", "Zhang Investor Law", "Kuehn Law", "Lewis Kahn", "Thornton Law",
               "Law Offices of Frank R. Cruz", "Wolf Haldenstein", "Glancy Prongay", "Glancy", "Kaplan Fox", "SueWallSt",
               "Robbins LLP", "Kahn Swick"],
    "merger": ["Halper Sadeh", "Monteverde", "Brodsky & Smith", "Ademi", "Rigrodsky", "Wohl & Fruchter",
               "Ademi Firm", "Juan Monteverde", "Rowley Law", "Weiss Law"],
}
FIRM_ALIAS = {"Scott & Scott": "Scott+Scott", "Bronstein Gewirtz": "Bronstein, Gewirtz", "Ademi Firm": "Ademi",
              "Juan Monteverde": "Monteverde", "Law Offices of Frank R. Cruz": "Frank R. Cruz",
              "Glancy": "Glancy Prongay"}
FIRM_TIER = {f: t for t, fs in FIRMS.items() for f in fs}

# What the suit says went wrong (first match wins the label order in the report)
TOPICS = [
    ("restatement / accounting", r"restat|accounting (?:error|irregular|practice)|internal control|material weakness|"
                                 r"revenue recognition|non-reliance|auditor|10-K (?:delay|late)|late filing|NT 10"),
    ("short-seller report", r"short[- ]seller|short report|Hindenburg|Muddy Waters|Spruce Point|Grizzly|Culper|"
                            r"Wolfpack|Fuzzy Panda|Kerrisdale|Bleecker Street|Iceberg Research|Morpheus|J Capital|"
                            r"Blue Orca|Viceroy|Gotham City|Scorpion Capital|Citron"),
    ("regulator / DOJ probe", r"subpoena|SEC investigation|Department of Justice|DOJ|FTC|investigation by the|"
                              r"civil investigative demand|Wells notice|raid"),
    ("FDA / clinical", r"\bFDA\b|clinical (?:trial|hold|data)|Complete Response Letter|\bCRL\b|warning letter|"
                       r"recall|Phase [123I]"),
    ("guidance cut / weak demand", r"guidance|outlook|forecast|demand|missed|weaker[- ]than|slowdown|lowered|"
                                   r"preliminary results|sales decline"),
    ("product safety / outage", r"outage|data breach|cyber|defect|safety|crash|fire|contaminat"),
    ("merger / deal", r"merger|acquisition|buyout|take[- ]private|proposed sale|tender offer|shareholder vote"),
    ("going concern / debt", r"going concern|default|covenant|liquidity|bankrupt"),
]


def firms_in(text):
    found = set()
    for f in FIRM_TIER:
        if f.lower() in text.lower():
            found.add(FIRM_ALIAS.get(f, f))
    return found


def topics_in(text):
    return [name for name, pat in TOPICS if re.search(pat, text, re.I)]


ALLEGE = re.compile(r"(?:according to the (?:lawsuit|complaint)|the (?:lawsuit|complaint) alleges|alleges that|"
                    r"allegedly|defendants (?:made|throughout|failed)|the truth (?:emerged|was revealed|began)|"
                    r"what happened|case details|why is|on [A-Z][a-z]+ \d{1,2}, \d{4}, [A-Z])", re.I)


def allegation_text(body):
    """The paragraph(s) saying what went wrong, not the boilerplate around them."""
    m = ALLEGE.search(body or "")
    if m:
        return body[max(0, m.start() - 200): m.start() + 2200]
    return (body or "")[:2500]


def kind_of(text, title=""):
    tl = title.lower()
    if re.search(r"deadline|lead plaintiff|class action (?:lawsuit |suit )?(?:has been |was |is )?filed|lawsuit filed|"
                 r"files? (?:a )?(?:securities )?class action|sued|faces securities class action", tl):
        return "class action"
    if "investigat" in tl:
        if re.search(r"merger|buyout|take[- ]private|sale|to be acquired|shareholder vote|fair", tl + text.lower()[:600]):
            return "merger objection"
        return "investigation"
    t = text.lower()
    if re.search(r"proposed settlement|settlement hearing|notice of (?:pendency and )?(?:proposed )?settlement", t[:400]):
        return "settlement"
    if re.search(r"\bderivative\b", t) and "class action" not in t:
        return "derivative"
    filed = re.search(r"class action (?:lawsuit |complaint |suit )?(?:has been |was )?filed|lead plaintiff|"
                      r"securities class action|class period|deadline", t)
    if filed and not re.search(r"\binvestigat\w* (?:potential|possible|claims)", t[:300]):
        return "class action"
    if re.search(r"merger|buyout|take[- ]private|proposed sale|sale of|to be acquired|shareholder vote|fair(?:ness| to (?:share|stock)holders)", t[:400]):
        return "merger objection"
    if "investigat" in t:
        return "investigation"
    return "class action" if filed else "other"


def parse_release(title, body=""):
    """Everything we can read from a press release headline (+ body when we could open it)."""
    text = f"{title}\n{body}"
    head = f"{title}\n{(body or '')[:2000]}"
    m = TICKER_RE.search(text)
    tick = m.group(1) if m else ""
    if not tick:
        m2 = TITLE_TAIL.search(title)
        tick = m2.group(1) if m2 else ""
    comp = ""
    mc = COMPANY_RE.search(text)
    if mc:
        comp = re.sub(r"^.*?(?:investors? (?:of|in)|shareholders? of|against|Reminds|Encourages|Announces|Alerts?|Notifies)\s+",
                      "", clean(mc.group(1)), flags=re.I).strip(" ,(")
    cp = CLASS_RE.search(body or title)
    dl = DEADLINE_RE.search(text)
    court = COURT_RE.search(body)
    return {
        "ticker": tick, "company": comp[:80],
        "class_start": to_date(cp.group(1)) if cp else "", "class_end": to_date(cp.group(2)) if cp else "",
        "deadline": to_date(dl.group(1) or dl.group(2)) if dl else "",
        "court": clean(court.group(1)) if court else "",
        "firms": firms_in(head), "topics": topics_in(allegation_text(body) if body else title), "kind": kind_of(text, title),
    }


# ===========================================================================
# 4. Sources
# ===========================================================================
def news_items(q, days):
    """Headlines from Bing News RSS (real article links) and Google News RSS (more coverage)."""
    from bs4 import BeautifulSoup
    out = []
    for engine in ("bing", "google"):
        if engine == "bing":
            r, err = get("https://www.bing.com/news/search", params={"q": q, "format": "rss", "count": 100})
        else:
            r, err = get("https://news.google.com/rss/search",
                         params={"q": f"{q} when:{days}d", "hl": "en-US", "gl": "US", "ceid": "US:en"})
        if r is None:
            out.append({"_err": f"{engine}: {err}"})
            continue
        soup = BeautifulSoup(r.content, "xml")
        for i in soup.find_all("item"):
            pub = ""
            if i.pubDate:
                try:
                    pub = parsedate_to_datetime(i.pubDate.text).date().isoformat()
                except Exception:  # noqa: BLE001
                    pass
            if pub and pub < (TODAY - dt.timedelta(days=days)).isoformat():
                continue
            link = clean(i.link.text if i.link else "")
            if "bing.com" in link and "url=" in link:
                link = parse_qs(urlparse(link).query).get("url", [link])[0]
            desc = BeautifulSoup(i.description.text, "html.parser").get_text(" ") if i.description else ""
            out.append({"date": pub, "title": clean(i.title.text if i.title else ""), "desc": clean(desc),
                        "url": link, "engine": engine})
    return out


def decode_gnews(url, cache):
    """Google News RSS links are coded redirects. Ask Google for the real address (2 small calls)."""
    m = re.search(r"news\.google\.com/(?:rss/)?articles/([^?/]+)", url or "")
    if not m:
        return url
    key = "gn:" + m.group(1)
    if key in cache:
        return cache[key] or url
    from urllib.parse import quote
    from bs4 import BeautifulSoup
    gid, real = m.group(1), ""
    try:
        r, err = get(f"https://news.google.com/rss/articles/{gid}", tries=1, timeout=20)
        div = BeautifulSoup(r.text, "html.parser").select_one("c-wiz > div[jscontroller]") if r is not None else None
        if div is not None and div.get("data-n-a-sg"):
            inner = ('["garturlreq",[["X","X",["X","X"],null,null,1,1,"US:en",null,1,null,null,null,null,null,0,1],'
                     f'"X","X",1,[1,1,1],1,1,null,0,0,null,0],"{gid}",{div.get("data-n-a-ts")},"{div.get("data-n-a-sg")}"]')
            body = "f.req=" + quote(json.dumps([[["Fbv4je", inner]]]))
            pr = SESSION.post("https://news.google.com/_/DotsSplashUi/data/batchexecute", data=body, timeout=20,
                              headers={"Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"})
            if pr.status_code == 200:
                parsed = json.loads(pr.text.split("\n\n")[1])[:-2]
                real = json.loads(parsed[0][2])[1]
        time.sleep(0.4)
    except Exception as e:  # noqa: BLE001
        if DEBUG:
            print("   google link decode failed:", type(e).__name__, str(e)[:100])
    cache[key] = real
    return real or url


def release_body(url, cache):
    """Open a press release page (GlobeNewswire, PR Newswire, Business Wire, ACCESS Newswire...)."""
    if not url or "news.google.com" in url:
        return ""
    if url in cache:
        return cache[url]
    from bs4 import BeautifulSoup
    r, err = get(url, tries=1, timeout=25)
    if r is None:
        cache[url] = ""
        return ""
    soup = BeautifulSoup(r.content, "html.parser")
    for s in soup(["script", "style", "nav", "footer", "header"]):
        s.decompose()
    main = soup.find("article") or soup.find("div", class_=re.compile("main-body|release-body|bw-release|article")) or soup
    txt = clean(main.get_text(" "))[:12000]
    cache[url] = txt
    return txt


def source_news(cfg, status, cache):
    rows, errs, n_items, opened, decoded = [], [], 0, 0, 0
    per_engine = {}
    seen_urls = set()
    for q in cfg.get("news_queries", []):
        for it in news_items(q, cfg.get("days", 10)):
            if "_err" in it:
                errs.append(it["_err"])
                continue
            key = it["url"] or it["title"]
            if key in seen_urls:
                continue
            seen_urls.add(key)
            n_items += 1
            per_engine[it["engine"]] = per_engine.get(it["engine"], 0) + 1
            body = ""
            if opened < 150 and (TICKER_RE.search(it["title"]) or TITLE_TAIL.search(it["title"]) or "class action" in it["title"].lower()):
                if "news.google.com" in it["url"]:
                    it["url"] = decode_gnews(it["url"], cache)
                    decoded += "news.google.com" not in it["url"]
                body = release_body(it["url"], cache)
                opened += 1
            p = parse_release(it["title"], body or it.get("desc", ""))
            if not p["ticker"]:
                continue
            if p["ticker"] in TICKERS:                      # the SEC's name beats whatever the release said
                p["company"] = TICKERS[p["ticker"]][1]
            p["has_body"] = bool(body)
            p.update({"date": it["date"], "headline": it["title"], "url": it["url"], "src": "law firm release"})
            if DEBUG and "investigat" in it["title"].lower():
                print(f"   investigation-type headline -> {p['kind']}: {it['title'][:140]}")
            if DEBUG and len(rows) < 6:
                print("   sample release:", json.dumps({k: (sorted(v) if isinstance(v, set) else v) for k, v in p.items()})[:600])
            rows.append(p)
        time.sleep(1)
    status.append(f"Law firm press releases ({', '.join(f'{k} {v}' for k, v in per_engine.items()) or 'no'} headlines): "
                  f"{len(rows)} with a ticker; decoded {decoded} Google links; read {sum(1 for r in rows if r.get('has_body'))} full releases" + (f"; errors: {', '.join(sorted(set(errs)))[:160]}" if errs else ""))
    return rows


CL_STATE = {"ok": None, "calls": 0, "err": ""}


def cl_get(path, params):
    if CL_STATE["ok"] is False or CL_STATE["calls"] >= 30:
        return None
    tok = os.environ.get("COURTLISTENER_TOKEN", "").strip()
    hdr = {"Authorization": f"Token {tok}"} if tok else {}
    CL_STATE["calls"] += 1
    r, err = get(CL + path, params=params, headers=hdr, tries=1, timeout=60)
    if err == "HTTP 429":
        print("   CourtListener says slow down; waiting 65s")
        time.sleep(65)
        r, err = get(CL + path, params=params, headers=hdr, tries=1, timeout=60)
        if err == "HTTP 429":
            CL_STATE["ok"], CL_STATE["err"] = False, "rate limit (the rest waits for the next run)"
            return None
    time.sleep(13 if tok else 3)
    if r is None:
        CL_STATE["err"] = err
        if err in ("HTTP 401", "HTTP 403"):
            CL_STATE["ok"] = False
        return None
    CL_STATE["ok"] = True
    try:
        return r.json()
    except ValueError:
        return None


def split_case_name(name):
    """'Smith v. Acme Corp. et al' -> ('Smith', 'Acme Corp.')."""
    parts = re.split(r"\s+v(?:s)?\.?\s+", clean(name), maxsplit=1)
    if len(parts) != 2:
        return "", ""
    clean_side = lambda s: re.sub(r"\b(?:et al\.?|individually.*|on behalf of.*)$", "", s, flags=re.I).strip(" ,.")  # noqa: E731
    return clean_side(parts[0]), clean_side(parts[1])


def cl_search(nature, days, pages=2):
    start = (TODAY - dt.timedelta(days=days)).isoformat()
    params = {"type": "r", "q": f'suitNature:"{nature}"', "filed_after": start, "order_by": "dateFiled desc"}
    out, url_params = [], params
    for _ in range(pages):
        j = cl_get("search/", url_params)
        if not j:
            break
        for r in j.get("results", []):
            court = r.get("court_id", "")
            if (court.endswith("b") and court not in ("dcd",)) or re.match(r"ca\d+$|cafc|cadc", court):
                continue                                         # bankruptcy and appeals courts: skip
            out.append({"name": r.get("caseName", ""), "court": r.get("court", "") or court, "court_id": court,
                        "filed": r.get("dateFiled", "") or "", "nature": r.get("suitNature", ""),
                        "cause": r.get("cause", ""), "number": r.get("docketNumber", ""),
                        "url": "https://www.courtlistener.com" + (r.get("docket_absolute_url") or "")})
        nxt = j.get("next")
        if not nxt:
            break
        url_params = {k: v[0] for k, v in parse_qs(urlparse(nxt).query).items()}
    if DEBUG:
        print(f"   CourtListener {nature}: {len(out)} district cases;", [o["name"][:60] for o in out[:5]])
    return out


def source_courtlistener(cfg, status):
    sec_rows, com_rows = [], []
    days = cfg.get("days", 10)
    for r in cl_search("Securities", days):
        plaintiff, defendant = split_case_name(r["name"])
        t = ticker_for_name(defendant)
        if not t:
            continue
        kind = "class action" if re.search(r"78|77|10b|securities", r["cause"], re.I) else "securities suit"
        if re.search(r"securities and exchange commission|\bSEC\b", plaintiff, re.I):
            kind = "SEC enforcement"
        sec_rows.append({"ticker": t, "company": TICKERS.get(t, (0, defendant))[1], "kind": kind,
                         "date": r["filed"], "filed": r["filed"], "court": r["court"], "headline": r["name"],
                         "url": r["url"], "src": "court docket", "firms": set(), "topics": [],
                         "class_start": "", "class_end": "", "deadline": ""})
    for s in cfg.get("commercial_suits", []):
        for r in cl_search(s["nature"], days, pages=1):
            plaintiff, defendant = split_case_name(r["name"])
            tp, td = ticker_for_name(plaintiff), ticker_for_name(defendant)
            if not (tp or td):
                continue
            side = "defendant" if td else "plaintiff"
            org = re.search(r"\b(?:inc|llc|corp|corporation|company|co|ltd|lp|bank|trust|group|holdings|plc|gmbh|ag|sa|"
                            r"university|state of|united states|commonwealth|county|city of|authority|association)\b", plaintiff, re.I)
            if side == "defendant" and not org and s["label"] in ("fraud", "racketeering (RICO)"):
                continue                     # one consumer suing a big company over a purchase: noise
            com_rows.append({"ticker": td or tp, "company": TICKERS.get(td or tp, (0, defendant if td else plaintiff))[1], "kind": "commercial",
                             "suit_type": s["label"], "side": side, "other_side": plaintiff if td else defendant,
                             "other_ticker": tp if td else "", "date": r["filed"], "filed": r["filed"],
                             "court": r["court"], "headline": r["name"], "url": r["url"], "src": "court docket",
                             "firms": set(), "topics": [], "cause": r["cause"]})
    tok = "token set" if os.environ.get("COURTLISTENER_TOKEN") else "NO TOKEN"
    if CL_STATE["ok"] is False and not (sec_rows or com_rows):
        status.append(f"CourtListener: FAILED ({CL_STATE['err']}; {tok})")
    else:
        status.append(f"CourtListener ({tok}, {CL_STATE['calls']} calls): {len(sec_rows)} securities suits and "
                      f"{len(com_rows)} commercial suits naming a listed company"
                      + (f"; stopped early: {CL_STATE['err']}" if CL_STATE["err"] else ""))
    return sec_rows, com_rows


def source_sec(cfg, status):
    rows = []
    start = (TODAY - dt.timedelta(days=cfg.get("days", 10))).isoformat()
    n = 0
    for q in cfg.get("sec_queries", []):
        params = {"q": q, "forms": cfg.get("sec_forms", "8-K"), "dateRange": "custom", "startdt": start,
                  "enddt": TODAY.isoformat()}
        r, err = get("https://efts.sec.gov/LATEST/search-index", params=params)
        if r is None:
            status.append(f"SEC full-text search '{q}': FAILED ({err})")
            continue
        js = r.json()
        if DEBUG:
            print(f"   SEC search {q}: {js.get('hits', {}).get('total', {})}")
        for h in js.get("hits", {}).get("hits", []):
            s = h.get("_source", {})
            n += 1
            disp = (s.get("display_names") or [""])[0]
            m = re.search(r"\(([A-Z][A-Z0-9.\-]{0,6})(?:,\s*[A-Z0-9.\-]+)*\)\s*\(CIK", disp)
            if not m:
                continue
            adsh, fname = h["_id"].split(":", 1)
            cik = int(s["ciks"][0]) if s.get("ciks") else 0
            rows.append({"ticker": m.group(1), "company": clean(re.sub(r"\s*\(.*$", "", disp)), "kind": "disclosed in 8-K",
                         "date": s.get("file_date", ""), "headline": f"{s.get('form', '8-K')} mentions: {q}",
                         "url": f"https://www.sec.gov/Archives/edgar/data/{cik}/{adsh.replace('-', '')}/{fname}",
                         "src": "SEC 8-K", "firms": set(), "topics": [], "class_start": "", "class_end": "",
                         "deadline": "", "court": ""})
        time.sleep(0.5)
    status.append(f"SEC 8-K full-text search: {len(rows)} filings by listed companies ({n} hits)")
    return rows


# ===========================================================================
# 5. Bankrupt names (excluded) and your other trackers (cross-checks)
# ===========================================================================
def bankrupt_names():
    names, ticks = set(), set()
    for r in read_csv(ROOT / "data" / "bankruptcy" / "docket.csv"):
        if r.get("case_name"):
            names.add(norm(r["case_name"]))
    for r in read_csv(ROOT / "data" / "warroom" / "cases.csv"):
        if r.get("stage", "").startswith("ch"):
            names.add(norm(r.get("name", "")))
            if r.get("ticker"):
                ticks.add(r["ticker"].upper())
    for r in read_csv(ROOT / "data" / "distress" / "signals.csv"):
        if r.get("signal") == "chapter11" and r.get("ticker"):
            ticks.add(r["ticker"].upper())
    return {n for n in names if n}, ticks


def other_trackers():
    out = {}
    for r in read_csv(ROOT / "data" / "redflags" / "ranking_latest.csv"):
        out.setdefault(r["ticker"], []).append(f"red flags ({cell(r.get('signs', ''), 70)})")
    for r in read_csv(ROOT / "data" / "distress" / "ranking_latest.csv"):
        if r.get("ticker"):
            hard = num(r.get("score"), 0) >= 8 or re.search(r"going_concern|forbearance|default|chapter11|rsa", r.get("signals", ""))
            out.setdefault(r["ticker"], []).append(f"{'distress screen' if hard else 'mild distress flag'} ({cell(r.get('signals', ''), 60)})")
    for r in read_csv(ROOT / "data" / "short_interest" / "market_latest.csv"):
        if r.get("ticker") and num(r.get("shares_out")):
            SHARES[r["ticker"]] = num(r["shares_out"])
        si = num(r.get("si_pct"))
        if r.get("ticker") and si and si >= 15:
            out.setdefault(r["ticker"], []).append(f"short interest {si:.0f}% of shares")
    for r in read_csv(ROOT / "data" / "comment_letters" / "letters.csv"):
        if r.get("ticker"):
            out.setdefault(r["ticker"], []).append("SEC comment letter")
    return {k: list(dict.fromkeys(v)) for k, v in out.items()}


SHARES = {}   # ticker -> shares outstanding (FINRA file), for market cap = shares x price


# ===========================================================================
# 6. Stock moves (Yahoo, free): the drop the suit is about, and since then
# ===========================================================================
def price_moves(cases, limit):
    want = [c for c in cases if c["kind"] in ("class action", "investigation", "commercial", "securities suit", "disclosed in 8-K", "SEC enforcement")
            and not c.get("drop")][:limit]
    if not want or not ONLINE:
        return 0
    try:
        import yfinance as yf
    except ImportError:
        return 0
    n = 0
    for c in want:
        t = c["ticker"].replace(".", "-") if not re.search(r"\.(KS|HK|SW|T|L)$", c["ticker"]) else c["ticker"]
        try:
            h = yf.Ticker(t).history(period="1y", auto_adjust=True)["Close"].dropna()
        except Exception:  # noqa: BLE001
            continue
        if len(h) < 10:
            continue
        h.index = [d.date() for d in h.index]
        dates = list(h.index)
        anchor = c.get("class_end") or ""
        if anchor:
            a = dt.date.fromisoformat(anchor)
            i = next((k for k, d in enumerate(dates) if d > a), None)    # first trading day AFTER the class period
            if i is not None and i >= 1:
                lo = min(h.iloc[i: i + 3])
                c["drop"] = round(lo / h.iloc[i - 1] - 1, 4)
                c["since"] = round(h.iloc[-1] / h.iloc[min(i + 2, len(h) - 1)] - 1, 4)
        else:   # no class period yet: worst 3-day move in the 30 days before we first saw the case
            fs = dt.date.fromisoformat(c.get("first_seen") or TODAY.isoformat())
            win = [k for k, d in enumerate(dates) if fs - dt.timedelta(days=30) <= d <= fs]
            if len(win) > 3:
                best = min(((h.iloc[k + 3] / h.iloc[k] - 1), k) for k in win[:-3])
                c["drop"] = round(best[0], 4)
                c["since"] = round(h.iloc[-1] / h.iloc[best[1] + 3] - 1, 4)
        if SHARES.get(c["ticker"]):
            c["mcap"] = int(SHARES[c["ticker"]] * h.iloc[-1])
            n += 1
            continue
        try:
            tk = yf.Ticker(t)
            mc = (tk.info or {}).get("marketCap") or tk.fast_info.get("marketCap")
            if mc:
                c["mcap"] = int(mc)
        except Exception:  # noqa: BLE001
            pass
        n += 1
    return n


# ===========================================================================
# 7. Grouping into cases and the why-it-matters note
# ===========================================================================
def case_key(r):
    if r["kind"] == "commercial":
        return f"{r['ticker']}|commercial|{norm(r.get('other_side', ''))[:30]}|{r.get('suit_type', '')}"
    kind = "investigation" if r["kind"] in ("investigation",) else ("merger objection" if r["kind"] == "merger objection" else "securities")
    return f"{r['ticker']}|{kind}"


def merge(history, found):
    by = {h["key"]: h for h in history}
    for r in found:
        k = case_key(r)
        c = by.get(k)
        if c is None and r["kind"] in ("class action", "securities suit", "disclosed in 8-K", "SEC enforcement"):
            # an investigation that turned into a filed suit: upgrade it rather than list it twice
            inv = by.pop(f"{r['ticker']}|investigation", None)
            if inv:
                inv["key"] = k
                c = by[k] = inv
        if c is None:
            c = by[k] = {col: "" for col in COLS}
            c.update({"key": k, "ticker": r["ticker"], "first_seen": TODAY.isoformat(), "kind": r["kind"]})
        rank = ["other", "settlement", "derivative", "merger objection", "investigation", "disclosed in 8-K",
                "securities suit", "SEC enforcement", "class action", "commercial"]
        if r["kind"] in rank and rank.index(r["kind"]) > rank.index(c["kind"] if c["kind"] in rank else "other"):
            c["kind"] = r["kind"]
        if r.get("company") and r["ticker"] in TICKERS:
            c["company"] = r["company"]
        for f in ("company", "class_start", "class_end", "deadline", "court", "suit_type", "side", "other_side"):
            if r.get(f) and not c.get(f):
                c[f] = r[f]
        if r.get("filed") and not c.get("filed"):
            c["filed"] = r["filed"]
        firms = set(filter(None, c["firms"].split("; "))) | set(r.get("firms") or ())
        c["firms"] = "; ".join(sorted(firms))
        c["n_firms"] = str(len(firms))
        tops = [t for t in c["topics"].split("; ") if t]
        c["topics"] = "; ".join(dict.fromkeys(tops + list(r.get("topics") or [])))
        srcs = set(filter(None, c["sources"].split("; "))) | {r["src"]}
        c["sources"] = "; ".join(sorted(srcs))
        links = [x for x in c["links"].split(" ") if x]
        if r.get("url") and r["url"] not in links and len(links) < 4:
            links.append(r["url"])
        c["links"] = " ".join(links)
        if not c["headline"] or r["src"] != "law firm release":
            c["headline"] = cell(r.get("headline", ""), 200)
        c["last_seen"] = TODAY.isoformat()
    for c in by.values():                     # PSLRA: lead plaintiff deadline = 60 days after notice of filing
        if not c.get("filed") and c.get("deadline"):
            c["filed"] = (dt.date.fromisoformat(c["deadline"]) - dt.timedelta(days=60)).isoformat()
    return list(by.values())


def pct(x):
    v = num(x)
    return "" if v is None else f"{v * 100:+.0f}%"


def money(x):
    v = num(x)
    if not v:
        return ""
    return f"${v / 1e9:.1f}bn" if v >= 1e9 else f"${v / 1e6:.0f}m"


def watch_lookup(cfg):
    own, peer = {}, {}
    for w in cfg.get("watch", []):
        own[w["ticker"].upper()] = w["ticker"]
        for n in w.get("names", []):
            own[norm(n)] = w["ticker"]
        for t, n in (w.get("peers") or {}).items():
            peer[t.upper()] = (w["ticker"], n)
            peer[norm(n)] = (w["ticker"], n)
    return own, peer


def mine(c, own, peer):
    for k in (c["ticker"].upper(), norm(c.get("company", ""))):
        if k in own:
            return "own", own[k]
        if k in peer:
            return "peer", peer[k][0]
    return "", ""


def so_what(c, cross, rel, cfg):
    """The why-it-matters note: rule-based, labelled as inference."""
    out = []
    drop, since, nf = num(c.get("drop")), num(c.get("since")), int(c.get("n_firms") or 0)
    tops = c.get("topics", "")
    tiers = {FIRM_TIER.get(f, "") for f in c.get("firms", "").split("; ") if f}
    if c["kind"] == "commercial":
        st = c.get("suit_type", "")
        both = c.get("other_side") and ticker_for_name(c["other_side"])
        if st == "patent" and c.get("side") == "defendant" and not both:
            out.append("Patent suit from a non-listed plaintiff: often a patent-licensing firm; most settle for small sums. Noise unless the patent covers a core product.")
        elif both:
            out.append(f"Public company vs public company ({st}): a fight over a market, so read it as a moat signal; the loser's margins or share are what's at stake.")
        elif st == "antitrust":
            out.append("Antitrust suits attack the business model itself (pricing, exclusivity, bundling); private suits often follow a government probe, so check for a DOJ/FTC case.")
        elif st.startswith("trade"):
            out.append("Trade-secret suits usually follow staff leaving for a rival: the plaintiff thinks its edge walked out the door.")
        else:
            out.append(f"{st.capitalize()} suit naming a listed company: size it against the company before it matters.")
        if c.get("side") == "plaintiff":
            out.append("The company is SUING (offence): a win is upside the Street rarely models.")
    else:
        if c["kind"] in ("class action", "securities suit"):
            dl = c.get("deadline", "")
            out.append("Shareholder class action: investors say the company misled them before a stock drop."
                       + (f" Lead-plaintiff deadline {dl}: expect more firm releases until then." if dl and dl >= TODAY.isoformat() else ""))
        elif c["kind"] == "SEC enforcement":
            out.append("The SEC itself is suing: far stronger than a private suit (the SEC has already investigated). Private class actions usually copy it.")
        if c["kind"] == "investigation":
            out.append("Firms are only 'investigating': no suit yet. A filed class action usually follows within weeks if the drop was big.")
        elif c["kind"] == "merger objection":
            out.append("Merger-vote 'investigation': these chase almost every deal and settle for extra disclosure. Noise for the stock; at most a sign the deal price looks low.")
        elif c["kind"] == "disclosed in 8-K":
            out.append("The company itself told investors it was sued (8-K): management thinks it is material enough to disclose.")
        if drop is not None and drop <= -0.15:
            out.append(f"The {pct(drop)} drop the suit is about has already happened: the suit is a lagging signal and rarely moves the stock again; it matters through costs, management distraction and what discovery digs up.")
        elif drop is not None and drop > -0.05 and c.get("class_end"):
            out.append("Little drop around the class-period end: weak damages, so a higher chance it is dismissed (roughly half of securities suits are, per Cornerstone/NERA yearly reviews).")
        if nf >= cfg.get("pile_on", 4):
            out.append(f"{nf} firms piling on: they expect big damages (large drop x lots of retail holders).")
        if "institutional" in tiers:
            out.append("An institutional plaintiff firm is involved: they take fewer, stronger cases, so this one is more likely to survive dismissal.")
        if "restatement / accounting" in tops:
            out.append("Accounting allegations are the most serious kind (restatements settle for much more and lead to auditor and CFO changes). Short angle: check the red-flag and comment-letter trackers.")
        if "short-seller report" in tops:
            out.append("Follows a short-seller report: the suit borrows the short's thesis, which partly validates it. Read the original report.")
        if "regulator / DOJ probe" in tops:
            out.append("A regulator is involved: government cases hand plaintiffs evidence, so the suit gets stronger over time.")
        if "FDA / clinical" in tops:
            out.append("Biotech/medtech suits after a failed trial or FDA letter are common and often dismissed unless management misstated the data.")
        if since is not None and drop is not None and drop <= -0.15 and since >= 0.15:
            out.append(f"Stock is up {pct(since)} since the drop: the market thinks the bad news was a one-off.")
    hits = cross.get(c["ticker"], [])
    if any(h.startswith("distress screen") for h in hits):
        out.append("Also on your distress screen: in a Chapter 11, shareholder securities claims rank BELOW all creditors (Bankruptcy Code section 510(b)), but the defence costs drain liquidity first.")
    elif hits:
        out.append("Also on: " + ", ".join(hits[:2]) + ".")
    if rel[0] == "own":
        th = cfg.get("_theses", {}).get(rel[1], {})
        out.append(f"YOUR NAME ({rel[1]}{', ' + th['side'] if th.get('side') else ''}): read the complaint's allegations against your thesis.")
    elif rel[0] == "peer":
        out.append(f"Rival of your {rel[1]}: a suit that exposes a rival's weak product or sales practices can be share gain for you; one about an industry-wide practice is a risk to yours too.")
    return " ".join(out)


# ===========================================================================
# 8. The report
# ===========================================================================
def lnk(c):
    links = sorted([x for x in c.get("links", "").split(" ") if x], key=lambda u: "news.google" in u)
    return f"[{cell(c['ticker'], 12)}]({links[0]})" if links else c["ticker"]


def report(cases, cfg, status, cross):
    own, peer = watch_lookup(cfg)
    act_cut = (TODAY - dt.timedelta(days=cfg.get("active_days", 75))).isoformat()
    week_cut = (TODAY - dt.timedelta(days=7)).isoformat()
    active = [c for c in cases if c["last_seen"] >= act_cut]
    new = lambda c: c["first_seen"] >= week_cut  # noqa: E731
    for c in active:
        c["_rel"] = mine(c, own, peer)
        c["_why"] = so_what(c, cross, c["_rel"], cfg)

    def order(c):
        return (not new(c), c["_rel"][0] != "own", c["_rel"][0] != "peer", -int(c.get("n_firms") or 0), num(c.get("drop"), 0))

    suits = sorted([c for c in active if c["kind"] in ("class action", "securities suit", "disclosed in 8-K", "SEC enforcement")], key=order)
    inv = sorted([c for c in active if c["kind"] == "investigation"], key=order)
    com = sorted([c for c in active if c["kind"] == "commercial"
                  and (num(c.get("mcap"), 0) >= cfg.get("min_market_cap", 1e9) or c["_rel"][0])], key=order)
    mer = [c for c in active if c["kind"] in ("merger objection",)]
    pile = [c for c in suits if int(c.get("n_firms") or 0) >= cfg.get("pile_on", 4)]
    yours = [c for c in active if c["_rel"][0]]
    acct = [c for c in suits + inv if "restatement / accounting" in c.get("topics", "")]
    shortr = [c for c in suits + inv if "short-seller report" in c.get("topics", "")]

    L = [f"# Lawsuit radar: {TODAY.isoformat()}", "",
         "New securities class actions and big commercial suits against listed companies that are not in bankruptcy, "
         "with the stock drop each suit is about and what it means for you. A suit is a lagging signal (the drop already "
         "happened); the value is in WHAT is alleged, WHO is suing and whether it confirms or breaks a thesis.", "",
         "## Headlines", "",
         f"- New securities class actions this week: {sum(new(c) for c in suits)} (active in the last {cfg.get('active_days', 75)} days: {len(suits)})",
         f"- Law firm investigations, no suit yet: {len(inv)}",
         f"- Pile-ons ({cfg.get('pile_on', 4)}+ law firms on one case): {len(pile)}",
         f"- Accounting / restatement allegations: {len(acct)}",
         f"- Suits after a short-seller report: {len(shortr)}",
         f"- Big commercial suits (antitrust, patent, fraud, trade secrets): {len(com)}",
         f"- Your names and their rivals: {len(yours)}",
         f"- Merger-vote 'investigations' (usually noise, not listed): {len(mer)}", ""]

    L += ["## Your names and their rivals", ""]
    if yours:
        L += ["| Ticker | Company | Yours / rival of | Kind | Filed | Why it matters |", "|---|---|---|---|---|---|"]
        for c in yours:
            L.append(f"| {lnk(c)} | {cell(c['company'], 40)} | {c['_rel'][0]} {c['_rel'][1]} | {c['kind']} {c.get('suit_type', '')} | {c.get('filed', '')} | {cell(c['_why'], 900)} |")
    else:
        L.append("No suits naming your companies or their rivals. Quiet is good: it is the normal state.")
    L.append("")

    L += ["## Securities class actions", "",
          "Class period = the dates the company allegedly misled investors; the drop is the stock move right after it ends "
          "(that is the 'corrective disclosure' the suit is about). Filed date is estimated as the lead-plaintiff deadline "
          "minus 60 days when the docket isn't found.", "",
          "| Ticker | Company | New? | Filed | Class period | The drop | Since then | Mkt cap | Firms | Alleged | Why it matters |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for c in suits[:40]:
        cp = f"{c['class_start']} to {c['class_end']}" if c.get("class_end") else ""
        L.append(f"| {lnk(c)} | {cell(c['company'], 40)} | {'NEW' if new(c) else ''} | {c.get('filed', '')} | {cp} | {pct(c.get('drop'))} | "
                 f"{pct(c.get('since'))} | {money(c.get('mcap'))} | {c.get('n_firms') or ''} | {cell(c.get('topics', ''), 60)} | {cell(c['_why'], 900)} |")
    if not suits:
        L.append("| | none found this run | | | | | | | | | |")
    L.append("")

    L += ["## Investigations (no suit filed yet)", "",
          "Firms advertise an 'investigation' right after a big drop to collect clients. It is the earliest public sign a suit is coming.", "",
          "| Ticker | Company | First seen | Recent drop | Firms | Alleged | Why it matters |", "|---|---|---|---|---|---|---|"]
    for c in inv[:30]:
        L.append(f"| {lnk(c)} | {cell(c['company'], 40)} | {c['first_seen']} | {pct(c.get('drop'))} | {c.get('n_firms') or ''} | {cell(c.get('topics', ''), 60)} | {cell(c['_why'], 700)} |")
    if not inv:
        L.append("| | none found this run | | | | | |")
    L.append("")

    L += ["## Big commercial suits", "",
          "Federal suits (antitrust, patent, fraud, trade secrets, RICO) where a listed company worth $1bn+ is a party.", "",
          "| Ticker | Company | Side | Other side | Type | Court | Filed | Mkt cap | Why it matters |", "|---|---|---|---|---|---|---|---|---|"]
    for c in com[:30]:
        L.append(f"| {lnk(c)} | {cell(c['company'], 36)} | {c.get('side', '')} | {cell(c.get('other_side', ''), 40)} | {c.get('suit_type', '')} | "
                 f"{cell(c.get('court', ''), 30)} | {c.get('filed', '')} | {money(c.get('mcap'))} | {cell(c['_why'], 700)} |")
    if not com:
        L.append("| | none found this run | | | | | | | |")
    L.append("")

    xs = [c for c in suits + inv if cross.get(c["ticker"])]
    L += ["## Also on your other trackers", ""]
    L += [f"- **{c['ticker']}** ({cell(c['company'], 40)}): {', '.join(cross[c['ticker']][:3])}" for c in xs[:15]] or ["- None this run."]
    L += ["", "## How to use this in a pitch", "",
          "- **Short pitch:** a suit alone is not a thesis. It helps when the allegations match your own forensic finding "
          "(e.g. receivables growing faster than sales) or follow an accounting issue: that is evidence a judge will find credible.",
          "- **Long pitch:** a stock that fell on a one-off and drew a volume-firm pile-on can be a buy if the business is fine; "
          "the suit's cost is usually covered by D&O insurance. Say so before the judges ask.",
          "- **Restructuring:** securities claims are subordinated in Chapter 11 (section 510(b)); big litigation (mass torts, "
          "antitrust damages) is what pushes healthy companies into Texas two-step or Chapter 11 cases.",
          "- **Interviews:** know the 'corrective disclosure', 'class period', 'lead plaintiff', PSLRA 60-day notice, and why "
          "about half of cases are dismissed (pleading standard, scienter).", "",
          "## Run status", ""]
    L += [f"- {s}" for s in status]
    L += ["", "_Sources: law firm press releases via Bing/Google News RSS, CourtListener (Free Law Project), SEC EDGAR full-text "
          "search, Yahoo Finance prices. Notes are rule-based inference, not legal advice._", ""]
    return "\n".join(L)


# ===========================================================================
# 9. Run
# ===========================================================================
def main(argv=None):
    global ONLINE
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    a = ap.parse_args(argv)
    ONLINE = not a.offline
    cfg = yaml.safe_load((ROOT / "lawsuits.yaml").read_text())
    try:
        cfg["_theses"] = (yaml.safe_load((ROOT / "why.yaml").read_text()) or {}).get("theses", {})
    except Exception:  # noqa: BLE001
        cfg["_theses"] = {}
    OUT.mkdir(parents=True, exist_ok=True)
    status = []
    history = read_csv(CASES_CSV)
    found = []
    if ONLINE:
        ok = load_tickers()
        status.append(f"SEC company list: {'ok' if ok else 'FAILED (court cases cannot be matched to tickers this run)'}")
        cache_path = OUT / "cache" / "releases.json"
        cache = json.loads(cache_path.read_text()) if cache_path.exists() else {}
        for src, fn in (("news", lambda: source_news(cfg, status, cache)), ("sec", lambda: source_sec(cfg, status))):
            try:
                found += fn()
            except Exception as e:  # noqa: BLE001
                status.append(f"{src}: FAILED {type(e).__name__}: {str(e)[:120]}")
        try:
            s, c = source_courtlistener(cfg, status)
            found += s + c
        except Exception as e:  # noqa: BLE001
            status.append(f"CourtListener: FAILED {type(e).__name__}: {str(e)[:120]}")
        cache = {k: v for k, v in list(cache.items())[-400:]}     # keep the release cache small
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(cache))
    else:
        status.append("Offline run: rebuilt from saved history only.")

    bk_names, bk_ticks = bankrupt_names()
    before = len(found)
    found = [r for r in found if r["ticker"].upper() not in bk_ticks and norm(r.get("company", "")) not in bk_names]
    if before - len(found):
        status.append(f"Left out {before - len(found)} items about companies already in bankruptcy (they're in the war room).")
    cases = merge(history, found)
    cross = other_trackers()                 # also fills SHARES for market caps
    if ONLINE:
        n = price_moves(sorted(cases, key=lambda c: c["first_seen"], reverse=True), cfg.get("max_price_lookups", 60))
        status.append(f"Yahoo prices: stock moves for {n} companies")
    cases.sort(key=lambda c: (c["first_seen"], c["key"]), reverse=True)
    write_csv(CASES_CSV, COLS, cases)
    md = report(cases, cfg, status, cross)
    (OUT / "LATEST.md").write_text(md, encoding="utf-8")
    rep = OUT / "reports"
    rep.mkdir(exist_ok=True)
    (rep / f"{TODAY.isoformat()}.md").write_text(md, encoding="utf-8")
    with open(OUT / "run_log.csv", "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if f.tell() == 0:
            w.writerow(["run_date", "status"])
        w.writerow([TODAY.isoformat(), " | ".join(status)[:900]])
    print(md[:3000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
