"""
gov_awards_watch.py: weekly radar of US government contract awards, matched to listed tickers.

What it does, in plain English:
  1. PENTAGON DAILY AWARDS. Every business day at 5 PM ET the Department of War (the
     Department of Defense's new name; defense.gov now redirects to war.gov) posts every
     contract worth $7.5M or more: who won, how much, what for, whether it was competed, how much
     money is actually being paid out now ("obligated"), and for which foreign buyers. The script
     reads the last week of those pages and turns each paragraph into one row.
  2. CIVILIAN AWARDS. USAspending.gov (free, no key) lists every federal contract. DoD contracts
     show up there only after a 90-day delay, but civilian agencies (DHS, VA, NASA, HHS, GSA, ...)
     show up within days. The script pulls the biggest NEW civilian awards of the last two weeks.
  3. WHO IS WINNING MORE. For the top 1,000 federal contractors it compares the last 12 months of
     obligations with the 12 months before (both windows end 90 days ago, so DoD's delay hits
     both the same way).
  4. Matches every winner to a listed company (SEC's ticker list + the aliases in gov_awards.yaml,
     e.g. Electric Boat -> GD), then asks the questions that make an award worth knowing:
       - how big is it versus the company's annual revenue (Yahoo Finance)?
       - is the headline a real order or just a ceiling ("maximum $X" on an IDIQ) with little
         money obligated now?
       - was it sole-source or did only one bidder show up (pricing power), or undefinitized
         (work starts before the price is agreed)?
       - did the company file an 8-K about it, and has the stock moved since?
  5. Writes data/gov_awards/LATEST.md (with the "Why it matters" box from why.yaml) and CSV
     history: dod_awards.csv, civilian_awards.csv, momentum.csv.

Free, no keys, runs on GitHub's computers every Monday. Guide: GOV_AWARDS.md.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html as htmllib
import os
import re
import sys
import time

import pandas as pd
import requests
import yaml

from altdata import common

OUT = "data/gov_awards"
TODAY = dt.date.today()
API = "https://api.usaspending.gov/api/v2/"
HOSTS = ["https://www.war.gov", "https://www.defense.gov"]
BROWSER = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                         "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
           "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
           "Accept-Language": "en-US,en;q=0.9"}
MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep",
                                      "oct", "nov", "dec"], 1)}
WORDNUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
           "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}


def load(path="gov_awards.yaml"):
    with open(path) as f:
        cfg = yaml.safe_load(f) or {}
    cfg.setdefault("aliases", {})
    cfg.setdefault("not_public", [])
    cfg["focus"] = list(dict.fromkeys(str(t).upper() for t in cfg.get("focus") or []))
    return cfg


def watchlist_tickers():
    try:
        with open("watchlist.yaml") as f:
            w = yaml.safe_load(f) or {}
        return [str(c["ticker"]).upper() for c in w.get("companies", []) if c.get("ticker")]
    except Exception:
        return []


def money(x) -> str:
    try:
        x = float(x)
    except (TypeError, ValueError):
        return ""
    if x != x:
        return ""
    a = abs(x)
    s = f"${a / 1e9:.1f}bn" if a >= 1e9 else f"${a / 1e6:.0f}m" if a >= 1e6 else f"${a / 1e3:.0f}k" if a >= 1e3 else "$0"
    return ("-" if x < 0 else "") + s


def pct(x, plus=False) -> str:
    if x is None or x != x:
        return ""
    return f"{x:+.0f}%" if plus else (f"{x:.1f}%" if abs(x) < 10 else f"{x:.0f}%")


# ---------------------------------------------------------------- 1. Pentagon daily announcements

def get_html(url, tries=3):
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, headers=BROWSER, timeout=45)
            if r.status_code == 200:
                return r.text
            last = f"HTTP {r.status_code}"
        except Exception as e:
            last = str(e)[:120]
        time.sleep(3 * (i + 1))
    raise RuntimeError(last)


def date_from_slug(url):
    m = re.search(r"contracts-for-([a-z]+)\.?-(\d{1,2})-(\d{4})", url.lower())
    if not m or m.group(1)[:3] not in MONTHS:
        return None
    return dt.date(int(m.group(3)), MONTHS[m.group(1)[:3]], int(m.group(2)))


def list_articles(days, log):
    """Links to the daily 'Contracts for <date>' pages from the last `days` days."""
    for host in HOSTS:
        found = {}
        for page in (1, 2):
            url = f"{host}/News/Contracts/" + ("" if page == 1 else f"?Page={page}")
            try:
                t = get_html(url)
            except Exception as e:
                log.append({"step": f"Pentagon list ({host})", "ok": False, "note": str(e)})
                break
            for path in re.findall(r'(?:https?://www\.(?:war|defense)\.gov)?(/News/Contracts/Contract/Article/\d+/[a-z0-9\-]+/?)', t):
                d = date_from_slug(path)
                if d:
                    found[host + path] = d
            if found and min(found.values()) <= TODAY - dt.timedelta(days=days):
                break
        if found:
            keep = {u: d for u, d in found.items() if d > TODAY - dt.timedelta(days=days)}
            log.append({"step": "Pentagon list", "ok": True, "note": f"{len(keep)} daily pages in the last {days} days ({host})"})
            return sorted(keep.items(), key=lambda x: x[1])
    return []


def article_chunks(html):
    """Yield (agency, paragraph text) from one daily announcement page."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "html.parser")
    body = soup.select_one("div.body") or soup.select_one("div.ntext") or soup
    agency = ""
    for p in body.find_all(["p", "div"], recursive=True):
        if p.name == "div" and p.find("p"):
            continue
        txt = p.get_text(" ", strip=True)
        strong = p.find(["strong", "b"])
        if strong and len(txt) < 80 and txt.upper() == txt and "$" not in txt:
            agency = txt.strip("* ").title()
            continue
        # One <p> can hold several awards separated by <br>&nbsp;<br>
        raw = str(p)
        raw = re.sub(r"(?i)<br\s*/?>\s*(?:&nbsp;|\xa0|\s)*<br\s*/?>", "\n\n", raw)
        raw = re.sub(r"(?i)<br\s*/?>", " ", raw)
        raw = re.sub(r"<[^>]+>", " ", raw)
        raw = htmllib.unescape(raw).replace("\xa0", " ")
        for chunk in re.split(r"\n\s*\n", raw):
            chunk = " ".join(chunk.split())
            if chunk.upper().startswith(("CORRECTION", "*SMALL BUSINESS", "UPDATE")):
                continue
            if "$" in chunk and len(chunk) > 80 and re.search(r"award|modif|exercis|order|definitiz", chunk, re.I):
                yield agency, chunk


VERB = re.compile(r"\s(?:has|have|was|were|is|are)\s+(?:been\s+)?(?:being\s+)?(?:awarded|issued|modified|exercised|"
                  r"selected|granted|definitized)|\s(?:received|receives|awarded|is awarded)\s|"
                  r"\s(?:will|are|is)\s+(?:compete|competing|share|sharing)\b|\sshare\s", re.I)
AMT = r"\$\s?([\d,]+(?:\.\d+)?)\s*(million|billion)?"


def to_num(s, unit=None):
    try:
        v = float(str(s).replace(",", ""))
    except ValueError:
        return float("nan")
    return v * (1e9 if unit and unit.lower().startswith("b") else 1e6 if unit else 1)


def contractor_from_head(head):
    small = "*" in head
    parts = [p.strip(" *") for p in head.replace("*", "").split(",")]
    parts = [p for p in parts if p]
    if len(parts) >= 3:
        name = ", ".join(parts[:-2])
    else:
        name = parts[0] if parts else ""
    return name.strip(), small


def parse_award(text):
    """One announcement paragraph -> dict of the useful facts."""
    d = {"text": text}
    m = VERB.search(text)
    head = text[:m.start()] if m else text.split(" $")[0]
    pieces = [p for p in re.split(r";\s*(?:and\s+)?", head) if p.strip()]
    multi = len(pieces) > 1 or bool(re.match(r"(?i)the following", text)) or \
        bool(re.search(r"(?i)\b(?:companies|firms|contractors|vendors|awardees)\b", head))
    if multi:
        names = []
        for p in pieces:
            p = re.sub(r"\([^)]*\)", "", p).strip(" ,.")
            p = re.sub(r"(?i)^(?:the following|and)\b[^:]*:?\s*", "", p)
            n, _ = contractor_from_head(p + ",")
            if n:
                names.append(n)
        d["contractors"] = names[:60]
        d["contractor"] = f"{len(names) or 'several'} companies" + (f" incl. {names[0]}" if names else "")
        d["small_business"] = False
    else:
        d["contractor"], d["small_business"] = contractor_from_head(head)
        d["contractors"] = [d["contractor"]]
    tail = text[m.start():] if m else text
    am = re.search(AMT, tail)
    d["value"] = to_num(am.group(1), am.group(2)) if am else float("nan")
    low = text.lower()
    d["ceiling"] = bool(re.search(r"maximum|ceiling|not-to-exceed|up to \$|indefinite[- ]delivery|idiq|multiple[- ]award", low[:600]))
    ob = re.search(r"(?:in the amount of|totaling|totalling)\s+" + AMT + r"[^.]{0,80}?obligated", text, re.I) or \
        re.search(AMT + r"[^.]{0,40}?(?:are|were|is|was|will be)\s+(?:being\s+)?obligated", text, re.I)
    if re.search(r"no funds (?:are|were|will be) (?:being )?obligated|obligated on individual (?:task|delivery) orders|funding will be determined with each order", low):
        d["obligated"] = 0.0
    else:
        d["obligated"] = to_num(ob.group(1), ob.group(2)) if ob else float("nan")
    d["modification"] = bool(re.search(r"\bmodification\b|\bP\d{5}\b", text))
    d["option"] = bool(re.search(r"exercis\w* (?:an |the |its |two |one )?(?:\w+ )?options?\b|options? (?:is|are|was|were|has been|have been) (?:being )?exercised", low))
    d["sole_source"] = bool(re.search(r"sole[- ]source|not competitively procured|other than full and open|"
                                      r"10 U\.S\. Code 3204|10 U\.S\.C\. 3204|2304\(c\)", text, re.I))
    off = re.search(r"\b(\w+|\d+)\s+(?:offers?|bids?|proposals?)\s+(?:were\s+|was\s+)?received", low)
    n_off = None
    if off:
        w = off.group(1)
        n_off = int(w) if w.isdigit() else WORDNUM.get(w)
    rec = re.search(r"\bwith (\w+) received", low)
    if n_off is None and rec:
        n_off = WORDNUM.get(rec.group(1)) or (int(rec.group(1)) if rec.group(1).isdigit() else None)
    if re.search(r"\bone offer\b|\bsingle offer\b|\bone bid\b", low):
        n_off = 1
    d["offers"] = n_off
    d["undefinitized"] = "undefinitized" in low
    d["fms"] = bool(re.search(r"foreign military sales|\bfms\b", low))
    fm = re.search(r"foreign military sales(?:\s*\(FMS\))?\s*(?:funds\s*)?(?:to|for|customers?|countries)?[:\s]*\(?((?:the\s+)?[A-Z][^.;)]{2,160})", text, re.I)
    d["fms_buyers"] = fm.group(1).strip() if (d["fms"] and fm) else ""
    shared = re.search(r"combines purchases for ([^.]{5,200})", text, re.I)
    if shared and re.search(r"united kingdom|australia|japan|canada|israel|norway|netherlands|germany|poland|"
                            r"korea|taiwan|saudi|emirates|qatar|india|italy|spain|denmark|finland|sweden|"
                            r"foreign|international|non-u\.s\.", shared.group(1), re.I):
        d["fms"] = True
        d["fms_buyers"] = shared.group(1).strip()
    cum = re.search(r"(?:cumulative|total)[^.$]{0,60}?(?:value|amount)[^.$]{0,40}?to\s+" + AMT, text, re.I)
    d["cumulative"] = to_num(cum.group(1), cum.group(2)) if cum else float("nan")
    cn = re.findall(r"\(([A-Z0-9]{6}[A-Z0-9\-]{5,})\)", text)
    d["contract_no"] = cn[-1] if cn else ""
    act = re.search(r"([^.]{5,140}?) is the contracting activity", text)
    d["activity"] = act.group(1).strip() if act else ""
    what = re.search(r"(?:contract|modification|order|action)\s+(?:for|to provide|to procure|that provides for)\s+([^.]{5,180})", tail, re.I)
    if not what:
        what = re.search(r"\bfor (?:the )?([^.]{5,180})", tail)
    d["what"] = what.group(1).strip() if what else ""
    return d


def scan_dod(cfg, log):
    rows = []
    for url, day in list_articles(int(cfg.get("lookback_days", 8)), log):
        try:
            h = get_html(url)
        except Exception as e:
            log.append({"step": f"Pentagon page {day}", "ok": False, "note": str(e)})
            continue
        n = 0
        for agency, chunk in article_chunks(h):
            a = parse_award(chunk)
            a.update({"date": day.isoformat(), "agency": agency, "url": url})
            rows.append(a)
            n += 1
        time.sleep(1)
        if n == 0:
            log.append({"step": f"Pentagon page {day}", "ok": False, "note": "page read but no awards found (layout changed?)"})
    if rows:
        log.append({"step": "Pentagon awards parsed", "ok": True,
                    "note": f"{len(rows)} awards, {money(sum(r['value'] for r in rows if r['value'] == r['value']))} headline"})
    else:
        log.append({"step": "Pentagon awards parsed", "ok": False, "note": "nothing parsed"})
    return rows


# ---------------------------------------------------------------- 2-3. USAspending

def usa_post(path, body, tries=3):
    for i in range(tries):
        try:
            r = requests.post(API + path, json=body, timeout=90,
                              headers={"User-Agent": common.user_agent(), "Content-Type": "application/json"})
            if r.status_code == 200:
                return r.json()
            err = f"HTTP {r.status_code} {r.text[:120]}"
        except Exception as e:
            err = str(e)[:120]
        time.sleep(4 * (i + 1))
    raise RuntimeError(err)


def civilian_awards(cfg, log):
    start = (TODAY - dt.timedelta(days=14)).isoformat()
    body = {"filters": {"time_period": [{"start_date": start, "end_date": TODAY.isoformat(), "date_type": "new_awards_only"}],
                        "award_type_codes": ["A", "B", "C", "D"],
                        "award_amounts": [{"lower_bound": float(cfg.get("min_civilian_award", 25e6))}]},
            "fields": ["Award ID", "Recipient Name", "Award Amount", "Awarding Agency", "Awarding Sub Agency",
                       "Start Date", "Description", "recipient_id", "Contract Award Type", "NAICS", "PSC"],
            "sort": "Award Amount", "order": "desc", "limit": 100}
    rows = []
    try:
        for page in range(1, int(cfg.get("civilian_pages", 4)) + 1):
            body["page"] = page
            j = usa_post("search/spending_by_award/", body)
            res = j.get("results") or []
            for r in res:
                rows.append({"date": r.get("Start Date") or "", "recipient": r.get("Recipient Name") or "",
                             "value": float(r.get("Award Amount") or 0), "agency": r.get("Awarding Agency") or "",
                             "sub_agency": r.get("Awarding Sub Agency") or "", "what": (r.get("Description") or "")[:200],
                             "type": r.get("Contract Award Type") or "", "recipient_id": r.get("recipient_id") or "",
                             "naics": ((r.get("NAICS") or {}).get("description") or "") if isinstance(r.get("NAICS"), dict) else "",
                             "url": f"https://www.usaspending.gov/award/{r.get('generated_internal_id', '')}"})
            if not (j.get("page_metadata") or {}).get("hasNext"):
                break
        log.append({"step": "USAspending new awards", "ok": True, "note": f"{len(rows)} new awards of {money(cfg.get('min_civilian_award', 25e6))}+ since {start}"})
    except Exception as e:
        log.append({"step": "USAspending new awards", "ok": False, "note": str(e)})
    return rows


def recipient_totals(start, end, pages):
    out = []
    for page in range(1, pages + 1):
        j = usa_post("search/spending_by_category/recipient/",
                     {"filters": {"time_period": [{"start_date": start, "end_date": end}], "award_type_codes": ["A", "B", "C", "D"]},
                      "limit": 100, "page": page})
        out += [{"recipient": r.get("name") or "", "amount": float(r.get("amount") or 0),
                 "recipient_id": r.get("recipient_id") or ""} for r in j.get("results") or []]
        if not (j.get("page_metadata") or {}).get("hasNext"):
            break
        time.sleep(0.5)
    return out


def momentum_raw(cfg, log):
    lag = int(cfg.get("momentum_lag_days", 90))
    end = TODAY - dt.timedelta(days=lag)
    a0, b0, b1 = end - dt.timedelta(days=365), end - dt.timedelta(days=730), end - dt.timedelta(days=366)
    try:
        cur = recipient_totals(a0.isoformat(), end.isoformat(), int(cfg.get("momentum_pages", 10)))
        pri = recipient_totals(b0.isoformat(), b1.isoformat(), int(cfg.get("momentum_pages", 10)))
        log.append({"step": "USAspending 12-month trend", "ok": True,
                    "note": f"{len(cur)} contractors, {a0} to {end} vs {b0} to {b1}"})
        return cur, pri, (a0, end)
    except Exception as e:
        log.append({"step": "USAspending 12-month trend", "ok": False, "note": str(e)})
        return [], [], (a0, end)


def parent_name(recipient_id, cache):
    if not recipient_id:
        return ""
    if recipient_id in cache:
        return cache[recipient_id]
    try:
        r = requests.get(API + f"recipient/{recipient_id}/", timeout=40, headers={"User-Agent": common.user_agent()})
        cache[recipient_id] = (r.json().get("parent_name") or "") if r.status_code == 200 else ""
    except Exception:
        cache[recipient_id] = ""
    return cache[recipient_id]


# ---------------------------------------------------------------- 4. tickers, size, 8-Ks, prices

class TickerMatch:
    def __init__(self, cfg, log):
        import warn_watch as W
        self.W = W
        sec = W.sec_tickers(log)
        self.names = {r.ticker: r.name for r in sec.itertuples()}
        self.ciks = {r.ticker: int(r.cik) for r in sec.itertuples()}
        self.m = W.Matcher(sec, {"aliases": {}, "not_public": cfg.get("not_public") or []})
        self.aliases = [(re.compile(p), str(t).upper()) for p, t in (cfg.get("aliases") or {}).items()]
        self.blocks = [re.compile(p) for p in cfg.get("not_public") or []]

    def __call__(self, name):
        """-> ticker, or 'PRIVATE', or ''."""
        up = str(name).upper().strip()
        if not up or any(b.search(up) for b in self.blocks):
            return ""
        for rx, t in self.aliases:
            if rx.search(up):
                return t
        hit = self.m.match(up)
        return hit[0] if hit else ""


def company_facts(tickers, log):
    """ticker -> dict(revenue, mcap, name) from Yahoo Finance."""
    out = {}
    try:
        import yfinance as yf
    except Exception as e:
        log.append({"step": "Yahoo company size", "ok": False, "note": str(e)[:100]})
        return out
    for t in tickers:
        try:
            info = yf.Ticker(t.replace(".", "-")).info or {}
            out[t] = {"revenue": float(info.get("totalRevenue") or "nan"), "mcap": float(info.get("marketCap") or "nan"),
                      "name": info.get("shortName") or t}
        except Exception:
            out[t] = {"revenue": float("nan"), "mcap": float("nan"), "name": t}
    ok = sum(1 for v in out.values() if v["revenue"] == v["revenue"])
    log.append({"step": "Yahoo company size", "ok": ok > 0 or not tickers, "note": f"revenue found for {ok} of {len(tickers)}"})
    return out


def price_moves(pairs, log):
    """(ticker, date) -> (stock % since that day's close, S&P 500 % same period)."""
    out = {}
    tick = sorted({t for t, _ in pairs})
    if not tick:
        return out
    try:
        import yfinance as yf
        start = (min(d for _, d in pairs) - dt.timedelta(days=7)).isoformat()
        px = yf.download([t.replace(".", "-") for t in tick] + ["SPY"], start=start, progress=False,
                         auto_adjust=True, threads=True)["Close"]
        if isinstance(px, pd.Series):
            px = px.to_frame()
        for t, d in pairs:
            col = t.replace(".", "-")
            if col not in px:
                continue
            s, m = px[col].dropna(), px["SPY"].dropna()
            s0, m0 = s[s.index.date <= d], m[m.index.date <= d]
            if len(s0) and len(s) and len(m0):
                out[(t, d)] = ((s.iloc[-1] / s0.iloc[-1] - 1) * 100, (m.iloc[-1] / m0.iloc[-1] - 1) * 100)
        log.append({"step": "Yahoo prices since award", "ok": True, "note": f"{len(out)} of {len(pairs)}"})
    except Exception as e:
        log.append({"step": "Yahoo prices since award", "ok": False, "note": str(e)[:120]})
    return out


def eight_k_after(cik, day, cache):
    """First 8-K filed from the award day to 6 days after, or '' (None = could not check)."""
    if not cik:
        return None
    if cik not in cache:
        try:
            cache[cik] = common.get_json(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json", timeout=40)["filings"]["recent"]
            time.sleep(0.2)
        except Exception:
            cache[cik] = None
    r = cache[cik]
    if r is None:
        return None
    lo, hi = day.isoformat(), (day + dt.timedelta(days=6)).isoformat()
    for form, date, items in zip(r["form"], r["filingDate"], r.get("items", [""] * len(r["form"]))):
        if form.startswith("8-K") and lo <= date <= hi:
            return f"8-K {date} ({items})"
    return ""


# ---------------------------------------------------------------- 5. signs and the report

def signs_for(a, fact, cfg, yours, move, eightk):
    s = []
    rev = (fact or {}).get("revenue", float("nan"))
    real = a["obligated"] if a["ceiling"] and a["obligated"] == a["obligated"] else a["value"]
    share = (a["value"] / rev * 100) if rev == rev and rev > 0 and a["value"] == a["value"] else float("nan")
    a["pct_rev"] = share
    if share == share and share >= float(cfg.get("material_pct", 3)) and not a.get("multi"):
        s.append(f"Material: {share:.0f}% of revenue" if share >= 10 else f"Material: {share:.1f}% of revenue")
    if a["ceiling"] and a["value"] == a["value"] and a["value"] > 0 and real == real and real < 0.1 * a["value"]:
        s.append("Ceiling only (little money now)")
    if a["sole_source"]:
        s.append("Sole source")
    elif a["offers"] == 1:
        s.append("One bidder")
    elif a["offers"] and a["offers"] >= 3:
        s.append(f"Competed ({a['offers']} offers)")
    if a["undefinitized"]:
        s.append("Undefinitized (price not agreed yet)")
    if a["fms"]:
        s.append("Foreign sale" + (f": {a['fms_buyers'][:60]}" if a["fms_buyers"] else ""))
    if a["modification"]:
        s.append("Modification")
    if a["option"]:
        s.append("Option exercised")
    if a.get("ticker") in yours:
        s.append("Your name")
    if eightk == "" and "Material" in " ".join(s):
        s.append("No 8-K filed")
    if move and "Material" in " ".join(s):
        st, mk = move
        if abs(st - mk) < 3:
            s.append("Stock flat since award")
    return s


def md_table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for r in rows:
        out.append("| " + " | ".join(str(c).replace("|", "/").replace("\n", " ") for c in r) + " |")
    return "\n".join(out)


def build_report(dod, civ, mom, facts, focus, yours, log, window, cfg):
    L = [f"# Government contract awards: {TODAY.isoformat()}", "",
         "Every Pentagon contract of $7.5M+ announced in the last week, the biggest new civilian federal "
         "contracts, and which listed companies are winning more or less federal money, matched to tickers. "
         "Guide: [GOV_AWARDS.md](../../GOV_AWARDS.md).", ""]
    tot = sum(a["value"] for a in dod if a["value"] == a["value"])
    real = sum(a["obligated"] for a in dod if a["obligated"] == a["obligated"])
    listed = [a for a in dod if a.get("ticker") and a["ticker"] != "PRIVATE"]
    mat = [a for a in listed if any(x.startswith("Material") for x in a["signs"])]
    mat.sort(key=lambda a: -(a["pct_rev"] if a["pct_rev"] == a["pct_rev"] else 0))

    L += ["## What's new this week", ""]
    if dod:
        L.append(f"- Pentagon awards announced, last {cfg.get('lookback_days', 8)} days: {len(dod)} awards, "
                 f"{money(tot)} headline value, {money(real)} actually obligated now ({real / tot * 100:.0f}% of headline)."
                 if tot else f"- Pentagon awards announced: {len(dod)}.")
        L.append(f"- Awards won by listed companies: {len(listed)}; material vs the winner's revenue: {len(mat)}.")
        ss = [a for a in dod if a["sole_source"] or a["offers"] == 1]
        if dod:
            L.append(f"- Sole-source or single-bidder share of awards: {len(ss) / len(dod) * 100:.0f}%.")
        fms = [a for a in dod if a["fms"]]
        if fms:
            L.append(f"- Awards with foreign buyers (Foreign Military Sales): {len(fms)}, {money(sum(a['value'] for a in fms if a['value'] == a['value']))}.")
    else:
        L.append("- The Pentagon's contract pages could not be read this run (see Run status).")
    for a in mat[:5]:
        L.append(f"- **{a['ticker']}** won {money(a['value'])} ({pct(a['pct_rev'])} of revenue) on {a['date']}: {a['what'][:110]}")
    L.append("")

    L += ["## Big wins vs company size", "",
          "Awards to listed companies, biggest share of the winner's annual revenue first. "
          "Real money now = what is obligated (paid into the contract) today; a 'maximum' headline is only a ceiling.", ""]
    rows = []
    for a in sorted(listed, key=lambda a: -(a["pct_rev"] if a["pct_rev"] == a["pct_rev"] else -1))[:25]:
        mv = a.get("move")
        rows.append([a["date"], a["ticker"], a["contractor"][:45], money(a["value"]), money(a["obligated"]),
                     pct(a["pct_rev"]), "; ".join(a["signs"]) or "-",
                     f"{mv[0]:+.1f}% (S&P {mv[1]:+.1f}%)" if mv else "",
                     f"[{a['agency'] or 'DoD'}]({a['url']})", a["what"][:90]])
    L.append(md_table(["Date", "Ticker", "Winner", "Award", "Real money now", "% of revenue", "Signs",
                       "Stock since", "Source", "What for"], rows) if rows else "No awards to listed companies this week.")
    L.append("")

    L += ["## Biggest Pentagon awards (all winners)", ""]
    rows = [[a["date"], a["contractor"][:50], a.get("ticker") or "", money(a["value"]), money(a["obligated"]),
             "; ".join(x for x in a["signs"] if not x.startswith("Material")) or "-", a["agency"], a["what"][:90]]
            for a in sorted(dod, key=lambda a: -(a["value"] if a["value"] == a["value"] else 0))[:15]]
    L.append(md_table(["Date", "Winner", "Ticker", "Award", "Real money now", "Signs", "Branch", "What for"], rows)
             if rows else "Nothing this week.")
    L.append("")

    L += ["## New civilian contracts (USAspending, last 14 days)", "",
          "Civilian agencies report within days (DoD's own data lags 90 days, which is why the Pentagon pages above matter).", ""]
    rows = []
    for c in civ[:20]:
        f = facts.get(c.get("ticker"), {})
        rev = f.get("revenue", float("nan"))
        share = c["value"] / rev * 100 if rev == rev and rev else float("nan")
        sg = []
        if share == share and share >= float(cfg.get("material_pct", 3)):
            sg.append(f"Material: {share:.1f}% of revenue")
        if c.get("ticker") in yours:
            sg.append("Your name")
        rows.append([c["date"], c["recipient"][:45], c.get("ticker") or "", money(c["value"]), pct(share),
                     "; ".join(sg) or "-", c["sub_agency"] or c["agency"], f"[{c['what'][:80]}]({c['url']})"])
    L.append(md_table(["Start", "Winner", "Ticker", "Value", "% of revenue", "Signs", "Agency", "What for"], rows)
             if rows else "Nothing found (or USAspending could not be read).")
    L.append("")

    L += ["## Who is winning more (or less) federal money", "",
          f"Federal contract obligations, 12 months to {window[1]} vs the 12 months before (both end 90 days ago so "
          f"DoD's reporting delay hits both windows). Listed companies only.", ""]
    rows = []
    for m in mom[:30]:
        sg = []
        if m["chg"] == m["chg"] and m["chg"] >= 25 and m["cur"] >= 2e8:
            sg.append("Surging")
        if m["chg"] == m["chg"] and m["chg"] <= -25 and m["pri"] >= 2e8:
            sg.append("Shrinking")
        if m["dep"] == m["dep"] and m["dep"] >= 30:
            sg.append("Gov-dependent")
        if m["ticker"] in yours:
            sg.append("Your name")
        m["signs"] = sg
        rows.append([m["ticker"], m["name"][:35], money(m["cur"]), money(m["pri"]), pct(m["chg"], True),
                     pct(m["dep"]), "; ".join(sg) or "-"])
    L.append(md_table(["Ticker", "Company", "Federal $ last 12m", "Prior 12m", "Change", "Fed $ as % of revenue", "Signs"], rows)
             if rows else "Not available this run.")
    L.append("")

    L += ["## Defense and gov IT names (every week)", ""]
    mm = {m["ticker"]: m for m in mom}
    rows = []
    for t in focus:
        wk = [a for a in listed if a["ticker"] == t]
        v = sum(a["value"] for a in wk if a["value"] == a["value"])
        o = sum(a["obligated"] for a in wk if a["obligated"] == a["obligated"])
        m = mm.get(t, {})
        rows.append([t, len(wk), money(v) or "$0", money(o) or "$0", money(m.get("cur")), pct(m.get("chg"), True)])
    L.append(md_table(["Ticker", "Pentagon awards this week", "Headline $", "Obligated now", "Federal $ last 12m", "Trend vs prior 12m"], rows))
    L.append("")

    L += ["## Run status", ""]
    ok = sum(1 for x in log if x["ok"])
    L.append(f"{ok} checks worked, {len(log) - ok} failed.")
    L += [f"- {'OK' if x['ok'] else 'FAILED'}: {x['step']}: {x['note']}" for x in log]
    return "\n".join(L) + "\n"


def build_momentum(cur, pri, match, facts_fn):
    def agg(rows):
        by = {}
        for r in rows:
            t = match(r["recipient"])
            if t and t != "PRIVATE":
                by[t] = by.get(t, 0) + r["amount"]
        return by
    c, p = agg(cur), agg(pri)
    tick = sorted(set(c) | set(p), key=lambda t: -c.get(t, 0))
    return [{"ticker": t, "cur": c.get(t, 0.0), "pri": p.get(t, 0.0),
             "chg": (c.get(t, 0) / p[t] - 1) * 100 if p.get(t) else float("nan")} for t in tick]


def merge_history(path, df, keys):
    if os.path.exists(path):
        old = pd.read_csv(path, dtype=str)
        df = pd.concat([old, df.astype(str)], ignore_index=True)
    df = df.drop_duplicates(keys, keep="last")
    df.to_csv(path, index=False)
    return df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=OUT)
    args = ap.parse_args()
    cfg = load()
    os.makedirs(args.out, exist_ok=True)
    log = []
    yours = set(watchlist_tickers())
    focus = [t for t in cfg["focus"]]

    dod = scan_dod(cfg, log)
    civ = civilian_awards(cfg, log)
    cur, pri, window = momentum_raw(cfg, log)
    match = TickerMatch(cfg, log)

    for a in dod:
        a["multi"] = len(a.get("contractors") or []) > 1
        ts = sorted({t for t in (match(n) for n in a.get("contractors") or [a["contractor"]]) if t})
        a["tickers"] = ",".join(t for t in ts if t != "PRIVATE")
        # a shared multi-award ceiling can't be split per company, so only a single winner gets a ticker
        a["ticker"] = ts[0] if (len(ts) == 1 and not a["multi"]) else ""
    pcache = {}
    for c in civ:
        c["ticker"] = match(c["recipient"])
        if not c["ticker"] and c["value"] >= 5e7 and len(pcache) < 40:
            pn = parent_name(c["recipient_id"], pcache)
            c["ticker"] = match(pn) if pn else ""
    civ = [c for c in civ if not re.search(r"defense|army|navy|air force|war\b", c["agency"], re.I)] + \
          [c for c in civ if re.search(r"defense|army|navy|air force|war\b", c["agency"], re.I)]
    civ.sort(key=lambda c: -c["value"])

    mom = build_momentum(cur, pri, match, None)
    need = {a["ticker"] for a in dod if a.get("ticker") and a["ticker"] != "PRIVATE"} | \
           {c["ticker"] for c in civ[:30] if c.get("ticker") and c["ticker"] != "PRIVATE"} | \
           {m["ticker"] for m in mom[:40]} | set(focus)
    facts = company_facts(sorted(need), log)
    for m in mom:
        f = facts.get(m["ticker"], {})
        m["name"] = f.get("name") or match.names.get(m["ticker"], m["ticker"])
        rev = f.get("revenue", float("nan"))
        m["dep"] = m["cur"] / rev * 100 if rev == rev and rev else float("nan")
    mom = [m for m in mom if m["cur"] >= 5e7 or m["pri"] >= 5e7]

    listed = [a for a in dod if a.get("ticker") and a["ticker"] != "PRIVATE"]
    moves = price_moves([(a["ticker"], dt.date.fromisoformat(a["date"])) for a in listed], log)
    kcache = {}
    for a in dod:
        f = facts.get(a.get("ticker"), {})
        rev = f.get("revenue", float("nan"))
        pre = (a["value"] / rev * 100) if rev == rev and rev and a["value"] == a["value"] else float("nan")
        ek = None
        if pre == pre and pre >= float(cfg.get("material_pct", 3)) and not a["multi"]:
            ek = eight_k_after(match.ciks.get(a["ticker"]), dt.date.fromisoformat(a["date"]), kcache)
        a["move"] = moves.get((a.get("ticker"), dt.date.fromisoformat(a["date"])))
        a["eightk"] = ek
        a["signs"] = signs_for(a, f, cfg, yours, a["move"], ek)

    md = build_report(dod, civ, mom, facts, focus, yours, log, window, cfg)
    with open(f"{args.out}/LATEST.md", "w") as f:
        f.write(md)
    cols = ["date", "agency", "contractor", "ticker", "value", "obligated", "pct_rev", "ceiling", "sole_source", "offers",
            "undefinitized", "fms", "fms_buyers", "modification", "option", "cumulative", "contract_no", "activity",
            "what", "signs", "eightk", "url"]
    if dod:
        d = pd.DataFrame([{**a, "signs": "; ".join(a["signs"])} for a in dod])[cols]
        merge_history(f"{args.out}/dod_awards.csv", d, ["date", "contractor", "value", "contract_no"])
    if civ:
        merge_history(f"{args.out}/civilian_awards.csv",
                      pd.DataFrame(civ)[["date", "recipient", "ticker", "value", "agency", "sub_agency", "type", "naics", "what", "url"]],
                      ["url"])
    if mom:
        mm = pd.DataFrame(mom)[["ticker", "name", "cur", "pri", "chg", "dep"]]
        mm.insert(0, "run_date", TODAY.isoformat())
        merge_history(f"{args.out}/momentum.csv", mm, ["run_date", "ticker"])
    rl = pd.DataFrame([{"run_date": TODAY.isoformat(), **x} for x in log])
    merge_history(f"{args.out}/run_log.csv", rl, ["run_date", "step"])
    print(md)
    if not dod and not civ and not mom:
        sys.exit(1)


if __name__ == "__main__":
    main()
