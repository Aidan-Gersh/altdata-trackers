# Exit signs: 2026-12-21

Filings from 2026-12-13 to 2026-12-21 at listed US companies with at least $100M public float. Each filing was READ and graded: **severity** = points for how worrying the wording and timing are (see EXITS.md). **Chain** = the same company's exit signs over the last 180 days linked together. **NEW** = first seen this run.

This run: finance or legal chief left 12, director quit over a disagreement 0, auditor fired or quit 1, past numbers can't be trusted 0, report filed late 0, changed fiscal year 2, redrew its segments 3.

<!-- why:start -->
> **Why it matters** (what the flags below usually mean, the likely reasons, and what each one means for you. Rule-based and free; edit `why.yaml` to change it.)
>
> **How this data works:** The people who sign the numbers (CFO, chief accountant, auditor) see problems first, and the rules force a filing when they leave or when a report can't be finished on time. One exit is usually a career move; what matters is HOW it was worded, WHEN it happened (after a quarter ended but before its report was filed is the worst time) and whether more signs FOLLOW at the same company. Earlier test on the red-flag scanner's history (2023-26, 3 months vs small caps, short side): CFO exits +2.9% (t 5.1), auditor changes +5.6% (t 3.7), exchange late-filing warnings +7.9% (t 3.1), but auditor RESIGNATIONS showed no edge (n=232) and restatements were not significant (+3.8%, t 1.2): the obvious headline signs are priced fast, the quieter ones are not. This tracker's own test agrees: late 10-Qs +13.0% (t 8.6), exit chains +8.9%, CFO gone "effective immediately" +5.4%, but a planned retirement only +1.7% and restatements / auditor quits nothing.
>
> **Your backtest:** this tracker's main signal worked: across 776 past cases the stocks lagged small caps by 8.9% on average over the next 3 months (right 68% of the time, t-stat 4.8; 2 or more = real).
>
> - **Exit chain (several signs in a row)** (BZAI, GOLD, SDOT). _Likely why:_ (1) the CFO saw a problem and left, then the company couldn't close its books on time (late filing) or its auditor walked; (2) a new CFO found errors left by the old one (restatement); (3) coincidence at a company going through a big acquisition or system change. _What it means for you:_ The strongest short lead this tracker produces. Reason (3) is the innocent version, so the late-filing reason and the auditor's Exhibit 16 letter decide it. _Check next:_ Read the NT filing's reason paragraph and the 8-K 4.01 Exhibit 16 letter; look for the same area (revenue, inventory) in both.
> - **Left before the books were filed** (ZUMZ, KBR). _Likely why:_ (1) didn't want to sign the certification (SOX 302) on numbers they doubted; (2) a planned exit that happened to land then; (3) pushed out after a bad quarter they saw early. _What it means for you:_ The next 10-Q / 10-K is the test. A late filing or a guidance cut within weeks confirms (1) or (3). _Check next:_ Watch for an NT 10-Q/10-K and compare the next report's revenue and reserves with the trend.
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
| Village Farms International, Inc. | VFF | $111M | 7 | Sep 10 Finance or legal chief left -> Nov 09 Redrew its segments | 2 different signs |
| AdaptHealth Corp. | AHCO | $1.0B | 5 | Sep 08 Finance or legal chief left -> Nov 03 Redrew its segments | 2 different signs |
| Benitec Biopharma Inc. | BNTC | $143M | 5 | Sep 24 Auditor fired or quit -> Sep 30 Auditor fired or quit -> Nov 13 Changed fiscal year | 2 different signs |
| BAXTER INTERNATIONAL INC | BAX | $16.0B | 3 | Aug 19 Finance or legal chief left -> Oct 29 Redrew its segments | 2 different signs |
| CarGurus, Inc. | CARG | $1.7B | 2 | Sep 03 Finance or legal chief left -> Nov 05 Redrew its segments | 2 different signs |

## Finance and legal chiefs leaving

CFO, chief accounting officer, controller, treasurer or general counsel (8-K Item 5.02). Highest severity first.

| Company | Ticker | Public float | Filed | Who / what | Severity | What the filing says | Grading notes |
|---|---|---|---|---|---|---|---|
| Zumiez Inc | ZUMZ | $177M | 2026-12-14 | CFO | 9 | "Work, who previously notified the Company of his decision to step down as Chief Financial Officer, as disclosed in the Company’s Current Report on Form 8-K filed July 1, 2026." [filing](https://www.sec.gov/Archives/edgar/data/1318008/000119312526495590/0001193125-26-495590-index.htm) | fired for cause; no "not due to a disagreement" line; no successor named; stays on to help the handover; "other opportunities / personal reasons"; happened 14 days after the quarter ended Nov 30, BEFORE that 10-Q was filed |
| Advantage Solutions Inc. **NEW** | ADV | $129M | 2026-12-17 | CFO | 7 | "Chief Financial Officer Departure" [filing](https://www.sec.gov/Archives/edgar/data/1776661/000119312526501307/0001193125-26-501307-index.htm) | fired for cause; no "not due to a disagreement" line; no successor named; stays on to help the handover; "other opportunities / personal reasons" |
| KEMPER Corp | KMPR | $4.1B | 2026-12-14 | Chief accounting officer | 5 | "Alexander, Senior Vice President, Chief Accounting Officer, has informed the Company of his resignation, effective January 8, 2027." [filing](https://www.sec.gov/Archives/edgar/data/860748/000086074826000110/0000860748-26-000110-index.htm) | only an interim replacement; "other opportunities / personal reasons"; in the job under 2 years (since 2025) |
| Everli Global Holdings Inc. **NEW** | EVRL | $168M | 2026-12-18 | CFO | 4 | "Resignations of Chief Financial Officer and" [filing](https://www.sec.gov/Archives/edgar/data/2016221/000121390026130904/0001213900-26-130904-index.htm) | no "not due to a disagreement" line; mentions a disagreement; permanent successor named; stays on to help the handover; "other opportunities / personal reasons" |
| Celldex Therapeutics, Inc. | CLDX | $1.3B | 2026-12-15 | CFO | 4 | "President and Chief Financial Officer, who notified the Company of his plans to retire effective on or about March 31, 2027 (as previously" [filing](https://www.sec.gov/Archives/edgar/data/744218/000110465926137326/0001104659-26-137326-index.htm) | no "not due to a disagreement" line; no successor named; retirement; "other opportunities / personal reasons" |
| AST SpaceMobile, Inc. **NEW** | ASTS | $11.7B | 2026-12-18 | Chief accounting officer | 4 | "(the “Company”) of her resignation as Chief Accounting Officer" [filing](https://www.sec.gov/Archives/edgar/data/1780312/000149315226057290/0001493152-26-057290-index.htm) | no successor yet (search under way) |
| RENASANT CORP **NEW** | RNST | $3.3B | 2026-12-17 | CFO | 4 | "Bockhop in his transition to the Chief Accounting Officer role and also oversee special projects and initiatives undertaken within Renasant’s finance department, reporting to Renasant’s Chief Financial Officer." [filing](https://www.sec.gov/Archives/edgar/data/715072/000071507226000095/0000715072-26-000095-index.htm) | no "not due to a disagreement" line; permanent successor named; "other opportunities / personal reasons"; in the job under 2 years (since 2026) |
| AFFILIATED MANAGERS GROUP, INC. **NEW** | AMG | $5.4B | 2026-12-18 | CFO | 4 | "Ritchea, currently the Company’s Chief Financial Officer and Principal Accounting Officer, will be stepping down from these positions as of the Effective Date, and will continue with the Company as a Senior Advisor un..." [filing](https://www.sec.gov/Archives/edgar/data/1004434/000119312526502119/0001193125-26-502119-index.htm) | no "not due to a disagreement" line; no successor named; stays on to help the handover |
| KBR, INC. **NEW** | KBR | $6.1B | 2026-12-16 | General counsel | 3 | "On December 16, 2026, Sonia Galindo, Executive Vice President, General Counsel and Corporate Secretary of the Company, notified the Company that she will be resigning from the Company, effective upon and subject to co..." [filing](https://www.sec.gov/Archives/edgar/data/1357615/000114036126048343/0001140361-26-048343-index.htm) | no successor named; retirement; stays on to help the handover; "other opportunities / personal reasons"; happened 46 days after the quarter ended Oct 31, BEFORE that 10-Q was filed |
| CORPAY, INC. **NEW** | CPAY | $22.6B | 2026-12-21 | CFO | 2 | "Departure of Chief Financial Officer" [filing](https://www.sec.gov/Archives/edgar/data/1175454/000117545426000071/0001175454-26-000071-index.htm) | permanent successor named; "other opportunities / personal reasons" |
| Chime Financial, Inc. | CHYM | $8.3B | 2026-12-15 | CFO | 1 | "Mark Troughton, the Company’s President and Interim Chief Financial Officer (“Interim CFO”) will cease serving as the Company’s Interim CFO and principal financial officer upon the Effective Date." [filing](https://www.sec.gov/Archives/edgar/data/1795586/000179558626000059/0001795586-26-000059-index.htm) | interim stepping aside for a permanent hire (good news) |
| PARSONS CORP **NEW** | PSN | $7.7B | 2026-12-17 | CFO | 1 | "Ball will step down as interim Chief Financial Officer and become a consultant to the Company to help with the Chief Financial Officer transition for such period as the Company may determine (the “Transition Period”)." [filing](https://www.sec.gov/Archives/edgar/data/275880/000119312526500274/0001193125-26-500274-index.htm) | interim stepping aside for a permanent hire (good news) |

## Past numbers can't be trusted (restatements)

8-K Item 4.02.

_None this week._

## Auditor changes

8-K Item 4.01. Auditor quitting, Big 4 -> small firm, and disclosed disagreements score highest.

| Company | Ticker | Public float | Filed | Who / what | Severity | What the filing says | Grading notes |
|---|---|---|---|---|---|---|---|
| HECLA MINING CO/DE/ **NEW** | HL | $3.9B | 2026-12-16 | Auditor: BDO USA, P.C. -> Audit Committee selected Deloitte & Touche LLP | 1 | "On December 10, 2026, the Audit Committee (the “Audit Committee”) of the Board of Directors of Hecla Mining Company (the “Company”) approved the dismissal of BDO USA, P.C." [filing](https://www.sec.gov/Archives/edgar/data/719413/000143774926040042/0001437749-26-040042-index.htm) | company dismissed the auditor; upgraded to a Big 4 auditor |

## Directors quitting over a disagreement

8-K Item 5.02(a).

_None this week._

## Late filings, graded by the reason given

NT 10-K / NT 10-Q.

_None this week._

## Fiscal year changes

8-K Item 5.03. Harmless alone; it breaks comparisons.

| Company | Ticker | Public float | Filed | Who / what | Severity | What the filing says | Grading notes |
|---|---|---|---|---|---|---|---|
| BNB Standard Corp **NEW** | BNC | $324M | 2026-12-17 | Fiscal year | 2 | "On December 16, 2026, the Board approved a change in the Company's fiscal year end from April 30 to December 31, effective immediately." [filing](https://www.sec.gov/Archives/edgar/data/1482541/000148254126000103/0001482541-26-000103-index.htm) | fiscal year end moved; a short transition-period report is coming |
| KBR, INC. **NEW** | KBR | $6.1B | 2026-12-16 | Fiscal year | 2 | "On December 15, 2026, the Board approved a change in the Company’s fiscal year end from a 52 – 53 week year ending on the Friday closest to December 31 to a calendar year ending on December 31, effective beginning wit..." [filing](https://www.sec.gov/Archives/edgar/data/1357615/000114036126048343/0001140361-26-048343-index.htm) | fiscal year end moved; a short transition-period report is coming |

## Segment changes

Recast 8-Ks and 10-Q/10-K text. Harmless alone; matters inside a chain.

| Company | Ticker | Public float | Filed | Who / what | Severity | What the filing says | Grading notes |
|---|---|---|---|---|---|---|---|
| SiriusPoint Ltd **NEW** | SPNT | $2.1B | 2026-12-21 | Segments | 1 | "(the “Company”), the Company plans to realign its reportable segments beginning with the fourth quarter of 2026 to reflect how management views and manages the business as a specialty underwriter." [filing](https://www.sec.gov/Archives/edgar/data/1576018/000157601826000108/0001576018-26-000108-index.htm) | segments redrawn: last year's numbers are no longer comparable |
| Hewlett Packard Enterprise Co **NEW** | HPE | $37.9B | 2026-12-14 | Segments | 1 | "Effective as of the beginning of the first quarter of fiscal 2026, the Company realigned its five reportable segments to three reportable segments." [filing](https://www.sec.gov/Archives/edgar/data/1645590/000164559026000100/0001645590-26-000100-index.htm) | segments redrawn: last year's numbers are no longer comparable |
| FACTSET RESEARCH SYSTEMS INC **NEW** | FDS | $7.9B | 2026-12-17 | Segments | 1 | "Beginning in the first quarter of fiscal 2027, FactSet changed its reportable segments from three geographical segments to a single reportable segment." [filing](https://www.sec.gov/Archives/edgar/data/1013237/000162828026079909/0001628280-26-079909-index.htm) | segments redrawn: last year's numbers are no longer comparable |

## Did these signs work in the past?

The paper fund rebuilds each exit sign back to 2023 and checks what the stocks did next (vs small caps, 3 months, short side: + = the stock lagged). See `data/fund/backtest/event_study.csv`.

| Sign | Cases | Edge, 3 months | Right how often | t-stat | Verdict |
|---|---|---|---|---|---|
| Late 10-Q | 1,156 | +13.0% | 70% | 8.6 | worked |
| Finance chief left 'effective immediately' | 2,250 | +5.4% | 62% | 7.5 | worked |
| Exit chain (finance exit then late filing / auditor / restatement) | 776 | +8.9% | 68% | 4.8 | worked |
| Late 10-K | 763 | +8.8% | 68% | 4.7 | worked |
| Interim finance chief named | 1,529 | +4.3% | 59% | 4.5 | worked |
| Finance chief retiring (control group) | 3,050 | +1.7% | 56% | 4.2 | worked |
| Segment recast | 547 | +1.7% | 54% | 2.1 | worked |
| Big 4 auditor out | 288 | +2.5% | 61% | 1.0 | no clear edge |
| Restatement (4.02) | 314 | +2.3% | 62% | 0.8 | no clear edge |
| Late filing citing restatement / investigation / weakness | 149 | +1.5% | 64% | 0.4 | no clear edge |
| Fiscal year change | 41 | -0.9% | 56% | -0.1 | no clear edge |
| Auditor quit | 264 | -0.6% | 63% | -0.1 | no clear edge |

## Checks this run

- PASS SEC company list: 6,021 listed companies
- PASS public float (XBRL frames): 5,990 companies
- PASS search: finance_exit: 54 filings found, 12 confirmed after reading
- PASS search: director_disagreement: 9 filings found, 0 confirmed after reading
- PASS search: auditor_change: 3 filings found, 1 confirmed after reading
- PASS search: non_reliance: 0 filings found, 0 confirmed after reading
- PASS search: late_filing: 0 filings found, 0 confirmed after reading
- PASS search: fiscal_year_change: 2 filings found, 2 confirmed after reading
- PASS search: segment_change: 4 filings found, 3 confirmed after reading
