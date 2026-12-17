"""
jobs_teardown.py: reads what job postings SAY, not just how many there are.

WHAT IT DOES (plain English)
  Every Monday it downloads the full text of every open job posting at ~120 listed companies
  (your watchlist, its rivals and a broad sample) from the free public job-board feeds that
  Greenhouse, Lever, Ashby and Workday put behind careers pages. Then, for each company:
    1. THEMES: what share of postings talk about restructuring, collections/credit losses, FDA
       remediation, accounting-control fixes, ERP cutovers, M&A integration, spin-off prep,
       product launches, new plants, new countries, pricing, investigations, wind-downs, AI
       (the phrase lists are in jobs_teardown.yaml).
    2. SPIKES: a theme far above the company's normal (its own past weeks once there are 3+;
       before that, the typical company in the sample).
    3. NAMES THE FILINGS DON'T MENTION: product names / codenames / trademarks (Omnipod 6-style
       words with a version number, a (R)/TM sign, or CamelCase) that appear in job ads but NOT
       in the company's latest 10-K or 10-Q. Words used by 4+ companies (Python, Salesforce...)
       are dropped as generic.
    4. OPEN TOP SEATS: CFO, controller, chief accounting officer, general counsel, head of
       quality, "interim"... (an exit tell; pairs with data/exits/).
    5. WEEK OVER WEEK: new and pulled postings, and which themes the pulled ones belonged to
       (pulling every launch role = a delay; pulling sales roles = a freeze).
    6. YOUR NAMES: every theme and watch word (yaml watch_terms) with an example sentence.

  Writes data/jobs_teardown/LATEST.md (with the "why it matters" box from why.yaml) plus history:
    companies_history.csv   one row per company per week (jobs, new, pulled, median posted pay)
    themes_history.csv      one row per company x theme per week
    postings/<T>.json       the current postings (title, place, themes, terms; no full text)
    terms/<T>.json          every product-like name ever seen and when it first appeared
    boards.csv              which job board worked for each company

  Free: GitHub Actions, no keys, no Claude credits. Run by .github/workflows/jobs_teardown.yml.
  python jobs_teardown.py              full run
  python jobs_teardown.py --only PODD  one company (testing)
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import html
import json
import os
import re
import statistics
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import requests
import yaml
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "data" / "jobs_teardown"
TODAY = os.environ.get("JT_TODAY") or dt.date.today().isoformat()
CONTACT = os.environ.get("ALTDATA_CONTACT", "") or "student-research"
UA = f"altdata-watchers/1.0 ({CONTACT})"
BROWSER_UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
S = requests.Session()
S.headers["User-Agent"] = UA
STATUS: list[str] = []


def yf(t: str) -> str:
    return f"[{t}](https://finance.yahoo.com/quote/{t})"


def clean(raw: str) -> str:
    """HTML -> plain text (Greenhouse sends escaped HTML)."""
    if not raw:
        return ""
    raw = html.unescape(raw)
    txt = BeautifulSoup(raw, "html.parser").get_text(" ") if "<" in raw else raw
    return re.sub(r"\s+", " ", txt).strip()


def get_json(url, **kw):
    r = S.get(url, timeout=40, **kw)
    if r.status_code != 200:
        raise RuntimeError(f"{r.status_code}")
    return r.json()


# ------------------------------------------------------------------ job boards

def greenhouse(slug):
    d = get_json(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs", params={"content": "true"})
    jobs = d.get("jobs", [])
    return [{"id": f"gh{j['id']}", "title": j.get("title", ""),
             "dept": ", ".join(x["name"] for x in j.get("departments", [])),
             "loc": (j.get("location") or {}).get("name", ""), "url": j.get("absolute_url", ""),
             "text": clean(j.get("content", ""))} for j in jobs]


def lever(slug):
    d = get_json(f"https://api.lever.co/v0/postings/{slug}", params={"mode": "json"})
    if not isinstance(d, list):
        raise RuntimeError("not a board")
    out = []
    for j in d:
        c = j.get("categories") or {}
        parts = [j.get("descriptionPlain", "")] + [
            (x.get("text", "") + " " + clean(x.get("content", ""))) for x in j.get("lists", [])
        ] + [j.get("additionalPlain", "")]
        out.append({"id": f"lv{j['id']}", "title": j.get("text", ""), "dept": c.get("department") or c.get("team") or "",
                    "loc": c.get("location", ""), "url": j.get("hostedUrl", ""), "text": clean(" ".join(parts))})
    return out


def ashby(slug):
    d = get_json(f"https://api.ashbyhq.com/posting-api/job-board/{slug}", params={"includeCompensation": "true"})
    out = []
    for j in d.get("jobs", []):
        comp = (j.get("compensation") or {}).get("compensationTierSummary") or ""
        out.append({"id": f"ab{j['id']}", "title": j.get("title", ""), "dept": j.get("department") or j.get("team") or "",
                    "loc": j.get("location", ""), "url": j.get("jobUrl", ""),
                    "text": clean((j.get("descriptionPlain") or j.get("descriptionHtml") or "") + " " + comp)})
    return out


def workday(url, known: dict, cap: int):
    m = re.match(r"https?://([^.]+)\.(wd\d+)\.myworkdayjobs\.com/(?:[a-z]{2}-[A-Z]{2}/)?([^/?#]+)", url)
    if not m:
        raise RuntimeError("bad Workday URL")
    tenant, wd, site = m.groups()
    host = f"https://{tenant}.{wd}.myworkdayjobs.com"
    api = f"{host}/wday/cxs/{tenant}/{site}"
    head = {"Accept": "application/json", "Content-Type": "application/json", "User-Agent": BROWSER_UA,
            "Accept-Language": "en-US", "Origin": host, "Referer": f"{host}/{site}"}
    posts, offset, total = [], 0, None
    while offset < 2000:
        for attempt in range(3):
            r = S.post(f"{api}/jobs", json={"appliedFacets": {}, "limit": 20, "offset": offset, "searchText": ""},
                       headers=head, timeout=40)
            if r.status_code != 429:
                break
            time.sleep(8 * (attempt + 1))
        if r.status_code != 200:
            raise RuntimeError(f"Workday answered {r.status_code}")
        d = r.json()
        total = d.get("total") or total or 0
        batch = d.get("jobPostings", [])
        if not batch:
            break
        posts += batch
        offset += len(batch)
        if offset >= total:
            break
        time.sleep(0.6)
    out, fetched = [], 0
    for j in posts:
        path = j.get("externalPath") or ""
        jid = "wd" + (path.rsplit("_", 1)[-1] if "_" in path else path)
        row = {"id": jid, "title": j.get("title", ""), "dept": "", "loc": j.get("locationsText", ""),
               "url": f"{host}/{site}{path}", "text": ""}
        if jid in known:                      # text already read in an earlier week
            row["_reuse"] = True
        elif fetched < cap:
            try:
                r = S.get(f"{api}{path}", headers=head, timeout=40)
                if r.status_code == 200:
                    info = r.json().get("jobPostingInfo", {})
                    row["text"] = clean(info.get("jobDescription", ""))
                fetched += 1
                time.sleep(0.4)
            except requests.RequestException:
                pass
        out.append(row)
    return out


def load_board(tk, spec, boards: dict, known: dict, cfg):
    """Returns (ats, slug, postings). Tries the board that worked last time first."""
    if isinstance(spec, dict) and spec.get("workday"):
        return "workday", spec["workday"], workday(spec["workday"], known, int(cfg.get("workday_detail_cap", 250)))
    if isinstance(spec, dict) and spec.get("board"):
        spec = spec["board"]
    slugs = spec if isinstance(spec, list) else [spec]
    tries = []
    prev = boards.get(tk)
    if prev and prev.get("ats") in ("greenhouse", "lever", "ashby") and prev.get("slug") in slugs:
        tries.append((prev["ats"], prev["slug"]))
    for s in slugs:
        for a in ("greenhouse", "lever", "ashby"):
            if (a, s) not in tries:
                tries.append((a, s))
    fns = {"greenhouse": greenhouse, "lever": lever, "ashby": ashby}
    for a, s in tries:
        try:
            jobs = fns[a](s)
        except Exception:
            continue
        if jobs:
            return a, s, jobs
    raise RuntimeError("no public Greenhouse/Lever/Ashby board under " + "/".join(slugs))


# ------------------------------------------------------------------ reading the text

PAY = re.compile(r"\$\s?(\d{2,3}(?:,\d{3})+|\d{2,3}(?:\.\d)?\s?[kK])(?:\.00)?\s*(?:-|–|—|to)\s*\$?\s?"
                 r"(\d{2,3}(?:,\d{3})+|\d{2,3}(?:\.\d)?\s?[kK])")


def pay_mid(text):
    def v(x):
        x = x.replace(",", "").replace(" ", "")
        return float(x[:-1]) * 1000 if x[-1] in "kK" else float(x)
    for a, b in PAY.findall(text):
        lo, hi = v(a), v(b)
        if 20000 <= lo <= hi <= 2_000_000:
            return (lo + hi) / 2
    return None


TERM_RX = [
    re.compile(r"\b([A-Z][A-Za-z]+(?:[ -][A-Z][A-Za-z]+)?)\s*[®™]"),                    # Treats®
    re.compile(r"\b([A-Z][a-z][a-zA-Z]+[ -](?:\d{1,2}(?:\.\d)?|[IVX]{1,3}|Pro|Max|Mini|Plus|Gen ?\d))\b(?![+,–\-/\d%]|\.\d|\s*(?:-|–|to)\s*\d)"),  # Omnipod 6
    re.compile(r"\b([A-Z][a-z]+[A-Z][A-Za-z]+(?:[ -]\d{1,2})?)\b"),                       # SmartAdjust
    re.compile(r"(?:[Pp]roject|[Cc]ode ?name|[Pp]rogram)\s+[\"“']?([A-Z][a-zA-Z]{3,})\b"),  # Project Falcon
]
STOP_TERMS = {
    "Microsoft", "LinkedIn", "PowerPoint", "JavaScript", "TypeScript", "GitHub", "GitLab", "YouTube",
    "iPhone", "iPad", "MacOS", "PhD", "McKinsey", "DevOps", "MySQL", "PostgreSQL", "NoSQL", "OpenAI",
    "ChatGPT", "PyTorch", "TensorFlow", "BigQuery", "DynamoDB", "GraphQL", "NetSuite", "QuickBooks",
    "SharePoint", "HubSpot", "SalesForce", "FedEx", "McDonald", "DoorDash", "PayPal", "WordPress",
    "Covid", "COVID", "Windows 10", "Windows 11", "Section 508", "Title VII", "Title IX", "Level 3", "Level 2",
    "Level 1", "Grade 1", "Fortune 10", "Fortune 100", "Phase 1", "Phase 2", "Phase 3", "Tier 1", "Tier 2", "Series A", "Series B", "Python 3",
    "Office 365", "Microsoft 365", "Covid-19", "Form I", "Part 11", "Class II", "Class III", "Day 1", "Fortune 500",
    "Inc 5000", "Java 8", "Java 17", "Web 3", "Industry 4", "Workday", "ServiceNow", "Tableau", "CrowdStrike",
}


STOP_WORDS = set("""january february march april may june july august september october november december
monday tuesday wednesday thursday friday saturday sunday mon tue tues wed thu thurs fri sat sun
english spanish french german italian portuguese japanese korean mandarin chinese hindi arabic dutch
zone tier level grade class series phase step section part hybrid remote onsite require requires required
requirements within ideally bring friendly perks career benefits english tls http html sql
clickup jira confluence asana slack zoom notion figma okta snowflake databricks onelake looker
netsuite oracle sap workday servicenow salesforce hubspot marketo zendesk gong outreach tableau
newrelic datadog splunk grafana prometheus kubernetes terraform ansible saltstack puppet chef
macbooks macbook iphone android linkedin youtube instagram tiktok discoverorg zoominfo haloit
covey librechat opencode copilot chatgpt claude gemini glean openai""".split())


def find_terms(text):
    found = set()
    for rx in TERM_RX:
        for t in rx.findall(text):
            t = t.strip()
            if len(t) < 4 or t in STOP_TERMS or t.split()[0] in ("The", "Our", "This", "We", "You", "Your", "In", "At",
                                                              "For", "As", "If", "Level", "Step", "Phase",
                                                              "Section", "Chapter", "Part", "Grade", "Year"):
                continue
            found.add(t)
    return found


def compile_themes(cfg):
    return {k: (v.get("label", k), re.compile("|".join(f"(?:{p})" for p in v["phrases"]), re.I))
            for k, v in (cfg.get("themes") or {}).items()}


def snippet(text, m, width=110):
    a = max(0, m.start() - width // 2)
    s = text[a:a + width + len(m.group(0))].strip()
    return ("..." if a else "") + s.replace("|", "/") + "..."


SENT_SPLIT = re.compile(r"(?<=[.!?•])\s+")


def strip_boilerplate(jobs):
    """Removes sentences repeated across many of a company's postings ("About us", benefits,
    equal-opportunity text), so a theme word in the boilerplate doesn't tag every posting."""
    texts = [j for j in jobs if j.get("text")]
    if len(texts) < 5:
        return
    cnt = Counter()
    for j in texts:
        cnt.update({s.strip() for s in SENT_SPLIT.split(j["text"]) if len(s.strip()) > 25})
    limit = max(3, 0.3 * len(texts))
    common = {s for s, c in cnt.items() if c >= limit}
    if not common:
        return
    for j in texts:
        j["text"] = " ".join(s for s in SENT_SPLIT.split(j["text"]) if s.strip() not in common)


def analyse(jobs, themes, exec_rx, watch):
    """Tags each posting. Returns per-company summary."""
    strip_boilerplate(jobs)
    out = {"themes": Counter(), "examples": {}, "watch": Counter(), "watch_ex": {}, "terms": Counter(),
           "term_ex": {}, "exec": [], "pay": []}
    for j in jobs:
        if exec_rx.search(j["title"]) and not EXEC_EXCLUDE.search(j["title"]):
            out["exec"].append(j)
        old = j.pop("_old", None)
        if old and not j.get("text"):          # Workday posting read in an earlier week: reuse its tags
            j["themes"], j["terms"], j["pay"] = old.get("themes", []), old.get("terms", []), old.get("pay")
            for k in j["themes"]:
                out["themes"][k] += 1
            for t in j["terms"]:
                out["terms"][t] += 1
            if j["pay"]:
                out["pay"].append(j["pay"])
            continue
        text = j.get("text") or ""
        full = j["title"] + " . " + text
        j["themes"] = []
        for key, (label, rx) in themes.items():
            m = rx.search(full)
            if m:
                j["themes"].append(key)
                out["themes"][key] += 1
                out["examples"].setdefault(key, (j["title"], snippet(full, m)))
        for w in watch:
            m = re.search(r"\b" + re.escape(w) + r"\b", full, re.I)
            if m:
                out["watch"][w] += 1
                out["watch_ex"].setdefault(w, (j["title"], snippet(full, m)))
        j["terms"] = sorted(find_terms(text))
        for t in j["terms"]:
            out["terms"][t] += 1
            out["term_ex"].setdefault(t, (j["title"], snippet(text, re.search(re.escape(t), text))))
        p = pay_mid(text)
        j["pay"] = p
        if p:
            out["pay"].append(p)
    return out


# ------------------------------------------------------------------ SEC: is the name in the filings?

_SEC_MAP = None
SEC_ERRORS: Counter = Counter()
EXEC_EXCLUDE = re.compile(r"$^")


def sec_text(ticker, cache: dict):
    """Latest 10-K + 10-Q text (lower case), or None if not an SEC filer / blocked."""
    global _SEC_MAP
    if ticker in cache:
        return cache[ticker]
    h = {"User-Agent": f"altdata-trackers research {os.environ.get('ALTDATA_CONTACT') or 'research-bot admin@example.org'}"}
    try:
        if _SEC_MAP is None:
            d = requests.get("https://www.sec.gov/files/company_tickers.json", headers=h, timeout=40).json()
            _SEC_MAP = {v["ticker"].upper(): int(v["cik_str"]) for v in d.values()}
        cik = _SEC_MAP.get(ticker.upper().replace(".", "-"))
        if not cik:
            cache[ticker] = None
            return None
        sub = requests.get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json", headers=h, timeout=40).json()
        rec = sub["filings"]["recent"]
        got, txt = set(), []
        for form, acc, doc in zip(rec["form"], rec["accessionNumber"], rec["primaryDocument"]):
            if form in ("10-K", "10-Q", "20-F", "40-F", "424B4", "S-1") and form not in got:
                got.add(form)
                url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}/{doc}"
                r = requests.get(url, headers=h, timeout=60)
                time.sleep(0.15)
                if r.status_code == 200:
                    txt.append(clean(r.text).lower())
            if len(got) >= 2 or (got and len(txt) >= 2):
                break
        cache[ticker] = " ".join(txt) or None
    except Exception as e:
        cache[ticker] = None
        SEC_ERRORS[type(e).__name__ + ": " + str(e)[:80]] += 1
    return cache[ticker]


# ------------------------------------------------------------------ history helpers

def read_csv(path):
    if not path.exists():
        return []
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def append_csv(path, rows, fields):
    new = not path.exists()
    old = [r for r in read_csv(path) if r.get("run_date") != TODAY] if not new else []
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in old + rows:
            w.writerow({k: r.get(k, "") for k in fields})


def load_json(path, default):
    try:
        return json.loads(path.read_text())
    except Exception:
        return default


# ------------------------------------------------------------------ main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="comma-separated tickers")
    args = ap.parse_args()
    cfg = yaml.safe_load(open(ROOT / "jobs_teardown.yaml"))
    wl = yaml.safe_load(open(ROOT / "watchlist.yaml")).get("companies", [])
    mine = []
    universe = {}
    for c in wl:
        if c.get("jobs"):
            universe[c["ticker"]] = c["jobs"]
            mine.append(c["ticker"])
    for tk, spec in (cfg.get("companies") or {}).items():
        universe.setdefault(tk, spec)
    if args.only:
        keep = {t.strip().upper() for t in args.only.split(",")}
        universe = {k: v for k, v in universe.items() if k.upper() in keep}

    for sub in ("postings", "terms"):
        (OUT / sub).mkdir(parents=True, exist_ok=True)
    boards = {r["ticker"]: r for r in read_csv(OUT / "boards.csv")}
    themes = compile_themes(cfg)
    exec_rx = re.compile("|".join(f"(?:{p})" for p in cfg.get("exec_titles", [])), re.I)
    global EXEC_EXCLUDE
    EXEC_EXCLUDE = re.compile(cfg.get("exec_exclude") or r"$^", re.I)
    watch_cfg = cfg.get("watch_terms") or {}

    results, failed = {}, {}
    for tk, spec in universe.items():
        prev = load_json(OUT / "postings" / f"{tk}.json", {})
        try:
            ats, slug, jobs = load_board(tk, spec, boards, prev, cfg)
        except Exception as e:
            failed[tk] = str(e)[:120]
            boards[tk] = {"ticker": tk, "ats": "", "slug": str(spec)[:80], "status": failed[tk],
                          "last_ok": (boards.get(tk) or {}).get("last_ok", "")}
            print(tk, "FAILED", failed[tk])
            continue
        # Workday postings we skipped re-reading: reuse their old tags
        for j in jobs:
            if j.pop("_reuse", False) and j["id"] in prev:
                j["_old"] = prev[j["id"]]
        a = analyse(jobs, themes, exec_rx, watch_cfg.get(tk, []))
        boards[tk] = {"ticker": tk, "ats": ats, "slug": slug, "status": "ok", "last_ok": TODAY}
        results[tk] = {"ats": ats, "jobs": jobs, "a": a, "prev": prev,
                       "with_text": sum(1 for j in jobs if j.get("text"))}
        print(f"{tk}: {len(jobs)} postings on {ats}/{slug}")
        time.sleep(0.3)

    # ---- generic-word filter: product-like names used by 4+ companies are tech stack, not news
    term_cos = Counter()
    for tk, r in results.items():
        for t in r["a"]["terms"]:
            term_cos[t.lower()] += 1
    generic = {t for t, n in term_cos.items() if n >= 2}      # a name used at 2+ companies is a tool, not a product
    # a word that is often written in lower case ("zone", "require", "perks") is ordinary English, not a name
    lower = Counter()
    for r in results.values():
        for j in r["jobs"]:
            lower.update(w for w in re.findall(r"\b[a-z]{3,}\b", j.get("text") or ""))

    def is_name(t, c, n_jobs):
        first = re.split(r"[ -]", t)[0]
        if first.lower() in STOP_WORDS or lower[first.lower()] >= 5:
            return False
        if n_jobs >= 20 and c >= 0.25 * n_jobs:              # in a quarter of all ads = benefits/footer text
            return False
        return True

    # ---- theme shares + "normal" levels
    hist = read_csv(OUT / "themes_history.csv")
    past = defaultdict(list)                     # (ticker, theme) -> past shares
    past_weeks = defaultdict(set)
    for h in hist:
        if h["run_date"] != TODAY:
            past[(h["ticker"], h["theme"])].append(float(h["share"] or 0))
            past_weeks[h["ticker"]].add(h["run_date"])
    share = {}
    for tk, r in results.items():
        n = max(len(r["jobs"]), 1)
        share[tk] = {k: 100.0 * r["a"]["themes"][k] / n for k in themes}
    big = [tk for tk, r in results.items() if len(r["jobs"]) >= 10]
    market = {k: statistics.median([share[tk][k] for tk in big]) if big else 0 for k in themes}

    spikes = []
    min_n, min_pts = int(cfg.get("spike_min_postings", 3)), float(cfg.get("spike_min_points", 8))
    for tk, r in results.items():
        own = len(past_weeks[tk]) >= 3
        for k, (label, _) in themes.items():
            cnt = r["a"]["themes"][k]
            if cnt < min_n:
                continue
            normal = statistics.mean(past[(tk, k)]) if own and past[(tk, k)] else market[k]
            if k == "ai" and not own:
                continue                                  # everybody hires for AI; only own-history spikes count
            if share[tk][k] - normal >= min_pts and share[tk][k] >= 2.5 * max(normal, 1):
                title, ex = r["a"]["examples"][k]
                spikes.append((share[tk][k] - normal, tk, label, cnt, len(r["jobs"]), share[tk][k], normal,
                               "own past weeks" if own else "typical company", title, ex))
    spikes.sort(reverse=True)

    # ---- product-like names: new vs history, and missing from SEC filings
    sec_cache, unfiled, newterms = {}, [], []
    for tk, r in results.items():
        seen = load_json(OUT / "terms" / f"{tk}.json", {})
        first_run = not seen
        cands = [(t, c) for t, c in r["a"]["terms"].most_common()
                 if t.lower() not in generic and is_name(t, c, len(r["jobs"]))]
        for t, c in cands:
            if t not in seen:
                seen[t] = TODAY
                if not first_run:
                    newterms.append((tk, t, c, r["a"]["term_ex"].get(t, ("", ""))))
        (OUT / "terms" / f"{tk}.json").write_text(json.dumps(seen, indent=0, sort_keys=True))
        strong = [(t, c) for t, c in cands if c >= 2 or tk in mine][:25]
        if not strong:
            continue
        filed = sec_text(tk, sec_cache)
        if filed is None:
            continue
        for t, c in strong:
            if t.lower() not in filed and t.split()[0].lower() not in ("senior", "junior", "associate"):
                unfiled.append((c, tk, t, r["a"]["term_ex"].get(t, ("", ""))))
    unfiled.sort(key=lambda x: (-(x[1] in mine), -x[0]))

    # ---- week over week (new / pulled postings, pulled by theme), pay
    hist_rows, theme_rows, pulled_rows = [], [], []
    for tk, r in results.items():
        prev = r["prev"]
        now_ids = {j["id"] for j in r["jobs"]}
        new = [j for j in r["jobs"] if j["id"] not in prev] if prev else []
        gone = [v for k, v in prev.items() if k not in now_ids] if prev else []
        r["new"], r["gone"] = new, gone
        gone_themes = Counter(t for g in gone for t in g.get("themes", []))
        if prev and (len(gone) >= max(5, 0.3 * len(prev)) or any(
                c >= 3 and c == sum(1 for v in prev.values() if k in v.get("themes", []))
                for k, c in gone_themes.items())):
            pulled_rows.append((tk, len(prev), len(gone), len(new), gone_themes))
        pays = r["a"]["pay"]
        hist_rows.append({"run_date": TODAY, "ticker": tk, "ats": r["ats"], "jobs": len(r["jobs"]),
                          "with_text": r["with_text"], "new": len(new) if prev else "",
                          "pulled": len(gone) if prev else "",
                          "median_pay": round(statistics.median(pays)) if pays else "",
                          "exec_seats": len(r["a"]["exec"])})
        for k in themes:
            theme_rows.append({"run_date": TODAY, "ticker": tk, "theme": k, "postings": r["a"]["themes"][k],
                               "share": round(share[tk][k], 1)})
        first_seen = {k: v.get("first_seen", TODAY) for k, v in prev.items()}
        snap = {j["id"]: {"title": j["title"], "loc": j["loc"], "dept": j["dept"], "url": j["url"],
                          "themes": j.get("themes", []), "terms": j.get("terms", []), "pay": j.get("pay"),
                          "first_seen": first_seen.get(j["id"], TODAY)} for j in r["jobs"]}
        (OUT / "postings" / f"{tk}.json").write_text(json.dumps(snap, indent=0, sort_keys=True))

    if not args.only:
        append_csv(OUT / "companies_history.csv", hist_rows,
                   ["run_date", "ticker", "ats", "jobs", "with_text", "new", "pulled", "median_pay", "exec_seats"])
        append_csv(OUT / "themes_history.csv", theme_rows, ["run_date", "ticker", "theme", "postings", "share"])
        with open(OUT / "boards.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["ticker", "ats", "slug", "status", "last_ok"])
            w.writeheader()
            for tk in sorted(boards):
                w.writerow(boards[tk])

    # pay change vs last week
    pay_moves = []
    old_rows = [h for h in read_csv(OUT / "companies_history.csv") if h["run_date"] != TODAY]
    last_pay = {}
    for h in old_rows:
        if h.get("median_pay"):
            last_pay[h["ticker"]] = float(h["median_pay"])
    for h in hist_rows:
        if h["median_pay"] and h["ticker"] in last_pay and h["jobs"] >= 10:
            ch = 100 * (h["median_pay"] / last_pay[h["ticker"]] - 1)
            if abs(ch) >= 10:
                pay_moves.append((h["ticker"], last_pay[h["ticker"]], h["median_pay"], ch))

    write_report(cfg, themes, results, mine, failed, spikes, unfiled, newterms, pulled_rows, pay_moves,
                 market, share, watch_cfg, sec_cache)


FINANCE_SEAT = re.compile(r"chief financial|\bCFO\b|chief accounting|controller|treasurer|general counsel|"
                          r"chief legal|internal audit|chief executive|interim", re.I)


def dedupe_seats(jobs):
    """Same seat title posted in several places counts once: [(posting, count)]."""
    by = {}
    for j in jobs:
        key = re.sub(r"\s+", " ", j["title"].lower()).strip()
        if key in by:
            by[key][1] += 1
        else:
            by[key] = [j, 1]
    return [tuple(v) for v in by.values()][:6]


def write_report(cfg, themes, results, mine, failed, spikes, unfiled, newterms, pulled_rows, pay_moves,
                 market, share, watch_cfg, sec_cache):
    L = [f"# Job posting teardown: {TODAY}", "",
         "What companies are hiring people to DO, read from the full text of every open job posting "
         f"({sum(len(r['jobs']) for r in results.values()):,} postings at {len(results)} listed companies). "
         "Themes, spikes, product names the SEC filings don't mention, open top seats, pulled roles.", ""]

    # ---- your names
    L.append("## Your names")
    L.append("")
    for tk in mine:
        r = results.get(tk)
        if not r:
            L.append(f"**{tk}**")
            L.append(f"- {tk}: job board didn't load this week ({failed.get(tk, 'unknown')}). "
                     "For Workday sites blocked from GitHub, run `python jobs_teardown.py --only "
                     f"{tk}` on your Mac.")
            L.append("")
            continue
        a = r["a"]
        L.append(f"**{tk}**")
        delta = f"; {len(r['new'])} new, {len(r['gone'])} pulled since last week" if r["prev"] else "; first snapshot"
        L.append(f"- {tk}: {len(r['jobs'])} open postings on {r['ats']} ({r['with_text']} with full text){delta}.")
        th = [(k, c) for k, c in a["themes"].most_common() if c]
        if th:
            L.append("- Themes: " + "; ".join(f"{themes[k][0]} {c} ({share[tk][k]:.0f}% vs typical {market[k]:.0f}%)"
                                               for k, c in th))
            for k, c in th[:4]:
                t, ex = a["examples"][k]
                L.append(f"  - {themes[k][0]}, e.g. *{t}*: \"{ex}\"")
        else:
            L.append("- Themes: none of the tracked themes appear.")
        ws = [(w, a["watch"][w]) for w in watch_cfg.get(tk, []) if a["watch"][w]]
        if ws:
            L.append("- Watch words: " + ", ".join(f"{w} {c}" for w, c in ws))
            for w, c in ws[:5]:
                t, ex = a["watch_ex"][w]
                L.append(f"  - \"{w}\" in *{t}*: \"{ex}\"")
        quiet = [w for w in watch_cfg.get(tk, []) if not a["watch"][w]]
        if quiet:
            L.append("- Watch words in no posting: " + ", ".join(quiet))
        for j, k in dedupe_seats(a["exec"]):
            L.append(f"- Open top seat: {tk} is hiring a [{j['title']}]({j['url']}) ({j['loc']})" + (f" x{k}" if k > 1 else ""))
        nt = [x for x in newterms if x[0] == tk]
        for _, t, c, (title, ex) in nt[:5]:
            L.append(f"- New name in {tk} job ads: \"{t}\" ({c} postings), e.g. *{title}*: \"{ex}\"")
        uf = [x for x in unfiled if x[1] == tk]
        for c, _, t, (title, ex) in uf[:6]:
            L.append(f"- Not in {tk}'s latest 10-K/10-Q: \"{t}\" ({c} postings), e.g. *{title}*: \"{ex}\"")
        if r["prev"] and r["gone"]:
            gt = Counter(x for g in r["gone"] for x in g.get("themes", []))
            L.append(f"- Pulled this week: {len(r['gone'])} ("
                     + (", ".join(f"{themes[k][0]} {c}" for k, c in gt.most_common(4) if k in themes) or "no tracked theme")
                     + "): " + "; ".join(g["title"] for g in r["gone"][:6]))
        L.append("")

    # ---- spikes
    L.append("## Theme spikes (hiring far above normal for a theme)")
    L.append("")
    if spikes:
        L.append("| Ticker | Theme | Postings | Share | Normal | Compared with | Example posting | What it says |")
        L.append("|---|---|---|---|---|---|---|---|")
        for _, tk, label, cnt, n, sh, normal, basis, title, ex in spikes[:30]:
            L.append(f"| {yf(tk)} | {label} | {cnt} of {n} | {sh:.0f}% | {normal:.0f}% | {basis} | {title} | {ex[:220]} |")
    else:
        L.append("No theme is far above normal at any company this week.")
    L.append("")

    # ---- unfiled names
    L.append("## Names in job ads that the SEC filings don't mention")
    L.append("")
    L.append("Product-like names (version numbers, (R)/TM, CamelCase, \"Project X\") in 2+ postings that are NOT in the "
             "company's latest 10-K/10-Q text. Many are internal tools or ordinary trademarks; the ones that read like "
             "an unannounced product, market or partner are the leads.")
    L.append("")
    other = [x for x in unfiled if x[1] not in mine]
    if other:
        L.append("| Ticker | Name | Postings | Example posting | Where it appears |")
        L.append("|---|---|---|---|---|")
        for c, tk, t, (title, ex) in other[:40]:
            L.append(f"| {yf(tk)} | {t} | {c} | {title} | {ex[:200]} |")
    else:
        L.append("None this week (or the SEC site didn't load).")
    L.append("")

    if newterms:
        L.append("## New names since last week")
        L.append("")
        L.append("| Ticker | Name | Postings | Example posting | Where it appears |")
        L.append("|---|---|---|---|---|")
        for tk, t, c, (title, ex) in sorted(newterms, key=lambda x: -x[2])[:30]:
            L.append(f"| {yf(tk)} | {t} | {c} | {title} | {ex[:200]} |")
        L.append("")

    # ---- exec seats
    L.append("## Open top seats (CFO, controller, GC, quality head, interim roles)")
    L.append("")
    rows = [(tk, j, k) for tk, r in results.items() for j, k in dedupe_seats(r["a"]["exec"]) if tk not in mine]
    rows.sort(key=lambda x: (not FINANCE_SEAT.search(x[1]["title"]), x[0]))
    if rows:
        L.append("| Ticker | Seat | Postings | Location | First seen |")
        L.append("|---|---|---|---|---|")
        for tk, j, k in rows[:40]:
            fs = (results[tk]["prev"].get(j["id"]) or {}).get("first_seen", TODAY)
            L.append(f"| {yf(tk)} | [{j['title']}]({j['url']}) | {k} | {j['loc']} | {fs} |")
    else:
        L.append("No top or finance-chain seats posted.")
    L.append("")

    # ---- pulled
    L.append("## Pulled postings (freezes and cancelled projects)")
    L.append("")
    if pulled_rows:
        L.append("| Ticker | Postings last week | Pulled | New | Pulled roles by theme |")
        L.append("|---|---|---|---|---|")
        for tk, was, gone, new, gt in sorted(pulled_rows, key=lambda x: -x[2] / max(x[1], 1)):
            gts = ", ".join(f"{themes[k][0]} {c}" for k, c in gt.most_common(3) if k in themes) or "-"
            L.append(f"| {yf(tk)} | {was} | {gone} ({100 * gone / max(was, 1):.0f}%) | {new} | {gts} |")
    else:
        L.append("Nothing big pulled (or this is the first run; pulled roles show from next week).")
    L.append("")

    if pay_moves:
        L.append("## Posted pay moves (median of posted salary ranges)")
        L.append("")
        for tk, a, b, ch in sorted(pay_moves, key=lambda x: x[3]):
            L.append(f"- {tk}: median posted pay {ch:+.0f}% (${a:,.0f} -> ${b:,.0f})")
        L.append("")

    # ---- market picture
    L.append("## What the typical company is hiring for")
    L.append("")
    L.append("| Theme | Typical share of postings | Companies with any | Most |")
    L.append("|---|---|---|---|")
    for k, (label, _) in themes.items():
        has = sum(1 for r in results.values() if r["a"]["themes"][k])
        top = max(results, key=lambda t: (share[t][k] if len(results[t]["jobs"]) >= 10 else -1), default="")
        tops = f"{top} {share[top][k]:.0f}%" if top and share[top][k] else "-"
        L.append(f"| {label} | {market[k]:.1f}% | {has} | {tops} |")
    L.append("")

    L.append("## Run status")
    L.append("")
    ok = len(results)
    L.append(f"{ok} companies read, {len(failed)} didn't load. "
             f"SEC filings compared for {sum(1 for v in sec_cache.values() if v)} companies.")
    if SEC_ERRORS:
        L.append("SEC problems: " + "; ".join(f"{k} (x{n})" for k, n in SEC_ERRORS.most_common(3))
                 + ("" if os.environ.get("ALTDATA_CONTACT") else
                    ". The ALTDATA_CONTACT secret (name + email the SEC asks for) is not set in this repo."))
    if failed:
        L.append("")
        L.append("Didn't load (fix the board word in jobs_teardown.yaml, or delete the line): " +
                 "; ".join(f"{k} ({v})" for k, v in sorted(failed.items())))
    L.append("")
    L.append("Sources: public Greenhouse, Lever, Ashby and Workday job-board feeds; SEC EDGAR filings. "
             "Phrase lists and companies: jobs_teardown.yaml. Guide: JOBS_TEARDOWN.md.")
    md = "\n".join(L) + "\n"
    try:
        import why
        md = why.insert(md, why.explain("jobs_teardown", md, why.load_rules()))
    except Exception as e:
        print("why box skipped:", e)
    (OUT / "LATEST.md").write_text(md)
    print(md[:6000])


if __name__ == "__main__":
    main()
