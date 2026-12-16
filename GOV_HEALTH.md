# Government healthcare spending tracker (plain-English guide)

**What it answers:** How much Medicare and Medicaid paid for each healthcare company's drugs and
devices, how many prescriptions that was, what each prescription cost, how much of each company's
Medicare business sits in drugs picked for price negotiation, and how much each company paid US
doctors. For Insulet (Omnipod) it is a direct read on pods dispensed through pharmacies; for
Samsung Biologics it follows the Samsung Bioepis biosimilars (sold in the US by Organon, Sandoz).

**Where to read it:** `data/gov_health/LATEST.md` (also on Pitch HQ and in the Monday email).
History files in the same folder:
- `medicare_quarterly_moves.csv`: every drug with $1m+ Medicare spend, this year so far vs a year ago
  (spend, claims, spend per claim). Good for screening names that aren't in the yaml yet.
- `medicare_annual.csv`: your companies' drugs, up to 5 years each.
- `medicaid_quarterly.csv`: your companies' drugs per quarter (units, prescriptions, $).
- `open_payments_by_company.csv`: payments to doctors per company per year and payment type.

**How it works:** Every Monday a free GitHub Actions job (`gov_health.py`) downloads:
1. **Medicare Part D and Part B Spending by Drug** (data.cms.gov), annual and quarterly. Part D =
   pharmacy drugs (pills, pens, Omnipod pods); Part B = drugs a doctor gives (infusions).
2. **Medicaid State Drug Utilization Data** (data.medicaid.gov), asked for each company's
   "labeler code" (the first 5 digits of its drug codes).
3. **Open Payments** (openpaymentsdata.cms.gov): payments to doctors by company and year.

No key, no sign-up, no Claude credits. It looks datasets up by name each run, so new years and new
quarters are picked up by themselves.

**How fresh is it?**
| Source | Lag | Updates |
|---|---|---|
| Medicare quarterly | ~6 months | each quarter |
| Medicare annual | ~17 months | once a year (spring) |
| Medicaid | ~2 quarters (states revise later) | each quarter |
| Open Payments | ~6 months after the year ends | once a year (June) |

So it is for checking a thesis about the last 2-4 quarters, not for trading this week.

**Read it carefully:** every $ figure is GROSS, before the rebates drug makers pay back (often
30-70% for big brands). Use claims (= prescriptions) as the volume read and spend per claim as a
list-price read. Don't compare the $ to reported revenue one-for-one.

**Add a company:** open `gov_health.yaml`, copy a block, and fill in `cms_names` (how Medicare spells
the maker), `labelers` (5-digit NDC labeler codes; the report's "Labeler check" line shows the drug
names found under each code so you can see if one is wrong) and `payments` (the name in Open
Payments). Commit; it runs next Monday, or press **Actions > Government healthcare spending > Run
workflow** to run it now.

**IRA list:** the `negotiation:` part of the yaml lists the drugs CMS picked for Medicare price
negotiation (2026, 2027, 2028 price-start years). Add the next list when CMS announces it
(each year around February 1).
