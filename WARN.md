# WARN layoff notice tracker (plain-English guide)

**What it answers:** Which listed companies just told a state they will lay off 50+ people or close
a site, how big that is for the company, and whether they have told investors yet.

**Why it works:** The federal WARN Act makes employers with 100+ workers give 60 days' written
notice before a plant closing or mass layoff (some states, like New York and New Jersey, require 90
days and cover smaller companies). States post the notices on their websites: company, site,
headcount, date. So the notice is public up to two months before the layoff and often before the
next earnings call. Almost nobody on the buy side reads 40 state websites a week, and the notices
use legal entity names ("Amazon.com Services LLC"), which is why it takes matching work to tie them
to tickers. That matching is the edge.

**Where to read it:** `data/warn/LATEST.md` (also on Pitch HQ under "Pitch ideas" and in the Monday
email). Sections:
1. **Your names and their peers**: watchlist tickers plus the `focus:` list in `warn.yaml`.
2. **Listed companies with new notices this week**, with signs: site closure, first WARN in 12
   months, surge vs last year's pace, size as % of all staff, and whether there is a restructuring
   8-K (item 2.05 or 2.06) in the last 6 months.
3. **Big layoffs not yet in SEC filings**: 1%+ of all staff and no restructuring 8-K. The most
   "unpriced" kind.
4. **Site closures** and **biggest layoffs** at listed companies, last 90 days.
5. **Labor market read**: all employers' WARN headcount vs a year ago (leads jobless claims).

History: `data/warn/notices.csv` (every notice, 2 years, with the date the tracker first saw it),
`data/warn/public_matches.csv` (notices matched to tickers), `data/warn/companies_90d.csv`.

**How it works:** Every Monday at 6:05 AM Michigan time a free GitHub Actions job runs
`warn_watch.py`. It uses the free `warn-scraper` package (Big Local News at Stanford, which
maintains a downloader for each state's site), tidies every state into the same columns, and
matches employer names to the SEC's list of listed companies. It then looks up total employees
(Yahoo Finance) and recent 8-Ks (SEC) for the names worth checking. No keys, no Claude credits.

**Fixing a wrong or missed match:** open `warn.yaml`.
- `aliases:` maps a name pattern to a ticker (e.g. Whole Foods -> AMZN). Add a line for any
  subsidiary or brand the tracker misses.
- `not_public:` stops a wrong match (e.g. "Target Logistics" is not Target).
- Matches marked "filed as ..." in the tables were made by "name starts with the listed company's
  name": usually right, worth a glance.

**Limits to remember:**
- Some state sites break or block now and then; the Run status lists which states failed this week.
- Not every layoff needs a notice (under 50 at a site, or spread over time), so no notice is not proof
  of no layoffs. Remote and office staff are often assigned to one HQ address.
- Notice dates are when the state got the notice; some states post a few days or weeks later. The
  tracker uses "first seen" to decide what is new.
- "Not in SEC filings yet" only checks 8-K items 2.05/2.06. A company may have mentioned cuts on a
  call or in a 10-Q, so read the last transcript before calling it unpriced.
