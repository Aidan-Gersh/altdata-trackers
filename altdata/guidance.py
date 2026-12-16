"""
guidance.py: read the GUIDANCE (management's own forecast) out of an earnings press release,
and compare it with the previous quarter's guidance and with Wall Street's consensus.

WHY IT MATTERS FOR A PITCH
    After an earnings report the stock usually moves more on the forecast than on the quarter
    that just ended. "Beat and raise" vs "beat but guided below the Street" can be a 15% swing.
    Judges love a pitch that says exactly where guidance sits vs consensus and vs last quarter.

HOW IT WORKS (no AI, just pattern matching, so it costs nothing)
    1. Turn the press release HTML into lines of text, keeping tables (guidance is often a table).
    2. Keep lines that look forward-looking ("expects", "outlook", "guidance", "now sees"...) or
       that sit under an "Outlook"/"Guidance" heading.
    3. In each line find a number or a range ("$810 million to $820 million", "$1.20 - $1.30",
       "10% to 12%") and the metric just before it (revenue, EPS, EBITDA, gross margin...).
    4. Work out the period: full year (with the year if written) or a quarter.

    It's a good first pass, not perfect: releases are written in many styles. The report always
    shows the original sentence next to each number so you can check it in two seconds.

TRY IT
    python -m altdata.guidance <url of an earnings press release (exhibit 99.1)>
"""
import re
import sys

from bs4 import BeautifulSoup

# Metric names, most specific first. The label on the left is what the report shows.
METRICS = [
    ("tax rate", r"tax rate"),
    ("operating cash flow", r"operating cash flow|cash flows? from operations|cash from operations"),
    ("EPS", r"earnings per (?:diluted )?share|\bEPS\b|per diluted share|diluted earnings|net income per share"),
    ("EBITDA", r"\bEBITDA"),
    ("operating income", r"operating (?:income|profit)|\bEBIT\b"),
    ("free cash flow", r"free cash flow"),
    ("gross margin", r"gross (?:profit )?margin"),
    ("operating margin", r"operating margin"),
    ("capex", r"capital expenditures?|\bcapex\b"),
    ("revenue", r"net sales|net revenues?|total revenues?|revenues?|\bsales\b"),
]
_METRIC_RES = [(name, re.compile(p, re.I)) for name, p in METRICS]

FORWARD = re.compile(
    r"\b(expect\w*|outlook|guidance|guide[sd]?|anticipat\w*|forecast\w*|project\w*|now sees|sees|"
    r"reaffirm\w*|reiterat\w*|rais\w*|lower\w*|narrow\w*|updat\w*|maintain\w*|target\w*|will be)\b", re.I)
HEADER = re.compile(r"\b(outlook|guidance|targets|financial expectations)\b", re.I)
FUTURE = re.compile(r"\b(expect\w*|anticipat\w*|forecast\w*|project(?:s|ed|ing|ion)\b|will|now sees|sees|outlook|"
                    r"target\w*|assum\w*|plan(?:s|ned)? to|guid(?:e|es|ing))\b", re.I)
PAST = re.compile(r"\b(increased|decreased|grew|rose|fell|declined|improved|totaled|totalled|reached|delivered|"
                  r"achieved|reported|was|were|up|down)\b", re.I)
NOT_GUIDE = re.compile(r"(prior|previous|previously|was|were|from|compared to|versus|vs\.?)\W*(guidance\W*)?"
                       r"(was\W*)?(of\W*|between\W*|in the range of\W*)?\W*$", re.I)
NEGATIVE = re.compile(r"(declin\w*|decrease\w*|down|negative|contraction)\W+(?:\w+\W+){0,3}$", re.I)
FULL_YEAR = re.compile(r"full[- ]year|fiscal(?: year)?\s*(?:20)?\d{2}|\bFY\s?'?(?:20)?\d{2}\b|\bfor (?:the )?(?:fiscal )?(?:year )?20\d\d\b|\b20\d\d\b (?:outlook|guidance)|annual", re.I)
QUARTER = re.compile(r"\b(first|second|third|fourth)[- ]quarter\b|\bF?Q[1-4]\b|next quarter|the quarter ending", re.I)
YEAR = re.compile(r"\b(?:fiscal(?: year)?\s*|FY\s?'?)?(20\d\d)\b", re.I)
HIST = re.compile(r"\b(compared (?:to|with)|prior[- ]year period|year[- ]ago|was \$|were \$|increased \d|decreased \d|"
                  r"three months ended|six months ended|nine months ended|twelve months ended)\b", re.I)

_N = r"(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?"
_U = r"(%|percent\b|million|billion|thousand|M\b|B\b|bn\b|mm\b)"
RANGE = re.compile(
    rf"(?P<c1>\$)?\s?(?P<a>{_N})\s?(?P<u1>{_U})?\s*(?:to|and|-|–|—|through|\|)\s*(?P<c2>\$)?\s?(?P<b>{_N})\s?(?P<u2>{_U})?",
    re.I)
PLUSMINUS = re.compile(rf"(?P<c1>\$)?\s?(?P<a>{_N})\s?(?P<u1>{_U})?\s*(?:±|\+/-|plus or minus)\s*(?P<c2>\$)?\s?(?P<b>{_N})\s?(?P<u2>{_U})?", re.I)
SINGLE = re.compile(rf"(?:approximately|about|around|of|at least|roughly|~|be)\s+(?P<c1>\$)?\s?(?P<a>{_N})\s?(?P<u1>{_U})?", re.I)

SCALE = {"thousand": 0.001, "million": 1.0, "m": 1.0, "mm": 1.0, "billion": 1000.0, "b": 1000.0, "bn": 1000.0}


def release_lines(html):
    """Press release HTML -> list of text lines. Table rows become 'cell | cell | cell'."""
    soup = BeautifulSoup(html, "html.parser")
    for t in soup(["script", "style"]):
        t.decompose()
    for t in soup.find_all(re.compile(r"^ix:header$", re.I)):
        t.decompose()
    for tr in soup.find_all("tr"):
        cells = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])]
        cells = [c for c in cells if c and c not in ("$", "%", ")")]
        tr.replace_with(soup.new_string("\n" + " | ".join(cells) + "\n"))
    for br in soup.find_all("br"):
        br.replace_with("\n")
    for t in soup.find_all(["p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "table"]):
        t.insert_after("\n")
    text = soup.get_text("").replace("\xa0", " ").replace("​", "")
    lines = []
    for ln in text.split("\n"):
        ln = re.sub(r"\s+", " ", ln).strip()
        # "$ 810" -> "$810" and "( 1.2 )" style table leftovers
        ln = re.sub(r"\$\s+(?=\d)", "$", ln)
        if ln:
            lines.append(ln)
    return lines


def _num(m, which):
    whole = m.group(which).replace(",", "")
    return float(whole)


def _value(m):
    """A regex match -> (low, high, unit) with money in $ millions, EPS in $, % in %."""
    g = m.groupdict()
    u1 = (g.get("u1") or "").lower()
    u2 = (g.get("u2") or "").lower()
    ua, ub = (u1 or u2), (u2 or u1)
    dollar = bool(g.get("c1") or g.get("c2"))
    a = _num(m, "a")
    b = _num(m, "b") if g.get("b") else a
    if ub in ("%", "percent"):
        return a, b, "%"
    if ub in SCALE:
        return a * SCALE.get(ua, SCALE[ub]), b * SCALE[ub], "$M"
    if dollar:
        return a, b, "$"          # per-share amount, e.g. EPS of $1.20 to $1.30
    return None


def _metric_before(text, pos):
    """The metric named closest BEFORE position pos (within 160 characters), else anywhere."""
    window = text[max(0, pos - 160):pos]
    best, best_at = None, -1
    for name, rx in _METRIC_RES:
        for mm in rx.finditer(window):
            if mm.start() > best_at:
                best, best_at = name, mm.start()
    if best:
        return best
    for name, rx in _METRIC_RES:
        if rx.search(text):
            return name
    return None


def _period(text, context, near=""):
    for src in (near, text, context):
        if QUARTER.search(src or ""):
            q = QUARTER.search(src).group(0)
            return "quarter", q
        if FULL_YEAR.search(src or ""):
            y = YEAR.search(src)
            return "full year", (y.group(1) if y else "")
    return "?", ""


def extract(lines):
    """
    Find guidance items in a press release.
    Returns a list of dicts: metric, period, year, low, high, mid, unit, adjusted, text.
    """
    items, seen = [], set()
    zone, context, last_period = 0, "", ("?", "")
    for ln in lines:
        if HEADER.search(ln) and len(ln) < 160 and not re.search(r"\$\s?\d|\d\s?(%|percent|million|billion)", ln, re.I):
            zone, context, last_period = 25, ln, ("?", "")          # the next ~25 lines are probably the outlook section
        elif zone:
            zone -= 1
        if len(ln) > 900:
            continue
        forward = bool(FORWARD.search(ln))
        if not (forward or zone):
            continue
        if HIST.search(ln) and not re.search(r"expect|guidance|outlook|anticipat|now sees", ln, re.I):
            continue
        if QUARTER.search(ln) or FULL_YEAR.search(ln):
            if zone and len(ln) < 220 and not RANGE.search(ln):
                context = ln                # e.g. "Full Year 2027 Outlook:" heading inside the section
        spans, taken = [], []

        def free(m):
            return not any(a <= m.start("a") < b or a < m.end() <= b for a, b in taken)

        for m in PLUSMINUS.finditer(ln):          # "$61.5 billion ± $1.5 billion"
            v = _value(m)
            if v and v[2] != "%":
                lo, hi = v[0], v[1]
                spans.append((m, (lo - hi, lo + hi, v[2])))
                taken.append((m.start(), m.end()))
        for m in RANGE.finditer(ln):
            v = _value(m)
            if v and free(m) and not (v[2] == "$M" and v[0] > v[1] * 1.5):
                spans.append((m, v))
                taken.append((m.start(), m.end()))
        for m in SINGLE.finditer(ln):
            if not free(m):
                continue
            v = _value(m)
            if v:
                spans.append((m, v))
        if not FUTURE.search(ln) and PAST.search(ln):
            continue                        # a results line ("revenue increased 19% to $842M")
        for m, (lo, hi, unit) in spans:
            start = m.start("a")
            before = ln[max(0, start - 60):start]
            if NOT_GUIDE.search(before) or re.search(r"\b(increased|decreased|grew|rose|fell|declined)\b[^.;]{0,40}$", before, re.I):
                continue                    # "(prior guidance was $154M to $161M)" / "increased $11M to $35M"
            if re.search(r"\b(exclud\w*|includ\w*|impact of|benefit of|contribute\w*)\W+(?:\w+\W+){0,3}$", before, re.I):
                continue                    # "excludes approximately $0.15 of restructuring"
            metric = _metric_before(ln, start)
            if not metric or metric == "tax rate":
                continue
            if unit == "$" and metric not in ("EPS",):
                if metric == "revenue" and lo < 50:   # "$1.20" with "sales" nearby is still per-share
                    continue
            if metric == "EPS" and unit == "$M":
                continue
            if unit == "%":
                if NEGATIVE.search(ln[max(0, start - 40):start]):
                    lo, hi = -hi, -lo                  # "a decline of 7% to 8%" -> -8% to -7%
                metric = {"revenue": "revenue growth", "operating income": "operating margin",
                          "EBITDA": "EBITDA margin", "EPS": "EPS growth"}.get(metric, metric)
            elif metric in ("tax rate", "gross margin", "operating margin"):
                continue
            near = ln[max(0, start - 120):start]
            ptype, plabel = _period(ln, context, near)
            if ptype == "?" and zone and last_period[0] != "?":
                ptype, plabel = last_period
            if ptype != "?":
                last_period = (ptype, plabel)
            year = plabel if ptype == "full year" else ""
            adjusted = bool(re.search(r"adjusted|non-gaap|core|organic", ln[max(0, start - 80):start], re.I))
            key = (metric, ptype, year, unit, adjusted)
            same_value = (metric, unit, adjusted, lo, hi)   # one number repeated in headline and body
            if key in seen or same_value in seen:
                continue
            seen.add(key)
            seen.add(same_value)
            items.append({"metric": metric, "period": ptype, "period_label": plabel, "year": year,
                          "low": lo, "high": hi, "mid": (lo + hi) / 2, "unit": unit,
                          "adjusted": adjusted, "text": ln[:400]})
    return items


def label(item):
    p = item["period"]
    if p == "full year":
        p = f"FY{item['year']}" if item["year"] else "full year"
    elif p == "quarter":
        p = item["period_label"].lower()
    adj = "adj. " if item["adjusted"] else ""
    return f"{adj}{item['metric']} ({p})"


def fmt(item, which="range"):
    u = item["unit"]

    def one(x):
        if u == "$M":
            return f"${x / 1000:,.2f}B" if x >= 1000 else f"${x:,.0f}M"
        if u == "$":
            return f"${x:,.2f}"
        return f"{x:g}%"
    if which == "mid" or item["low"] == item["high"]:
        return one(item["mid"])
    return f"{one(item['low'])} to {one(item['high'])}"


def compare(new_items, old_items, tol=0.005):
    """
    Match each new guidance item with the same metric/period/year last quarter.
    Returns rows: item, old (or None), change in {raised, lowered, maintained, narrowed, widened, new}.
    """
    rows = []
    old_by = {(o["metric"], o["period"], o["year"], o["unit"], o["adjusted"]): o for o in old_items}
    for it in new_items:
        o = None
        if it["period"] == "full year":
            o = old_by.get((it["metric"], it["period"], it["year"], it["unit"], it["adjusted"]))
        if o is None:
            change = "new" if it["period"] != "quarter" else "quarter guide"
        else:
            d = (it["mid"] - o["mid"]) / abs(o["mid"]) if o["mid"] else 0
            if it["unit"] == "%":
                d = (it["mid"] - o["mid"]) / 100
            if d > tol:
                change = "raised"
            elif d < -tol:
                change = "lowered"
            elif (it["high"] - it["low"]) < (o["high"] - o["low"]) * 0.9:
                change = "narrowed"
            elif (it["high"] - it["low"]) > (o["high"] - o["low"]) * 1.1:
                change = "widened"
            else:
                change = "maintained"
        rows.append({"item": it, "old": o, "change": change})
    return rows


if __name__ == "__main__":
    from .common import get
    for it in extract(release_lines(get(sys.argv[1], timeout=60).text)):
        print(f"{label(it):40s} {fmt(it):28s} | {it['text'][:120]}")
