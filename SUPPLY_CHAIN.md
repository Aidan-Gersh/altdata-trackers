# Supply chain map

Every Monday at about **7:15 AM Michigan time**, GitHub reads the SEC filings of every company
in `watchlist.yaml` and writes down who it sells to, who it buys from, who it competes with and
who it partners with. Then it tells you what changed. Free: GitHub's computers, no Claude credits.

**Read:** [`data/supply_chain/LATEST.md`](data/supply_chain/LATEST.md) (the summary, also in the
Monday email) and `data/supply_chain/<TICKER>.md` (one company's full map).

## What's in a company's map

1. **Customer and supplier concentration.** Companies must disclose any customer above ~10% of
   sales, and they tag those numbers in hidden computer-readable labels (XBRL) inside the 10-K
   and 10-Q. This is the most reliable part. Example from the first run: Celsius's sales to
   Pepsi went from 38.5% to 61.3% of revenue in a year.
   Companies usually hide the name ("Customer A"). The sentence that introduces the table is
   shown, and the 10-K text or an earnings call usually says who it is.
2. **Named customers, suppliers, competitors and partners**, pulled from the 10-K wording, each
   with the sentence it came from. Names that match a listed company get a ticker, so you can
   spot second-order plays. This part is a smart guess from wording: **always read the evidence
   sentence before you put a name on a slide.** "unlisted?" means private or not on a US exchange.
3. **Named by other companies.** Which other filers mentioned the company in the last ~13
   months (SEC full-text search). These are often its customers, suppliers or rivals talking
   about it from their side. "In an exhibit" = the mention is inside a contract or press release.
4. **What changed:** concentration moves of 2+ points vs a year earlier, names that appeared or
   disappeared between this year's 10-K and last year's, and companies newly naming it.

## Everyday use

- **Add a company every week:** add it to `watchlist.yaml`, or to `extra_tickers` in
  `supplychain.yaml`.
- **Map any company once (e.g. a new pitch idea):** Actions tab > **Supply chain map** >
  **Run workflow** > type tickers like `CELH,MNST` > green **Run workflow**. In a few minutes the
  maps appear in `data/supply_chain/one_off/` (not in the email).
- **Brands or old names to search for:** `names` in `supplychain.yaml`.

## For Claude (using this in a pitch)

Before researching a pitch, read `data/supply_chain/<TICKER>.md` (or one_off/). Raw tables:
`relationships.csv` (ticker_of = company mapped, ticker = counterparty), `concentration.csv`
(source xbrl/text, who, benchmark, kind, period_end, months, pct, note), `named_by.csv` (weekly
snapshots). Code: `altdata/supplychain.py` (XBRL parsing, name extraction, ticker matching) and
`supply_chain_watch.py`. Offline test: `python examples/test_supply_chain.py`. Pushing changes
to these files on a `claude/` branch runs the workflow and commits results to that branch.
