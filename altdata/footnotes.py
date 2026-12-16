"""
footnotes.py: catch QUIET changes in a company's 10-Q / 10-K footnotes.

THE IDEA
    The headline numbers get read by everyone. The footnotes (how revenue is recognized, how the
    segments are cut, what the reserves assume, who the related parties are, which accounting
    policies changed) get read by almost nobody, and they change quietly: one new sentence about
    "extended payment terms", a segment merged into "Other", a reserve now "based on management's
    judgment" instead of history. Those are often the earliest written trace of a problem (or of a
    fix) that shows up in the numbers a quarter or two later.

HOW IT FINDS THE FOOTNOTES (no guessing at headings)
    Since 2019-2021 every 10-Q / 10-K is "inline XBRL": each footnote is wrapped in a machine tag
    such as us-gaap:RevenueFromContractWithCustomerTextBlock or us-gaap:SegmentReportingDisclosure
    TextBlock, and each accounting policy in its own ...PolicyTextBlock tag. So we can pull every
    footnote out by its tag and line it up with the SAME tag in the previous filing, even if the
    company renumbered its notes.

WHAT IT COMPARES
    Latest filing vs. the previous filing of the SAME form (10-Q vs. the last 10-Q, which is the
    quarter-over-quarter change; 10-K vs. last year's 10-K). Comparing a full 10-K note with a short
    10-Q note would make everything look rewritten, so we don't.
    The previous pair (previous vs. the one before it) is the "usual" amount of rewriting for each
    footnote, so a note that's rewritten every quarter doesn't drown out one that never changes.

WHAT COUNTS AS INTERESTING (the score)
    * rewriting beyond the footnote's usual amount (numbers are ignored: "$5M -> $6M" is not a change)
    * accounting "tell" words appearing in new / removed / reworded sentences (TELLS below:
      change in estimate, out-of-period, variable consideration, extended payment terms, factoring,
      principal vs. agent, chief operating decision maker, related party ...)
    * a footnote that is brand new, or one that disappeared
    * weighted by area: revenue, related party, segments, reserves, concentration weigh most
    * marked down when the change is clearly a new accounting rule everyone adopted (ASU 20xx-xx),
      because those rewrites hit every company at once and say little about this one

HOW TO RUN (normally GitHub runs it for you, see footnote_watch.py)
    python -m altdata.footnotes PODD
"""
import copy
import datetime as dt
import gzip
import json
import os
import re
import sys
import time

import pandas as pd
from bs4 import BeautifulSoup

from .common import get
from . import langdiff

# ---------------------------------------------------------------------------
# Areas: which footnotes matter most. First match wins (checked against the tag name).
# weight = how much a change here counts in the score.
# ---------------------------------------------------------------------------
AREAS = [
    ("related party", 1.6, r"RelatedParty|Affiliate"),
    ("segments", 1.4, r"Segment"),
    ("revenue", 1.5, r"Revenue|ContractWithCustomer|DeferredIncome|ContractAsset|ContractLiabilit"),
    ("concentration", 1.4, r"Concentration|MajorCustomer|SignificantCustomer"),
    ("reserves", 1.3, r"Allowance|CreditLoss|Warrant(y|ies)|Reserve|Inventor|Contingenc|Commitment|Guarantee"
                      r"|Litigation|Legal|Receivable|Return|Rebate|Restructuring|Impairment|Goodwill|Accrued"),
    ("debt", 1.2, r"Debt|Borrowing|CreditFacilit|LineOfCredit|Notes(Payable)?|Convertible|Financing|SupplierFinance"),
    ("accounting policy", 1.2, r"Polic(y|ies)|Pronouncement|AccountingStandard|BasisOfPresentation|AccountingChange"
                               r"|ErrorCorrection|Restatement|PriorPeriod|ChangeInAccounting|UseOfEstimates"),
    ("subsequent events", 0.7, r"SubsequentEvent"),
    ("other", 1.0, r"."),
]

# Accounting "tells": wording that, when it shows up in a changed sentence, usually means something.
# (term, points, short plain-English meaning shown in the report)
TELLS = [
    (r"change[sd]? in (accounting )?estimates?|revised (its |our )?estimates?", 8, "changed an estimate"),
    (r"(reduc|increas|lower|releas|revers|adjust)\w* (its |our |the )?(estimated |estimate of )?([\w-]+ )?"
     r"(warranty |bad debt |credit loss |returns? |rebate |inventory |litigation )?(liabilit|reserve|allowance|accrual|provision)",
     9, "reserve released or built"),
    (r"than (initially |originally |previously )?(estimated|expected|anticipated)", 6, "an estimate proved wrong"),
    (r"out[- ]of[- ]period|immaterial (error|correction)|revision of (prior|previously)|revised prior period"
     r"|previously (issued|reported) .{0,40}(revised|corrected)", 10, "fixed an old error quietly"),
    (r"restat", 10, "restatement"),
    (r"reclassif", 4, "moved numbers between lines"),
    (r"variable consideration|price concession|constrain(ed|t) (the )?(estimate|variable)", 6, "revenue depends on estimates"),
    (r"extended (payment )?terms|longer payment|payment terms (of|up to) (up to )?\d{2,3} days|deferred payment", 8, "customers paying later"),
    (r"payment terms", 3, "payment terms"),
    (r"bill[- ]and[- ]hold|consignment|right of return|channel inventor|distributor inventor|sell[- ]through", 7, "channel/returns risk"),
    (r"principal (versus|vs\.?|or) (an )?agent|gross basis|net basis|on a net basis|on a gross basis", 7, "gross vs. net revenue"),
    (r"factoring|sold (certain )?(accounts )?receivables|receivable purchase|supplier finance|supply chain financ", 8, "selling receivables / supplier finance"),
    (r"chief operating decision maker|reportable segments?|operating segments?", 5, "segment structure"),
    (r"related part", 8, "related party"),
    (r"variable interest entit|\bVIE\b|unconsolidated", 6, "off-balance-sheet entity"),
    (r"guarantee", 4, "guarantee"),
    (r"significant (judgment|estimate)|highly (judgmental|subjective)|critical audit matter", 4, "more judgment needed"),
    (r"useful li(fe|ves)|salvage value|depreciat\w* (period|li)", 6, "depreciation life changed"),
    (r"capitaliz", 4, "costs capitalized"),
    (r"impair", 5, "impairment"),
    (r"substantial doubt|going concern (doubt|uncertaint|qualification|explanatory)", 12, "going concern doubt"),
    (r"covenant|waiver|forbearance|amend(ed|ment) (to )?(the |our )?(credit|loan|indenture)", 7, "debt terms"),
    (r"material weakness|remediat", 9, "controls problem"),
    (r"excess (and|or) obsolete|obsolescence|write[- ]?downs?|net realizable", 6, "inventory write-down risk"),
    (r"(?<!representations and )(?<!representations, )warrant(y|ies)(?! of title)", 3, "warranty"),
    (r"rebate|chargeback|returns? reserve|sales returns", 5, "rebates/returns"),
    (r"concentration|largest customer|significant customer|one customer|(\d+|two|three) customers", 6, "customer concentration"),
    (r"subpoena|investigation|class action|settlement", 6, "legal"),
    (r"held for sale|discontinued operation|divest", 5, "selling a business"),
    (r"sale[- ]leaseback", 6, "sale-leaseback"),
    (r"tariff", 3, "tariffs"),
]
_TELL_RES = [(re.compile(p, re.I), pts, label) for p, pts, label in TELLS]
_ASU = re.compile(r"\bASU\s*(No\.\s*)?\d{4}-\d{2}|Accounting Standards Update|DISE|Topic 280|Topic 740", re.I)


# ---------------------------------------------------------------------------
# 1. Pull every tagged footnote out of a filing
# ---------------------------------------------------------------------------
def _is_textblock(tag):
    return tag.name == "ix:nonnumeric" and str(tag.get("name", "")).endswith("TextBlock")


def pretty(concept):
    """us-gaap:RevenueFromContractWithCustomerTextBlock -> 'Revenue From Contract With Customer'"""
    name = concept.split(":")[-1]
    name = re.sub(r"(Disclosure)?(Policy)?TextBlock$", lambda m: " policy" if m.group(2) else "", name)
    name = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", name)
    return name.replace(" And ", " and ").replace(" Of ", " of ").replace(" To ", " to ").strip()


def area_of(concept):
    name = concept.split(":")[-1]
    for area, w, pat in AREAS:
        if re.search(pat, name):
            return area, w
    return "other", 1.0


def extract_footnotes(html):
    """
    Returns {concept: {"text": ..., "title": ...}} for every TextBlock in an inline-XBRL filing.
    Footnotes split across pages (continuedAt -> ix:continuation) are stitched back together.
    Nested blocks (a policy inside the 'Significant accounting policies' note) are cut out of the
    parent so the same sentence is not reported twice.
    """
    soup = BeautifulSoup(html, "html.parser")
    conts = {c.get("id"): c for c in soup.find_all("ix:continuation") if c.get("id")}
    out = {}
    for tag in soup.find_all(_is_textblock):
        concept = tag.get("name")
        parts, node, seen = [tag], tag, set()
        while node is not None and node.get("continuedat") and node.get("continuedat") not in seen:
            seen.add(node.get("continuedat"))
            node = conts.get(node.get("continuedat"))
            if node is not None:
                parts.append(node)
        texts = []
        for p in parts:
            p = copy.copy(p)
            for inner in p.find_all(_is_textblock):
                inner.decompose()
            texts.append(langdiff.html_to_text(str(p)))
        text = "\n".join(t for t in texts if t).strip()
        if len(text.split()) < 8:
            continue
        first = text.split("\n", 1)[0].strip()
        ok = (3 <= len(first) <= 90 and 2 <= len(first.split()) <= 12 and not first.endswith(":")
              and len(re.findall(r"[A-Za-z]", first)) >= 6)
        title = first if ok else pretty(concept)
        if concept in out:   # the same tag used twice (two contexts): keep the longer one
            if len(text) <= len(out[concept]["text"]):
                continue
        out[concept] = {"text": text, "title": title}
    return out


# ---------------------------------------------------------------------------
# 2. Which filings to compare, with a small cache so each filing is downloaded once ever
# ---------------------------------------------------------------------------
SKIP_PREFIXES = ("ecd:", "dei:")    # insider trading plans / cover page: not footnotes


def keep_notes(notes):
    """
    Drop the duplicates inline XBRL creates: 'Schedule of ... Table' blocks are copies of a table that
    already sits inside a footnote, and some companies tag the same text twice under two names.
    """
    out, seen = {}, {}
    for concept in sorted(notes, key=lambda c: ("Table" in c or "Schedule" in c, c)):
        local = concept.split(":")[-1]
        if concept.startswith(SKIP_PREFIXES) or re.search(r"Table(TextBlock)?$|^Schedule", local):
            continue
        key = langdiff.normalize(notes[concept]["text"])[:2000]
        if key in seen:
            continue
        seen[key] = concept
        out[concept] = notes[concept]
    return out


def periodic_filings(ftable, n=3):
    """Latest 10-Q or 10-K and the previous n-1 filings of the SAME form, newest first."""
    p = ftable[ftable["form"].isin(["10-Q", "10-K"])]
    if p.empty:
        return []
    form = p.iloc[0]["form"]
    same = p[p["form"] == form].head(n)
    return [row for _, row in same.iterrows()]


def load_footnotes(row, cache_dir):
    """Footnotes of one filing, from the cache if we've read it before."""
    path = os.path.join(cache_dir, f"{row['accession']}.json.gz") if cache_dir else None
    if path and os.path.exists(path):
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return json.load(f)
    time.sleep(0.25)   # stay well under the SEC's 10 requests/second
    html = get(row["url"], timeout=90).text
    notes = extract_footnotes(html)
    if path and notes:
        os.makedirs(cache_dir, exist_ok=True)
        with gzip.open(path, "wt", encoding="utf-8") as f:
            json.dump(notes, f)
    return notes


# ---------------------------------------------------------------------------
# 3. Comparing one footnote with its previous version
# ---------------------------------------------------------------------------
def tells_in(sentences_):
    """Which accounting tells appear in these sentences -> {label: points}."""
    found = {}
    for s in sentences_:
        for rx, pts, label in _TELL_RES:
            if rx.search(s):
                found[label] = max(found.get(label, 0), pts)
    return found


def _tell_score(s):
    return sum(pts for rx, pts, _ in _TELL_RES if rx.search(s))


def compare_note(old, new):
    """old/new = footnote text (old may be None = brand-new footnote). Returns a result dict."""
    if old is None:
        sd = {"added": langdiff.sentences(new), "removed": [], "reworded": [], "unchanged": 0, "unchanged_words": 0}
        sim = 0.0
    elif new is None:
        sd = {"added": [], "removed": langdiff.sentences(old), "reworded": [], "unchanged": 0, "unchanged_words": 0}
        sim = 0.0
    else:
        sd = langdiff.sentence_diff(old, new)
        sim = langdiff.similarity(sd)
    # Tells count only if they are NEW to the footnote or were taken out (a tell word that was
    # there last quarter too, in a reworded sentence, isn't news).
    new_side = sd["added"] + [n for o, n in sd["reworded"]]
    old_side = sd["removed"] + [o for o, n in sd["reworded"]]
    t_new, t_old = tells_in(new_side), tells_in(old_side)
    added_tells = {k: v for k, v in t_new.items() if k not in t_old}
    removed_tells = {k: v for k, v in t_old.items() if k not in t_new}
    asu = bool(_ASU.search(" ".join(new_side)))
    return {"similarity": sim, "sd": sd, "tells_added": added_tells, "tells_removed": removed_tells,
            "asu": asu, "words_old": len((old or "").split()), "words_new": len((new or "").split())}


def score(res, area_weight, baseline, status):
    """
    How much a footnote change deserves your attention (0 = nothing, 20+ = read it, 40+ = loud).
    """
    sd = res["sd"]
    if status == "new":
        base = 18 + min(len(sd["added"]), 10)
    elif status == "gone":
        base = 14 + min(len(sd["removed"]), 10)
    else:
        rewrite = 100 - res["similarity"]
        usual = (100 - baseline) if baseline is not None else 10.0   # most notes change <10% a quarter
        base = max(0.0, rewrite - usual) * 0.6 + min(len(sd["added"]) + len(sd["removed"]), 10)
        if rewrite < 1:
            return 0.0
    base += sum(res["tells_added"].values()) + 0.6 * sum(res["tells_removed"].values())
    s = base * area_weight
    if res["asu"]:
        s *= 0.4    # new accounting rule: everyone rewrote this note
    return round(s, 1)


def headline(item):
    """A short 'what changed' cell for the summary table."""
    res, bits = item["result"], []
    if item["status"] == "new":
        bits.append("NEW footnote")
    elif item["status"] == "gone":
        bits.append("footnote REMOVED")
    else:
        sd = res["sd"]
        bits.append(f"{len(sd['added'])} new / {len(sd['removed'])} removed / {len(sd['reworded'])} reworded sentences")
    if res["tells_added"]:
        bits.append("now mentions: " + ", ".join(sorted(res["tells_added"], key=lambda k: -res["tells_added"][k])[:3]))
    if res["tells_removed"]:
        bits.append("stopped mentioning: " + ", ".join(list(res["tells_removed"])[:2]))
    if res["asu"]:
        bits.append("likely a new accounting rule (ASU)")
    return "; ".join(bits)


def best_sentence(item):
    """The single most telling changed sentence, clipped, for the summary."""
    sd = item["result"]["sd"]
    cands = [(n, "new") for n in sd["added"]] + [(n, "reworded") for o, n in sd["reworded"]] + \
            [(o, "removed") for o in sd["removed"]]
    if not cands:
        return ""
    s, kind = max(cands, key=lambda x: (_tell_score(x[0]), langdiff._score(x[0]), len(x[0]) < 600))
    return f"{kind}: \"{langdiff._clip(s, 220)}\""


def to_markdown(item, max_items=8):
    res, sd = item["result"], item["result"]["sd"]
    L = [f"### {item['title']} ({item['area']}; score {item['score']})", "",
         f"Tag `{item['concept']}`. Similarity {res['similarity']}%"
         + (f" (usual for this note: {item['baseline']}%)" if item["baseline"] is not None else "")
         + f"; {res['words_old']:,} -> {res['words_new']:,} words.", ""]
    if item["status"] == "new":
        L += ["**This footnote did not exist in the previous filing.**", ""]
    if item["status"] == "gone":
        L += ["**This footnote was in the previous filing and is gone now.**", ""]
    if res["tells_added"]:
        L.append("- **Now mentions:** " + ", ".join(res["tells_added"]))
    if res["tells_removed"]:
        L.append("- **Stopped mentioning:** " + ", ".join(res["tells_removed"]))
    if res["asu"]:
        L.append("- _Mentions a new accounting standard (ASU): part of this rewrite is the rule change, not the company._")

    def ranked(items, key=lambda x: x):
        return sorted(items, key=lambda x: (-_tell_score(key(x)), -langdiff._score(key(x))))[:max_items]
    if sd["reworded"]:
        L += ["", "**Reworded** (~~old words~~ **new words**)", ""]
        L += [f"- {langdiff._clip(langdiff.word_diff(o, n), 700)}" for o, n in ranked(sd["reworded"], key=lambda x: x[1] + x[0])]
    if sd["added"]:
        L += ["", "**New sentences**", ""] + [f"- {langdiff._clip(x)}" for x in ranked(sd["added"])]
    if sd["removed"]:
        L += ["", "**Removed sentences**", ""] + [f"- {langdiff._clip(x)}" for x in ranked(sd["removed"])]
    more = sum(max(0, len(sd[k]) - max_items) for k in ("added", "removed", "reworded"))
    if more:
        L += ["", f"_{more} lower-priority changes not shown._"]
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------------------
# 4. One company, start to finish
# ---------------------------------------------------------------------------
def label(row):
    return f"{row['form']} for period {row['period']} (filed {row['filed']})"


def run_company(ticker, cache_dir=None, ftable=None):
    """
    Returns (info, items). info = which filings were compared; items = one dict per footnote that
    changed at all, highest score first.
    """
    ft = ftable if ftable is not None else langdiff.filings_table(ticker)
    rows = periodic_filings(ft, 3)
    if len(rows) < 2:
        return None, []
    new_row, old_row = rows[0], rows[1]
    new, old = keep_notes(load_footnotes(new_row, cache_dir)), keep_notes(load_footnotes(old_row, cache_dir))
    if not new:
        raise RuntimeError(f"no inline-XBRL footnote tags found in {new_row['url']}")
    older = keep_notes(load_footnotes(rows[2], cache_dir)) if len(rows) >= 3 else {}

    items = []
    for concept in sorted(set(new) | set(old)):
        a, b = old.get(concept), new.get(concept)
        status = "new" if a is None else "gone" if b is None else "changed"
        if status != "changed" and not old:
            continue
        res = compare_note(a["text"] if a else None, b["text"] if b else None)
        if status == "changed" and res["similarity"] >= 99.5 and not res["tells_added"]:
            continue
        baseline = None
        if status == "changed" and concept in older:
            baseline = langdiff.similarity(langdiff.sentence_diff(older[concept]["text"], a["text"]))
        area, w = area_of(concept)
        item = {"concept": concept, "title": (b or a)["title"], "area": area, "status": status,
                "baseline": baseline, "result": res}
        item["score"] = score(res, w, baseline, status)
        item["headline"] = headline(item)
        item["example"] = best_sentence(item)
        items.append(item)
    items.sort(key=lambda x: -x["score"])
    info = {"new_label": label(new_row), "old_label": label(old_row), "new_id": new_row["accession"],
            "new_filed": new_row["filed"], "form": new_row["form"], "period": new_row["period"],
            "url": new_row["url"], "notes_new": len(new), "notes_old": len(old)}
    return info, items


if __name__ == "__main__":
    t = sys.argv[1] if len(sys.argv) > 1 else "PODD"
    info, items = run_company(t)
    print(info)
    for it in items[:10]:
        print(to_markdown(it))
