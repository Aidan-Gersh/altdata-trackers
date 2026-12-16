"""
comp_radar.py: the weekly competition radar.

WHAT IT DOES, in plain words
    Every Monday it looks for NEW undergrad stock pitch, investment, credit and restructuring
    competitions (US, UK, Europe, Canada), and tells you only two things:
      1. deadlines coming up soon, and
      2. competitions it hasn't shown you before.

    Where it looks (all free, no keys, no Claude credits):
      - Free search engines (Bing, DuckDuckGo, Mojeek) for ~25 searches in comp_radar.yaml,
        including searches aimed at Linktrees, Instagram posts, Google Forms and UK uni sites.
      - Google News (US, UK and Canada editions) for announcements and winner write-ups
        (a "X won the 2026 Y competition" story is often the only public trace of a comp).
      - Student finance societies' Linktrees: every link ever posted is remembered, and a NEW
        link that looks like a competition or a Google Form is flagged. (That's how the Warwick
        restructuring comp was found, which plain web search missed.) New society Linktrees it
        finds in searches are added to the watch list automatically.
      - RSS feeds such as the Pari Passu newsletter.
      - The pages of every competition you already know (comp_radar.yaml "known:"), to spot
        new dates or a new year's edition being announced.

    Instagram itself can't be read without logging in, so the radar finds Instagram posts
    through search engines instead and lists society accounts that posted about competitions.

OUTPUT (data/comp_radar/)
    LATEST.md        this week's radar (also goes in the Monday digest email)
    reports/         every past week
    deadlines.ics    every deadline as a calendar file (import into Google/Apple Calendar)
    seen.csv         every competition-looking page ever found, with first_seen / last_seen
    linktree_links.csv, linktrees_discovered.csv, instagram_accounts.csv   memory of sources
    pages/           text of each known competition's page last week (to spot changes)
    run_log.csv      which sources worked each week

Free: runs on GitHub Actions every Monday (.github/workflows/comp_radar.yml).
On your own computer:  python comp_radar.py              (full run, saves into data/)
                       python comp_radar.py --dry-run --out test-output/radar
                       python comp_radar.py --only linktrees,known   (just some sources)
"""
import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import re
import sys
import time
import urllib.parse

import requests
import yaml
from bs4 import BeautifulSoup

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data", "comp_radar")
TODAY = dt.date.today()

# An honest name tag: the radar says what it is instead of pretending to be a browser.
# (Linktree refuses requests that claim to be Chrome from GitHub's computers, but accepts this.)
RADAR_UA = "competition-radar/1.0 (student research; weekly)"
HEADERS = {"User-Agent": RADAR_UA, "Accept-Language": "en-US,en;q=0.9",
           "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"}


# =============================================================================================
# Small helpers
# =============================================================================================
class Health:
    """Counts what worked and what failed per source, for the 'How the scan went' table."""

    def __init__(self):
        self.rows = {}

    def ok(self, src, n=1):
        self.rows.setdefault(src, {"ok": 0, "fail": 0, "found": 0, "note": ""})["ok"] += n

    def fail(self, src, note=""):
        r = self.rows.setdefault(src, {"ok": 0, "fail": 0, "found": 0, "note": ""})
        r["fail"] += 1
        if note and not r["note"]:
            r["note"] = str(note)[:120]

    def found(self, src, n):
        self.rows.setdefault(src, {"ok": 0, "fail": 0, "found": 0, "note": ""})["found"] += n


HEALTH = Health()
FAILED_KNOWN = []
SESSION = requests.Session()
SESSION.headers.update(HEADERS)


def fetch(url, src, method="GET", data=None, params=None, timeout=25, tries=2):
    """Download a page. Returns the response or None (and records the failure)."""
    last = ""
    for attempt in range(tries):
        try:
            r = SESSION.request(method, url, data=data, params=params, timeout=timeout)
            if r.status_code in (429, 500, 502, 503, 504) and attempt < tries - 1:
                time.sleep(4 * (attempt + 1))
                continue
            if r.status_code >= 400:
                last = f"HTTP {r.status_code}"
                break
            return r
        except requests.RequestException as e:
            last = type(e).__name__
            time.sleep(2)
    HEALTH.fail(src, f"{last} on {urllib.parse.urlsplit(url).netloc}")
    return None


def page_text(html):
    soup = BeautifulSoup(html, "lxml")
    for t in soup(["script", "style", "noscript", "svg", "nav", "footer"]):
        t.decompose()
    text = soup.get_text("\n")
    lines = [re.sub(r"\s+", " ", l).strip() for l in text.splitlines()]
    return "\n".join(l for l in lines if l)


def clean(s, n=None):
    s = re.sub(r"<[^>]+>", " ", s or "")
    s = BeautifulSoup(s, "lxml").get_text(" ") if "&" in s else s
    s = re.sub(r"\s+", " ", s).strip()
    return s[:n] if n else s


def cell(s, n=110):
    """Make text safe for a markdown table cell."""
    s = clean(str(s or ""), n).replace("|", "/").replace("<", "(")
    return s


def canon(url):
    """A stable key for a URL: no scheme, no www, no tracking bits, no trailing slash."""
    try:
        p = urllib.parse.urlsplit(url.strip())
    except ValueError:
        return url.strip().lower()
    host = p.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    q = urllib.parse.parse_qsl(p.query)
    keep = [(k, v) for k, v in q if not k.lower().startswith(("utm_", "fbclid", "gclid", "igshid",
                                                              "ref", "si"))]
    query = urllib.parse.urlencode(keep)
    path = p.path.rstrip("/")
    return host + path + (("?" + query) if query else "")


STOP = set("the a an and of for in on at to by with from 2024 2025 2026 2027 2028 annual "
           "competition competitions challenge stock pitch university club society student "
           "students undergraduate case team teams new is are our your this".split())


def tokens(s):
    return {t for t in re.findall(r"[a-z0-9]+", (s or "").lower()) if t not in STOP and len(t) > 2}


def similar(a, b, cut=0.6):
    ta, tb = tokens(a), tokens(b)
    if len(ta) < 2 or len(tb) < 2:
        return False
    return len(ta & tb) / len(ta | tb) >= cut


def season_years(today=None):
    today = today or TODAY
    return today.year, today.year + 1


# =============================================================================================
# Dates: pull "deadline-looking" dates out of text
# =============================================================================================
MONTHS = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
MON = (r"(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|"
       r"Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?")
DAY = r"(\d{1,2})(?:st|nd|rd|th)?"
YEAR = r"(?:,?\s*(20\d\d))?"
RE_MD = re.compile(MON + r"\s+" + DAY + r"\b" + YEAR, re.I)          # January 10, 2027
RE_DM = re.compile(r"\b" + DAY + r"\s+(?:of\s+)?" + MON + YEAR, re.I)  # 10 January 2027
RE_ISO = re.compile(r"\b(20\d\d)-(\d\d)-(\d\d)\b")
DEADLINE_WORDS = re.compile(
    r"deadline|due|regist|apply|applica|submi|closes|close[sd]? on|sign[- ]?up|entries|"
    r"expression of interest|round 1|first round|until", re.I)


def _mk(y, m, d):
    try:
        return dt.date(y, m, d)
    except ValueError:
        return None


def find_dates(text, today=None):
    """
    Returns a list of dicts: date, has_year, deadline (True if deadline words are nearby),
    context (the words around it). Yearless dates get the next sensible year.
    """
    today = today or TODAY
    out = []
    starts = sorted([(m.start(), m.end()) for rx in (RE_MD, RE_DM, RE_ISO) for m in rx.finditer(text)])

    def window_start(pos):
        """Look back at most 80 characters, and never past the previous date."""
        prev_end = max([e for s_, e in starts if e <= pos] or [0])
        return max(prev_end, pos - 80)

    def add(m, mon_s, day_s, year_s):
        if mon_s[:3].lower() == "may" and mon_s[0] == "m":   # the verb "may", not the month
            return
        mon = MONTHS[mon_s[:3].lower()]
        day = int(day_s)
        if year_s:
            d = _mk(int(year_s), mon, day)
        else:
            d = _mk(today.year, mon, day)
            if d and d < today - dt.timedelta(days=30):
                d = _mk(today.year + 1, mon, day)
        if not d:
            return
        lo = window_start(m.start())
        before = text[lo:m.start()]
        ctx = text[lo:min(len(text), m.end() + 30)]
        out.append({"date": d, "has_year": bool(year_s),
                    "deadline": bool(DEADLINE_WORDS.search(before + " " + text[m.end():m.end() + 20])),
                    "context": re.sub(r"\s+", " ", ctx).strip()})

    for m in RE_MD.finditer(text):
        add(m, m.group(1), m.group(2), m.group(3))
    for m in RE_DM.finditer(text):
        add(m, m.group(2), m.group(1), m.group(3))
    for m in RE_ISO.finditer(text):
        d = _mk(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if d:
            lo = window_start(m.start())
            out.append({"date": d, "has_year": True, "deadline": bool(DEADLINE_WORDS.search(text[lo:m.start()])),
                        "context": re.sub(r"\s+", " ", text[lo:m.end() + 30]).strip()})
    # de-duplicate by date (prefer a deadline-flagged copy)
    best = {}
    for x in out:
        k = x["date"]
        if k not in best or (x["deadline"] and not best[k]["deadline"]) or (x["has_year"] and not best[k]["has_year"]):
            best[k] = x
    return sorted(best.values(), key=lambda x: x["date"])


def next_deadline(text, today=None, need_year=True, horizon_days=400):
    today = today or TODAY
    for x in find_dates(text, today):
        if x["deadline"] and (x["has_year"] or not need_year) and \
                today <= x["date"] <= today + dt.timedelta(days=horizon_days):
            return x
    return None


# =============================================================================================
# Is this a competition for the owner? Score a piece of text.
# =============================================================================================
COMP_RE = re.compile(r"\b(competitions?|challenges?|contests?|cup|league|case comp\w*|pitch[- ]off|"
                     r"stock pitch|pitch day|showdown)\b", re.I)
FIN_TERMS = [  # (pattern, points, kind, label shown in the report)
    (r"restructuring", 4, "restructuring", "restructuring"),
    (r"distressed", 4, "restructuring", "distressed"),
    (r"pari passu", 3, "restructuring", "Pari Passu"),
    (r"turnaround", 2, "restructuring", "turnaround"),
    (r"bankruptcy", 2, "restructuring", "bankruptcy"),
    (r"credit pitch|credit research|credit challenge|bond pitch|high[- ]yield", 4, "credit", "credit"),
    (r"stock pitch|stock[- ]picking|equity pitch|equity research|investment pitch|stock challenge",
     4, "stock pitch", "stock pitch"),
    (r"hedge fund", 2, "stock pitch", "hedge fund"),
    (r"long/short|long-short|short pitch|short idea", 2, "stock pitch", "long/short"),
    (r"valuation", 2, "investment", "valuation"),
    (r"investment banking|m&a|mergers|\bcib\b|\bibd\b|corporate (?:and|&) investment bank", 2, "investment", "IB/M&A"),
    (r"pitch day|pitch night", 2, "stock pitch", "pitch day"),
    (r"private equity|\blbo\b|leveraged buyout", 2, "investment", "PE/LBO"),
    (r"asset management|portfolio management|investment management", 2, "investment", "asset mgmt"),
    (r"investment (?:competition|challenge|case)", 3, "investment", "investment comp"),
    (r"\binvest(?:ing|ment)s?\b", 1, "investment", None),
    (r"\bfinanc(?:e|ial)\b", 1, "investment", None),
    (r"trading", 1, "investment", None),
]
FIN_RES = [(re.compile(p, re.I), pts, kind, lab) for p, pts, kind, lab in FIN_TERMS]
STRONG_RE = re.compile(r"stock[- ]pitch|stock[- ]picking (?:competition|challenge)|case competition|"
                       r"pitch competition|(?:investment|restructuring|credit|valuation|trading) "
                       r"(?:competition|challenge)", re.I)
STUDENT_RE = re.compile(r"undergrad|student|\bmba\b|universit|college|society|\bsoc\b|club|intercollegiate|"
                        r"campus|school", re.I)
OPEN_RE = re.compile(r"intercollegiate|open to (?:all|any|students from)|any (?:university|school)|"
                     r"universities (?:across|worldwide|around)|all universities|international|"
                     r"national|global", re.I)
CALL_RE = re.compile(r"regist|apply|applications? (?:open|close|due)|deadline|sign[- ]?up|"
                     r"submissions?|now open|call for|entries", re.I)
RECAP_RE = re.compile(r"\b(wins?|won|winners?|claims?|congratulat|recap|took (?:first|home)|"
                      r"placed|finalists? (?:announced|named))\b", re.I)
MBA_ONLY_RE = re.compile(r"\bmba (?:students )?only|only (?:open to )?mba|mba teams\b", re.I)
REGION_TLD = [(".ac.uk", "UK"), (".co.uk", "UK"), (".uk", "UK"), (".ca", "Canada"), (".edu", "US"),
              (".ie", "Europe"), (".de", "Europe"), (".fr", "Europe"), (".nl", "Europe"),
              (".es", "Europe"), (".it", "Europe"), (".ch", "Europe"), (".se", "Europe"),
              (".dk", "Europe"), (".fi", "Europe"), (".be", "Europe"), (".at", "Europe"),
              (".pt", "Europe"), (".eu", "Europe"), (".no", "Europe"), (".pl", "Europe")]
REGION_WORDS = [(r"\b(UK|United Kingdom|London|Oxford|Cambridge|Warwick|LSE|Imperial|Edinburgh|"
                 r"Manchester|Bristol|Durham|St Andrews|UCL|King's College|Nottingham|Bath|Exeter)\b", "UK"),
                (r"\b(Canada|Canadian|Toronto|Montreal|Vancouver|McGill|Queen's|Ivey|Rotman|UBC|"
                 r"Waterloo|HEC Montr[ée]al|Schulich)\b", "Canada"),
                (r"\b(Europe|European|Paris|Madrid|Milan|Bocconi|Amsterdam|Rotterdam|Frankfurt|"
                 r"Munich|Zurich|St\.? Gallen|Stockholm|Copenhagen|Dublin|ESADE|HEC Paris|INSEAD|"
                 r"Lisbon|Brussels|Vienna)\b", "Europe")]


def guess_region(url, text):
    host = urllib.parse.urlsplit(url).netloc.lower()
    for tld, reg in REGION_TLD:
        if host.endswith(tld):
            return reg
    for pat, reg in REGION_WORDS:
        if re.search(pat, text):
            return reg
    if re.search(r"forms\.gle|google\.com|linktr\.ee|tickettailor|eventbrite|typeform|instagram|lu\.ma", host):
        return "?"
    return "US/other"


def score_text(text, cfg, url="", society=False):
    """
    Returns (score, kind, reasons, is_recap) or None if it isn't a finance competition
    (or contains an exclude word like 'startup').
    """
    low = text.lower()
    for w in cfg.get("exclude_words") or []:
        if w.lower() in low:
            return None
    if not COMP_RE.search(text):
        return None
    pts, kinds, reasons = 0, {}, []
    for rx, p, kind, lab in FIN_RES:
        if rx.search(text):
            pts += p
            kinds[kind] = kinds.get(kind, 0) + p
            if lab:
                reasons.append(lab)
    if society:      # a link posted by a finance society: assume it's finance
        pts += 2
        kinds["investment"] = kinds.get("investment", 0) + 2
    if pts < 2:       # just the word "finance" + "competition" is not enough
        return None
    if not society and not STUDENT_RE.search(text) and not STRONG_RE.search(text):   # "X faces competition amid restructuring" etc.
        return None
    score = min(pts, 7)
    y, y1 = season_years()
    if str(y1) in text:
        score += 2
        reasons.append(f"mentions {y1}")
    elif str(y) in text:
        score += 1
    if STUDENT_RE.search(text):
        score += 1
    if OPEN_RE.search(text):
        score += 1
        reasons.append("open/intercollegiate")
    if CALL_RE.search(text):
        score += 1
        reasons.append("registration/deadline language")
    recap = bool(RECAP_RE.search(text))
    if recap:
        score -= 1
    if MBA_ONLY_RE.search(text):
        score -= 3
        reasons.append("MBA only?")
    kind = max(kinds, key=kinds.get) if kinds else "investment"
    # restructuring/credit trump general investment when present at all (his priority)
    for k in ("restructuring", "credit"):
        if kinds.get(k, 0) >= 3:
            kind = k
            break
    return score, kind, reasons[:4], recap


# =============================================================================================
# Sources
# =============================================================================================
def search_bing(q):
    r = fetch("https://www.bing.com/search", "Bing", params={"q": q, "format": "rss", "count": "30"})
    if r is None:
        return None
    soup = BeautifulSoup(r.content, "xml")
    items = soup.find_all("item")
    if not items and "<rss" not in r.text[:500]:
        HEALTH.fail("Bing", "no RSS returned (probably blocked)")
        return None
    return [{"title": clean(i.title.text if i.title else ""), "url": i.link.text if i.link else "",
             "snippet": clean(i.description.text if i.description else "", 400)} for i in items]


def _ddg_url(href):
    if href.startswith("//"):
        href = "https:" + href
    p = urllib.parse.urlsplit(href)
    if "duckduckgo.com" in p.netloc and p.path.startswith("/l/"):
        u = urllib.parse.parse_qs(p.query).get("uddg", [""])[0]
        return urllib.parse.unquote(u)
    return href


def search_ddg(q):
    r = fetch("https://html.duckduckgo.com/html/", "DuckDuckGo", method="POST", data={"q": q, "kl": "wt-wt"})
    if r is None:
        return None
    soup = BeautifulSoup(r.text, "lxml")
    res = []
    for div in soup.select("div.result"):
        a = div.select_one("a.result__a")
        if not a or not a.get("href"):
            continue
        sn = div.select_one(".result__snippet")
        res.append({"title": clean(a.get_text(" ")), "url": _ddg_url(a["href"]),
                    "snippet": clean(sn.get_text(" ") if sn else "", 400)})
    if not res and ("anomaly" in r.text.lower() or "captcha" in r.text.lower()):
        HEALTH.fail("DuckDuckGo", "bot check page (blocked this week)")
        return None
    return res


def search_mojeek(q):
    r = fetch("https://www.mojeek.com/search", "Mojeek", params={"q": q})
    if r is None:
        return None
    soup = BeautifulSoup(r.text, "lxml")
    res = []
    for li in soup.select("ul.results-standard li"):
        a = li.select_one("a.ob") or li.select_one("h2 a") or li.select_one("a")
        if not a or not a.get("href", "").startswith("http"):
            continue
        sn = li.select_one("p.s")
        res.append({"title": clean(a.get_text(" ")), "url": a["href"],
                    "snippet": clean(sn.get_text(" ") if sn else "", 400)})
    return res


GNEWS_EDITIONS = [("US", "en-US", "US", "US:en"), ("UK", "en-GB", "GB", "GB:en"),
                  ("Canada", "en-CA", "CA", "CA:en")]


def search_gnews(q, edition):
    name, hl, gl, ceid = edition
    src = f"Google News {name}"
    r = fetch("https://news.google.com/rss/search", src,
              params={"q": q + " when:90d", "hl": hl, "gl": gl, "ceid": ceid})
    if r is None:
        return None
    soup = BeautifulSoup(r.content, "xml")
    res = []
    for i in soup.find_all("item"):
        src_tag = i.find("source")
        res.append({"title": clean(i.title.text if i.title else ""),
                    "url": i.link.text if i.link else "",
                    "snippet": clean((i.description.text if i.description else ""), 300)
                               + (f" ({src_tag.text})" if src_tag else ""),
                    "news": True,
                    "published": i.pubDate.text if i.pubDate else ""})
    return res


ENGINES = [("Bing", search_bing), ("DuckDuckGo", search_ddg), ("Mojeek", search_mojeek)]


def run_searches(cfg, log=print):
    y, y1 = season_years()
    hits = []
    dead = {}
    queries = [q.replace("{y1}", str(y1)).replace("{y}", str(y)) for q in cfg.get("searches") or []]
    for q in queries:
        for name, fn in ENGINES:
            if dead.get(name, 0) >= 3:        # blocked 3 times in a row: skip it this week
                continue
            res = fn(q)
            if res is None:
                dead[name] = dead.get(name, 0) + 1
            else:
                dead[name] = 0
                HEALTH.ok(name)
                HEALTH.found(name, len(res))
                for h in res:
                    h.update(source=name, query=q)
                hits += res
            time.sleep(1.2)
        if "site:" not in q:
            for ed in GNEWS_EDITIONS:
                src = f"Google News {ed[0]}"
                if dead.get(src, 0) >= 3:
                    continue
                res = search_gnews(q, ed)
                if res is None:
                    dead[src] = dead.get(src, 0) + 1
                    continue
                dead[src] = 0
                HEALTH.ok(src)
                HEALTH.found(src, len(res))
                for h in res:
                    h.update(source=src, query=q)
                hits += res
                time.sleep(0.8)
        log(f"  searched: {q}  (total raw results so far: {len(hits)})")
    return hits


def parse_linktree(html):
    """Return [(title, url)] from a Linktree page (reads the page's embedded JSON)."""
    links = []
    soup = BeautifulSoup(html, "lxml")
    tag = soup.find("script", id="__NEXT_DATA__")
    if tag and tag.string:
        try:
            data = json.loads(tag.string)
        except ValueError:
            data = None

        def walk(o):
            if isinstance(o, dict):
                u, t = o.get("url"), o.get("title")
                if isinstance(u, str) and u.startswith("http") and isinstance(t, str):
                    links.append((clean(t), u))
                for v in o.values():
                    walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
        if data:
            walk(data)
    if not links:
        for a in soup.find_all("a", href=True):
            if a["href"].startswith("http") and "linktr.ee" not in a["href"]:
                links.append((clean(a.get_text(" ")), a["href"]))
    seen, out = set(), []
    for t, u in links:
        if "linktr.ee" in urllib.parse.urlsplit(u).netloc or u in seen:
            continue
        seen.add(u)
        out.append((t, u))
    return out


LINK_COMP_RE = re.compile(r"compet|pitch|challenge|case comp|contest|league|cup\b|showdown", re.I)


def run_linktrees(handles, log=print):
    found = []   # (handle, title, url)
    for h in handles:
        r = fetch(f"https://linktr.ee/{h}", "Linktrees")
        if r is None:
            continue
        links = parse_linktree(r.text)
        HEALTH.ok("Linktrees")
        HEALTH.found("Linktrees", len(links))
        found += [(h, t, u) for t, u in links]
        log(f"  linktree {h}: {len(links)} links")
        time.sleep(1)
    return found


def parse_feed(content):
    soup = BeautifulSoup(content, "xml")
    out = []
    for i in soup.find_all(["item", "entry"]):
        link = ""
        if i.link:
            link = i.link.get("href") or i.link.text
        desc = i.find(["description", "summary", "content"])
        date = i.find(["pubDate", "published", "updated"])
        out.append({"title": clean(i.title.text if i.title else ""), "url": (link or "").strip(),
                    "snippet": clean(desc.text if desc else "", 600),
                    "published": date.text if date else ""})
    return out


def run_feeds(feeds, log=print):
    hits = []
    for f in feeds:
        r = fetch(f, "RSS feeds")
        if r is None:
            continue
        items = parse_feed(r.content)
        HEALTH.ok("RSS feeds")
        HEALTH.found("RSS feeds", len(items))
        for it in items:
            it.update(source="RSS: " + urllib.parse.urlsplit(f).netloc, query="")
        hits += items
        log(f"  feed {f}: {len(items)} posts")
    return hits


# =============================================================================================
# History files
# =============================================================================================
def read_csv(path):
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv(path, rows, cols):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


SEEN_COLS = ["key", "title", "url", "kind", "region", "score", "deadline", "deadline_what",
             "first_seen", "last_seen", "sources", "why", "recap"]


# =============================================================================================
# Main pieces
# =============================================================================================
def known_list(cfg):
    out = []
    for k in cfg.get("known") or []:
        if not k.get("url") and not k.get("name"):
            continue
        out.append(k)
    return out


def matches_known(hit_url, hit_title, known):
    key = canon(hit_url)
    for k in known:
        ku = canon(k.get("url", ""))
        if ku and (key == ku or (len(ku) > 12 and key.startswith(ku))):
            return k
        if similar(hit_title, k.get("name", ""), 0.6):
            return k
    return None


def build_candidates(raw, cfg, known, seen_rows, log=print):
    """Score raw hits, drop noise and known comps, merge duplicates."""
    cands = {}
    for h in raw:
        url, title = h.get("url", ""), h.get("title", "")
        if not url or not title:
            continue
        text = f"{title}. {h.get('snippet', '')}"
        s = score_text(text, cfg, url, society=bool(h.get("from_society")))
        if not s:
            continue
        score, kind, why, recap = s
        if h.get("from_society"):
            score += 2
            why = ["new link on a society Linktree"] + why
        if matches_known(url, title, known):
            continue
        key = ("news:" + " ".join(sorted(tokens(title)))) if h.get("news") else canon(url)
        c = cands.get(key)
        if c is None or score > int(c["score"]):
            srcs = (c["sources"] + "; " if c else "") + h.get("source", "")
            cands[key] = {"key": key, "title": title, "url": url, "kind": kind,
                          "region": guess_region(url, text), "score": score,
                          "why": ", ".join(why), "recap": "yes" if recap else "",
                          "sources": srcs, "snippet": h.get("snippet", ""), "news": h.get("news", False)}
        else:
            if h.get("source", "") not in c["sources"]:
                c["sources"] += "; " + h.get("source", "")
    # collapse near-duplicate titles (same comp found under two URLs)
    out = []
    for c in sorted(cands.values(), key=lambda c: -int(c["score"])):
        if any(similar(c["title"], o["title"], 0.7) for o in out):
            continue
        out.append(c)
    log(f"  {len(raw)} raw results -> {len(out)} competition-looking finds (after removing noise and known comps)")
    return out


def enrich(c, log=print):
    """Open a new find's page to look for a deadline and who can enter."""
    if c.get("news") or re.search(r"instagram\.com|linkedin\.com|forms\.gle|docs\.google\.com", c["url"]):
        return
    r = fetch(c["url"], "Opening new finds", timeout=20, tries=1)
    if r is None or "html" not in r.headers.get("Content-Type", "html"):
        return
    HEALTH.ok("Opening new finds")
    text = page_text(r.text)[:60000]
    d = next_deadline(text)
    if d:
        c["deadline"] = d["date"].isoformat()
        c["deadline_what"] = cell(d["context"], 140)
    y, y1 = season_years()
    notes = []
    if str(y1) in text and f"mentions {y1}" not in c["why"]:
        c["score"] = int(c["score"]) + 1
        notes.append(f"page mentions {y1}")
    if MBA_ONLY_RE.search(text):
        c["score"] = int(c["score"]) - 3
        notes.append("page says MBA only?")
    if re.search(r"undergrad", text, re.I):
        notes.append("undergrads mentioned")
    if OPEN_RE.search(text):
        notes.append("open/intercollegiate")
    if notes:
        c["why"] = (c["why"] + ", " if c["why"] else "") + ", ".join(notes)


def watch_known_pages(known, out_dir, prev_dir, log=print):
    """Fetch each known comp's page; return (changes, auto_deadlines)."""
    changes, auto = [], []
    y, y1 = season_years()
    os.makedirs(os.path.join(out_dir, "pages"), exist_ok=True)
    for k in known:
        if k.get("ignore") or k.get("watch_page") is False or not k.get("url"):
            continue
        r = fetch(k["url"], "Known competition pages", timeout=25, tries=1)
        if r is None:
            FAILED_KNOWN.append(k["name"])
            continue
        HEALTH.ok("Known competition pages")
        text = page_text(r.text)[:80000]
        slug = re.sub(r"[^a-z0-9]+", "-", canon(k["url"]).lower())[:90].strip("-")
        prev_path = os.path.join(prev_dir, "pages", slug + ".txt")
        old = open(prev_path, encoding="utf-8").read() if os.path.exists(prev_path) else None
        with open(os.path.join(out_dir, "pages", slug + ".txt"), "w", encoding="utf-8") as f:
            f.write(text)
        now_dates = [x for x in find_dates(text) if x["has_year"]]
        for x in now_dates:
            if x["deadline"] and x["date"] >= TODAY:
                auto.append({"date": x["date"], "name": k["name"], "what": cell(x["context"], 120),
                             "url": k["url"], "source": "found on its page (double-check)"})
        if old is None:
            continue
        old_dates = {x["date"] for x in find_dates(old) if x["has_year"]}
        new_dates = [x for x in now_dates if x["date"] not in old_dates and x["date"] >= TODAY]
        new_year = str(y1) in text and str(y1) not in old
        if new_dates or new_year:
            what = "; ".join(f"{x['date']:%b %d, %Y}: {cell(x['context'], 80)}" for x in new_dates[:3])
            if new_year:
                what = (f"page now mentions {y1} (new edition announced?)" + ("; " + what if what else ""))
            changes.append({"name": k["name"], "what": what, "url": k["url"]})
    return changes, auto


def ics(deadlines):
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//altdata-watchers//comp radar//EN",
             "X-WR-CALNAME:Competition deadlines"]
    stamp = dt.datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    for d in deadlines:
        uid = hashlib.md5((d["name"] + str(d["date"])).encode()).hexdigest()
        summ = re.sub(r"[,;\\]", " ", f"DUE: {d['name']}")[:150]
        desc = re.sub(r"[,;\\\n]", " ", f"{d['what']} {d['url']}")[:500]
        lines += ["BEGIN:VEVENT", f"UID:{uid}@comp-radar", f"DTSTAMP:{stamp}",
                  f"DTSTART;VALUE=DATE:{d['date']:%Y%m%d}",
                  f"DTEND;VALUE=DATE:{(d['date'] + dt.timedelta(days=1)):%Y%m%d}",
                  f"SUMMARY:{summ}", f"DESCRIPTION:{desc}", "END:VEVENT"]
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


# =============================================================================================
# Report
# =============================================================================================
def render(cfg, deadlines, new, changes, new_disc, new_insta, first_run, counts):
    look = int(cfg.get("lookahead_days", 75))
    L = [f"# Competition radar: {TODAY.isoformat()}", "",
         f"New stock pitch, investment, credit and restructuring competitions, plus deadlines in the "
         f"next {look} days. Scanned {counts['queries']} searches on free search engines and Google "
         f"News, {counts['linktrees']} society Linktrees, {counts['feeds']} newsletter feeds and "
         f"{counts['known']} known competition pages. To stop seeing a find, add it to `known:` in "
         f"`comp_radar.yaml` (with `ignore: true` if it's not for you).", ""]

    L += [f"## Deadlines coming up (next {look} days)", ""]
    if deadlines:
        L += ["| Due | Days left | Competition | What's due | Where the date came from |", "|---|---|---|---|---|"]
        for d in deadlines:
            left = (d["date"] - TODAY).days
            name = f"[{cell(d['name'], 80)}]({d['url']})" if d.get("url") else cell(d["name"], 80)
            L.append(f"| {d['date']:%a %b %d} | {left} | {name} | {cell(d['what'], 120)} | {d['source']} |")
    else:
        L.append(f"_Nothing due in the next {look} days that the radar knows of._")
    L.append("")

    L += ["## New this week", ""]
    if first_run:
        L += ["_First run: everything below is new to the radar. From next week on, this list only shows "
              "competitions it hasn't shown you before._", ""]
    if new:
        L += ["| Score | Competition | Type | Region | Deadline found | Why it was flagged |", "|---|---|---|---|---|---|"]
        for c in new:
            dl = c.get("deadline") or ""
            if dl:
                dl = dt.date.fromisoformat(dl).strftime("%b %d, %Y")
            recap = " (write-up of a past edition)" if c.get("recap") else ""
            L.append(f"| {c['score']} | [{cell(c['title'], 90)}]({c['url']}){recap} | {c['kind']} | "
                     f"{c['region']} | {dl or '?'} | {cell(c['why'], 90)} |")
    else:
        L.append("_No new competitions this week._")
    L.append("")

    if changes:
        L += ["## Known competitions with news on their page", "",
              "| Competition | What changed |", "|---|---|"]
        for ch in changes:
            L.append(f"| [{cell(ch['name'], 80)}]({ch['url']}) | {cell(ch['what'], 200)} |")
        L.append("")

    if new_disc or new_insta:
        L += ["## New student-society pages found", ""]
        for d in new_disc[:15]:
            L.append(f"- Now watching [linktr.ee/{d['handle']}](https://linktr.ee/{d['handle']}) "
                     f"(found via: {cell(d['found_via'], 80)})")
        if new_insta:
            L += ["", "Instagram accounts that posted about competitions (Instagram can't be read "
                  "without logging in, so follow these yourself):", ""]
            for a in new_insta[:15]:
                L.append(f"- [@{a['handle']}](https://www.instagram.com/{a['handle']}/): {cell(a['title'], 90)}")
        L.append("")

    L += ["## How the scan went", "", "| Source | Worked | Failed | Results | Note |", "|---|---|---|---|---|"]
    for src, r in sorted(HEALTH.rows.items()):
        L.append(f"| {src} | {r['ok']} | {r['fail']} | {r['found']} | {cell(r['note'], 90)} |")
    if FAILED_KNOWN:
        L += ["", "Known competition pages that didn't load (fix or remove their url in "
              "`comp_radar.yaml` if this repeats): " + "; ".join(cell(n, 60) for n in FAILED_KNOWN)]
    L += ["", "Some search engines block GitHub's computers in some weeks; the others cover for them. "
          "Full history: `data/comp_radar/seen.csv`. Calendar file: `data/comp_radar/deadlines.ics`.", ""]
    return "\n".join(L)


# =============================================================================================
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="write to --out only; don't update history")
    ap.add_argument("--out", default=None, help="output folder (default data/comp_radar)")
    ap.add_argument("--only", default="", help="comma list of: search,linktrees,feeds,known")
    ap.add_argument("--max-queries", type=int, default=0, help="only run the first N searches (testing)")
    a = ap.parse_args(argv)

    with open(os.path.join(ROOT, "comp_radar.yaml")) as f:
        cfg = yaml.safe_load(f) or {}
    if a.max_queries:
        cfg["searches"] = (cfg.get("searches") or [])[:a.max_queries]
    out = a.out or (os.path.join(ROOT, "test-output", "comp_radar") if a.dry_run else DATA)
    os.makedirs(os.path.join(out, "reports"), exist_ok=True)
    only = {x.strip() for x in a.only.split(",") if x.strip()}
    want = lambda s: not only or s in only

    known = known_list(cfg)
    seen_rows = read_csv(os.path.join(DATA, "seen.csv"))
    seen = {r["key"]: r for r in seen_rows}
    first_run = not seen_rows
    lt_rows = read_csv(os.path.join(DATA, "linktree_links.csv"))
    lt_seen = {(r["handle"], r["url"]) for r in lt_rows}
    lt_disc = read_csv(os.path.join(DATA, "linktrees_discovered.csv"))
    ig_rows = read_csv(os.path.join(DATA, "instagram_accounts.csv"))
    ig_seen = {r["handle"] for r in ig_rows}
    stamp = TODAY.isoformat()

    raw = []
    # 1. searches
    if want("search"):
        print("Searching...")
        raw += run_searches(cfg)
    # 2. feeds
    if want("feeds"):
        print("Reading feeds...")
        raw += run_feeds(cfg.get("feeds") or [])

    # 3. discover new society Linktrees + Instagram accounts from search results
    handles = list(dict.fromkeys([str(h).strip() for h in (cfg.get("linktrees") or [])] +
                                 [r["handle"] for r in lt_disc]))
    new_disc, new_insta = [], []
    for h in raw:
        p = urllib.parse.urlsplit(h.get("url", ""))
        seg = [s for s in p.path.split("/") if s]
        text = f"{h.get('title', '')} {h.get('snippet', '')}"
        if p.netloc.endswith("linktr.ee") and seg:
            hd = seg[0]
            if hd not in handles and re.search(r"financ|invest|soc|club|capital|fund|econ", text + hd, re.I):
                handles.append(hd)
                new_disc.append({"handle": hd, "first_seen": stamp, "found_via": cell(h.get("title"), 120)})
        if p.netloc.endswith("instagram.com") and seg and seg[0] not in ("p", "reel", "reels", "explore", "stories"):
            hd = seg[0]
            if hd not in ig_seen and score_text(text, cfg):
                ig_seen.add(hd)
                new_insta.append({"handle": hd, "first_seen": stamp, "title": cell(h.get("title"), 120)})
    handles = handles[:60]

    # 4. Linktrees: new links that look like competitions become candidates
    new_links = []
    lt_now = []
    if want("linktrees"):
        print(f"Reading {len(handles)} Linktrees...")
        for hd, t, u in run_linktrees(handles):
            lt_now.append({"handle": hd, "title": t, "url": u, "first_seen": stamp, "last_seen": stamp})
            if (hd, u) not in lt_seen:
                lt_seen.add((hd, u))
                if LINK_COMP_RE.search(t + " " + u):
                    new_links.append((hd, t, u))
                    raw.append({"title": f"{t} (linktr.ee/{hd})", "url": u,
                                "snippet": f"posted by student society linktr.ee/{hd}",
                                "source": f"Linktree {hd}", "from_society": True})

    # 5. score, de-noise, find what's new
    print("Scoring...")
    cands = build_candidates(raw, cfg, known, seen_rows)
    min_score = int(cfg.get("min_score", 4))
    new = []
    for c in cands:
        old = seen.get(c["key"])
        if old is None:
            dup = next((r for r in seen_rows if similar(r["title"], c["title"], 0.75)), None)
            old = dup
        if old is None and int(c["score"]) >= min_score:
            new.append(c)
        elif old is not None:
            old["last_seen"] = stamp
    new.sort(key=lambda c: -int(c["score"]))
    print(f"  {len(new)} new finds at score >= {min_score}")
    for c in new[: int(cfg.get("max_pages_to_open", 35))]:
        enrich(c)
        time.sleep(0.5)
    new = [c for c in new if int(c["score"]) >= min_score]
    new.sort(key=lambda c: (-int(c["score"]), c["title"]))
    for c in new:
        c.update(first_seen=stamp, last_seen=stamp)
        seen[c["key"]] = c
        seen_rows.append(c)

    # 6. known pages
    changes, auto = [], []
    if want("known"):
        print("Checking known competition pages...")
        changes, auto = watch_known_pages(known, out, DATA)

    # 7. deadlines: what you listed + explicit-year dates on known pages + dated finds
    look = int(cfg.get("lookahead_days", 75))
    horizon = TODAY + dt.timedelta(days=look)
    deadlines = []
    for k in known:
        if k.get("ignore") or not k.get("deadline"):
            continue
        d = k["deadline"] if isinstance(k["deadline"], dt.date) else dt.date.fromisoformat(str(k["deadline"]))
        if TODAY <= d:
            deadlines.append({"date": d, "name": k["name"], "what": k.get("deadline_what", ""),
                              "url": k.get("url", "").split("#")[0], "source": "comp_radar.yaml (confirmed)"})
    listed = {(d["name"], d["date"]) for d in deadlines}
    for x in auto:
        if (x["name"], x["date"]) not in listed and not any(d["name"] == x["name"] and d["date"] == x["date"] for d in deadlines):
            deadlines.append(x)
    for r in seen.values():
        if r.get("deadline") and int(r.get("score") or 0) >= min_score:
            d = dt.date.fromisoformat(r["deadline"])
            if d >= TODAY:
                deadlines.append({"date": d, "name": r["title"], "what": r.get("deadline_what", ""),
                                  "url": r["url"], "source": "found on a new find's page (double-check)"})
    deadlines.sort(key=lambda d: d["date"])
    upcoming = [d for d in deadlines if d["date"] <= horizon]

    counts = {"queries": len(cfg.get("searches") or []) if want("search") else 0,
              "linktrees": len(handles) if want("linktrees") else 0,
              "feeds": len(cfg.get("feeds") or []) if want("feeds") else 0,
              "known": len([k for k in known if not k.get("ignore") and k.get("watch_page") is not False])
                       if want("known") else 0}
    md = render(cfg, upcoming, new[: int(cfg.get("max_new_in_report", 25))], changes,
                new_disc, new_insta, first_run, counts)

    with open(os.path.join(out, "LATEST.md"), "w", encoding="utf-8") as f:
        f.write(md)
    with open(os.path.join(out, "reports", f"{stamp}.md"), "w", encoding="utf-8") as f:
        f.write(md)
    with open(os.path.join(out, "deadlines.ics"), "w", encoding="utf-8") as f:
        f.write(ics(deadlines))

    hist_dir = out if a.dry_run else DATA     # a dry run never touches the real history
    if True:
        # keep last_seen fresh on old Linktree links too
        lt_index = {(r["handle"], r["url"]): r for r in lt_rows}
        for r in lt_now:
            k = (r["handle"], r["url"])
            if k in lt_index:
                lt_index[k]["last_seen"] = stamp
                lt_index[k]["title"] = r["title"]
            else:
                lt_index[k] = r
        write_csv(os.path.join(hist_dir, "seen.csv"), list(seen.values()), SEEN_COLS)
        write_csv(os.path.join(hist_dir, "linktree_links.csv"), list(lt_index.values()),
                  ["handle", "title", "url", "first_seen", "last_seen"])
        write_csv(os.path.join(hist_dir, "linktrees_discovered.csv"), lt_disc + new_disc,
                  ["handle", "first_seen", "found_via"])
        write_csv(os.path.join(hist_dir, "instagram_accounts.csv"), ig_rows + new_insta,
                  ["handle", "first_seen", "title"])
        log_path = os.path.join(hist_dir, "run_log.csv")
        log_rows = read_csv(os.path.join(DATA, "run_log.csv"))
        for src, r in HEALTH.rows.items():
            log_rows.append({"run_date": stamp, "source": src, "worked": r["ok"], "failed": r["fail"],
                             "results": r["found"], "note": r["note"]})
        write_csv(log_path, log_rows, ["run_date", "source", "worked", "failed", "results", "note"])

    print(f"\nDone: {len(upcoming)} deadlines coming up, {len(new)} new finds, {len(changes)} page changes.")
    print(f"Report: {os.path.join(out, 'LATEST.md')}")
    # fail the run (red X) only if literally every source failed, so a broken week is visible
    if HEALTH.rows and all(r["ok"] == 0 for r in HEALTH.rows.values()):
        print("Every source failed this week.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
