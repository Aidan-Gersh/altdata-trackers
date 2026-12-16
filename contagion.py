"""
contagion.py: the DISTRESS CONTAGION MAP. Who else gets hurt (or helped) when a company is in trouble?

WHAT IT DOES (plain English)
    Your credit trackers already find companies in trouble: the war room (Chapter 11, RSAs, LMEs),
    the SEC distress-language watch, the LME tracker, distressed bonds and rating downgrades.
    This script asks the next question a restructuring banker or a hedge fund asks:
        "Which OTHER public companies depend on this one?"

    Companies must say in their 10-K / 10-Q when one customer is a big part of their sales, who
    their big tenants are (landlords / REITs), which companies they lent money to (BDCs list every
    loan), who supplies them, and who they compete with. So for each distressed name it:
      1. asks SEC full-text search which other companies mentioned it in a 10-K / 10-Q this year;
      2. opens those filings and reads the sentence around each mention;
      3. sorts the mention into a channel:
            Customer    the distressed company BUYS from the filer (filer's receivables at risk)
            Tenant      the distressed company RENTS from the filer (a landlord / REIT)
            Lender      the filer LENT it money or holds its securities (BDCs list every loan with
                        cost and fair value, so "marked at 77% of cost" = the lender's own haircut)
            Supplier    the distressed company SUPPLIES the filer (supply disruption)
            Competitor  the filer competes with it (a possible WINNER: share gains)
      4. pulls any "% of revenue / receivables / rent / net assets" number from the sentence,
         and flags the big ones;
      5. writes data/contagion/LATEST.md: the biggest second-order exposures, what is new this
         week, what each one means (in bankruptcy terms), and a "Why it matters" box (why.yaml).

    The output is a list of LEADS. The sentence is shown next to every row so you can see in
    two seconds whether the robot read it right (it is pattern matching, no AI).

OUTPUT (data/contagion/)
    LATEST.md       this week's map (also in the Monday digest + Pitch HQ)
    reports/        every past week
    mentions.csv    every mention ever found, with the evidence sentence (open in Excel)
    names.csv       which distressed names were checked this week and why
    done.csv        which filings were already read (so next week is fast)
    run_log.csv     what worked each run

No Claude credits and no keys (only the ALTDATA_CONTACT name+email the SEC asks for).
Runs every Monday on GitHub (.github/workflows/contagion.yml). Settings: contagion.yaml.
    python contagion.py                 normal run
    python contagion.py --names "Getty Images,Xerox"   check just these
    python contagion.py --dry-run       print the report, save nothing
"""
from __future__ import annotations

import argparse
import datetime as dt
import html as htmllib
import os
import re
import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
OUT = DATA / "contagion"
TODAY = dt.date.today()

sys.path.insert(0, str(ROOT))

# ------------------------------------------------------------------ distress stages
# weight = how bad it is for the counterparties (Chapter 11 freezes payments; a downgrade doesn't)
STAGES = {
    "ch11": ("Chapter 11", 3.0),
    "rsa": ("RSA signed (Ch 11 likely)", 2.8),
    "lme": ("LME / distressed exchange", 2.5),
    "bonds": ("Bonds trade at distressed prices", 2.0),
    "distress": ("SEC distress warnings", 1.6),
    "stressed": ("Stressed (warning signs)", 1.6),
    "downgrade": ("Rating downgrade", 1.0),
    "confirmed": ("Plan confirmed (emerging)", 0.8),
}

# bond-issuer names are SEC-abbreviated ("XEROX HLDGS CORP", "VIRGIN MEDIA FIN PLC")
BOND_JUNK = re.compile(r"\b(hldgs?|hldg|fin|fing|finl|finance|financing|funding|escrow|merger sub|issuer|"
                       r"lux|luxembourg|s ?a ?r ?l|intl|dac|co-issuer|cap|capital|sr|new|inc|corp|llc|lp|plc|"
                       r"ltd|limited|s ?a|b ?v|n ?v|co)\b\.?", re.I)
SPV_ONLY = re.compile(r"\b(escrow|merger sub|midco|bidco|topco|holdco|fing|trust|clo|cmbs|buyer|purchaser|"
                      r"acquisition\w*|parent|borrower|intermediate)\b", re.I)
ABBREV = {"bldg": "Building", "pwr": "Power", "res": "Resources", "intl": "International", "finl": "Financial",
          "comms": "Communications", "commun": "Communications", "hlth": "Health", "svcs": "Services",
          "mgmt": "Management", "inds": "Industries", "ind": "Industries", "tech": "Technologies"}
COMMON_ONE_WORD = {"apollo", "major", "community", "national", "american", "general", "united", "global",
                   "first", "western", "southern", "standard", "digital", "energy", "power", "health",
                   "phoenix", "delphi", "summit", "pioneer", "liberty", "frontier", "spirit", "atlas",
                   "chicago", "innovate", "mercury", "vision", "quantum", "reborn", "local"}

# ------------------------------------------------------------------ reading a mention
LENDER = re.compile(r"first[ -]lien|second[ -]lien|1st lien|2nd lien|term loan|unitranche|delayed draw|"
                    r"senior secured (?:loan|note|term)|\bS ?\+ ?\d|SOFR ?\+|non-?accrual|portfolio compan|"
                    r"\bat fair value\b|% of net assets|unrealized (?:appreciation|depreciation)|"
                    r"(?:our|its) investments? in|preferred (?:instrument|stock|units|equity)|shares of (?:class \w+ )?"
                    r"common stock of|equity (?:method|interest) in|warrants? (?:to purchase|in|of)", re.I)
TENANT = re.compile(r"\btenants?\b|\blessees?\b|\bleased? (?:to|by)\b|\bbase rent\b|annuali[sz]ed (?:base )?rent|"
                    r"\bABR\b|rentable square feet|\banchor\b|\bsublease", re.I)
COMPETITOR = re.compile(r"compete[sd]? (?:directly |primarily |principally )?(?:with|against)|"
                        r"competitors?,? (?:include|including|such as|are)|(?:primary|principal|main|major|key) "
                        r"competitors|competition from|compete(?:s)? in .{0,40} with|competitors like", re.I)
SUPPLIER = re.compile(r"\bsuppliers?\b|\bvendors?\b|supplied by|sole[- ]source|single[- ]source|"
                      r"purchase[sd]? (?:\w+ ){0,4}from|manufactur\w* (?:\w+ ){0,3}for us|"
                      r"supply agreement|we (?:buy|source|obtain) ", re.I)
CUSTOMER = re.compile(r"\bcustomers?\b|\bclients?\b|accounted for|of (?:our )?(?:total |net |consolidated )*"
                      r"(?:revenues?|sales)|receivables?|sales to|sold to|purchase[sd]? (?:\w+ ){0,3}from us|"
                      r"\boff-?take|distribution agreement|client roster", re.I)
BIG_WORDS = re.compile(r"\b(?:largest|significant|major|principal|key|top (?:five|ten|three|\d+)|single largest)"
                       r"(?: \w+){0,2} (?:customers?|clients?|tenants?|lessees?|purchasers?)\b|concentration of credit risk|"
                       r"concentration risk", re.I)
# sentences that mention a company only because of someone's career, or because it is the filer's own subsidiary
NOISE = re.compile(r"\b(?:served|serves|serving|worked|has held|held) (?:as|on|in|at)\b|vice president|chief \w+ officer|"
                   r"board of directors|\bdirector of\b|managing director|prior to (?:joining|that)|\bhis career\b|"
                   r"\bher career\b|\bemployed (?:by|at)\b|our (?:wholly[- ]owned )?subsidiar|unsecured guarantees of|"
                   r"committees?\b.{0,40}\b(?:of|at)\b", re.I)
CORP_WORDS = r"(?:,?\s+(?:inc|corp|corporation|holdings?|group|ltd|limited|llc|l\.?p|co|company|plc|s\.?a|n\.?v)\b)"
PCT = re.compile(r"(?<![\d.])(\d{1,2}(?:\.\d+)?|100)\s?(?:%|percent)(?!\s*(?:senior|notes|secured|convertible|"
                 r"term|interest|coupon|cumulative|preferred|fixed|floating|of the (?:outstanding|aggregate)))", re.I)
MEASURE = [("net assets", re.compile(r"net assets|total investments|of the portfolio", re.I)),
           ("receivables", re.compile(r"receivable", re.I)),
           ("rent", re.compile(r"\brent|\bABR\b|lease revenue|rental (?:income|revenue)", re.I)),
           ("revenue", re.compile(r"revenues?|net sales|total sales|of sales|sales\b", re.I))]

CHANNEL_ORDER = ["Lender", "Tenant", "Competitor", "Supplier", "Customer"]
CHANNEL_RX = {"Lender": LENDER, "Tenant": TENANT, "Competitor": COMPETITOR, "Supplier": SUPPLIER,
              "Customer": CUSTOMER}

# what each channel means, in and out of court (the "so what" column)
MEANS = {
    ("Customer", True): "Its unpaid bills become unsecured claims (often cents on the dollar) unless it wins "
                        "'critical vendor' status; goods shipped in the 20 days before filing get priority "
                        "(503(b)(9)). Watch for a bad-debt charge and lost volume from closures.",
    ("Customer", False): "Slower payment (watch DSO), price cuts or lost orders come first; a filing would "
                         "freeze its receivable. Check for credit insurance or a 2nd big customer.",
    ("Tenant", True): "The debtor can reject leases (s.365); the landlord's claim is capped at the greater of "
                      "1 year or 15% of the remaining term, max 3 years of rent (s.502(b)(6)). Watch occupancy.",
    ("Tenant", False): "Rent-relief asks and store/office closures come first; check rent coverage and lease expiries.",
    ("Lender", True): "Holds its loan or securities (BDC/fund): loan marked down and often put on non-accrual "
                      "(cuts income and dividend cover); the lender may fund the DIP or end up owning the company.",
    ("Lender", False): "Holds its loan or securities: a mark under ~90% of cost says the lender already sees "
                       "trouble; watch the next quarter's mark, PIK switches and the non-accrual list.",
    ("Supplier", True): "Supply disruption risk: the filer may need to prepay, dual-source or even fund the "
                        "supplier. Look for inventory builds and margin hits.",
    ("Supplier", False): "A shaky supplier can raise prices, demand prepayment or miss deliveries; check for a second source.",
    ("Competitor", True): "Possible WINNER: share gains if the bankrupt rival closes stores/plants; but "
                          "liquidation sales can crush prices short-term.",
    ("Competitor", False): "Possible WINNER if the rival cuts capacity or marketing to save cash; a "
                           "recapitalised rival can come back cheaper, though.",
}


# ------------------------------------------------------------------ helpers
def load_cfg(path=ROOT / "contagion.yaml") -> dict:
    try:
        return yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    except FileNotFoundError:
        return {}


def read_csv(path) -> pd.DataFrame:
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def key_of(name: str) -> str:
    from altdata.supplychain import norm
    return norm(str(name or "")).replace("'", "")


def clean_bond_name(issuer: str) -> str:
    s = re.sub(r"/.*$", "", str(issuer))           # "DIRECTV HLDGS LLC / DIRECTV FING INC" -> first part
    s = BOND_JUNK.sub(" ", s)
    words = [ABBREV.get(w.lower().strip(",."), w) for w in s.replace(",", " ").split()]
    return " ".join(w if w in ABBREV.values() else w.title() for w in words)


def watchlist_tickers() -> set:
    try:
        w = yaml.safe_load((ROOT / "watchlist.yaml").read_text(encoding="utf-8")) or {}
    except Exception:
        return set()
    items = w.get("companies") or w.get("watchlist") or w
    out = set()
    if isinstance(items, dict):
        out |= {str(k).upper() for k in items}
    elif isinstance(items, list):
        for it in items:
            if isinstance(it, dict) and it.get("ticker"):
                out.add(str(it["ticker"]).upper())
    return out


# ------------------------------------------------------------------ 1. who is distressed?
def gather(cfg: dict, index=None, only: list[str] | None = None) -> list[dict]:
    """Every distressed company the other trackers know about, strongest stage first."""
    names: dict[str, dict] = {}
    ignore = {key_of(x) for x in cfg.get("ignore", []) or []}

    def add(name, stage, source, ticker="", cik=None, size=0.0, detail=""):
        name = str(name or "").strip()
        k = key_of(name)
        if not k or k in ignore or len(k) < 3:
            return
        label, w = STAGES.get(stage, (stage, 1.0))
        cik = int(float(cik)) if cik not in (None, "") and pd.notna(cik) else None
        ticker = "" if pd.isna(ticker) else str(ticker or "")
        cur = names.get(k)
        if cur is None:
            names[k] = {"name": name, "ticker": ticker, "cik": cik, "stage": stage, "stage_label": label,
                        "weight": w, "size": float(size or 0), "sources": {source}, "detail": detail}
            return
        cur["sources"].add(source)
        cur["ticker"] = cur["ticker"] or ticker
        cur["cik"] = cur["cik"] or cik
        cur["size"] = max(cur["size"], float(size or 0))
        if w > cur["weight"]:
            cur.update(stage=stage, stage_label=label, weight=w, detail=detail or cur["detail"])

    if only:
        for n in only:
            add(n, "stressed", "command line")
    else:
        wr = read_csv(DATA / "warroom" / "cases.csv")
        for _, r in wr.iterrows():
            st = str(r.get("stage") or "stressed")
            add(r.get("name"), st if st in STAGES else "stressed", "war room", r.get("ticker"), r.get("cik"),
                r.get("size_usd") or 0, f"war room case, {STAGES.get(st, (st,))[0]}")

        lme = read_csv(DATA / "lme" / "events.csv")
        if len(lme) and "date" in lme:
            recent = lme[pd.to_datetime(lme["date"], errors="coerce") >= pd.Timestamp(TODAY - dt.timedelta(days=150))]
            for _, r in recent.iterrows():
                add(r.get("company"), "lme", "LME tracker", r.get("ticker"), r.get("cik"), r.get("size_usd") or 0,
                    f"LME {str(r.get('date'))[:10]}: {r.get('types') or ''}".strip(": "))

        dist = read_csv(DATA / "distress" / "ranking_latest.csv")
        if len(dist):
            credit = dist["signals"].fillna("").str.contains(
                "forbearance|grace_period|acceleration|chapter11|exchange_offer|covenant_waiver|going_concern|tsa")
            dist = dist[credit & ((dist["public_float"].fillna(0) >= float(cfg.get("min_public_float", 5e7)))
                                  | dist["signals"].fillna("").str.contains("chapter11"))]
            for _, r in dist.sort_values("score", ascending=False).head(25).iterrows():
                sig = str(r.get("signals") or "")
                add(r.get("company"), "ch11" if "chapter11" in sig else "distress", "distress watch",
                    r.get("ticker"), r.get("cik"), r.get("public_float") or 0, f"SEC signs: {sig}")

        bonds = read_csv(DATA / "bonds" / "issuers_latest.csv")
        if len(bonds):
            bad = bonds[(bonds["lowest_price"] < 50)
                        & (bonds["moodys"].fillna("").str.match(r"^(C|Ca|Caa3)")
                           | bonds["sp"].fillna("").str.match(r"^(CC|C$|D|SD|CCC-)"))]
            for _, r in bad.sort_values("lowest_price").head(int(cfg.get("max_bond_names", 12))).iterrows():
                if SPV_ONLY.search(str(r["issuer"])):
                    continue
                nm = clean_bond_name(r["issuer"])
                tk, title = index.match(nm) if index is not None else (None, None)
                add(nm, "bonds", "bond prices", tk or "", index.cik_of.get(tk) if (index is not None and tk) else None,
                    0, f"bonds as low as {r['lowest_price']:.0f} cents ({r.get('moodys') or '-'}/{r.get('sp') or '-'})")

        rt = read_csv(DATA / "ratings" / "actions.csv")
        if len(rt) and index is not None:
            rt = rt[rt["action"].fillna("").str.contains("Downgrade|Watch") &
                    (pd.to_datetime(rt["published"], errors="coerce") >= pd.Timestamp(TODAY - dt.timedelta(days=45)))]
            for _, r in rt.iterrows():
                tk, title = index.match(str(r.get("company") or ""))
                if tk:
                    add(title, "downgrade", "rating changes", tk, index.cik_of.get(tk), 0,
                        f"{r.get('agency')}: {r.get('action')} {r.get('new_rating') or ''}".strip())

    for e in cfg.get("extra", []) or []:
        if isinstance(e, dict) and e.get("name"):
            add(e["name"], e.get("stage", "stressed"), "contagion.yaml", e.get("ticker", ""), e.get("cik"))

    out = list(names.values())
    for n in out:
        n["sources"] = ", ".join(sorted(n["sources"]))
    out.sort(key=lambda n: (-n["weight"], -n["size"]))
    return out


def phrases_for(n: dict, cfg: dict, index=None) -> list[str]:
    """The exact phrase(s) to search for. Uses the SEC's official name when we know the company number."""
    from altdata.supplychain import norm
    custom = {key_of(k): v for k, v in (cfg.get("phrases") or {}).items()}
    if key_of(n["name"]) in custom:
        v = custom[key_of(n["name"])]
        return v if isinstance(v, list) else [v]
    base = n["name"]
    if index is not None and n.get("cik") and n["cik"] in index.by_cik:
        base = index.by_cik[n["cik"]][1]
    p = norm(base)
    p = re.sub(r"\b(hldgs?)$", "", p).strip()
    words = p.split()
    if not words:
        return []
    if len(words) == 1 and (len(words[0]) < 5 or words[0] in COMMON_ONE_WORD):
        return []                                      # too generic to search safely; add it under phrases:
    if len(words) >= 2 and words[0] in COMMON_ONE_WORD and len(words) == 2 and words[1] in COMMON_ONE_WORD:
        return []
    return [" ".join(w.capitalize() if w.islower() else w for w in words)]


# ------------------------------------------------------------------ 2+3. find and read the mentions
def html_to_text(raw: str) -> str:
    raw = re.sub(r"(?is)<ix:header>.*?</ix:header>|<script.*?</script>|<style.*?</style>", " ", raw)
    raw = re.sub(r"(?i)<br\s*/?>|</(?:p|div|tr|li|h\d)>", ". ", raw)
    raw = re.sub(r"(?i)</t[dh]>", " | ", raw)
    raw = re.sub(r"<[^>]+>", " ", raw)
    t = htmllib.unescape(raw).replace("\xa0", " ").replace("’", "'").replace("“", '"').replace("”", '"')
    t = re.sub(r"(\.\s*){2,}", ". ", t)
    return re.sub(r"\s+", " ", t)


def phrase_regex(phrase: str, strict: bool = False):
    """strict = a one-word name must be followed by Inc/Corp/Holdings... ('Kingsway Corp', not 'STI Kingsway')."""
    words = [w for w in re.split(r"[\s\-]+", phrase.replace("’", "'")) if w]
    body = r"[\s\-.,]{0,3}".join(re.escape(w).replace("'", "'?") for w in words)
    tail = CORP_WORDS if strict else ""
    return re.compile(r"(?<![A-Za-z])" + body + tail + r"(?![A-Za-z])", re.I)


def windows(text: str, phrase: str, limit: int = 12, strict: bool = False) -> list[str]:
    """The sentence around each mention (max ~700 characters)."""
    out, seen = [], set()
    for m in phrase_regex(phrase, strict).finditer(text):
        s, e = m.start(), m.end()
        left = max(text.rfind(". ", max(0, s - 380), s), text.rfind("| .", max(0, s - 380), s))
        left = left + 2 if left >= 0 else max(0, s - 250)
        right = text.find(". ", e, e + 380)
        right = right + 1 if right >= 0 else min(len(text), e + 250)
        w = text[left:right].strip(" .|")
        sig = re.sub(r"\W+", "", w.lower())[:160]
        if sig in seen:
            continue
        seen.add(sig)
        out.append(w)
        if len(out) >= limit:
            break
    return out


PAIR = re.compile(r"(?<![\d.])(\d{1,2}(?:\.\d+)?|100)\s?(?:%|percent)\s+of\s+(?:(?:our|the|its|their|total|net|"
                  r"consolidated|annuali[sz]ed|gross|trade|company's|aggregate|base|accounts|portfolio)\s+){0,4}"
                  r"(net assets|investments|portfolio|receivables?|accounts receivable|rent|base rent|abr|rental \w+|"
                  r"revenues?|net revenues?|sales|net sales|purchases|cost of (?:goods sold|sales)|inventory purchases)", re.I)


def _measure_name(word: str) -> str:
    w = word.lower()
    if "asset" in w or "invest" in w or "portfolio" in w:
        return "net assets"
    if "receiv" in w:
        return "receivables"
    if "rent" in w or w == "abr":
        return "rent"
    if "purchas" in w or "cost of" in w:
        return "purchases"
    return "revenue"


def classify(sentence: str) -> dict | None:
    """-> {channel, pct, measure, exposure, big} or None if the mention is just noise."""
    if NOISE.search(sentence):
        return None
    sentence = re.sub(r"(\d)\s*[/|]\s*%", r"\1%", sentence)        # table cells: "0.7 / %" -> "0.7%"
    channel = next((c for c in CHANNEL_ORDER if CHANNEL_RX[c].search(sentence)), None)
    if not channel:
        return None
    mark = None
    if channel == "Lender":
        # schedule of investments row: ... principal / cost / fair value / % of net assets
        tail = re.split(r"\d{1,2}/\d{2,4}", sentence)[-1]          # after the maturity date
        nums = [float(x.replace(",", "")) for x in re.findall(r"(?<![\d.%])(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d{3,}(?:\.\d+)?)(?![\d%])", tail)]
        if len(nums) >= 2 and nums[-2] > 0 and 0.03 <= nums[-1] / nums[-2] <= 1.25:
            mark = round(100 * nums[-1] / nums[-2])
        last = re.findall(r"(\d{1,2}(?:\.\d+)?)\s?%\s*[/|)]*\s*(?:\(\w+\))?\s*$", sentence.strip(" /|"))
        if last and not re.search(r"(SOFR|LIBOR|S \+|S\+|PIK|cash|rate)\W{0,6}" + re.escape(last[-1]) + r"\s?%\s*[/|]*\s*$",
                                  sentence.strip(" /|"), re.I):
            if float(last[-1]) <= 20 and nums:
                sentence = sentence + f" [{last[-1]}% of net assets]"
    pairs = []                                     # "14% of our net sales" -> (14.0, "revenue")
    for num, word in PAIR.findall(sentence):
        v = float(num)
        if 0 < v <= 100 and (v, _measure_name(word)) not in pairs:
            pairs.append((v, _measure_name(word)))
    if not pairs and channel != "Lender":          # "accounted for approximately 12%" (measure said elsewhere)
        measure = next((name for name, rx in MEASURE if rx.search(sentence)), "")
        vals = [float(x) for x in PCT.findall(sentence) if 0 < float(x) <= 100]
        if measure and vals and re.search(r"accounted for|represent|comprised|constitut", sentence, re.I):
            pairs.append((max(vals), measure))
    main_order = ["revenue", "rent", "net assets", "purchases", "receivables"]
    pairs.sort(key=lambda p: (main_order.index(p[1]), -p[0]))
    pct, measure = (pairs[0] if pairs else (None, ""))
    exposure = "; ".join(f"{v:g}% of {m}" for v, m in pairs[:2])
    if mark is not None:
        exposure = "; ".join(x for x in [exposure, f"marked at {mark}% of cost"] if x)
    if channel == "Lender":
        big = bool(re.search(r"non-?accrual", sentence, re.I)) or (pct or 0) >= 1.0 or (mark is not None and mark < 90)
    elif channel == "Competitor":
        big = False
    else:
        big = (pct or 0) >= 10 or any(v >= 10 for v, _ in pairs) or bool(BIG_WORDS.search(sentence))
    return {"channel": channel, "pct": pct, "measure": measure, "exposure": exposure, "big": big, "mark": mark}


def exposure_text(r) -> str:
    e = r.get("exposure")
    if isinstance(e, str) and e.strip():
        return e
    if pd.notna(r.get("pct")) and r.get("pct") not in ("", None):
        return f"{float(r['pct']):g}% of {r.get('measure') or 'revenue'}"
    return "named (no %)"


def search_filers(phrase: str, own_cik, days: int, docs: int) -> pd.DataFrame:
    """Most relevant other companies whose 10-K/10-Q mentions the phrase: one (newest) filing each."""
    from altdata.edgar import full_text_search
    start = (TODAY - dt.timedelta(days=days)).isoformat()
    hits = full_text_search(f'"{phrase}"', forms="10-K,10-Q,20-F,40-F", start=start, max_hits=300)
    if hits.empty:
        return hits
    hits = hits[hits["cik"].notna()].copy()
    hits["company"] = hits["company"].str.replace(r"(\s*\([^)]*\))+\s*$", "", regex=True).str.strip()
    if own_cik:
        hits = hits[hits["cik"] != own_cik]
    first = phrase.split()[0].lower()
    hits = hits[~hits["company"].str.lower().str.contains(re.escape(first), na=False)]   # its own subsidiaries
    if hits.empty:
        return hits
    hits = hits.sort_values(["filed", "exhibit"], ascending=[False, True])
    hits["n"] = hits.groupby("cik")["file"].transform("count")
    hits["annual"] = hits["form"].isin(["10-K", "20-F", "40-F"])
    one = hits.drop_duplicates("cik")
    return one.sort_values(["n", "annual", "filed"], ascending=False).head(docs).reset_index(drop=True)


def scan_name(n: dict, phrases: list[str], cfg: dict, done: set, index, log: list) -> list[dict]:
    from altdata.supplychain import fetch_html
    custom = {p for v in (cfg.get("phrases") or {}).values() for p in (v if isinstance(v, list) else [v])}
    rows = []
    for phrase in phrases:
        try:
            filers = search_filers(phrase, n.get("cik"), int(cfg.get("lookback_days", 400)),
                                   int(cfg.get("docs_per_name", 12)))
        except Exception as e:  # noqa: BLE001
            log.append(("search", "FAIL", f"{phrase}: {e}"))
            continue
        log.append(("search", "OK", f"{phrase}: {len(filers)} filers"))
        for _, f in filers.iterrows():
            dkey = f"{f['url']}|{phrase}"
            if dkey in done:
                continue
            try:
                text = html_to_text(fetch_html(f["url"]))
            except Exception as e:  # noqa: BLE001
                log.append(("filing", "FAIL", f"{f['url']}: {e}"))
                continue
            done.add(dkey)
            cik = int(f["cik"])
            tk = index.by_cik.get(cik, ("", ""))[0] if index is not None else ""
            strict = len(phrase.split()) == 1 and phrase not in custom
            for w in windows(text, phrase, strict=strict):
                c = classify(w)
                if not c:
                    continue
                rows.append({"distressed": n["name"], "distressed_ticker": n.get("ticker") or "",
                             "stage": n["stage"], "phrase": phrase, "exposed": f["company"], "exposed_cik": cik,
                             "exposed_ticker": tk, "form": f["form"], "filed": str(f["filed"])[:10],
                             "url": f["url"], **c, "evidence": w[:700], "first_seen": TODAY.isoformat()})
    return rows


# ------------------------------------------------------------------ 4. rank
def best_rows(m: pd.DataFrame) -> pd.DataFrame:
    """One row per (distressed name, exposed company): its most telling mention."""
    if m.empty:
        return m
    m = m.copy()
    m["_rank"] = m["channel"].map({c: i for i, c in enumerate(CHANNEL_ORDER)}).fillna(9)
    m["_pct"] = pd.to_numeric(m["pct"], errors="coerce").fillna(-1)
    m["_big"] = m["big"].astype(str).str.lower().isin(["true", "1"])
    # a single "Customer" mention beats a "Competitor" one only if it is big or has a %
    m["_key"] = m["_big"].astype(int) * 2 + (m["_pct"] >= 0).astype(int)
    m = m.sort_values(["_key", "_pct", "_rank"], ascending=[False, False, True])
    return m.drop_duplicates(["distressed", "exposed_cik"]).reset_index(drop=True)


def score(r) -> float:
    w = STAGES.get(r["stage"], ("", 1.0))[1]
    pct = float(r["_pct"]) if r["_pct"] >= 0 else 0
    if r["channel"] == "Lender":
        pct *= 5                       # 2% of a BDC's book is a lot
        mk = pd.to_numeric(r.get("mark"), errors="coerce")
        if pd.notna(mk) and mk < 95:
            pct += (100 - mk) / 2      # marked at 60% of cost = the lender already expects a big loss
    ch = {"Customer": 1.0, "Tenant": 1.0, "Lender": 0.9, "Supplier": 0.8, "Competitor": 0.6}.get(r["channel"], 0.5)
    return round(w * ch * (1 + min(pct, 60) / 10) * (2 if r["_big"] else 1), 2)


# ------------------------------------------------------------------ 5. report
def cell(x, n=None) -> str:
    s = "" if x is None or (isinstance(x, float) and pd.isna(x)) else str(x)
    s = s.replace("|", "/").replace("\n", " ").strip()
    return (s[: n - 1] + "…") if n and len(s) > n else s


def evidence_cell(r, n=230) -> str:
    """Trim the sentence around the distressed name so the important part is visible."""
    ev = str(r["evidence"])
    mm = phrase_regex(str(r["phrase"])).search(ev)
    if mm and len(ev) > n:
        a = max(0, mm.start() - n // 2)
        ev = ("…" if a else "") + ev[a:a + n] + "…"
    return f"[{r['form']} {r['filed']}]({r['url']}): \"{cell(ev, n + 4)}\""


def report(names: list[dict], m_all: pd.DataFrame, new_keys: set, mine: set, distressed_tk: set,
           log: list) -> str:
    L = [f"# Distress contagion map: {TODAY.isoformat()}", "",
         "Who else gets hurt (or helped) when a company is in trouble: public suppliers, landlords, "
         "lenders and rivals that name each distressed company in their own 10-K / 10-Q. "
         "Pattern matching, not AI: read the evidence sentence before you rely on a row. Guide: `CONTAGION.md`.", ""]
    best = best_rows(m_all[m_all["distressed"].isin([n["name"] for n in names])]) if len(m_all) else m_all
    if len(best):
        best["score"] = best.apply(score, axis=1)
        best = best.sort_values("score", ascending=False)
    checked = len(names)
    exposed = best[best["channel"] != "Competitor"] if len(best) else best
    winners = best[best["channel"] == "Competitor"] if len(best) else best
    big = exposed[exposed["_big"]] if len(exposed) else exposed
    L += [f"**{checked}** distressed names checked; **{len(exposed)}** exposed companies found "
          f"(**{len(big)}** big: 10%+ of sales/rent, a 'major customer', or a non-accrual loan); "
          f"**{len(winners)}** rivals that could gain.", ""]

    # what's new
    L += ["## What's new this week", ""]
    newrows = best[best.apply(lambda r: f"{r['distressed']}|{r['exposed_cik']}" in new_keys, axis=1)] if len(best) else best
    if len(newrows):
        for _, r in newrows.head(15).iterrows():
            tk = f" ({r['exposed_ticker']})" if r["exposed_ticker"] else ""
            L.append(f"- NEW {r['channel']}: {cell(r['exposed'], 50)}{tk} names {r['distressed']} "
                     f"[{STAGES.get(r['stage'], (r['stage'],))[0]}]: {exposure_text(r)}")
    else:
        L.append("- Nothing new since last week.")
    L.append("")

    # your names
    if len(best) and mine:
        yours = best[best["exposed_ticker"].isin(mine) | best["distressed_ticker"].isin(mine)]
        if len(yours):
            L += ["## Your names", ""]
            for _, r in yours.iterrows():
                tk = r["exposed_ticker"] if r["exposed_ticker"] in mine else r["distressed_ticker"]
                L.append(f"- {tk}: {r['exposed']} names {r['distressed']} as a {r['channel'].lower()} "
                         f"({exposure_text(r)}). {MEANS[(r['channel'], r['stage'] == 'ch11')]}")
            L.append("")

    L += ["## Biggest second-order exposures", "",
          "Ranked by how bad the distress is x how big the link is. ★ = big link. "
          "'Also distressed' = the exposed company is itself on a distress list (double trouble).", "",
          "| # | Exposed company | Ticker | Channel | Exposure | Big? | Distressed name | Distress stage | What it means | Evidence |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    if len(exposed):
        for i, (_, r) in enumerate(exposed.head(30).iterrows(), 1):
            ch11 = r["stage"] in ("ch11", "rsa")
            also = " (also distressed)" if r["exposed_ticker"] and r["exposed_ticker"] in distressed_tk else ""
            L.append(f"| {i} | {cell(r['exposed'], 45)}{also} | {r['exposed_ticker']} | {r['channel']} | "
                     f"{exposure_text(r)} | {'★ Yes' if r['_big'] else ''} | {cell(r['distressed'], 35)} | "
                     f"{STAGES.get(r['stage'], (r['stage'],))[0]} | {MEANS[(r['channel'], ch11)]} | {evidence_cell(r)} |")
    else:
        L.append("| | Nothing found this week | | | | | | | | |")
    L.append("")

    L += ["## Possible winners (rivals of distressed companies)", "",
          "| Rival | Ticker | Channel | Distressed name | Distress stage | Evidence |", "|---|---|---|---|---|---|"]
    if len(winners):
        for _, r in winners.head(15).iterrows():
            L.append(f"| {cell(r['exposed'], 45)} | {r['exposed_ticker']} | Competitor | {cell(r['distressed'], 35)} | "
                     f"{STAGES.get(r['stage'], (r['stage'],))[0]} | {evidence_cell(r, 180)} |")
    else:
        L.append("| Nothing found this week | | | | | |")
    L.append("")

    L += ["## By distressed name", ""]
    for n in names:
        sub = best[best["distressed"] == n["name"]] if len(best) else best
        tk = f" ({n['ticker']})" if n.get("ticker") else ""
        if n.get("duplicate"):
            continue
        if not len(sub):
            L.append(f"- {n['name']}{tk} [{n['stage_label']}]: no other public company names it this year "
                     f"(searched: {', '.join(n.get('phrases') or []) or 'skipped, name too generic: add it under phrases: in contagion.yaml'}).")
            continue
        parts = [f"{cell(r['exposed'], 30)} ({r['channel'].lower()}{', ' + exposure_text(r) if exposure_text(r) != 'named (no %)' else ''})"
                 for _, r in sub.head(6).iterrows()]
        more = f" +{len(sub) - 6} more" if len(sub) > 6 else ""
        L.append(f"- {n['name']}{tk} [{n['stage_label']}; from {n['sources']}]: {'; '.join(parts)}{more}")
    L.append("")

    L += ["## How the contagion works (bankruptcy plumbing in one minute)", "",
          "- **Customers who file stop paying.** Everything owed before the filing date becomes an unsecured "
          "claim, paid at the plan's recovery (often 5-50 cents). Exceptions: goods delivered in the 20 days "
          "before filing get admin priority (Bankruptcy Code s.503(b)(9)), and a supplier the debtor can't live "
          "without may be paid in full as a 'critical vendor'. Payments received in the 90 days before filing can "
          "be clawed back as preferences.",
          "- **Tenants who file can walk away from leases** (s.365). The landlord's claim for the lost rent is "
          "capped at the greater of one year or 15% of the remaining term, up to three years (s.502(b)(6)). "
          "Retail and office REITs feel this first.",
          "- **Lenders mark the loan down.** BDCs list every loan at fair value each quarter; a loan going to "
          "non-accrual stops counting toward income and can threaten the dividend.",
          "- **Rivals can win:** the distressed company cuts marketing, closes locations or loses customers who "
          "fear it will fail. That is where long ideas come from.",
          "- **Pitch use:** a 10%+ customer in Chapter 11 is a short catalyst the market often misses for a "
          "quarter, because the hit shows up in the filer's results only after the fact (bad-debt charge, "
          "lower guidance). Check the size of the receivable against the filer's quarterly EBITDA.", ""]

    ok = sum(1 for a, b, _ in log if b == "OK")
    fail = [c for a, b, c in log if b == "FAIL"]
    L += ["## Run notes", "",
          f"- {ok} SEC searches/filings OK, {len(fail)} failed."
          + (f" First failure: {cell(fail[0], 160)}" if fail else ""),
          "- Names to check come from data/warroom, data/lme, data/distress, data/bonds and data/ratings. "
          "Add, rename or ignore names in contagion.yaml.", ""]
    return "\n".join(L)


# ------------------------------------------------------------------ main
def run(only=None, dry=False):
    from altdata.supplychain import NameIndex
    cfg = load_cfg()
    OUT.mkdir(parents=True, exist_ok=True)
    log: list = []
    try:
        index = NameIndex()
        log.append(("SEC company list", "OK", ""))
    except Exception as e:  # noqa: BLE001
        index = None
        log.append(("SEC company list", "FAIL", str(e)))

    names = gather(cfg, index, only)[: int(cfg.get("max_names", 35))]
    done_df = read_csv(OUT / "done.csv")
    done = set(done_df["key"]) if "key" in done_df else set()
    old = read_csv(OUT / "mentions.csv")
    old_pairs = set(old["distressed"] + "|" + old["exposed_cik"].astype(str)) if len(old) else set()

    new_rows, used = [], set()
    for n in names:
        mine = phrases_for(n, cfg, index)
        n["phrases"] = [p for p in mine if p.lower() not in used]
        n["duplicate"] = bool(mine) and not n["phrases"]
        used |= {p.lower() for p in n["phrases"]}
        if not n["phrases"]:
            continue
        print(f"[contagion] {n['name']} ({n['stage_label']}): {n['phrases']}", file=sys.stderr)
        new_rows += scan_name(n, n["phrases"], cfg, done, index, log)

    new = pd.DataFrame(new_rows)
    allm = pd.concat([old, new], ignore_index=True) if len(new) else old
    if len(allm):
        allm["exposed_cik"] = pd.to_numeric(allm["exposed_cik"], errors="coerce").fillna(0).astype(int)
        allm["_sig"] = allm["evidence"].astype(str).str.lower().str.replace(r"\W+", "", regex=True).str[:160]
        allm = allm.drop_duplicates(["distressed", "exposed_cik", "_sig"]).drop(columns="_sig")
    new_keys = set()
    if len(new):
        pairs = new["distressed"] + "|" + new["exposed_cik"].astype(int).astype(str)
        new_keys = set(pairs) - old_pairs
    distressed_tk = {n["ticker"] for n in gather(cfg, index) if n.get("ticker")} if not only else set()
    md = report(names, allm if len(allm) else pd.DataFrame(columns=["distressed"]), new_keys,
                watchlist_tickers(), distressed_tk, log)
    if dry:
        print(md)
        return md
    (OUT / "reports").mkdir(exist_ok=True)
    (OUT / "LATEST.md").write_text(md, encoding="utf-8")
    (OUT / "reports" / f"{TODAY.isoformat()}.md").write_text(md, encoding="utf-8")
    if len(allm):
        allm.to_csv(OUT / "mentions.csv", index=False)
    pd.DataFrame({"key": sorted(done)}).to_csv(OUT / "done.csv", index=False)
    pd.DataFrame([{k: (", ".join(v) if isinstance(v, list) else v) for k, v in n.items()} for n in names]) \
        .assign(run_date=TODAY.isoformat()).to_csv(OUT / "names.csv", index=False)
    lg = pd.DataFrame([{"run_date": TODAY.isoformat(), "check": a, "status": b, "note": c} for a, b, c in log])
    p = OUT / "run_log.csv"
    lg.to_csv(p, mode="a", header=not p.exists(), index=False)
    print(f"[contagion] {len(names)} names, {len(new)} new mentions, {len(new_keys)} new links.", file=sys.stderr)
    return md


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Distress contagion map")
    ap.add_argument("--names", help="comma-separated distressed names to check instead of the trackers' list")
    ap.add_argument("--dry-run", action="store_true", help="print the report, save nothing")
    a = ap.parse_args()
    run([x.strip() for x in a.names.split(",")] if a.names else None, a.dry_run)
