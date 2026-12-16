"""
language_watch.py: weekly "what did management change in their wording?" report.

For every company in watchlist.yaml that files with the SEC, compares:
    * the latest earnings press release vs. the one before it (quarter over quarter)
    * the latest 10-Q/10-K MD&A and Risk Factors vs. the same filing a year earlier
and writes plain markdown reports you can read right on GitHub.

Which companies? Any company in watchlist.yaml whose edgar section has `filings: true`.
To force one on or off, add `language: true` or `language: false` under its ticker.

OUTPUT (all inside data/)
    LANGUAGE_LATEST.md                   one-table summary across companies (start here)
    <TICKER>/language/LATEST.md           full report for that company
    <TICKER>/language/<filed date>_<doc>.md   saved copy of every comparison, kept forever
    <TICKER>/language_scores.csv          similarity + tone numbers per filing (a time series)

Runs free on GitHub Actions every Monday (.github/workflows/language.yml). No Claude credits.
On your own computer:  python language_watch.py            (everything)
                       python language_watch.py --only PODD
"""
import argparse
import datetime as dt
import os
import sys
import traceback

import pandas as pd
import yaml

from altdata import langdiff

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")
RUN_DATE = dt.date.today().isoformat()


def wanted(company):
    if "language" in company:
        return bool(company["language"])
    return bool((company.get("edgar") or {}).get("filings"))


def headline(item):
    """One short line for the summary table: the loudest thing that changed."""
    r = item["result"]
    bits = []
    go, gn = r["guidance_old"], r["guidance_new"]
    if gn != go and gn:
        bits.append("guidance now: " + ", ".join(gn))
    new_flags = [k for k, a, b in r["flags"] if a == 0][:3]
    gone_flags = [k for k, a, b in r["flags"] if b == 0][:2]
    if new_flags:
        bits.append("new: " + ", ".join(new_flags))
    if gone_flags:
        bits.append("gone: " + ", ".join(gone_flags))
    if r["phrases"]["dropped"]:
        bits.append(f'dropped "{r["phrases"]["dropped"][0][0]}"')
    return "; ".join(bits) or "-"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="one ticker")
    args = ap.parse_args()

    with open(os.path.join(ROOT, "watchlist.yaml")) as f:
        companies = yaml.safe_load(f).get("companies", [])
    if args.only:
        companies = [c for c in companies if str(c["ticker"]).upper() == args.only.upper()]

    rows, failures = [], []
    for c in companies:
        t = str(c["ticker"]).upper()
        if not args.only and not wanted(c):
            continue
        print(f"== {t}")
        try:
            items = langdiff.run_company(t)
        except Exception as e:
            traceback.print_exc()
            failures.append(f"{t}: {type(e).__name__}: {e}")
            continue
        folder = os.path.join(DATA, t, "language")
        os.makedirs(folder, exist_ok=True)
        scores_path = os.path.join(DATA, t, "language_scores.csv")
        old_scores = pd.read_csv(scores_path) if os.path.exists(scores_path) else pd.DataFrame()
        seen = set(zip(old_scores.get("doc", []), old_scores.get("new_id", [])))

        parts = [f"# {t}: what changed in management's wording", "",
                 f"_Updated {RUN_DATE}. How to read: similarity under ~90% means real rewriting; "
                 f"look first at guidance language, red-flag terms, and phrases they stopped using._", ""]
        new_scores = []
        for it in items:
            is_new = (it["doc"], it["new_id"]) not in seen
            r = it["result"]
            parts += [("**NEW FILING since last run.**\n" if is_new and seen else "") + it["markdown"], "---", ""]
            with open(os.path.join(folder, f"{it['new_filed']}_{it['doc']}.md"), "w") as f:
                f.write(f"# {t}\n\n" + it["markdown"])
            rows.append({"ticker": t, "doc": it["doc"], "new": it["new_label"], "is_new": is_new and bool(seen),
                         "similarity": r["similarity"], "baseline": r.get("baseline"),
                         "hedging": r["tone_new"]["hedging"] - r["tone_old"]["hedging"],
                         "negative": r["tone_new"]["negative"] - r["tone_old"]["negative"],
                         "confident": r["tone_new"]["confident"] - r["tone_old"]["confident"],
                         "headline": headline(it)})
            if is_new:
                new_scores.append({"run_date": RUN_DATE, "doc": it["doc"], "new_id": it["new_id"],
                                   "new_filed": it["new_filed"], "compared_to": it["old_label"],
                                   "similarity": r["similarity"], "baseline": r.get("baseline"), "words": r["tone_new"]["words"],
                                   **{f"{k}_per10k": r["tone_new"][k] for k in langdiff.WORDS},
                                   **{f"{k}_change": round(r["tone_new"][k] - r["tone_old"][k], 1) for k in langdiff.WORDS},
                                   "sent_added": len(r["sentences"]["added"]),
                                   "sent_removed": len(r["sentences"]["removed"]),
                                   "sent_reworded": len(r["sentences"]["reworded"])})
        if not items:
            parts.append("No comparable filings found (needs two earnings 8-Ks, or a 10-Q/10-K plus the one a year earlier).")
        with open(os.path.join(folder, "LATEST.md"), "w") as f:
            f.write("\n".join(parts))
        if new_scores:
            pd.concat([old_scores, pd.DataFrame(new_scores)], ignore_index=True).to_csv(scores_path, index=False)

    # Summary across companies
    L = [f"# Management language changes: {RUN_DATE}", "",
         "Each row compares a company's newest document with the older one named in its report. "
         "Similarity = share of the wording that carried over; 'last time' = the same number for the "
         "previous comparison, so a big drop vs. last time is the alert. "
         "Tone columns = change in mentions per 10,000 words (hedging up + confident down = management "
         "getting nervous). Click the ticker's report for the actual sentences.", "",
         "| ticker | document | new? | similarity | last time | hedging | negative | confident | loudest change |",
         "|---|---|---|---:|---:|---:|---:|---:|---|"]
    # most unusual first: biggest drop vs. the company's own previous comparison
    for r in sorted(rows, key=lambda r: r["similarity"] - (r["baseline"] if r["baseline"] is not None else r["similarity"])):
        L.append(f"| [{r['ticker']}]({r['ticker']}/language/LATEST.md) | {r['doc']} | {'NEW' if r['is_new'] else ''} | "
                 f"{r['similarity']}% | {'' if r['baseline'] is None else str(r['baseline']) + '%'} | {r['hedging']:+.1f} | {r['negative']:+.1f} | {r['confident']:+.1f} | {r['headline']} |")
    if failures:
        L += ["", "**Failed this run** (usually the SEC website hiccuped; it retries next week):", ""]
        L += [f"- {x}" for x in failures]
    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(DATA, "LANGUAGE_LATEST.md"), "w") as f:
        f.write("\n".join(L) + "\n")
    print("\n".join(L))
    if failures and not rows:
        sys.exit(1)


if __name__ == "__main__":
    main()
