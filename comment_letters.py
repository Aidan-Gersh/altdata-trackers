"""
comment_letters.py: the weekly SEC comment letter tracker.

WHAT IT DOES, in plain words
    When the SEC's staff reviews a company's 10-K or 10-Q and doesn't like something, it sends
    a COMMENT LETTER ("Please tell us why you recognize this revenue gross instead of net...").
    The company writes back (a "CORRESP" filing). The SEC publishes both on EDGAR, but only at
    least 20 business days after the review is finished, and almost nobody reads them. They are a
    classic short-seller lead: the SEC is a free forensic accountant pointing at the weak spot.

    Every Monday this script:
      1. lists every comment letter (form UPLOAD = SEC's letter) and company reply (CORRESP)
         published on EDGAR in the last ~year (SEC full-text search, free),
      2. keeps listed companies only (has a ticker) and reads each NEW letter once (PDF or web
         page), then tags what the SEC asked about: revenue recognition, non-GAAP, segments,
         impairment, restatement / errors, internal controls, going concern, KPIs...
      3. scores each company: accounting topics count more than disclosure topics, a review of
         the 10-K/10-Q counts more than a review of an IPO prospectus, and MANY ROUNDS (the SEC
         keeps writing back because it isn't satisfied) count most. A company reply that
         "respectfully" disagrees, or a letter that refers the matter to the accountants, is noted.
      4. lists everything for your watchlist companies (last 3 years), new or not.

OUTPUT (all in data/comment_letters/)
    LATEST.md         this week's report (read this; also in the Monday digest email)
    reports/          every past week's report
    letters.csv       every letter read so far, with topics, quotes and links (open in Excel)
    run_log.csv       which steps worked (PASS) or broke (FAIL) each week

Settings: comment_letters.yaml. Free: GitHub runs it every Monday
(.github/workflows/comment_letters.yml), no Claude credits, no API keys.
On your own computer:  python comment_letters.py
                       python comment_letters.py --days 365 --max-reads 400   (bigger first run)
"""
import argparse
import datetime as dt
import io
import os
import re
import time
import traceback

import pandas as pd
import yaml

from altdata import common
from altdata.catalysts import raw_text

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "comment_letters")
EFTS = "https://efts.sec.gov/LATEST/search-index"
TODAY = dt.date.today()
LOG = []

# ---------------------------------------------------------------------------
# What the SEC asked about. (label, weight, regex). Weight 3 = accounting judgement calls a short
# thesis can be built on; 2 = numbers investors use; 1 = disclosure housekeeping.
# ---------------------------------------------------------------------------
TOPICS = [
    ("Restatement / error", 3, r"\brestat|\bSAB 99\b|materiality analysis|\berror correction|immaterial error|Item 4\.02|non-reliance"),
    ("Revenue recognition", 3, r"revenue recognition|ASC 606|principal (?:versus|vs\.?|or) agent|gross (?:versus|vs\.?|or) net|"
                                r"performance obligation|variable consideration|bill[- ]and[- ]hold|standalone selling price"),
    ("Internal controls", 3, r"material weakness|internal control over financial reporting|disclosure controls and procedures (?:were|are) (?:not )?effective"),
    ("Going concern / liquidity", 3, r"going concern|substantial doubt|debt covenant|covenant (?:breach|violation|waiver|compliance)|liquidity (?:risk|shortfall|position)"),
    ("Impairment / goodwill", 3, r"impairment|goodwill|reporting unit|recoverab"),
    ("Non-GAAP", 2, r"non-GAAP|Item 10\(e\)|adjusted EBITDA|individually tailored|Question 100\.0"),
    ("Segments", 2, r"\bASC 280\b|operating segment|reportable segment|chief operating decision maker|\bCODM\b"),
    ("KPIs / metrics", 2, r"key performance indicator|\bKPIs?\b|operating metric|Release No\. 33-10751|same[- ]store|backlog"),
    ("Reserves / estimates", 2, r"allowance for (?:credit|doubtful)|inventory (?:reserve|obsolescence|write)|warranty reserve|"
                                  r"critical accounting (?:estimate|polic)|loss contingenc|ASC 450"),
    ("Consolidation / VIEs / M&A", 2, r"variable interest entit|\bVIEs?\b|ASC 810|deconsolidat|consolidation (?:analysis|conclusion|of)|ASC 805|purchase price allocation|business combination"),
    ("Cash flow classification", 2, r"statement of cash flows|ASC 230|cash flows? from operat"),
    ("Income taxes", 1, r"valuation allowance|uncertain tax|effective tax rate"),
    ("Related parties", 2, r"related part(?:y|ies)"),
    ("Crypto / digital assets", 1, r"crypto|digital asset|bitcoin|stablecoin"),
    ("China / HFCAA", 1, r"\bPRC\b|Holding Foreign Companies|Chinese government|China-based"),
    ("MD&A / known trends", 1, r"known trends|Item 303|drivers? of (?:the )?(?:change|increase|decrease)"),
]
_TOPIC_RX = [(name, w, re.compile(rx, re.I)) for name, w, rx in TOPICS]

# What filing the SEC was reviewing. Periodic reports = the company's books under a microscope.
REVIEWED = [
    ("10-K", r"Form 10-K\b|annual report on form 10-k"), ("10-Q", r"Form 10-Q\b"), ("20-F", r"Form 20-F"),
    ("8-K", r"Form 8-K\b"), ("40-F", r"Form 40-F"),
    ("IPO / registration", r"Form (?:S-1|F-1|S-11|10-12B|10-12G|S-4|F-4|S-3|F-3)\b|Draft Registration Statement|Offering Statement on Form 1-A|Form 10\b"),
    ("Proxy", r"(?:Preliminary|Definitive) Proxy|Schedule 14A|PREM14A|Schedule 13E-3|Schedule TO"),
]
PERIODIC = {"10-K", "10-Q", "20-F", "8-K", "40-F"}

# Standard sentences in every letter (not the SEC's actual question)
BOILER = re.compile(r"respond to this letter|ten business days|we remind you|please contact|you may contact|"
                    r"Rules? 46[01]|request for acceleration|adequacy and accuracy|in the absence of action", re.I)
# Bump this when TOPICS or classify() change: the next run re-tags every saved letter from its saved text.
CLASSIFIER_VERSION = "2"

CLOSING = re.compile(r"(?:we|the staff) ha(?:ve|s) completed (?:our|its) review|(?:has|have) not reviewed and will not review|"
                     r"(?:do|does) not intend to review|no further comments|we have no (?:further )?comments", re.I)
REFERRAL = re.compile(r"(?:Office of the Chief Accountant|refer(?:red)? (?:this|the) matter|Division of Enforcement)", re.I)
ACCEL = re.compile(r"request(?:s|ing)? (?:that )?(?:the )?(?:effective date|effectiveness)|accelerat\w+ (?:of )?(?:the )?effective", re.I)
PUSHBACK = re.compile(r"respectfully (?:submit|advise|disagree|note|believe)", re.I)
CONCEDE = re.compile(r"(?:will|intends? to) (?:revise|expand|enhance|clarify|amend)\b.{0,80}(?:future filings|amendment|amended)|"
                     r"in future (?:periodic )?filings,? (?:we|the company) will", re.I)


def log(step, ok, note=""):
    LOG.append({"run_date": TODAY.isoformat(), "step": step, "result": "PASS" if ok else "FAIL", "note": str(note)[:300]})
    print(f"  [{'PASS' if ok else 'FAIL'}] {step} {note}")


def load_cfg():
    path = os.path.join(ROOT, "comment_letters.yaml")
    cfg = {}
    if os.path.exists(path):
        with open(path) as f:
            cfg = yaml.safe_load(f) or {}
    cfg.setdefault("lookback_days", 365)
    cfg.setdefault("new_days", 10)
    cfg.setdefault("max_reads", 150)
    cfg.setdefault("min_public_float_musd", 50)
    cfg.setdefault("top_n", 25)
    cfg.setdefault("extra_tickers", [])
    return cfg


# ---------------------------------------------------------------------------
# 1. The list of letters (SEC full-text search; works from GitHub's computers)
# ---------------------------------------------------------------------------
def list_letters(start, end, max_hits=6000):
    """Every UPLOAD / CORRESP document between start and end. Searches month by month because
    the SEC search stops paging after 10,000 results."""
    rows = []
    s = start
    while s <= end:
        e = min(end, s + dt.timedelta(days=30))
        frm = 0
        while frm < max_hits:
            data = common.get_json(EFTS, params={"forms": "UPLOAD,CORRESP", "dateRange": "custom", "from": frm,
                                                 "startdt": s.isoformat(), "enddt": e.isoformat()})
            hits = data.get("hits", {}).get("hits", [])
            total = data.get("hits", {}).get("total", {}).get("value", 0)
            for h in hits:
                src = h["_source"]
                adsh, fname = h["_id"].split(":", 1)
                ciks = src.get("ciks") or []
                if not ciks:
                    continue
                cik = int(ciks[0])
                name = (src.get("display_names") or [""])[0]
                m = re.search(r"\(([A-Z0-9.\-, ]+)\)\s+\(CIK", name)
                rows.append({
                    "accession": adsh, "cik": cik, "form": src.get("form") or (src.get("root_forms") or [""])[0],
                    "filed": src.get("file_date"), "file": fname, "seq": str(src.get("sequence") or "1"),
                    "company": re.sub(r"\s*\(.*$", "", name).strip(), "ticker_fts": (m.group(1).split(",")[0].strip() if m else ""),
                    "sic": (src.get("sics") or [""])[0],
                    "doc_url": f"https://www.sec.gov/Archives/edgar/data/{cik}/{adsh.replace('-', '')}/{fname}",
                    "url": f"https://www.sec.gov/Archives/edgar/data/{cik}/{adsh.replace('-', '')}/{adsh}-index.htm",
                })
            frm += len(hits)
            if not hits or frm >= total:
                break
            time.sleep(0.25)
        s = e + dt.timedelta(days=1)
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    # one row per filing: keep the main document (lowest sequence number)
    df["seq_n"] = pd.to_numeric(df["seq"], errors="coerce").fillna(99)
    df = df.sort_values(["accession", "seq_n"]).drop_duplicates("accession").drop(columns="seq_n")
    return df.reset_index(drop=True)


def ticker_map():
    data = common.get_json("https://www.sec.gov/files/company_tickers.json")
    out = {}
    for v in data.values():
        out.setdefault(int(v["cik_str"]), v["ticker"])     # first listed = main share class
    return out


def public_float():
    """cik -> public float in $ (from each 10-K cover page, SEC XBRL frames)."""
    out = {}
    for year in (TODAY.year - 2, TODAY.year - 1, TODAY.year):
        for q in (1, 2, 3, 4):
            try:
                d = common.get_json(f"https://data.sec.gov/api/xbrl/frames/dei/EntityPublicFloat/USD/CY{year}Q{q}I.json")
                for r in d.get("data", []):
                    out[int(r["cik"])] = float(r["val"])
            except Exception:   # noqa: BLE001 (a missing quarter is normal)
                pass
            time.sleep(0.15)
    return out


# ---------------------------------------------------------------------------
# 2. Reading one letter
# ---------------------------------------------------------------------------
def letter_text(url, accession=None, folder=None):
    """The letter's text. A gzip copy is kept in data/comment_letters/text/ so a later change to the
    topic list can re-score every letter without downloading it again."""
    import gzip
    path = os.path.join(folder, f"{accession}.txt.gz") if folder and accession else None
    if path and os.path.exists(path):
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return f.read()
    text = _download_text(url)
    if path:
        os.makedirs(folder, exist_ok=True)
        with gzip.open(path, "wt", encoding="utf-8") as f:
            f.write(text)
    return text


def _download_text(url):
    time.sleep(0.2)     # stay far below the SEC's 10 requests/second
    r = common.get(url, timeout=90)
    if url.lower().endswith(".pdf") or r.content[:5] == b"%PDF-":
        from pypdf import PdfReader
        pages = PdfReader(io.BytesIO(r.content)).pages
        return "\n".join((p.extract_text() or "") for p in pages[:25])
    return raw_text(r.text)


def _sentences(text):
    flat = re.sub(r"\s+", " ", text)
    parts = re.split(r"(?<=[.?!])\s+(?=[A-Z\"“(])|\s+(?=\d{1,2}\.\s+[A-Z])", flat)
    return [s.strip() for s in parts if 8 <= len(s.split()) <= 90]


def classify(text, form):
    """Topics, what was reviewed, the key questions, and the tone of a company reply."""
    head = text[:4000]
    reviewed = next((lab for lab, rx in REVIEWED if re.search(rx, head, re.I)), "")
    if not reviewed:
        reviewed = next((lab for lab, rx in REVIEWED if re.search(rx, text[:20000], re.I)), "other")
    counts = {}
    for name, w, rx in _TOPIC_RX:
        n = len(rx.findall(text))
        if n:
            counts[name] = n
    topics = sorted(counts, key=lambda k: (-dict((t[0], t[1]) for t in TOPICS)[k], -counts[k]))
    # numbered comments in an SEC letter ("1. Please tell us...")
    n_comments = len(set(re.findall(r"(?m)^\s*(\d{1,2})\.\s+(?=[A-Z])", text))) if form == "UPLOAD" else 0
    quotes = []
    for s in _sentences(text):
        if BOILER.search(s):
            continue
        if form == "UPLOAD" and re.match(r"(?:Please|We note|Tell us|Explain|Revise|Provide|Clarify|Quantify)\b", s) \
                and any(rx.search(s) for _, w, rx in _TOPIC_RX if w >= 2):
            quotes.append(s)
        elif form == "CORRESP" and (PUSHBACK.search(s) or CONCEDE.search(s)) and any(rx.search(s) for _, w, rx in _TOPIC_RX):
            quotes.append(s)
        if len(quotes) >= 3:
            break
    if not quotes and form == "UPLOAD":
        quotes = [s for s in _sentences(text) if re.match(r"(?:Please|We note|Tell us|Revise|Provide)\b", s) and not BOILER.search(s)][:1]
    closing = bool(form == "UPLOAD" and CLOSING.search(text) and n_comments <= 1 and len(text) < 2500)
    return {
        "reviewed": reviewed, "topics": "; ".join(topics), "n_comments": n_comments,
        "closing": closing, "referral": bool(REFERRAL.search(text)),
        "accel_request": bool(form == "CORRESP" and ACCEL.search(text[:3000]) and len(text) < 6000),
        "pushback": len(PUSHBACK.findall(text)) if form == "CORRESP" else 0,
        "concedes": bool(form == "CORRESP" and CONCEDE.search(text)),
        "quotes": " | ".join(q[:300] for q in quotes),
        "chars": len(text),
    }


# ---------------------------------------------------------------------------
# 3. Scoring companies
# ---------------------------------------------------------------------------
TOPIC_W = {name: w for name, w, _ in TOPICS}


def company_scores(letters):
    """One row per company: rounds, topics, score. letters = every letter read (any date)."""
    out = []
    for cik, g in letters.groupby("cik"):
        sec = g[(g["form"] == "UPLOAD") & ~g["closing"].astype(bool)]
        replies = g[(g["form"] == "CORRESP") & ~g["accel_request"].astype(bool)]
        if sec.empty and replies.empty:
            continue
        topics = set()
        src = sec if sec["topics"].fillna("").str.len().sum() else replies     # what the SEC asked beats what the reply mentions
        for t in src["topics"].fillna(""):
            topics |= {x.strip() for x in t.split(";") if x.strip()}
        acct = sum(TOPIC_W.get(t, 1) for t in topics)
        periodic = g["reviewed"].isin(PERIODIC).any()
        rounds = len(sec)
        score = acct * (1.5 if periodic else 0.6) + (4 if periodic else 1) * max(rounds - 1, 0) \
            + 2 * int(g["pushback"].fillna(0).astype(int).sum() > 0) + 6 * int(g["referral"].astype(bool).any()) \
            + 2 * int(g["concedes"].astype(bool).any())
        last = g.sort_values("filed").iloc[-1]
        out.append({
            "cik": cik, "ticker": last["ticker"], "company": last["company"], "score": round(score, 1),
            "rounds": rounds, "replies": len(replies), "reviewed": ", ".join(sorted(set(g["reviewed"].dropna()) - {""})),
            "topics": "; ".join(sorted(topics, key=lambda t: -TOPIC_W.get(t, 1))),
            "closed": bool(g[g["form"] == "UPLOAD"]["closing"].astype(bool).any()),
            "pushback": int(g["pushback"].fillna(0).astype(int).sum()), "concedes": bool(g["concedes"].astype(bool).any()),
            "first": g["filed"].min(), "last": g["filed"].max(), "float_musd": last.get("float_musd"),
            "quote": next((q for q in list(sec.sort_values("filed")["quotes"].fillna("")) + list(replies["quotes"].fillna("")) if q), "").split(" | ")[0],
            "url": last["url"],
        })
    return pd.DataFrame(out).sort_values("score", ascending=False) if out else pd.DataFrame()


# ---------------------------------------------------------------------------
# 4. Report
# ---------------------------------------------------------------------------
def cell(s, n=240):
    s = re.sub(r"\s+", " ", str(s if s is not None and s == s else "")).replace("|", "/")
    return s if len(s) <= n else s[:n - 3] + "..."


def money(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return ""
    if x != x:
        return ""
    return f"${x / 1000:.1f}B" if x >= 1000 else f"${x:.0f}M"


def build_report(cfg, letters, new, scores, watch, stats):
    L = [f"# SEC comment letters: {TODAY.isoformat()}", ""]
    L += ["When the SEC questions a company's accounting it sends a comment letter; the company replies. "
          "Both go public 20+ business days after the review ends, and almost nobody reads them. "
          "**Score** = accounting topics (revenue recognition, restatements, impairment and controls count most) "
          "x 1.5 if the SEC was reviewing the 10-K/10-Q (vs. an IPO filing) + 4 per extra round "
          "(the SEC wasn't satisfied) + extras if the company pushes back or the matter is referred to the SEC's accountants. "
          "A letter that only says \"we have completed our review\" closes the file and scores 0. "
          "Status \"closed\" is normal: letters only go public after the review ends. The value is in WHAT was asked and how management answered.", ""]
    L += [f"_This week: {stats['new_letters']} new letters/replies from listed companies "
          f"(of {stats['listed']} listed-company filings in the last {cfg['lookback_days']} days; "
          f"read {stats['read']} documents this run)._", ""]

    L += ["## New this week: SEC questions on accounting", ""]
    nw = new[(new["form"] == "UPLOAD") & ~new["closing"].astype(bool)].copy()
    nw["w"] = nw["topics"].fillna("").map(lambda t: sum(TOPIC_W.get(x.strip(), 1) for x in t.split(";") if x.strip()))
    nw = nw.sort_values(["w", "filed"], ascending=False)
    if nw.empty:
        L += ["_No new SEC letters with open questions this week. (The SEC publishes in batches; quiet weeks happen.)_", ""]
    else:
        L += ["| Ticker | Company | Size | Reviewing | # Qs | Topics | What the SEC asked | Letter |", "|---|---|---|---|---|---|---|---|"]
        for _, r in nw.head(cfg["top_n"]).iterrows():
            L.append(f"| {r['ticker']} | {cell(r['company'], 40)} | {money(r.get('float_musd'))} | {r['reviewed']} | {r['n_comments'] or ''} | "
                     f"{cell(r['topics'], 90)} | {cell(r['quotes'].split(' | ')[0] if r['quotes'] else '', 260)} | [{r['filed']}]({r['url']}) |")
        L.append("")

    L += ["## New this week: company replies", "",
          "\"Respectfully\" = the company is pushing back on the SEC; \"will revise\" = it gave in and will change future filings. "
          "Both tell you where the soft spot is.", ""]
    nr = new[(new["form"] == "CORRESP") & ~new["accel_request"].astype(bool)].sort_values("filed", ascending=False)
    if nr.empty:
        L += ["_None this week._", ""]
    else:
        L += ["| Ticker | Company | Size | Tone | Topics | Quote | Reply |", "|---|---|---|---|---|---|---|"]
        for _, r in nr.head(cfg["top_n"]).iterrows():
            tone = ("pushes back x" + str(int(r["pushback"]))) if r["pushback"] else ""
            tone = (tone + ", " if tone else "") + ("concedes" if r["concedes"] else "")
            L.append(f"| {r['ticker']} | {cell(r['company'], 40)} | {money(r.get('float_musd'))} | {tone} | {cell(r['topics'], 80)} | "
                     f"{cell(r['quotes'].split(' | ')[0] if r['quotes'] else '', 240)} | [{r['filed']}]({r['url']}) |")
        L.append("")

    L += [f"## Most-questioned companies (last {cfg['lookback_days']} days)", "",
          "Many rounds + accounting topics + a 10-K review = the SEC is digging. Read the letters in order: the first letter is the "
          "question, the reply is management's defence, and a second letter means the defence didn't work.", ""]
    if scores.empty:
        L += ["_Nothing yet._", ""]
    else:
        L += ["| # | Ticker | Company | Size | Score | SEC rounds | Replies | Reviewing | Topics | Status | What the SEC asked | Latest |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for i, (_, r) in enumerate(scores.head(cfg["top_n"]).iterrows(), 1):
            status = "closed" if r["closed"] else "open"
            if r["pushback"]:
                status += ", pushed back"
            if r["concedes"]:
                status += ", conceded"
            L.append(f"| {i} | {r['ticker']} | {cell(r['company'], 38)} | {money(r['float_musd'])} | {r['score']} | {r['rounds']} | {r['replies']} | "
                     f"{cell(r['reviewed'], 30)} | {cell(r['topics'], 90)} | {status} | {cell(r['quote'], 170)} | [{r['last']}]({r['url']}) |")
        L.append("")

    L += ["## Your watchlist", ""]
    if watch.empty:
        L += ["_No comment letters for your watchlist companies in the last 3 years "
              "(that's normal: the SEC reviews each company's 10-K at least every 3 years, and many reviews end with no comments)._", ""]
    else:
        L += ["| Ticker | Date | Who | Reviewing | Topics | Quote | Link |", "|---|---|---|---|---|---|---|"]
        for _, r in watch.sort_values(["ticker", "filed"], ascending=[True, False]).iterrows():
            who = "SEC" + (" (closing)" if r["closing"] else "") if r["form"] == "UPLOAD" else "Company reply"
            L.append(f"| {r['ticker']} | {r['filed']} | {who} | {r['reviewed']} | {cell(r['topics'], 80)} | "
                     f"{cell(r['quotes'].split(' | ')[0] if r['quotes'] else '', 220)} | [letter]({r['url']}) |")
        L.append("")

    L += ["## How to use this", "",
          "- Pick a company with an open, multi-round review on revenue recognition, non-GAAP, segments or impairment. "
          "Read the letters in order (click the link, then the PDF/htm).",
          "- Ask: does the SEC's question line up with something in the numbers (receivables growing faster than sales, "
          "a segment that suddenly got merged, an \"adjusted\" metric that keeps growing while GAAP profit doesn't)? "
          "That overlap is a forensic lead (use the forensic-lead-hunter skill).",
          "- Check what the company changed in its NEXT 10-Q after it \"agreed to revise\". The new disclosure is often the evidence.",
          "- Settings (lookback, size cut-off, how many to read): `comment_letters.yaml`.", ""]
    fails = [r for r in LOG if r["result"] == "FAIL"]
    if fails:
        L += ["## Problems this run", ""] + [f"- {r['step']}: {cell(r['note'], 200)}" for r in fails] + [""]
    return "\n".join(L)


def watchlist_tickers(cfg):
    with open(os.path.join(ROOT, "watchlist.yaml")) as f:
        wl = yaml.safe_load(f) or {}
    out = [c["ticker"].upper() for c in wl.get("companies") or [] if c.get("ticker")]
    return out + [t.upper() for t in cfg.get("extra_tickers") or []]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, help="look back this many days (default: comment_letters.yaml)")
    ap.add_argument("--max-reads", type=int, help="read at most this many new letters this run")
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--rescore", action="store_true", help="re-tag every saved letter from its saved text (after changing TOPICS)")
    args = ap.parse_args()
    cfg = load_cfg()
    if args.days:
        cfg["lookback_days"] = args.days
    if args.max_reads:
        cfg["max_reads"] = args.max_reads
    os.makedirs(os.path.join(args.out, "reports"), exist_ok=True)
    cache_path = os.path.join(args.out, "letters.csv")
    cache = pd.read_csv(cache_path, dtype={"accession": str, "filed": str}) if os.path.exists(cache_path) else pd.DataFrame()
    first_run = cache.empty
    vpath = os.path.join(args.out, "classifier_version.txt")
    old_v = open(vpath).read().strip() if os.path.exists(vpath) else ""
    if (args.rescore or old_v != CLASSIFIER_VERSION) and len(cache):
        n = 0
        for i, r in cache.iterrows():
            p = os.path.join(args.out, "text", f"{r['accession']}.txt.gz")
            if os.path.exists(p):
                for k, v in classify(letter_text(None, r["accession"], os.path.join(args.out, "text")), r["form"]).items():
                    cache.at[i, k] = v
                n += 1
        log("re-scored saved letters", True, f"{n} of {len(cache)}")
    with open(vpath, "w") as f:
        f.write(CLASSIFIER_VERSION)

    # 1. list
    try:
        lst = list_letters(TODAY - dt.timedelta(days=cfg["lookback_days"]), TODAY)
        log("list letters (SEC search)", True, f"{len(lst)} filings")
    except Exception as e:   # noqa: BLE001
        log("list letters (SEC search)", False, e)
        lst = pd.DataFrame()
    try:
        tmap = ticker_map()
        log("ticker list", True, f"{len(tmap)} companies")
    except Exception as e:   # noqa: BLE001
        log("ticker list", False, e)
        tmap = {}
    try:
        floats = public_float()
        log("public float (company size)", True, f"{len(floats)} companies")
    except Exception as e:   # noqa: BLE001
        log("public float (company size)", False, e)
        floats = {}

    # watchlist letters (last 3 years) come from each company's filing list
    wl = watchlist_tickers(cfg)
    wl_rows = []
    inv = {v.upper(): k for k, v in tmap.items()}
    for t in wl:
        cik = inv.get(t.replace(".", "-"))
        if not cik:
            continue
        try:
            d = common.get_json(f"https://data.sec.gov/submissions/CIK{cik:010d}.json")
            r = d["filings"]["recent"]
            for f, a, date, doc in zip(r["form"], r["accessionNumber"], r["filingDate"], r["primaryDocument"]):
                if f in ("UPLOAD", "CORRESP") and date >= (TODAY - dt.timedelta(days=3 * 365)).isoformat():
                    base = f"https://www.sec.gov/Archives/edgar/data/{cik}/{a.replace('-', '')}/"
                    wl_rows.append({"accession": a, "cik": cik, "form": f, "filed": date, "file": doc, "seq": "1",
                                    "company": d.get("name", ""), "ticker_fts": t, "sic": d.get("sic", ""),
                                    "doc_url": base + doc, "url": base + a + "-index.htm"})
            log(f"watchlist {t}", True, f"{sum(1 for x in wl_rows if x['ticker_fts'] == t)} letters in 3 years")
        except Exception as e:   # noqa: BLE001
            log(f"watchlist {t}", False, e)
    if wl_rows:
        lst = pd.concat([lst, pd.DataFrame(wl_rows)], ignore_index=True).drop_duplicates("accession")

    if lst.empty:
        allr = cache
    else:
        lst["ticker"] = [tmap.get(int(c)) or tf for c, tf in zip(lst["cik"], lst["ticker_fts"].fillna(""))]
        lst["float_musd"] = [round(floats[c] / 1e6, 1) if c in floats else None for c in lst["cik"]]
        listed = lst[lst["ticker"].fillna("") != ""].copy()
        is_wl = listed["ticker"].str.upper().isin(wl)
        big = listed["float_musd"].isna() | (listed["float_musd"] >= cfg["min_public_float_musd"]) | is_wl
        listed = listed[big]
        stats_listed = len(listed)
        # 2. read new ones (watchlist first, then newest)
        done = set(cache["accession"]) if len(cache) else set()
        todo = listed[~listed["accession"].isin(done)].copy()
        todo["wl"] = todo["ticker"].str.upper().isin(wl)
        todo["big"] = todo["float_musd"].fillna(0) >= 300
        limit = cfg["max_reads"] if not first_run else max(cfg["max_reads"], cfg.get("first_run_reads", 2500))
        todo = todo.sort_values(["wl", "big", "filed"], ascending=[False, False, False]).head(limit)
        rows, fails = [], 0
        for _, r in todo.iterrows():
            try:
                info = classify(letter_text(r["doc_url"], r["accession"], os.path.join(args.out, "text")), r["form"])
            except Exception as e:   # noqa: BLE001
                fails += 1
                info = {"reviewed": "", "topics": "", "n_comments": 0, "closing": False, "referral": False,
                        "accel_request": False, "pushback": 0, "concedes": False, "quotes": f"(could not read: {str(e)[:80]})", "chars": 0}
            rows.append({**{k: r[k] for k in ["accession", "cik", "ticker", "company", "form", "filed", "sic", "float_musd", "doc_url", "url"]},
                         **info, "first_seen": TODAY.isoformat()})
        log("read letters", fails < max(3, len(todo) // 3), f"read {len(todo) - fails}, failed {fails}")
        new_df = pd.DataFrame(rows)
        allr = pd.concat([cache, new_df], ignore_index=True) if len(cache) else new_df
        if len(allr):
            allr = allr.drop_duplicates("accession", keep="last")
            # refresh size for every row
            allr["float_musd"] = [round(floats[int(c)] / 1e6, 1) if int(c) in floats else f for c, f in zip(allr["cik"], allr["float_musd"])]
            allr.to_csv(cache_path, index=False)
    if allr is None or allr.empty:
        allr = pd.DataFrame(columns=["accession", "cik", "ticker", "company", "form", "filed", "float_musd", "url", "reviewed", "topics",
                                     "n_comments", "closing", "referral", "accel_request", "pushback", "concedes", "quotes", "first_seen"])
    for col in ("closing", "referral", "accel_request", "concedes"):
        allr[col] = allr[col].fillna(False).astype(str).str.lower().isin(["true", "1"])
    allr["pushback"] = pd.to_numeric(allr["pushback"], errors="coerce").fillna(0).astype(int)
    allr["n_comments"] = pd.to_numeric(allr["n_comments"], errors="coerce").fillna(0).astype(int)
    allr["quotes"] = allr["quotes"].fillna("")
    allr["filed"] = allr["filed"].astype(str)

    # "new" = published in the last new_days (on the first run the whole year is new, so use dates instead)
    cutoff = (TODAY - dt.timedelta(days=cfg["new_days"])).isoformat()
    new = allr[allr["filed"] >= cutoff]
    if first_run and new.empty:
        new = allr[allr["filed"] >= (TODAY - dt.timedelta(days=45)).isoformat()]
    recent = allr[allr["filed"] >= (TODAY - dt.timedelta(days=cfg["lookback_days"])).isoformat()]
    scores = company_scores(recent)
    watch = allr[allr["ticker"].fillna("").str.upper().isin(wl)]
    stats = {"new_letters": len(new), "listed": stats_listed if not lst.empty else 0, "read": len(rows) if not lst.empty else 0}

    md = build_report(cfg, allr, new, scores, watch, stats)
    with open(os.path.join(args.out, "LATEST.md"), "w") as f:
        f.write(md)
    with open(os.path.join(args.out, "reports", f"{TODAY.isoformat()}.md"), "w") as f:
        f.write(md)
    if len(scores):
        scores.to_csv(os.path.join(args.out, "ranking_latest.csv"), index=False)
    lp = os.path.join(args.out, "run_log.csv")
    pd.DataFrame(LOG).to_csv(lp, mode="a", header=not os.path.exists(lp), index=False)
    print(f"\nDone. {len(allr)} letters on file, {len(scores)} companies scored. Report: {os.path.relpath(args.out, ROOT)}/LATEST.md")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise
