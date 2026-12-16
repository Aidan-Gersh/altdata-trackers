"""
docket.py: the docket reader for the restructuring war room.

WHAT IT DOES, in plain words
    The war room (warroom.py) picks the live restructuring cases. This script then reads the
    free court and SEC paperwork for each one and answers the question restructuring
    interviewers love: WHO IS FIGHTING WHOM, AND OVER WHAT?

    For each case it pulls:
        1. Court docket entries (CourtListener's free RECAP archive of federal court dockets,
           plus the court RSS lines the Chapter 11 tracker already saved). Every objection,
           joinder, committee appointment, DIP order, plan, disclosure statement and voting
           report is sorted into a category, and the filer of each objection is pulled out.
        2. The key documents themselves when a free copy exists: the first-day declaration
           (the company's own story of what went wrong), the DIP motion/order, and the voting
           declaration (how each creditor class voted on the plan).
        3. The company's SEC 8-Ks and their exhibits (press releases, restructuring support
           agreements, "cleansing materials" that reveal private offers between the company
           and its creditor groups).
        4. Your newsletter library (Pari Passu, PETITION...) and recent headlines.

    Then, without any AI (no credits), it works out:
        - the parties: ad hoc groups, the creditors' committee, DIP lenders, sponsors...
        - who is on the company's side (signed the RSA / funds the DIP) and who is pushing back
        - every objection: who filed it, against what, and a plain-English note on why that
          kind of fight matters
        - DIP terms (size, new money, roll-up, pricing, lenders, milestones)
        - plan votes by class (accept / reject, % in amount and number)
        - the best verbatim quotes, each linked to its source, so you can cite them
        - interview questions built from the actual fight

OUTPUT
    data/docket/<slug>.md and <slug>.json  one docket brief per case (JSON feeds Pitch HQ)
    data/docket/LATEST.md                  the fights across all cases (in the Monday email)
    data/docket/cache/                     saved downloads so nothing is fetched twice
    Each war room case file (data/warroom/cases/<slug>.md) gets a "Court docket: who is
    fighting whom" section, so you see it in the case file and in Pitch HQ.

SOURCES (all free; no Claude credits)
    CourtListener (Free Law Project) search API. Works without an account in most cases; if
    it starts refusing, add a free CourtListener API token as the repo secret
    COURTLISTENER_TOKEN and it is used automatically. SEC EDGAR. Google News RSS. Files the
    other trackers already saved in this repo.

    python docket.py                 # normal run (after warroom.py)
    python docket.py --offline       # no internet: rebuild from the cache only
    python docket.py --only getty    # just the cases whose slug contains "getty"
"""
import argparse
import datetime as dt
import glob
import io
import json
import os
import re
import sys
import time
from email.utils import parsedate_to_datetime

import requests
from bs4 import BeautifulSoup

import warroom as W

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "docket")
CACHE = os.path.join(OUT, "cache")
WAR = os.path.join(ROOT, "data", "warroom")
TODAY = dt.date.today()
SESSION = requests.Session()
ONLINE = True
CL = "https://www.courtlistener.com/api/rest/v4/"
CL_STORAGE = "https://storage.courtlistener.com/"
HEALTH = {}


def bump(k, n=1):
    HEALTH[k] = HEALTH.get(k, 0) + n


def clean(s):
    return re.sub(r"\s+", " ", str(s or "")).strip()


def cell(s, n=160):
    s = clean(s).replace("|", "/")
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def load_json(path, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return default


def save_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(obj, f, indent=1, default=str)


# ===========================================================================
# 1. Reading text: sentences and what each one is about
# ===========================================================================
TAGS = {
    # what the sentence is about -> regex
    "dip": r"debtor.in.possession|\bDIP\b|post.?petition financ|new.money|roll.?up|rolled.?up|bankruptcy (?:financing|loan)",
    "support": r"restructuring support agreement|\bRSA\b|transaction support agreement|plan support agreement|"
               r"lock.?up|signator|consenting (?:lenders|creditors|noteholders|holders|stakeholders)|backstop|"
               r"supporting (?:lenders|noteholders|creditors|holders)|holders of (?:approximately )?\d|\bhave agreed to\b|"
               r"agreement with (?:its )?(?:lenders|creditors|noteholders|bondholders)",
    "fight": r"\bobject(?:s|ed|ing|ion|ions)?\b|\boppos|\bdispute|\bfight|\bclash|\bbattle|\bchalleng|\bsue[sd]?\b|"
             r"lawsuit|litigat|adversary proceeding|\bcontest|holdout|excluded lenders|non.?pro.?rata|uptier|"
             r"drop.?down|double.?dip|priming|left behind|cut out|equitable subordination|fraudulent (?:transfer|conveyance)|"
             r"standing motion|motion for standing|cram.?down|absolute priority|gifting|third.party release|"
             r"examiner|lien challenge|make.?whole|default notice|rival (?:plan|bid|proposal)|"
             r"competing (?:plan|bid|proposal)|counter.?proposal|rejected (?:the|a|their|its) (?:plan|offer|proposal|bid)|apart on (?:value|valuation)|valuation (?:fight|dispute|gap)|"
             r"wipes? out|wiped out|undervalu|blocked by court|injunction|appeal",
    "vote": r"voted to accept|voted to reject|\bballots?\b|tabulation|solicitation|accepting class|"
            r"rejecting class|impaired class|\bclass \d+[a-z]?\b",
    "group": r"ad hoc (?:group|committee)|crossover group|steering committee|official committee|creditors.? committee|"
             r"\bUCC\b|equity committee|majority lenders|required lenders|minority lenders|cooperation agreement|"
             r"cooperating (?:lenders|creditors|group)",
    "sale": r"stalking.?horse|bidding procedures|section 363|363 sale|credit bid|auction|going.concern sale",
    "cause": r"\b(?:primarily|largely|principally) (?:due|attributable) to|\bdriven by\b|\bresult(?:ed)? (?:of|from)\b|"
             r"declin(?:e|ing) (?:in|of)|headwind|liquidity (?:crisis|constraints|shortfall)|going concern|"
             r"unsustainable|over.?leveraged|maturit(?:y|ies) wall",
    "distress": r"grace period|missed (?:an |its )?(?:interest|coupon)|skip(?:ped|s)? (?:an |its )?(?:interest|coupon)|"
                r"\bdefault|forbearance|chapter 11|bankruptcy|liquidity|lifeline|(?:talks|negotiations) with (?:its )?"
                r"(?:lenders|creditors|bondholders|noteholders)|told lenders|restructuring (?:options|advisers|advisors)",
    "market": r"quoted at \d|trad(?:ing|ed|es) (?:at|around|near) \d|cents on the dollar",
    "plan": r"plan of reorganization|chapter 11 plan|disclosure statement|confirmation hearing|confirm(?:ed|ation)|"
            r"emerge|effective date|recover(?:y|ies)|equitize|equitization|debt.for.equity|reorganized|restructuring plan|"
            r"existing (?:shareholders|equity)|hand(?:s|ing)? control",
}
TAG_RE = {k: re.compile(v, re.I) for k, v in TAGS.items()}
MONEY_RE = re.compile(r"\$\s?(\d[\d,]*(?:\.\d+)?)\s*(billion|million|bn|mm|m|b)?\b", re.I)


PDF_HEADER = re.compile(r"Case\s+\d{2}-\d{4,6}(?:-\w+)?\s+(?:Doc(?:ument)?\s+\d+\s+)?Filed\s+(?:in\s+\w+\s+on\s+)?[\d/]+"
                        r"(?:\s+Entered\s+[\d/]+\s+[\d:]+)?(?:\s+Desc\s+Main\s+Document)?(?:\s+Page\s+\d+\s+of\s+\d+)?(?:\s+\d{1,3}\b)?",
                        re.I)


def strip_headers(text):
    """Court PDFs repeat 'Case 26-90222 Doc 20 Filed 12/10/26 ... Page 18 of 72' on every page."""
    return PDF_HEADER.sub(" ", text or "")


def sentences(text, max_len=600):
    text = re.sub(r"\s+", " ", strip_headers(text))
    parts = re.split(r"(?<=[.;!?])\s+(?=[A-Z(\"“])", text)
    out = []
    for p in parts:
        p = p.strip()
        if 40 <= len(p) <= max_len and not re.search(r"forward.looking statements|safe harbor|undue reliance", p, re.I):
            out.append(p)
    return out


BOILER = re.compile(
    r"\bshall\b|\bmeans\b|WHEREAS|notwithstanding|provided,? (?:however,? )?that|pursuant to (?:Section|Article)|"
    r"^\s*\(?[ivx]{1,5}\)|^\s*\([a-z]\)|forward.looking|risk factors?\b|could (?:protract|delay)|exposure to potential|"
    r"11 U\.S\.C|§|what will i receive|\.{5,}|\bArticle [IVX]+\b|this is a solicitation|deemed to (?:accept|reject)|"
    r"presumed to accept|in form and substance|satisfactory to the required|bankruptcy code section|"
    r"the foregoing|hereunder|herein|thereof|whether or not|not limited to|these statements|bankruptcy code (?:requires|provides|permits)|"
    r"\bsection \d{3,4}(?:\(\w\))? of the bankruptcy code|may confirm|any party in interest|for (?:the )?purposes? of|"
    r"this disclosure statement|there can be no assurance|no assurance|cannot (?:assure|predict)|if the (?:plan|bankruptcy court)|"
    r"not a recommendation|neither an offer|offering memorandum|irrevocabl|subject to (?:certain )?(?:customary )?conditions|"
    r"new york city time|\bTel:|www\.|press release is|unless extended|terms and conditions", re.I)
SEC_FIGHT = re.compile(r"objected|filed (?:a|an) (?:objection|lawsuit|complaint|motion)|\bsued\b|lawsuit|litigation (?:with|against|by)|"
                       r"dispute with|restraining order|preliminary injunction|fraudulent (?:transfer|conveyance)|excluded lenders|"
                       r"non.?pro.?rata|uptier|drop.?down|counter.?proposal|rejected (?:the|a|their|its)", re.I)
DEFINED = re.compile(r"\b(?:Allowed|Claims?|Interests?|Effective Date|Debtors|Reorganized|Holders?|Plan|Confirmation Order|"
                     r"Restructuring Transactions?|Consenting|Required)\b")


def boilerplate(s):
    """Legal drafting (definitions, conditions, risk-factor lists, tables) rather than a fact worth quoting."""
    if BOILER.search(s):
        return True
    letters = [c for c in s if c.isalpha()]
    if letters and sum(c.isupper() for c in letters) / len(letters) > 0.45:
        return True                                    # ALL-CAPS legends
    digits = sum(c.isdigit() for c in s)
    return digits / max(len(s), 1) > 0.18              # financial tables flattened into text


def tag(sentence):
    return [k for k, r in TAG_RE.items() if r.search(sentence)]


def money_values(s):
    """'$143.0 million' -> 143e6. Returns every dollar amount in a sentence."""
    out = []
    for m in MONEY_RE.finditer(s):
        try:
            v = float(m.group(1).replace(",", ""))
        except ValueError:
            continue
        u = (m.group(2) or "").lower()
        v *= 1e9 if u in ("billion", "bn", "b") else 1e6 if u in ("million", "mm", "m") else 1
        if v >= 1e5:
            out.append(v)
    return out


def name_words(name):
    """Like the war room's words(), but keeps 'USA' / 'US' so 'Altice USA' does not match 'Altice International'."""
    raw = re.sub(r"[^a-z0-9&]+", " ", re.sub(r"[\u2019'`]", "", str(name).lower())).split()
    keep = [w for w in raw if w not in W.STOP or w in ("usa", "us", "international")]
    return keep[:3]


def ment(names, text):
    """Does the text name the company? ("Brightspeed’s" counts as Brightspeed.)"""
    t = re.sub(r"[\u2019']s\b", "", str(text or ""))
    return any(W.mentions(n, t) for n in names)


def keep_sentences(text, must_words=None, limit=400):
    """Only the sentences worth keeping (tagged), so the cache stays small."""
    out = []
    for s in sentences(text):
        t = tag(s)
        if not t or boilerplate(s):
            continue
        if must_words and not W.mentions(must_words, s):
            continue
        out.append({"s": s, "tags": t})
        if len(out) >= limit:
            break
    return out


# ===========================================================================
# 2. Parties: who is who
# ===========================================================================
GROUP_HEAD = (r"(?:Ad Hoc|Crossover|Cooperating|Steering|Informal|Majority|Minority|Excluded|Non-?Participating|"
              r"Dissenting|Consenting|Supporting|Secured|Unsecured)")
GROUP_RE = re.compile(
    r"\b(" + GROUP_HEAD + r"\s+(?:Group|Committee|Lenders?|Noteholders?|Holders?|Bondholders?|Creditors?)"
    r"(?:\s+of\s+(?:(?:[A-Z0-9][\w.\-%/]*|of|and|the|Due|due)\s+){0,8}?"
    r"(?:Lenders|Noteholders|Holders|Bondholders|Creditors|Notes|Loans|Claims|Investors|Debt))?)")
FILER_RE = re.compile(r"Filed by\s+(.+?)(?:\s*\(|\.\s|;|\bwith\b|$)", re.I)
FIXED_PARTIES = [
    (r"official committee of unsecured creditors|unsecured creditors.? committee|creditors.? committee|\bUCC\b",
     "Unsecured creditors' committee (UCC)"),
    (r"official committee of equity|equity (?:security holders.? )?committee", "Equity committee"),
    (r"united states trustee|u\.\s?s\.\s?trustee|\bUST\b", "U.S. Trustee"),
    (r"\bDIP (?:lenders?|agent)\b", "DIP lenders"),
    (r"securities and exchange commission", "SEC"),
    (r"pension benefit guaranty", "PBGC"),
    (r"internal revenue service|\bIRS\b", "IRS"),
    (r"\bindenture trustee\b", "Indenture trustee"),
    (r"(?:first|1st).lien (?:agent|lenders|noteholders)", "First-lien lenders"),
    (r"(?:second|2nd).lien (?:agent|lenders|noteholders)", "Second-lien lenders"),
    (r"\b(?:sponsor|private equity owner|majority shareholders?)\b", "Sponsor / owners"),
    (r"\blandlords?\b", "Landlords"),
    (r"\bunions?\b|collective bargaining", "Unions / employees"),
]
FIXED_RE = [(re.compile(p, re.I), n) for p, n in FIXED_PARTIES]
NAMED_RE = re.compile(r"\b(?:lender|creditor|investor|private equity firm|hedge fund|sponsor|shareholder|bondholder|DIP lender)s?,?\s+"
                      r"((?:[A-Z][\w&'’.-]*)(?:\s+(?:[A-Z][\w&'’.-]*|&)){0,3})")
NOT_NAMED = re.compile(r"^(?:The|A|An|Group|Committee|Parties|Claims?|Agreement|Holders?|Lenders?|Notes?|Inc|LLC|In|On|Of)\b")
NOT_PARTY = re.compile(r"^(?:Secured|Unsecured)\s+(?:Creditors?|Lenders?|Holders?)$|^Supporting Holders?$", re.I)


def norm_party(p):
    p = clean(re.sub(r"^(?:the|an?|certain)\s+", "", clean(p), flags=re.I)).strip(" ,.;:()[]")
    p = re.sub(r"\s+(?:and|of|the|to|in)$", "", p)
    if len(p) > 90:
        p = p[:90].rsplit(" ", 1)[0]
    return p


def filer_party(desc):
    """Who filed a docket entry, from 'Filed by X' or 'Objection of X to ...'."""
    m = FILER_RE.search(desc or "")
    if m:
        f = norm_party(m.group(1))
        if f and not re.match(r"^(?:debtor|debtors|debtor in possession|the debtors)\b", f, re.I):
            return f
        if f:
            return "Debtors"
    m = re.search(r"(?:objection|joinder|response|statement|reservation of rights)\s+of\s+(.+?)\s+(?:to|in|regarding|with respect to)\s",
                  desc or "", re.I)
    if m:
        return norm_party(m.group(1))
    m = re.match(r"\s*(.{3,90}?)['’]s?\s+(?:\(?limited\)?\s+)?(?:objection|joinder|response)\b", desc or "", re.I)
    if m and not re.match(r"(?:debtor|notice|order|motion)", m.group(1), re.I):
        return norm_party(m.group(1))
    return ""


def parties_in(text):
    found = set()
    for m in GROUP_RE.finditer(text or ""):
        p = norm_party(m.group(1))
        if p and not NOT_PARTY.match(p) and len(p) > 8:
            found.add(p)
    for r, n in FIXED_RE:
        if r.search(text or ""):
            found.add(n)
    for m in NAMED_RE.finditer(text or ""):         # "lender CoBank ACB", "private equity firm GTCR"
        p = norm_party(m.group(1))
        if p and not NOT_NAMED.match(p) and len(p) >= 3:
            found.add(p)
    return found


def party_key(p):
    k = re.sub(r"[^a-z0-9]", "", p.lower())
    return k[:-1] if k.endswith("s") else k


# ===========================================================================
# 3. Docket entries: what kind of filing is this?
# ===========================================================================
KINDS = [  # (id, label, regex on the docket text). First match wins.
    ("vote", "Voting report", r"declaration.{0,120}(?:tabulation|voting|solicitation)|certification of (?:votes|ballots)|"
                              r"(?:tabulation|voting) (?:report|declaration|results)"),
    ("confirm_order", "Plan confirmed", r"order confirming|confirmation order|findings of fact.{0,80}confirming"),
    ("first_day_decl", "First-day declaration", r"declaration of .{0,160}(?:in support of|support of).{0,80}"
                                                 r"(?:chapter 11|first.day|petitions?|pleadings)|first day declaration"),
    ("objection", "Objection", r"\bobjection\b|\bobjecting\b|\bobjects? to\b"),
    ("joinder", "Joinder / reservation of rights", r"\bjoinder\b|reservation of rights|\bstatement of\b.{0,60}\bin (?:support|respect)"),
    ("adversary", "Lawsuit / standing", r"adversary|complaint|motion.{0,60}standing|standing motion|lien challenge|challenge period"),
    ("committee", "Committee formed", r"appointment of.{0,60}committee|notice of appointment|committee of (?:unsecured|equity)"),
    ("dip", "DIP financing", r"debtor.in.possession|\bDIP\b|post.?petition financing|cash collateral"),
    ("plan", "Plan / disclosure statement", r"chapter 11 plan|plan of (?:reorganization|liquidation)|disclosure statement"),
    ("sale", "Sale process", r"bidding procedures|stalking.?horse|\bsale of\b|section 363|auction"),
    ("settlement", "Settlement", r"settlement|9019|stipulation"),
    ("discovery", "Discovery (Rule 2004)", r"\b2004\b|subpoena|discovery|deposition"),
    ("examiner", "Examiner / trustee", r"examiner|appoint(?:ment of)? a (?:chapter 11 )?trustee"),
    ("keip", "Bonuses (KEIP/KERP)", r"\bKEIP\b|\bKERP\b|incentive (?:plan|program)|retention (?:plan|program)"),
    ("rsa", "RSA", r"restructuring support agreement|plan support agreement"),
]
KIND_RE = [(k, l, re.compile(r, re.I)) for k, l, r in KINDS]
KIND_LABEL = {k: l for k, l, _ in KINDS}

# What each kind of fight is about, explained for a beginner (shown next to each fight).
WHY = {
    "dip": "DIP fights are about control: roll-ups lift old debt to the top of the line, liens on unencumbered assets "
           "squeeze unsecureds, and tight milestones force a quick sale or plan on the lenders' terms.",
    "plan": "Plan fights are about who gets the value: recoveries by class, third-party releases, and whether a junior "
            "class gets something while a senior class is not paid in full (absolute priority).",
    "sale": "Sale fights are about price and process: a stalking-horse or credit bid can cap the price and hand the "
            "company to one lender group before a real auction happens.",
    "rsa": "RSA fights are about who was left out: groups that did not sign often get worse terms and object to fees, "
           "backstop premiums or special treatment for the signers.",
    "keip": "Bonus fights: the U.S. Trustee and creditors object when 'incentive' pay looks like a retention bonus in disguise.",
    "settlement": "Settlement fights: objectors argue the deal releases claims (often against the sponsor or lenders) too cheaply.",
    "adversary": "Lawsuits and standing motions usually mean the committee wants to sue the lenders or the sponsor "
                 "(lien challenges, fraudulent transfers from an earlier LME or dividend).",
    "discovery": "Rule 2004 discovery is the opening shot: a creditor group demands documents before it fights a "
                 "DIP, a plan or an old transaction.",
    "valuation": "Valuation fights decide who is 'in the money': juniors and shareholders argue the company is worth more "
                 "(so they get something); seniors argue it is worth less (so they take all the new equity).",
    "examiner": "An examiner or trustee request is a vote of no confidence in management or the sponsor.",
    "cash": "Cash collateral fights: secured lenders want protection for their cash; others want room to run the case.",
    "other": "",
}


# Service certificates, notices and scheduling orders mention "objection deadline" but are not fights.
PAPERWORK = re.compile(r"\s*(?:certificate|affidavit|declaration|proof) of (?:service|mailing|publication)|\s*notice of|"
                       r"\s*(?:agenda|amended agenda)|\s*(?:order|ordered|scheduling)|\s*(?:transcript|hearing held|minute)", re.I)


def kind_of(desc):
    for k, l, r in KIND_RE:
        if r.search(desc or ""):
            return k
    return "other"


def target_of(desc):
    """What an objection is aimed at, as one of the WHY keys."""
    d = (desc or "").lower()
    m = re.search(r"\bto\b(.{0,240})", d)
    tgt = m.group(1) if m else d
    for k, pat in [("dip", r"debtor.in.possession|\bdip\b|post.?petition financing"),
                   ("cash", r"cash collateral"),
                   ("keip", r"keip|kerp|incentive|retention|bonus"),
                   ("sale", r"bidding procedures|stalking|sale|363|auction"),
                   ("rsa", r"restructuring support|plan support|backstop"),
                   ("settlement", r"settlement|9019|stipulation"),
                   ("plan", r"plan|disclosure statement|confirmation|solicitation"),
                   ("adversary", r"standing|complaint|challenge"),
                   ("discovery", r"2004|discovery|subpoena")]:
        if re.search(pat, tgt):
            return k
    return "other"


TARGET_LABEL = {"valuation": "valuation", "dip": "DIP financing", "cash": "cash collateral", "keip": "bonus plan (KEIP/KERP)", "sale": "sale process",
                "rsa": "RSA / backstop", "settlement": "settlement", "plan": "plan / disclosure statement",
                "adversary": "lawsuit / standing", "discovery": "discovery", "examiner": "examiner", "other": "other relief"}


# ===========================================================================
# 4. Downloads
# ===========================================================================
def get(url, params=None, headers=None, tries=3, timeout=60, binary=False):
    if not ONLINE:
        return None, "offline"
    h = {"User-Agent": f"altdata-watchers docket reader {os.environ.get('ALTDATA_CONTACT', 'student research')}"}
    h.update(headers or {})
    err = ""
    for i in range(tries):
        try:
            r = SESSION.get(url, params=params, headers=h, timeout=timeout)
            if r.status_code in (429, 500, 502, 503, 504):
                err = f"HTTP {r.status_code}"
                time.sleep(4 * (i + 1))
                continue
            if r.status_code != 200:
                return None, f"HTTP {r.status_code}"
            return (r.content if binary else r), ""
        except requests.RequestException as e:
            err = type(e).__name__
            time.sleep(3)
    return None, err


def pdf_text(blob, max_pages=90):
    try:
        from pypdf import PdfReader
        rd = PdfReader(io.BytesIO(blob))
        return "\n".join((p.extract_text() or "") for p in rd.pages[:max_pages])
    except Exception as e:
        print("   pdf read failed:", type(e).__name__)
        return ""


# ---------------------------------------------------------------------------
# 4a. CourtListener (free RECAP archive of PACER dockets)
# ---------------------------------------------------------------------------
COURT_IDS = {  # war room court text -> CourtListener court id
    "district of delaware": "deb", "district of new jersey": "njb", "southern district of new york": "nysb",
    "southern district of texas": "txsb", "northern district of texas": "txnb", "eastern district of virginia": "vaeb",
    "northern district of illinois": "ilnb", "southern district of florida": "flsb", "northern district of georgia": "ganb",
    "eastern district of missouri": "moeb", "eastern district of michigan": "mieb", "district of minnesota": "mnb",
    "central district of california": "cacb", "district of nevada": "nvb", "district of colorado": "cob",
    "western district of texas": "txwb", "district of arizona": "azb", "southern district of ohio": "ohsb",
    "western district of pennsylvania": "pawb", "eastern district of pennsylvania": "paeb", "district of massachusetts": "mab",
}
BIG_COURTS = "deb njb nysb txsb txnb vaeb ilnb flsb ganb moeb mieb cacb txwb mab"
CL_STATE = {"ok": None, "calls": 0, "err": ""}


def cl_get(path, params):
    if CL_STATE["ok"] is False or CL_STATE["calls"] >= 45:     # free accounts get ~125 calls a day
        return None
    hdr = {}
    tok = os.environ.get("COURTLISTENER_TOKEN", "").strip()
    if tok:
        hdr["Authorization"] = f"Token {tok}"
    CL_STATE["calls"] += 1
    r, err = get(CL + path, params=params, headers=hdr, tries=1)
    if err == "HTTP 429":                 # too many calls: wait a minute and try once more
        print("   CourtListener says slow down; waiting 65s")
        time.sleep(65)
        r, err = get(CL + path, params=params, headers=hdr, tries=1)
        if err == "HTTP 429":
            print("   CourtListener limit reached for now; the rest waits for the next run")
            CL_STATE["ok"], CL_STATE["err"] = False, "rate limit (the rest is picked up next run)"
            return None
    time.sleep(13 if tok else 2)          # free accounts: 5 calls a minute
    if r is None:
        print(f"   CourtListener {path}: {err}")
        CL_STATE["err"] = err
        if err in ("HTTP 401", "HTTP 403"):
            CL_STATE["ok"] = False       # needs a token: stop asking for this run
        return None
    CL_STATE["ok"] = True
    try:
        return r.json()
    except ValueError:
        return None


def cl_find_docket(case):
    """The lead bankruptcy docket for a case (biggest docket among the jointly administered ones)."""
    nw = W.words(case["name"])[:3]
    if not nw:
        return None
    court = COURT_IDS.get((case.get("court") or "").lower().strip(), "")
    phrase = " ".join(nw[:2])
    start = (TODAY - dt.timedelta(days=730)).isoformat()
    params = {"type": "r", "q": f'caseName:("{phrase}")', "court": court or BIG_COURTS,
              "filed_after": start, "order_by": "score desc"}
    j = cl_get("search/", params)
    if j is not None and not j.get("results") and court:
        params["court"] = BIG_COURTS                # the war room's court guess can be off
        j = cl_get("search/", params)
    if not j:
        return None
    best = None
    for r in j.get("results", [])[:20]:
        name = r.get("caseName") or ""
        if not W.mentions(nw[:2], name):
            continue
        if str(r.get("chapter") or "11") not in ("11", "15", ""):
            continue
        cand = {"id": r.get("docket_id"), "name": name, "number": r.get("docketNumber", ""),
                "court": r.get("court_id", ""), "filed": r.get("dateFiled", ""),
                "url": "https://www.courtlistener.com" + (r.get("docket_absolute_url") or ""),
                "n_docs": len(r.get("recap_documents") or []) + (50 if r.get("more_docs") else 0)}
        # prefer the busiest docket (the lead case has the motions), then the earliest number
        if best is None or (cand["n_docs"], -len(cand["number"] or "")) > (best["n_docs"], -len(best["number"] or "")):
            best = cand
    return best


def cl_entries(docket_id, pages=2):
    """Docket documents (newest first) plus a targeted pass for fights/votes/key declarations."""
    out, seen = [], set()

    def take(j):
        for d in (j or {}).get("results", []):
            k = d.get("id") or (d.get("entry_number"), d.get("document_number"), d.get("description"))
            if k in seen:
                continue
            seen.add(k)
            out.append({
                "id": d.get("id"), "date": (d.get("entry_date_filed") or "")[:10],
                "entry": d.get("entry_number"), "doc": d.get("document_number"),
                "desc": clean(d.get("description") or d.get("short_description") or ""),
                "short": clean(d.get("short_description") or ""),
                "url": "https://www.courtlistener.com" + (d.get("absolute_url") or ""),
                "pdf": (CL_STORAGE + d["filepath_local"]) if d.get("filepath_local") else "",
                "pages": d.get("page_count"), "available": bool(d.get("is_available")),
            })
        return (j or {}).get("next")

    nxt = None
    params = {"type": "rd", "q": f"docket_id:{docket_id}", "order_by": "entry_date_filed desc"}
    for p in range(pages):
        j = cl_get("search/", params) if p == 0 else (cl_get(nxt.replace(CL, ""), None) if nxt else None)
        nxt = take(j)
        if not nxt:
            break
    focus = ('(objection OR joinder OR "ad hoc" OR committee OR "first day" OR "in support of" OR ballots OR voting '
             'OR tabulation OR "debtor in possession" OR adversary OR standing OR settlement OR 2004 OR examiner)')
    params = {"type": "rd", "q": f"docket_id:{docket_id} AND {focus}", "order_by": "entry_date_filed asc"}
    j = cl_get("search/", params)
    take(j)
    return out


def read_key_doc(e, kind):
    """Download a free PDF from the RECAP archive once and keep only what matters."""
    if not e.get("pdf"):
        return None
    cid = f"doc_{e.get('id') or abs(hash(e['pdf']))}.json"
    path = os.path.join(CACHE, "cl", cid)
    got = load_json(path)
    if got is not None:
        return got
    blob, err = get(e["pdf"], binary=True, timeout=120)
    if blob is None:
        print("   PDF", err, e["pdf"])
        return None
    bump("pdfs_read")
    text = pdf_text(blob, max_pages=120 if kind == "first_day_decl" else 60)
    res = {"kind": kind, "url": e["pdf"], "date": e.get("date"), "desc": e.get("desc", "")[:300],
           "sentences": keep_sentences(text, limit=500),
           "votes": parse_votes(text) if kind == "vote" else []}
    save_json(path, res)
    return res


# ---------------------------------------------------------------------------
# 4b. SEC 8-Ks and their exhibits
# ---------------------------------------------------------------------------
SEC_ITEMS = {"1.01", "1.02", "1.03", "2.03", "2.04", "3.03", "7.01", "8.01"}
EX_OK = re.compile(r"support|debtor.in.possession|\bdip\b|forbearance|cooperation|backstop|term sheet|exchange|"
                   r"cleansing|restructuring|plan|press release|investor|lender presentation|disclosure", re.I)


def sec_filings(cik, days=540):
    j = W.sec_get(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json", as_json=True)
    if not j:
        return []
    r = j.get("filings", {}).get("recent", {})
    start = (TODAY - dt.timedelta(days=days)).isoformat()
    out = []
    for i, form in enumerate(r.get("form", [])):
        if form not in ("8-K", "8-K/A"):
            continue
        d = r["filingDate"][i]
        items = set((r.get("items", [""] * (i + 1))[i] or "").split(","))
        if d < start or not (items & SEC_ITEMS):
            continue
        out.append({"date": d, "acc": r["accessionNumber"][i], "doc": r["primaryDocument"][i], "items": sorted(items)})
    return out[:18]


def sec_exhibits(cik, acc):
    """Exhibit list from the filing index page: [(type, description, url)]."""
    nod = acc.replace("-", "")
    html = W.sec_get(f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{nod}/{acc}-index.htm")
    out = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", html or "", re.S | re.I):
        tds = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S | re.I)
        if len(tds) < 4:
            continue
        m = re.search(r'href="([^"]+)"', tds[2])
        typ = clean(re.sub("<[^>]+>", "", tds[3]))
        desc = clean(re.sub("<[^>]+>", "", tds[1]))
        if m and re.search(r"\.(htm|html|txt)$", m.group(1), re.I):
            out.append((typ, desc, "https://www.sec.gov" + m.group(1)))
    return out


def sec_docs(case):
    """Tagged sentences from a public company's recent 8-Ks (cached per filing)."""
    cik = case.get("cik")
    if not cik:
        return []
    docs = []
    if not ONLINE:                        # offline: whatever 8-Ks were read before
        for path in sorted(glob.glob(os.path.join(CACHE, "sec", "*.json"))):
            got = load_json(path, {}) or {}
            if any(f"/edgar/data/{int(cik)}/" in dd.get("url", "") for dd in got.get("docs", [])):
                docs += [dict(dd, date=got.get("date", "")) for dd in got.get("docs", [])]
        return docs
    for f in sec_filings(cik):
        path = os.path.join(CACHE, "sec", f"{f['acc']}.json")
        got = load_json(path)
        if got is None:
            if not ONLINE:
                continue
            got = {"date": f["date"], "items": f["items"], "docs": []}
            ex = sec_exhibits(cik, f["acc"])
            picks = []
            for typ, desc, url in ex:
                if typ.startswith("8-K") or typ.startswith("EX-99") or (typ.startswith("EX-10") and EX_OK.search(desc)):
                    picks.append((typ, desc, url))
            for typ, desc, url in picks[:5]:
                html = W.sec_get(url)
                if not html:
                    continue
                text = BeautifulSoup(html[:2_500_000], "lxml").get_text(" ")
                if typ.startswith("EX-10"):
                    text = text[:200_000]           # credit agreements are huge; the summary terms come first
                cleansing = bool(re.search(r"cleansing|material non.public information", text[:20000], re.I))
                got["docs"].append({"type": typ, "desc": desc, "url": url, "cleansing": cleansing,
                                    "sentences": keep_sentences(text, limit=300)})
            save_json(path, got)
            bump("sec_filings_read")
        for d in got.get("docs", []):
            d = dict(d)
            d["date"] = got.get("date", f["date"])
            docs.append(d)
    return docs


# ---------------------------------------------------------------------------
# 4c. What other trackers already saved: court RSS lines, newsletters, headlines
# ---------------------------------------------------------------------------
def rss_rows(case):
    nw = W.words(case["name"])[:2]
    rows = []
    for r in W.read_csv(os.path.join(ROOT, "data", "bankruptcy", "docket.csv")).to_dict("records"):
        if ment([nw], r.get("case_name", "")):
            rows.append({"date": str(r.get("entry_date", ""))[:10], "desc": clean(r.get("text", "")),
                         "url": r.get("link", ""), "court": r.get("court", ""), "case_no": r.get("case_number", "")})
    return rows


def newsletter_sentences(case, names):
    out = []
    for path in glob.glob(os.path.join(ROOT, "newsletters", "library", "*", "*.md")):
        try:
            text = open(path, encoding="utf-8").read()
        except Exception:
            continue
        if not ment(names, text):
            continue
        date = os.path.basename(path)[:10]
        src = os.path.basename(os.path.dirname(path)).replace("-", " ").title()
        rel = os.path.relpath(path, ROOT)
        on_topic = False                 # inside a "### <Company> ..." story, every paragraph counts
        for para in re.split(r"\n\s*\n", text):
            p = para.lstrip()
            if p.startswith("#"):
                on_topic = p.startswith("###") and ment(names, p)
                continue
            if p.startswith((">", "|")):
                continue
            if not on_topic and not ment(names, para):
                continue
            for s_ in sentences(para):
                t = tag(s_)
                if t and (on_topic or ment(names, s_)):
                    out.append({"s": s_, "tags": t, "date": date, "source": src, "url": rel, "kind": "newsletter"})
    # newsletters repeat the same line in the summary and the story: keep one copy
    seen, uniq = set(), []
    for x in sorted(out, key=lambda x: x["date"], reverse=True):
        k = x["s"][:80].lower()
        if k not in seen:
            seen.add(k)
            uniq.append(x)
    return uniq


def headlines(case):
    q = f'"{W.nice(case["name"])}" (creditors OR lenders OR "ad hoc" OR objection OR judge OR DIP OR bondholders)'
    r, err = get("https://news.google.com/rss/search",
                 params={"q": q + " when:120d", "hl": "en-US", "gl": "US", "ceid": "US:en"}, tries=2)
    if r is None:
        return []
    out = []
    nw = W.words(case["name"])[:2]
    for i in BeautifulSoup(r.content, "xml").find_all("item")[:40]:
        title = clean(i.title.text if i.title else "")
        src = clean(i.source.text) if i.find("source") else ""
        if src and title.endswith(" - " + src):
            title = title[: -len(src) - 3]
        if not ment([nw], title):
            continue
        pub = ""
        try:
            pub = parsedate_to_datetime(i.pubDate.text).date().isoformat()
        except Exception:
            pass
        t = tag(title)
        if t:
            out.append({"s": title, "tags": t, "date": pub, "source": src or "news",
                        "url": clean(i.link.text if i.link else ""), "kind": "news"})
    return out


# ===========================================================================
# 5. Pulling out the facts
# ===========================================================================
VOTE_LINE = re.compile(r"\bClass\s+(\d{1,2}[A-Z]?(?:-\d+)?)\b(.{0,160}?)((?:\d{1,3}(?:\.\d+)?\s?%.*?){2,})", re.I)
PCT = re.compile(r"(\d{1,3}(?:\.\d+)?)\s?%")


def parse_votes(text):
    """Voting declarations print one row per class: number accepting/rejecting and the % of
    holders (by number) and of dollars (by amount). Keep the first row we find per class."""
    out, seen = [], set()
    for line in (text or "").splitlines():
        m = VOTE_LINE.search(line)
        if not m:
            continue
        cls = m.group(1).upper()
        if cls in seen:
            continue
        pcts = [float(x) for x in PCT.findall(line[m.start(3):])]
        pcts = [p for p in pcts if p <= 100]
        if len(pcts) < 2:
            continue
        name = clean(re.sub(r"[\d$,.%()]+", " ", m.group(2)))[:60]
        verdict = "Accept" if re.search(r"\baccept", line[m.end():] + " " + m.group(0), re.I) else \
                  "Reject" if re.search(r"\breject", line[m.end():], re.I) else ""
        if len(pcts) >= 4:          # number accept, number reject, amount accept, amount reject
            num_acc, amt_acc = pcts[0], pcts[2]
        else:                        # most tables: number accept %, amount accept %
            num_acc, amt_acc = pcts[0], pcts[1]
        if not verdict:              # the Code test: 2/3 in amount and > 1/2 in number
            verdict = "Accept" if amt_acc >= 66.67 and num_acc > 50 else "Reject"
        seen.add(cls)
        out.append({"class": cls, "name": name, "num_accept_pct": num_acc, "amt_accept_pct": amt_acc, "result": verdict})
    return out[:20]


def vote_sentences(sents):
    out = []
    for x in sents:
        s = x["s"]
        if re.search(r"\d\s?%", s) and re.search(r"voted to (?:accept|reject)|accepted the plan|rejected the plan|"
                                                 r"votes cast|in amount|of (?:the )?(?:holders|ballots)", s, re.I):
            out.append(x)
    return out


def dip_terms(sents):
    """Best guesses at the DIP's key terms, each with the sentence it came from."""
    terms = {}
    dip = [x for x in sents if "dip" in x["tags"]]

    named = [x for x in dip if re.search(r"debtor.in.possession|\bDIP\b|bankruptcy (?:financing|loan)", x["s"], re.I)]

    def first(pattern, pick=None):
        r = re.compile(pattern, re.I)
        for x in sorted(named, key=lambda x: {"court": 0, "sec": 1, "newsletter": 2}.get(x.get("kind"), 3)):
            if r.search(x["s"]):
                return x
        return None

    # facility size: an amount written right next to "DIP financing" (or the other way round)
    amt = r"\$\s?\d[\d,]*(?:\.\d+)?\s*(?:billion|million|bn|mm|m|b)?"
    near = [re.compile(amt + r"\s*(?:in |of )?(?:new.money |senior secured |super.?priority |junior |multi.draw )*"
                       r"(?:debtor.in.possession|DIP|bankruptcy|post.?petition) (?:financing|loan|facility|term loan|credit)", re.I),
            re.compile(r"(?:debtor.in.possession|DIP|bankruptcy|post.?petition) (?:financing|loan|facility|term loan|credit)"
                       r"(?: facility)?[^.$]{0,60}?(?:of|totaling|up to|in the amount of|for)\s+(?:approximately |about )?" + amt, re.I)]
    rank = {"court": 0, "sec": 1, "newsletter": 2, "news": 3}
    best = None
    for x in dip:
        for r in near:
            m = r.search(x["s"])
            if not m:
                continue
            vals = money_values(m.group(0))
            if vals:
                k = (rank.get(x.get("kind"), 4), -vals[0])
                if best is None or k < best[0]:
                    best = (k, vals[0], x)
    if best:
        terms["Size"] = (W.money(best[1]), best[2])
    for label, pat in [("New money", r"new.money"), ("Roll-up", r"roll.?up|rolled.?up"),
                       ("Pricing", r"SOFR\s*\+|SOFR plus|\d\s?% per annum|\d\s?%.{0,20}\bPIK\b|\d+ basis points"),
                       ("Fees", r"commitment fee|backstop (?:fee|premium)|exit fee|upfront fee|closing fee"),
                       ("Lenders", r"(?:provided|funded|backstopped|committed|arranged) by|\b[A-Z][\w&]+(?: [A-Z][\w&]+)* will (?:also )?provide|from (?:certain of )?(?:its|the)\b|DIP lenders (?:are|include)"),
                       ("Milestones", r"milestones?.{0,80}\d+ days|no later than \d+ days|within \d+ days"),
                       ("Court approval", r"(?:approved|granted|entered).{0,60}(?:interim|final)|(?:interim|final) (?:approval|order).{0,40}(?:approved|granted|entered|received)")]:
        x = first(pat)
        if x:
            v = []
            if label in ("New money", "Roll-up"):      # the amount written right before / after the words
                m = re.search(r"(\$\s?\d[\d,.]*\s*(?:billion|million|bn|mm|m)?)[^$.;]{0,40}(?:" + pat + ")|(?:" + pat
                              + r")[^$.;]{0,40}?(\$\s?\d[\d,.]*\s*(?:billion|million|bn|mm|m)?)", x["s"], re.I)
                v = money_values(m.group(0)) if m else []
                if label == "Roll-up" and re.search(r"\bno roll.?up|without (?:a |any )?roll.?up|(?:not|n't) (?:include|contain|provide for) "
                                                    r"(?:a |any )?roll.?up", x["s"], re.I):
                    terms[label] = ("none", x)
                    continue
            terms[label] = (W.money(max(v)) if v else "", x)
    return terms


def support_level(sents):
    """'holders of approximately 89% of ...' style lines from RSA announcements."""
    out = []
    for x in sents:
        if "support" not in x["tags"]:
            continue
        for m in re.finditer(r"(?:holders? of|representing|hold(?:ing)?)\s+(?:approximately|more than|over|about|at least)?\s*"
                             r"(\d{1,3}(?:\.\d+)?)\s?%\s+of\s+(?:the\s+)?(?:aggregate\s+)?(?:outstanding\s+)?(?:principal amount of\s+)?"
                             r"(?:the\s+)?(?:Company['’]s\s+)?([^,;.()“”\"]{3,80})", x["s"], re.I):
            out.append({"pct": float(m.group(1)), "of": clean(m.group(2)), "src": x})
    seen, uniq = set(), []
    for o in out:
        k = (round(o["pct"]), o["of"][:25].lower())
        if k not in seen:
            seen.add(k)
            uniq.append(o)
    return uniq[:8]


SIDE_SUPPORT = re.compile(r"support|signed|signator|party to|entered into|backstop|commit|provid|fund|consent|agree", re.I)
SIDE_FIGHT = TAG_RE["fight"]


def fight_topic(s):
    t = s.lower()
    for k, pat in [("valuation", r"valuation|apart on value|worth|wipes? out|wiped out|undervalu"),
                   ("dip", r"debtor.in.possession|\bdip\b|financing"), ("sale", r"sale|bid|auction"),
                   ("adversary", r"lawsuit|sue|complaint|court order|injunction|litigat"),
                   ("rsa", r"excluded|left out|non.?pro.?rata|uptier|drop.?down|priming|double.?dip"),
                   ("plan", r"plan|release|confirm")]:
        if re.search(pat, t):
            return k
    return "other"


def analyze(case, entries, key_docs, sec, news, letters, rss, names=None):
    """Turn everything into: parties, fights, DIP terms, votes, quotes."""
    # every sentence we have, each with where it came from
    sents = []
    for d in sec:
        for x in d.get("sentences", []):
            sents.append({**x, "date": d.get("date", ""), "source": f"SEC {d.get('type', '')}".strip(),
                          "url": d.get("url", ""), "kind": "sec",
                          "cleansing": d.get("cleansing") and not str(d.get("type", "")).startswith("EX-10")})
    for k in key_docs:
        for x in k.get("sentences", []):
            x = dict(x, s=clean(strip_headers(x["s"])))
            sents.append({**x, "date": k.get("date", ""), "source": KIND_LABEL.get(k["kind"], k["kind"]),
                          "url": k.get("url", ""), "kind": "court"})
    sents += letters + news
    sents = [x for x in sents if not boilerplate(x["s"]) and len(x["s"]) <= 450]

    # --- fights from the docket itself
    fights, seen = [], set()
    for e in entries + rss:
        k = kind_of(e["desc"])
        if k not in ("objection", "joinder", "adversary", "discovery", "examiner") or PAPERWORK.match(e["desc"]):
            continue
        who = filer_party(e["desc"]) or ("Unknown filer" if k != "adversary" else "Plaintiff")
        tgt = target_of(e["desc"]) if k in ("objection", "joinder") else k
        dk = (who.lower()[:40], tgt, e.get("date", "")[:7])
        if dk in seen:
            continue
        seen.add(dk)
        fights.append({"date": e.get("date", ""), "who": who, "kind": KIND_LABEL.get(k, k), "against": TARGET_LABEL.get(tgt, tgt),
                       "target": tgt, "text": cell(e["desc"], 260), "url": e.get("url") or e.get("pdf", ""),
                       "soft": k == "joinder"})
    fights.sort(key=lambda f: f["date"], reverse=True)

    # --- parties and which side they are on
    parties = {}

    def add_party(p, side, src):
        if not p or p == "Debtors":
            return
        kk = party_key(p)
        if kk not in parties:
            parties[kk] = {"name": p, "support": 0, "fight": 0, "mentions": 0, "sources": set()}
        q = parties[kk]
        q["mentions"] += 1
        q["sources"].add(src)
        if side:
            q[side] += 1

    for f in fights:
        add_party(f["who"], "fight" if not f["soft"] else None, "docket")
    for e in entries + rss:
        for p in parties_in(e["desc"]):
            add_party(p, None, "docket")
    for x in sents:
        ps = parties_in(x["s"])
        side = "fight" if SIDE_FIGHT.search(x["s"]) else "support" if SIDE_SUPPORT.search(x["s"]) else None
        for p in ps:
            add_party(p, side, x.get("kind", ""))
    plist = []
    for p in parties.values():
        if p["name"] in ("Unknown filer", "Plaintiff"):
            continue
        side = ("pushing back" if p["fight"] > p["support"] else
                "with the company" if p["support"] > 0 else "watching")
        plist.append({"name": p["name"], "side": side, "mentions": p["mentions"], "fight": p["fight"],
                      "support": p["support"], "sources": sorted(p["sources"])})
    plist.sort(key=lambda p: (-(p["fight"] + p["support"]), -p["mentions"]))

    # --- milestones from the docket
    milestones = []
    for e in sorted(entries + rss, key=lambda e: e.get("date", "")):
        k = kind_of(e["desc"])
        if k in ("first_day_decl", "committee", "confirm_order", "vote", "rsa") or \
           (k == "dip" and re.search(r"\b(?:interim|final) order\b", e["desc"], re.I)) or \
           (k == "plan" and re.search(r"order (?:approving|conditionally approving).{0,40}disclosure|filed.{0,20}plan|"
                                      r"^(?:joint )?(?:chapter 11 )?plan", e["desc"], re.I)) or \
           (k == "sale" and re.search(r"order", e["desc"], re.I)):
            milestones.append({"date": e.get("date", ""), "kind": KIND_LABEL.get(k, k), "text": cell(e["desc"], 220),
                               "url": e.get("pdf") or e.get("url", ""), "free_pdf": bool(e.get("pdf"))})
    # one per kind per month is plenty
    ms, seen = [], set()
    for m in milestones:
        k = (m["kind"], m["date"][:7], m["text"][:30])
        if k not in seen:
            seen.add(k)
            ms.append(m)

    votes = []
    for k in key_docs:
        votes += k.get("votes") or []

    # --- best quotes: fights first, then groups/support, then DIP, newest first, varied sources
    def score(x):
        t = set(x["tags"])
        s = 3 * ("fight" in t) + 2 * ("group" in t) + 2 * ("support" in t) + 1.5 * ("vote" in t) + ("dip" in t) + 0.5 * ("cause" in t)
        s += 0.75 * ("plan" in t) + 0.75 * ("distress" in t) + 0.5 * ("market" in t) + 0.5 * bool(money_values(x["s"]))
        s += 2 if x.get("cleansing") else 0
        src = x.get("source", "")
        s += {"newsletter": 1.0, "news": 0.5, "court": 1.0}.get(x.get("kind"), 0)
        s += 0.5 if "EX-99" in src else -1.5 if "EX-10" in src else 0
        s -= 2 if len(DEFINED.findall(x["s"])) >= 4 else 0     # a wall of defined terms reads badly out loud
        s += 1 if parties_in(x["s"]) else 0
        return s
    ranked = sorted(sents, key=lambda x: (score(x), x.get("date", "")), reverse=True)
    quotes, seen, per_src = [], set(), {}
    for x in ranked:
        if score(x) < 1.25:
            break
        k = x["s"][:70].lower()
        if k in seen or per_src.get(x.get("url"), 0) >= 3:
            continue
        seen.add(k)
        per_src[x.get("url")] = per_src.get(x.get("url"), 0) + 1
        quotes.append(x)
        if len(quotes) >= 10:
            break
    names = names or [name_words(case["name"])]
    cause = [x for x in sents if x.get("kind") == "court" and "cause" in x["tags"]][:4]
    pri = {"newsletter": 0, "news": 1, "sec": 2}
    fight_lines = [x for x in sorted(sorted(sents, key=lambda x: x.get("date", ""), reverse=True),
                                     key=lambda x: pri.get(x.get("kind"), 3))
                   if "fight" in x["tags"] and x.get("kind") in ("newsletter", "news", "sec")
                   and (SEC_FIGHT.search(x["s"]) if x.get("kind") == "sec" else ment(names, x["s"]))][:5]
    cleansing = [d for d in sec if d.get("cleansing") and (re.search(r"cleansing", d.get("desc", ""), re.I)
                                                           or str(d.get("type", "")).startswith("EX-99"))]

    return {
        "parties": plist[:14], "fights": fights[:30], "milestones": ms[-25:],
        "dip": {k: {"value": v[0], "quote": v[1]["s"], "url": v[1].get("url", ""), "source": v[1].get("source", "")}
                for k, v in dip_terms(sents).items()},
        "support": [{"pct": s["pct"], "of": s["of"], "quote": s["src"]["s"], "url": s["src"].get("url", "")}
                    for s in support_level(sents)],
        "votes": votes, "vote_lines": [{"quote": x["s"], "url": x.get("url", ""), "source": x.get("source", "")}
                                       for x in vote_sentences(sents)[:4]],
        "quotes": [{"quote": x["s"], "date": x.get("date", ""), "source": x.get("source", ""),
                    "url": x.get("url", ""), "tags": x["tags"]} for x in quotes],
        "cause": [{"quote": x["s"], "url": x.get("url", "")} for x in cause],
        "fight_lines": [{"quote": x["s"], "url": x.get("url", ""), "source": x.get("source", ""), "date": x.get("date", ""),
                         "about": fight_topic(x["s"])} for x in fight_lines],
        "cleansing": [{"date": d.get("date"), "url": d.get("url"), "desc": d.get("desc")} for d in cleansing][:4],
    }


# ===========================================================================
# 6. Writing it up
# ===========================================================================
def lnk(text, url):
    if not url:
        return cell(text)
    if not url.startswith("http"):
        url = "../../../" + url           # repo file, linked from data/warroom/cases/ and data/docket/
    return f"[{cell(text)}]({url})"


def one_look(case, a, docket):
    """The fight in plain English, 3-5 bullets, built from what was found."""
    L = []
    allies = [p["name"] for p in a["parties"] if p["side"] == "with the company"][:4]
    foes = [p["name"] for p in a["parties"] if p["side"] == "pushing back"][:4]
    sup = a["support"][:2]
    who = "the debtors" if case.get("stage") in ("ch11", "confirmed") else "the company"
    comp = f"**Company side:** {who}" + (f", backed by {', '.join(allies)}" if allies else "")
    if sup:
        comp += " (RSA support: " + "; ".join(f"{s['pct']:g}% of {s['of']}" for s in sup) + ")"
    L.append(comp + ".")
    hard = [f for f in a["fights"] if not f["soft"]]
    if hard or foes:
        by = {}
        for f in hard:
            by.setdefault(f["who"], set()).add(f["against"])
        txt = "; ".join(f"{w} (against the {', '.join(sorted(t))})" for w, t in list(by.items())[:4])
        L.append("**Pushing back:** " + (txt if txt else ", ".join(foes)) + ".")
    elif a.get("fight_lines"):
        x = a["fight_lines"][0]
        L.append(f"**Pushing back (from {x['source']}):** \"{cell(x['quote'], 220)}\"")
    elif case.get("stage") in ("ch11", "confirmed"):
        L.append("**Pushing back:** no formal objections found in the free records yet. In a pre-pack with a big RSA "
                 "that is normal; the fight, if any, is with the classes left out of the deal.")
    else:
        L.append("**Pushing back:** no court case yet. Out of court, watch for a creditor cooperation agreement, lenders "
                 "left out of an exchange (uptier / drop-down) and lawsuits from them.")
    if hard:
        cnt = {}
        for f in hard:
            cnt[f["target"]] = cnt.get(f["target"], 0) + 1
        top = sorted(cnt.items(), key=lambda kv: -kv[1])[:3]
        L.append("**Flashpoints:** " + ", ".join(f"{TARGET_LABEL.get(k, k)} ({n} filing{'s' if n > 1 else ''})" for k, n in top) + ".")
    if a["dip"].get("Size"):
        d = a["dip"]
        bits = [f"{d['Size']['value']} DIP"]
        if d.get("New money", {}).get("value"):
            bits.append(f"{d['New money']['value']} new money")
        if d.get("Roll-up"):
            rv = d["Roll-up"]["value"]
            bits.append("no roll-up" if rv == "none" else "with a roll-up" + (f" of {rv}" if rv else ""))
        L.append("**Money:** " + ", ".join(bits) + ".")
    if a["votes"]:
        acc = [v["class"] for v in a["votes"] if v["result"] == "Accept"]
        rej = [v["class"] for v in a["votes"] if v["result"] == "Reject"]
        L.append(f"**Votes:** {len(acc)} class(es) accepted" + (f", {len(rej)} rejected (classes {', '.join(rej)})" if rej else "") + ".")
    if docket and docket.get("url"):
        L.append(f"**Docket:** [{docket['name']} ({docket['number']}, {docket['court']})]({docket['url']}), free on CourtListener.")
    return L


def questions(case, a):
    q = []
    name = W.nice(case["name"])
    hard = [f for f in a["fights"] if not f["soft"]]
    foes = [p["name"] for p in a["parties"] if p["side"] == "pushing back"]
    if hard:
        f = hard[0]
        q.append(f"Why would {f['who']} object to the {f['against']} at {name}? What are they really trying to get?")
    if any(f["target"] == "dip" for f in hard) or (a["dip"].get("Roll-up") or {}).get("value", "none") != "none":
        q.append("Walk me through this DIP: how much is new money vs roll-up, and why does a roll-up upset unsecured creditors?")
    if a["support"]:
        s = a["support"][0]
        q.append(f"The RSA has {s['pct']:g}% of {s['of']}. Who is NOT in the deal, and what leverage do they have?")
    if any(p["name"].startswith("Unsecured creditors") for p in a["parties"]):
        q.append("What does the creditors' committee want here, and what claims could it threaten to bring (lien challenges, "
                 "fraudulent transfer, releases)?")
    if a["votes"]:
        rej = [v for v in a["votes"] if v["result"] == "Reject"]
        q.append("A class rejected the plan: how can the company still confirm it (cramdown, absolute priority rule)?" if rej else
                 "Every voting class accepted. Who could still object at confirmation, and on what grounds?")
    if not hard and a.get("fight_lines"):
        x = a["fight_lines"][0]
        topic = TARGET_LABEL.get(x["about"], "") if x["about"] != "valuation" else "valuation"
        q.append(f"The press says: \"{cell(x['quote'], 140)}\" Who wins that fight, and why?"
                 + (f" (Hint: it is a {topic} fight.)" if topic and x["about"] != "other" else ""))
    if foes and len(q) < 5:
        q.append(f"If you represented {foes[0]}, what would you ask the company for, and what is your fallback?")
    if not q:
        q.append(f"Read the first-day declaration for {name}: what went wrong, and who is lending the DIP?")
    return q[:5]


def brief_md(case, a, docket, health, heading="## Court docket: who is fighting whom"):
    L = [heading, ""]
    srcs = []
    if docket:
        srcs.append("CourtListener (free PACER archive)")
    if health.get("rss"):
        srcs.append("court RSS")
    if health.get("sec"):
        srcs.append("SEC 8-Ks")
    if health.get("letters"):
        srcs.append("your newsletters")
    if health.get("news"):
        srcs.append("headlines")
    L.append(f"_Read automatically from {', '.join(srcs) or 'no free source yet'} on {TODAY.isoformat()}. "
             "Quotes are verbatim; the sorting into sides is a machine guess, so click through before you cite it._")
    L.append("")
    L += ["### The fight in one look", ""] + [f"- {x}" for x in one_look(case, a, docket)] + [""]

    if a["parties"]:
        L += ["### Who's who", "", "| Party | Side (machine guess) | Seen in |", "|---|---|---|"]
        for p in a["parties"][:10]:
            L.append(f"| {cell(p['name'], 90)} | {p['side']} | {', '.join(p['sources'])} |")
        L.append("")

    hard = [f for f in a["fights"]]
    if hard:
        L += ["### Objections and lawsuits (newest first)", "",
              "| Date | Who | Against | Filing |", "|---|---|---|---|"]
        for f in hard[:15]:
            who = f["who"] + (" (joinder / reservation of rights)" if f["soft"] else "")
            L.append(f"| {f['date']} | {cell(who, 70)} | {f['against']} | {lnk(f['text'], f['url'])} |")
        L.append("")
        kinds = []
        for f in hard + [{"target": x["about"]} for x in a.get("fight_lines", [])]:
            if f["target"] not in kinds and WHY.get(f["target"]):
                kinds.append(f["target"])
        if kinds:
            L += ["**Why these fights matter:**", ""] + [f"- *{TARGET_LABEL[k].capitalize()}:* {WHY[k]}" for k in kinds[:4]] + [""]

    if a["dip"]:
        L += ["### DIP terms (from the filings)", "", "| Term | Value | What the filing says |", "|---|---|---|"]
        for k in ["Size", "New money", "Roll-up", "Pricing", "Fees", "Lenders", "Milestones", "Court approval"]:
            if k in a["dip"]:
                d = a["dip"][k]
                L.append(f"| {k} | {d['value'] or ''} | {lnk(d['quote'][:230], d['url'])} |")
        L.append("")

    if a["support"]:
        L += ["### Who signed up (RSA / support levels)", ""]
        for s in a["support"][:5]:
            L.append(f"- **{s['pct']:g}%** of {s['of']}: {lnk(s['quote'][:200], s['url'])}")
        L.append("")

    if a["votes"] or a["vote_lines"]:
        L += ["### Plan votes", ""]
        if a["votes"]:
            L += ["Acceptance needs 2/3 of the dollars AND more than half the holders voting in each class.", "",
                  "| Class | Who | % of holders accepting | % of dollars accepting | Result |", "|---|---|---|---|---|"]
            for v in a["votes"]:
                L.append(f"| {v['class']} | {cell(v['name'], 50)} | {v['num_accept_pct']:g}% | {v['amt_accept_pct']:g}% | **{v['result']}** |")
            L.append("")
        for v in a["vote_lines"][:3]:
            L.append(f"- {lnk(v['quote'][:240], v['url'])}")
        L.append("")

    if a["cleansing"]:
        L += ["### Cleansing materials (private offers made public)", "",
              "Before creditors who signed NDAs can trade again, the company must publish what it told them. These "
              "8-K exhibits show the company's offer and the creditor group's counter-offer side by side: the best free "
              "look at a negotiation.", ""]
        for c in a["cleansing"]:
            L.append(f"- {c['date']}: {lnk(c['desc'] or 'cleansing materials', c['url'])}")
        L.append("")

    if a["quotes"]:
        L += ["### In their own words", ""]
        for x in a["quotes"][:8]:
            L.append(f"- \"{cell(x['quote'], 300)}\" ({lnk(x['source'] + (' ' + x['date'] if x['date'] else ''), x['url'])})")
        L.append("")

    if a["cause"]:
        L += ["### What went wrong (the company's own first-day story)", ""]
        for x in a["cause"][:3]:
            L.append(f"- {lnk(cell(x['quote'], 260), x['url'])}")
        L.append("")

    if a["milestones"]:
        L += ["### Docket milestones", "", "| Date | What | Filing |", "|---|---|---|"]
        for m in reversed(a["milestones"][-12:]):
            L.append(f"| {m['date']} | {m['kind']}{' (free PDF)' if m['free_pdf'] else ''} | {lnk(m['text'], m['url'])} |")
        L.append("")

    L += ["### Interview questions from this fight", ""] + [f"{i}. {q}" for i, q in enumerate(questions(case, a), 1)] + [""]
    return "\n".join(L)


START, END = "<!-- docket:start -->", "<!-- docket:end -->"


def inject(case_path, section):
    """Put the docket section into the war room case file (replacing an older one)."""
    if not os.path.exists(case_path):
        return False
    md = open(case_path, encoding="utf-8").read()
    md = re.sub(re.escape(START) + r".*?" + re.escape(END) + r"\n*", "", md, flags=re.S)
    block = f"{START}\n{section}\n{END}\n\n"
    for anchor in ("## Timeline", "## Advisors", "## Newsletter coverage", "## Headlines", "## What to watch next"):
        i = md.find("\n" + anchor)
        if i >= 0:
            md = md[: i + 1] + block + md[i + 1:]
            break
    else:
        md = md.rstrip() + "\n\n" + block
    with open(case_path, "w", encoding="utf-8") as f:
        f.write(md)
    return True


# ===========================================================================
# 7. Run
# ===========================================================================
def pick_cases(cfg, only=None):
    rows = W.read_csv(os.path.join(WAR, "cases.csv")).to_dict("records")
    n = int(cfg.get("docket_cases", 12))
    live = [r for r in rows if str(r.get("stage")) in ("ch11", "rsa", "lme", "stressed", "confirmed")
            and os.path.exists(os.path.join(WAR, "cases", f"{r.get('slug')}.md"))]
    live.sort(key=lambda r: (str(r.get("featured")).lower() != "true", -float(r.get("score") or 0)))
    if only:
        live = [r for r in live if only.lower() in str(r.get("slug", "")).lower()]
    out, taken = [], []
    for r in live:
        if len(out) >= n:
            break
        nw = name_words(r.get("name", ""))[:2]
        if any(W.mentions(t, r.get("name", "")) for t in taken):
            continue                      # "Apollo-Backed Brightspeed" is the same case as "Brightspeed"
        taken.append(nw)
        r = {k: ("" if str(v) == "nan" else v) for k, v in r.items()}
        r["cik"] = int(float(r["cik"])) if r.get("cik") else None
        out.append(r)
    return out


def run(offline=False, only=None):
    global ONLINE
    ONLINE = not offline
    W.SEC_OK = not offline
    cfg = W.load_cfg()
    aliases = cfg.get("aliases", {})
    os.makedirs(OUT, exist_ok=True)
    cases = pick_cases(cfg, only)
    print(f"Docket reader: {len(cases)} cases")
    def stale(c):                         # court lookups go to the case with the oldest saved docket first
        got = load_json(os.path.join(CACHE, "cl", f"case_{c['slug']}.json"), {}) or {}
        return got.get("fetched", "")
    cl_order = {c["slug"]: i for i, c in enumerate(sorted(cases, key=stale))}
    summary = []
    for case in sorted(cases, key=lambda c: cl_order[c["slug"]]):
        slug = case["slug"]
        print(f"- {case['name']} ({case['stage']})")
        names = [name_words(case["name"])] + [name_words(a) for a in aliases.get(case["name"], [])]
        names += [name_words(b) for b in str(case.get("bond_names") or "").split(";") if b.strip()]
        names = [n for i, n in enumerate(names) if n and n not in names[:i]]
        health = {}

        # court docket (CourtListener), cached per case so an outage keeps yesterday's view
        cl_path = os.path.join(CACHE, "cl", f"case_{slug}.json")
        cl = load_json(cl_path, {}) or {}
        if ONLINE and case["stage"] in ("ch11", "confirmed", "rsa") and cl.get("fetched") != TODAY.isoformat():
            d = cl_find_docket(case)
            if d:
                ents = cl_entries(d["id"])
                if ents:
                    cl = {"docket": d, "entries": ents, "fetched": TODAY.isoformat()}
                    save_json(cl_path, cl)
                    bump("courtlistener_dockets")
        docket, entries = cl.get("docket"), cl.get("entries", [])
        health["court"] = len(entries)
        key_docs = []
        wanted = {"first_day_decl": 1, "vote": 2, "dip": 2}
        for e in sorted(entries, key=lambda e: e.get("date", "")):
            k = kind_of(e["desc"])
            if k == "dip" and not re.search(r"\bmotion\b|\border\b", e["desc"], re.I):
                continue
            if wanted.get(k, 0) > 0 and e.get("pdf"):
                doc = read_key_doc(e, k)
                if doc:
                    key_docs.append(doc)
                    wanted[k] -= 1
        rss = rss_rows(case)
        health["rss"] = len(rss)
        sec = sec_docs(case) if case.get("cik") else []
        health["sec"] = len(sec)
        letters = newsletter_sentences(case, names)
        health["letters"] = len(letters)
        news = headlines(case) if ONLINE else []
        health["news"] = len(news)

        a = analyze(case, entries, key_docs, sec, news, letters, rss, names)
        section = brief_md(case, a, docket, health)
        with open(os.path.join(OUT, f"{slug}.md"), "w", encoding="utf-8") as f:
            f.write(f"# {case['name']}: docket brief ({TODAY.isoformat()})\n\n"
                    + section.replace("## Court docket: who is fighting whom", "", 1).lstrip()
                    + f"\nFull case file: [data/warroom/cases/{slug}.md](../warroom/cases/{slug}.md)\n")
        save_json(os.path.join(OUT, f"{slug}.json"),
                  {"slug": slug, "name": case["name"], "date": TODAY.isoformat(), "docket": docket,
                   "one_look": one_look(case, a, docket), "questions": questions(case, a), "health": health,
                   "why": {k: WHY[k] for k in {f["target"] for f in a["fights"]} | {x["about"] for x in a["fight_lines"][:2]}
                          if WHY.get(k)}, **a})
        inject(os.path.join(WAR, "cases", f"{slug}.md"), section)
        print(f"   court entries {health['court']}, key PDFs {len(key_docs)}, RSS {health['rss']}, SEC docs {health['sec']}, "
              f"newsletter lines {health['letters']}, headlines {health['news']} -> {len(a['fights'])} fights, "
              f"{len(a['parties'])} parties, DIP terms {len(a['dip'])}, votes {len(a['votes'])}")
        summary.append((case, a, docket, health))

    # LATEST.md: every case's fight in one page (the Monday email picks this up)
    L = [f"# Docket reader: who is fighting whom ({TODAY.isoformat()})", "",
         "The court fights in each live war room case: objections, creditor groups, DIP terms and plan votes, read from "
         "free court records (CourtListener), SEC 8-Ks, your newsletters and headlines. Full detail sits in each case file "
         "and in Pitch HQ.", ""]
    for case, a, docket, health in summary:
        nf = len([f for f in a["fights"] if not f["soft"]])
        L.append(f"## {case['name']} ({W.STAGES.get(case['stage'], (case['stage'],))[0]})")
        L.append("")
        L += [f"- {x}" for x in one_look(case, a, docket)]
        L.append(f"- {nf} objection(s) / lawsuit(s) on file · [docket brief]({case['slug']}.md) · "
                 f"[case file](../warroom/cases/{case['slug']}.md)")
        L.append("")
    cl_note = ("CourtListener: " + ("working" if CL_STATE["ok"] else
               f"not reachable ({CL_STATE['err'] or 'no calls'}); add a free API token as repo secret COURTLISTENER_TOKEN"
               if CL_STATE["ok"] is False else f"not used ({CL_STATE['err'] or 'no Chapter 11 cases'})"))
    L += ["---", f"_Health: {len(summary)} cases · {CL_STATE['calls']} CourtListener calls · {cl_note} · "
          f"{HEALTH.get('pdfs_read', 0)} new court PDFs read · {HEALTH.get('sec_filings_read', 0)} new 8-Ks read._", ""]
    with open(os.path.join(OUT, "LATEST.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    os.makedirs(os.path.join(OUT, "reports"), exist_ok=True)
    with open(os.path.join(OUT, "reports", f"{TODAY.isoformat()}.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    print(cl_note)
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--offline", action="store_true", help="no internet: rebuild from the cache only")
    ap.add_argument("--only", help="only cases whose slug contains this text")
    a = ap.parse_args()
    run(offline=a.offline, only=a.only)
    sys.exit(0)
