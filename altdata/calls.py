"""
calls.py: the "earnings call lie detector". Scores what executives SAY on earnings calls.

THE IDEA (plain English)
    Press releases and 10-Ks are written by lawyers. The analyst Q&A on an earnings call is
    the one place executives speak live, under pressure, to people who know the business.
    Research has found real tells in that live talk:
      * Larcker & Zakolyukina (2012, "Detecting Deceptive Discussions in Conference Calls"):
        executives whose numbers were later restated used more "extreme positive" words
        ("fantastic", "tremendous"), more "general knowledge" phrases ("as you know"),
        fewer references to shareholder value, and (CFOs) more negations. A strategy shorting
        the CFO-language signal earned roughly -4% to -11% a year of abnormal returns.
      * Gow, Larcker & Zakolyukina (2021, "Non-Answers During Conference Calls"): about 11%
        of analyst questions get a non-answer ("we don't break that out", "too early to say",
        "we'll follow up offline"); non-answers cluster where managers have something to hide
        (competition, before raising money).
      * Analysts re-asking the same question ("just to clarify...", "I didn't hear you repeat
        the 20% target...") is the market's own evasion detector.
    No single call "proves" anything. What matters is CHANGE: the same CEO suddenly hedging twice
    as much as in the last 8 calls, dodging more questions, or quietly dropping a talking point
    or a numeric target they repeated every quarter. That is what this file measures.

WHERE THE TRANSCRIPTS COME FROM (free, no key)
    The open "defeatbeta" dataset on Hugging Face (license ODC-BY): ~240,000 verbatim US
    earnings call transcripts from 2005 to this week, split by speaker, refreshed daily.
    https://huggingface.co/datasets/defeatbeta/yahoo-finance-data (file stock_earning_call_transcripts)
    It is one 2.3 GB file sorted by ticker. We either download it once per run (market-wide scan)
    or read only the slices we need straight from the web with DuckDB (a few tickers).

WHAT IT MEASURES (per call; "per 1k" = per 1,000 words)
    Prepared remarks (scripted):   hedging, net tone, extreme-positive words
    Management Q&A answers (live): hedging, net tone, "general knowledge" phrases, negations,
                                   shareholder-value talk, non-answer rate, low-relevance answers
    Analysts:                      skeptical language, re-asks, net tone
    Script gap:                    prepared-remarks tone minus Q&A tone (polished script, nervous Q&A)
    Then each number is compared with the SAME company's previous calls (a z-score: how many
    "normal wiggles" away from its own average) and blended into a 0-100 shift score
    (ranked against every call scored: 90 = a bigger shift toward evasive than 90% of calls, 50 = typical).

    Talking points: 3-word phrases management said in at least 3 of the last 4 calls but not
    this time (reuses langdiff's phrase engine), new phrases, and numeric commitments from last
    call ("we expect margins of 30% by 2027") that were not repeated.

HOW TO RUN (normally GitHub runs calls_watch.py for you)
    python -m altdata.calls PODD
"""
import json
import os
import re
import sys
import time
from collections import Counter, defaultdict

import pandas as pd
import requests

from . import langdiff

DATASET = "https://huggingface.co/datasets/defeatbeta/yahoo-finance-data/resolve/main"
SOURCE_URL = f"{DATASET}/data/US/stock_earning_call_transcripts.parquet"
SPEC_URL = f"{DATASET}/spec.json"

# A call with fewer paragraphs or words than this is a stub (the source sometimes has only the
# first page of a call). We skip those instead of scoring half a call.
MIN_PARAS = 20
MIN_WORDS = 2500

# ---------------------------------------------------------------------------
# Word lists. Edit freely. "*" at the end = any ending (uncertain* = uncertainty, uncertainties).
# Multi-word phrases are fine. These are SPOKEN-language lists (calls != 10-Ks).
# ---------------------------------------------------------------------------
HEDGE = ["we believe", "i believe", "we think", "i think", "maybe", "perhaps", "probably",
         "possibly", "potentially", "kind of", "sort of", "somewhat", "i guess", "hopefully",
         "we hope", "might", "could", "uncertain*", "unclear", "we'll see", "we will see",
         "remains to be seen", "too early", "it depends", "depending on", "not sure",
         "assum*", "try to", "trying to", "fluid", "roughly", "approximately", "more or less",
         "to some extent", "to some degree", "in some ways", "if and when", "we'd expect",
         "should be", "we would expect", "tough to", "hard to"]

EXTREME_POS = ["fantastic", "phenomenal", "tremendous*", "incredibl*", "unbelievabl*", "amazing*",
               "extraordinar*", "exceptional*", "outstanding", "spectacular", "superb", "terrific",
               "remarkabl*", "unprecedented", "stellar", "blowout", "awesome", "best-ever",
               "best ever", "massive*", "enormous*", "huge", "thrilled", "exhilarat*", "unmatched"]

GENERAL_KNOWLEDGE = ["as you know", "you all know", "as everyone knows", "everybody knows",
                     "everyone knows", "as we all know", "as you all know", "you guys know",
                     "of course", "obviously", "clearly", "needless to say", "it's no secret",
                     "as i said", "as we've said", "as we said", "as i mentioned", "as we mentioned",
                     "as i've said", "as you can imagine", "frankly", "honestly", "to be honest",
                     "candidly", "believe me", "trust me"]

NEGATION = [r"\bno\b", r"\bnot\b", r"\bnever\b", r"\bnothing\b", r"\bnone\b", r"\bnobody\b",
            r"\bneither\b", r"\bnor\b", r"\bcannot\b", r"n't\b"]

SHAREHOLDER_VALUE = ["shareholder value", "stockholder value", "value creation", "create value",
                     "creating value", "shareholder return*", "return capital", "returning capital",
                     "total shareholder return", "per share value", "long-term value"]

# Non-answers, in the three families Gow, Larcker & Zakolyukina use.
NONANSWER = {
    "refuse": [
        r"we (do not|don't) (disclose|break (that |those |it |this )?out|split (that |it )?out|give|provide|comment|guide|report|share)",
        r"(we're|we are|i'm|i am) not going to (comment|get into|give|provide|disclose|break|guide|speculate|go into|parse|quantify|talk about|share)",
        r"not going to (comment|get into|speculate|go there)",
        r"we (won't|will not) (comment|get into|speculate|be providing|provide|disclose|break)",
        r"(decline|prefer not|rather not|not prepared|reluctant) to (comment|say|get into|discuss|speculate|go into|quantify)",
        r"not (something|a number|a metric|a figure|data) (that )?we (disclose|share|break out|provide|give|talk about|comment on)",
        r"(we're|we are) not (guiding|providing guidance|giving guidance|updating guidance|providing (that|any) (detail|color|number))",
        r"(don't|do not) want to (get ahead|speculate|front-run|get into|go into|parse|get too far ahead)",
        r"(can't|cannot) (comment|talk about|disclose|get into|share|go into|be specific)",
        r"(i'd|i would) (rather|prefer) not",
        r"not (prepared|ready) to (talk|give|share|provide|discuss)",
        r"we haven't (disclosed|broken out|given)",
        r"(won't|will not|wouldn't) (give|provide) (you )?(a |any )?(specific|number|guidance|breakdown)",
    ],
    "unable": [
        r"too (early|soon) to (say|tell|comment|know|predict|quantify|call|give|be|draw)",
        r"(i|we) (don't|do not) (know|have (that|the|those|a) (number|data|detail|details|figure|breakdown|split|in front))",
        r"(hard|difficult|tough|impossible) to (say|tell|predict|quantify|know|handicap|pinpoint|forecast|estimate)",
        r"(don't|do not) have (a lot of|much|good|great|full|perfect|any|clear) visibility",
        r"not (in a position|able) to (say|comment|quantify|give|provide|answer)",
        r"remains to be seen",
        r"we'll (have to )?(see how|wait and see)",
        r"(can't|cannot) (quantify|predict|say|tell you)",
        r"(it's|it is) (just )?(premature|early days)",
    ],
    "after_call": [
        r"(get|come) back to you",
        r"follow up (with you )?(offline|after the call|separately|later)",
        r"take (that|it|this) offline",
        r"(more|update) (on that|detail|details|color) (at|on|in) (our|the) (investor day|analyst day|next call|next quarter|capital markets day|q4 call|year-end call)",
        r"(we'll|we will) (cover|address|talk about|give|provide) (that|this|more) (at|on|in|when) (our|the|we) ",
        r"(at|on) (our|the) (upcoming )?(investor|analyst|capital markets) day",
        r"when we (report|give|provide) (our )?(fourth|full|q4|year-end|annual)",
    ],
}

# Analysts pushing back. Rising skepticism is a tell even when management sounds fine.
ANALYST_SKEPTIC = ["push back", "pushback", "reconcile", "disconnect", "skeptic*", "concern*", "worr*",
                   "confus*", "help me understand", "help us understand", "i'm still not",
                   "i'm not sure i", "why should", "what gives you (the )?confidence", "how confident",
                   "devil's advocate", "bear case", "bears", "struggl*", "investors are (worried|concerned|asking)",
                   "credibility", "conservative enough", "de-risk*", "what went wrong", "surprised",
                   "disappoint*", "frustrat*", "slippage", "miss", "cut", "lower", "pressure",
                   "risk", "visibility", "sustainab*", "one-time", "one-off", "pull forward", "pull-forward",
                   "channel inventory", "destock*", "competitor*", "share loss", "losing share"]

# An analyst re-asking (= the first answer didn't answer).
REASK = [r"just to (clarify|be clear|follow up on that|confirm|make sure|push)",
         r"to ask (it|that|the question) (a little |a bit )?(different(ly)?|another way)",
         r"let me (ask|try|put) (it|that|the question) (a little |a bit )?(different(ly)?|another way)",
         r"(i guess|maybe) (what i'm|i'm|the question is|what i was) (really )?(asking|trying to get at|getting at)",
         r"(you|i) did(n't| not) (hear|mention|say|repeat|reiterate)",
         r"did not hear", r"didn't hear",
         r"sorry to (press|push|beat|belabor|harp)", r"to press (you )?(on|a bit|a little)",
         r"(coming|going|circle|circling) back to", r"you didn't (answer|address)",
         r"not (quite|really|exactly) what i (asked|was asking|meant)",
         r"maybe i'll (ask|try)", r"i'll try (again|one more)", r"one more (try|time) on",
         r"is that still (a )?(valid|the right|right|true|good|the target|on the table)",
         r"are you (still )?(comfortable|committed|reiterating|standing by)",
         r"why (wouldn't|didn't|won't|not) you", r"(still|any) (reiterate|reaffirm)"]

# Things NOT to count as "key terms" when checking if an answer addressed the question.
GENERIC = set("""thanks thank question questions quarter quarters year years think thinking maybe just
guys color talk talking little give giving sense help know want going could would should really
morning afternoon evening good great congrats congratulations nice follow first second third last next
there their about around wondering wonder curious kind sort bit things thing comment comments
update give provide perhaps also like lots look looking said saying ask asking right point able
much many well make made sure time today call calls taking take back mean hear heard trying
other another these those where which while within without what when your yours you're we're
that's it's there's here's they're been being have does doing done more most some every
""".split())

_STOP = langdiff.STOP | GENERIC

# Boilerplate call words: a "dropped talking point" made only of these isn't interesting.
FIN_GENERIC = set("""quarter quarters year years full fiscal expect expected expects approximately impact
growth revenue revenues results basis compared prior period total million billion percent margin margins
continue continued continues remain remains share per guidance outlook range including related
first second third fourth half today call results we'll we've we're our over versus driven due higher lower
increase increased decrease decreased primarily reflects reflecting adjusted gaap non-gaap""".split())

_re = langdiff._wordlist_re
_HEDGE_RE = _re(HEDGE)
_EXTREME_RE = _re(EXTREME_POS)
_GK_RE = _re(GENERAL_KNOWLEDGE)
_SV_RE = _re(SHAREHOLDER_VALUE)
_NEG_RE = re.compile("|".join(NEGATION), re.I)
_NONANSWER_RE = {k: re.compile(r"\b(" + "|".join(v) + r")", re.I) for k, v in NONANSWER.items()}
_SKEPTIC_RE = re.compile(r"\b(" + "|".join(
    re.escape(w).replace(r"\ ", r"\s+").replace(r"\*", r"\w*").replace(r"\(", "(").replace(r"\)", ")")
    .replace(r"\|", "|").replace(r"\?", "?") for w in ANALYST_SKEPTIC) + r")\b", re.I)
_REASK_RE = re.compile(r"\b(" + "|".join(REASK) + r")", re.I)
_POS_RE = langdiff._WORD_RES["confident"]
_NEGWORDS_RE = langdiff._WORD_RES["negative"]
_WORD = re.compile(r"[A-Za-z][A-Za-z'\-]*")


def nwords(text):
    return len(_WORD.findall(text))


def per1k(count, words):
    return round(count * 1000 / words, 2) if words else None


# ---------------------------------------------------------------------------
# 1. Getting transcripts
# ---------------------------------------------------------------------------
def source_updated():
    """When the dataset was last refreshed (from its spec.json)."""
    try:
        spec = requests.get(SPEC_URL, timeout=30).json()
        return spec.get("files", {}).get("US/stock_earning_call_transcripts.parquet") or spec.get("update_time")
    except Exception:
        return None


def download(dest, url=SOURCE_URL, tries=3):
    """Download the whole transcript file (2.3 GB, ~1 minute on GitHub's computers)."""
    if os.path.exists(dest) and os.path.getsize(dest) > 1e9:
        return dest
    os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
    for attempt in range(tries):
        try:
            with requests.get(url, stream=True, timeout=120) as r:
                r.raise_for_status()
                tmp = dest + ".part"
                with open(tmp, "wb") as f:
                    for chunk in r.iter_content(chunk_size=8 << 20):
                        f.write(chunk)
            os.replace(tmp, dest)
            return dest
        except Exception as e:
            print(f"  download attempt {attempt + 1} failed: {e}", flush=True)
            time.sleep(20 * (attempt + 1))
    raise RuntimeError("could not download the transcript file")


class Source:
    """Reads the transcript parquet (a local copy, or straight from the web) with DuckDB."""

    def __init__(self, path_or_url=SOURCE_URL):
        import duckdb
        self.path = path_or_url
        self.con = duckdb.connect()
        if path_or_url.startswith("http"):
            self.con.execute("INSTALL httpfs; LOAD httpfs;")
        self.con.execute("SET threads TO 4")

    def _q(self, sql, params=None):
        return self.con.execute(sql, params or []).fetchdf()

    def index(self, symbols=None, since=None):
        """One row per call: symbol, fiscal_year, fiscal_quarter, report_date, n_paras."""
        where, params = [], []
        if symbols:
            where.append("symbol IN (" + ",".join("?" * len(symbols)) + ")")
            params += list(symbols)
        if since:
            where.append("report_date >= ?")
            params.append(since)
        w = ("WHERE " + " AND ".join(where)) if where else ""
        df = self._q(f"SELECT symbol, fiscal_year, fiscal_quarter, report_date, len(transcripts) AS n_paras "
                     f"FROM '{self.path}' {w} ORDER BY symbol, report_date", params)
        return df

    def transcripts(self, keys):
        """keys: list of (symbol, fiscal_year, fiscal_quarter) -> {key: [(speaker, text), ...]}"""
        out = {}
        keys = list(keys)
        for i in range(0, len(keys), 400):
            chunk = keys[i:i + 400]
            syms = sorted({k[0] for k in chunk})
            want = set(chunk)
            df = self._q(f"SELECT symbol, fiscal_year, fiscal_quarter, transcripts FROM '{self.path}' "
                         f"WHERE symbol IN ({','.join('?' * len(syms))})", syms)
            for row in df.itertuples(index=False):
                k = (row.symbol, int(row.fiscal_year), int(row.fiscal_quarter))
                if k in want:
                    paras = sorted(list(row.transcripts), key=lambda p: p["paragraph_number"] or 0)
                    out[k] = [((p["speaker"] or "").strip(), (p["content"] or "").strip()) for p in paras]
        return out


# ---------------------------------------------------------------------------
# 2. Splitting a call into prepared remarks, Q&A, and who is who
# ---------------------------------------------------------------------------
def is_operator(speaker):
    s = speaker.lower()
    return s in ("operator", "moderator", "conference operator", "coordinator") or s.startswith("operator")


_QA_START = re.compile(r"(first question|question-and-answer|question and answer|q&a|open (it |the (call|line|lines|floor) )?(up )?(for|to) questions|"
                       r"take (your |our )?(first )?questions?|instructions? for (asking|questions)|press star|"
                       r"queue (up )?for questions|open the line|poll for questions)", re.I)


def _last(name):
    parts = re.findall(r"[A-Za-z][A-Za-z'\-]+", name)
    return parts[-1].lower() if parts else ""


def parse(paras):
    """
    Turn [(speaker, text)] into:
      prepared: [(speaker, text)] before Q&A (management script)
      mgmt: set of management speaker names, analysts: set, roles: {name: 'CEO'/'CFO'/'IR'}
      turns: Q&A turns [(speaker, role, text)] with role in {'operator','analyst','mgmt'}
      exchanges: [{analyst, firm, question, answer, answerers, followup}]
    """
    qa_i = None
    for i, (spk, txt) in enumerate(paras):
        if i == 0:
            continue
        if is_operator(spk) and _QA_START.search(txt):
            qa_i = i
            break
    if qa_i is None:       # some calls have no operator line; use first paragraph with a "?"-heavy unknown speaker
        early = {s for s, _ in paras[:3] if not is_operator(s)}
        for i, (spk, txt) in enumerate(paras[3:], 3):
            if spk not in early and not is_operator(spk) and "?" in txt:
                qa_i = i
                break
    qa_i = qa_i if qa_i is not None else len(paras)

    prepared = [(s, t) for s, t in paras[:qa_i] if not is_operator(s) and s]
    mgmt = {s for s, _ in prepared}

    # Roles from the IR intro ("Joining me are Ashley McEvoy, our CEO, and Flavia Pease, CFO")
    intro = " ".join(t for _, t in prepared[:4])
    roles = {}
    for name in mgmt:
        last = _last(name)
        if not last:
            continue
        for m in re.finditer(re.escape(last), intro, re.I):
            window = intro[m.end(): m.end() + 90]
            # stop at the next executive's name so "Smith, our CEO, and Mary Lee, CFO" doesn't make Smith the CFO
            cut = [window.lower().find(_last(o)) for o in mgmt if o != name and _last(o)]
            cut = [c for c in cut if c > 0]
            if cut:
                window = window[:min(cut)]
            if re.search(r"chief financial|\bCFO\b|finance chief|treasurer", window, re.I):
                roles.setdefault(name, "CFO")
            elif re.search(r"chief executive|\bCEO\b|president and|chairman", window, re.I):
                roles.setdefault(name, "CEO")
        if re.search(r"investor relations|\bIR\b", intro[:400], re.I) and prepared and prepared[0][0] == name:
            roles.setdefault(name, "IR")

    analysts, firms = set(), {}
    turns = []
    prev_role, prev_op_text = None, ""
    for spk, txt in paras[qa_i:]:
        if not spk:
            continue
        if is_operator(spk):
            turns.append((spk, "operator", txt))
            prev_role, prev_op_text = "operator", txt
            continue
        last = _last(spk)
        if spk in mgmt:
            role = "mgmt"
        elif spk in analysts:
            role = "analyst"
        elif prev_role == "operator" and last and re.search(r"\b" + re.escape(last) + r"\b", prev_op_text, re.I):
            role = "analyst"
        elif prev_role == "operator":
            role = "analyst"
        elif prev_role == "analyst":
            role = "mgmt"          # someone answering who didn't speak in the script (e.g. COO)
        else:
            role = "analyst" if txt.rstrip().endswith("?") else "mgmt"
        if role == "analyst":
            if spk not in analysts:
                m = re.search(re.escape(last) + r"\s+(?:with|from|at|of)\s+([A-Z][\w&.,'\- ]{1,60}?)(?:\.|,|\s+(?:Your|Please|You|Go|The|Line))", prev_op_text) if last else None
                if m:
                    firms[spk] = m.group(1).strip(" ,.")
            analysts.add(spk)
        else:
            mgmt.add(spk)
        turns.append((spk, role, txt))
        prev_role = role

    exchanges = []
    cur = None
    for spk, role, txt in turns:
        if role == "analyst":
            followup = bool(cur and cur["analyst"] == spk)
            cur = {"analyst": spk, "firm": firms.get(spk, ""), "question": txt, "answer": "",
                   "answerers": [], "followup": followup}
            exchanges.append(cur)
        elif role == "mgmt" and cur is not None:
            cur["answer"] = (cur["answer"] + " " + txt).strip()
            if spk not in cur["answerers"]:
                cur["answerers"].append(spk)
        elif role == "operator":
            cur = None if cur is None else cur
    exchanges = [e for e in exchanges if e["answer"] and nwords(e["question"]) >= 8]
    # mark exchanges whose answer triggered a re-ask from the same analyst
    for i, e in enumerate(exchanges):
        nxt = exchanges[i + 1] if i + 1 < len(exchanges) else None
        e["reasked"] = bool(nxt and nxt["analyst"] == e["analyst"] and _REASK_RE.search(nxt["question"]))
    return {"prepared": prepared, "mgmt": mgmt, "analysts": analysts, "roles": roles,
            "turns": turns, "exchanges": exchanges, "qa_start": qa_i}


# ---------------------------------------------------------------------------
# 3. Scoring
# ---------------------------------------------------------------------------
def key_terms(text):
    words = [w.lower().strip("'-") for w in _WORD.findall(text)]
    out = set()
    for w in words:
        if len(w) < 4 or w in _STOP:
            continue
        out.add(w[:-1] if w.endswith("s") and not w.endswith("ss") else w)
    return out


def nonanswer_hits(text):
    hits = {}
    for fam, rx in _NONANSWER_RE.items():
        m = rx.search(text)
        if m:
            hits[fam] = m.group(1)
    return hits


def score_exchange(e):
    """How evasive one answer looks (0 = clean). Explains itself in e['why']."""
    q_terms = key_terms(e["question"])
    a_terms = key_terms(e["answer"])
    overlap = len(q_terms & a_terms) / len(q_terms) if len(q_terms) >= 4 else None
    aw = nwords(e["answer"])
    hedges = len(_HEDGE_RE.findall(e["answer"]))
    na = nonanswer_hits(e["answer"])
    why, s = [], 0.0
    if "refuse" in na:
        s += 3; why.append(f'refused ("{na["refuse"]}")')
    if "unable" in na:
        s += 2; why.append(f'"can\'t say" ("{na["unable"]}")')
    if "after_call" in na:
        s += 1.5; why.append(f'pushed to later ("{na["after_call"]}")')
    if overlap is not None and overlap < 0.2 and len(q_terms) >= 6:
        s += 2; why.append(f"answer barely uses the question's words ({overlap:.0%} overlap)")
    hr = per1k(hedges, aw) or 0
    if aw >= 60 and hr >= 25:
        s += 1; why.append(f"heavy hedging ({hr:.0f} per 1k words)")
    gk = _GK_RE.findall(e["answer"])
    if len(gk) >= 2:
        s += 0.5; why.append('leans on "as you know / obviously"')
    if e.get("reasked"):
        s += 3; why.append("the analyst had to re-ask")
    if aw < 40 and nwords(e["question"]) > 60:
        s += 1; why.append("very short answer to a long question")
    e.update({"overlap": overlap, "nonanswer": na, "evasion": round(s, 1), "why": why, "answer_words": aw})
    return e


def _net_tone(text, words):
    return per1k(len(_POS_RE.findall(text)) - len(_NEGWORDS_RE.findall(text)), words)


def score_call(paras):
    """All metrics for one call. Returns (metrics dict, parsed dict) or (None, reason)."""
    total_words = sum(nwords(t) for _, t in paras)
    if len(paras) < MIN_PARAS or total_words < MIN_WORDS:
        return None, "stub transcript"
    p = parse(paras)
    pr_text = " ".join(t for _, t in p["prepared"])
    ans_text = " ".join(e["answer"] for e in p["exchanges"])
    q_text = " ".join(e["question"] for e in p["exchanges"])
    pw, aw, qw = nwords(pr_text), nwords(ans_text), nwords(q_text)
    if pw < 500 or len(p["exchanges"]) < 3 or aw < 800:
        return None, "no usable Q&A"
    for e in p["exchanges"]:
        score_exchange(e)
    ex = p["exchanges"]
    n = len(ex)

    def role_text(role):
        names = {s for s, r in p["roles"].items() if r == role}
        return " ".join(t for s, r, t in p["turns"] if r == "mgmt" and s in names)
    cfo_t, ceo_t = role_text("CFO"), role_text("CEO")

    m = {
        "words_prepared": pw, "words_answers": aw, "n_questions": n,
        "n_analysts": len({e["analyst"] for e in ex}),
        "hedge_prepared": per1k(len(_HEDGE_RE.findall(pr_text)), pw),
        "hedge_answers": per1k(len(_HEDGE_RE.findall(ans_text)), aw),
        "tone_prepared": _net_tone(pr_text, pw),
        "tone_answers": _net_tone(ans_text, aw),
        "extreme_pos_prepared": per1k(len(_EXTREME_RE.findall(pr_text)), pw),
        "extreme_pos_answers": per1k(len(_EXTREME_RE.findall(ans_text)), aw),
        "general_knowledge": per1k(len(_GK_RE.findall(ans_text)), aw),
        "negation_answers": per1k(len(_NEG_RE.findall(ans_text)), aw),
        "shareholder_value": per1k(len(_SV_RE.findall(pr_text + " " + ans_text)), pw + aw),
        "nonanswer_rate": round(100 * sum(bool(e["nonanswer"]) for e in ex) / n, 1),
        "low_relevance_rate": round(100 * sum(e["overlap"] is not None and e["overlap"] < 0.2 for e in ex) / n, 1),
        "reask_rate": round(100 * sum(e["reasked"] for e in ex) / n, 1),
        "analyst_skeptic": per1k(len(_SKEPTIC_RE.findall(q_text)), qw),
        "analyst_tone": _net_tone(q_text, qw),
        "cfo_negation": per1k(len(_NEG_RE.findall(cfo_t)), nwords(cfo_t)) if nwords(cfo_t) > 300 else None,
        "ceo_hedge": per1k(len(_HEDGE_RE.findall(ceo_t)), nwords(ceo_t)) if nwords(ceo_t) > 300 else None,
        "avg_answer_words": round(aw / n),
    }
    m["script_gap"] = round((m["tone_prepared"] or 0) - (m["tone_answers"] or 0), 2)
    return m, p


# Which way is "worse", and how much each counts in the 0-100 shift score.
# +1 = higher is more suspicious, -1 = lower is more suspicious. Edit weights freely.
SIGNALS = {
    "hedge_answers":        (+1, 1.0, "hedging in answers"),
    "nonanswer_rate":       (+1, 2.0, "non-answers"),
    "low_relevance_rate":   (+1, 1.0, "answers that miss the question"),
    "reask_rate":           (+1, 2.0, "analysts re-asking"),
    "analyst_skeptic":      (+1, 1.5, "analyst skepticism"),
    "script_gap":           (+1, 1.0, "script much rosier than Q&A"),
    "general_knowledge":    (+1, 1.0, '"as you know / obviously" phrases'),
    "extreme_pos_prepared": (+1, 1.0, "extreme-positive words in the script"),
    "negation_answers":     (+1, 0.5, "negations in answers"),
    "analyst_tone":         (-1, 1.0, "analyst tone"),
    "tone_answers":         (-1, 0.75, "management tone in Q&A"),
    "shareholder_value":    (-1, 0.5, "shareholder-value talk"),
    "hedge_prepared":       (+1, 0.5, "hedging in the script"),
}


def shift_scores(history, min_prior=3, window=8):
    """
    history: DataFrame of one company's calls (oldest first) with the metric columns.
    Adds, per call: shift_score (0-100, 50 = normal for this company), drivers (text),
    z_<metric> columns. Needs at least `min_prior` earlier calls; otherwise score is blank.
    """
    h = history.sort_values("report_date").reset_index(drop=True).copy()
    scores, raws, drivers = [], [], []
    zcols = {k: [] for k in SIGNALS}
    for i in range(len(h)):
        prior = h.iloc[max(0, i - window): i]
        if len(prior) < min_prior:
            scores.append(None); raws.append(None); drivers.append("")
            for k in SIGNALS:
                zcols[k].append(None)
            continue
        tot, wsum, parts = 0.0, 0.0, []
        for k, (sign, w, label) in SIGNALS.items():
            cur = h.at[i, k] if k in h else None
            vals = pd.to_numeric(prior[k], errors="coerce").dropna() if k in prior else pd.Series(dtype=float)
            if cur is None or pd.isna(cur) or len(vals) < min_prior:
                zcols[k].append(None)
                continue
            sd = max(vals.std(ddof=1), 0.15 * abs(vals.mean()), 0.5)   # floor: no huge z from tiny wiggles
            z = (float(cur) - vals.mean()) / sd
            zcols[k].append(round(z, 2))
            zc = max(-3, min(3, z * sign))
            tot += w * zc
            wsum += w
            if zc >= 1.0:
                parts.append((zc * w, f"{label} {'up' if sign > 0 else 'down'} ({cur:g} vs usual {vals.mean():.1f})"))
        raws.append(round(tot / wsum, 3) if wsum else None)
        scores.append(round(max(0, min(100, 50 + 15 * tot / wsum)), 1) if wsum else None)
        parts.sort(reverse=True)
        drivers.append("; ".join(t for _, t in parts[:3]))
    h["shift_score"] = scores      # calls_watch.py turns this into a percentile across all calls
    h["shift_raw"] = raws          # weighted average of the clipped z-scores (+ = more evasive)
    h["drivers"] = drivers
    for k in SIGNALS:
        h["z_" + k] = zcols[k]
    return h


# ---------------------------------------------------------------------------
# 4. Talking points: what they stopped (and started) saying
# ---------------------------------------------------------------------------
def mgmt_text(paras, parsed=None):
    p = parsed or parse(paras)
    return " ".join(t for s, t in paras if s in p["mgmt"])


def talking_points(current, priors, min_calls=3, top=10):
    """
    current: management text this call; priors: list of management texts (most recent last).
    dropped = 3-word phrases said in >= min_calls of the last 4 calls, absent now.
    new     = phrases said 2+ times now and never in the prior calls.
    """
    recent = priors[-4:]
    cur = langdiff._grams(current)
    seen = Counter()
    totals = Counter()
    for t in recent:
        g = langdiff._grams(t)
        for k, c in g.items():
            seen[k] += 1
            totals[k] += c
    def specific(g):
        return sum(w not in _STOP and w not in FIN_GENERIC and w not in "#<>" for w in g.split()) >= 2
    dropped = [(k, seen[k]) for k in seen if seen[k] >= min(min_calls, len(recent)) and cur.get(k, 0) == 0 and specific(k)]
    dropped.sort(key=lambda x: (-(langdiff._score(x[0]) > 0), -x[1], -totals[x[0]], x[0]))
    allprior = Counter()
    for t in priors:
        allprior.update(langdiff._grams(t))
    new = [(k, c) for k, c in cur.items() if c >= 2 and allprior.get(k, 0) == 0 and specific(k)]
    new.sort(key=lambda x: (-(langdiff._score(x[0]) > 0), -x[1], x[0]))

    def dedupe(items):
        out, used = [], set()
        for k, c in items:
            w = k.split()
            pairs = {" ".join(w[i:i + 2]) for i in range(len(w) - 1)}
            if pairs & used:
                continue
            used |= pairs
            out.append((k, c))
            if len(out) >= top:
                break
        return out
    return {"dropped": dedupe(dropped), "new": dedupe(new)}


_COMMIT = re.compile(r"\b(expect|target|anticipate|on track|commit|goal|aim|guid|outlook|plan to|will deliver|we see)\w*", re.I)
_HASNUM = re.compile(r"\d")


def unrepeated_commitments(current, previous, top=6):
    """Forward-looking sentences with a number from LAST call whose key words don't come back now."""
    cur_terms = key_terms(current)
    cur_norm = langdiff.normalize(current)
    out = []
    for s in langdiff.sentences(previous):
        if not (_COMMIT.search(s) and _HASNUM.search(s)) or len(s) > 400:
            continue
        terms = key_terms(s)
        if len(terms) < 4:
            continue
        kept = len(terms & cur_terms) / len(terms)
        # also check the most specific 3-word phrase
        grams = list(langdiff._grams(s))
        phrase_kept = any(g in cur_norm for g in grams[:8])
        if kept < 0.5 and not phrase_kept:
            out.append((round(kept, 2), s))
    out.sort()
    return [s for _, s in out[:top]]


# ---------------------------------------------------------------------------
# 5. One company, end to end (used by calls_watch.py and the command line)
# ---------------------------------------------------------------------------
def clip(s, n=420):
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + " ..."


def deep_dive(symbol, idx, texts, metrics_hist, n_quotes=4):
    """
    Markdown report for one company's latest call.
    idx: index rows for this symbol (oldest first); texts: {key: paras}; metrics_hist: scored history.
    """
    rows = idx.sort_values("report_date")
    keys = [(r.symbol, int(r.fiscal_year), int(r.fiscal_quarter)) for r in rows.itertuples()]
    keys = [k for k in keys if k in texts]
    if not keys:
        return None, {}
    latest = keys[-1]
    m, p = score_call(texts[latest])
    if m is None:
        return None, {}
    hist = metrics_hist[metrics_hist.symbol == symbol].sort_values("report_date")
    cur_row = hist[(hist.fiscal_year == latest[1]) & (hist.fiscal_quarter == latest[2])]
    score = cur_row.shift_score.iloc[0] if len(cur_row) else None
    drivers = cur_row.drivers.iloc[0] if len(cur_row) else ""
    rd = rows[(rows.fiscal_year == latest[1]) & (rows.fiscal_quarter == latest[2])].report_date.iloc[0]

    prior_mgmt, prior_script = [], []
    for k in keys[:-1][-8:]:
        mm, pp = score_call(texts[k])
        if mm is not None:
            prior_mgmt.append(mgmt_text(texts[k], pp))
            prior_script.append(" ".join(t for _, t in pp["prepared"]))
    cur_mgmt = mgmt_text(texts[latest], p)
    cur_script = " ".join(t for _, t in p["prepared"])
    # talking points come from the SCRIPT (what they chose to say), commitments from everything
    tp = talking_points(cur_script, prior_script) if len(prior_script) >= 2 else {"dropped": [], "new": []}
    commits = unrepeated_commitments(cur_mgmt, prior_mgmt[-1]) if prior_mgmt else []

    L = [f"# {symbol}: earnings call lie detector, FY{latest[1]} Q{latest[2]} call ({rd})", ""]
    sc = "not enough history" if score is None or pd.isna(score) else f"**{score:.0f}/100**"
    L += [f"Shift score {sc}: how far this call moved toward evasive vs. the company's own previous calls, ranked "
          "against every call scored (90 = a bigger shift than 90% of calls; 50 = typical)."
          + (f" Biggest changes: {drivers}." if drivers else ""), ""]
    who = ", ".join(f"{n} ({r})" for n, r in p["roles"].items() if r in ("CEO", "CFO")) or "not identified"
    L += [f"Executives: {who}. {m['n_questions']} questions from {m['n_analysts']} analysts.", ""]

    L += ["## Score history (oldest to newest)", "",
          "| Call | Date | Shift score | Hedging (answers) | Non-answers % | Re-asks % | Analyst skepticism | Script gap | What changed |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in hist.tail(8).itertuples():
        s = "" if r.shift_score is None or pd.isna(r.shift_score) else f"{r.shift_score:.0f}"
        L.append(f"| FY{r.fiscal_year} Q{r.fiscal_quarter} | {r.report_date} | {s} | {r.hedge_answers} | {r.nonanswer_rate} | "
                 f"{r.reask_rate} | {r.analyst_skeptic} | {r.script_gap} | {r.drivers or ''} |")
    L.append("")

    ex = sorted(p["exchanges"], key=lambda e: -e["evasion"])
    ex = [e for e in ex if e["evasion"] >= 2][:n_quotes]
    L += ["## Most evasive answers on this call", ""]
    if not ex:
        L += ["None stood out: answers addressed the questions directly.", ""]
    for e in ex:
        firm = f" ({e['firm']})" if e["firm"] else ""
        L += [f"**{e['analyst']}{firm} asked:** {clip(e['question'], 380)}", "",
              f"**{' / '.join(e['answerers'])} answered:** {clip(e['answer'], 520)}", "",
              f"_Why flagged (evasion {e['evasion']}): {'; '.join(e['why'])}._", ""]

    reasks = [e for e in p["exchanges"] if _REASK_RE.search(e["question"]) and e["followup"]]
    if reasks:
        L += ["## Analysts pushing for a straight answer", ""]
        for e in reasks[:4]:
            L.append(f"- **{e['analyst']}:** {clip(e['question'], 300)}")
        L.append("")

    if tp["dropped"] or tp["new"]:
        L += ["## Talking points", "",
              "Phrases from management's prepared remarks in at least 3 of the previous 4 calls but **not this time** "
              "(the classic tell: a boast that quietly disappears):", ""]
        L += [f"- \"{g}\" (in {c} of last 4 calls)" for g, c in tp["dropped"]] or ["- none"]
        L += ["", "**New** phrases (said 2+ times now, never in the previous calls):", ""]
        L += [f"- \"{g}\" ({c}x)" for g, c in tp["new"]] or ["- none"]
        L.append("")
    if commits:
        L += ["## Numbers they promised last call and didn't repeat", "",
              "Forward-looking sentences with a number from the previous call whose key words don't come back "
              "this time. Check each: dropped targets are often the first sign a plan slipped.", ""]
        L += [f"- {clip(s, 350)}" for s in commits]
        L.append("")
    L += ["## All the numbers for this call", "", "| Measure | This call |", "|---|---|"]
    L += [f"| {k} | {v} |" for k, v in m.items() if v is not None]
    L.append("")
    return "\n".join(L), {"score": score, "drivers": drivers, "top_exchanges": ex, "talking_points": tp,
                          "commitments": commits, "metrics": m, "report_date": rd, "key": latest}


def history_frame(symbol, idx, texts):
    rows = []
    for r in idx.sort_values("report_date").itertuples():
        k = (r.symbol, int(r.fiscal_year), int(r.fiscal_quarter))
        if k not in texts:
            continue
        m, _ = score_call(texts[k])
        if m is None:
            continue
        rows.append({"symbol": r.symbol, "fiscal_year": k[1], "fiscal_quarter": k[2],
                     "report_date": r.report_date} | m)
    return shift_scores(pd.DataFrame(rows)) if rows else pd.DataFrame()


def main(argv):
    sym = (argv[1] if len(argv) > 1 else "PODD").upper()
    src = Source()
    idx = src.index([sym])
    idx = idx[idx.n_paras >= MIN_PARAS].tail(9)
    texts = src.transcripts([(r.symbol, int(r.fiscal_year), int(r.fiscal_quarter)) for r in idx.itertuples()])
    hist = history_frame(sym, idx, texts)
    md, _ = deep_dive(sym, idx, texts, hist)
    print(md or "no usable call")


if __name__ == "__main__":
    main(sys.argv)
