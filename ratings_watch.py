"""
ratings_watch.py: the credit rating change tracker.

WHAT IT DOES, in plain words
    A downgrade (especially to junk, or into the CCC's) forces some bond funds to sell, raises
    the company's borrowing cost, and often comes right before a restructuring. A "watch" or
    "negative outlook" is the warning shot before the downgrade. This tracker collects them.

    Two free sources:
      1. NEWS: Google News headlines for rating actions by Fitch, Moody's, S&P, KBRA and
         Morningstar DBRS. Fitch posts every action as a public press release, so it is the
         most complete; Moody's and S&P actions appear when outlets or companies report them.
         Each headline is read for: agency, action (downgrade / upgrade / watch / outlook),
         company, and the new rating when it's in the headline.
      2. (Later) BOND DATA: if a bond price tracker ever saves data/bonds/rating_changes.csv,
         those exact old -> new Moody's / S&P changes are shown here too.

    Names on your watchlist or on this week's distressed list (distress.py) are flagged.

OUTPUT (data/ratings/)
    LATEST.md      this week's rating moves (also in the Monday digest email)
    reports/       every past report
    actions.csv    every rating headline kept, with first_seen (open in Excel)
    run_log.csv    which searches worked

No Claude credits, no API keys. Settings in credit.yaml ("ratings:").
    python ratings_watch.py             # normal run
    python ratings_watch.py --dry-run   # print, save nothing
"""
import argparse
import datetime as dt
import os
import re
import sys
import time

import pandas as pd
import yaml

from bankruptcy_watch import gnews, cell, load, merge_new, stem, TODAY

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "ratings")
COLS = ["key", "published", "agency", "action", "company", "new_rating", "title", "outlet", "url",
        "query", "first_seen"]

AGENCIES = [("Fitch", r"\bfitch\b"), ("Moody's", r"\bmoody'?s\b"), ("S&P", r"\bs&p\b|standard & poor"),
            ("KBRA", r"\bkbra\b|kroll bond"), ("DBRS", r"\bdbrs\b")]
AGENCIES = [(a, re.compile(p, re.I)) for a, p in AGENCIES]

# (action, pattern). First match wins.
ACTIONS = [
    ("Downgrade to junk", r"(cut|downgrade[sd]?|lower(s|ed)?|slash(es|ed)?)\b.{0,40}\bjunk\b|\bjunk\b.{0,20}downgrade"),
    ("Watch / review for downgrade", r"rating watch negative|creditwatch (with )?negative|review for (possible )?downgrade|watch negative"),
    ("Watch / outlook positive", r"rating watch positive|creditwatch (with )?positive|review for (possible )?upgrade"),
    ("Outlook to negative", r"outlook\b.{0,25}\bnegative|negative outlook|cuts? (its |the )?outlook|outlook (cut|lowered)|warns? of (a )?(possible )?downgrade"),
    ("Downgrade", r"\bdowngrade[sd]?\b|\blower(s|ed)\b|\bcuts?\b.{0,40}rating|rating[s]? (cut|lowered)"),
    ("Upgrade", r"\bupgrade[sd]?\b|\braise[sd]?\b.{0,60}rating"),
    ("Outlook to negative", r"outlook (to|revised to|cut to|changed to) negative|negative outlook"),
    ("Watch / outlook positive", r"outlook (to|revised to) (positive|stable)|positive outlook"),
]
ACTIONS = [(a, re.compile(p, re.I)) for a, p in ACTIONS]
SEVERITY = {"Downgrade to junk": 0, "Downgrade": 1, "Watch / review for downgrade": 2, "Outlook to negative": 3,
            "Upgrade": 4, "Watch / outlook positive": 5}
RATING_RE = re.compile(r"['‘’\"]?\b(AAA|AA[+-]?|A[+-]?|BBB[+-]?|BB[+-]?|B[+-]?|CCC[+-]?|CC|C|RD|SD|D|"
                       r"Aaa|Aa[123]|A[123]|Baa[123]|Ba[123]|B[123]|Caa[123]|Ca)(?![A-Za-z0-9+-])['‘’\"]?")
# "Fitch Downgrades Acme Corp to 'B-'" / "Moody's downgrades Acme's CFR" / "S&P cuts Acme to ..."
SUBJECT_RE = re.compile(
    r"(?:downgrade[sd]?|upgrade[sd]?|cuts?|lower(?:s|ed)?|raise[sd]?|place[sd]?|puts?|affirm(?:s|ed)?|revise[sd]?)\s+(?:the\s+)?"
    r"(.+?)(?:'s\b|’s\b|\s+to\s+|\s+on\s+|\s+at\s+|\s+ratings?\b|\s+IDRs?\b|\s+CFR\b|\s+outlook\b|;|,|$)", re.I)
# "Acme cut to junk by S&P" / "Acme downgraded by Moody's"
SUBJECT_FIRST_RE = re.compile(r"^(.+?)\s+(?:cut|downgraded|upgraded|lowered|placed|put)\b", re.I)
AGENCY_WORDS = re.compile(r"\b(fitch( ratings)?|moody'?s( investors service)?|s&p( global)?( ratings)?|kbra|"
                          r"(morningstar )?dbrs)\b", re.I)


STRUCTURED = re.compile(r"\b(class(es)?|notes|tranches?|cmbs|rmbs|clo|abs|securiti[sz]ation|trusts?|series|"
                        r"certificates|\d{4}-[A-Z0-9]{2,})\b", re.I)
GOVT = re.compile(r"\b(city|county|state of|school|water|sewer|municipal|bonds? for|sovereign|government|"
                  r"province|republic|kingdom|treasury|chicago|new york city|illinois|outlook for 20\d\d)\b", re.I)


def kind(title):
    if STRUCTURED.search(title):
        return "structured"
    if GOVT.search(title):
        return "government"
    return "corporate"


def parse_headline(title):
    if ": " in title:   # "Daywatch: Fitch downgrades Chicago" -> the part after the colon
        tail = title.split(": ")[-1]
        if AGENCY_WORDS.search(tail):
            title = tail
    agency = next((a for a, rx in AGENCIES if rx.search(title)), "")
    main_part = title.split(";")[0]   # "Fitch Downgrades X to 'B-'; Outlook Negative": the main action comes first
    action = next((a for a, rx in ACTIONS if rx.search(main_part)), "") or \
        next((a for a, rx in ACTIONS if rx.search(title)), "")
    company = ""
    m = None
    if AGENCY_WORDS.match(title.strip()):          # "Fitch Downgrades Acme to 'B-'"
        m = SUBJECT_RE.search(title)
        company = m.group(1) if m else ""
    elif (m2 := SUBJECT_FIRST_RE.match(title)):    # "Acme cut to junk by S&P"
        company = m2.group(1)
        m = m2
    company = AGENCY_WORDS.sub("", company)
    company = re.sub(r"\b(credit|debt|ratings?|outlook|bonds?|notes)\b.*$", "", company, flags=re.I)
    company = company.strip(" ,;:'\"-’")
    if len(company) > 70 or len(company) < 2:
        company = ""
    after = title[m.end():] if m else title
    r = RATING_RE.findall(after.split(";")[0])
    return agency, action, company, (r[-1] if r else "")


def names_to_flag(extra):
    """Lowercased name stems for the watchlist companies + this week's distressed list."""
    flags = {}
    p = os.path.join(ROOT, "data", "distress", "ranking_latest.csv")
    if os.path.exists(p):
        d = pd.read_csv(p, dtype=str).fillna("")
        d = d[pd.to_numeric(d["score"], errors="coerce").fillna(0) >= 7]   # real distress only
        for _, r in d.iterrows():
            flags[stem(r["company"])] = f"distress list ({r['ticker'] or r['company']})"
    try:
        with open(os.path.join(ROOT, "watchlist.yaml")) as f:
            wl = yaml.safe_load(f) or {}
        tick = {c.get("ticker", "").upper() for c in wl.get("companies", [])}
        import requests
        j = requests.get("https://www.sec.gov/files/company_tickers.json", timeout=30,
                         headers={"User-Agent": f"altdata-watchers {os.environ.get('ALTDATA_CONTACT', 'student research')}"}).json()
        for r in j.values():
            if r["ticker"].upper() in tick:
                flags[stem(r["title"])] = f"watchlist ({r['ticker']})"
    except Exception:
        pass
    for n in extra or []:
        flags[stem(n)] = "your extra names"
    return {k: v for k, v in flags.items() if k}


def flag_for(company, flags):
    s = stem(company)
    if not s:
        return ""
    for k, why in flags.items():
        if s == k or (len(k) > 4 and (s.startswith(k) or k.startswith(s))):
            return why
    return ""


def bond_rating_changes(start):
    p = os.path.join(ROOT, "data", "bonds", "rating_changes.csv")
    if not os.path.exists(p):
        return pd.DataFrame()
    d = pd.read_csv(p, dtype=str).fillna("")
    return d[d["detected"] >= start]


def report(acts, bonds, flags, health, start):
    lines = [f"# Credit rating changes: {TODAY.isoformat()}", "",
             f"Rating actions from {start} to {TODAY.isoformat()}. Downgrades and negative watches come first. "
             "**FLAG** = on your watchlist or this week's distressed list.", ""]
    wk = acts[acts["published"] >= start].copy()
    wk = wk[wk["action"] != ""]
    wk["kind"] = wk["title"].map(kind)
    other = wk[wk["kind"] != "corporate"]
    wk = wk[wk["kind"] == "corporate"].copy()
    wk["flag"] = wk["company"].map(lambda c: flag_for(c, flags))
    wk["sev"] = wk["action"].map(SEVERITY).fillna(9)
    wk["co_key"] = wk.apply(lambda r: (stem(r["company"]) or r["title"][:40]) + "|" + r["agency"] + "|" + r["action"], axis=1)
    wk = wk.sort_values(["sev", "published"], ascending=[True, False]).drop_duplicates("co_key")

    if not bonds.empty:
        lines += ["## From bond data (exact Moody's / S&P changes)", "",
                  "Issuers whose bonds' rating changed since last week, per FINRA's bond data.", "",
                  "| Issuer | Agency | Old | New | Direction | Bond price (latest) |", "|---|---|---|---|---|---|"]
        for _, r in bonds.head(40).iterrows():
            fl = flag_for(r["issuer"], flags)
            lines.append(f"| {cell(r['issuer'], 50)}{' **FLAG**' if fl else ''} | {r['agency']} | {r['old']} | "
                         f"{r['new']} | {r['direction']} | {r.get('price', '')} |")
        lines.append("")

    if wk.empty:
        lines += ["No rating headlines matched this week.", ""]
    else:
        flagged = wk[wk["flag"] != ""]
        if not flagged.empty:
            lines += ["## Your names", "", "| Company | Why flagged | Agency | Action | New rating | Date |",
                      "|---|---|---|---|---|---|"]
            for _, r in flagged.iterrows():
                lines.append(f"| [{cell(r['company'], 50)}]({r['url']}) | {r['flag']} | {r['agency']} | "
                             f"{r['action']} | {r['new_rating']} | {r['published']} |")
            lines.append("")
        for title, acts_in in [("Downgrades and negative watches", ["Downgrade to junk", "Downgrade",
                                                                    "Watch / review for downgrade", "Outlook to negative"]),
                               ("Upgrades and positive moves", ["Upgrade", "Watch / outlook positive"])]:
            g = wk[wk["action"].isin(acts_in)]
            if g.empty:
                continue
            lines += [f"## {title} ({len(g)})", "", "| Date | Agency | Action | Company | New rating | Headline |",
                      "|---|---|---|---|---|---|"]
            for _, r in g.head(40).iterrows():
                lines.append(f"| {r['published']} | {r['agency']} | {r['action']} | {cell(r['company'], 45)} | "
                             f"{r['new_rating']} | [{cell(r['title'], 100)}]({r['url']}) |")
            if len(g) > 40:
                lines.append(f"| | | | ...{len(g) - 40} more in actions.csv | | |")
            lines.append("")
    if not other.empty:
        n_s, n_g = (other["kind"] == "structured").sum(), (other["kind"] == "government").sum()
        lines += [f"Left out: {n_s} structured-finance actions (CMBS / CLO / ABS classes) and {n_g} government / "
                  "municipal actions. They're in actions.csv.", ""]
    lines += ["## How to read this", "",
              "- **Junk** = below BBB- (S&P/Fitch) or Baa3 (Moody's). Falling to junk forces many investment-grade "
              "funds to sell: the 'fallen angel' trade.",
              "- **CCC / Caa and below** = the agencies think default is a real possibility. These are restructuring "
              "candidates.",
              "- A **watch / review** usually resolves within 90 days, most often in the direction it points.",
              "- Headlines are read automatically: open the link before you use a rating in a pitch.", "",
              "## How the scan went", "", "| Source | Result |", "|---|---|"]
    for s, r in health:
        lines.append(f"| {s} | {r} |")
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    with open(os.path.join(ROOT, "credit.yaml")) as f:
        cfg = yaml.safe_load(f)["ratings"]
    days = int(cfg.get("report_days", 7))
    os.makedirs(os.path.join(OUT, "reports"), exist_ok=True)
    rows, ok, health = [], 0, []
    for q in cfg.get("news_queries", []):
        items, err = gnews(q, days=days)
        if items is None:
            health.append((f"Google News {q}", f"FAILED ({err})"))
            continue
        ok += 1
        for it in items:
            ag, act, co, rt = parse_headline(it["title"])
            if not ag or not act:
                continue   # no agency or no rating action named (e.g. "S&P 500 hits record")
            it.update(key=it["url"] or it["title"], agency=ag, action=act, company=co, new_rating=rt, query=q)
            rows.append(it)
        time.sleep(1)
    health.append(("Google News", f"{ok}/{len(cfg.get('news_queries', []))} searches ok, {len(rows)} rating headlines"))
    path = os.path.join(OUT, "actions.csv")
    acts, n_new = merge_new(load(path, COLS), rows, COLS)
    # re-read every saved headline with the current rules, so parsing fixes apply to old rows too
    parsed = acts["title"].map(parse_headline)
    for i, col in enumerate(["agency", "action", "company", "new_rating"]):
        acts[col] = parsed.map(lambda t: t[i])
    start = (TODAY - dt.timedelta(days=days)).isoformat()
    bonds = bond_rating_changes(start)
    if not bonds.empty:
        health.append(("Bond data rating changes", f"{len(bonds)} issuer rating changes"))
    md = report(acts, bonds, names_to_flag(cfg.get("extra_names")), health, start)
    print(md)
    if args.dry_run:
        return
    acts.to_csv(path, index=False)
    for p in (os.path.join(OUT, "LATEST.md"), os.path.join(OUT, "reports", f"{TODAY.isoformat()}.md")):
        with open(p, "w") as f:
            f.write(md)
    log_p = os.path.join(OUT, "run_log.csv")
    pd.concat([load(log_p, ["run_date", "source", "result"]),
               pd.DataFrame([{"run_date": TODAY.isoformat(), "source": s, "result": r} for s, r in health])]
              ).to_csv(log_p, index=False)
    print(f"{n_new} new rating headlines saved.")
    if ok == 0:
        sys.exit("Every news search failed.")


if __name__ == "__main__":
    main()
