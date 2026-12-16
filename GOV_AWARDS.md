# Government contract awards radar (plain-English guide)

**What it is:** every Monday at 7:30 AM Michigan time, a free GitHub robot reads the last week of
Pentagon contract announcements and the newest big civilian federal contracts, matches each winner to
a stock ticker, and writes `data/gov_awards/LATEST.md`. It also shows up in Pitch HQ ("Pitch ideas"
shelf) and the Monday digest email.

## Where the data comes from (all free, no keys)

| Source | What it gives | Delay |
|---|---|---|
| [war.gov/News/Contracts](https://www.war.gov/News/Contracts/) (the Department of War, formerly Defense; defense.gov redirects there) | Every DoD contract of $7.5M+, posted each business day at 5 PM ET: winner, value, what for, competed or not, money obligated now, foreign buyers | Same day |
| [USAspending.gov API](https://api.usaspending.gov/) | Every federal contract from every agency | Civilian: days. **DoD: 90 days** (by law), which is why the Pentagon page matters |
| SEC ticker list + 8-K filings | Matching names to tickers; did the company tell investors? | Same day |
| Yahoo Finance | Revenue (to size each award) and stock moves since the award | Daily |

The older `contracts_patents` tracker only looks at your watchlist names on USAspending. This one scans
the whole market, so it can surface a $300M award at a $1bn defense company nobody is talking about.
(Medicare/Medicaid payments live in the separate government healthcare spending tracker.)

## How to read the report

- **What's new this week:** totals, plus the biggest awards measured against the winner's revenue.
- **Big wins vs company size:** the money table. The columns that matter:
  - *Award* is the headline. *Real money now* is what is obligated today. For an IDIQ or "maximum"
    contract the headline is a ceiling, often shared with other companies; don't count it as revenue.
  - *% of revenue*: award / annual revenue. 3%+ is flagged "Material".
  - *Signs*: Sole source / One bidder (pricing power), Undefinitized (work starts before the price is
    agreed), Foreign sale (allies buying), Modification / Option exercised (extra work on an existing
    contract, partly in backlog already), **No 8-K filed** and **Stock flat since award** (the market
    may not have noticed: the best long setup).
- **Biggest Pentagon awards (all winners):** includes private companies (Anduril, General Atomics...)
  which matter as competitors of listed names.
- **New civilian contracts:** DHS, VA, NASA, GSA, HHS... in the last 14 days.
- **Who is winning more (or less) federal money:** 12 months of obligations vs the prior 12 months,
  both ending 90 days ago so DoD's delay is the same on both sides. "Gov-dependent" = federal dollars
  are 30%+ of revenue.
- **Defense and gov IT names:** a fixed list (edit `focus` in `gov_awards.yaml`) shown every week.

Every report starts with a "Why it matters" box (from `why.yaml`) that ranks the usual reasons for each
signal and what it means for a long, a short or a restructuring idea.

## Pitch uses

- **Long idea:** a small/mid cap with a material award, no 8-K, flat stock. Size the award against next
  year's consensus revenue; check the last call for the program name.
- **Short idea:** a gov-dependent IT or services company whose federal money is "Shrinking" while the
  Street still models growth (recompete losses show up here before earnings).
- **Moat evidence:** rising sole-source share in `dod_awards.csv` over time.
- **Restructuring:** a levered contractor losing awards, or one stuck on undefinitized/fixed-price work.

## Files

- `gov_awards_watch.py` the script; `gov_awards.yaml` settings (aliases like Electric Boat -> GD,
  focus list, thresholds); `examples/test_gov_awards.py` offline test with real Dec. 2026 paragraphs.
- `data/gov_awards/LATEST.md` this week; `dod_awards.csv` every Pentagon award parsed (history grows
  weekly); `civilian_awards.csv`; `momentum.csv` (trend per ticker per run); `run_log.csv`.

## If something breaks

Open `data/gov_awards/LATEST.md` and read **Run status** at the bottom. If the Pentagon pages fail
(the site can block cloud computers), the USAspending parts still run. If a winner is matched to the
wrong ticker, add a line under `not_public` or `aliases` in `gov_awards.yaml`.
