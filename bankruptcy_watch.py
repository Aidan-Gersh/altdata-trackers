"""
bankruptcy_watch.py: the Chapter 11 docket watcher.

WHAT IT DOES, in plain words
    Every day it reads the free public docket feeds (RSS) of the bankruptcy courts where big
    companies file (Delaware, Houston, New Jersey, Manhattan, Richmond...). Each feed lists the
    newest entries on the courts' dockets. The watcher keeps the ones that matter for a
    restructuring case:
        - NEW CASES: a company filing a Chapter 11 (or Chapter 15 / involuntary) petition
        - FIRST-DAY FILINGS: the motions a company files on day one (DIP loan, cash collateral,
          paying critical vendors and wages, the first-day declaration that tells the story)
        - DIP LOANS: motions and court orders approving debtor-in-possession financing
        - LATER MILESTONES: restructuring support agreements, 363 asset sales, plan /
          disclosure statement filings and plan confirmation
    It groups affiliates that file together (big companies file 10-100+ related cases on the
    same day), so one company shows up once with its debtor count.

    It adds two more free sources:
        - Google News headlines ("X files for Chapter 11"), which catch big private companies
          and courts not in the list.
        - Public companies' bankruptcy 8-Ks already found by deals.py (court, case website,
          DIP size), so nothing is fetched twice.

    Court feeds only show the last day or so of entries, so GitHub runs this DAILY and the
    watcher remembers everything in data/bankruptcy/docket.csv. The report covers 7 days.

OUTPUT (data/bankruptcy/)
    LATEST.md       this week's cases and milestones (also in the Monday digest email)
    reports/        every past report
    docket.csv      every docket entry kept, with first_seen (open in Excel)
    news.csv        every bankruptcy headline kept
    run_log.csv     which feeds worked each run

No Claude credits, no API keys. Settings in credit.yaml.
    python bankruptcy_watch.py                 # normal run
    python bankruptcy_watch.py --dry-run       # print the report, save nothing
"""
import argparse
import datetime as dt
import os
import re
import sys
import time
from email.utils import parsedate_to_datetime

import pandas as pd
import requests
import yaml
from bs4 import BeautifulSoup

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "bankruptcy")
TODAY = dt.datetime.now(dt.timezone.utc).date()
UA = "altdata-watchers/1.0 (student research; daily bankruptcy docket watch)"
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": UA, "Accept": "application/rss+xml, application/xml, text/xml, */*"})

DOCKET_COLS = ["key", "court", "case_number", "case_name", "entry_date", "category", "label",
               "text", "link", "first_seen"]
NEWS_COLS = ["key", "published", "title", "outlet", "url", "query", "first_seen"]

# (category, label, pattern on the docket text). First match wins, so most specific first.
RULES = [
    ("new_case", "Chapter 11 petition", r"voluntary petition[^\]]*chapter 11|chapter 11 voluntary petition"),
    ("new_case", "Chapter 15 petition (foreign company)", r"chapter 15 petition|petition for recognition"),
    ("new_case", "Involuntary petition (creditors forced it)", r"involuntary petition"),
    ("dip", "DIP loan approved (final order)", r"final order[^.]{0,200}(debtors?[\s\-]*in[\s\-]*possession|post-?petition) financing"),
    ("dip", "DIP loan approved (interim order)", r"interim order[^.]{0,200}(debtors?[\s\-]*in[\s\-]*possession|post-?petition) financing"),
    ("dip", "DIP loan motion", r"(debtors?[\s\-]*in[\s\-]*possession|post-?petition) financing|\bdip (financing|facility|loan|motion)"),
    ("first_day", "First-day declaration (the company's story)", r"declaration[^.]{0,120}(first[\- ]day|in support of (the )?(chapter 11 petitions|first day))"),
    ("first_day", "Cash collateral", r"cash collateral"),
    ("first_day", "Critical vendors", r"critical vendor"),
    ("first_day", "Wages / employees", r"(pre-?petition )?(wages|employee (wages|compensation))"),
    ("first_day", "Cash management", r"cash management"),
    ("first_day", "Joint administration (affiliates combined)", r"joint(ly)? administ"),
    ("milestone", "Restructuring support agreement", r"restructuring support agreement|plan support agreement|\brsa\b"),
    ("milestone", "363 asset sale / bidding procedures", r"bidding procedures|stalking horse|section 363|sale of (substantially )?all"),
    ("milestone", "Plan confirmed", r"order[^.]{0,80}confirming[^.]{0,80}plan|findings of fact[^.]{0,120}confirm"),
    ("milestone", "Plan / disclosure statement filed", r"(chapter 11 )?plan of (reorganization|liquidation)|disclosure statement"),
    ("milestone", "Creditors' committee appointed", r"appointment of (the )?(official )?committee of unsecured creditors"),
    ("milestone", "Converted / dismissed", r"convert(ing|ed)? (the )?case|order dismissing (the )?case"),
]
RULES = [(c, l, re.compile(p, re.I)) for c, l, p in RULES]
CAT_ORDER = {"new_case": 0, "dip": 1, "first_day": 2, "milestone": 3}
SUBV = re.compile(r"subchapter v|small business", re.I)
INDIVIDUAL = re.compile(r"\bindividual\b", re.I)
CORPORATE = re.compile(r"\b(inc|llc|l\.?l\.?c|corp|corporation|l\.?p|lp|llp|ltd|limited|holdings?|group|company|co|"
                       r"partners|partnership|trust|associates|enterprises?|industries|international|bank|fund|"
                       r"capital|properties|realty|systems|technologies|services|network|brands|stores|"
                       r"airlines?|energy|resources|pharmaceuticals|health|healthcare|hospital|media|s\.?a|plc|"
                       r"n\.?v|gmbh|ag|b\.?v|s\.?a\.?r\.?l|pte)\b\.?", re.I)


def clean(s, n=None):
    s = BeautifulSoup(s or "", "lxml").get_text(" ") if "<" in (s or "") or "&" in (s or "") else (s or "")
    s = re.sub(r"\s+", " ", s).strip()
    return s[:n] if n else s


def cell(s, n=110):
    return clean(str(s or ""), n).replace("|", "/")


MOTION_FIRST = re.compile(r"^\W*(\[[^\]]*\]\s*)?(\(\S+\)\s*)?[^.]{0,60}\bmotion\b", re.I)


def classify(text):
    for cat, label, rx in RULES:
        if rx.search(text):
            # "Motion for interim and final orders approving DIP financing" is a request, not an approval
            if "approved" in label and MOTION_FIRST.search(text) and not re.search(r"\[\s*order", text, re.I):
                label = "DIP loan motion"
            return cat, label
    return None, None


def parse_pacer_rss(content, court):
    """One CM/ECF court RSS feed -> list of entries. Title = '25-12345 Company Name'."""
    soup = BeautifulSoup(content, "xml")
    rows = []
    for it in soup.find_all("item"):
        title = clean(it.title.text if it.title else "")
        desc = clean(it.description.text if it.description else "")
        m = re.match(r"\s*(\d{1,2}:)?(\d{2}-\d{3,6})(-\w*)?\s*(.*)", title)
        case_no, name = (m.group(2), m.group(4).strip()) if m else ("", title)
        when = ""
        if it.pubDate:
            try:
                when = parsedate_to_datetime(it.pubDate.text).date().isoformat()
            except Exception:
                when = ""
        cat, label = classify(desc)
        if not cat:
            continue
        if not CORPORATE.search(name):
            continue   # a person's case (consumer bankruptcy), not a company
        if cat == "new_case" and INDIVIDUAL.search(desc) and "non-individual" not in desc.lower():
            continue   # people, not companies
        if cat == "new_case" and SUBV.search(desc):
            label += " (small business, Subchapter V)"
        link = clean(it.link.text if it.link else "")
        rows.append({"key": f"{court}|{case_no}|{label}|{desc[:80]}", "court": court, "case_number": case_no,
                     "case_name": name, "entry_date": when or TODAY.isoformat(), "category": cat,
                     "label": label, "text": desc[:400], "link": link})
    return rows


def fetch(url, params=None, tries=2):
    last = ""
    for a in range(tries):
        try:
            r = SESSION.get(url, params=params, timeout=40)
            if r.status_code in (429, 500, 502, 503, 504) and a < tries - 1:
                time.sleep(5)
                continue
            if r.status_code >= 400:
                return None, f"HTTP {r.status_code}"
            return r, ""
        except requests.RequestException as e:
            last = type(e).__name__
            time.sleep(3)
    return None, last


def gnews(q, days=7):
    r, err = fetch("https://news.google.com/rss/search",
                   params={"q": f"{q} when:{days}d", "hl": "en-US", "gl": "US", "ceid": "US:en"})
    if r is None:
        return None, err
    soup = BeautifulSoup(r.content, "xml")
    out = []
    for i in soup.find_all("item"):
        pub = ""
        if i.pubDate:
            try:
                pub = parsedate_to_datetime(i.pubDate.text).date().isoformat()
            except Exception:
                pass
        src = i.find("source")
        title = clean(i.title.text if i.title else "")
        outlet = clean(src.text) if src else ""
        if outlet and title.endswith(" - " + outlet):
            title = title[: -len(outlet) - 3]
        out.append({"published": pub, "title": title, "outlet": outlet,
                    "url": clean(i.link.text if i.link else "")})
    return out, ""


# Words that mark a headline as an actual corporate filing (not commentary / people / "may file").
FILED_RE = re.compile(r"\b(files?|filed|filing|enters?|seeks?|commences?|launch(es)?|voluntary)\b.{0,40}"
                      r"(chapter 11|bankruptcy|chapter 15)|(chapter 11|bankruptcy).{0,20}(filing|protection)", re.I)
SPECULATIVE = re.compile(r"\b(may|could|might|considering|weighs?|prepar(es|ing)|nears?|plans? to|"
                         r"warns?|avoid|emerges?|exits?)\b", re.I)


def company_from_headline(title):
    m = re.match(r"\s*([A-Z0-9][\w&.,'’\- ]{1,60}?)\s+(?:Inc\.?\s+|Corp\.?\s+|LLC\s+)?"
                 r"(?:files?|filed|enters?|seeks?|commences?|launches|voluntarily)\b", title)
    return m.group(1).strip(" ,") if m else ""


def load(path, cols):
    if os.path.exists(path):
        df = pd.read_csv(path, dtype=str).fillna("")
        for c in cols:
            if c not in df.columns:
                df[c] = ""
        return df[cols]
    return pd.DataFrame(columns=cols)


def merge_new(old, rows, cols):
    if not rows:
        return old, 0
    new = pd.DataFrame(rows)
    new["first_seen"] = TODAY.isoformat()
    new = new[~new["key"].isin(set(old["key"]))].drop_duplicates("key")
    return pd.concat([old, new[cols]], ignore_index=True), len(new)


NAME_STEM = re.compile(r"[,.]|\b(inc|corp|corporation|llc|l\.l\.c|lp|l\.p|ltd|limited|holdings?|group|co|company|"
                       r"et al|the|international|intermediate|parent|topco|holdco|opco|usa|us|of|and)\b", re.I)


def stem(name):
    words = NAME_STEM.sub(" ", name.lower()).split()
    return " ".join(words[:2]) if words else name.lower()


def deals_bankruptcies(start):
    """Public companies' bankruptcy 8-Ks that deals.py already found (no new downloads)."""
    p = os.path.join(ROOT, "data", "deals", "deals.csv")
    if not os.path.exists(p):
        return pd.DataFrame()
    d = pd.read_csv(p, dtype=str).fillna("")
    d = d[d["deal_types"].str.contains("ch11|dip|plan|bankrupt", case=False) & (d["filed"] >= start)]
    return d


def public_companies():
    """name stem -> ticker for every SEC-listed company (one free download)."""
    try:
        r = SESSION.get("https://www.sec.gov/files/company_tickers_exchange.json", timeout=40,
                        headers={"User-Agent": f"altdata-watchers {os.environ.get('ALTDATA_CONTACT', 'student research')}",
                                 "Accept": "application/json"})
        out = {}
        for cik, name, ticker, exch in r.json()["data"]:
            if exch:
                out.setdefault(stem(name), ticker)
        return out
    except Exception as e:
        print("public company list skipped:", e)
        return {}


def tag(name, public, big_stems):
    st = stem(name)
    if st in public:
        return 0, f"**PUBLIC ({public[st]})** "
    if st in big_stems:
        return 1, "**BIG** "
    return 2, ""


def report(dock, news, deals, courts, health, start, cfg, public=None):
    public = public or {}
    lines = [f"# Bankruptcy docket watch: {TODAY.isoformat()}", "",
             f"New Chapter 11 cases, first-day filings, DIP loans and plan milestones from {start} to "
             f"{TODAY.isoformat()}, read from the free public docket feeds of {len(courts)} bankruptcy courts, "
             "plus bankruptcy headlines and public companies' bankruptcy 8-Ks. Court feeds only show the last "
             "day or so, so this runs daily and builds its own history (docket.csv). People's personal cases are "
             "left out. **PUBLIC** = listed company; **BIG** = several affiliates filed together or jointly administered.", ""]
    wk = dock[dock["entry_date"] >= start].copy()
    big_min = int(cfg.get("big_case_min_debtors", 3))

    # --- New cases, grouped by affiliate family ---
    new = wk[wk["category"] == "new_case"].copy()
    lines += ["## New cases", ""]
    if new.empty:
        lines += ["No new corporate Chapter 11 / 15 petitions in the court feeds this week.", ""]
    else:
        new["stem"] = new["case_name"].map(stem)
        fams = []
        for (court, st, day), g in new.groupby(["court", "stem", "entry_date"]):
            g = g.sort_values("case_number")
            lead = g.iloc[0]
            fams.append({"court": court, "name": lead["case_name"], "case": lead["case_number"],
                         "date": day, "debtors": len(g), "label": lead["label"], "link": lead["link"]})
        fams = sorted(fams, key=lambda f: (-f["debtors"], f["date"]), reverse=False)
        big = [f for f in fams if f["debtors"] >= big_min]
        small = [f for f in fams if f["debtors"] < big_min]
        if big:
            lines += [f"**Big cases** ({big_min}+ related companies filed together: usually a real capital "
                      "structure worth studying)", "",
                      "| Company (lead debtor) | Court | Case # | Filed | Debtors | Type |", "|---|---|---|---|---|---|"]
            for f in big:
                nm = tag(f["name"], public, set())[1] + (f"[{cell(f['name'], 70)}]({f['link']})" if f["link"] else cell(f["name"], 70))
                lines.append(f"| {nm} | {courts.get(f['court'], f['court'])} | {f['case']} | {f['date']} | "
                             f"{f['debtors']} | {cell(f['label'], 60)} |")
            lines.append("")
        if small:
            show = [f for f in small if "Subchapter V" not in f["label"]][:25]
            subv = len([f for f in small if "Subchapter V" in f["label"]])
            lines += ["**Other new corporate cases**" + (f" (plus {subv} small-business Subchapter V cases in docket.csv)" if subv else ""), "",
                      "| Company | Court | Case # | Filed | Type |", "|---|---|---|---|---|"]
            show = sorted(show, key=lambda f: tag(f["name"], public, set())[0])
            for f in show:
                lines.append(f"| {tag(f['name'], public, set())[1]}{cell(f['name'], 70)} | {courts.get(f['court'], f['court'])} | {f['case']} | "
                             f"{f['date']} | {cell(f['label'], 60)} |")
            lines.append("")

    big_stems = set()
    if not new.empty:
        cnt = new.groupby(["court", "stem", "entry_date"]).size()
        big_stems = {k[1] for k, v in cnt.items() if v >= big_min}
    jointly = wk[wk["label"].str.contains("Joint administration")]["case_name"].map(stem)
    big_stems |= set(jointly)

    # --- DIP loans + first day + milestones, one row per case ---
    for cat, title, blurb in [
        ("dip", "DIP loans", "Debtor-in-possession loans: new money lent to the bankrupt company, paid back first. "
                             "Who lends the DIP (often the existing lenders) usually controls the case."),
        ("first_day", "First-day filings", "The day-one motions. Read the first-day declaration first: it is the "
                                           "company's own story of what went wrong and its capital structure."),
        ("milestone", "Case milestones", "RSAs, asset sales, plans, committees: where each case is heading."),
    ]:
        g = wk[wk["category"] == cat]
        if g.empty:
            continue
        lines += [f"## {title}", "", blurb, "", "| Case | Court | What | Date |", "|---|---|---|---|"]
        agg = (g.sort_values("entry_date").groupby(["court", "case_number", "case_name"])
                .agg(labels=("label", lambda s: "; ".join(dict.fromkeys(s))), date=("entry_date", "max"),
                     link=("link", "first")).reset_index())
        agg["rank"] = agg["case_name"].map(lambda n: tag(n, public, big_stems)[0])
        agg = agg.sort_values(["rank", "date"], ascending=[True, False])
        for _, r in agg.head(30).iterrows():
            t = tag(r["case_name"], public, big_stems)[1]
            nm = t + (f"[{cell(r['case_name'], 60)}]({r['link']})" if r["link"] else cell(r["case_name"], 60))
            lines.append(f"| {nm} ({r['case_number']}) | {courts.get(r['court'], r['court'])} | "
                         f"{cell(r['labels'], 120)} | {r['date']} |")
        if len(agg) > 30:
            lines.append(f"| ...and {len(agg) - 30} more in docket.csv | | | |")
        lines.append("")

    # --- Public companies (from deals.py) ---
    if not deals.empty:
        lines += ["## Public companies (from their SEC filings, via the deal tracker)", "",
                  "| Company | Ticker | Filed | Court | Case website | DIP |", "|---|---|---|---|---|---|"]
        for _, r in deals.sort_values("filed", ascending=False).head(15).iterrows():
            site = r.get("case_site", "")
            site = f"[case site](https://{site.split('://')[-1]})" if site else ""
            dip = r.get("dip_usd", "")
            try:
                dip = f"${float(dip)/1e6:,.0f}M" if dip else ""
            except ValueError:
                pass
            lines.append(f"| {cell(r['company'], 50)} | {r.get('ticker', '')} | {r['filed']} | "
                         f"{cell(r.get('court', ''), 40)} | {site} | {dip} |")
        lines.append("")

    # --- News ---
    nw = news[news["published"] >= start]
    if not nw.empty:
        nw = nw.copy()
        nw["co"] = nw["title"].map(company_from_headline)
        nw = nw[nw["title"].map(lambda t: bool(FILED_RE.search(t)) and not SPECULATIVE.search(t))]
        nw = nw.sort_values("published", ascending=False).drop_duplicates(subset=["co"], keep="first") \
            if nw["co"].str.len().gt(0).any() else nw
        lines += ["## In the news (bankruptcy filings)", "",
                  "Headlines that say a company filed. Catches private companies and other courts.", "",
                  "| Date | Headline | Outlet |", "|---|---|---|"]
        for _, r in nw.head(20).iterrows():
            lines.append(f"| {r['published']} | [{cell(r['title'], 120)}]({r['url']}) | {cell(r['outlet'], 30)} |")
        lines.append("")

    lines += ["## How the scan went", "", "| Source | Result |", "|---|---|"]
    for src, res in health:
        lines.append(f"| {src} | {res} |")
    lines += ["", "How to use it: pick a big case, open its first-day declaration (linked in the docket), "
              "then ask Claude to run the restructuring-analysis or restructuring-case-sim skill on it. "
              "Rating moves are in data/ratings/LATEST.md."]
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    with open(os.path.join(ROOT, "credit.yaml")) as f:
        cfg = yaml.safe_load(f)["bankruptcy"]
    courts = cfg["courts"]
    os.makedirs(os.path.join(OUT, "reports"), exist_ok=True)
    health, rows = [], []
    for code, name in courts.items():
        r, err = fetch(f"https://ecf.{code}.uscourts.gov/cgi-bin/rss_outside.pl")
        if r is None:
            health.append((f"Court feed: {name}", f"FAILED ({err})"))
            continue
        got = parse_pacer_rss(r.content, code)
        n_items = r.text.count("<item")
        health.append((f"Court feed: {name}", f"ok: {n_items} entries, {len(got)} kept"))
        rows += got
        time.sleep(1)
    dock_p, news_p = os.path.join(OUT, "docket.csv"), os.path.join(OUT, "news.csv")
    dock, n_new = merge_new(load(dock_p, DOCKET_COLS), rows, DOCKET_COLS)

    nrows, ok_q = [], 0
    for q in cfg.get("news_queries", []):
        items, err = gnews(q, days=int(cfg.get("report_days", 7)))
        if items is None:
            health.append((f"Google News {q}", f"FAILED ({err})"))
            continue
        ok_q += 1
        for it in items:
            it.update(key=it["url"] or it["title"], query=q)
        nrows += items
        time.sleep(1)
    health.append(("Google News", f"{ok_q}/{len(cfg.get('news_queries', []))} searches ok, {len(nrows)} headlines"))
    news, _ = merge_new(load(news_p, NEWS_COLS), nrows, NEWS_COLS)

    start = (TODAY - dt.timedelta(days=int(cfg.get("report_days", 7)))).isoformat()
    deals = deals_bankruptcies(start)
    md = report(dock, news, deals, courts, health, start, cfg, public_companies())
    if args.dry_run:
        print(md)
        return
    dock.to_csv(dock_p, index=False)
    news.to_csv(news_p, index=False)
    with open(os.path.join(OUT, "LATEST.md"), "w") as f:
        f.write(md)
    with open(os.path.join(OUT, "reports", f"{TODAY.isoformat()}.md"), "w") as f:
        f.write(md)
    log_p = os.path.join(OUT, "run_log.csv")
    pd.concat([load(log_p, ["run_date", "source", "result"]),
               pd.DataFrame([{"run_date": TODAY.isoformat(), "source": s, "result": r} for s, r in health])]
              ).to_csv(log_p, index=False)
    print(md)
    print(f"{n_new} new docket entries saved.")
    feeds_ok = sum(1 for s, r in health if s.startswith("Court feed") and r.startswith("ok"))
    if feeds_ok == 0 and ok_q == 0:
        sys.exit("Every source failed this run.")


if __name__ == "__main__":
    main()
