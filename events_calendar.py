"""
events_calendar.py: the weekly MARKET-WIDE event calendar (whole market, not just your watchlist).

WHAT IT DOES, in plain words
    catalysts_watch.py already builds a calendar for the companies you follow. This one scans
    the WHOLE market for the kinds of dated events that move stocks and make good pitch ideas:

      IPOs              this week's and next week's IPOs, recent pricings and new filings
                        (Nasdaq's free IPO calendar; blank-check SPACs left out)
      Lock-up expiries  ~180 days after an IPO, insiders are allowed to sell. Stocks often drift
                        down into it, especially ones trading below the IPO price. For the biggest
                        deals it reads the prospectus to get the real lock-up length.
      Spinoffs          companies that filed a Form 10 to be spun off (and how often they amended
                        it: more amendments = closer to done), plus dated "distribution date" /
                        "when-issued" sentences in 8-Ks. Spinoffs are a classic mispricing: index
                        funds and parent holders dump the new stock for reasons unrelated to value.
      Investor days     8-Ks and press releases that announce an investor / analyst / capital
                        markets day with a date. New long-term targets often come out there.
      FDA decisions     PDUFA dates (the FDA's deadline to approve a drug) that companies wrote in
                        their own 8-Ks and 10-Qs, plus the FDA's advisory committee meeting calendar.

    Each event has a quote or link as proof. Compared with last week, it lists NEW events and
    dates that MOVED (a pushed-back PDUFA or spinoff date is a signal on its own).
    Events for tickers in your watchlist get a star.

OUTPUT (all in data/events/)
    LATEST.md        the calendar (read this; also in the Monday digest email)
    reports/         every past week's calendar
    events.ics       import into Google / Apple Calendar (re-import weekly; events update in place)
    calendar.csv     this week's events as a table (Excel)
    events.csv       every event ever seen, with first_seen and the previous date when one moved
    run_log.csv      which sources worked (PASS) or broke (FAIL) each run

Settings: events_calendar.yaml. Free: GitHub runs it every Monday
(.github/workflows/events_calendar.yml), no Claude credits, no API keys.
On your own computer:  python events_calendar.py
                       EVENTS_DEBUG=1 python events_calendar.py   (prints every sentence it considered)
"""
import argparse
import datetime as dt
import os
import re
import time
import traceback

import pandas as pd
import yaml

from altdata import common
from altdata import catalysts as C
import catalysts_watch as CW

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "events")
EFTS = "https://efts.sec.gov/LATEST/search-index"
TODAY = dt.date.today()
DEBUG = bool(os.environ.get("EVENTS_DEBUG"))
LOG = []
WATCH = set()
TYPE_ORDER = ["IPO", "Lock-up expiry", "Spinoff", "FDA decision", "FDA advisory committee", "Investor day"]


def log(step, ok, note=""):
    LOG.append({"run_date": TODAY.isoformat(), "step": step, "result": "PASS" if ok else "FAIL", "note": str(note)[:300]})
    print(f"  [{'PASS' if ok else 'FAIL'}] {step} {note}")


def load_cfg():
    path = os.path.join(ROOT, "events_calendar.yaml")
    cfg = {}
    if os.path.exists(path):
        with open(path) as f:
            cfg = yaml.safe_load(f) or {}
    defaults = {"near_days": 30, "horizon_days": 365, "lockup_window_days": 75, "min_ipo_musd": 50,
                "read_lockup_prospectus": 15, "max_docs": {"pdufa": 70, "investor_day": 50, "spinoff": 30},
                "skip": []}
    for k, v in defaults.items():
        cfg.setdefault(k, v)
    return cfg


def ev(ticker, typ, title, start, end=None, precision="exact", detail="", source="", url="", key_text=""):
    e = C._event(ticker or "?", typ, title, start, end, precision, detail, source, url)
    e["key_text"] = key_text or title
    return e


# ---------------------------------------------------------------------------
# SEC full-text search helper (one row per document, with the ticker if the SEC knows it)
# ---------------------------------------------------------------------------
def fts(q, forms, days, max_hits=200):
    params = {"forms": forms, "dateRange": "custom", "startdt": (TODAY - dt.timedelta(days=days)).isoformat(),
              "enddt": TODAY.isoformat()}
    if q:
        params["q"] = q
    rows, frm = [], 0
    while frm < max_hits:
        params["from"] = frm
        data = common.get_json(EFTS, params=params)
        hits = data.get("hits", {}).get("hits", [])
        total = data.get("hits", {}).get("total", {}).get("value", 0)
        for h in hits:
            s = h["_source"]
            adsh, fname = h["_id"].split(":", 1)
            if not s.get("ciks"):
                continue
            cik = int(s["ciks"][0])
            name = (s.get("display_names") or [""])[0]
            m = re.search(r"\(([A-Z0-9.\-, ]+)\)\s+\(CIK", name)
            rows.append({"cik": cik, "accession": adsh, "form": s.get("form") or "", "doc_type": (s.get("file_type") or "").upper(),
                         "filed": s.get("file_date"), "company": re.sub(r"\s*\(.*$", "", name).strip(),
                         "ticker": m.group(1).split(",")[0].strip() if m else "",
                         "url": f"https://www.sec.gov/Archives/edgar/data/{cik}/{adsh.replace('-', '')}/{fname}",
                         "index": f"https://www.sec.gov/Archives/edgar/data/{cik}/{adsh.replace('-', '')}/{adsh}-index.htm"})
        frm += len(hits)
        if not hits or frm >= total:
            break
        time.sleep(0.25)
    return pd.DataFrame(rows)


_MD = re.compile(rf"\b({C._MON})\s+(\d{{1,2}})(?:st|nd|rd|th)?\b(?!,?\s*(?:19|20)\d\d)", re.I)


def no_year_dates(s, filed):
    """'Investor Day on March 4' (no year): the first March 4 after the filing date."""
    out = []
    try:
        f = pd.Timestamp(filed).date()
    except Exception:   # noqa: BLE001
        return out
    for m in _MD.finditer(s):
        try:
            d = dt.date(f.year, C._month_num(m.group(1)), int(m.group(2)))
        except ValueError:
            continue
        if d < f:
            d = dt.date(f.year + 1, d.month, d.day)
        out.append({"start": d, "end": d, "precision": "exact", "text": m.group(0), "pos": m.start()})
    return out


def dated_sentences(docs, rx, typ, max_docs, need_exact=False, label=None):
    """Read each document; keep sentences matching rx that name a FUTURE date. Newest filing wins."""
    docs = docs.sort_values("filed", ascending=False).drop_duplicates("url").head(max_docs)
    found, read, failed = {}, 0, 0
    for _, d in docs.iterrows():
        try:
            text = C.fetch(d["url"])
            read += 1
        except Exception as e:   # noqa: BLE001
            failed += 1
            if DEBUG:
                print("   DEBUG fail", d["url"], e)
            continue
        for s in C.sentences(text):
            if not re.search(rx, s, re.I) or C._NOISE.search(s):
                continue
            times = [t for t in C.find_times(s) + no_year_dates(s, d["filed"]) if t["end"] >= TODAY and t["start"] <= TODAY + dt.timedelta(days=500)]
            if need_exact:
                times = [t for t in times if t["precision"] == "exact"]
            if DEBUG:
                print(f"   DEBUG [{typ}] {d['ticker']} times={[t['text'] for t in times]} :: {s[:250]}")
            if not times:
                continue
            kw = re.search(rx, s, re.I).start()
            # the date must sit next to the keyword (guided windows even closer)
            times = [t for t in times if abs(t["pos"] - kw) <= (110 if t["precision"] == "exact" else 60)]
            if typ == "Investor day":
                past = [t for t in C.find_times(s) if t["end"] < TODAY and abs(t["pos"] - kw) <= 40]
                y = re.search(r"\b(20\d\d)\s+(?:investor|analyst|capital markets) day", s, re.I)
                if past or (y and int(y.group(1)) <= TODAY.year):
                    continue
            if not times or re.search(r"reauthoriz|PDUFA (?:authorization|VII|fees?)\b|user fee program", s, re.I):
                continue
            t = min(times, key=lambda t: ({"exact": 0, "window": 1, "year": 2}[t["precision"]], abs(t["pos"] - kw)))
            who = d["ticker"] or d["company"][:30]
            key = (who, typ, t["start"])
            if key in found:
                continue
            title = (label(s, d) if label else f"{typ}: {t['text']}")
            found[key] = ev(who, typ, title, t["start"], t["end"], t["precision"], s[:400],
                            f"{d['form']} filed {d['filed']}", d["url"], key_text=f"{typ}|{C.strip_times(s)[:80]}")
            break
    return list(found.values()), read, failed


# ---------------------------------------------------------------------------
# 1. IPOs and lock-ups (Nasdaq's free IPO calendar)
# ---------------------------------------------------------------------------
NASDAQ_H = {"User-Agent": "Mozilla/5.0 (compatible; altdata-watchers research script)", "Accept": "application/json"}


def nasdaq_month(y, m):
    d = common.get_json("https://api.nasdaq.com/api/ipo/calendar", params={"date": f"{y}-{m:02d}"}, headers=NASDAQ_H)
    out = {}
    for sect, body in (d.get("data") or {}).items():
        if not isinstance(body, dict):
            continue
        rows = body.get("rows")
        if rows is None:      # "upcoming" nests one level deeper
            for v in body.values():
                if isinstance(v, dict) and v.get("rows") is not None:
                    rows = v["rows"]
        out[sect] = rows or []
    return out


def is_spac(r):
    name = (r.get("companyName") or "")
    sym = (r.get("proposedTickerSymbol") or "")
    price = _num(r.get("proposedSharePrice"))
    return (bool(re.search(r"acquisition|SPAC|blank check|capital corp\b|merger corp|equity partners|alliance corp", name, re.I))
            or sym.endswith("U") or "'" in sym or price == 10.0)


def _num(s):
    try:
        return float(re.sub(r"[^\d.]", "", str(s)))
    except ValueError:
        return None


def _date(s):
    try:
        return pd.Timestamp(s).date()
    except Exception:   # noqa: BLE001
        return None


def ipo_events(cfg):
    months = []
    y, m = TODAY.year, TODAY.month
    for back in range(8, -2, -1):          # 8 months back (lock-ups) to next month (upcoming)
        yy, mm = y, m - back
        while mm < 1:
            yy, mm = yy - 1, mm + 12
        while mm > 12:
            yy, mm = yy + 1, mm - 12
        months.append((yy, mm))
    priced, upcoming, filed = [], [], []
    for yy, mm in months:
        try:
            d = nasdaq_month(yy, mm)
        except Exception as e:   # noqa: BLE001
            log(f"Nasdaq IPO calendar {yy}-{mm:02d}", False, e)
            continue
        priced += d.get("priced", [])
        upcoming += d.get("upcoming", [])
        if (yy, mm) >= (y, m) or (yy, mm) == months[-3]:
            filed += d.get("filed", [])
        time.sleep(0.5)
    log("Nasdaq IPO calendar", bool(priced or upcoming), f"{len(priced)} priced, {len(upcoming)} upcoming, {len(filed)} filed")

    events = []
    # upcoming IPOs
    for r in upcoming:
        if is_spac(r):
            continue
        d = _date(r.get("expectedPriceDate"))
        if not d or d < TODAY - dt.timedelta(days=3):
            continue
        amt = _num(r.get("dollarValueOfSharesOffered"))
        events.append(ev(r.get("proposedTickerSymbol"), "IPO", f"IPO expected: {r.get('companyName')}", d, precision="estimated",
                         detail=f"{r.get('proposedExchange', '')}; range ${r.get('proposedSharePrice', '?')}; "
                                f"{r.get('sharesOffered', '?')} shares (~{r.get('dollarValueOfSharesOffered', '?')}).",
                         source="Nasdaq IPO calendar", url=f"https://www.nasdaq.com/market-activity/ipos",
                         key_text=f"ipo|{r.get('companyName')}"))
        events[-1]["size_musd"] = (amt or 0) / 1e6
    # recently priced (last 14 days) -> shown as context
    recent, lock = [], []
    for r in priced:
        if is_spac(r):
            continue
        d = _date(r.get("pricedDate"))
        amt = (_num(r.get("dollarValueOfSharesOffered")) or 0) / 1e6
        if not d:
            continue
        if d >= TODAY - dt.timedelta(days=14):
            recent.append({"ticker": r.get("proposedTickerSymbol"), "company": r.get("companyName"), "date": d,
                           "price": _num(r.get("proposedSharePrice")), "size_musd": amt, "exchange": r.get("proposedExchange")})
        exp = d + dt.timedelta(days=180)
        if amt >= cfg["min_ipo_musd"] and TODAY - dt.timedelta(days=7) <= exp <= TODAY + dt.timedelta(days=cfg["lockup_window_days"]):
            lock.append({"ticker": r.get("proposedTickerSymbol"), "company": r.get("companyName"), "priced": d, "expiry": exp,
                         "price": _num(r.get("proposedSharePrice")), "size_musd": amt, "days": 180, "source": "assumed 180 days"})
    # real lock-up length from the prospectus, biggest deals first
    lock.sort(key=lambda x: -x["size_musd"])
    from altdata.langdiff import filings_table
    checked = 0
    for x in lock[:cfg["read_lockup_prospectus"]]:
        try:
            ft = filings_table(x["ticker"])
            got = C.lockup(ft, x["ticker"], lookback_days=300)
            checked += 1
            if got:
                x["expiry"] = got[0]["date"]
                x["days"] = int(re.search(r"(\d+)-day", got[0]["title"]).group(1))
                x["source"] = "prospectus"
                x["url"] = got[0]["url"]
        except Exception as e:   # noqa: BLE001
            if DEBUG:
                print("   DEBUG lockup", x["ticker"], e)
    if lock:
        log("lock-up lengths from prospectuses", checked > 0, f"checked {checked} of {min(len(lock), cfg['read_lockup_prospectus'])}")
    # price vs IPO price (yfinance)
    px = prices([x["ticker"] for x in lock] + [x["ticker"] for x in recent])
    for x in lock:
        last = px.get(x["ticker"])
        vs = f"{(last / x['price'] - 1) * 100:+.0f}% vs IPO price ${x['price']:.2f}" if last and x["price"] else "price n/a"
        under = last and x["price"] and last < x["price"]
        e = ev(x["ticker"], "Lock-up expiry", f"{x['days']}-day lock-up ends: {x['company']}" + (" (BELOW IPO PRICE)" if under else ""),
               x["expiry"], precision="estimated",
               detail=f"IPO priced {x['priced']:%b %d, %Y} raising ~${x['size_musd']:,.0f}M; now {vs}. Lock-up length: {x['source']}. "
                      "Pre-IPO holders can sell from this date; check the prospectus for early-release triggers.",
               source="prospectus" if x["source"] == "prospectus" else "Nasdaq IPO calendar + 180 days",
               url=x.get("url") or f"https://finance.yahoo.com/quote/{x['ticker']}", key_text=f"lockup|{x['company']}")
        e["size_musd"], e["vs_ipo"] = x["size_musd"], (last / x["price"] - 1) if last and x["price"] else None
        events.append(e)
    for x in recent:
        last = px.get(x["ticker"])
        x["vs_ipo"] = (last / x["price"] - 1) if last and x["price"] else None
    filed_rows = [{"ticker": r.get("proposedTickerSymbol"), "company": r.get("companyName"),
                   "filed": _date(r.get("filedDate")), "size": r.get("dollarValueOfSharesOffered")}
                  for r in filed if not is_spac(r) and _date(r.get("filedDate"))]
    filed_rows = [r for r in filed_rows if r["filed"] >= TODAY - dt.timedelta(days=21)]
    return events, recent, filed_rows


def prices(tickers):
    tickers = sorted({t for t in tickers if t and re.fullmatch(r"[A-Z.\-]{1,6}", t)})
    if not tickers:
        return {}
    try:
        import yfinance as yf
        df = yf.download(tickers, period="5d", progress=False, auto_adjust=False, threads=False)["Close"]
        if isinstance(df, pd.Series):
            df = df.to_frame(tickers[0])
        last = df.ffill().iloc[-1]
        return {t: float(v) for t, v in last.items() if v == v}
    except Exception as e:   # noqa: BLE001
        log("prices (Yahoo)", False, e)
        return {}


# ---------------------------------------------------------------------------
# 2. Spinoffs
# ---------------------------------------------------------------------------
SPIN_RX = r"(distribution|spin[- ]?off|separation|when[- ]issued|regular[- ]way|record date)"


def spinoff_events(cfg):
    f10 = fts(None, "10-12B,10-12B/A", 300, max_hits=400)
    events, pending = [], []
    if not f10.empty:
        g = f10.sort_values("filed").groupby("cik")
        for cik, rows in g:
            last = rows.iloc[-1]
            n_amend = rows[rows["form"].str.endswith("/A")]["accession"].nunique()
            pending.append({"cik": cik, "company": last["company"], "first": rows["filed"].min(), "last": last["filed"],
                            "amendments": n_amend, "url": last["index"], "status": "pending", "ticker": ""})
        pending.sort(key=lambda r: r["last"], reverse=True)
        for r in pending[:40]:
            try:   # has the spinco started filing 10-Qs / trading? then the spin is done
                sub = common.get_json(f"https://data.sec.gov/submissions/CIK{r['cik']:010d}.json")
                forms = set(sub["filings"]["recent"]["form"])
                r["ticker"] = ",".join(sub.get("tickers") or [])
                if forms & {"10-Q", "10-K"}:
                    r["status"] = "done (now trading)" if r["ticker"] else "done (files 10-Qs)"
                elif "15-12B" in forms or "RW" in forms:
                    r["status"] = "withdrawn"
                time.sleep(0.15)
            except Exception:   # noqa: BLE001
                pass
    # dated sentences: newest Form 10 info statements (exhibit 99.1) + spinoff 8-Ks
    info = f10[f10["doc_type"].str.startswith("EX-99")] if not f10.empty else f10
    info = info.sort_values("filed", ascending=False).drop_duplicates("cik").head(cfg["max_docs"]["spinoff"] // 2) if not info.empty else info
    k8 = pd.concat([fts('"spin-off" "distribution date"', "8-K", 75, 100), fts('"when-issued" "spin-off"', "8-K", 75, 60)],
                   ignore_index=True)
    docs = pd.concat([info, k8], ignore_index=True) if len(info) or len(k8) else pd.DataFrame()
    if len(docs):
        def label(s, d):
            return f"Spinoff: {d['company'][:40]}: " + ("when-issued trading" if re.search(r"when[- ]issued", s, re.I) else
                                                        "record date" if re.search(r"record date", s, re.I) else "distribution")
        evs, read, failed = dated_sentences(docs, r"(spin[- ]?off|separation|distribution).{0,200}(expected|anticipat|will|scheduled|on or about)|"
                                                   r"(expected|anticipat|scheduled).{0,200}(distribution|spin[- ]?off|when[- ]issued)",
                                            "Spinoff", cfg["max_docs"]["spinoff"], label=label)
        events += evs
        log("spinoff filings", read > 0 or not len(docs), f"{len(pending)} companies with a Form 10; read {read} docs, {failed} failed, {len(evs)} dated")
    return events, pending


# ---------------------------------------------------------------------------
# 3. Investor days
# ---------------------------------------------------------------------------
def investor_day_events(cfg):
    docs = pd.concat([fts(q, "8-K,6-K", 60, 120) for q in ('"investor day"', '"analyst day"', '"capital markets day"')], ignore_index=True)
    if docs.empty:
        log("investor days", True, "no filings matched")
        return []
    evs, read, failed = dated_sentences(docs, r"investor day|analyst day|capital markets day|investor (?:and analyst )?(?:event|meeting)",
                                        "Investor day", cfg["max_docs"]["investor_day"],
                                        label=lambda s, d: f"Investor day: {d['company'][:45]}")
    log("investor days", read > 0, f"{docs['url'].nunique()} filings matched, read {read}, {failed} failed, {len(evs)} dated")
    return evs


# ---------------------------------------------------------------------------
# 4. FDA: PDUFA dates (companies' own filings) + advisory committee calendar
# ---------------------------------------------------------------------------
def pdufa_events(cfg):
    docs = pd.concat([fts('"PDUFA"', "8-K,6-K", 120, 300), fts('"target action date"', "8-K,6-K", 120, 150),
                      fts('"PDUFA"', "10-Q,10-K,20-F", 150, 200)], ignore_index=True)
    if docs.empty:
        log("PDUFA dates", False, "no filings matched")
        return []
    # one document per company is enough (newest; 8-K before 10-Q because it's fresher)
    docs["rank"] = docs["form"].map(lambda f: 0 if f in ("8-K", "6-K") else 1)
    docs = docs.sort_values(["rank", "filed"], ascending=[True, False])
    docs = docs.groupby("cik").head(2)

    def label(s, d):
        drug = re.search(r"\b(?:for|of)\s+([A-Z][A-Za-z0-9\-]{3,}(?:\s*\([a-z\-]+\))?)", s)
        if drug and (re.fullmatch(C._MON, drug.group(1), re.I) or drug.group(1).lower() in {"the", "our", "its", "this", "that", "approval"}):
            drug = None
        return f"FDA decision (PDUFA): {d['company'][:35]}" + (f", {drug.group(1)}" if drug else "")
    evs, read, failed = dated_sentences(docs, r"PDUFA|target action date|goal date", "FDA decision", cfg["max_docs"]["pdufa"],
                                        label=label)
    log("PDUFA dates", read > 0, f"{docs['cik'].nunique()} companies mention PDUFA, read {read} docs, {failed} failed, {len(evs)} dated")
    return evs


def adcomm_federal_register():
    params = {"conditions[agencies][]": "food-and-drug-administration", "conditions[type][]": "NOTICE",
              "conditions[term]": '"advisory committee"', "conditions[publication_date][gte]":
              (TODAY - dt.timedelta(days=150)).isoformat(), "per_page": 100, "order": "newest",
              "fields[]": ["title", "dates", "abstract", "html_url", "publication_date"]}
    d = common.get_json("https://www.federalregister.gov/api/v1/documents.json", params=params)
    out, seen = [], set()
    for r in d.get("results") or []:
        title = re.sub(r"\s+", " ", r.get("title") or "")
        if "advisory committee" not in title.lower() or "meeting" not in title.lower():
            continue
        text = f"{r.get('dates') or ''} {r.get('abstract') or ''}"
        ts = [t for t in C.find_times(text) if t["precision"] == "exact" and t["start"] >= TODAY]
        if DEBUG:
            print("   DEBUG FR", title[:90], [t["text"] for t in ts], "::", text[:200])
        if not ts:
            continue
        name = re.sub(r";?\s*Notice of Meeting.*$", "", title, flags=re.I)
        k = (name, ts[0]["start"])
        if k in seen:
            continue
        seen.add(k)
        out.append(ev("FDA", "FDA advisory committee", name[:140], ts[0]["start"], source="Federal Register notice",
                      url=r.get("html_url", ""), detail=CW.cell(r.get("abstract") or "", 300) +
                      " (Outside experts vote; the FDA usually, not always, follows the vote.)", key_text=f"adcomm|{name[:80]}"))
    return out


def adcomm_events():
    """FDA advisory committee meetings. Every meeting must be announced in the Federal Register
    (free API, reliable); the FDA's own calendar page is the backup."""
    try:
        out = adcomm_federal_register()
        log("FDA advisory committees (Federal Register)", True, f"{len(out)} upcoming meetings")
        return out
    except Exception as e:   # noqa: BLE001
        log("FDA advisory committees (Federal Register)", False, e)
    url = "https://www.fda.gov/advisory-committees/advisory-committee-calendar"
    html = common.get(url).text
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "html.parser")
    out, seen = [], set()
    for a in soup.find_all("a"):
        title = re.sub(r"\s+", " ", a.get_text(" ", strip=True))
        if not re.search(r"advisory committee|meeting", title, re.I) or len(title) < 20:
            continue
        ctx = re.sub(r"\s+", " ", a.find_parent(["tr", "li", "div", "p"]).get_text(" ", strip=True)) if a.find_parent(["tr", "li", "div", "p"]) else title
        ts = [t for t in C.find_times(ctx + " " + title) if t["precision"] == "exact" and t["start"] >= TODAY]
        if DEBUG:
            print("   DEBUG adcomm", ts[:1], "::", ctx[:200])
        if not ts:
            continue
        href = a.get("href") or ""
        href = href if href.startswith("http") else "https://www.fda.gov" + href
        k = (title, ts[0]["start"])
        if k in seen:
            continue
        seen.add(k)
        out.append(ev("FDA", "FDA advisory committee", title[:140], ts[0]["start"], source="FDA advisory committee calendar",
                      url=href, detail="Outside experts vote on a drug/device; the FDA usually (not always) follows the vote. "
                                       "Open the link for the product and sponsor.", key_text=f"adcomm|{title[:80]}"))
    log("FDA advisory committee calendar", True, f"{len(out)} upcoming meetings")
    return out


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
def star(t):
    return f"**{t}** ★" if str(t).upper() in WATCH else str(t)


def tbl(events, cols=("When", "Ticker", "Event", "Details", "Source")):
    if not events:
        return "_Nothing found._\n"
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for e in events:
        out.append(f"| {CW.when(e)} | {star(e['ticker'])} | {CW.cell(e['title'], 110)} | {CW.cell(e.get('detail'), 260)} | {CW.link(e)} |")
    return "\n".join(out) + "\n"


def build_report(cfg, events, moved, new, recent_ipos, filed_ipos, spins):
    near = TODAY + dt.timedelta(days=cfg["near_days"])
    by = lambda typ: sorted([e for e in events if e["type"] == typ], key=lambda e: e["date"])   # noqa: E731
    L = [f"# Market event calendar: {TODAY.isoformat()}", "",
         "Dated events across the WHOLE market that move stocks: IPOs, lock-up expiries, spinoffs, FDA decisions, investor days. "
         "(Your own companies' earnings, debt maturities and readouts are in the catalyst calendar, `data/catalysts/LATEST.md`.) "
         "★ = in your watchlist. Import `events.ics` into your calendar to see them all.", ""]
    soon = sorted([e for e in events if e["date"] <= near and e["date_end"] >= TODAY], key=lambda e: (e["date"], TYPE_ORDER.index(e["type"]) if e["type"] in TYPE_ORDER else 99))
    L += [f"## Next {cfg['near_days']} days", "", tbl(soon)]
    if moved or new:
        L += ["## What changed since last week", ""]
        for e in moved:
            L.append(f"- **MOVED** {star(e['ticker'])} {CW.cell(e['title'], 100)}: was {e['previous_date']}, now {e['date']}")
        for e in sorted(new, key=lambda e: e["date"])[:25]:
            L.append(f"- NEW {CW.when(e)}: {star(e['ticker'])} {CW.cell(e['title'], 100)}")
        L.append("")
    L += ["## Lock-up expiries (next ~2 months)", "",
          "Lock-ups ending while the stock is BELOW its IPO price are the classic setup: insiders who want out meet buyers who are already losing money.", ""]
    lk = by("Lock-up expiry")
    if lk:
        L += ["| Expires | Ticker | Company | Raised | vs IPO price | Lock-up | Source |", "|---|---|---|---|---|---|---|"]
        for e in lk:
            vs = f"{e['vs_ipo'] * 100:+.0f}%" if e.get("vs_ipo") is not None else "n/a"
            days = re.search(r"(\d+)-day", e["title"]).group(1)
            L.append(f"| {CW.when(e)} | {star(e['ticker'])} | {CW.cell(e['title'].split(': ', 1)[-1], 50)} | ${e.get('size_musd', 0):,.0f}M | {vs} | {days} days | {CW.link(e)} |")
        L.append("")
    else:
        L += ["_None found._", ""]
    L += ["## IPOs", ""]
    up = by("IPO")
    L += ["**Expected soon**", "", tbl(up)]
    if recent_ipos:
        L += ["**Priced in the last 2 weeks**", "", "| Priced | Ticker | Company | IPO price | Raised | Since IPO |", "|---|---|---|---|---|---|"]
        for r in sorted(recent_ipos, key=lambda r: r["date"], reverse=True):
            vs = f"{r['vs_ipo'] * 100:+.0f}%" if r.get("vs_ipo") is not None else "n/a"
            L.append(f"| {r['date']:%b %d} | {star(r['ticker'])} | {CW.cell(r['company'], 45)} | ${r['price'] or 0:.2f} | ${r['size_musd']:,.0f}M | {vs} |")
        L.append("")
    if filed_ipos:
        L += ["**New IPO filings (last 3 weeks)**: " + "; ".join(f"{CW.cell(r['company'], 40)} ({r['ticker']}, {r['size'] or '?'})" for r in filed_ipos[:20]), ""]
    L += ["## Spinoffs", "", "**Dated spinoff events**", "", tbl(by("Spinoff"))]
    if spins:
        L += ["**Companies being spun off (filed a Form 10 in the last ~10 months)**. More amendments = closer to the distribution. "
              "Spinoffs are under-followed for the first months: the parent's holders and index funds often sell the new stock regardless of value.", "",
              "| Spinco | Ticker | Status | First filed | Latest | Amendments | Filing |", "|---|---|---|---|---|---|---|"]
        spins = sorted(spins, key=lambda r: r["last"], reverse=True)
        for r in sorted(spins, key=lambda r: r["status"] != "pending")[:30]:
            L.append(f"| {CW.cell(r['company'], 50)} | {star(r['ticker'])} | {r['status']} | {r['first']} | {r['last']} | {r['amendments']} | [Form 10]({r['url']}) |")
        L.append("")
    L += ["## FDA decision dates (PDUFA)", "",
          "From the companies' own 8-Ks and 10-Qs. Binary events: check the options-implied move and whether there was an advisory committee.", "",
          tbl(by("FDA decision")), "## FDA advisory committee meetings", "", tbl(by("FDA advisory committee")),
          "## Investor days", "", "Companies often set new multi-year targets here: a setup for a long (raised targets) or a short (targets the Street won't believe).", "",
          tbl(by("Investor day"))]
    fails = [r for r in LOG if r["result"] == "FAIL"]
    if fails:
        L += ["## Problems this run", ""] + [f"- {r['step']}: {CW.cell(r['note'], 200)}" for r in fails] + [""]
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=OUT)
    args = ap.parse_args()
    cfg = load_cfg()
    with open(os.path.join(ROOT, "watchlist.yaml")) as f:
        wl = yaml.safe_load(f) or {}
    WATCH.update(c["ticker"].upper() for c in wl.get("companies") or [] if c.get("ticker"))
    WATCH.update(t.upper() for t in cfg.get("extra_tickers") or [])
    os.makedirs(os.path.join(args.out, "reports"), exist_ok=True)
    skip = set(cfg.get("skip") or [])

    events, recent_ipos, filed_ipos, spins = [], [], [], []

    def attempt(name, fn):
        if name in skip:
            return None
        print(f"\n== {name}")
        try:
            return fn()
        except Exception as e:   # noqa: BLE001
            traceback.print_exc()
            log(name, False, f"{type(e).__name__}: {e}")
            return None

    r = attempt("ipos", lambda: ipo_events(cfg))
    if r:
        events += r[0]
        recent_ipos, filed_ipos = r[1], r[2]
    r = attempt("spinoffs", lambda: spinoff_events(cfg))
    if r:
        events += r[0]
        spins = r[1]
    events += attempt("pdufa", lambda: pdufa_events(cfg)) or []
    events += attempt("adcomm", adcomm_events) or []
    events += attempt("investor_days", lambda: investor_day_events(cfg)) or []

    horizon = TODAY + dt.timedelta(days=cfg["horizon_days"])
    events = [e for e in events if e["date_end"] >= TODAY - dt.timedelta(days=7) and e["date"] <= horizon]
    moved, new = [], []
    if events:
        cur = pd.DataFrame(events)
        hist, moved, new = CW.compare_history(cur, os.path.join(args.out, "events.csv"))[:3]
        hist.to_csv(os.path.join(args.out, "events.csv"), index=False)
        cur.drop(columns=["key_text"], errors="ignore").sort_values("date").to_csv(os.path.join(args.out, "calendar.csv"), index=False)
        with open(os.path.join(args.out, "events.ics"), "w", newline="") as f:
            f.write(CW.ics(sorted(events, key=lambda e: e["date"])).replace("Pitch catalysts", "Market events"))
    md = build_report(cfg, events, moved, new, recent_ipos, filed_ipos, spins)
    for p in (os.path.join(args.out, "LATEST.md"), os.path.join(args.out, "reports", f"{TODAY.isoformat()}.md")):
        with open(p, "w") as f:
            f.write(md)
    lp = os.path.join(args.out, "run_log.csv")
    pd.DataFrame(LOG).to_csv(lp, mode="a", header=not os.path.exists(lp), index=False)
    print(f"\nDone: {len(events)} events. Report: {os.path.relpath(args.out, ROOT)}/LATEST.md")


if __name__ == "__main__":
    main()
