# Short-idea red flags: 2026-12-15

Events from SEC filings 2026-12-07 to 2026-12-15; accounting from each company's latest 10-Q; insider sales filed in the last 14 days. Listed US companies with public float of at least $200M. Score = sum of the weights of a company's signs (see redflags.yaml). **NEW** = first time this company showed this sign.

<!-- why:start -->
> **Why it matters** (what the flags below usually mean, the likely reasons, and what each one means for you. Rule-based and free; edit `why.yaml` to change it.)
>
> **How this data works:** Accounting tricks show up as line items moving in ways the business can't explain: receivables or inventory growing faster than sales, profit not turning into cash, finance chiefs leaving. None proves fraud; together they say the reported numbers are being stretched.
>
> **Your backtest:** this tracker's main signal worked: across 20,273 past cases the stocks lagged small caps by 3.8% on average over the next 3 months (right 61% of the time, t-stat 14.5; 2 or more = real).
>
> - **Receivables growing faster than sales** (SYNA, ADPT, SITM, WMB, Q +2 more). _Likely why:_ (1) customers paying more slowly (weaker customers or looser terms to win sales); (2) revenue booked early or pulled forward into the quarter (channel stuffing); (3) a big sale right before quarter end, or an acquisition adding receivables. _What it means for you:_ If it's (2), revenue will fall short next quarter. If it's (1), bad-debt write-offs follow. _Check next:_ Compute DSO for the last 4-6 quarters and check if allowance for doubtful accounts kept pace; read the 10-Q for a new big customer or payment-term change.
> - **Finance chief left** (COHR, RXST, CYRX, CORT). _Likely why:_ (1) ordinary career move; (2) a disagreement about the numbers; (3) leaving before bad news. _What it means for you:_ Leaving with no successor, mid-year, or right before a filing deadline is the worrying version. _Check next:_ Read the 8-K wording ("to pursue other opportunities" vs effective immediately) and check for a late filing soon after.
> - **Inventory growing faster than sales** (SYNA, COHR, RXST, MSI, ARQT +2 more). _Likely why:_ (1) demand slowing faster than production; (2) deliberate stockpiling ahead of tariffs or a launch; (3) obsolete stock not yet written down. _What it means for you:_ Unsold inventory becomes discounts or write-downs, so gross margin falls next. _Check next:_ Split raw materials vs finished goods in the 10-Q notes; finished goods piling up is the bad kind. Compare with what management said on the call.
> - **Profit not turning into cash** (CYRX). _Likely why:_ Earnings flattered by accruals, capitalized costs, or working capital being stretched. _What it means for you:_ Cash is harder to fake than earnings; a persistent gap is the classic short-seller tell. _Check next:_ Compare net income with operating cash flow over 4 quarters, then find which balance-sheet line absorbs the gap.
> - **Material weakness in controls** (AVAV, KMTS). _Likely why:_ The auditor found the company's checks on its own numbers don't work; common after fast growth or an acquisition. _What it means for you:_ Raises the odds of a restatement, but many weaknesses get fixed without one. _Check next:_ Read what the weakness covers; revenue or inventory weaknesses matter far more than IT access controls.
> - **Insiders selling together** (SYNA, MSI, CORT, ADPT, SITM +5 more). _Likely why:_ Usually taxes, diversification or pre-planned (10b5-1) sales; only occasionally information. _What it means for you:_ Weak on its own; strong only next to an accounting sign above. _Check next:_ Check whether the sales were under 10b5-1 plans (footnotes on the Form 4).
<!-- why:end -->

## Best short leads this week

Signs in two or more groups (events, accounting, insiders), or one very serious sign (restatement, auditor quitting). Highest score first. Start here.

| Company | Ticker | Public float | Score | Groups | Signs |
|---|---|---|---|---|---|
| Synaptics Inc | SYNA | $2.0B | 11 | Accounting, Insiders | Receivables growing faster than sales; Insider selling cluster; Inventory growing faster than sales |
| Coherent Corp. | COHR | $34.5B | 9 | Accounting, Events | CFO or chief accountant left; Inventory growing faster than sales |
| Rxsight, Inc. | RXST | $504M | 9 | Accounting, Events | CFO or chief accountant left; Inventory growing faster than sales |
| Cryoport, Inc. | CYRX | $400M | 9 | Accounting, Events | CFO or chief accountant left; Profit not turning into cash |
| Motorola Solutions, Inc. | MSI | $61.0B | 8 | Accounting, Insiders | Insider selling cluster; Inventory growing faster than sales |
| Corcept Therapeutics Inc **NEW** | CORT | $6.1B | 8 | Events, Insiders | CFO or chief accountant left; Insider selling cluster |
| Adaptive Biotechnologies Corp **NEW** | ADPT | $1.4B | 8 | Accounting, Insiders | Receivables growing faster than sales; Insider selling cluster |
| Sitime Corp **NEW** | SITM | $4.7B | 7 | Accounting, Insiders | Receivables growing faster than sales; Insider selling cluster |
| Arcutis Biotherapeutics, Inc. | ARQT | $1.5B | 7 | Accounting, Insiders | Inventory growing faster than sales; Insider selling cluster |
| Kiniksa Pharmaceuticals International, Plc | KNSA | $1.1B | 7 | Accounting, Insiders | Inventory growing faster than sales; Insider selling cluster |
| Williams Companies, Inc. | WMB | $67.7B | 6 | Accounting, Insiders | Receivables growing faster than sales; Insider selling cluster |
| Qnity Electronics, Inc. | Q | $20.0B | 6 | Accounting, Insiders | Receivables growing faster than sales; Insider selling cluster |
| Aerovironment Inc | AVAV | $18.3B | 6 | Accounting, Events | Inventory growing faster than sales; Material weakness in controls |
| Onespan Inc. | OSPN | $630M | 6 | Accounting, Insiders | Receivables growing faster than sales; Insider selling cluster |
| Kestra Medical Technologies, Ltd. **NEW** | KMTS | $619M | 5 | Accounting, Events | Receivables growing faster than sales; Material weakness in controls |

### What's behind each lead

**Synaptics Inc (SYNA)**
- Receivables growing faster than sales: Q3 2026: Receivables +58% vs revenue +1% YoY (37 -> 58 days of sales) ([source](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=817720&type=10-Q))
- Insider selling cluster: 5 insider(s) sold $12M (Dir, See Remarks, See remarks below) ([source](http://openinsider.com/SYNA))
- Inventory growing faster than sales: Q3 2026: Inventory +29% vs revenue +1% YoY (45 -> 57 days of sales) ([source](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=817720&type=10-Q))

**Coherent Corp. (COHR)**
- CFO or chief accountant left: 8-K filed 2026-12-07: "(“Coherent” or the “Company”) that she intends to resign from the Company and as of December 11, 2026 cease serving as Coherent’s Chief Accounting Officer and Corporate Controller, and as Coherent’s principal accounting officer." ([source](https://www.sec.gov/Archives/edgar/data/820318/000119312526489658/0001193125-26-489658-index.htm))
- Inventory growing faster than sales: Q3 2026: Inventory +105% vs revenue +50% YoY (94 -> 128 days of sales) ([source](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=820318&type=10-Q))

**Rxsight, Inc. (RXST)**
- CFO or chief accountant left: 8-K filed 2026-12-11: "(the “Company”) that he is resigning from his positions as Chief Financial Officer, principal financial officer, and principal accounting officer, of the Company, effective as of December 11, 2026." ([source](https://www.sec.gov/Archives/edgar/data/1111485/000119312526494603/0001193125-26-494603-index.htm))
- Inventory growing faster than sales: Q2 2026: Inventory +48% vs revenue -19% YoY (68 -> 124 days of sales) ([source](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=1111485&type=10-Q))

**Cryoport, Inc. (CYRX)**
- CFO or chief accountant left: 8-K filed 2026-12-07: "Departure of Chief Financial Officer" ([source](https://www.sec.gov/Archives/edgar/data/1124524/000110465926135035/0001104659-26-135035-index.htm))
- Profit not turning into cash: FY2025: net income $78M but operating cash flow -$9M ([source](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=1124524&type=10-K))

**Motorola Solutions, Inc. (MSI)**
- Insider selling cluster: 3 insider(s) sold $87M (COB, CEO, EVP, CFO, SVP, COS to the COB, CEO); a CEO/CFO cut their stake -60% ([source](http://openinsider.com/MSI))
- Inventory growing faster than sales: Q3 2026: Inventory +60% vs revenue +12% YoY (29 -> 41 days of sales) ([source](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=68505&type=10-Q))

**Corcept Therapeutics Inc (CORT)**
- CFO or chief accountant left: 8-K filed 2026-12-09: "Concurrent with his appointment as CFO, he will step down from his Board" ([source](https://www.sec.gov/Archives/edgar/data/1088856/000119312526492071/0001193125-26-492071-index.htm))
- Insider selling cluster: 4 insider(s) sold $3M (Chief Development Officer, Dir, Pres, Oncology, See Remarks) ([source](http://openinsider.com/CORT))

**Adaptive Biotechnologies Corp (ADPT)**
- Receivables growing faster than sales: Q3 2026: Receivables +49% vs revenue -11% YoY (43 -> 72 days of sales) ([source](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=1478320&type=10-Q))
- Insider selling cluster: 2 insider(s) sold $17M (CEO, COB, Chief Commercial Ofc Imm Med); a CEO/CFO cut their stake -28% ([source](http://openinsider.com/ADPT))

**Sitime Corp (SITM)**
- Receivables growing faster than sales: Q3 2026: Receivables +802% vs revenue +257% YoY (25 -> 62 days of sales) ([source](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=1451809&type=10-Q))
- Insider selling cluster: 5 insider(s) sold $4M (Dir, See Remarks) ([source](http://openinsider.com/SITM))

**Arcutis Biotherapeutics, Inc. (ARQT)**
- Inventory growing faster than sales: Q3 2026: Inventory +104% vs revenue +45% YoY (21 -> 29 days of sales) ([source](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=1787306&type=10-Q))
- Insider selling cluster: 3 insider(s) sold $3M (Dir, EVP, Chief Medical Officer, EVP, GC) ([source](http://openinsider.com/ARQT))

**Kiniksa Pharmaceuticals International, Plc (KNSA)**
- Inventory growing faster than sales: Q3 2026: Inventory +161% vs revenue +58% YoY (21 -> 34 days of sales) ([source](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=1730430&type=10-Q))
- Insider selling cluster: 2 insider(s) sold $2M (CFO, CHIEF ACCOUNTING OFFICER); a CEO/CFO cut their stake -22% ([source](http://openinsider.com/KNSA))

**Williams Companies, Inc. (WMB)**
- Receivables growing faster than sales: Q2 2026: Receivables +26% vs revenue +0% YoY (42 -> 53 days of sales) ([source](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=107263&type=10-Q))
- Insider selling cluster: 3 insider(s) sold $3M (EVP, COO, SVP, CHRO, SVP, GC) ([source](http://openinsider.com/WMB))

**Qnity Electronics, Inc. (Q)**
- Receivables growing faster than sales: Q3 2026: Receivables +54% vs revenue +22% YoY (57 -> 72 days of sales) ([source](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=2058873&type=10-Q))
- Insider selling cluster: 3 insider(s) sold $2M (CEO, Pres, Interconnect, VP, Finance, Controllership) ([source](http://openinsider.com/Q))

**Aerovironment Inc (AVAV)**
- Inventory growing faster than sales: Q3 2026: Inventory +80% vs revenue +16% YoY (50 -> 77 days of sales) ([source](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=1368622&type=10-Q))
- Material weakness in controls: 10-Q filed 2026-12-09: "Based on this assessment, and in light of the material weaknesses identified in our internal control over financial reporting as disclosed in our Form 10-K for the fiscal year ended April 30, 2026, our Chief Executive Officer and Chief Financial Officer concluded that our disclosure controls and ..." ([source](https://www.sec.gov/Archives/edgar/data/1368622/000110465926135657/0001104659-26-135657-index.htm))

**Onespan Inc. (OSPN)**
- Receivables growing faster than sales: Q3 2026: Receivables +52% vs revenue +12% YoY (44 -> 60 days of sales) ([source](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=1044777&type=10-Q))
- Insider selling cluster: 1 insider(s) sold $1M (CEO, Pres); a CEO/CFO cut their stake -26% ([source](http://openinsider.com/OSPN))

**Kestra Medical Technologies, Ltd. (KMTS)**
- Receivables growing faster than sales: Q3 2026: Receivables +92% vs revenue +50% YoY (42 -> 54 days of sales) ([source](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=1877184&type=10-Q))
- Material weakness in controls: 10-Q filed 2026-12-14: "Based on such evaluation, our Chief Executive Officer and Chief Financial Officer have concluded that the Company’s disclosure controls and procedures were not effective as of October 31, 2026, because of the material weaknesses in our internal control over financial reporting described below." ([source](https://www.sec.gov/Archives/edgar/data/1877184/000119312526496205/0001193125-26-496205-index.htm))

## Your watchlist

_No red flags on your watchlist names._

## Events this week (14)

One row per company and sign, most serious first.

| Company | Ticker | Public float | Sign | Detail |
|---|---|---|---|---|
| American Electric Power Co Inc | AEP | $56.1B | CFO or chief accountant left | [8-K filed 2026-12-08: "Dixon resigned as AEP’s Senior Vice President, Chief Accounting Officer and Controller effective December 8, 2026."](https://www.sec.gov/Archives/edgar/data/4904/000000490426000074/0000004904-26-000074-index.htm) |
| Coherent Corp. | COHR | $34.5B | CFO or chief accountant left | [8-K filed 2026-12-07: "(“Coherent” or the “Company”) that she intends to resign from the Company and as of December 11, 2026 cease serving as Coherent’s Chief Accounting Officer and Corporate Controller, and as Coherent’s principal accounting officer."](https://www.sec.gov/Archives/edgar/data/820318/000119312526489658/0001193125-26-489658-index.htm) |
| Corcept Therapeutics Inc | CORT | $6.1B | CFO or chief accountant left | [8-K filed 2026-12-09: "Concurrent with his appointment as CFO, he will step down from his Board"](https://www.sec.gov/Archives/edgar/data/1088856/000119312526492071/0001193125-26-492071-index.htm) |
| Kemper Corp | KMPR | $4.1B | CFO or chief accountant left | [8-K filed 2026-12-14: "Alexander, Senior Vice President, Chief Accounting Officer, has informed the Company of his resignation, effective January 8, 2027."](https://www.sec.gov/Archives/edgar/data/860748/000086074826000110/0000860748-26-000110-index.htm) |
| Dave & Buster'S Entertainment, Inc. | PLAY | $1.0B | CFO or chief accountant left | [8-K filed 2026-12-08: "Grandle's appointment, effective as of the Effective Date, Cory Hatton ceased serving as Interim Chief Financial Officer and as the Company's principal financial officer."](https://www.sec.gov/Archives/edgar/data/1525769/000152576926000045/0001525769-26-000045-index.htm) |
| Rxsight, Inc. | RXST | $504M | CFO or chief accountant left | [8-K filed 2026-12-11: "(the “Company”) that he is resigning from his positions as Chief Financial Officer, principal financial officer, and principal accounting officer, of the Company, effective as of December 11, 2026."](https://www.sec.gov/Archives/edgar/data/1111485/000119312526494603/0001193125-26-494603-index.htm) |
| Cryoport, Inc. | CYRX | $400M | CFO or chief accountant left | [8-K filed 2026-12-07: "Departure of Chief Financial Officer"](https://www.sec.gov/Archives/edgar/data/1124524/000110465926135035/0001104659-26-135035-index.htm) |
| International Money Express, Inc. | IMXI | $281M | CFO or chief accountant left | [8-K filed 2026-12-07: "Resignation of Chief Financial Officer"](https://www.sec.gov/Archives/edgar/data/1683695/000114036126047213/0001140361-26-047213-index.htm) |
| Huckleberry.Ai, Inc. | HUCK | $579M | Filed late (NT 10-K / NT 10-Q) | [NT 10-Q filed 2026-12-10: "(formerly known as Domo, Inc.) (the “Company”) could not file its Quarterly Report on Form 10-Q for the period ended October 31, 2026 (the “Quarterly Report”) within the prescribed time period due to needing additional time to complete its financial statements, including accounting for the Compan..."](https://www.sec.gov/Archives/edgar/data/1505952/000162828026078393/0001628280-26-078393-index.htm) |
| Nvidia Corp | NVDA | $4000.0B | Material weakness in controls | [10-Q filed 2026-12-09: "As a result of these material weaknesses, we have concluded that our disclosure controls and procedures were not effective as of October 25, 2026."](https://www.sec.gov/Archives/edgar/data/1045810/000104581026000101/0001045810-26-000101-index.htm) |
| Aerovironment Inc | AVAV | $18.3B | Material weakness in controls | [10-Q filed 2026-12-09: "Based on this assessment, and in light of the material weaknesses identified in our internal control over financial reporting as disclosed in our Form 10-K for the fiscal year ended April 30, 2026, our Chief Executive Officer and Chief Financial Officer concluded that our disclosure controls and ..."](https://www.sec.gov/Archives/edgar/data/1368622/000110465926135657/0001104659-26-135657-index.htm) |
| Braze, Inc. | BRZE | $2.7B | Material weakness in controls | [10-Q filed 2026-12-08: "Our Chief Executive Officer and Chief Financial Officer concluded that our disclosure controls and procedures were not effective at the reasonable assurance level as of October 31, 2026 because of the material weakness in our internal control, discussed below."](https://www.sec.gov/Archives/edgar/data/1676238/000167623826000049/0001676238-26-000049-index.htm) |
| Kestra Medical Technologies, Ltd. **NEW** | KMTS | $619M | Material weakness in controls | [10-Q filed 2026-12-14: "Based on such evaluation, our Chief Executive Officer and Chief Financial Officer have concluded that the Company’s disclosure controls and procedures were not effective as of October 31, 2026, because of the material weaknesses in our internal control over financial reporting described below."](https://www.sec.gov/Archives/edgar/data/1877184/000119312526496205/0001193125-26-496205-index.htm) |
| Embecta Corp. | EMBC | $517M | Material weakness in controls | [10-K filed 2026-12-14: "As a result of this material weakness, management concluded that our internal control over financial reporting was not effective as of September 30, 2026."](https://www.sec.gov/Archives/edgar/data/1872789/000187278926000041/0001872789-26-000041-index.htm) |

## Accounting red flags (274)

From the latest quarter. "Days of sales" = the balance divided by a day's revenue; rising means cash is getting stuck.

| Company | Ticker | Public float | Sign | Detail |
|---|---|---|---|---|
| Pennymac Mortgage Investment Trust | PMT | $797M | Profit not turning into cash | [FY2025: net income $86M but operating cash flow -$7.2B](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=1464423&type=10-K) |
| Neighborhood Intelligence, Inc. | NXH | $400M | Inventory growing faster than sales | [Q3 2026: Inventory +3059% vs revenue +98% YoY (3 -> 41 days of sales)](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=1130713&type=10-Q) |
| Walker & Dunlop, Inc. | WD | $1.7B | Profit not turning into cash | [FY2025: net income $56M but operating cash flow -$664M](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=1497770&type=10-K) |
| Pennantpark Floating Rate Capital Ltd. | PFLT | $791M | Profit not turning into cash | [FY2025: net income $66M but operating cash flow -$721M](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=1504619&type=10-K) |
| Uwm Holdings Corp | UWMC | $829M | Profit not turning into cash | [FY2025: net income $244M but operating cash flow -$2.6B](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=1783398&type=10-K) |
| Arvinas, Inc. | ARVN | $469M | Receivables growing faster than sales | [Q2 2026: Receivables +9960% vs revenue +1015% YoY (2 -> 18 days of sales)](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=1655759&type=10-Q) |
| Precigen, Inc. | PGEN | $219M | Receivables growing faster than sales | [Q3 2026: Receivables +16536% vs revenue +2438% YoY (18 -> 118 days of sales)](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=1356090&type=10-Q) |
| Hagerty, Inc. | HGTY | $310M | Inventory growing faster than sales | [Q3 2026: Inventory +145% vs revenue -62% YoY (7 -> 44 days of sales)](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=1840776&type=10-Q) |
| Onity Group Inc. | ONIT | $280M | Profit not turning into cash | [FY2025: net income $190M but operating cash flow -$748M](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=873860&type=10-K) |
| Ncr Voyix Corp | VYX | $1.6B | Profit not turning into cash | [FY2025: net income $62M but operating cash flow -$210M](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=70866&type=10-K) |
| Pennymac Financial Services, Inc. | PFSI | $2.9B | Profit not turning into cash | [FY2025: net income $501M but operating cash flow -$1.7B](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=1745916&type=10-K) |
| Carlyle Secured Lending, Inc. | CGBD | $947M | Profit not turning into cash | [FY2025: net income $70M but operating cash flow -$205M](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=1544206&type=10-K) |
| Upstart Holdings, Inc. | UPST | $5.4B | Profit not turning into cash | [FY2025: net income $54M but operating cash flow -$148M](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=1647639&type=10-K) |
| Rithm Capital Corp. | RITM | $6.0B | Profit not turning into cash | [FY2025: net income $567M but operating cash flow -$1.3B](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=1556593&type=10-K) |
| Caris Life Sciences, Inc. | CAI | $3.9B | Receivables growing faster than sales | [Q3 2026: Receivables +399% vs revenue +27% YoY (11 -> 44 days of sales)](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=2019410&type=10-Q) |
| Lgi Homes, Inc. | LGIH | $1.2B | Profit not turning into cash | [FY2025: net income $73M but operating cash flow -$140M](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=1580670&type=10-K) |
| Capital Southwest Corp | CSWC | $1.2B | Profit not turning into cash | [FY2025: net income $135M but operating cash flow -$194M](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=17313&type=10-K) |
| Legacy Housing Corp | LEGH | $247M | Receivables growing faster than sales | [Q3 2026: Receivables +554% vs revenue +92% YoY (15 -> 50 days of sales)](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=1436208&type=10-Q) |
| Ares Capital Corp | ARCC | $15.4B | Profit not turning into cash | [FY2025: net income $1.3B but operating cash flow -$1.7B](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=1287750&type=10-K) |
| Cleanspark, Inc. | CLSK | $2158.0B | Profit not turning into cash | [FY2025: net income $364M but operating cash flow -$461M](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=827876&type=10-K) |
| I-80 Gold Corp. | IAUX | $487M | Receivables growing faster than sales | [Q3 2026: Receivables +232% vs revenue +2% YoY (11 -> 34 days of sales)](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=1853962&type=10-Q) |
| Voyager Technologies, Inc./Tx | VOYG | $2.0B | Inventory growing faster than sales | [Q3 2026: Inventory +624% vs revenue +124% YoY (4 -> 13 days of sales)](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=1788060&type=10-Q) |
| Lifemd, Inc. | LFMD | $512M | Inventory growing faster than sales | [Q3 2026: Inventory +201% vs revenue -7% YoY (7 -> 21 days of sales)](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=948320&type=10-Q) |
| Terawulf Inc. | WULF | $1.3B | Receivables growing faster than sales | [Q3 2026: Receivables +385% vs revenue +51% YoY (6 -> 20 days of sales)](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=1083301&type=10-Q) |
| Forestar Group Inc. | FOR | $470M | Profit not turning into cash | [FY2025: net income $168M but operating cash flow -$198M](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=1406587&type=10-K) |

_Plus 249 more in ranking_latest.csv / history.csv._

## Insider selling (89)

Sales are much weaker evidence than buys (people sell for taxes, houses, planned 10b5-1 programs). Matters most next to other signs or when a CEO/CFO dumps a big stake.

| Company | Ticker | Public float | Sign | Detail |
|---|---|---|---|---|
| Roblox Corp | RBLX | $65.5B | Insider selling cluster | [4 insider(s) sold $52M (Dir, GC, Corp. Sec., Pres, CEO, 10%); a CEO/CFO cut their stake -35%](http://openinsider.com/RBLX) |
| Motorola Solutions, Inc. | MSI | $61.0B | Insider selling cluster | [3 insider(s) sold $87M (COB, CEO, EVP, CFO, SVP, COS to the COB, CEO); a CEO/CFO cut their stake -60%](http://openinsider.com/MSI) |
| Hewlett Packard Enterprise Co | HPE | $37.9B | Insider selling cluster | [6 insider(s) sold $31M (EVP, CFO, EVP, Pres, CEO Financial Serv, EVP, Pres, GM, Server, EVP, Pres,GM, Hybrid Cloud CTO, SVP, Controller, CTO); a CEO/CFO cut their stake -100%](http://openinsider.com/HPE) |
| J M Smucker Co | SJM | $10.6B | Insider selling cluster | [4 insider(s) sold $21M (CEO, Chair of Board, Chairman Emeritus, Chief Product Supply Officer, GC); a CEO/CFO cut their stake -20%](http://openinsider.com/SJM) |
| Neurocrine Biosciences Inc | NBIX | $9.5B | Insider selling cluster | [3 insider(s) sold $14M (CEO, CFO, CHRO); a CEO/CFO cut their stake -38%](http://openinsider.com/NBIX) |
| Erasca, Inc. | ERAS | $316M | Insider selling cluster | [4 insider(s) sold $22M (CFO, CBO, Chief Medical Officer, Dir, GC); a CEO/CFO cut their stake -71%](http://openinsider.com/ERAS) |
| Visa Inc. | V | $501.7B | Insider selling cluster | [3 insider(s) sold $14M (CEO, CHIEF RISK, CLIENT SVCS OFC, Pres, TECHNOLOGY)](http://openinsider.com/V) |
| Arista Networks, Inc. | ANET | $105.6B | Insider selling cluster | [5 insider(s) sold $388M (10%, CEO, Chairperson, Dir, SVP, CFO)](http://openinsider.com/ANET) |
| Gilead Sciences, Inc. | GILD | $103.2B | Insider selling cluster | [2 insider(s) sold $36M (CFO, COB, CEO); a CEO/CFO cut their stake -54%](http://openinsider.com/GILD) |
| Snowflake Inc. | SNOW | $73.5B | Insider selling cluster | [6 insider(s) sold $64M (CEO, Dir, EVP, Product Management)](http://openinsider.com/SNOW) |
| Seagate Technology Holdings Plc | STX | $65.0B | Insider selling cluster | [4 insider(s) sold $19M (CEO, EVP, CFO, EVP, CLO, EVP, CTO)](http://openinsider.com/STX) |
| Newmont Corp /De/ | NEM | $64.1B | Insider selling cluster | [3 insider(s) sold $1M (CFO, EVP, Chief Sustain, Dev Off, Pres, CEO); a CEO/CFO cut their stake -20%](http://openinsider.com/NEM) |
| Workday, Inc. | WDAY | $49.5B | Insider selling cluster | [5 insider(s) sold $66M (10%, CFO, GC, Secty, Pres, CCO, Pres, Prod., Tech.)](http://openinsider.com/WDAY) |
| Carvana Co. | CVNA | $43.8B | Insider selling cluster | [3 insider(s) sold $13M (CFO, COO, Pres, Special Projects)](http://openinsider.com/CVNA) |
| Datadog, Inc. | DDOG | $43.0B | Insider selling cluster | [8 insider(s) sold $23M (CEO, CFO, COO, CTO, Chief People Officer)](http://openinsider.com/DDOG) |
| Circle Internet Group, Inc. | CRCL | $37.6B | Insider selling cluster | [4 insider(s) sold $10M (CFO, COB, CEO, Chief Accounting Officer, Chief Product, Tech. Officer); a CEO/CFO cut their stake -28%](http://openinsider.com/CRCL) |
| Estee Lauder Companies Inc | EL | $26.0B | Insider selling cluster | [2 insider(s) sold $39M (Dir, Pres, CEO); a CEO/CFO cut their stake -30%](http://openinsider.com/EL) |
| Quest Diagnostics Inc | DGX | $20.0B | Insider selling cluster | [2 insider(s) sold $33M (CEO, Pres, SVP for Diagnostic Services); a CEO/CFO cut their stake -49%](http://openinsider.com/DGX) |
| Sharkninja, Inc. | SN | $14.0B | Insider selling cluster | [2 insider(s) sold $195M (CEO, Chief Commercial Officer); a CEO/CFO cut their stake -46%](http://openinsider.com/SN) |
| Talen Energy Corp | TLN | $13.3B | Insider selling cluster | [4 insider(s) sold $12M (Chief Administrative Officer, Chief Asset Dev. Officer, Dir, SVP, Chief Accounting Officer)](http://openinsider.com/TLN) |
| Encompass Health Corp | EHC | $12.2B | Insider selling cluster | [2 insider(s) sold $21M (EVP, CFO, Pres, CEO); a CEO/CFO cut their stake -25%](http://openinsider.com/EHC) |
| Donaldson Co Inc | DCI | $11.7B | Insider selling cluster | [2 insider(s) sold $14M (COB, Pres, CEO, GC); a CEO/CFO cut their stake -28%](http://openinsider.com/DCI) |
| Elastic N.V. | ESTC | $9.4B | Insider selling cluster | [6 insider(s) sold $14M (CEO, CFO, CTO, Chief Revenue Officer, GC)](http://openinsider.com/ESTC) |
| Balchem Corp | BCPC | $5.1B | Insider selling cluster | [4 insider(s) sold $6M (COB, Pres, CEO, Dir, SVP, CHRO, SVP, GM, Specialty Products); a CEO/CFO cut their stake -22%](http://openinsider.com/BCPC) |
| Life360, Inc. | LIF | $4.8B | Insider selling cluster | [5 insider(s) sold $11M (CFO, Dir)](http://openinsider.com/LIF) |

_Plus 64 more in ranking_latest.csv / history.csv._

## What to do with a lead

1. Open the source filing and read the actual paragraph (the scanner only knows the words matched).
2. Ask Claude to run the **forensic-lead-hunter** skill on the ticker: it checks whether the line items tell the same story (e.g. receivables vs revenue vs cash flow).
3. Check short interest and borrow cost before getting attached: a crowded short is a weaker pitch.
4. If it holds up, **consensus-variant-view** finds what the Street is missing, and **pitch-coach** runs the pitch.

## Did every check work?

| Check | Status | Note |
|---|---|---|
| public float lookup | PASS | 5988 companies |
| event:non_reliance | PASS | 0 companies (31 raw search hits) |
| event:auditor_resigned | PASS | 0 companies (10 raw search hits, 0 listed and big enough, 0 dropped after reading the filing) |
| event:auditor_change | PASS | 0 companies (14 raw search hits) |
| event:auditor_weakness | PASS | 0 companies (3 raw search hits) |
| event:cfo_departure | PASS | 8 companies (444 raw search hits, 36 listed and big enough, 28 dropped after reading the filing) |
| event:late_filing | PASS | 1 companies (9 raw search hits) |
| event:exchange_late_notice | PASS | 0 companies (8 raw search hits) |
| event:internal_investigation | PASS | 0 companies (11 raw search hits) |
| event:wells_notice | PASS | 0 companies (0 raw search hits) |
| event:subpoena | PASS | 0 companies (87 raw search hits) |
| event:short_report | PASS | 0 companies (1 raw search hits, 0 listed and big enough, 0 dropped after reading the filing) |
| event:material_weakness | PASS | 6 companies (80 raw search hits, 26 listed and big enough, 20 dropped after reading the filing) |
| accounting:receivables | PASS | 155 flagged of 2023 companies with data |
| accounting:inventory | PASS | 129 flagged of 1546 companies with data |
| accounting:cash_conversion | PASS | 154 flagged (FY2025, net income >= $50M) |
| insiders | PASS | 110 companies (1272 qualifying sales) |
