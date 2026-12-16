# Restructuring war room

**What it is:** a free robot (GitHub Actions, no Claude credits) that keeps a case file on every big
live restructuring, so you always have 2-3 cases you can talk about cold in an interview, plus a
bench of others you know the basics of.

**Where to look:** [data/warroom/LATEST.md](data/warroom/LATEST.md) (also the "Restructuring war
room" section of your Monday digest email). Click a case name to open its case file.

**When it runs:** every weekday at 13:40 UTC (8:40 AM Michigan time), right after the bankruptcy,
bond and ratings trackers. You can also run it from the Actions tab ("Restructuring war room" ->
"Run workflow").

## What's in a case file

| Section | What it tells you | Where it comes from |
|---|---|---|
| Interview brief | The 30-second version, the numbers to know cold, who's at the table, likely interviewer questions, and blanks for **your** view | Built from everything below |
| Capital structure | Every debt tranche (amount, coupon, maturity), ranked by seniority, with leverage "through" each tranche and the bond price next to it | The company's latest 10-Q/10-K (inline XBRL tags in the debt footnote) |
| Market read | Which tranche the market prices as the fulcrum (the most senior one trading below 80) | Bond prices vs. the cap table |
| Financial snapshot | LTM revenue, EBITDA, interest, cash flow, cash, debt, leverage, coverage, liquidity runway | SEC XBRL (companyfacts) |
| Stock | Last price, 52-week range, market cap | Yahoo Finance |
| Bonds | Every traded bond with price, yield, weekly change, ratings | FINRA TRACE (data/bonds, Mondays) |
| Ratings | Moody's / S&P levels and rating-action headlines | data/bonds + data/ratings |
| Timeline | The road to here: going-concern warnings, late filings, delisting notices, executive and auditor changes, forbearance, defaults, the petition, DIP, docket milestones, headlines | SEC filing history (2 years of 8-K items), data/distress, data/bankruptcy, data/deals |
| Advisors | Company-side and creditor-side bankers, lawyers, claims agents | Press releases (data/deals/advisors.csv) |
| Court docket: who is fighting whom | The parties and which side each is on, every objection and lawsuit (who filed it, against what, and why that kind of fight matters), DIP terms, RSA support levels, plan votes by class, cleansing materials, verbatim quotes, interview questions | `docket.py` (see [DOCKET.md](DOCKET.md)): CourtListener's free court records, SEC 8-Ks, your newsletters, headlines |
| Newsletter coverage | Every Pari Passu / PETITION / course piece that mentions the case, linked | newsletters/library |
| What to watch next | Typical next milestones with rough dates (second-day hearing, bar date, confirmation...) | Standard Chapter 11 timing |

## How a case gets picked

1. **Found** by another tracker: a Chapter 11 / DIP / RSA / debt-exchange 8-K (deal tracker), a
   bankruptcy headline with a big $ amount or lots of coverage (catches private companies like
   Brightspeed), a big junk-rated bond complex trading distressed, or your `watch:` list.
2. **Scored**: stage (in Chapter 11 and RSAs score highest) + size + how fresh the news is +
   coverage (newsletters, bond prices, advisors). A featured case gets a bonus while it keeps
   moving, so the featured list doesn't churn every day.
3. **Featured**: the top 3 that are $250m+ and had news in the last 60 days.

## Things you can change (warroom.yaml)

- `pin: [LiveWire]` always features a case (even a small one).
- `hide: [Some Company]` drops a case.
- `watch:` adds a stressed company before anything is filed.
- `aliases:` teaches it other names a company goes by (FINRA abbreviates bond issuers, e.g. "CSC HLDGS" for Optimum).
- `featured_count`, `min_featured_size_usd`, `active_days` change how picky the featured list is.

## Limits (be honest in interviews)

- **Private companies** (Brightspeed, most PE portcos) have no SEC filings, so no automatic cap table.
  Their first-day declaration on the claims agent's case website has it: open it and read pages 1-30.
- **Seniority is read from the tranche's name** ("Senior Secured Notes" = 1st lien). Check the
  credit agreement for anything odd (1.5 lien, structurally senior subsidiary debt, uptiers).
- **Term loans don't trade on FINRA**, so the market read uses bonds only. Loan prices are on
  Bloomberg / LevFin Insights, which you don't need for interviews.
- **After an LME or a filing, the last 10-Q can be stale**: the 8-K and the first-day declaration win.
- Case files are rule-based, not written by AI. Your view section is blank on purpose: write yours
  first, then compare it with Pari Passu and the Street.

## Files

`warroom.py` (the code), `warroom.yaml` (the knobs), `.github/workflows/warroom.yml` (the schedule),
`examples/test_warroom.py` (offline tests). Output in `data/warroom/`: `LATEST.md`, `cases/`,
`captables/` (CSV for Excel), `cases.csv` (index), `featured.csv` (history), `cache/` (saved SEC data).
The bond tracker also prices every war-room case's bonds each Monday, even ones trading near par.
