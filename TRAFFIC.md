# Web traffic and app ranks (traffic_watch.py)

**What it is:** a free daily tracker for the "is anyone actually using this?" question. Paid tools
(Sensor Tower, data.ai, Similarweb) sell this to hedge funds; this gets you the free version and,
because it runs every day, builds a history nobody hands you.

**Where to read it:** `data/traffic/LATEST.md` (also on Pitch HQ and in the Monday email).
**What to edit:** `traffic.yaml` (companies, apps, websites, peers, charts). Runs daily at 6:10 AM
Michigan time on GitHub's free computers; no Claude credits.

## The five readings, in plain English

| Reading | What it measures | Why it works | Main trap |
|---|---|---|---|
| **New App Store ratings per week** | Today's total rating count minus last week's | A steady ~1-3% of people who download an app rate it, so the flow of new ratings moves with downloads | A new "rate us" pop-up makes ratings jump with no extra downloads; Apple also lets developers reset the count |
| **Google Play installs per week** | Google's exact install number (the page shows "100M+", the data underneath has the real count) | It *is* downloads | Re-installs count; Android is a smaller share of US users |
| **Apple top-chart rank** | Position in the top 200, overall and by category, free and grossing (7-day average) | Grossing = in-app spending, free = downloads | A rank is relative: a rival falling out moves you up |
| **Market screen** | Every app on those charts made by a public company (developer matched to the SEC's list) | Finds spending/download momentum across the market: a pitch idea lead | Only matters if the app is a big part of that company's revenue |
| **Tranco website rank** | Rank among the top 1M sites (lower = more visitors), averaged over several traffic panels | Free, research-grade stand-in for Similarweb | Small sites (rank > ~50,000) are noisy; it's a rank, not visit counts |

**The forensic one: downloads vs revenue.** The Wayback Machine saved old copies of App Store pages,
which show the rating count on that day. The tracker rebuilds years of history (one page per quarter,
a few dozen pages a day until it's done) and compares *new ratings in the last 12 months vs the 12
before* with *revenue growth from SEC filings*. When revenue grows much faster than new users, growth
is coming from price on a stalling base (a classic short setup when the app is the business). When
new users grow much faster than revenue, monetization is falling or revenue is about to catch up.

## How to read a signal

Trust a move that (1) lasts 3+ weeks and (2) shows up in two places (ratings AND chart rank, or app
AND website), and (3) is not also happening to the peer (`peer_of` in `traffic.yaml`), which would make it
the season or the category. The "Why it matters" box at the top of the report spells this out for
each flag, and what it means for your PODD / COCO / Samsung Biologics theses.

## Adding a company

Copy a block in `traffic.yaml`:

```yaml
  - ticker: CMG
    apps:
      - {apple: "Chipotle", play: "Chipotle", developer: "Chipotle"}
    domains: [chipotle.com]
```

`apple`/`play` = the name you'd type in the store's search; `developer` = part of the developer's
name (so a look-alike app can't match). The next run finds the app ids and saves them in
`data/traffic/resolved.csv`. If it picked the wrong app, delete that row and make the name more exact.

## Files in data/traffic/

| File | What's in it |
|---|---|
| `apps_daily.csv` | One row per app per day: rating, total ratings, Play installs |
| `chart_history.csv` | Daily chart positions for public-company apps and yours |
| `web_ranks.csv` | Tranco rank per domain per day |
| `backfill_apple.csv` | Rating counts from old App Store pages (Wayback), with the snapshot link as proof |
| `ratings_vs_revenue.csv` | The downloads-vs-revenue table |
| `reviews.csv` | Last 12 months of App Store reviews (text, stars, version) |
| `resolved.csv` | Which app id each store name matched |

## Limits worth knowing

- Apple's old chart feed and the Wayback Machine are free and unofficial; if one stops answering,
  that step shows as FAILED in "Run status" and the rest still runs.
- Wayback page layouts changed over the years; pages where no rating count could be read are logged
  in `backfill_tried.csv` and skipped, so a few quarters may be missing.
- Not covered: Similarweb-style visit counts (paid), Sensor Tower download estimates (paid), Chrome
  UX Report rank buckets (needs a free Google API key; can be added if useful).
