"""
lme_watch.py: the LME (liability management exercise) tracker.

WHAT IT DOES, in plain words
    An LME is an out-of-court debt deal by a stressed company that helps SOME lenders at the
    expense of OTHERS: an uptier (a lender group swaps into new debt that ranks ahead of everyone
    left behind), a drop-down (valuable assets move to a subsidiary the old lenders have no claim
    on, and new debt is raised against them), a double-dip (new debt gets two claims on the same
    company), and their cousins (pari plus, distressed exchanges, amend-and-extend). LME.md is
    the full primer, written for interviews.

    Every weekday this script:
      1. searches the full text of SEC filings (8-Ks and SC TO-I exchange offers) for LME words
         like "uptier", "super-priority", "first-out / second-out", "drop-down", "exchange offer
         + consent solicitation", "double-dip", "non-pro rata";
      2. opens each filing, LABELS it by LME type from the words used, keeps the 1-2 sentences
         that prove it, and drops healthy-company noise (plain cash tenders, A/B registered
         exchanges, employee option swaps);
      3. reads Google News for the same words, plus rating agencies calling an LME a default
         ("selective default", "restricted default", "limited default"): these catch the private,
         sponsor-owned companies that do most LMEs and never file with the SEC;
      4. keeps every event forever in data/lme/events.csv and writes data/lme/LATEST.md:
         this week's LMEs with a plain-English "what happened / who wins / interview angle",
         rating-agency default calls, a running scoreboard, and "LME then Chapter 11" (companies
         whose LME didn't fix the problem, the classic "Chapter 22" setup).
    The restructuring war room (warroom.py) reads events.csv: an LME company becomes a case and
    its case file gets an "LME history" section.

OUTPUT (data/lme/)
    LATEST.md      this week's report (also in the Monday digest email)
    reports/       every past report
    events.csv     every LME event ever found (open in Excel)
    run_log.csv    which searches worked each run

No Claude credits and no API keys (just the ALTDATA_CONTACT name+email the SEC asks for).
GitHub runs it every weekday (.github/workflows/lme.yml). Settings in lme.yaml. To run it yourself:
    python lme_watch.py                # normal run
    python lme_watch.py --days 60      # look further back (good for a first run)
    python lme_watch.py --dry-run      # print the report, save nothing
"""
import argparse
import datetime as dt
import os
import re
import sys
import time
import traceback
from email.utils import parsedate_to_datetime

import pandas as pd
import requests
import yaml
from bs4 import BeautifulSoup

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "lme")
TODAY = dt.datetime.now(dt.timezone.utc).date()
COLS = ["key", "date", "company", "ticker", "cik", "source", "types", "primary", "confidence", "size_usd",
        "evidence", "title", "url", "first_seen"]

# ---------------------------------------------------------------------------
# 1. The LME types: how to spot each one, and what it means (used here and by the war room)
# ---------------------------------------------------------------------------
# Each pattern is (words to look for, points). A type needs 2+ points to count, so one stray
# boilerplate word ("Unrestricted Subsidiary" is defined in every credit agreement) is not enough.
# Ties go to the earlier, more aggressive type.
TYPES = {
    "uptier": {
        "label": "Uptier (priming exchange)",
        "patterns": [(r"up-?tier", 3), (r"non-?pro[- ]?rata (?:exchange|transaction|uptier|purchase)", 3),
                     (r"super[- ]?priority (?!administrative)(?:term loans?|notes|debt|first lien|tranche|facility|exchange)", 2),
                     (r"\bfirst[- ]out\b", 1), (r"\bsecond[- ]out\b", 1), (r"\bthird[- ]out\b", 1),
                     (r"\bpriming (?:lien|facility|debt|loans?|transaction|exchange)|\bprimed (?:lenders|creditors|debt)", 2),
                     (r"exchange\w*\b.{0,120}\b(?:second|third)[- ]out", 2),
                     (r"(?:existing|old) (?:term )?loans?\b.{0,80}\bexchange\w*\b.{0,80}\bnew\b.{0,60}(?:first|1st)[- ]lien", 2),
                     (r"(?:new money|new-money)\b.{0,80}(?:first[- ]out|super[- ]?priority|first lien)", 1)],
        "what": "A majority lender group swaps its loans for NEW debt that ranks ahead of everyone else, usually with new money on top. "
                "Lenders left out of the deal drop down the line: same claim on paper, worse place in the recovery waterfall.",
        "angle": "Who was in the majority group, and who got primed? What vote did the credit agreement need to subordinate liens "
                 "(simple majority vs. every affected lender)? Compare to Serta (company lost) and Mitel (company won).",
    },
    "dropdown": {
        "label": "Drop-down (asset transfer)",
        "patterns": [(r"drop[- ]?down (?:transaction|financing|of|exchange|structure)", 3),
                     (r"(?:transfer|contribut|mov)\w*\b.{0,100}(?:intellectual property|trademarks|brands?|\bIP\b|assets)\b.{0,80}\bunrestricted subsidiar", 3),
                     (r"designat\w*\b.{0,60}\bas (?:an )?unrestricted subsidiar", 2),
                     (r"non-?guarantor (?:restricted )?subsidiar\w*\b.{0,100}(?:incur|issu|borrow|new)", 1)],
        "what": "Valuable assets (brands, IP, a profitable division) move to a subsidiary that the existing lenders have no claim on, "
                "and new debt is raised against them. Old lenders keep their claim but lose the collateral.",
        "angle": "Which basket in the credit agreement allowed the transfer (investment capacity, unrestricted sub designation)? "
                 "How much value left the box? Compare to J.Crew (IP), PetSmart/Chewy (shares), and the 'blocker' clauses lenders now demand.",
    },
    "double_dip": {
        "label": "Double-dip",
        "patterns": [(r"double[- ]dip", 3), (r"pari[- ]plus", 3),
                     (r"intercompany (?:loan|note)\b.{0,150}(?:pledg|guarant|collateral)", 2),
                     (r"(?:pledg|guarant)\w*\b.{0,150}intercompany (?:loan|note)", 2)],
        "what": "New debt is issued by a subsidiary that lends the cash on to the parent (an intercompany loan) and is also guaranteed "
                "by the parent. In a bankruptcy the new lenders claim twice: on the guarantee and, through the pledged intercompany loan, "
                "again. 'Pari plus' is a similar trick with an extra claim on a subsidiary.",
        "angle": "How do the two claims change recovery vs. existing lenders who only have one? Could a court collapse it "
                 "(substantive consolidation, recharacterization)? Example: Trinseo (2023); LATAM's double-dip was upheld in 2022.",
    },
    "exchange": {
        "label": "Distressed exchange",
        "patterns": [(r"exchange offers?\b", 1), (r"exit consents?", 2), (r"consent solicitations?", 1),
                     (r"privately negotiated exchange", 2), (r"(?:at|for) a discount to (?:par|face)|below par|discount to par", 2),
                     (r"(?:eliminat|strip|remov)\w*\b.{0,60}(?:restrictive )?covenants", 1),
                     (r"in exchange for\b.{0,80}\bnew\b.{0,60}(?:secured |lien )?notes", 1),
                     (r"(?:debt|notes|loans)[- ]for[- ]equity|exchange\w*\b.{0,60}\bfor\b.{0,40}(?:common stock|shares|equity)", 2),
                     (r"dutch auction", 1)],
        "what": "Bondholders swap old bonds for new ones worth less (lower face value, later maturity, or more security). "
                "Holders who don't swap are often left with bonds whose covenants were stripped by 'exit consents'.",
        "angle": "What discount to par did holders accept, and what did they get for it (security, maturity, coupon)? "
                 "Rating agencies usually call this a default ('SD' / 'RD' / '/LD') even though nothing was missed.",
    },
    "amend_extend": {
        "label": "Amend & extend",
        "patterns": [(r"amend(?:ed)?[- ]and[- ]extend(?! provisions)", 2), (r"maturity extension", 1),
                     (r"extend\w*\b.{0,30}\bmaturit", 1), (r"maturit\w*\b.{0,40}\bextended\b", 1)],
        "what": "Lenders agree to push out the maturity, usually for a higher spread, a fee or tighter terms. It buys time without "
                "a write-down. Often the first step before a real LME or Chapter 11.",
        "angle": "Does the new maturity reach past the liquidity problem, or just past the next audit? Did every lender extend, "
                 "or is there a 'stub' left on the old maturity (a springing-maturity risk)?",
    },
    "blocker": {
        "label": "Lenders add LME protection (blocker)",
        "patterns": [(r"(?:restrict|prohibit|limit|block)\w*\b.{0,100}liability management", 3),
                     (r"(?:J\.? ?Crew|Chewy|Serta|Envision|Pluralsight|Incora)[- ](?:blocker|protection|provision)", 3),
                     (r"\bLME (?:blocker|protection)", 3)],
        "what": "Lenders made the company sign new limits on future LMEs (no moving IP out, no priming without every lender's vote). "
                "Lenders only ask for this when they think an LME is possible, so it is a quiet stress signal.",
        "angle": "What did lenders give in exchange (an extension, a lower spread)? Which loophole does the blocker close: "
                 "J.Crew (IP to unrestricted subs), Chewy (guarantor release), Serta (non-pro-rata purchases)?",
    },
    "coop": {
        "label": "Lender co-op / fight",
        "patterns": [(r"co-?operation agreement", 2), (r"(?:lender|creditor|bondholder)s?'? co-?op\b|\bco-?op group", 3),
                     (r"excluded lenders", 2), (r"minority (?:lenders|holders|creditors)", 1),
                     (r"(?:sue|sues|sued|lawsuit|complaint)\b.{0,80}(?:uptier|exchange|lme|liability management|priming|lenders)", 2)],
        "what": "Lenders sign a cooperation agreement to negotiate as one block so the company can't pick off a majority for an "
                "uptier, or excluded lenders sue after being primed.",
        "angle": "A co-op is the defense against an LME: if 2/3+ of the debt is in the co-op, no non-pro-rata deal can pass. "
                 "Optimum (Altice USA) sued its own lenders' co-op on antitrust grounds in 2025-26.",
    },
    "default_call": {
        "label": "Rating agency calls it a default",
        "patterns": [(r"selective default", 3), (r"restricted default", 3), (r"limited default", 3),
                     (r"distressed (?:debt )?exchange", 3), (r"\bto '(?:SD|RD)'", 3), (r"/LD\b", 2)],
        "what": "S&P ('SD', selective default), Fitch ('RD', restricted default) and Moody's ('/LD', limited default) treat a "
                "distressed exchange or LME as a default, then re-rate the company (often to CCC) days later.",
        "angle": "Rating agencies count most recent defaults as LMEs, not bankruptcies. Ask: did the re-rating after the 'SD' come "
                 "back higher than before? If not, the market expects a second LME or a Chapter 11.",
    },
    "other": {
        "label": "LME (type not stated)",
        "patterns": [(r"liability management (?:exercise|transaction|deal|maneuver)s?|\bLMEs?\b", 2)],
        "what": "The source calls it a liability management exercise but doesn't say which kind. Open it and work out "
                "whether lenders were primed (uptier), assets moved (drop-down) or claims doubled (double-dip).",
        "angle": "Who is in the majority group, who is excluded, and what does the company get (new money, maturity, discount)?",
    },
}
ORDER = list(TYPES)
AGGRESSIVE = {"uptier", "dropdown", "double_dip"}
for _t in TYPES.values():
    _t["rx"] = [(re.compile(p, re.I), w) for p, w in _t["patterns"]]

# Words that show the company is actually stressed (any LME needs one of these in an SEC filing).
DISTRESS = re.compile(r"(?:improve|enhance|provide|additional|address)\w*\b.{0,20}liquidity|liquidity runway|deleverag|"
                      r"reduce (?:its |our |total )?(?:debt|indebtedness|leverage)|discount to par|below par|"
                      r"restructuring (?:support|transaction|plan)|recapitali[sz]ation|going concern|forbearance|"
                      r"super[- ]?priority (?!administrative)|priming|transaction support agreement|ad hoc group|"
                      r"crossholder|near-term maturit|maturity runway|debt[- ]for[- ]equity|equitiz|payment[- ]in[- ]kind|"
                      r"selective default|restricted default|distressed", re.I)
# Healthy-company noise: registration A/B exchanges, employee option swaps, plain cash tenders, fund repurchases.
NOISE = re.compile(r"registered exchange offer|exchange offer registration|registration rights agreement|"
                   r"eligible (?:stock )?options|option exchange|offer to exchange (?:certain )?(?:outstanding )?(?:stock )?options|"
                   r"closed-end fund|interval fund|liability management authori[sz]ed person|cash tender offers? (?:to purchase|for) any and all", re.I)
# Filings from companies already in Chapter 11 describe DIP loans with the same words ("superpriority",
# "first-out"); those belong to the bankruptcy trackers, not here.
IN_COURT = re.compile(r"debtors?[- ]in[- ]possession|filed (?:voluntary )?petitions?|commenced (?:voluntary )?(?:cases|proceedings) under|"
                      r"the chapter 11 cases|prepackaged (?:chapter 11 )?plan|solicitation of votes", re.I)
MERGER_EXCHANGE = re.compile(r"(?:merger|acquisition|acquired)\b.{0,250}exchange offer|exchange offer\b.{0,250}(?:merger|acquisition|acquired)", re.I)
SOVEREIGN = re.compile(r"sovereign|republic|government|ministry|province|municipal|\bcity of\b|\bstate of\b|country|"
                       r"ethiopia|ghana|zambia|sri lanka|ukraine|argentina|venezuela|lebanon|russia|egypt|pakistan|bolivia", re.I)
CREDIT_WORDS = re.compile(r"lender|creditor|debt|loans?\b|bonds?\b|financ|default|restructur|credit|leveraged|noteholder|"
                          r"bondholder|private equity|sponsor|refinanc|recapitali|notes (?:offering|due)", re.I)
# Headline words that only ever mean an LME (so the "is this about corporate credit?" check is skipped).
STRONG_HEADLINE = re.compile(r"up-?tier|drop-?down (?:talks|deal|financing|transaction|fight|plan|lenders)|\bco-?ops?\b|"
                             r"cross-?holders?|priming|liability management|\bLMEs?\b|pari[- ]plus|"
                             r"non-pro[- ]rata|excluded lenders|distressed (?:debt )?exchange|selective default|"
                             r"restricted default|limited default", re.I)
MONEY = re.compile(r"\$\s?(\d[\d,]*(?:\.\d+)?)\s*(billion|million|bn|mm|b\b|m\b)", re.I)
# Credit agreement boilerplate: definitions ("X" means ...), tables of contents, section headings.
BOILER = re.compile(r"[\"“][^\"”]{2,80}[\"”]\s*(?:shall )?means?\b|\bARTICLE [IVX]+\b|\bSECTION \d+\.\d+|"
                    r"Page \d+|\.{5,}|Defaulting Lender|Fronting Exposure", re.I)


def classify(text):
    """-> (types in order of strength, primary type, {type: points}). Works on filings and headlines."""
    pts = {}
    for t in ORDER:
        p = sum(w for rx, w in TYPES[t]["rx"] if rx.search(text))
        if p >= 2:
            pts[t] = p
    if not pts:
        return [], "", {}
    ranked = sorted(pts, key=lambda t: (-pts[t], ORDER.index(t)))
    aggr = [t for t in ranked if t in AGGRESSIVE] or [t for t in ranked if t == "blocker"]
    primary = aggr[0] if aggr else ranked[0]
    return ranked, primary, pts


def clean_text(sents):
    """Drop definitions, tables of contents and other contract boilerplate before classifying."""
    return [s for s in sents if not BOILER.search(s) and len(s) < 1500]


def biggest_money(text):
    best = 0.0
    for n, unit in MONEY.findall(text):
        try:
            v = float(n.replace(",", ""))
        except ValueError:
            continue
        v *= 1e9 if unit.lower().startswith("b") else 1e6
        if v < 5e11:          # ignore silly numbers ($ trillions = parsing noise)
            best = max(best, v)
    return best


def fmt_money(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return ""
    if not x or x != x:
        return ""
    return f"${x / 1e9:.1f}bn" if x >= 1e9 else f"${x / 1e6:.0f}m"


def cell(s, n=200):
    s = re.sub(r"\s+", " ", str(s or "")).replace("|", "/").strip()
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


# ---------------------------------------------------------------------------
# 2. SEC filings
# ---------------------------------------------------------------------------
def evidence(sents, hits):
    """The 1-2 sentences that best show what kind of LME it is."""
    rxs = [rx for t in hits for rx, _ in TYPES[t]["rx"] if t != "default_call"]
    scored, seen = [], set()
    for i, s in enumerate(sents[:600]):
        s = re.sub(r"^.{0,120}?Exhibit 99\.\d\s*", "", s)
        if len(s) < 40 or len(s) > 1200 or s[:80] in seen:
            continue
        if sum(ch.isalpha() or ch == " " for ch in s) < 0.85 * len(s):
            continue          # encoded attachments, tables of numbers
        if re.search(r"forward-looking|WHEREAS|hereby|check mark|\u2610|not an offer to (?:sell|purchase)|"
                     r"does not constitute an offer|Securities Act of 1933", s, re.I):
            continue
        n = sum(1 for rx in rxs if rx.search(s))
        if n:
            seen.add(s[:80])
            scored.append((-n, i, s))
    scored.sort()
    pick = sorted(scored[:2], key=lambda x: x[1])
    return " … ".join(cell(s, 380) for _, _, s in pick)


def sec_events(cfg, days, status):
    from deals import filing_files, pick_press_release, doc_text, sentences
    from distress import search, ticker_table
    st = cfg.get("settings", {})
    start = (TODAY - dt.timedelta(days=days)).isoformat()
    frames = []
    for s in cfg.get("sec_searches", []):
        try:
            df, total = search(s["query"], s["forms"], start, TODAY.isoformat(), st.get("max_hits_per_search", 200))
            if len(df):
                df = df[~df["form"].astype(str).str.endswith("/A")]
                # contracts (credit agreements, indentures) always mention unrestricted subsidiaries etc.
                df = df[~df["doc_type"].astype(str).str.match(r"EX-(10|4|3|2|1)\b")]
                df = df.assign(search=s["id"])
                frames.append(df)
            status.append((f"SEC: {s['id']}", "PASS", f"{len(df)} documents ({total} raw hits)"))
        except Exception as e:
            status.append((f"SEC: {s['id']}", "FAIL", f"{type(e).__name__}: {e}"[:160]))
        time.sleep(0.4)
    if not frames:
        return []
    hits = pd.concat(frames, ignore_index=True)
    try:
        tick = ticker_table()
    except Exception:
        tick = {}
    old = load()
    seen = set(old["key"])
    out, opened = [], 0
    # most searches matched first = most LME-like filing first
    order = hits.groupby("accession")["search"].nunique().sort_values(ascending=False).index
    for acc in order:
        if f"sec:{acc}" in seen:
            continue
        if opened >= st.get("max_docs", 120):
            status.append(("SEC documents", "NOTE", f"stopped at max_docs={opened}; the rest wait for the next run"))
            break
        g = hits[hits["accession"] == acc]
        r = g.iloc[0]
        cik = int(r["cik"])
        try:
            names = filing_files(cik, acc)
            files = list(dict.fromkeys([f for f in g["file"] if isinstance(f, str)] + [pick_press_release(names, [])]))
            text, url = "", r["url"]
            for f in files[:3]:
                if not f:
                    continue
                t, _ = doc_text(cik, acc, f)
                text += " " + t
                time.sleep(0.15)
            opened += 1
        except Exception as e:
            status.append((f"open {acc}", "FAIL", f"{type(e).__name__}: {e}"[:120]))
            continue
        sents = clean_text(sentences(text))
        body = " ".join(sents)
        named = re.search(r"up-?tier|drop[- ]?down (?:transaction|financing)|double[- ]dip|pari[- ]plus", body, re.I)
        if NOISE.search(body) and not named:
            continue
        ranked, primary, pts = classify(body)
        clear_lme = named or (primary in AGGRESSIVE and pts.get(primary, 0) >= 3)
        if re.search(r"debtors?[- ]in[- ]possession", body, re.I) and not named:
            continue          # DIP loans in Chapter 11 (incl. roll-ups into "second-out") belong to the bankruptcy trackers
        if IN_COURT.search(body) and not clear_lme:
            continue          # a company in (or heading into) Chapter 11: DIP loans and plans use the same words
        # rating agency calls come from the news; in filings "distressed exchange" is risk-factor boilerplate
        ranked = [t for t in ranked if t != "default_call"]
        if not ranked:
            continue
        if primary == "default_call":
            primary = ranked[0]
        stress = len({m.group(0).lower()[:12] for m in DISTRESS.finditer(body)})
        if MERGER_EXCHANGE.search(body) and not named:
            continue          # swapping a target's bonds after a merger is not an LME
        if primary in AGGRESSIVE or primary == "blocker":
            if stress < 1 and primary != "blocker":
                continue
            conf = "high" if pts[primary] >= 3 and stress >= 1 else "medium"
        else:             # exchanges, A&Es, co-ops: need clear stress, never "high" unless very clear
            if stress < 2:
                continue
            conf = "high" if primary == "exchange" and pts[primary] >= 4 and stress >= 3 else (
                "low" if primary == "amend_extend" else "medium")
        ev = evidence(sents, ranked)
        if not ev:
            continue
        tk = tick.get(cik, ("", ""))[0] if tick else ""
        out.append({"key": f"sec:{acc}", "date": str(r["filed"])[:10], "company": r["company"], "ticker": tk,
                    "cik": str(cik), "source": f"SEC {r['form']}", "types": ",".join(ranked), "primary": primary,
                    "confidence": conf, "size_usd": biggest_money(ev) or "", "evidence": ev, "title": "", "url": url})
    status.append(("SEC documents opened", "PASS", str(opened)))
    return out


# ---------------------------------------------------------------------------
# 3. News (private companies + rating-agency default calls)
# ---------------------------------------------------------------------------
UA = "altdata-watchers/1.0 (student research; LME tracker)"
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": UA, "Accept": "application/rss+xml, application/xml, text/xml, */*"})


def gnews(q, days, engine="google"):
    """Headlines for one search, from Google News or Bing News (both free RSS feeds)."""
    if engine == "bing":
        r = SESSION.get("https://www.bing.com/news/search",
                        params={"q": q, "format": "rss", "qft": 'interval="8"'}, timeout=40)
    else:
        r = SESSION.get("https://news.google.com/rss/search",
                        params={"q": f"{q} when:{days}d", "hl": "en-US", "gl": "US", "ceid": "US:en"}, timeout=40)
    r.raise_for_status()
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
        title = cell(i.title.text if i.title else "", 400)
        outlet = cell(src.text) if src else ""
        if outlet and title.endswith(" - " + outlet):
            title = title[: -len(outlet) - 3]
        if engine == "bing" and pub and pub < (TODAY - dt.timedelta(days=days + 1)).isoformat():
            continue
        out.append({"date": pub, "title": title, "outlet": outlet, "url": (i.link.text if i.link else "").strip()})
    return out


COMPANY_PATTERNS = [
    # "Fitch Downgrades Acme Holdings to 'RD'"; "S&P cuts Acme to 'SD'"; "Moody's downgrades Acme's CFR"
    re.compile(r"(?:Fitch|Moody'?s|S&P(?: Global(?: Ratings)?)?|KBRA|DBRS(?: Morningstar)?)\s+(?:Downgrades|Lowers|Cuts|Upgrades|Affirms|"
               r"Places|Rates|Assigns|Raises|Takes)\s+(.{2,60}?)(?:'s|’s)?\s+(?:to|on|at|IDR|Ratings?|CFR|PDR|Outlook|Notes)\b", re.I),
    # "Acme lenders ...", "Acme launches uptier", "Acme's drop-down"
    re.compile(r"^(?:Exclusive:\s*|EXCLUSIVE:\s*|Update:\s*)?((?:[A-Z][\w&.'’\-]*|\d[\w&.\-]*)(?:\s+(?:[A-Z][\w&.'’\-]*|&|of|de|\([^)]{1,30}\)))*?)(?:'s|’s)?\s+"
               r"(?:lenders?|creditors?|bondholders?|noteholders?|debt|loans?|bonds?|notes|launches|agrees|completes|reaches|strikes|"
               r"inks|signs|seeks|plans|weighs|eyes|taps|kicks|files|sued|sues|faces|gets|wins|closes|announces|offers|proposes|"
               r"nears|explores|hires|pursues|clinches|secures|unveils|considers|in talks|said|says|to|noteholder|payouts?|deal|"
               r"uptier|drop-?down|double-?dip|exchange|refinanc\w*|restructur\w*|cross-?holders?|co-?ops?|ad hoc|"
               r"first[- ]lien|second[- ]lien|term loan|creditor group|lender group)\b"),
]
GENERIC = re.compile(r"^(?:the|a|an|this|these|why|how|what|when|lenders?|creditors?|private|credit|distressed|liability|"
                     r"uptier|drop-?down|double-?dip|LMEs?|more|new|top|big|wall street|investors?|bankruptcy|judge|court|"
                     r"fitch|moody'?s|s&p|exclusive|opinion|analysis|podcast|webinar|q&a|weekly|daily)\b", re.I)


def headline_company(title):
    for pat in COMPANY_PATTERNS:
        m = pat.search(title)
        if m:
            name = re.sub(r"^[\w&.]+[-\s](?:backed|owned|controlled|led)\s+", "", m.group(1).strip(" ,.-:"), flags=re.I)
            name = re.sub(r"^(?:competing|rival|embattled|troubled|struggling|distressed|beleaguered)\s+", "", name, flags=re.I)
            ws = name.split()
            if not ws or GENERIC.match(name) or len(ws) > 6 or len(name) < 3:
                continue
            return name
    return ""


def news_events(cfg, status, debug=False):
    days = cfg.get("news_days", 7)
    ignore = [i.lower() for i in cfg.get("ignore", []) or []]
    out, seen_titles = [], set()
    jobs = [(q, e) for q in cfg.get("news_queries", []) for e in cfg.get("news_engines", ["google", "bing"])]
    for q, engine in jobs:
        try:
            items = gnews(q, days, engine)
            status.append((f"{engine}: {q}", "PASS", f"{len(items)} headlines"))
        except Exception as e:
            status.append((f"{engine}: {q}", "FAIL", f"{type(e).__name__}: {e}"[:120]))
            continue
        for it in items:
            t = it["title"]
            low = t.lower()
            norm = re.sub(r"\W+", " ", low)[:80]
            if norm in seen_titles:
                continue
            if any(i in low for i in ignore) or SOVEREIGN.search(t) or not (STRONG_HEADLINE.search(t) or CREDIT_WORDS.search(t)):
                if debug:
                    print(f"  news DROP (not corporate credit): {t[:140]}", file=sys.stderr)
                seen_titles.add(norm)
                continue
            ranked, primary, found = classify(t)
            if not ranked:       # headlines are short: one clear word is enough
                for pat, typ in ((r"drop-?down", "dropdown"), (r"double-dip", "double_dip"), (r"\bco-?ops?\b|cross-?holder", "coop"), (r"\bLMEs?\b|liability management", "other"),
                                 (r"amend[- ]and[- ]extend", "amend_extend"), (r"exchange offer", "exchange")):
                    if re.search(pat, t, re.I):
                        ranked, primary = [typ], typ
                        break
            seen_titles.add(norm)
            if not ranked:
                if debug:
                    print(f"  news DROP (no LME type): {t[:140]}", file=sys.stderr)
                continue
            if debug:
                print(f"  news KEEP {primary} [{headline_company(t)}]: {t[:140]}", file=sys.stderr)
            comp = headline_company(t)
            rating = bool(re.match(r"\s*(Fitch|Moody|S&P|KBRA|DBRS)", t, re.I))
            out.append({"key": "news:" + norm, "date": it["date"], "company": comp, "ticker": "", "cik": "",
                        "source": ("rating agency" if rating else "news") + (f" ({it['outlet']})" if it["outlet"] else ""),
                        "types": ",".join(ranked), "primary": primary,
                        "confidence": "medium" if comp and (set(ranked) & (AGGRESSIVE | {"default_call"})) else "low",
                        "size_usd": biggest_money(t) or "", "evidence": "", "title": t, "url": it["url"]})
        time.sleep(0.6)
    return out


# ---------------------------------------------------------------------------
# 4. History + cross-checks with the other trackers
# ---------------------------------------------------------------------------
def load(path=None):
    path = path or os.path.join(OUT, "events.csv")
    if os.path.exists(path):
        df = pd.read_csv(path, dtype=str).fillna("")
        for c in COLS:
            if c not in df.columns:
                df[c] = ""
        return df[COLS]
    return pd.DataFrame(columns=COLS)


def merge(old, rows):
    if not rows:
        return old, []
    new = pd.DataFrame(rows)
    new["first_seen"] = TODAY.isoformat()
    for c in COLS:
        if c not in new.columns:
            new[c] = ""
    new = new[~new["key"].isin(set(old["key"]))].drop_duplicates("key")
    return pd.concat([old, new[COLS]], ignore_index=True), list(new["key"])


STEM = re.compile(r"[,.]|\b(inc|corp|corporation|llc|l\.l\.c|lp|l\.p|ltd|limited|holdings?|group|co|company|plc|"
                  r"the|international|intermediate|parent|topco|holdco|opco|usa|us|of|and|sa|s\.a|n\.v|nv)\b", re.I)


def stem(name):
    w = STEM.sub(" ", str(name).lower()).split()
    return " ".join(w[:2])


def later_bankruptcies():
    """stem -> date for companies that later filed Chapter 11 (from the deal + docket trackers)."""
    out = {}
    p = os.path.join(ROOT, "data", "deals", "deals.csv")
    if os.path.exists(p):
        d = pd.read_csv(p, dtype=str).fillna("")
        for _, r in d[d["deal_types"].str.contains("ch11_filing")].iterrows():
            out.setdefault(stem(r["company"]), r["filed"])
    p = os.path.join(ROOT, "data", "bankruptcy", "docket.csv")
    if os.path.exists(p):
        d = pd.read_csv(p, dtype=str).fillna("")
        for _, r in d[d["category"] == "new_case"].iterrows():
            nm = re.sub(r"\s+(?:and|et al).*$", "", r["case_name"], flags=re.I)
            out.setdefault(stem(nm), r["entry_date"][:10])
    return out


def warroom_cases():
    p = os.path.join(ROOT, "data", "warroom", "cases.csv")
    if not os.path.exists(p):
        return {}
    d = pd.read_csv(p, dtype=str).fillna("")
    col = "name" if "name" in d.columns else d.columns[0]
    slug = d["slug"] if "slug" in d.columns else [""] * len(d)
    return {stem(n): s for n, s in zip(d[col], slug)}


# ---------------------------------------------------------------------------
# 5. The report
# ---------------------------------------------------------------------------
def badges(types):
    return ", ".join(TYPES[t]["label"] for t in str(types).split(",") if t in TYPES)


def report(ev, new_keys, status, cfg):
    st = cfg.get("settings", {})
    since = (TODAY - dt.timedelta(days=st.get("report_days", 7))).isoformat()
    watch = [w.lower() for w in cfg.get("watch", []) or []]
    week = ev[(ev["date"] >= since) | ev["key"].isin(new_keys)].copy()
    week["company"] = week["company"].fillna("")
    maybe = week[(week["company"] != "") & (week["confidence"] == "low")]
    named = week[(week["company"] != "") & (week["confidence"] != "low")]
    unnamed = week[week["company"] == ""]
    bk = later_bankruptcies()
    wr = warroom_cases()
    L = [f"# LME tracker: {TODAY.isoformat()}", ""]
    L.append("Liability management exercises (uptiers, drop-downs, double-dips, distressed exchanges) found in SEC "
             "filings and the news in the last 7 days. These out-of-court deals are now a bigger share of corporate "
             "defaults than bankruptcies, and they are what restructuring interviewers ask about most. "
             "The primer with every type, the landmark cases and model interview answers is in `LME.md`.")
    L.append("")

    # ---- this week, one block per company
    L += ["## This week's LMEs", ""]
    if named.empty:
        L += ["No company-named LME this week. Quiet weeks are normal; check the headlines below.", ""]
    else:
        conf_rank = {"high": 0, "medium": 1, "low": 2}
        named = named.assign(_w=named["company"].str.lower().map(lambda c: 0 if any(w in c for w in watch) else 1),
                             _c=named["confidence"].map(lambda c: conf_rank.get(c, 3)),
                             _a=named["primary"].map(lambda p: 0 if p in AGGRESSIVE else 1),
                             _s=named["source"].str.startswith("SEC").map(lambda s: 0 if s else 1),
                             _stem=named["company"].map(stem))
        groups = sorted(named.groupby("_stem"), key=lambda kv: (kv[1]["_w"].min(), kv[1]["_c"].min(), kv[1]["_a"].min(), kv[1]["_s"].min()))
        for k, g in groups[:20]:
            g = g.sort_values(["_s", "_c", "date"], ascending=[True, True, False])
            top = g.iloc[0]
            types = list(dict.fromkeys(t for ts in g["types"] for t in ts.split(",") if t in TYPES))
            prims = [p for p in g["primary"] if p in TYPES]
            prim = next((p for p in prims if p in AGGRESSIVE), next((p for p in prims if p == "blocker"), prims[0] if prims else ""))
            tk = next((t for t in g["ticker"] if t), "")
            name = next((c for c in g["company"] if len(c) > 2), top["company"])
            flag = " ⭐ (your watch list)" if top["_w"] == 0 else ""
            L.append(f"### {name}{' (' + tk + ')' if tk else ''}: {TYPES[prim]['label'] if prim else 'LME'}{flag}")
            L.append("")
            size = next((fmt_money(s) for s in g["size_usd"] if fmt_money(s)), "")
            meta = [f"confidence **{top['confidence']}**", f"also: {badges(','.join(t for t in types if t != prim))}" if len(types) > 1 else "",
                    f"largest $ mentioned {size}" if size else ""]
            if k in wr:
                meta.append(f"war room case file: [here](../warroom/cases/{wr[k]}.md)" if wr[k] else "in the war room")
            if k in bk:
                meta.append(f"**filed Chapter 11 {bk[k]}**")
            L.append("- " + " · ".join(m for m in meta if m))
            for _, r in g.head(4).iterrows():
                if r["evidence"]:
                    L.append(f"- {r['date']} [{r['source']}]({r['url']}): \"{cell(r['evidence'], 520)}\"")
                else:
                    L.append(f"- {r['date']} {cell(r['source'], 50)}: [{cell(r['title'], 180)}]({r['url']})")
            if prim:
                L.append(f"- **What it is:** {TYPES[prim]['what']}")
                L.append(f"- **Interview angle:** {TYPES[prim]['angle']}")
            L.append("")

    if len(maybe):
        L += ["**Weaker signals (low confidence, check before using):** "
              + "; ".join(f"[{cell(r['company'], 40)}]({r['url']}) ({badges(r['primary'])}, {r['date']})"
                          for _, r in maybe.drop_duplicates("company").head(12).iterrows()), ""]

    # ---- rating agencies
    rat = week[week["types"].str.contains("default_call") & ~week["source"].str.startswith("SEC")]
    if len(rat):
        L += ["## Rating agencies calling an LME a default", "",
              "When S&P (SD), Fitch (RD) or Moody's (/LD) say this, a distressed exchange just closed. The new rating a few days "
              "later tells you whether the agency thinks the LME fixed the problem.", ""]
        for _, r in rat.sort_values("date", ascending=False).head(12).iterrows():
            L.append(f"- {r['date']}: [{cell(r['title'] or r['company'], 180)}]({r['url']})")
        L.append("")

    if len(unnamed):
        L += ["## Other LME headlines (no clear company name)", ""]
        for _, r in unnamed.sort_values("date", ascending=False).head(12).iterrows():
            L.append(f"- {r['date']} · {badges(r['primary'])}: [{cell(r['title'], 170)}]({r['url']})")
        L.append("")

    # ---- LME then Chapter 11
    lookback = (TODAY - dt.timedelta(days=730)).isoformat()
    prior = ev[(ev["company"] != "") & (ev["date"] >= lookback)].copy()
    prior["_stem"] = prior["company"].map(stem)
    failed = []
    for k, g in prior.groupby("_stem"):
        if k in bk and g["date"].min() and g["date"].min() <= bk[k]:
            failed.append((g["company"].iloc[0], g["date"].min(), bk[k], g["primary"].iloc[0]))
    if failed:
        L += ["## LME first, Chapter 11 later (the LME didn't fix it)", "",
              "A company that does an LME and still files is the classic 'Chapter 22'. Interview point: an LME buys time but "
              "rarely cuts enough debt, so ask whether the runway it bought reaches past the real problem.", "",
              "| Company | First LME seen | Chapter 11 | LME type |", "|---|---|---|---|"]
        for n, a, b, t in sorted(failed, key=lambda x: x[2], reverse=True)[:15]:
            L.append(f"| {cell(n, 50)} | {a} | {b} | {TYPES.get(t, {}).get('label', t)} |")
        L.append("")

    # ---- scoreboard
    sb_since = (TODAY - dt.timedelta(days=st.get("scoreboard_days", 120))).isoformat()
    sb = ev[(ev["date"] >= sb_since) & (ev["company"] != "") & (ev["confidence"] != "low")].copy()
    if len(sb):
        sb["_stem"] = sb["company"].map(stem)
        firstp = sb.sort_values("date").groupby("_stem")["primary"].first()
        L += [f"## Scoreboard: last {st.get('scoreboard_days', 120)} days", "",
              "| LME type | Companies | Examples |", "|---|---|---|"]
        for t in ORDER:
            names = [sb[sb["_stem"] == k]["company"].iloc[0] for k, p in firstp.items() if p == t]
            if names:
                L.append(f"| {TYPES[t]['label']} | {len(names)} | {cell(', '.join(names[:6]), 160)} |")
        repeat = [(k, g) for k, g in sb.groupby("_stem") if g["date"].nunique() >= 3]
        if repeat:
            L.append("")
            L.append("Busiest names (3+ dates with LME news, a fight is likely): "
                     + ", ".join(g["company"].iloc[0] for _, g in sorted(repeat, key=lambda kv: -kv[1]["date"].nunique())[:8]) + ".")
        L.append("")

    # ---- cheat sheet
    L += ["## 30-second cheat sheet", "",
          "| Type | In one line |", "|---|---|"]
    for t in ORDER:
        L.append(f"| {TYPES[t]['label']} | {cell(TYPES[t]['what'], 230)} |")
    L.append("")
    L += ["## How this works", "",
          "SEC full-text search (8-Ks and SC TO-I exchange offers) + Google News, every weekday. Each filing is labelled "
          "by the words it uses (see `TYPES` in lme_watch.py); confidence is high when the LME words AND stress words "
          "(liquidity, discount, super-priority, ad hoc group...) both appear. Private companies only show up through "
          "headlines, so check the source before you quote it. Edit searches, watch list and ignore list in `lme.yaml`.", "",
          "Run health: " + "; ".join(f"{a}: {b}" for a, b, _ in status if b != "PASS")
          + (" (all other searches PASS)" if any(b == "PASS" for _, b, _ in status) else ""), ""]
    return "\n".join(L)


# ---------------------------------------------------------------------------
# 6. Main
# ---------------------------------------------------------------------------
def run(days=None, dry=False, no_sec=False, no_news=False, debug=False):
    with open(os.path.join(ROOT, "lme.yaml")) as f:
        cfg = yaml.safe_load(f)
    days = days or cfg.get("settings", {}).get("days_back", 10)
    status = []
    rows = []
    if not no_sec:
        try:
            rows += sec_events(cfg, days, status)
        except Exception as e:
            traceback.print_exc()
            status.append(("SEC", "FAIL", f"{type(e).__name__}: {e}"[:160]))
    if not no_news:
        try:
            rows += news_events(cfg, status, debug)
        except Exception as e:
            traceback.print_exc()
            status.append(("news", "FAIL", f"{type(e).__name__}: {e}"[:160]))
    old = load()
    ev, new_keys = merge(old, rows)
    md = report(ev, new_keys, status, cfg)
    print(md)
    for s in status:
        print(f"[{s[1]}] {s[0]}: {s[2]}", file=sys.stderr)
    if dry:
        return
    os.makedirs(os.path.join(OUT, "reports"), exist_ok=True)
    ev.sort_values(["date", "company"], ascending=[False, True]).to_csv(os.path.join(OUT, "events.csv"), index=False)
    with open(os.path.join(OUT, "LATEST.md"), "w") as f:
        f.write(md)
    with open(os.path.join(OUT, "reports", f"{TODAY.isoformat()}.md"), "w") as f:
        f.write(md)
    log = pd.DataFrame([{"run_date": TODAY.isoformat(), "check": a, "status": b, "note": c} for a, b, c in status])
    p = os.path.join(OUT, "run_log.csv")
    log.to_csv(p, mode="a", header=not os.path.exists(p), index=False)
    print(f"\n{len(new_keys)} new LME events; {len(ev)} in history.", file=sys.stderr)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="LME (liability management exercise) tracker")
    ap.add_argument("--days", type=int, help="SEC look-back in days (default from lme.yaml)")
    ap.add_argument("--dry-run", action="store_true", help="print the report, save nothing")
    ap.add_argument("--no-sec", action="store_true")
    ap.add_argument("--no-news", action="store_true")
    ap.add_argument("--debug", action="store_true", help="list every headline kept or dropped, and why")
    a = ap.parse_args()
    run(a.days, a.dry_run, a.no_sec, a.no_news, a.debug)
