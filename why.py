"""
why.py: adds a "Why it matters" box to the top of every tracker report.

WHAT IT DOES (plain English)
    Every tracker writes a report called LATEST.md (for example data/redflags/LATEST.md).
    Those reports say WHAT happened ("receivables growing faster than sales at SYNA").
    This script reads each report, spots the signals in it, and adds a short box near the
    top that says, for each signal:
        * Likely why:          the usual reasons this happens (ranked, most common first)
        * What it means for you: what it implies for a long, a short or a restructuring case
        * Check next:          the one check that tells the reasons apart
    plus, for the whole tracker:
        * How this data works: why this kind of data predicts anything at all
        * Your backtest:       whether the signal actually worked in this repo's own
                               2023-2026 test (data/fund/backtest/event_study.csv)
    and, when the signal is about one of YOUR names (PODD, Samsung Biologics, COCO), what it
    means for your thesis on that name.

    The explanations live in why.yaml (plain English, edit freely). No AI, no credits:
    it is simple pattern matching, so it explains the USUAL reasons; the "Check next" line
    is how you find out which reason is the real one this time.

HOW IT RUNS
    The Pitch HQ workflow (.github/workflows/hq.yml) runs `python why.py` after every tracker
    finishes, then saves the reports. The Monday digest runs it too. Running it twice is safe:
    it replaces its own box (between the <!-- why:start --> and <!-- why:end --> markers).

    python why.py              annotate every report in data/
    python why.py --print redflags   show what the box for one tracker would say
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
START, END = "<!-- why:start -->", "<!-- why:end -->"
BLOCK_RE = re.compile(r"\n*<!-- why:start -->.*?<!-- why:end -->\n*", re.S)
NUM_RE = re.compile(r"[-+−]?\$?\d[\d,]*\.?\d*")
TICKERISH = re.compile(r"^[0-9A-Z][A-Z0-9.\-]{0,9}$")


# ------------------------------------------------------------------ loading

def load_rules(path: Path | None = None) -> dict:
    import yaml  # pip install pyyaml (the workflows install it)
    return yaml.safe_load((path or ROOT / "why.yaml").read_text(encoding="utf-8")) or {}


def report_files() -> list[tuple[str, Path]]:
    """(tracker key, report path) for every report this script knows how to explain."""
    out = [("watchlist", DATA / "LATEST.md"), ("language", DATA / "LANGUAGE_LATEST.md")]
    for p in sorted(DATA.glob("*/LATEST.md")):
        if p.parent.name not in {"recruiting", "reports", "cache"}:
            out.append((p.parent.name, p))
    return [(k, p) for k, p in out if p.exists()]


# ------------------------------------------------------------------ your own backtest

def backtest_stats(path: Path | None = None) -> dict:
    """signal -> {n, edge, hit, t} at 3 months (63 trading days), from the paper fund's test."""
    path = path or DATA / "fund" / "backtest" / "event_study.csv"
    out = {}
    if not path.exists():
        return out
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            try:
                out[r["signal"]] = {"n": int(float(r["n_63"])), "edge": float(r["edge_63"]),
                                    "hit": float(r["hit_63"]), "t": float(r["t_63"])}
            except (KeyError, ValueError):
                continue
    return out


def backtest_line(signal: str, side: str = "", stats: dict | None = None) -> str:
    """One sentence on whether this signal worked in the repo's own 2023-2026 backtest.
    edge is already signed by the fund's side: positive = the signal made money."""
    s = (stats if stats is not None else backtest_stats()).get(signal)
    if not s or s["n"] < 30:
        return ""
    e, t = s["edge"] * 100, s["t"]
    verdict = ("worked" if e > 0 and t >= 2 else "backfired" if e < 0 and t <= -2 else "showed no reliable edge")
    way = {"long": "beat", "short": "lagged"}.get(side, "")
    move = (f"the stocks {way} small caps by {abs(e):.1f}% on average over the next 3 months"
            if way and e >= 0 else f"trading it made {e:+.1f}% vs small caps over 3 months")
    return (f"{verdict}: across {s['n']:,} past cases {move} "
            f"(right {s['hit']*100:.0f}% of the time, t-stat {t:.1f}; 2 or more = real).")


# ------------------------------------------------------------------ reading a report

def parse(md: str) -> dict:
    """Split a markdown report into tables (with their section) and plain lines (with section)."""
    lines = md.splitlines()
    tables, plain = [], []
    section = ""
    i = 0
    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if s.startswith("#"):
            section = s.lstrip("#").strip()
            i += 1
            continue
        if s.startswith("|"):
            block = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                block.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            if len(block) >= 2 and all(re.fullmatch(r":?-*:?", c) for c in block[1]):
                head, rows = block[0], block[2:]
            else:
                head, rows = block[0], block[1:]
            tables.append({"section": section, "head": [plain_text(h).lower() for h in head],
                           "rows": rows})
            continue
        bold = re.fullmatch(r"\*\*([0-9A-Z][A-Z0-9.\-]{0,9})\*\*:?", s)
        if bold:                      # a "**COCO**" line works as a mini heading
            section = bold.group(1)
        elif s and not s.startswith(">") and not s.startswith("<!--"):
            plain.append((section, re.sub(r"^([-*]|\d+\.)\s+", "", s)))
        i += 1
    return {"tables": tables, "plain": plain}


def plain_text(cell: str) -> str:
    cell = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", cell)
    return cell.replace("**", "").replace("★", "").replace("`", "").strip()


def number(text: str):
    m = NUM_RE.search(plain_text(text).replace("−", "-"))
    if not m:
        return None
    try:
        return float(m.group(0).replace("$", "").replace(",", ""))
    except ValueError:
        return None


def col_index(head: list[str], name: str) -> int | None:
    name = name.lower()
    for k, h in enumerate(head):
        if h == name:
            return k
    for k, h in enumerate(head):
        if name in h:
            return k
    return None


def row_name(head: list[str], row: list[str], who: str | None) -> str:
    """The best short label for a table row: its ticker if it has one, else the company/first cell."""
    for name in ([who] if who else []) + ["ticker", "company", "issuer", "case", "deal", "competition"]:
        k = col_index(head, name)
        if k is not None and k < len(row):
            v = plain_text(row[k])
            v = re.sub(r"\s*\((nasdaq|nyse|on distress watch[^)]*|otc[^)]*)\)", "", v, flags=re.I)
            v = v.replace(" NEW", "").strip()
            v = re.sub(r"\s*\(\d{2}-\d+\)?.*$", "", v).strip() or v
            if name == "ticker" and " " in v:   # "MITK MITEK SYSTEMS INC" -> MITK
                v = v.split()[0]
            if v:
                return v[:40]
    return plain_text(row[0])[:40] if row else ""


# ------------------------------------------------------------------ matching one signal

def text_hit(text: str, m: dict) -> bool:
    t = plain_text(text)
    if "contains" in m:
        wanted = m["contains"] if isinstance(m["contains"], list) else [m["contains"]]
        if not any(w.lower() in t.lower() for w in wanted):
            return False
    if "regex" in m and not re.search(m["regex"], t, re.I):
        return False
    n = number(t) if ("above" in m or "below" in m) else None
    if "above" in m and (n is None or n < float(m["above"])):
        return False
    if "below" in m and (n is None or n > float(m["below"])):
        return False
    return True


def find_hits(parsed: dict, sig: dict) -> list[dict]:
    """Every place a signal shows up: [{'who': 'SYNA', 'vals': {...}}]."""
    m = sig.get("match") or {}
    sec = (m.get("section") or "").lower()
    hits = []
    if "column" in m:
        for tb in parsed["tables"]:
            if sec and sec not in tb["section"].lower():
                continue
            k = col_index(tb["head"], m["column"])
            if k is None:
                continue
            for row in tb["rows"]:
                if k >= len(row) or not text_hit(row[k], m):
                    continue
                also = m.get("also")
                if also:
                    j = col_index(tb["head"], also.get("column", ""))
                    if j is None or j >= len(row) or not text_hit(row[j], also):
                        continue
                if "grew_vs" in m:      # this column minus another column, e.g. share now vs then
                    j = col_index(tb["head"], m["grew_vs"])
                    a, b = number(row[k]), number(row[j]) if j is not None and j < len(row) else None
                    if a is None or b is None or a - b < float(m.get("by", 0)):
                        continue
                who = row_name(tb["head"], row, m.get("who"))
                g = re.search(m["regex"], plain_text(row[k]), re.I) if "regex" in m else None
                if g and g.groupdict().get("who"):
                    who = g.group("who")
                elif m.get("first_word") and who.split():
                    who = who.split()[0]
                hits.append({"who": who, "vals": {}, "section": tb["section"]})
    if "line" in m:
        rx = re.compile(m["line"], re.I if m.get("ignore_case") else 0)
        for section, line in parsed["plain"]:
            if sec and sec not in section.lower():
                continue
            mm = rx.search(plain_text(line))
            if not mm:
                continue
            vals = {k: v for k, v in mm.groupdict().items() if v is not None}
            n = vals.get("n")
            if n is not None:
                try:
                    nv = float(str(n).replace(",", "").replace("+", ""))
                except ValueError:
                    nv = None
                if "above" in m and (nv is None or nv < float(m["above"])):
                    continue
                if "below" in m and (nv is None or nv > float(m["below"])):
                    continue
            who = vals.get("who") or (section if TICKERISH.match(section or "") else "")
            hits.append({"who": who.strip(), "vals": vals, "section": section})
    if m.get("always"):
        hits.append({"who": "", "vals": {}})
    return hits


def fill(text: str, vals: dict) -> str:
    try:
        return str(text).format(**vals) if vals else str(text)
    except (KeyError, IndexError, ValueError):
        return str(text)


def names_text(names: list[str], limit: int = 5) -> str:
    seen = []
    for n in names:
        if n and n not in seen:
            seen.append(n)
    if not seen:
        return ""
    more = f" +{len(seen) - limit} more" if len(seen) > limit else ""
    return " (" + ", ".join(seen[:limit]) + more + ")"


# ------------------------------------------------------------------ building the box

def explain(key: str, md: str, rules: dict, stats: dict | None = None) -> str:
    """The 'Why it matters' box for one report ('' if why.yaml has nothing for it)."""
    tr = (rules.get("trackers") or {}).get(key)
    if not tr:
        return ""
    stats = backtest_stats() if stats is None else stats
    theses = rules.get("theses") or {}
    parsed = parse(BLOCK_RE.sub("\n", md))
    items = []
    for sig in tr.get("signals") or []:
        hits = find_hits(parsed, sig)
        if not hits:
            continue
        vals = hits[0]["vals"]
        names = [h["who"] for h in hits]
        title = fill(sig.get("title", sig.get("id", "")), vals)
        parts = [f"**{title}**{names_text(names)}."]
        if sig.get("what"):
            parts.append(fill(sig["what"], vals))
        if sig.get("why"):
            parts.append(f"_Likely why:_ {fill(sig['why'], vals)}")
        if sig.get("means"):
            parts.append(f"_What it means for you:_ {fill(sig['means'], vals)}")
        if sig.get("check"):
            parts.append(f"_Check next:_ {fill(sig['check'], vals)}")
        if sig.get("backtest"):
            bl = backtest_line(sig["backtest"], sig.get("side", ""), stats)
            if bl:
                parts.append(f"_Your backtest:_ this signal {bl}")
        for t, note in (sig.get("yours") or {}).items():
            T = str(t).upper()
            if T in {str(sig.get("ticker", "")).upper(), str(tr.get("ticker", "")).upper()} or any(
                    T == (h["who"] or "").upper() or re.search(rf"(^|[\s(]){re.escape(T)}($|[\s)])",
                                                               (h.get("section") or "").upper())
                    for h in hits):
                th = theses.get(t) or {}
                label = f"your {th.get('side', '')} on {t}".replace("  ", " ")
                parts.append(f"_For {label}:_ {fill(note, vals)}")
        items.append((int(sig.get("priority", 5)), " ".join(p.strip() for p in parts if p)))
    items.sort(key=lambda x: x[0])
    limit = int(tr.get("max_items", rules.get("max_items", 6)))

    out = [START, "> **Why it matters** (what the flags below usually mean, the likely reasons, and what "
                  "each one means for you. Rule-based and free; edit `why.yaml` to change it.)", ">"]
    if tr.get("about"):
        out += [f"> **How this data works:** {' '.join(str(tr['about']).split())}", ">"]
    if tr.get("backtest"):
        bl = backtest_line(tr["backtest"], tr.get("side", ""), stats)
        if bl:
            out += [f"> **Your backtest:** this tracker's main signal {bl} "
                    f"{' '.join(str(tr.get('backtest_note', '')).split())}".rstrip(), ">"]
    if items:
        for _, text in items[:limit]:
            out.append(f"> - {' '.join(text.split())}")
        if len(items) > limit:
            out.append(f"> - _...and {len(items) - limit} more signal types; see why.yaml._")
    else:
        out.append(f"> - {' '.join(str(tr.get('quiet', 'Nothing in this report matched a known signal this week.')).split())}")
    out.append(END)
    return "\n".join(out)


def insert(md: str, box: str) -> str:
    """Put the box after the report's title and intro, before its first section or table."""
    md = BLOCK_RE.sub("\n\n", md).strip("\n")
    if not box:
        return md + "\n"
    lines = md.splitlines()
    at = len(lines)
    for i, line in enumerate(lines):
        s = line.strip()
        if i > 0 and (s.startswith("## ") or s.startswith("### ") or s.startswith("|")):
            at = i
            break
    before = "\n".join(lines[:at]).rstrip("\n")
    after = "\n".join(lines[at:]).lstrip("\n")
    return f"{before}\n\n{box}\n\n{after}".rstrip("\n") + "\n"


def annotate_all(rules: dict | None = None, quiet: bool = False) -> int:
    rules = rules or load_rules()
    stats = backtest_stats()
    changed = 0
    for key, path in report_files():
        md = path.read_text(encoding="utf-8")
        new = insert(md, explain(key, md, rules, stats))
        if new != md:
            path.write_text(new, encoding="utf-8")
            changed += 1
            if not quiet:
                print(f"why: updated {path.relative_to(ROOT)}")
    if not quiet:
        print(f"why: {changed} report(s) changed")
    return changed


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--print", dest="show", metavar="TRACKER", help="print one tracker's box instead of writing")
    a = ap.parse_args()
    rules = load_rules()
    if a.show:
        files = dict(report_files())
        if a.show not in files:
            sys.exit(f"No report for '{a.show}'. Known: {', '.join(files)}")
        print(explain(a.show, files[a.show].read_text(encoding="utf-8"), rules) or "(no rules for it)")
        return
    annotate_all(rules)


if __name__ == "__main__":
    main()
