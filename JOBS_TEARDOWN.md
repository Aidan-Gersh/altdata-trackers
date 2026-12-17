# Job posting teardown (jobs_teardown.py)

**In one line:** every Monday, read what ~120 listed companies are hiring people to DO, and flag
the hiring that tells you something before the company tells investors.

## Why this works

To hire someone, a company has to describe the job: the product, the problem, the deadline. That
makes job ads one of the few places where plans show up in writing before an earnings call. Counting
postings (the older `hiring_pricing` tracker) tells you if a company is growing or freezing. Reading
them tells you WHAT it is doing:

| If the ads say... | It usually means... | So what |
|---|---|---|
| collections specialist, delinquency, charge-offs, loss mitigation | a lender bracing for credit losses | short lead for lenders/BNPL, 1-2 quarters before charge-offs |
| CAPA, 483, warning letter, complaint handling, recall | an FDA problem being fixed | short lead for medtech (costs, delayed launches) |
| material weakness, restatement, SOX remediation | broken accounting controls | red flag; pair with data/exits/ and data/redflags/ |
| S/4HANA, ERP go-live, hypercare | an ERP cutover | ERP go-lives often break a quarter (Hershey 1999, Nike 2001) |
| transition services agreement, carve-out, stand-alone | a spin-off or sale being prepared | long lead (spin-offs unlock value) |
| restructuring, 13-week cash, lender reporting | cost program or tight liquidity | restructuring lead |
| a product name with a version number the 10-K doesn't mention | an unannounced launch | catalyst |
| CFO, chief accounting officer, "interim" | a top seat is open | exit tell, check 8-K item 5.02 |

## What the report shows (data/jobs_teardown/LATEST.md)

1. **Your names**: every theme with an example sentence, your watch words (`watch_terms` in the
   yaml; e.g. "Omnipod 6", "type 2", "coconut"), open top seats, names not in the 10-K, pulled roles.
2. **Theme spikes**: a theme far above normal. "Normal" = the typical company in the sample for the
   first 3 weeks, then the company's own history.
3. **Names in job ads that the SEC filings don't mention**: product-like names (version numbers,
   (R)/TM, CamelCase, "Project X") in 2+ postings that are not in the latest 10-K/10-Q. Names used by
   4+ companies (Python, Salesforce...) are dropped as generic. Most hits are internal tools; read
   the example sentence and keep the ones that sound like a product, market or partner.
4. **Open top seats**: CFO, controller, GC, head of quality, interim roles.
5. **Pulled postings**: companies that pulled 30%+ of postings, or every posting in one theme
   (from week 2).
6. **Posted pay moves**: median posted salary range moving 10%+ (pay transparency laws make many ads
   show ranges).
7. **What the typical company is hiring for**: the baseline for each theme.

## Files

- `companies_history.csv`: one row per company per week (postings, new, pulled, median posted pay, top seats).
- `themes_history.csv`: one row per company x theme per week. Chart a theme over time from this.
- `postings/<TICKER>.json`: current postings (title, place, link, themes, names, first seen). No full text, to keep the repo small.
- `terms/<TICKER>.json`: every product-like name ever seen and the week it first appeared.
- `boards.csv`: which job board worked for each company.

## Changing it (jobs_teardown.yaml)

- **Add a company**: `TICKER: boardword` (the word in its Greenhouse/Lever/Ashby careers URL), or
  `TICKER: {workday: https://company.wd5.myworkdayjobs.com/Site}`. Companies that don't load are
  listed at the bottom of the report.
- **Add a theme or phrase**: add to `themes:`. Keep phrases specific ("post-merger integration", not "integration").
- **Watch words for a pitch**: add a line under `watch_terms:`.

## Limits

- Only companies whose careers pages use Greenhouse, Lever, Ashby or Workday. Big companies on their
  own systems (Apple, Amazon) are not covered. Workday sometimes blocks GitHub's computers; those are
  reported, and `python jobs_teardown.py --only PODD` runs it from your Mac.
- A posting is not a hire, and companies leave "evergreen" ads up. One week is a lead; 3+ weeks is a signal.
- Phrase matching is simple pattern matching (free, no AI). Always read the example sentence.
