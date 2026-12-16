# Line-item mismatch scanner (mismatch.py)

**What it is:** your Samsung Biologics insight turned into a weekly, market-wide scan. In that
pitch, PP&E (the plants) kept growing while contract assets (contracted work not yet billed) did
not: the company was building capacity for orders that weren't showing up. Numbers like these
are linked by how the business works, so when they drift apart, something changed, and often
management hasn't said so yet.

**When it runs:** every Monday 8:25 AM Michigan time on GitHub's free computers (no Claude
credits), right after the red-flag scan and before the Monday digest email.

**Where to read it:** `data/mismatch/LATEST.md` (also a page on Pitch HQ, in the Monday digest,
and an alert email when a NEW gap shows up on one of your names).

## How to read the report

1. **Why it matters box** (top): for each kind of gap found this week, the likely reasons
   (most common first), what it means for you (long / short / restructuring) and the one check
   that tells the reasons apart. Text lives in `why.yaml` under `mismatch`.
2. **Best leads**: companies with two or more gaps at once. "Also red flags" = it is on the
   red-flag scanner's list too (receivables/inventory/cash checks live there, not here).
3. **Your watchlist names**: every pair for PODD, COCO etc., flagged or not. Samsung Biologics
   (207940.KS) is not an SEC filer, so it can't be scanned here.
4. **Every mismatch**: one row per company and gap, with the actual numbers.

## The pairs (all editable in mismatch.yaml)

| Pair | What a gap usually means | Direction |
|---|---|---|
| PP&E vs contract assets | Capacity built ahead of contracted work (Samsung pattern) | short |
| PP&E vs revenue | Asset turnover falling: build-out ahead of sales | short |
| Contract assets vs revenue | Unbilled revenue piling up (aggressive % of completion) | short |
| Deferred revenue shrinking vs revenue | Bookings slowing before revenue does | short |
| Deferred revenue growing faster than revenue | Future revenue already locked in | long |
| Payables vs cost of sales | Stretching suppliers to prop up cash flow | short |
| Bad-debt reserve vs receivables | Reserve release flattering earnings | short |
| Warranty reserve vs sales | Under-reserving to protect margins | short |
| Interest expense vs debt | Debt got expensive: early restructuring sign | restructuring |
| Debt vs operating income | Leverage rising from both sides | restructuring |
| Capex vs depreciation (low) | Harvesting assets, flatters free cash flow | short |
| Capex vs depreciation (high) | Big build-out: long if contracted, short if not | either |
| R&D vs revenue | R&D cut to hit earnings | short |
| SG&A vs revenue | Costs outrunning sales | short |

## How it works (plain words)

The SEC publishes every company's tagged financial numbers. Its free "frames" API returns ONE
line item for ONE period for EVERY company in a single download. The script downloads each line
item for the latest quarter and the same quarter a year earlier, computes growth for both sides
of each pair, and flags a company when the gap passes the threshold in `mismatch.yaml` (and the
balance is big enough to matter). Capex pairs use full years, because 10-Qs report cash-flow
items year-to-date.

Limits: companies tag the same line with different names; the script tries the common ones but
can miss a company that uses a custom tag. A gap is a lead, not a thesis: one odd quarter can
come from an acquisition or a reclassification. Always open the filing.

## Testing

`python examples/test_mismatch.py` runs the whole thing on made-up numbers with no internet.
Run it for real from the Actions tab: "Weekly line-item mismatches", "Run workflow".
