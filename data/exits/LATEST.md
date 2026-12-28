# Exit signs: 2026-12-28

Filings from 2026-12-20 to 2026-12-28 at listed US companies with at least $100M public float. Each filing was READ and graded: **severity** = points for how worrying the wording and timing are (see EXITS.md). **Chain** = the same company's exit signs over the last 180 days linked together. **NEW** = first seen this run.

This run: finance or legal chief left 4, director quit over a disagreement 0, auditor fired or quit 1, past numbers can't be trusted 1, report filed late 0, changed fiscal year 0, redrew its segments 2.

<!-- why:start -->
> **Why it matters** (what the flags below usually mean, the likely reasons, and what each one means for you. Rule-based and free; edit `why.yaml` to change it.)
>
> **How this data works:** The people who sign the numbers (CFO, chief accountant, auditor) see problems first, and the rules force a filing when they leave or when a report can't be finished on time. One exit is usually a career move; what matters is HOW it was worded, WHEN it happened (after a quarter ended but before its report was filed is the worst time) and whether more signs FOLLOW at the same company. Earlier test on the red-flag scanner's history (2023-26, 3 months vs small caps, short side): CFO exits +2.9% (t 5.1), auditor changes +5.6% (t 3.7), exchange late-filing warnings +7.9% (t 3.1), but auditor RESIGNATIONS showed no edge (n=232) and restatements were not significant (+3.8%, t 1.2): the obvious headline signs are priced fast, the quieter ones are not. This tracker's own test agrees: late 10-Qs +13.0% (t 8.6), exit chains +8.9%, CFO gone "effective immediately" +5.4%, but a planned retirement only +1.7% and restatements / auditor quits nothing.
>
> **Your backtest:** this tracker's main signal worked: across 461 past cases the stocks lagged small caps by 6.4% on average over the next 3 months (right 67% of the time, t-stat 2.4; 2 or more = real).
>
> - **Exit chain (several signs in a row)** (BZAI, GOLD, SDOT). _Likely why:_ (1) the CFO saw a problem and left, then the company couldn't close its books on time (late filing) or its auditor walked; (2) a new CFO found errors left by the old one (restatement); (3) coincidence at a company going through a big acquisition or system change. _What it means for you:_ The strongest short lead this tracker produces. Reason (3) is the innocent version, so the late-filing reason and the auditor's Exhibit 16 letter decide it. _Check next:_ Read the NT filing's reason paragraph and the 8-K 4.01 Exhibit 16 letter; look for the same area (revenue, inventory) in both.
> - **Restatement** (ABX). _Likely why:_ (1) honest error found by a new CFO or auditor; (2) aggressive revenue or cost accounting unwound; (3) technical issue (warrants, leases, cash-flow classification). _What it means for you:_ Revenue and the auditor telling the company are the bad versions; technical ones are mostly ignored by the market. _Check next:_ Which line items and periods, and who found it (company vs auditor, 4.02(a) vs 4.02(b)).
> - **Auditor quit or disagreed** (NRDS). _Likely why:_ (1) the auditor worried about management's numbers or honesty; (2) fee dispute or the client got too risky to insure; (3) the firm is exiting a sector or region. _What it means for you:_ Disclosed disagreements and reportable events are the serious version; a bare resignation was NOT predictive on its own in the earlier test. _Check next:_ The Exhibit 16 letter, then whether the new auditor's first audit leads to a restatement.
<!-- why:end -->

## Exit chains (several signs at one company)

Companies with 2+ different exit signs in the window. A finance chief leaving FIRST and then a late filing, auditor change or restatement is the classic sequence. Start here.

| Company | Ticker | Public float | Chain score | Signs, in order | Why it ranks |
|---|---|---|---|---|---|
| Blaize Holdings, Inc. | BZAI | $217M | 30 | Nov 05 Finance or legal chief left -> Nov 17 Report filed late -> Nov 25 Past numbers can't be trusted | finance exit came FIRST, then past numbers can't be trusted, report filed late |
| KBR, INC. | KBR | $6.1B | 8 | Oct 29 Redrew its segments -> Dec 16 Finance or legal chief left -> Dec 16 Changed fiscal year | 3 different signs |
| Goosehead Insurance, Inc. | GSHD | $2.7B | 16 | Nov 09 Past numbers can't be trusted -> Nov 09 Report filed late | 2 different signs |
| Driven Brands Holdings Inc. | DRVN | $1.0B | 16 | Nov 03 Past numbers can't be trusted -> Nov 06 Report filed late | 2 different signs |
| GoodRx Holdings, Inc. | GDRX | $423M | 15 | Nov 02 Past numbers can't be trusted -> Nov 10 Report filed late | 2 different signs |
| Gold.com, Inc. | GOLD | $639M | 12 | Sep 18 Finance or legal chief left -> Sep 18 Auditor fired or quit | finance exit came FIRST, then auditor fired or quit |
| Sadot Group Inc. | SDOT | $620M | 12 | Aug 25 Finance or legal chief left -> Sep 17 Finance or legal chief left -> Sep 25 Auditor fired or quit | finance exit came FIRST, then auditor fired or quit |
| Abacus Global Management, Inc. | ABX | $142M | 12 | Nov 17 Report filed late -> Dec 28 Past numbers can't be trusted | 2 different signs |
| Village Farms International, Inc. | VFF | $111M | 7 | Sep 10 Finance or legal chief left -> Nov 09 Redrew its segments | 2 different signs |
| AdaptHealth Corp. | AHCO | $1.0B | 5 | Sep 08 Finance or legal chief left -> Nov 03 Redrew its segments | 2 different signs |
| Benitec Biopharma Inc. | BNTC | $143M | 5 | Sep 24 Auditor fired or quit -> Sep 30 Auditor fired or quit -> Nov 13 Changed fiscal year | 2 different signs |
| BAXTER INTERNATIONAL INC | BAX | $16.0B | 3 | Aug 19 Finance or legal chief left -> Oct 29 Redrew its segments | 2 different signs |
| CarGurus, Inc. | CARG | $1.7B | 2 | Sep 03 Finance or legal chief left -> Nov 05 Redrew its segments | 2 different signs |

## Finance and legal chiefs leaving

CFO, chief accounting officer, controller, treasurer or general counsel (8-K Item 5.02). Highest severity first.

| Company | Ticker | Public float | Filed | Who / what | Severity | What the filing says | Grading notes |
|---|---|---|---|---|---|---|---|
| Vishay Precision Group, Inc. **NEW** | VPG | $347M | 2026-12-23 | CFO | 2 | "Clancy will continue as Executive Vice President and Chief Financial Officer of the Company until his retirement and related resignation of his employment with the Company on March 1, 2027." [filing](https://www.sec.gov/Archives/edgar/data/1487952/000143774926040633/0001437749-26-040633-index.htm) | no "not due to a disagreement" line; permanent successor named; retirement; stays on to help the handover; "other opportunities / personal reasons"; in the job under 2 years (since 2026) |
| CORPAY, INC. | CPAY | $22.6B | 2026-12-21 | CFO | 2 | "Departure of Chief Financial Officer" [filing](https://www.sec.gov/Archives/edgar/data/1175454/000117545426000071/0001175454-26-000071-index.htm) | permanent successor named; "other opportunities / personal reasons" |
| NEIGHBORHOOD INTELLIGENCE, INC. **NEW** | NXH | $400M | 2026-12-22 | CFO | 1 | "Walker will serve as the Company’s principal financial officer, succeeding Paul Kosturos, who will cease serving as the Company’s Interim Chief Financial Officer and principal financial officer as of the Transition Date." [filing](https://www.sec.gov/Archives/edgar/data/1130713/000114036126049145/0001140361-26-049145-index.htm) | interim stepping aside for a permanent hire (good news) |
| XPLR Infrastructure, LP **NEW** | XIFR | $748M | 2026-12-28 | CFO | 1 | "XPLR of her decision to resign as Chief Financial Officer of XPLR, effective January 1, 2027, to pursue a CFO role with another organization." [filing](https://www.sec.gov/Archives/edgar/data/1603145/000110465926140786/0001104659-26-140786-index.htm) | permanent successor named; stays on to help the handover; "other opportunities / personal reasons" |

## Past numbers can't be trusted (restatements)

8-K Item 4.02.

| Company | Ticker | Public float | Filed | Who / what | Severity | What the filing says | Grading notes |
|---|---|---|---|---|---|---|---|
| Abacus Global Management, Inc. **NEW** | ABX | $142M | 2026-12-28 | Financial statements | 7 | "Item 4.02 Non-Reliance on Previously Issued Financial Statements or a Related Audit Report or Completed Interim Review" [filing](https://www.sec.gov/Archives/edgar/data/1814287/000162828026081217/0001628280-26-081217-index.htm) | areas: leases; periods: 2025, 2026 |

## Auditor changes

8-K Item 4.01. Auditor quitting, Big 4 -> small firm, and disclosed disagreements score highest.

| Company | Ticker | Public float | Filed | Who / what | Severity | What the filing says | Grading notes |
|---|---|---|---|---|---|---|---|
| NERDWALLET, INC. **NEW** | NRDS | $349M | 2026-12-23 | Auditor: Deloitte & Touche LLP -> ? | 4 | "(the Company) approved the dismissal of Deloitte & Touche LLP (Deloitte) as the Company’s independent registered public accounting firm." [filing](https://www.sec.gov/Archives/edgar/data/1625278/000162527826000072/0001625278-26-000072-index.htm) | company dismissed the auditor; reportable event disclosed |

## Directors quitting over a disagreement

8-K Item 5.02(a).

_None this week._

## Late filings, graded by the reason given

NT 10-K / NT 10-Q.

_None this week._

## Fiscal year changes

8-K Item 5.03. Harmless alone; it breaks comparisons.

_None this week._

## Segment changes

Recast 8-Ks and 10-Q/10-K text. Harmless alone; matters inside a chain.

| Company | Ticker | Public float | Filed | Who / what | Severity | What the filing says | Grading notes |
|---|---|---|---|---|---|---|---|
| AFLAC INC **NEW** | AFL | $56.0B | 2026-12-22 | Segments | 1 | "As previously announced on December 3, 2026, in the fourth quarter of 2026, Aflac Incorporated (the “Company”) realigned its reportable segments to reflect how it manages its operations and evaluates its business perf..." [filing](https://www.sec.gov/Archives/edgar/data/4977/000162828026080871/0001628280-26-080871-index.htm) | segments redrawn: last year's numbers are no longer comparable |
| SiriusPoint Ltd | SPNT | $2.1B | 2026-12-21 | Segments | 1 | "(the “Company”), the Company plans to realign its reportable segments beginning with the fourth quarter of 2026 to reflect how management views and manages the business as a specialty underwriter." [filing](https://www.sec.gov/Archives/edgar/data/1576018/000157601826000108/0001576018-26-000108-index.htm) | segments redrawn: last year's numbers are no longer comparable |

## Did these signs work in the past?

The paper fund rebuilds each exit sign back to 2023 and checks what the stocks did next (vs small caps, 3 months, short side: + = the stock lagged). See `data/fund/backtest/event_study.csv`.

| Sign | Cases | Edge, 3 months | Right how often | t-stat | Verdict |
|---|---|---|---|---|---|
| Finance chief left 'effective immediately' | 1,309 | +6.9% | 65% | 6.9 | worked |
| Late 10-Q | 709 | +11.5% | 71% | 5.7 | worked |
| Finance chief retiring (control group) | 1,732 | +2.8% | 61% | 5.0 | worked |
| Interim finance chief named | 895 | +5.5% | 62% | 4.1 | worked |
| Late 10-K | 437 | +7.6% | 71% | 2.9 | worked |
| Exit chain (finance exit then late filing / auditor / restatement) | 461 | +6.4% | 67% | 2.4 | worked |
| Segment recast | 312 | +2.3% | 57% | 2.4 | worked |
| Big 4 auditor out | 180 | +5.0% | 63% | 1.7 | no clear edge |
| Auditor quit | 143 | +5.8% | 61% | 1.5 | no clear edge |
| Restatement (4.02) | 182 | +4.5% | 63% | 1.2 | no clear edge |
| Late filing citing restatement / investigation / weakness | 88 | +1.2% | 62% | 0.2 | no clear edge |
| Fiscal year change | 22 | -9.6% | 64% | -0.6 | not enough cases |

## Checks this run

- PASS SEC company list: 6,016 listed companies
- PASS public float (XBRL frames): 5,990 companies
- PASS search: finance_exit: 15 filings found, 4 confirmed after reading
- PASS search: director_disagreement: 5 filings found, 0 confirmed after reading
- PASS search: auditor_change: 2 filings found, 1 confirmed after reading
- PASS search: non_reliance: 1 filings found, 1 confirmed after reading
- PASS search: late_filing: 0 filings found, 0 confirmed after reading
- PASS search: fiscal_year_change: 0 filings found, 0 confirmed after reading
- PASS search: segment_change: 3 filings found, 2 confirmed after reading
