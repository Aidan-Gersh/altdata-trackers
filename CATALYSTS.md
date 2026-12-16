# Catalyst calendar

Every Monday at 8 AM Michigan time, GitHub builds a calendar of the dates when the market will
**learn something** about each company you follow. It's free and uses no Claude credits.
Judges always ask "what's the catalyst, and when?". This answers the "when".

**Read it:** `data/catalysts/LATEST.md` (it's also in the Monday digest email).
**Put it in your calendar:** download `data/catalysts/catalysts.ics` (click it on github.com,
then the download button) and import it: Google Calendar > Settings > Import & export, or
double-click it on a Mac. Re-import after a weekly run to update it; events keep the same
ID, so they update instead of piling up.

## What it finds, and how sure it is

| Event | Source | How sure |
|---|---|---|
| Next earnings report | Yahoo Finance, checked against the date the company reported a year earlier. A report that is **later than usual** gets flagged, because that can be a warning sign. | estimated (confirm on the investor relations page) |
| Debt maturities | the SEC's "maturity wall" data (principal due each year), plus every named bond, convertible and credit facility in the latest 10-K and 10-Q | year, or exact if a date is given |
| IPO lock-up expiry | the IPO prospectus: pricing date + lock-up days (usually 180) | estimated |
| Annual meeting | the latest proxy statement | exact, or estimated from last year |
| FDA decisions (PDUFA), advisory committees, NDA/BLA submissions, trial results, investor days, deal closings, launches | **the company's own words**: every sentence in its 8-Ks, press releases, 10-Qs and 10-Ks from the last ~8 months that has a catalyst word plus a future date. The quote and a link come with it. | exact, or a "guided window" like "second half of 2027" |
| Investor conferences | lists like "management will participate in the following upcoming investor events:" in press releases | exact |
| Trial completion | ClinicalTrials.gov: active Phase 2/3 studies (or all studies, for device companies) for the sponsor in `watchlist.yaml`. Results usually come out 1 to 6 months later. | exact or month |
| S&P quarterly rebalance | computed (third Friday of Mar/Jun/Sep/Dec) | exact |
| Anything you add | `manual:` in `catalysts.yaml` | whatever you say |

## Dates that move

Each week it compares against the previous run (history in `data/catalysts/events.csv`).
It reports dates that **moved**, for example "topline data: first half of 2027, now second
half of 2027", or an earnings date pushed later. It also lists new events and ones that disappeared.
A slipped date that the stock hasn't reacted to is a ready-made pitch point.

## Changing what it covers

- Every company in `watchlist.yaml` is included automatically.
- To add tickers only for the calendar, or to type in your own events, edit `catalysts.yaml`
  (instructions are inside it).
- Run it now: Actions tab > "Weekly catalyst calendar" > Run workflow.

## What it can't see (no free source)

Index additions before they're announced, earnings call times that only appear on the IR site,
and court dates. Add those by hand under `manual:`.
