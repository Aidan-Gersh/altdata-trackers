"""
deals.py: the weekly restructuring (RX) + M&A deal tracker, for recruiting talking points.

WHAT IT DOES, in plain words
    1. For each deal type in deals.yaml (Chapter 11 filing, DIP loan, plan confirmed, debt
       exchange / LME, merger agreement, tender offer, take-private...), it asks the SEC's free
       full-text search for every filing from the last week that matches.
    2. For each deal it opens the press release attached to the filing and pulls out:
         - a one-line summary ("X today announced...")
         - the deal size ($ value, price per share, DIP loan size)
         - the advisors: banks, law firms, restructuring firms, claims agents, and who they
           advised ("Evercore, financial advisor to the Company")
         - for bankruptcies: the court and the case website (claims agent)
    3. It writes this week's deals to data/deals/LATEST.md, keeps every deal forever in
       data/deals/deals.csv, and keeps every advisor credit in data/deals/advisors.csv, so it
       can show which firms are busiest (a "league table").

How this differs from distress.py: distress.py finds companies STARTING to get in trouble
(cases to practice on). This finds DEALS that happened and who worked on them.

It uses no Claude credits and no API keys (just the ALTDATA_CONTACT name+email the SEC asks
for). GitHub runs it every Monday (.github/workflows/deals.yml). To run it yourself:
    python deals.py                  # normal weekly run
    python deals.py --days 30        # look back further (good for a first run)
    python deals.py --only ch11_filing,dip
"""
import argparse
import datetime as dt
import os
import re
import sys
import time
import traceback

import pandas as pd
import yaml
from bs4 import BeautifulSoup

from altdata.common import get, get_json
from distress import search, ticker_table, public_float_table, fmt_money

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "deals")
DEAL_COLS = ["accession", "cik", "company", "filed", "form", "group", "deal_types", "ticker", "exchange",
             "public_float", "liabilities", "summary", "value_usd", "per_share", "dip_usd", "court",
             "case_site", "advisors", "press_release", "first_seen"]
LISTED = {"NYSE", "Nasdaq", "NYSE American", "NYSE MKT", "CBOE", "NYSE Arca"}


# ---------------------------------------------------------------------------
# 1. Getting the press release text
# ---------------------------------------------------------------------------
def filing_files(cik, accession):
    """Names of every document in one filing (from the filing's index page)."""
    url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}/index.json"
    items = get_json(url).get("directory", {}).get("item", [])
    return [i["name"] for i in items]


EXHIBIT_NAME = re.compile(r"ex-?\d|dex\d|exh?_?\d|exhibit", re.I)


def pick_press_release(names, main_files):
    """
    The press release is almost always exhibit 99.1. Otherwise use the filing itself (the 8-K
    or schedule), never a contract exhibit (credit agreement, indenture, merger agreement).
    """
    docs = [n for n in names if n.lower().endswith((".htm", ".html", ".txt")) and "index" not in n.lower()]
    for pat in (r"ex-?99[._-]?0?1\b", r"ex-?99", r"ex99", r"99-?1"):
        m = [n for n in docs if re.search(pat, n.lower())]
        if m:
            return sorted(m)[0]
    if main_files:
        return main_files[0]
    plain = [n for n in docs if not EXHIBIT_NAME.search(n)]
    return plain[0] if plain else (docs[0] if docs else None)


def doc_text(cik, accession, fname):
    url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}/{fname}"
    html = get(url).text
    soup = BeautifulSoup(html, "lxml")
    for t in soup(["script", "style"]):
        t.decompose()
    text = soup.get_text(" ")
    return re.sub(r"\s+", " ", text).strip(), url


# ---------------------------------------------------------------------------
# 2. Reading a press release
# ---------------------------------------------------------------------------
ABBREV = ["Inc.", "Co.", "Corp.", "Ltd.", "L.P.", "L.L.C.", "LLC.", "J.P.", "J. P.", "U.S.", "N.A.",
          "Mr.", "Ms.", "No.", "St.", "Jr.", "Bros.", "Hon.", "S.A.", "N.V.", "plc.", "B.V.", "Inc .",
          "a.m.", "p.m.", "Jan.", "Feb.", "Mar.", "Apr.", "Aug.", "Sept.", "Sep.", "Oct.", "Nov.", "Dec."]


def sentences(text):
    t = text
    for a in ABBREV:
        t = t.replace(a, a.replace(".", "․"))      # hide abbreviation dots
    parts = re.split(r"(?<=[a-z0-9\)\]%\"”])[.!?]\s+(?=[A-Z“\"(])", t)
    return [p.replace("․", ".").strip() for p in parts if p.strip()]


def summary_line(sents, company):
    """The first 'X today announced...' sentence, without the dateline in front."""
    for s in sents[:40]:
        if re.search(r"WHEREAS|WITNESSETH|SECURITIES AND EXCHANGE COMMISSION|check mark|\u2610|hereby|hereto|herein", s) \
                or sum(c.isupper() for c in s) > 0.5 * max(1, sum(c.isalpha() for c in s)):
            continue
        if re.search(r"\b(announced|today|has entered|have entered|filed|agreed|commenced)\b", s, re.I) and len(s) > 60:
            s = re.sub(r"^.*?(?:--|—|–|/PRNewswire/|/ Business Wire /|/GLOBE NEWSWIRE/|\(BUSINESS WIRE\))\s*-*\s*", "", s, count=1)
            s = re.sub(r"^\s*[\-\u2010-\u2015]+\s*", "", s)
            s = re.sub(r"^(?:[A-Z][a-z]+\.? \d{1,2}, \d{4})\s*[\-\u2010-\u2015]+\s*", "", s)
            return (s[:297] + "...") if len(s) > 300 else s
    return ""


MONEY = r"\$\s?(\d[\d,]*(?:\.\d+)?)\s*(billion|million|bn|mm|B\b|M\b)"


def to_usd(num, unit):
    x = float(num.replace(",", ""))
    return x * (1e9 if unit.lower() in ("billion", "bn", "b") else 1e6)


def deal_value(sents):
    """Largest $ figure in a sentence that talks about the deal's value."""
    best = None
    for s in sents:
        if not re.search(r"\b(valu|enterprise value|equity value|consideration|purchase price|transaction|aggregate|total)\w*", s, re.I):
            continue
        if re.search(r"\b(revenue|sales|EBITDA|synerg|market cap|cash flow|dividend|buyback|repurchase)\w*", s, re.I) and \
           not re.search(r"\b(valued at|enterprise value|equity value|transaction value)", s, re.I):
            continue
        for num, unit in re.findall(MONEY, s):
            v = to_usd(num, unit)
            if best is None or v > best:
                best = v
    return best


def per_share(sents):
    for s in sents:
        m = re.search(r"\$(\d+(?:\.\d+)?)\s+(?:in cash\s+)?per share", s)
        if m and re.search(r"\b(acquire|receive|offer|merger|consideration|purchase)", s, re.I):
            cash = "all-cash" if re.search(r"all[- ]cash|in cash", s, re.I) else ""
            return f"${m.group(1)}/sh{(' ' + cash) if cash else ''}"
    return ""


def dip_size(sents):
    for s in sents:
        if re.search(r"debtor-in-possession|\bDIP\b", s):
            m = re.findall(MONEY, s)
            if m:
                return max(to_usd(n, u) for n, u in m)
    return None


def court(text):
    m = re.search(r"Bankruptcy Court for the ((?:Northern|Southern|Eastern|Western|Middle|Central|District)[\w ]*? of [A-Z][a-z]+(?: [A-Z][a-z]+)?|District of [A-Z][a-z]+(?: [A-Z][a-z]+)?)", text)
    return m.group(1) if m else ""


CASE_SITE = r"(https?://)?((?:restructuring\.ra\.kroll\.com|cases\.stretto\.com|dm\.epiq11\.com|omniagentsolutions\.com|www\.veritaglobal\.net|veritaglobal\.net|cases\.ra\.kroll\.com|www\.kccllc\.net|kccllc\.net)/?[\w\-/\.]*)"


def case_site(text):
    m = re.search(CASE_SITE, text, re.I)
    return ("https://" + m.group(2).rstrip(".")) if m else ""


ROLES = [  # (pattern in the sentence, short role name), most specific first
    (r"restructuring advis|restructuring counsel", "restructuring"),
    (r"financial advis|investment bank|lead advis|exclusive advis|placement agent|dealer manager", "financial"),
    (r"legal (?:advis|counsel)|counsel to|counsel for|serving as counsel|acting as counsel|outside counsel", "legal"),
    (r"chief restructuring officer|\bCRO\b|operational advis|interim management", "CRO/ops"),
    (r"claims (?:and noticing |and solicitation )?agent|administrative advis|noticing agent", "claims agent"),
    (r"(?:co-)?(?:local|conflicts) counsel", "legal"),
]
ADVISOR_SENT = re.compile(r"advis(?:[oe]r|ing|ed\b)|counsel|claims agent|noticing agent|investment bank|chief restructuring officer|dealer manager", re.I)
UNKNOWN_FIRM = re.compile(
    r"((?:(?:[A-Z][\w&'\-\.]*|&),? ){0,5}(?:LLP|LLC|L\.P\.|Inc\.|& Co\.|Partners|Securities|Capital|Group|PLLC|P\.A\.|P\.C\.))"
    r"\s+(?:is|are|will be|has been|have been|was|were)\s+(?:serving|acting|retained|engaged|serve|act)")


ROLE_RE = re.compile("|".join(f"(?P<r{i}>{pat})" for i, (pat, _) in enumerate(ROLES)), re.I)
VERB_RE = re.compile(r"\b(?:is|are|will be|has been|have been|was|were)\s+(?:serving|acting|retained|engaged|advising)|\badvis(?:ed|ing|es)\b", re.I)
CLIENT_RE = re.compile(r"^[^.;]{0,25}?\b(?:to|for|advising|represent(?:s|ing)?)\s+(the\s+)?([A-Z\u201c\"][\w&\.\-'\u2019 ]{1,60}?|[a-z][\w\- ]{0,30}?(?:group|committee|lenders|holders|noteholders|board)(?: of [\w\- ]{1,40}?)?)(?=[,;.)\u201d\"]| and | in | on | with | regarding |$)")


def _role_at(m):
    for i, (_, role) in enumerate(ROLES):
        if m.group(f"r{i}"):
            return role
    return "advisor"


def _client(after):
    cm = CLIENT_RE.search(after)
    if not cm:
        return ""
    c = cm.group(2).strip().strip("\u201c\u201d\"")
    if cm.group(1) or re.match(r"(?:Company|Debtors?|Issuer|Board|Special Committee|Purchaser|Buyer|Seller)\b", c):
        c = "the " + c
    return c


def advisor_credits(sents, firms):
    """
    [(firm, role, client, sentence)] from the sentences that name advisors.
    Works on the usual press-release patterns:
        "Goldman Sachs is serving as financial advisor to Acme"
        "Kirkland & Ellis is serving as legal counsel, Evercore as investment banker, ..."
        "Davis Polk and PJT Partners are advising the ad hoc group of lenders"
        "Acme's financial advisor is Lazard"
    """
    alias = sorted(((n, canon) for canon, names in firms.items() for n in names), key=lambda x: -len(x[0]))
    out, seen = [], set()
    for s in sents:
        if not ADVISOR_SENT.search(s) or len(s) > 1500:
            continue
        if re.search(r"forward-looking|safe harbor|no assurance|undue reliance", s, re.I):
            continue
        # 1. where is each firm named? (longest names first, no overlaps)
        taken, ments = [False] * len(s), []
        for n, canon in alias:
            for m in re.finditer(r"(?<![A-Za-z])" + re.escape(n) + r"(?![a-z])", s):
                if not any(taken[m.start():m.end()]):
                    ments.append((m.start(), m.end(), canon))
                    for k in range(m.start(), m.end()):
                        taken[k] = True
        for m in UNKNOWN_FIRM.finditer(s):
            nm = re.sub(r"^(?:(?:Advis[eo]rs?|Legal|Financial|Counsel|About|Transaction)\b[ :,]*)+", "", m.group(1).strip(" ,&"))
            nm = re.sub(r"^[A-Z]{2,}, (?=\w+ )", "", nm)       # "BILL, Fenwick & West LLP" -> "Fenwick & West LLP"
            st_ = m.end(1) - len(nm) - (len(m.group(1)) - len(m.group(1).rstrip(" ,&")))
            if any(taken[st_:st_ + len(nm)]) or len(nm) <= 4 or nm.startswith(("The ", "Each ", "Such ")):
                continue
            # "Goldman Sachs & Co. LLC", "Skadden, Arps, Slate, Meagher & Flom LLP": the tail of a
            # firm already found (only name words between them), not a new firm
            prev_end = max([e for _, e, _ in ments if e <= st_], default=None)
            if prev_end is not None and st_ - prev_end < 60 and not re.search(r"\b[a-z]{2,}", s[prev_end:st_]):
                continue
            ments.append((st_, st_ + len(nm), nm))
        ments.sort()
        # 2. each firm's role = first role words after it (a group of firms shares one verb),
        #    else the role words just before it ("financial advisor, Lazard")
        for i, (a, b, firm) in enumerate(ments):
            role, client = None, ""
            j = i
            while j < len(ments):
                stop = ments[j + 1][0] if j + 1 < len(ments) else len(s)
                window = s[ments[j][1]:stop]
                rm = ROLE_RE.search(window)
                vm = VERB_RE.search(window)
                if rm:
                    role = _role_at(rm)
                    client = _client(window[rm.end():])
                    break
                if vm:
                    role = "advisor"
                    client = _client(window[vm.end() - 9 if "advis" in vm.group(0).lower() else vm.end():])
                    break
                j += 1
            if role is None:
                before = s[max(0, a - 80):a]
                rms = list(ROLE_RE.finditer(before))
                role = _role_at(rms[-1]) if rms else "advisor"
            key = (firm, role, client)
            if key not in seen:
                seen.add(key)
                out.append((firm, role, client, s[:400]))
    # one credit per firm: the first specific role ("financial", "legal"...) beats a plain "advisor"
    best = {}
    for f, role, client, sent in out:
        if f not in best or (best[f][1] == "advisor" and role != "advisor"):
            best[f] = (f, role, client or (best[f][2] if f in best else ""), sent)
    return list(best.values())


# ---------------------------------------------------------------------------
# 3. Size data for ranking companies with no deal value (bankruptcies)
# ---------------------------------------------------------------------------
def liabilities_table(today):
    """cik -> total liabilities in $ from the latest balance sheet (one SEC request per quarter)."""
    out = {}
    for year in (today.year, today.year - 1):
        for q in (4, 3, 2, 1):
            try:
                data = get_json(f"https://data.sec.gov/api/xbrl/frames/us-gaap/Liabilities/USD/CY{year}Q{q}I.json", tries=1)
            except Exception:
                continue
            for d in data.get("data", []):
                out.setdefault(int(d["cik"]), d["val"])
            time.sleep(0.2)
    return out


# ---------------------------------------------------------------------------
# 4. The weekly run
# ---------------------------------------------------------------------------
def run(days=None, only=None):
    with open(os.path.join(ROOT, "deals.yaml")) as f:
        cfg = yaml.safe_load(f)
    st = cfg.get("settings", {})
    firms = cfg.get("advisor_firms", {})
    days = days or st.get("days_back", 8)
    today = dt.date.today()
    start = (today - dt.timedelta(days=days)).isoformat()
    end = today.isoformat()
    types = [t for t in cfg["deal_types"] if not only or t["id"] in only]
    tmeta = {t["id"]: t for t in cfg["deal_types"]}
    os.makedirs(os.path.join(OUT, "reports"), exist_ok=True)
    status = []

    # --- search every deal type ---
    frames = []
    for t in types:
        try:
            df, total = search(t["query"], t["forms"], start, end, st.get("max_hits_per_type", 300))
            n_raw = len(df)
            if len(df) and t.get("items"):
                want = set(t["items"])
                df = df[df["items"].apply(lambda s: bool(want & set(str(s).split(","))))]
            if len(df):
                df = df[~df["form"].str.endswith("/A")]
                # Loan agreements (EX-10), indentures (EX-4), charters (EX-3) and underwriting /
                # merger agreements (EX-1, EX-2) are full of boilerplate like "debtor-in-possession"
                # and "exchange offer", so a hit there says nothing. Keep the filing itself and
                # press releases (EX-99).
                if not t.get("include_contracts"):
                    df = df[~df["doc_type"].str.match(r"EX-(10|4|3|2|1)\b")]
            if len(df):
                hit_files = df[~df["exhibit"]].groupby("accession")["file"].apply(list).to_dict()
                df = df.sort_values("exhibit").drop_duplicates("accession").copy()
                df["hit_files"] = df["accession"].map(lambda a: hit_files.get(a, []))
                df.insert(0, "deal_type", t["id"])
                frames.append(df)
            note = f"{len(df)} filings ({total} raw search hits" + (f", {n_raw} fetched)" if total > n_raw else ")")
            if total > n_raw:
                note += " CAPPED: raise max_hits_per_type"
            status.append((t["id"], "PASS", note))
            print(f"[PASS] {t['id']}: {note}")
        except Exception as e:
            status.append((t["id"], "FAIL", f"{type(e).__name__}: {e}"[:200]))
            print(f"[FAIL] {t['id']}: {e}")
            traceback.print_exc()
        time.sleep(0.4)

    cols = ["deal_type", "accession", "cik", "company", "form", "filed", "items", "file", "url", "hit_files"]
    hits = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=cols)
    hits = hits[~hits["company"].str.contains(r"\bAcquisition (?:Corp|Co\b|Company|Inc|Ltd)", case=False, regex=True)]

    # --- skip filings already reported in an earlier week ---
    hist_path = os.path.join(OUT, "deals.csv")
    hist = pd.read_csv(hist_path, dtype={"accession": str}) if os.path.exists(hist_path) else pd.DataFrame()
    if len(hist):
        hits = hits[~hits["accession"].isin(set(hist["accession"]))]

    # --- company facts ---
    for name, fn, arg in (("ticker lookup", ticker_table, None), ("public float lookup", public_float_table, today),
                          ("liabilities lookup", liabilities_table, today)):
        try:
            val = fn(arg) if arg else fn()
            status.append((name, "PASS", f"{len(val)} companies"))
        except Exception as e:
            val = {}
            status.append((name, "FAIL", f"{type(e).__name__}: {e}"[:200]))
        if name == "ticker lookup":
            tick = val
        elif name == "public float lookup":
            floats = val
        else:
            liabs = val

    # --- one deal per filing: open its press release ---
    by_acc = []
    for acc, g in hits.groupby("accession"):
        g = g.sort_values("deal_type", key=lambda s: s.map(lambda x: -tmeta[x].get("rank", 1)))
        by_acc.append((acc, g))
    by_acc.sort(key=lambda x: (-max(tmeta[d].get("rank", 1) for d in x[1]["deal_type"]),
                               -(liabs.get(int(x[1]["cik"].iloc[0])) or floats.get(int(x[1]["cik"].iloc[0])) or 0)))
    limit = st.get("max_press_releases", 160)
    deals, credits, opened, failed = [], [], 0, 0
    for acc, g in by_acc:
        r = g.iloc[0]
        cik = int(r["cik"])
        types_here = list(dict.fromkeys(g["deal_type"]))
        group = tmeta[types_here[0]]["group"]
        d = {
            "accession": acc, "cik": cik, "company": r["company"], "filed": str(r["filed"])[:10],
            "form": r["form"], "group": group, "deal_types": ",".join(types_here),
            "ticker": tick.get(cik, ("", ""))[0], "exchange": tick.get(cik, ("", ""))[1],
            "public_float": floats.get(cik), "liabilities": liabs.get(cik),
            "summary": "", "value_usd": None, "per_share": "", "dip_usd": None, "court": "",
            "case_site": "", "advisors": "", "press_release": r["url"], "first_seen": end,
        }
        if opened < limit:
            try:
                hit_files = [f for f in (r.get("hit_files") or []) if isinstance(f, str)]
                fname = pick_press_release(filing_files(cik, acc), hit_files)
                time.sleep(0.12)
                text, url = doc_text(cik, acc, fname)
                time.sleep(0.12)
                opened += 1
                sents = sentences(text)
                low = text.lower()
                # e.g. an 8-K that mentions "exchange offer" only in passing: drop that label
                types_here = [t for t in types_here
                              if not tmeta[t].get("must_mention") or any(m.lower() in low for m in tmeta[t]["must_mention"])]
                if not types_here:
                    continue
                group = tmeta[types_here[0]]["group"]
                d.update({
                    "deal_types": ",".join(types_here), "group": group,
                    "press_release": url, "summary": summary_line(sents, r["company"]),
                    "value_usd": deal_value(sents), "per_share": per_share(sents),
                    "dip_usd": dip_size(sents) if group == "rx" else None,
                    "court": court(text) if group == "rx" else "",
                    "case_site": case_site(text) if group == "rx" else "",
                })
                cr = advisor_credits(sents, firms)
                d["advisors"] = "; ".join(f"{f} ({role}{', to ' + c if c else ''})" for f, role, c, _ in cr)
                for f, role, c, s in cr:
                    credits.append({"date": d["filed"], "firm": f, "role": role, "client": c, "group": group,
                                    "company": d["company"], "deal_types": d["deal_types"], "accession": acc,
                                    "sentence": s})
            except Exception as e:
                failed += 1
                print(f"  could not read press release for {r['company']} ({acc}): {e}")
        deals.append(d)
    status.append(("press releases", "PASS" if opened or not by_acc else "FAIL",
                   f"opened {opened}, failed {failed}, skipped (limit) {max(0, len(by_acc) - opened - failed)}"))
    print(f"Opened {opened} press releases ({failed} failed).")

    deals_df = pd.DataFrame(deals, columns=DEAL_COLS)
    # the same merger shows up twice (buyer and target both file): keep the bigger company's copy
    if len(deals_df):
        deals_df["dupe_key"] = deals_df["summary"].str.lower().str.replace(r"[^a-z0-9]", "", regex=True).str[:140]
        deals_df["size_sort"] = deals_df[["public_float", "liabilities"]].max(axis=1).fillna(0)
        blank = deals_df["dupe_key"].eq("")
        deals_df = pd.concat([deals_df[blank],
                              deals_df[~blank].sort_values("size_sort", ascending=False).drop_duplicates("dupe_key")])
        deals_df = deals_df.drop(columns=["dupe_key", "size_sort"])

    merged = pd.concat([hist, deals_df], ignore_index=True) if len(hist) else deals_df
    merged.to_csv(hist_path, index=False)
    adv_path = os.path.join(OUT, "advisors.csv")
    cred_df = pd.DataFrame(credits)
    if len(deals_df) and len(cred_df):
        cred_df = cred_df[cred_df["accession"].isin(set(deals_df["accession"]))]
    if os.path.exists(adv_path):
        cred_df = pd.concat([pd.read_csv(adv_path, dtype={"accession": str}), cred_df], ignore_index=True)
    cred_df.to_csv(adv_path, index=False)

    # distress-watch cross reference
    distress_first = {}
    dp = os.path.join(ROOT, "data", "distress", "signals.csv")
    if os.path.exists(dp):
        try:
            ds = pd.read_csv(dp)
            distress_first = ds.groupby("cik")["first_seen"].min().to_dict()
        except Exception:
            pass

    md = report(deals_df, cred_df, tmeta, status, start, end, st, distress_first)
    for p in (os.path.join(OUT, "LATEST.md"), os.path.join(OUT, "reports", f"{end}.md")):
        with open(p, "w") as f:
            f.write(md)
    with open(os.path.join(OUT, "run_log.csv"), "a") as f:
        if f.tell() == 0:
            f.write("run_date,check,status,note\n")
        for s, ok, note in status:
            f.write(f"{end},{s},{ok},\"{note.replace(chr(34), chr(39))}\"\n")
    print(f"\n{len(deals_df)} deals. Report: data/deals/LATEST.md")
    return deals_df, status


# ---------------------------------------------------------------------------
# 5. The report
# ---------------------------------------------------------------------------
def _cell(s, n=None):
    s = "" if s is None or (isinstance(s, float) and pd.isna(s)) else str(s)
    s = s.replace("|", "/").replace("\n", " ")
    return (s[: n - 3] + "...") if n and len(s) > n else s


def _short_advisors(adv, n=4):
    if not isinstance(adv, str) or not adv:
        return "_not named_"
    parts = adv.split("; ")
    return "; ".join(parts[:n]) + (f" (+{len(parts) - n} more)" if len(parts) > n else "")


def _labels(types, tmeta):
    return ", ".join(tmeta[t]["label"] for t in str(types).split(",") if t in tmeta)


def report(df, credits, tmeta, status, start, end, st, distress_first):
    big = st.get("big_ma_usd", 1e9)
    L = [f"# Deal tracker (restructuring + M&A): {end}", "",
         f"Deals announced in SEC filings from {start} to {end}: bankruptcies, DIP loans, debt "
         "exchanges and other liability management, plus mergers, tender offers and take-privates. "
         "Advisors come from each deal's press release. Use these as live-deal talking points "
         "for interviews (see the template at the bottom).", ""]
    rx = df[df["group"] == "rx"].copy() if len(df) else df
    ma = df[df["group"] == "ma"].copy() if len(df) else df

    # ---- RX ----
    L += ["## Restructuring deals this week", "",
          "Bankruptcies, plan confirmations and support agreements first, then DIP loans and "
          "liability management, then debt exchanges; biggest first within each (by total "
          "liabilities on the last balance sheet). Advisors are who the press release named, with "
          "who they worked for.", ""]
    if len(rx):
        rx["rank"] = rx["deal_types"].map(lambda s: max(tmeta[t].get("rank", 1) for t in s.split(",")))
        rx["size"] = rx["liabilities"].fillna(0)
        # one row per company: newest filing first, all its deal labels combined
        rx = rx.sort_values("filed", ascending=False)
        combined = rx.groupby("cik")["deal_types"].apply(lambda s: ",".join(dict.fromkeys(",".join(s).split(","))))
        rx = rx.drop_duplicates("cik").copy()
        rx["deal_types"] = rx["cik"].map(combined)
        rx["rank"] = rx["deal_types"].map(lambda s: max(tmeta[t].get("rank", 1) for t in s.split(",")))
        # bankruptcies, confirmations and RSAs first, then DIPs/LMEs, then exchanges; big first
        rx = rx.sort_values(["rank", "size"], ascending=False)
        L += ["| Company | Ticker | What happened | Liabilities | DIP | Advisors | Filing |",
              "|---|---|---|---|---|---|---|"]
        for _, r in rx.head(40).iterrows():
            tk = r["ticker"] if isinstance(r["ticker"], str) and r["ticker"] else "private / debt only"
            flag = f" (on distress watch since {distress_first[int(r['cik'])]})" if int(r["cik"]) in distress_first else ""
            L.append(f"| {_cell(r['company'])}{flag} | {tk} | {_labels(r['deal_types'], tmeta)} | "
                     f"{fmt_money(r['liabilities'])} | {fmt_money(r['dip_usd']) if r['dip_usd'] else ''} | "
                     f"{_cell(_short_advisors(r['advisors']))} | [{r['form']} {r['filed']}]({r['press_release']}) |")
        if len(rx) > 40:
            L.append(f"\n_{len(rx) - 40} more in data/deals/deals.csv._")
    else:
        L.append("_None this week._")
    L.append("")

    # ---- M&A ----
    L += [f"## Big M&A this week ({fmt_money(big)}+)", "",
          "Value is the biggest deal figure in the press release (usually enterprise or equity "
          "value), so double-check it before quoting it.", ""]
    if len(ma):
        ma["value"] = ma["value_usd"].fillna(0)
        bigs = ma[ma["value"] >= big].sort_values("value", ascending=False)
        rest = ma[ma["value"] < big].copy()
        rest["sz"] = rest[["public_float"]].max(axis=1).fillna(0)
        rest = rest.sort_values(["value", "sz"], ascending=False)
    else:
        bigs = rest = ma
    if len(bigs):
        L += ["| Deal | Value | Price | Type | Advisors | Filing |", "|---|---|---|---|---|---|"]
        for _, r in bigs.iterrows():
            L.append(f"| {_cell(r['summary'] or r['company'], 220)} | {fmt_money(r['value_usd'])} | "
                     f"{_cell(r['per_share'])} | {_labels(r['deal_types'], tmeta)} | "
                     f"{_cell(_short_advisors(r['advisors']))} | [{r['company']} {r['form']}]({r['press_release']}) |")
    else:
        L.append("_None this week._")
    L.append("")

    # ---- deal notes (detail) ----
    L += ["## Deal notes", "",
          "The one-line story, court and case website for each restructuring and big M&A deal.", ""]
    for _, r in pd.concat([rx.head(25) if len(rx) else rx, bigs]).iterrows():
        L.append(f"**{r['company']}** ({_labels(r['deal_types'], tmeta)}, filed {r['filed']})")
        if r["summary"]:
            L.append(f"- {_cell(r['summary'])}")
        if isinstance(r.get("court"), str) and r["court"]:
            L.append(f"- Court: {r['court']}" + (f". Case website: {r['case_site']}" if r.get("case_site") else ""))
        if isinstance(r["advisors"], str) and r["advisors"]:
            L.append(f"- Advisors: {_cell(r['advisors'])}")
        L.append(f"- [Press release / filing]({r['press_release']})")
        L.append("")

    # ---- smaller M&A ----
    L += ["## Smaller M&A (or value not stated)", ""]
    if len(rest):
        L += ["| Company | Ticker | Type | Value | Summary | Filing |", "|---|---|---|---|---|---|"]
        for _, r in rest.head(30).iterrows():
            L.append(f"| {_cell(r['company'])} | {_cell(r['ticker'])} | {_labels(r['deal_types'], tmeta)} | "
                     f"{fmt_money(r['value_usd']) if r['value_usd'] else 'n/a'} | {_cell(r['summary'], 160)} | "
                     f"[{r['form']} {r['filed']}]({r['press_release']}) |")
        if len(rest) > 30:
            L.append(f"\n_{len(rest) - 30} more in data/deals/deals.csv._")
    else:
        L.append("_None this week._")
    L.append("")

    # ---- league table ----
    L += ["## Busiest advisors (last 90 days)", "",
          "Count of deals each firm was named on, from data/deals/advisors.csv. Useful for \"why "
          "this firm?\" and for knowing which banks are leading RX right now.", ""]
    if len(credits):
        c = credits.copy()
        c["date"] = pd.to_datetime(c["date"], errors="coerce")
        c = c[c["date"] >= pd.Timestamp(end) - pd.Timedelta(days=90)]
        for grp, title in (("rx", "Restructuring"), ("ma", "M&A")):
            g = c[c["group"] == grp]
            if not len(g):
                continue
            top = (g.drop_duplicates(["firm", "accession"]).groupby("firm")
                   .agg(deals=("accession", "nunique"), roles=("role", lambda s: ", ".join(sorted(set(s)))),
                        recent=("company", lambda s: ", ".join(list(dict.fromkeys(s))[:3])))
                   .sort_values("deals", ascending=False).head(12))
            L += [f"**{title}**", "", "| Firm | Deals | Roles | Recent deals |", "|---|---|---|---|"]
            for firm, r in top.iterrows():
                L.append(f"| {_cell(firm)} | {r['deals']} | {r['roles']} | {_cell(r['recent'], 120)} |")
            L.append("")
    else:
        L += ["_No advisors found yet._", ""]

    L += ["## Turning a deal into an interview talking point", "",
          "1. **What happened, in one sentence:** who, what, how big, who advised.",
          "2. **Why:** for RX, what broke (maturity wall, falling EBITDA, a lost customer, too "
          "much LBO debt?). For M&A, the strategic logic and the premium.",
          "3. **The structure:** for RX, who provides the DIP, who ends up owning the company, "
          "was it in or out of court and why. For M&A, cash vs. stock, financing, regulatory risk.",
          "4. **Your view:** would you have done it? What could go wrong? Which class or "
          "shareholder got the best deal?",
          "5. Ask Claude to pull the full story from the filing links above (or run the "
          "restructuring-analysis skill on a bankruptcy).", ""]

    L += ["## Run status", "", "| Check | Status | Note |", "|---|---|---|"]
    for s, ok, note in status:
        L.append(f"| {s} | {ok} | {_cell(note)} |")
    L.append("")
    return "\n".join(L)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--days", type=int, help="how many days back to search (default from yaml)")
    ap.add_argument("--only", help="comma-separated deal type ids, e.g. ch11_filing,dip")
    a = ap.parse_args()
    deals, status = run(a.days, set(a.only.split(",")) if a.only else None)
    searches = [ok for s, ok, _ in status if s in {"ch11_filing", "plan_confirmed", "dip", "rsa", "debt_exchange",
                                                    "lme_terms", "merger_agreement", "tender_offer", "going_private"}]
    if searches and all(ok == "FAIL" for ok in searches):
        sys.exit(1)
