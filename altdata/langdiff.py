"""
langdiff.py: "what did management STOP saying?" Compare a company's own words across filings.

THE IDEA
    Companies rarely announce bad news in a headline. More often a confident phrase quietly
    disappears ("record demand"), a hedge sneaks in ("we may experience"), guidance goes from
    "raise" to "reaffirm", or a new risk factor shows up. Academic research ("Lazy Prices",
    Cohen, Malloy & Nguyen) found that companies whose 10-K/10-Q text changes a lot vs. last
    year tend to underperform afterwards, and almost nobody reads the diff. This file does.

WHAT IT COMPARES (all free, straight from SEC EDGAR)
    1. Earnings press release (8-K item 2.02, exhibit 99.1): this quarter vs. last quarter.
    2. 10-Q / 10-K MD&A (management's own explanation of results): vs. the same filing a year
       ago (same season, so "holiday quarter" wording doesn't create false alarms).
    3. 10-Q / 10-K Risk Factors: vs. a year ago.
    Earnings call transcripts aren't free from any reliable source, so they're not included.

WHAT IT MEASURES
    * similarity     : 0-100%, how much of the text is the same. Big drop = big rewrite.
    * tone counters  : hedging, negative, confident and guidance words per 10,000 words.
    * red-flag terms : "going concern", "material weakness", "covenant", "tariff" ... that
                       appeared or disappeared.
    * new / removed / reworded sentences, with numbers ignored (so "$5M -> $6M" alone isn't a
      "change", but "strong demand" -> "moderating demand" is).
    * dropped and new phrases: 3-word phrases used 2+ times before and now gone, or vice versa.

HOW TO RUN (normally GitHub runs it for you, see language_watch.py)
    python -m altdata.langdiff PODD
"""
import difflib
import io
import math
import re
import sys
import time
from collections import Counter

import pandas as pd
from bs4 import BeautifulSoup

from .common import get, get_json

# ---------------------------------------------------------------------------
# Word lists. Edit freely: these drive the tone counters and which sentences rank first.
# A word ending in * matches anything starting with it (fluctuat* = fluctuate, fluctuations).
# ---------------------------------------------------------------------------
WORDS = {
    "hedging": ["may", "might", "could", "possibly", "uncertain*", "approximately", "believe*",
                "depend*", "volatil*", "unpredictab*", "fluctuat*", "assurance", "unclear",
                "cannot predict", "no assurance", "subject to", "if"],
    "negative": ["declin*", "decreas*", "weak*", "soft*", "headwind*", "pressure*", "challeng*",
                 "difficult*", "advers*", "slowdown", "slower", "loss", "losses", "impair*",
                 "delay*", "shortfall*", "deteriorat*", "cautious*", "caution", "elevated",
                 "moderat*", "unfavorabl*", "disrupt*", "constrain*", "lower"],
    "confident": ["record", "strong*", "robust", "accelerat*", "momentum", "exceed*", "outperform*",
                  "confident*", "confidence", "improv*", "expand*", "expansion", "best", "outstanding",
                  "healthy", "exceptional"],
    "guidance": ["guidance", "outlook", "expect*", "forecast*", "reaffirm*", "rais*", "narrow*",
                 "withdr*", "suspend*", "target*", "full-year", "full year", "now expects"],
}

# Phrases that matter a lot whenever they appear or disappear.
RED_FLAGS = [
    "going concern", "material weakness", "restatement", "non-reliance", "covenant",
    "waiver", "forbearance", "amendment to our credit", "liquidity", "impairment", "goodwill impairment",
    "investigation", "subpoena", "class action", "securities litigation", "whistleblower",
    "customer concentration", "largest customer", "significant customer", "single customer",
    "termination", "terminated", "discontinue", "restructuring", "workforce reduction", "layoff",
    "inventory write", "excess inventory", "obsolete", "supply constraint", "shortage", "tariff",
    "recall", "warning letter", "form 483", "fda", "reimbursement", "pricing pressure", "price increase",
    "promotional", "competition", "competitive", "market share", "channel inventory", "destocking",
    "factoring", "supplier finance", "related party", "auditor", "cybersecurity incident",
    "strategic alternatives", "credit agreement", "refinanc", "maturity", "default",
]

# Guidance verbs worth spelling out in the summary.
GUIDANCE_MOVES = {
    "raised": r"\b(rais(e|ed|es|ing)|increas(e|ed|es|ing)) (its |our |the )?(full[- ]year |fiscal (year )?\d{0,4} ?)?(guidance|outlook)",
    "lowered": r"\b(lower(s|ed|ing)?|reduc(e|ed|es|ing)|cut(s|ting)?) (its |our |the )?(full[- ]year |fiscal (year )?\d{0,4} ?)?(guidance|outlook)",
    "reaffirmed": r"\b(reaffirm(s|ed|ing)?|reiterat(e|es|ed|ing)|maintain(s|ed|ing)?|confirm(s|ed|ing)?) (its |our |the )?(full[- ]year |fiscal (year )?\d{0,4} ?)?(guidance|outlook)",
    "narrowed": r"\bnarrow(s|ed|ing)? (its |our |the )?(full[- ]year |fiscal (year )?\d{0,4} ?)?(guidance|outlook|range)",
    "withdrawn": r"\b(withdr(aw|ew|awn|awing)|suspend(s|ed|ing)?) (its |our |the )?(full[- ]year |fiscal (year )?\d{0,4} ?)?(guidance|outlook)",
    "no longer": r"\bno longer (expect|anticipate)",
}

STOP = set("""a an the and or of to in on for by with at from as is are was were be been being this that these
those it its we our us they their he she which who whom what when where while than then there here also
such other any all each more most some into over under about after before during not no can will would
shall should has have had do does did i you your per vs versus item part ii iii iv note form""".split())

BLOCK_TAGS = ["p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6", "table", "section", "td"]


# ---------------------------------------------------------------------------
# 1. Getting the documents from SEC EDGAR
# ---------------------------------------------------------------------------
def _cik(ticker):
    from .edgar import cik_for
    return cik_for(ticker)


def filings_table(ticker):
    """Every recent filing with form type, items (for 8-Ks), period date and links."""
    cik = _cik(ticker)
    data = get_json(f"https://data.sec.gov/submissions/CIK{cik:010d}.json")
    r = data["filings"]["recent"]
    df = pd.DataFrame({"filed": r["filingDate"], "form": r["form"], "period": r.get("reportDate"),
                       "items": r.get("items"), "accession": r["accessionNumber"], "doc": r["primaryDocument"]})
    df["cik"] = cik
    df["base"] = [f"https://www.sec.gov/Archives/edgar/data/{cik}/{a.replace('-', '')}/" for a in df["accession"]]
    df["url"] = df["base"] + df["doc"]
    return df


def earnings_releases(ftable, n=2):
    """The last n earnings 8-Ks (item 2.02 'Results of Operations'), newest first."""
    m = ftable[(ftable["form"] == "8-K") & ftable["items"].fillna("").str.contains("2.02", regex=False)]
    return m.head(n).reset_index(drop=True)


def exhibit_991_url(row):
    """Open the 8-K's file index and find the press release (exhibit 99.1, or the first 99.x)."""
    idx = row["base"] + row["accession"] + "-index.htm"
    soup = BeautifulSoup(get(idx).text, "html.parser")
    best = None
    for tr in soup.select("table.tableFile tr"):
        tds = tr.find_all("td")
        if len(tds) < 4 or not tds[2].find("a"):
            continue
        typ = tds[3].get_text(strip=True).upper()
        href = tds[2].find("a")["href"]
        if href.startswith("/ix?doc="):
            href = href[len("/ix?doc="):]
        href = "https://www.sec.gov" + href if href.startswith("/") else href
        if not href.lower().endswith((".htm", ".html", ".txt")):
            continue
        if typ == "EX-99.1":
            return href
        if typ.startswith("EX-99") and best is None:
            best = href
    return best or row["url"]


def same_period(ftable, latest, years):
    """The same form (10-Q/10-K) for the same period `years` earlier, or None."""
    same = ftable[(ftable["form"] == latest["form"]) & (ftable["filed"] < latest["filed"])].copy()
    if not latest["period"] or same.empty:
        return None
    target = pd.to_datetime(latest["period"]) - pd.DateOffset(years=years)
    same["gap"] = (pd.to_datetime(same["period"]) - target).abs().dt.days
    same = same[same["gap"] <= 45].sort_values("gap")
    return same.iloc[0] if len(same) else None


def periodic_pair(ftable):
    """Latest 10-Q or 10-K, plus the same form for the same period one year earlier."""
    p = ftable[ftable["form"].isin(["10-Q", "10-K"])]
    if p.empty:
        return None, None
    latest = p.iloc[0]
    return latest, same_period(ftable, latest, 1)


# ---------------------------------------------------------------------------
# 2. Turning a filing's HTML into clean text and cutting out a section
# ---------------------------------------------------------------------------
def html_to_text(html):
    """Filing HTML -> plain text, one paragraph per line, number-heavy tables dropped."""
    soup = BeautifulSoup(html, "html.parser")
    for t in soup(["script", "style"]):
        t.decompose()
    for t in soup.find_all(re.compile(r"^ix:header$", re.I)):   # hidden XBRL data block
        t.decompose()
    for t in soup.find_all(style=re.compile(r"display:\s*none", re.I)):
        t.decompose()
    for table in soup.find_all("table"):
        txt = table.get_text(" ", strip=True)
        words = re.findall(r"[A-Za-z]{3,}", txt)
        longest = max((len(td.get_text(" ", strip=True)) for td in table.find_all("td")), default=0)
        if longest < 200 and len(words) < 400:      # a numbers table, not prose laid out in a table
            table.decompose()
    for br in soup.find_all("br"):
        br.replace_with("\n")
    for t in soup.find_all(BLOCK_TAGS):
        t.insert_after("\n")
    text = soup.get_text("")
    text = text.replace("\xa0", " ").replace("​", "")
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text.strip()


def fetch_text(url):
    time.sleep(0.25)   # stay well under the SEC's 10 requests/second
    return html_to_text(get(url, timeout=60).text)


SECTION_PATTERNS = {
    # name: (start regex, end regex). Matched at the start of a line, any capitalisation.
    "mdna": (r"^\s*item\s*[27]\s*[.:\-–—]*\s*management\W{0,3}s?\W*discussion",
             r"^\s*item\s*(3|4|7a|8)\s*[.:\-–—]*\s*(quantitative|controls|financial statements|consolidated)"),
    "risk": (r"^\s*item\s*1a\s*[.:\-–—]*\s*risk\s+factors",
             r"^\s*item\s*(1b|1c|2|3)\s*[.:\-–—]*\s*[a-z]"),
}


def cut_section(text, name):
    """
    Find a section like 'Item 2. Management's Discussion...' up to the next Item.
    The table of contents matches too, so we keep the LONGEST match (the real section).
    Returns '' if not found.
    """
    start_re, end_re = SECTION_PATTERNS[name]
    starts = [m.start() for m in re.finditer(start_re, text, re.I | re.M)]
    ends = [m.start() for m in re.finditer(end_re, text, re.I | re.M)]
    best = ""
    for s in starts:
        e = next((e for e in ends if e > s + 20), len(text))
        chunk = text[s:e]
        if len(chunk) > len(best):
            best = chunk
    return best


# ---------------------------------------------------------------------------
# 3. Comparing two texts
# ---------------------------------------------------------------------------
_NUM = re.compile(r"\(?[$€£]?\s?\d[\d,]*(\.\d+)?\s?(%|percent|million|billion|thousand|bps|basis points)?\)?", re.I)
_QTR = re.compile(r"\b(first|second|third|fourth|1st|2nd|3rd|4th)\b(?=[ -](quarter|half|fiscal))", re.I)
_MONTHS = re.compile(r"\b(january|february|march|april|may|june|july|august|september|october|november|december)\b(?= \d)", re.I)
_PERIOD = re.compile(r"\b(three|six|nine|twelve)\b(?=[ -]months)", re.I)


def normalize(s):
    """Lowercase and blank out numbers/dates/quarter names, so only WORDING changes count."""
    s = s.lower().replace("’", "'").replace("“", '"').replace("”", '"')
    s = _MONTHS.sub("<m>", s)
    s = _QTR.sub("<q>", s)
    s = _PERIOD.sub("<p>", s)
    s = _NUM.sub(" # ", s)
    s = re.sub(r"[^a-z#<>' -]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def sentences(text):
    """Split into sentences, dropping tiny fragments (page numbers, headers like 'Table of Contents')."""
    out = []
    for para in text.split("\n"):
        para = para.strip()
        for s in re.split(r"(?<=[.!?;])\s+(?=[A-Z\"“(•])", para):
            s = s.strip(" •-–—")
            if len(re.findall(r"[A-Za-z]{2,}", s)) >= 5 and not re.match(r"^table of contents", s, re.I):
                out.append(s)
    return out


def _wordlist_re(words):
    parts = []
    for w in words:
        w = re.escape(w).replace(r"\ ", r"\s+")
        parts.append(w[:-2] + r"\w*" if w.endswith(r"\*") else w)
    return re.compile(r"\b(" + "|".join(parts) + r")\b", re.I)


_WORD_RES = {k: _wordlist_re(v) for k, v in WORDS.items()}
_FLAG_RE = re.compile(r"\b(" + "|".join(re.escape(f) for f in RED_FLAGS) + r")", re.I)


def tone(text):
    """Counts per 10,000 words for each word list."""
    n = max(len(re.findall(r"[A-Za-z']+", text)), 1)
    return {k: round(len(r.findall(text)) * 10000 / n, 1) for k, r in _WORD_RES.items()} | {"words": n}


def red_flags(text):
    return Counter(m.group(1).lower() for m in _FLAG_RE.finditer(text))


def similarity(sd):
    """
    0-100: share of the text (old and new together, by words) that carried over unchanged.
    A reworded sentence counts as half-changed. Number-only edits count as unchanged.
    """
    def wc(x):
        return len(x.split())
    same = sd["unchanged_words"]
    total = same * 2 + sum(wc(x) for x in sd["added"]) + sum(wc(x) for x in sd["removed"]) \
        + sum(wc(o) + wc(n) for o, n in sd["reworded"])
    half = sum(wc(o) + wc(n) for o, n in sd["reworded"]) / 2
    return round(100 * (same * 2 + half) / total, 1) if total else 100.0


def _score(s):
    """How interesting a sentence is: red flags count most, then guidance, negative, hedging."""
    return (5 * len(_FLAG_RE.findall(s)) + 3 * len(_WORD_RES["guidance"].findall(s))
            + 2 * len(_WORD_RES["negative"].findall(s)) + len(_WORD_RES["hedging"].findall(s))
            + len(_WORD_RES["confident"].findall(s)))


def word_diff(old, new):
    """Show a reworded sentence as markdown: ~~removed words~~ **added words**."""
    a, b = old.split(), new.split()
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            out.append(" ".join(a[i1:i2]))
        if op in ("delete", "replace"):
            out.append("~~" + " ".join(a[i1:i2]) + "~~")
        if op in ("insert", "replace"):
            out.append("**" + " ".join(b[j1:j2]) + "**")
    return " ".join(out)


def sentence_diff(old_text, new_text, reword_cutoff=0.55):
    """
    Match sentences between the two versions.
      unchanged : same wording (numbers may differ)  -> ignored
      reworded  : clearly the same sentence, but the words changed
      added     : brand-new sentence
      removed   : sentence that disappeared
    """
    olds, news = sentences(old_text), sentences(new_text)
    on = [normalize(s) for s in olds]
    nn = [normalize(s) for s in news]
    old_left = {}
    for i, k in enumerate(on):
        old_left.setdefault(k, []).append(i)
    used_old, new_left, same_words = set(), [], 0
    for j, k in enumerate(nn):
        if old_left.get(k):
            used_old.add(old_left[k].pop(0))
            same_words += len(news[j].split())
        else:
            new_left.append(j)
    rest_old = [i for i in range(len(olds)) if i not in used_old]
    old_sets = {i: set(on[i].split()) for i in rest_old}
    reworded, added = [], []
    for j in new_left:
        ws = set(nn[j].split())
        best, best_i = 0.0, None
        for i in rest_old:
            if i in used_old:
                continue
            jac = len(ws & old_sets[i]) / max(len(ws | old_sets[i]), 1)
            if jac > best:
                best, best_i = jac, i
        if best_i is not None and best >= 0.35:
            r = difflib.SequenceMatcher(None, on[best_i].split(), nn[j].split(), autojunk=False).ratio()
            if r >= reword_cutoff:
                used_old.add(best_i)
                reworded.append((olds[best_i], news[j]))
                continue
        added.append(news[j])
    removed = [olds[i] for i in rest_old if i not in used_old]
    return {"added": added, "removed": removed, "reworded": reworded,
            "unchanged": len(news) - len(added) - len(reworded), "unchanged_words": same_words}


def _grams(text, n=3):
    c = Counter()
    for sent in sentences(text):
        # split at numbers/dates so "months ended # from" doesn't become a fake phrase
        for seg in re.split(r"\s*(?:#|<q>|<m>|<p>)\s*", normalize(sent)):
            words = seg.split()
            for i in range(len(words) - n + 1):
                g = words[i:i + n]
                if sum(w not in STOP for w in g) >= 2:
                    c[" ".join(g)] += 1
    return c


def phrase_changes(old_text, new_text, min_count=2, top=15):
    """3-word phrases used min_count+ times in one version and never in the other."""
    a, b = _grams(old_text), _grams(new_text)

    def pick(src, other):
        cands = [(g, c) for g, c in src.items() if c >= min_count and other.get(g, 0) == 0]
        cands.sort(key=lambda x: (-(_score(x[0]) > 0), -x[1], x[0]))
        chosen, seen2 = [], set()
        for g, c in cands:
            w = g.split()
            pairs = {" ".join(w[i:i + 2]) for i in range(len(w) - 1)}
            if pairs & seen2:
                continue      # overlaps a phrase we already listed
            seen2 |= pairs
            chosen.append((g, c))
            if len(chosen) >= top:
                break
        return chosen
    return {"dropped": pick(a, b), "new": pick(b, a)}


def guidance_moves(text):
    t = text.lower()
    return [k for k, pat in GUIDANCE_MOVES.items() if re.search(pat, t)]


def compare(old_text, new_text):
    """Everything above in one dict."""
    to, tn = tone(old_text), tone(new_text)
    fo, fn = red_flags(old_text), red_flags(new_text)
    flags = []
    for k in sorted(set(fo) | set(fn)):
        if fo[k] != fn[k] and (fo[k] == 0 or fn[k] == 0 or abs(fn[k] - fo[k]) >= max(2, 0.5 * fo[k])):
            flags.append((k, fo[k], fn[k]))
    sd = sentence_diff(old_text, new_text)
    return {
        "similarity": similarity(sd),
        "tone_old": to, "tone_new": tn,
        "flags": flags,
        "sentences": sd,
        "phrases": phrase_changes(old_text, new_text),
        "guidance_old": guidance_moves(old_text), "guidance_new": guidance_moves(new_text),
    }


# ---------------------------------------------------------------------------
# 4. Writing it up as markdown
# ---------------------------------------------------------------------------
def _clip(s, n=400):
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + " ..."


def verdict(sim, baseline):
    """Is this much rewriting unusual FOR THIS COMPANY? Compares with the previous comparison."""
    if baseline is None:
        return "no earlier comparison to judge against yet"
    if sim < baseline - 10:
        return f"MORE rewriting than usual (last time: {baseline}%): read this one"
    if sim > baseline + 10:
        return f"less rewriting than usual (last time: {baseline}%)"
    return f"about normal for this company (last time: {baseline}%)"


def to_markdown(title, old_label, new_label, res, max_items=12):
    s = res["sentences"]
    L = [f"## {title}", "", f"Comparing **{new_label}** (new) against **{old_label}** (old).", ""]
    sim = res["similarity"]
    L.append(f"- **Similarity:** {sim}% ({verdict(sim, res.get('baseline'))})")
    L.append(f"- **Length:** {res['tone_old']['words']:,} -> {res['tone_new']['words']:,} words")
    L.append(f"- **Sentences:** {len(s['added'])} new, {len(s['removed'])} removed, "
             f"{len(s['reworded'])} reworded, {s['unchanged']} unchanged (number-only changes count as unchanged)")
    go, gn = res["guidance_old"], res["guidance_new"]
    if go or gn:
        L.append(f"- **Guidance language:** before: {', '.join(go) or 'none'}; now: {', '.join(gn) or 'none'}")
    L += ["", "**Tone** (mentions per 10,000 words; a big jump in hedging or negative words is the tell)", "",
          "| word list | old | new | change |", "|---|---:|---:|---:|"]
    for k in WORDS:
        a, b = res["tone_old"][k], res["tone_new"][k]
        L.append(f"| {k} | {a} | {b} | {b - a:+.1f} |")
    if res["flags"]:
        L += ["", "**Red-flag terms that appeared, vanished or jumped** (count old -> new)", ""]
        for k, a, b in res["flags"]:
            tag = "NEW" if a == 0 else "GONE" if b == 0 else "changed"
            L.append(f"- `{k}`: {a} -> {b} ({tag})")
    ph = res["phrases"]
    if ph["dropped"] or ph["new"]:
        L += ["", "**Phrases management stopped using** (used 2+ times before, zero now)", ""]
        L += [f"- \"{g}\" (x{c})" for g, c in ph["dropped"]] or ["- none"]
        L += ["", "**Phrases that are new** (2+ times now, never before)", ""]
        L += [f"- \"{g}\" (x{c})" for g, c in ph["new"]] or ["- none"]

    def ranked(items, key=lambda x: x):
        return sorted(items, key=lambda x: -_score(key(x)))[:max_items]
    if s["reworded"]:
        L += ["", f"**Reworded sentences** (most interesting first; ~~old words~~ **new words**)", ""]
        L += [f"- {_clip(word_diff(o, n), 700)}" for o, n in ranked(s["reworded"], key=lambda x: x[1] + x[0])]
    if s["added"]:
        L += ["", "**New sentences**", ""] + [f"- {_clip(x)}" for x in ranked(s["added"])]
    if s["removed"]:
        L += ["", "**Removed sentences**", ""] + [f"- {_clip(x)}" for x in ranked(s["removed"])]
    more = max(0, len(s["added"]) - max_items) + max(0, len(s["removed"]) - max_items) + max(0, len(s["reworded"]) - max_items)
    if more:
        L += ["", f"_{more} lower-priority changes not shown._"]
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------------------
# 5. One company, start to finish
# ---------------------------------------------------------------------------
def run_company(ticker):
    """
    Returns a list of dicts, one per comparison:
      {doc, old_label, new_label, new_id, result, markdown, note}
    """
    ft = filings_table(ticker)
    out = []

    # (a) earnings press release, this quarter vs last
    er = earnings_releases(ft, 3)
    if len(er) >= 2:
        new, old = er.iloc[0], er.iloc[1]
        tn, to = fetch_text(exhibit_991_url(new)), fetch_text(exhibit_991_url(old))
        res = compare(to, tn)
        if len(er) == 3:   # how much did the PREVIOUS release change? = "normal" for this company
            res["baseline"] = similarity(sentence_diff(fetch_text(exhibit_991_url(er.iloc[2])), to))
        nl, ol = f"earnings release filed {new['filed']}", f"earnings release filed {old['filed']}"
        out.append({"doc": "press_release", "old_label": ol, "new_label": nl, "new_id": new["accession"],
                    "new_filed": new["filed"], "result": res,
                    "markdown": to_markdown("Earnings press release (quarter vs. prior quarter)", ol, nl, res)})

    # (b) 10-Q / 10-K sections, vs. same filing a year ago
    latest, yago = periodic_pair(ft)
    if latest is None or yago is None:
        return out
    cache = {}

    def text_of(row):
        if row["url"] not in cache:
            cache[row["url"]] = fetch_text(row["url"])
        return cache[row["url"]]

    def label(row):
        return f"{row['form']} for period {row['period']} (filed {row['filed']})"

    tn, to = text_of(latest), text_of(yago)
    y2 = same_period(ft, yago, 1)    # two years ago, to see how much the text USUALLY changes
    t2 = text_of(y2) if y2 is not None else None

    # MD&A: same quarter last year
    a, b, note = cut_section(to, "mdna"), cut_section(tn, "mdna"), ""
    if not a or not b:
        a, b, note = to, tn, "Couldn't find the MD&A heading, so this compares the whole filing."
    res = compare(a, b)
    if t2 and not note and cut_section(t2, "mdna"):
        res["baseline"] = similarity(sentence_diff(cut_section(t2, "mdna"), a))
    md = to_markdown(f"{latest['form']} MD&A (vs. same filing a year ago)", label(yago), label(latest), res)
    if note:
        md = md.replace("\n", f"\n_{note}_\n", 1)
    out.append({"doc": f"{latest['form'].lower().replace('-', '')}_mdna", "old_label": label(yago),
                "new_label": label(latest), "new_id": latest["accession"], "new_filed": latest["filed"],
                "result": res, "markdown": md})

    # Risk factors. Many 10-Qs just say "no material changes" (a short stub), while others
    # reprint the whole list. Comparing a stub to a full list is meaningless, so we compare
    # like with like: year-ago filing if it's the same kind, else the most recent earlier
    # filing that is (usually the last 10-K).
    new_risk = cut_section(tn, "risk")
    if not new_risk:
        return out

    def full(txt):
        return len(txt.split()) >= 1500

    def alike(x, y):    # roughly the same size (within 2x), i.e. the same kind of section
        nx, ny = len(x.split()), len(y.split())
        return 0.5 <= nx / max(ny, 1) <= 2

    old_row, old_risk = yago, cut_section(to, "risk")
    if not old_risk or not alike(old_risk, new_risk):
        old_row, old_risk = None, ""
        earlier = ft[ft["form"].isin(["10-Q", "10-K"]) & (ft["filed"] < latest["filed"])].head(6)
        if full(new_risk):   # a full list compares best with the last 10-K's full list
            earlier = pd.concat([earlier[earlier["form"] == "10-K"], earlier[earlier["form"] != "10-K"]])
        for _, row in earlier.iterrows():
            cand = cut_section(text_of(row), "risk")
            if cand and alike(cand, new_risk):
                old_row, old_risk = row, cand
                break
    if old_row is None:
        return out
    res = compare(old_risk, new_risk)
    kind = "full list" if full(new_risk) else "short update"
    md = to_markdown(f"{latest['form']} Risk factors ({kind}, vs. {label(old_row)})", label(old_row), label(latest), res)
    if full(new_risk) and not full(cut_section(to, "risk") or ""):
        md = md.replace("\n", "\n_Note: a year ago this section was only a short 'no material changes' stub; "
                        "this quarter they reprinted the full risk factor list, which itself can mean something changed._\n", 1)
    out.append({"doc": f"{latest['form'].lower().replace('-', '')}_risk", "old_label": label(old_row),
                "new_label": label(latest), "new_id": latest["accession"], "new_filed": latest["filed"],
                "result": res, "markdown": md})
    return out


if __name__ == "__main__":
    t = sys.argv[1] if len(sys.argv) > 1 else "PODD"
    for item in run_company(t):
        print(item["markdown"])
