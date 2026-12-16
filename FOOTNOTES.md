# Footnote diff: quiet changes in 10-Q / 10-K footnotes

**Report:** `data/footnotes/LATEST.md` (also on Pitch HQ under "Pitch ideas", and in the Monday digest).
**Per company:** `data/footnotes/companies/<TICKER>.md` (every changed footnote, with the sentences).
**Runs:** free on GitHub Actions, Monday and Thursday 12:45 UTC (7:45 AM Michigan). No Claude credits.
**Settings:** `footnotes.yaml`. **Code:** `footnote_watch.py` (runner) + `altdata/footnotes.py` (engine).

## What it does, in plain English

Everyone reads revenue and EPS. Almost nobody reads the footnotes, and companies copy-paste them
from one quarter to the next. So when a footnote quietly changes, a lawyer changed it for a reason.
Examples of what this catches:

- the revenue-recognition policy gains a sentence about **extended payment terms** or **rebates**
  (revenue pulled forward; receivables usually balloon next quarter)
- a **segment** gets folded into another one (often hiding a shrinking business)
- a **related-party** footnote appears (a deal with the CEO, founder or a big holder)
- a **reserve** footnote mentions a **change in estimate** (profit released quietly)
- a brand-new footnote on **factoring** or **supplier finance** (financing that flatters cash flow)
- a quiet error fix: **"out-of-period adjustment"**, **"immaterial revision"**

## How it works

1. Every 10-Q / 10-K is "inline XBRL": each footnote sits inside a machine tag such as
   `us-gaap:RevenueRecognitionPolicyTextBlock`. The tool pulls every footnote out by its tag.
2. It lines each one up with the same tag in the **previous filing of the same form** (10-Q vs. last
   10-Q = quarter over quarter; 10-K vs. last year's 10-K). A 10-K note vs. a short 10-Q note would
   look like a total rewrite, so those are never compared.
3. Numbers are blanked out first, so "$5M -> $6M" is not a change; only wording counts.
4. It also compares the previous pair, so it knows the **usual** amount each note changes.
5. **Score** (20+ = worth reading, 40+ = loud) = rewriting beyond the usual amount + new/removed
   sentences + accounting "tell" words that are new (change in estimate, variable consideration,
   factoring, principal vs. agent, related party, covenant ...), weighted by area (revenue, related
   party, segments, concentration and reserves count most). Changes caused by a new accounting rule
   (an "ASU" everyone adopted) are marked down to 40%, because every company rewrote that note.

## Which companies

Your `watchlist.yaml` companies with `filings: true`, every stock the paper fund holds right now
(turn off with `include_fund_holdings: false`), and anything in `extra_tickers` in `footnotes.yaml`.
Add the ticker you're pitching (and its peers) there.

## Alerts

`alerts.py` emails you when one of YOUR names has a footnote change scoring 35+ in a filing from the
last 21 days (ASU-driven rewrites are skipped). Turn off or change the bar in `alerts.yaml`
(`footnote_change`, `footnote_min_score`).

## Limits

- Only US SEC filers with inline XBRL (nearly all since 2021). Samsung Biologics is not covered.
- It reads wording, not tables. Number trends (receivables vs. sales and so on) are the red-flag tracker's job.
- First run reads 3 filings per company; after that each filing is read once and cached in
  `data/footnotes/cache/` (only the newest 4 per company are kept).

Test without internet: `python examples/test_footnotes.py`.
