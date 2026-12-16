# Distress contagion map (plain-English guide)

**Question it answers:** when a company is in trouble, which OTHER public companies get hurt
(or helped)? A supplier whose biggest customer just filed Chapter 11, a REIT whose anchor tenant
is closing stores, a BDC holding the loan, a rival that can grab share.

**Report:** `data/contagion/LATEST.md` (Mondays ~8 AM Michigan time, in the Monday digest and on Pitch HQ).

## How it works (no AI, no credits)
1. **Who is distressed?** It reads your other trackers' files: war room cases (`data/warroom/cases.csv`),
   LME events (`data/lme/events.csv`), the SEC distress watch (`data/distress/ranking_latest.csv`, only
   credit signals like forbearance or going-concern, $50m+ float), bonds trading under 50 cents with CCC/C
   ratings (`data/bonds/issuers_latest.csv`) and recent rating downgrades of SEC-listed companies.
2. **Who names it?** For each name, SEC full-text search finds every other company that mentioned it in a
   10-K / 10-Q in the last ~13 months, and opens the newest filing from up to 12 of them.
3. **How are they linked?** It reads the sentence around each mention and sorts it into a channel:

| Channel | Meaning | What happens in Chapter 11 |
|---|---|---|
| Customer | the distressed company buys from the filer | unpaid bills become unsecured claims; last-20-days goods get priority (s.503(b)(9)); "critical vendors" may be paid in full |
| Tenant | it rents from the filer (landlord / REIT) | it can reject leases (s.365); landlord claim capped at the greater of 1 year or 15% of remaining term, max 3 years (s.502(b)(6)) |
| Lender | the filer lent it money (BDCs list every loan) | loan marked down, often non-accrual; lender may fund the DIP or take the equity |
| Supplier | it supplies the filer | supply disruption, prepayment demands |
| Competitor | they compete | possible **winner** (share gains) |

4. It pulls any "X% of revenue / receivables / rent / net assets" from the sentence. **★ Big** = 10%+ of
   sales or receivables, words like "largest"/"major customer", 1%+ of a BDC's net assets, or "non-accrual".

## How to use it in a pitch
- **Short idea:** a ★ customer in Chapter 11 at a small supplier. The hit usually reaches the supplier's
  results a quarter later. Size the receivable against the supplier's quarterly EBITDA, then check
  whether it's on the debtor's critical-vendor list or top-30 unsecured creditors list (first-day filings).
- **Long idea:** the "Possible winners" table. Compare the debtor's store/plant closing list with the rival's footprint.
- **Restructuring case:** the Lender rows tell you who is likely in the ad hoc group; the Customer/Supplier rows
  tell you who will fight over critical-vendor payments.

## Limits (read the evidence column)
- Pattern matching: a sentence that mentions both "customer" and "supplier" can be put in the wrong channel.
  Every row shows the sentence and a link, so you can check it in seconds.
- Private distressed companies are searched by name only; very generic names are skipped (add a better
  phrase under `phrases:` in `contagion.yaml`).
- Only public companies that file with the SEC show up as "exposed".

## Knobs (`contagion.yaml`)
`max_names`, `docs_per_name`, `extra:` (always check a name), `phrases:` (better search words), `ignore:`.
**Run it now for any names:** Actions tab > "Distress contagion map" > Run workflow > type names (e.g. `New Fortress Energy, Hertz`).

## Files (`data/contagion/`)
`LATEST.md`, `reports/<date>.md`, `mentions.csv` (every mention ever, with the sentence), `names.csv`
(which distressed names were checked and why), `done.csv` (filings already read), `run_log.csv`.
