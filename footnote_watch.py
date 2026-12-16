"""
footnote_watch.py: weekly "what changed quietly in the footnotes?" report.

For every company on your list (watchlist.yaml with filings: true, the paper fund's holdings,
footnotes.yaml extra_tickers), compares each footnote and accounting policy in the newest
10-Q / 10-K with the same footnote in the previous filing of the same form, scores how unusual
the change is, and writes plain markdown you can read on GitHub or Pitch HQ.
The engine (how footnotes are found and scored) is altdata/footnotes.py.

OUTPUT (all inside data/footnotes/)
    LATEST.md                 the ranked list of quiet footnote changes (start here)
    companies/<TICKER>.md     every changed footnote for that company, with the sentences
    changes.csv               one row per changed footnote per filing, kept forever (alerts use it)
    cache/<TICKER>/           each filing's footnotes, saved once so they're never downloaded twice

Runs free on GitHub Actions every Monday and Thursday (.github/workflows/footnotes.yml). No Claude credits.
On your own computer:  python footnote_watch.py               (everything)
                       python footnote_watch.py --only PODD
"""
import argparse
import csv
import datetime as dt
import os
import sys
import traceback

import yaml

from altdata import footnotes as fn

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "footnotes")
RUN_DATE = dt.date.today().isoformat()
FIELDS = ["run_date", "ticker", "form", "period", "filed", "accession", "concept", "title", "area", "status",
          "similarity", "baseline", "score", "added", "removed", "reworded", "tells_added", "tells_removed",
          "asu", "headline"]


def load(name):
    p = os.path.join(ROOT, name)
    if not os.path.exists(p):
        return {}
    with open(p) as f:
        return yaml.safe_load(f) or {}


def universe(cfg):
    """ticker -> why it's checked."""
    out = {}
    for c in load("watchlist.yaml").get("companies") or []:
        t = str(c.get("ticker", "")).upper()
        if t and "." not in t and ((c.get("edgar") or {}).get("filings") or c.get("footnotes")):
            out.setdefault(t, "watchlist")
    for t in cfg.get("extra_tickers") or []:
        out.setdefault(str(t).upper(), "footnotes.yaml")
    if cfg.get("include_fund_holdings", True):
        path = os.path.join(ROOT, "data", "fund", "live_rebalances.csv")
        if os.path.exists(path):
            with open(path, newline="") as f:
                rows = list(csv.DictReader(f))
            if rows:
                last = max(r["date"] for r in rows)
                for r in rows:
                    t = str(r.get("ticker", "")).upper()
                    if r["date"] == last and t and "." not in t:
                        out.setdefault(t, f"paper fund {r.get('side', '')}".strip())
    return out


def read_changes():
    path = os.path.join(OUT, "changes.csv")
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def prune_cache(folder, keep=4):
    """Keep only the newest few filings per company (older ones are never compared again)."""
    if not os.path.isdir(folder):
        return
    files = sorted((os.path.join(folder, x) for x in os.listdir(folder)), key=os.path.getmtime, reverse=True)
    for p in files[keep:]:
        os.remove(p)


def cell(s):
    return str(s).replace("|", "/").replace("\n", " ")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="one ticker")
    args = ap.parse_args()
    cfg = load("footnotes.yaml")
    min_score, max_rows = float(cfg.get("min_score", 12)), int(cfg.get("max_rows", 40))

    names = universe(cfg)
    if args.only:
        names = {args.only.upper(): "--only"}
    os.makedirs(os.path.join(OUT, "companies"), exist_ok=True)
    old_rows = read_changes()
    seen = {(r["ticker"], r["accession"]) for r in old_rows}

    rows, checked, failures, new_rows = [], [], [], []
    for t, why in sorted(names.items(), key=lambda x: (x[1] != "watchlist", x[0])):
        print(f"== {t} ({why})", flush=True)
        try:
            info, items = fn.run_company(t, cache_dir=os.path.join(OUT, "cache", t))
            prune_cache(os.path.join(OUT, "cache", t))
        except Exception as e:
            traceback.print_exc()
            failures.append(f"{t}: {type(e).__name__}: {str(e)[:160]}")
            continue
        if info is None:
            checked.append({"ticker": t, "why": why, "filing": "no two 10-Qs/10-Ks yet", "compared": "",
                            "changed": 0, "big": 0, "new": False})
            continue
        is_new = (t, info["new_id"]) not in seen
        big = [it for it in items if it["score"] >= min_score]
        checked.append({"ticker": t, "why": why, "filing": info["new_label"], "compared": info["old_label"],
                        "changed": len(items), "big": len(big), "new": is_new,
                        "notes": info["notes_new"]})
        for it in items:
            rows.append({"ticker": t, "info": info, "item": it, "is_new": is_new, "why": why})
            if is_new:
                r, sd = it["result"], it["result"]["sd"]
                new_rows.append({
                    "run_date": RUN_DATE, "ticker": t, "form": info["form"], "period": info["period"],
                    "filed": info["new_filed"], "accession": info["new_id"], "concept": it["concept"],
                    "title": it["title"], "area": it["area"], "status": it["status"],
                    "similarity": r["similarity"], "baseline": "" if it["baseline"] is None else it["baseline"],
                    "score": it["score"], "added": len(sd["added"]), "removed": len(sd["removed"]),
                    "reworded": len(sd["reworded"]), "tells_added": "; ".join(r["tells_added"]),
                    "tells_removed": "; ".join(r["tells_removed"]), "asu": r["asu"], "headline": it["headline"]})

        # per-company file: every changed footnote, loudest first
        P = [f"# {t}: footnote changes, {RUN_DATE}", "",
             f"Comparing **{info['new_label']}** with **{info['old_label']}** (same form, so like for like). "
             f"[Open the filing]({info['url']}). {info['notes_new']} tagged footnotes/policies read; "
             f"{len(items)} changed at all; {len(big)} scored {min_score:g}+.", "",
             "_How to read: numbers are ignored, only wording counts. 'Usual' = how much the same footnote "
             "changed between the two filings before, so a note that is rewritten every quarter doesn't look "
             "alarming. Read the 'Now mentions' line and the new sentences first._", ""]
        if not items:
            P.append("No footnote wording changed. (Quiet is normal: most footnotes are copy-paste.)")
        for it in items:
            P += [fn.to_markdown(it), "---", ""]
        with open(os.path.join(OUT, "companies", f"{t}.md"), "w", encoding="utf-8") as f:
            f.write("\n".join(P))

    # ---- the summary
    rows.sort(key=lambda r: -r["item"]["score"])
    top = [r for r in rows if r["item"]["score"] >= min_score]
    mine = [r for r in top if r["why"] in ("watchlist", "footnotes.yaml")]
    per, others = {}, []
    for r in top:              # other names: at most 3 rows each so one busy filing can't fill the table
        if r in mine:
            continue
        per[r["ticker"]] = per.get(r["ticker"], 0) + 1
        if per[r["ticker"]] <= 3:
            others.append(r)
    others = others[:max_rows]
    L = [f"# Footnote changes: {RUN_DATE}", "",
         "Quiet edits inside the 10-Q / 10-K footnotes (revenue recognition, segments, reserves, related "
         "parties, debt, accounting policies) versus the company's previous filing of the same form. "
         "Numbers are ignored; only the wording counts. Score: 20+ is worth reading, 40+ is loud. "
         "'Usual' is how much that footnote changed the time before. Click a ticker for the sentences.", ""]

    def table(rs):
        T = ["| Ticker | Filing | Footnote | Area | Similarity | Usual | Score | What changed | Example |",
             "|---|---|---|---|---:|---:|---:|---|---|"]
        for r in rs:
            it, info = r["item"], r["info"]
            filing = f"{info['form']} {info['period']}" + (" NEW" if r["is_new"] and seen else "")
            usual = "" if it["baseline"] is None else f"{it['baseline']}%"
            T.append(f"| [{r['ticker']}](companies/{r['ticker']}.md) | {filing} | {cell(it['title'])} | {it['area']} | "
                     f"{it['result']['similarity']}% | {usual} | {it['score']} | {cell(it['headline'])} | "
                     f"{cell(it['example'])} |")
        return T

    L += ["## Your names (watchlist + footnotes.yaml extras)", ""]
    L += table(mine) if mine else [f"Nothing on your names scored {min_score:g}+ this run (copy-paste footnotes are normal)."]
    L += ["", "## Paper fund holdings and other names (top 3 per company)", ""]
    L += table(others) if others else [f"Nothing scored {min_score:g}+."]
    top = mine + others

    # areas summary: which kinds of footnotes changed most
    by_area = {}
    for r in top:
        by_area.setdefault(r["item"]["area"], []).append(r["ticker"])
    if by_area:
        L += ["", "## By area", ""]
        for a, ts in sorted(by_area.items(), key=lambda x: -len(x[1])):
            L.append(f"- **{a}:** {len(ts)} change(s): {', '.join(sorted(set(ts)))}")

    L += ["", "## Companies checked", "",
          "| Ticker | Why on the list | Newest filing | Compared with | Footnotes changed | Scored high |",
          "|---|---|---|---|---:|---:|"]
    for c in checked:
        L.append(f"| [{c['ticker']}](companies/{c['ticker']}.md) | {c['why']} | {cell(c['filing'])} | "
                 f"{cell(c['compared'])} | {c['changed']} | {c['big']} |")
    if failures:
        L += ["", "**Failed this run** (usually the SEC website hiccuped, or the company isn't a US filer):", ""]
        L += [f"- {x}" for x in failures]
    with open(os.path.join(OUT, "LATEST.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")

    if new_rows:
        path = os.path.join(OUT, "changes.csv")
        exists = os.path.exists(path)
        with open(path, "a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            if not exists:
                w.writeheader()
            w.writerows(new_rows)
    print("\n".join(L[:60]))
    if failures and not checked:
        sys.exit(1)


if __name__ == "__main__":
    main()
