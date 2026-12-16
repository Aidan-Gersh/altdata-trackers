# Power queues and data centers: 2026-12-16

Every new power plant, battery or giant data center must join a public grid waiting line before it can plug in, and utilities report the plants they are building to the government every month. This is the order book for turbines, batteries and solar 1-3 years out, and the clearest public read on how much power data centers really need.

<!-- why:start -->
> **Why it matters** (what the flags below usually mean, the likely reasons, and what each one means for you. Rule-based and free; edit `why.yaml` to change it.)
>
> **How this data works:** Nothing big plugs into the US grid without first joining a public interconnection queue, and utilities must tell the EIA every month what they are building and when it switches on. So the queues are an order book for gas turbines, batteries and solar 1-3 years ahead, and slips, withdrawals and postponed coal retirements show where the grid is short of power. Data centers are now the biggest new load, so these files are the public scoreboard for the AI power trade. Caveat: most queue requests are speculative (historically most solar/wind requests withdraw), so trends and big named projects matter more than raw totals.
>
> - **Gas is a rising share of what developers want to build**. Gas = 41% of new requests by MW over the last 12 months (vs 31% the year before). _Likely why:_ (1) data centers want 24/7 power that solar and batteries can't yet provide alone, so utilities and IPPs file new gas plants (often next to the data center); (2) grid operators (PJM, ERCOT) fast-tracking "dispatchable" capacity after reliability warnings; (3) loss of solar/wind tax credits under the 2025 tax law making renewables pencil worse; (4) one or two giant filings in a cycle-based queue (PJM, MISO open windows) skewing a single year. _What it means for you:_ Rising gas share = more turbine orders: supports GE Vernova, Siemens Energy and Mitsubishi Heavy backlogs (big-turbine delivery slots are booked years ahead) and gas pipelines/producers. A falling share is an early crack in the "gas turbine supercycle" long. _Check next:_ Compare with GE Vernova's gas power orders/slot reservations on its next call and the SEC "turbine reservation" hits below.
> - **Companies disclosed data center power deals (SEC)**. 5 companies filed 8-Ks mentioning a power deal and a data center. _Likely why:_ (1) a PPA or electric service agreement with a hyperscaler (e.g. CEG-Meta, TLN-Amazon style); (2) turbine slot reservations for new plants; (3) a miner or neocloud signing a lease that depends on power. _What it means for you:_ These are the price-setting deals: contract price and length tell you what hyperscalers will pay for firm power, which re-rates every IPP. _Check next:_ Open the 8-K exhibit for price ($/MWh), term and MW; compare with the IPP's current forward curve.
> - **Planned plants delayed (EIA)**. 46 planned units (3,220 MW) pushed back 3+ months in the latest EIA survey. _Likely why:_ (1) equipment lead times; (2) interconnection study delays; (3) financing or tariff issues (battery cells, solar modules); (4) a customer pushing back its own timeline. _What it means for you:_ Less new supply on time = tighter power markets; good for existing generators, bad for developers' near-term earnings guidance. _Check next:_ The delays table shows owner and technology; a listed owner (ticker column) with delays may miss its capacity guidance.
> - **Data center fights at the federal regulator (FERC)**. 3 FERC filings mention data centers or large loads. _Likely why:_ Utilities, grid operators and IPPs arguing over who pays for grid upgrades and whether data centers can sit behind a power plant's meter (co-location). _What it means for you:_ FERC rulings decide whether IPPs (TLN, CEG, VST) can sell power straight to data centers; adverse rulings hit those stocks (Talen and Constellation both fell when FERC rejected Talen's expanded Amazon co-location deal in Nov 2024). _Check next:_ Note the docket number and watch it; comments from PJM's market monitor are usually the toughest read.
<!-- why:end -->

## Grid interconnection queues (US grid operators)

- Active projects waiting in line: 3,904 (860.7 GW), across 5 grid operators.
- Active gas in queues: 148.5 GW (299 projects).
- Active battery in queues: 208.4 GW (1,149 projects).
- Active solar in queues: 173.5 GW (993 projects).
- Active nuclear in queues: 14.8 GW (16 projects).
- Gas share of new queue requests: 41% (last 12 months, by MW) vs 31% the year before.
- Fuel not yet disclosed for 108.2 GW of last-12-month requests (mostly MISO/PJM new cycles); shares above leave them out.
- Battery share of new queue requests: 25% (last 12 months) vs 24% the year before.
- Of projects that joined 2-5 years ago, 63% have since withdrawn, 13% are built.
- New since last run: 0 projects, 0 MW (gas 0 MW).
- Withdrawn since last run: 0 projects, 0 MW.
- Finished (now built) since last run: 0 projects, 0 MW.
- Completion dates pushed later since last run: 0 projects, 0 MW.

### What developers asked to build in the last 12 months, by fuel

| Fuel | Projects | MW | Read-across (who sells into this) |
|---|---|---|---|
| Gas | 61 | 46,295 | GEV, Siemens Energy (ENR.DE), Mitsubishi Heavy (7011.T), CAT (turbines/engines); pipelines WMB, KMI, ET; gas EQT, AR |
| Battery | 156 | 28,560 | FLNC, TSLA (Megapack), EOSE |
| Solar | 86 | 26,102 | FSLR, NXT, ARRY, SHLS |
| Solar + battery | 2 | 500 | FSLR, NXT, FLNC, TSLA |
| Wind | 30 | 8,644 | GEV, Vestas (VWS.CO), TPI |
| Nuclear | 2 | 2,657 | CEG, VST, TLN, OKLO, SMR, BWXT, CCJ |
| Other | 4 | 218 |  |
| Not disclosed | 397 | 108,244 | fuel not public yet (new MISO/PJM study cycles) |

Read it like an order book 1-3 years out: a project needs a queue spot before it orders turbines, batteries or panels. Most solar/wind requests never get built (see withdrawal line); gas and battery requests backed by utilities convert much more often.

## Data-center-linked projects in the queues

- Data-center-linked projects: 3 active or built (2.9 GW). (Name/owner mentions a data center, hyperscaler or compute company, or the request is a LOAD.)
- New data-center-linked projects since last run: 0.

| ISO | Project | Owner / entity | State | Fuel | MW | Status | Queue date | Ticker |
|---|---|---|---|---|---|---|---|---|
| ERCOT | Bullock Gas | Bullock Data Center, LLC | Texas | Gas | 1,400 | Active | 2026-06-12 |  |
| ERCOT | Liberty Thermal Energy Center | Liberty Data Center I, LLC | Texas | Gas | 1,400 | Active | 2026-06-12 |  |
| ERCOT | Giga Texas Data Center | Giga Texas Energy, LLC | Texas | Battery | 133 | Completed | 2024-08-27 |  |

## Listed companies in the queues

| Ticker | Active projects | Active MW | Gas MW | Battery MW | Built | Withdrawn | New since last run |
|---|---|---|---|---|---|---|---|
| NEE | 12 | 3,817 | 0 | 0 | 14 | 0 | 0 |
| CEG | 2 | 1,787 | 450 | 0 | 0 | 0 | 0 |
| NRG | 1 | 1,174 | 1,174 | 0 | 3 | 3 | 0 |
| WEC | 5 | 440 | 0 | 0 | 0 | 22 | 0 |
| AES | 1 | 409 | 0 | 409 | 1 | 0 | 0 |
| D | 1 | 74 | 0 | 0 | 0 | 5 | 0 |

In the queues only as finished or withdrawn projects: AEP (0 built, 2 withdrawn), BKH (0 built, 3 withdrawn), NWE (0 built, 1 withdrawn), PPL (0 built, 3 withdrawn).

Only projects filed under the company's own name show up here; many developers use project LLCs, so treat these as a floor, not a total.

## Power plants being built (EIA-860M, monthly government survey)

Latest month: October 2026 (compared with September 2026). Source: https://www.eia.gov/electricity/data/eia860m/xls/october_generator2026.xlsx

- Planned capacity in the pipeline: 288.5 GW (2,325 units); gas 69.8 GW, battery 67.3 GW, solar 122.4 GW.
- New planned units this month: 41 (5,356 MW; gas 6 MW).
- Planned units delayed 3+ months: 46 (3,220 MW).
- Switched on this month: 61 units (5,907 MW).
- Dropped from plans (cancelled or postponed indefinitely): 13 units (1,205 MW).
- Retirements postponed or cancelled this month: 0 units (0 MW), of which coal/gas/oil 0 MW.

### Biggest delays (planned start pushed 3+ months)

| Owner | Ticker | Plant | State | Technology | MW | Was | Now |
|---|---|---|---|---|---|---|---|
| Parliament Energy Holdings LLC |  | Hollow Branch Creek | TX | Solar Photovoltaic | 460 | 8/2027 | 6/2028 |
| Vesper Energy Development LLC |  | Red Hollow Renewable Energy | TX | Batteries | 300 | 10/2027 | 4/2029 |
| Vesper Energy Development LLC |  | Red Hollow Renewable Energy | TX | Solar Photovoltaic | 300 | 10/2027 | 4/2029 |
| Mallard Energy Storage, LLC |  | Mallard Energy Storage | TX | Batteries | 250 | 10/2026 | 2/2027 |
| Cattlemen Solar Park LLC |  | Cattlemen Solar Park | TX | Solar Photovoltaic | 240 | 10/2026 | 4/2027 |
| Cattlemen Solar Park II LLC |  | Cattlemen Solar II | TX | Solar Photovoltaic | 200 | 10/2026 | 4/2027 |
| Mission Clean Energy Devco LLC |  | Cumbia Energy Center | TX | Batteries | 200 | 9/2027 | 9/2030 |
| GREE bn, LLC |  | Greenwater BESS | WA | Batteries | 200 | 12/2026 | 3/2027 |
| GRS BESS Texas Seven, LLC |  | Steelhead Energy Storage | TX | Batteries | 194 | 9/2027 | 9/2028 |
| BNB Tennyson Solar LLC |  | Tennyson Solar | TX | Solar Photovoltaic | 150 | 12/2026 | 3/2027 |
| Gransolar Texas Eleven LLC |  | Vial BESS | TX | Batteries | 141 | 9/2027 | 9/2028 |
| Gransolar Texas Fifteen, LLC |  | Naduah Solar | TX | Solar Photovoltaic | 102 | 10/2027 | 10/2028 |

### Biggest new plans this month

| Owner | Ticker | Plant | State | Technology | MW | Planned start |
|---|---|---|---|---|---|---|
| Duffy Project Co LLC |  | Duffy Solar | TX | Solar Photovoltaic | 500 | 8/2028 |
| CIG DS1 Solar |  | Tierra Blanco Solar | TX | Solar Photovoltaic | 407 | 6/2027 |
| Levy Alameda, LLC |  | Potentia Viridi BESS | CA | Batteries | 400 | 12/2028 |
| RWE Americas, LLC |  | Gardner Draw Solar, LLC | TX | Solar Photovoltaic | 308 | 4/2028 |
| Northern States Power Co - Minnesota | XEL | Elk Creek Solar | WI | Solar Photovoltaic | 300 | 12/2028 |
| Mesa View Storage LLC |  | Mesa View | TX | Batteries | 250 | 8/2027 |
| RWE Americas, LLC |  | Waterloo Solar 1, LLC (TX) | TX | Solar Photovoltaic | 229 | 12/2027 |
| DTE Electric Company | DTE | Pine River Solar Park | MI | Batteries | 225 | 5/2027 |
| DTE Electric Company | DTE | Meridian Wind Park | MI | Batteries | 225 | 8/2027 |
| Interstate Power and Light Co | LNT | English Farms | IA | Batteries | 170 | 3/2028 |
| Southwestern Public Service Co | XEL | Plant X Solar | TX | Batteries | 150 | 11/2027 |
| Invenergy Services LLC |  | Dawn Harvest Solar Energy Center LLC | WI | Solar Photovoltaic | 150 | 9/2027 |

### Listed companies' build plans (EIA)

| Ticker | Planned units | Planned MW | Gas MW | Battery MW | Delayed this month (MW) |
|---|---|---|---|---|---|
| ETR | 45 | 16,587 | 14,448 | 558 | 0 |
| D | 19 | 5,354 | 1,000 | 50 | 0 |
| XEL | 18 | 3,864 | 898 | 1,170 | 0 |
| NEE | 20 | 2,444 | 0 | 0 | 0 |
| DTE | 16 | 2,360 | 0 | 902 | 0 |
| EVRG | 5 | 2,194 | 2,020 | 0 | 0 |
| AES | 26 | 1,849 | 0 | 265 | 100 |
| AEP | 6 | 1,823 | 1,823 | 0 | 0 |
| SO | 4 | 1,580 | 1,448 | 0 | 0 |
| WEC | 7 | 1,192 | 1,182 | 0 | 0 |
| PPL | 4 | 1,105 | 740 | 125 | 0 |
| CMS | 4 | 800 | 0 | 0 | 0 |
| DUK | 14 | 785 | 0 | 394 | 0 |
| PNW | 10 | 710 | 392 | 150 | 0 |
| AEE | 3 | 648 | 648 | 0 | 0 |
| LNT | 6 | 545 | 0 | 545 | 0 |
| NRG | 1 | 447 | 447 | 0 | 0 |
| OTTR | 2 | 345 | 0 | 0 | 50 |
| BKH | 10 | 270 | 220 | 50 | 0 |
| VST | 2 | 266 | 0 | 43 | 0 |
| NWE | 4 | 39 | 32 | 0 | 0 |
| FE | 2 | 20 | 0 | 0 | 0 |
| ORA | 1 | 14 | 0 | 0 | 0 |

## SEC filings: power deals naming data centers (8-K / 6-K, last 8 days)

- SEC power-deal filings this week: 5 companies.

| Company | Ticker | Form | Filed | Mentions | Link |
|---|---|---|---|---|---|
| Applied Digital Corp. | APLD | 8-K | 2026-12-14 | behind-the-meter data center; electric service agreement data center; power purchase agreement data center | [filing](https://www.sec.gov/Archives/edgar/data/1144879/000149315226056589/ex4-1.htm) |
| Launch Two Acquisition Corp. | LPBB | 8-K | 2026-12-14 | behind-the-meter data center | [filing](https://www.sec.gov/Archives/edgar/data/2023676/000121390026129379/ea031542201ex99-1.htm) |
| Burtech Acquisition Corp II | BRKH | 8-K | 2026-12-10 | behind-the-meter data center; power purchase agreement data center | [filing](https://www.sec.gov/Archives/edgar/data/2098707/000121390026128442/ea031464201ex99-1.htm) |
| LOUISVILLE GAS & ELECTRIC CO /KY/ | PPL | 8-K | 2026-12-10 | large load data center | [filing](https://www.sec.gov/Archives/edgar/data/60549/000006054926000004/lge-20261210.htm) |
| HALLADOR ENERGY CO | HNRG | 8-K | 2026-12-08 | interconnection agreement data center | [filing](https://www.sec.gov/Archives/edgar/data/788965/000162828026077808/hnrgtcgfidannouncementpr-f.htm) |

## FERC filings mentioning data centers or large loads (last 8 days)

- FERC filings mentioning data centers or large loads this week: 3.

| Notice date | Docket | Filed by | Ticker | What | Link |
|---|---|---|---|---|---|
| 2026-12-14 | Docket No. CP27-32-000 | Columbia Gas Transmission, LLC | TRP | Columbia Gas Transmission, LLC; Notice of Application and Establishing Intervention Deadline | [notice](https://www.federalregister.gov/documents/2026/12/14/2026-25356/columbia-gas-transmission-llc-notice-of-application-and-establishing-intervention-deadline) |
| 2026-12-11 | Docket Nos. RR27-1-000, RD27-3-000 |  |  | Notice of Staff Attendance at North American Electric Reliability Corporation Virtual Technical Conference | [notice](https://www.federalregister.gov/documents/2026/12/11/2026-25207/notice-of-staff-attendance-at-north-american-electric-reliability-corporation-virtual-technical) |
| 2026-12-10 | Docket No. CP26-581-000 | Natural Gas Pipeline Company of America, LLC | KMI | Natural Gas Pipeline Company of America, LLC; Notice of Schedule for the Preparation of an Environmental Assessment for the Proposed Amarillo Expansion Project | [notice](https://www.federalregister.gov/documents/2026/12/10/2026-25085/natural-gas-pipeline-company-of-america-llc-notice-of-schedule-for-the-preparation-of-an) |

## Run status

14 steps worked, 2 failed.
- NYISO queue: RuntimeError: GET https://www.nyiso.com/documents/20142/1407078/NYISO-Interconnection-Queue.xlsx failed: <Response [202]>
- ISONE queue: ConnectTimeout: HTTPSConnectionPool(host='irtt.iso-ne.com', port=443): Max retries exceeded with url: /reports/external (Caused by ConnectTimeoutError(<HTTPSConnection(host='ir
- ERCOT queue: 1959 projects
- PJM queue: 9263 projects
- MISO queue: 4125 projects
- SPP queue: 3082 projects
- CAISO queue: 2278 projects
- CAISO fuel labels not sorted: {'Steam Turbine Steam Turbine   Geothermal': 34, 'Steam Turbine Steam Turbine   Biofuel': 13, 'Hydro Hydro   Water': 12, 'Steam Turbine + Steam Turbine Steam Tu
- ERCOT fuel labels not sorted: {'Other - Other Other Other': 4, 'Fuel Oil - Other Fuel Oil Other': 3, 'Hydrogen - Other Hydrogen Other': 1, 'Water - Other Water Other': 1}
- MISO fuel labels not sorted: {'Hydro Hydroelectric': 5, 'Waste Heat Recovery Co-gen': 4, 'Diesel Piston (Engine), Internal Combustion (Diesel)': 3, 'Waste Heat Recovery Combined-Cycle – Ste
- PJM fuel labels not sorted: {'Hydro': 95, 'Biomass': 54, 'Oil': 52, 'Other': 27}
- SPP fuel labels not sorted: {'Thermal': 36, 'Thermal - Steam': 10, 'Hydro': 10, 'Thermal - CTG': 9}
- EIA-860M: October 2026 vs September 2026
- FERC notices 'data center': 2 entries
- FERC notices 'large load': 1 entries
- FERC notices 'co-located load': 0 entries

Sources: ERCOT, PJM, MISO, SPP, CAISO, NYISO and ISO-NE interconnection queues (via the open-source gridstatus library); US EIA Form 860M; SEC EDGAR full-text search; FERC notices in the Federal Register.
