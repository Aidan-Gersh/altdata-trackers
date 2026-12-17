"""
conftone.py: what management says at mid-quarter INVESTOR CONFERENCES vs what it said on the
earnings call a few weeks earlier. Used by conf_watch.py. Guide for humans: CONFERENCES.md

WHY IT MATTERS FOR A PITCH
    Between earnings calls, CEOs and CFOs sit on stage at bank conferences (Goldman Sachs Retail,
    J.P. Morgan Healthcare, UBS Media, Morgan Stanley TMT...). Reg FD means anything material they
    say there must be published, so companies file it with the SEC as an 8-K "Item 7.01":
      * a mid-quarter update press release ("quarter-to-date comps up high single digits; we now
        expect EPS at the high end of guidance"),
      * the conference slide deck, or
      * occasionally a full transcript of the fireside chat.
    This is the ONLY time between earnings that management speaks on the record, so a change of
    tone there (a guidance reaffirmation that quietly disappears, "softer October trends",
    "the low end of the range") is the earliest official tell before the next quarter.

WHERE THE TEXT COMES FROM (all free)
    * SEC EDGAR full-text search, every 8-K filed in the window that mentions a conference, kept
      only when it is an Item 7.01 (Reg FD) filing and NOT an earnings release (Item 2.02).
    * The comparison point: the same company's last earnings call transcript (the free
      Hugging Face dataset the call lie detector uses) and its last earnings press release.

WHAT IT MEASURES (no AI, just word lists and pattern matching, so it costs nothing)
    1. Guidance stance sentences: above plan / high end / ahead vs below plan / low end / softer,
       reaffirmed, and quarter-to-date commentary ("first six weeks", "October sales").
    2. Guidance numbers (altdata/guidance.py) vs the numbers in the last earnings release.
    3. Tone gap: management's net tone (confident minus negative words per 1,000) at the
       conference minus the same measure on the earnings call (or in the earnings release when
       the conference document is a press release or slides, so like is compared with like).
    4. For full transcripts: phrases management repeated on the call but dropped on stage, and
       numeric promises from the call they did not repeat.

TRY IT
    python -m altdata.conftone <url of an 8-K exhibit>
"""
import re
import sys
from collections import Counter

from . import calls, guidance, langdiff

# ---------------------------------------------------------------------------
# 1. Is this document about an investor conference, and what kind of document is it?
# ---------------------------------------------------------------------------
BANKS = ("Goldman Sachs|J\\.?P\\.? ?Morgan|JPMorgan|Morgan Stanley|BofA|Bank of America|Citi(?:group)?|UBS|Barclays|"
         "Jefferies|Evercore(?: ISI)?|Wells Fargo|Deutsche Bank|RBC(?: Capital Markets)?|KeyBanc|Baird|Piper Sandler|"
         "Stifel|TD Cowen|Cowen|Bernstein|Raymond James|William Blair|Oppenheimer|Needham|Guggenheim|Wolfe|Truist|"
         "BMO|Canaccord|Leerink|Mizuho|Nasdaq|Credit Suisse|Macquarie|Cantor|H\\.C\\. Wainwright|Roth|Craig-Hallum|"
         "B\\. Riley|Benchmark|Loop|Telsey|Seaport|CIBC|Scotiabank|Northland|JMP|Citizens|Susquehanna|Bernstein|Moffett")
# "Goldman Sachs 33rd Annual Global Retailing Conference" -> the conference's name
CONF_NAME = re.compile(
    r"((?:(?:the|The)\s+)?(?:[A-Z0-9][\w.&'’\-]*\.?\s+){1,10}(?:Conference|Summit|Forum|Symposium|Investor Day|Analyst Day|"
    r"Capital Markets Day)\b)(?!\s+[Cc]all)")
CONF_HINT = re.compile(r"fireside chat|investor conference|\b(" + BANKS + r")\b[^.]{0,80}\b(conference|summit|forum)\b|"
                       r"\b(conference|summit|forum)\b[^.]{0,60}\b(hosted|sponsored|organized) by\b|investor day|analyst day|"
                       r"capital markets day", re.I)
EARNINGS_DOC = re.compile(r"(announces|reports|reported)\s+(\w+\s+){0,6}(quarter|fiscal|full[- ]year)\s+(\w+\s+){0,3}(results|earnings)", re.I)

# A speaker label at the start of a line: "John Smith:", "John Smith - CEO:", "JOHN SMITH (Acme):", "Q:", "A - Mary Lee:"
SPEAKER = re.compile(r"^\s*((?:[A-Z][A-Za-z.'’\-]+\s){0,4}[A-Z][A-Za-z.'’\-]+|Q|A|Question|Answer|Unidentified \w+|Moderator)"
                     r"(?:\s*[,–—\-]\s*[^:\n]{0,80}|\s*\([^)\n]{0,80}\))?\s*:\s*(.*)$")
NOT_SPEAKER = re.compile(r"^(Note|Source|Date|Time|Location|Item|Exhibit|Forward|Safe Harbor|Website|Webcast|Contacts?|Media|"
                         r"Investors?|Phone|Email|Tel|About|Agenda|Disclaimer|Page|Slide|Figure|Table|Total|Revenue|EPS|Q[1-4]|"
                         r"FY|Fiscal|Guidance|Outlook|Highlights?|Key|Subject|Re|Attention)\b", re.I)


def conference_name(text):
    """The conference's name from the first ~3,000 characters, or '' if none is mentioned."""
    head = text[:3000]
    for m in CONF_NAME.finditer(head):
        name = re.sub(r"\s+", " ", m.group(1)).strip()
        name = re.sub(r"^(?:the|The|at|At|in|In)\s+", "", name)
        if re.search(r"\b(earnings|results|quarter)\b", name, re.I):
            continue
        if len(name.split()) >= 2:
            return name[:110]
    m = CONF_HINT.search(head)
    return "investor conference (" + m.group(0)[:60] + ")" if m else ""


def is_conference(text):
    head = text[:4000]
    return bool(conference_name(text)) or bool(CONF_HINT.search(head))


def split_turns(text):
    """Text -> [(speaker, text)] when it looks like a transcript, else []."""
    turns, cur_s, cur_t = [], None, []
    for ln in text.split("\n"):
        ln = ln.strip()
        if not ln:
            continue
        m = SPEAKER.match(ln)
        if m and not NOT_SPEAKER.match(m.group(1)) and len(m.group(1)) <= 45:
            if cur_s is not None and cur_t:
                turns.append((cur_s, " ".join(cur_t)))
            cur_s, cur_t = m.group(1).strip(), [m.group(2)] if m.group(2) else []
        elif cur_s is not None:
            cur_t.append(ln)
    if cur_s is not None and cur_t:
        turns.append((cur_s, " ".join(cur_t)))
    speakers = Counter(s for s, _ in turns)
    # A transcript has many turns and at least two people talking back and forth
    if len(turns) >= 8 and len(speakers) >= 2 and sum(len(t) for _, t in turns) > 0.5 * len(text):
        return turns
    return []


def doc_kind(text, turns=None):
    """'transcript', 'slides' or 'press release'."""
    turns = split_turns(text) if turns is None else turns
    if turns:
        return "transcript"
    lines = [ln for ln in text.split("\n") if ln.strip()]
    if not lines:
        return "press release"
    short = sum(len(ln) < 70 for ln in lines) / len(lines)
    sents = langdiff.sentences(text)
    avg = sum(len(s) for s in sents) / max(len(sents), 1)
    if short > 0.65 or (avg < 70 and len(lines) > 60):
        return "slides"
    return "press release"


def host_and_mgmt(turns):
    """Split transcript turns into the host's questions and management's answers."""
    asks = Counter()
    words = Counter()
    for s, t in turns:
        words[s] += calls.nwords(t)
        if t.rstrip().endswith("?") or t.count("?") >= 2:
            asks[s] += 1
    bankish = re.compile(r"\b(" + BANKS + r"|analyst|moderator|host|question|^q$)\b", re.I)
    hosts = {s for s in words if bankish.search(s) or s.lower().startswith(("q", "question", "moderator", "unidentified"))}
    if not hosts and asks:
        top = asks.most_common(1)[0][0]
        if asks[top] >= 3:
            hosts = {top}
    host_t = " ".join(t for s, t in turns if s in hosts)
    mgmt_t = " ".join(t for s, t in turns if s not in hosts)
    return host_t, mgmt_t, hosts


# ---------------------------------------------------------------------------
# 2. Guidance stance and quarter-to-date sentences
# ---------------------------------------------------------------------------
_MONTHS = "january|february|march|april|may|june|july|august|september|october|november|december"
BUSINESS = re.compile(r"\b(guidance|outlook|guide|quarter|sales|revenue|demand|comps?|comparable|same[- ]store|margin|eps|"
                      r"earnings|orders?|bookings|backlog|trends?|volumes?|traffic|growth|pipeline|ebitda|cash flow|"
                      r"consensus|expectations?|forecast|range|run[- ]rate|customers?|pricing|recovery|spending|units?)s?\b", re.I)
STANCE = {
    # strong = says something about guidance itself; soft = color on the business
    "raised": re.compile(r"\b(rais(e|es|ed|ing)|increas(e|es|ed|ing)|lift(s|ed)?|boost(s|ed)?)\s+(its|our|the|full[- ]year|fiscal)?\s*"
                         r"(\w+\s+){0,3}(guidance|outlook|forecast|expectations|targets?)|"
                         r"\b(high|upper|top)[- ]end\b|\babove\s+(the\s+)?(high end|top end|upper end|our|its|the)\s*(\w+\s+){0,2}"
                         r"(guidance|outlook|range|expectations|plan)|\bahead of\s+(our|its|the)\s+(\w+\s+){0,2}(plan|guidance|"
                         r"expectations|outlook)|\b(exceed|exceeding|exceeded|surpass\w*)\s+(our|its|the)\s+(\w+\s+){0,2}(guidance|"
                         r"outlook|expectations|range)|\bbetter than (we |previously )?(expected|anticipated|planned)", re.I),
    "lowered": re.compile(r"\b(lower(s|ed|ing)?|reduc(e|es|ed|ing)|cut(s|ting)?|trim(s|med)?|withdr\w+|suspend\w*)\s+(its|our|the|"
                          r"full[- ]year|fiscal)?\s*(\w+\s+){0,3}(guidance|outlook|forecast|expectations|targets?)|"
                          r"\b(low|lower|bottom)[- ]end\b|\bbelow\s+(the\s+)?(low end|bottom end|our|its|the)\s*(\w+\s+){0,2}"
                          r"(guidance|outlook|range|expectations|plan)|\b(fall|fell|come in|came in) short\b|"
                          r"\bshortfall\b|\b(worse|weaker|lower|slower|softer)\s+(\w+\s+){0,2}than (we |we had |previously )?(expected|anticipated|planned)", re.I),
    "reaffirmed": re.compile(r"\b(reaffirm\w*|reiterat\w*|re-?confirm\w*)\b|\bconfirm(s|ed|ing)?\s+(its|our|the)\s+(\w+\s+){0,3}"
                             r"(guidance|outlook)|\bcomfortable with\s+(our|the|its|current|street|consensus)|"
                             r"\b(remain|remains|are|is|continue to be)\s+on track\b|\bno change(s)? to\s+(our|its|the)\s+"
                             r"(\w+\s+){0,2}(guidance|outlook)|\b(guidance|outlook)\s+(remains|is)\s+unchanged|"
                             r"\bmaintain(s|ed|ing)?\s+(its|our|the)\s+(\w+\s+){0,3}(guidance|outlook)", re.I),
    "softer": re.compile(r"\b(softer|softening|soft|slower|slowing|slowdown|weaker|weakening|deceler\w+|choppy|choppier|"
                         r"cautious|caution|headwinds?|pressured?|challenging|tougher|destock\w*|delays?|delayed|pushed out|"
                         r"elongat\w+|moderat(e|ed|ing)|pause[ds]?|uncertain\w*|disappoint\w*)\b", re.I),
    "stronger": re.compile(r"\b(stronger|strengthen\w*|accelerat\w+|robust|momentum|record|outperform\w*|improv\w+|"
                           r"better|healthy|encouraged|encouraging|ahead|upside|tailwinds?)\b", re.I),
}
QTD = re.compile(r"\bquarter[- ]to[- ]date\b|\bso far (this|in the|in our) (quarter|period|holiday|season)|\bthus far\b|"
                 r"\bto date in the\b|\b(first|past|last)\s+(two|three|four|five|six|seven|eight|nine|ten|\d+)\s+weeks\b|"
                 r"\bmonth of (" + _MONTHS + r")\b|\b(" + _MONTHS + r")\s+(sales|trends?|comps?|was|were|has been|traffic|"
                 r"volumes?|results|to date|month[- ]to[- ]date)\b|\bthrough (" + _MONTHS + r")\b|\bfiscal (" + _MONTHS + r")\b|"
                 r"\b(current|this) quarter\b|\bexit(ed|ing)? rate\b|\bmonth[- ]to[- ]date\b|\bweeks? (into|of) the quarter\b|"
                 r"\b(thanksgiving|black friday|cyber monday|holiday) (week|weekend|period|season|sales)", re.I)
SAFE_HARBOR = re.compile(r"forward[- ]looking statements?|safe harbor|private securities litigation|risks? and uncertainties|"
                         r"undue reliance|actual results (may|could)|annual report on form|webcast|replay|investor relations "
                         r"(section|website)|will be available|register|dial[- ]in", re.I)


def stance_sentences(text, max_len=500):
    """[(label, sentence)] for every sentence that says something about guidance or recent trends."""
    out = []
    for s in langdiff.sentences(text):
        if len(s) > max_len or len(s) < 30 or SAFE_HARBOR.search(s):
            continue
        labels = []
        for k in ("raised", "lowered", "reaffirmed"):
            if STANCE[k].search(s):
                labels.append(k)
        qtd = bool(QTD.search(s))
        biz = bool(BUSINESS.search(s))
        if biz and not (set(labels) & {"raised", "lowered"}):
            soft, strong = len(STANCE["softer"].findall(s)), len(STANCE["stronger"].findall(s))
            if qtd or soft + strong:
                if soft > strong:
                    labels.append("softer")
                elif strong > soft:
                    labels.append("stronger")
        if qtd and biz:
            labels.append("quarter-to-date")
        for lab in labels:
            out.append((lab, s.strip()))
    return out


def verdict(stance, guide_rows=()):
    """One word for the document: lowered > raised > softer > stronger > reaffirmed > no update."""
    c = Counter(lab for lab, _ in stance)
    moves = Counter(r["change"] for r in guide_rows)
    if moves["lowered"] or c["lowered"]:
        if not (moves["raised"] or c["raised"]) or (moves["lowered"] + c["lowered"]) > (moves["raised"] + c["raised"]):
            return "below plan / low end"
    if moves["raised"] or c["raised"]:
        return "above plan / high end"
    if c["softer"] >= 2 and c["softer"] > c["stronger"] and not (c["reaffirmed"] or moves["maintained"]):
        return "softer tone"
    if (c["reaffirmed"] or moves["maintained"]) and c["softer"] >= 1 and c["softer"] > c["stronger"]:
        return "reaffirmed, but softer"
    if c["stronger"] >= 2 and c["stronger"] > c["softer"] + 1:
        return "upbeat tone"
    if c["reaffirmed"] or moves["maintained"]:
        return "reaffirmed"
    return "no update"


VERDICT_RANK = {"below plan / low end": 0, "above plan / high end": 1, "softer tone": 2, "reaffirmed, but softer": 3,
                "upbeat tone": 4, "reaffirmed": 5, "no update": 6}
MIN_TONE_WORDS = 150      # below this, words-per-1,000 measures swing too much to compare


# ---------------------------------------------------------------------------
# 3. Tone vs the baseline (earnings call or earnings release)
# ---------------------------------------------------------------------------
def tone_stats(text):
    w = calls.nwords(text)
    return {"words": w,
            "tone": calls._net_tone(text, w),
            "hedge": calls.per1k(len(calls._HEDGE_RE.findall(text)), w),
            "negative": calls.per1k(len(calls._NEGWORDS_RE.findall(text)), w)}


def strip_boilerplate(text):
    """Drop safe-harbor paragraphs and webcast logistics so tone measures what management said."""
    keep = []
    for para in text.split("\n"):
        if SAFE_HARBOR.search(para) and len(para) > 150:
            continue
        keep.append(para)
    return "\n".join(keep)


def call_mgmt_text(paras):
    """Management's words on an earnings call (script + answers), from the free transcript."""
    p = calls.parse(paras)
    return calls.mgmt_text(paras, p)


def dropped_from_call(conf_mgmt, call_mgmt, min_count=3, top=6):
    """Specific 3-word phrases management said min_count+ times on the call and not once on stage."""
    cur = langdiff._grams(conf_mgmt)
    prev = langdiff._grams(call_mgmt)

    def specific(g):
        return sum(w not in calls._STOP and w not in calls.FIN_GENERIC and w not in "#<>" for w in g.split()) >= 2
    cands = [(g, c) for g, c in prev.items() if c >= min_count and cur.get(g, 0) == 0 and specific(g)]
    cands.sort(key=lambda x: (-(langdiff._score(x[0]) > 0), -x[1], x[0]))
    out, used = [], set()
    for g, c in cands:
        w = g.split()
        pairs = {" ".join(w[i:i + 2]) for i in range(len(w) - 1)}
        if pairs & used:
            continue
        used |= pairs
        out.append((g, c))
        if len(out) >= top:
            break
    return out


def analyze(text, html=None, baseline_text=None, baseline_release_html=None, baseline_kind="call"):
    """
    Everything about one conference document.
      text: the document as plain text; html: its HTML (for guidance tables)
      baseline_text: management's words on the last earnings call (or the earnings release text)
      baseline_release_html: last earnings release HTML (for guidance numbers)
    """
    turns = split_turns(text)
    kind = doc_kind(text, turns)
    host_t = ""
    if kind == "transcript":
        host_t, mgmt, _ = host_and_mgmt(turns)
    else:
        mgmt = strip_boilerplate(text)
    stance = stance_sentences(mgmt)
    # guidance numbers in the conference doc vs the last earnings release
    rows = []
    if html and baseline_release_html:
        try:
            new_items = guidance.extract(guidance.release_lines(html))
            old_items = guidance.extract(guidance.release_lines(baseline_release_html))
            rows = [r for r in guidance.compare(new_items, old_items) if r["old"] is not None]
        except Exception:  # noqa: BLE001
            rows = []
    out = {"kind": kind, "conference": conference_name(text), "stance": stance, "guide_rows": rows,
           "verdict": verdict(stance, rows), "conf": tone_stats(mgmt), "n_turns": len(turns),
           "host_words": calls.nwords(host_t)}
    out["counts"] = Counter(lab for lab, _ in stance)
    if baseline_text:
        b = tone_stats(baseline_text)
        out["base"] = b
        out["baseline_kind"] = baseline_kind
        enough = out["conf"]["words"] >= MIN_TONE_WORDS and b["words"] >= MIN_TONE_WORDS
        if enough and out["conf"]["tone"] is not None and b["tone"] is not None:
            out["tone_gap"] = round(out["conf"]["tone"] - b["tone"], 2)
        if enough and out["conf"]["hedge"] is not None and b["hedge"] is not None:
            out["hedge_gap"] = round(out["conf"]["hedge"] - b["hedge"], 2)
        if kind == "transcript" and baseline_kind == "call":
            out["dropped"] = dropped_from_call(mgmt, baseline_text)
            out["unrepeated"] = list(dict.fromkeys(calls.unrepeated_commitments(mgmt, baseline_text, top=8)))[:4]
        elif kind != "transcript":
            pc = langdiff.phrase_changes(baseline_text, mgmt, min_count=2, top=6)
            out["new_phrases"] = pc["new"]
    return out


def best_quote(stance):
    """The single most important sentence: guidance moves first, then quarter-to-date color."""
    order = ["lowered", "raised", "quarter-to-date", "softer", "reaffirmed", "stronger"]
    for lab in order:
        for l2, s in stance:
            if l2 == lab:
                return lab, s
    return "", ""


if __name__ == "__main__":
    from .common import get
    html = get(sys.argv[1], timeout=60).text
    txt = langdiff.html_to_text(html)
    r = analyze(txt, html)
    print("kind:", r["kind"], "| conference:", r["conference"], "| verdict:", r["verdict"], "| tone:", r["conf"])
    for lab, s in r["stance"][:15]:
        print(f"  [{lab}] {s[:220]}")
