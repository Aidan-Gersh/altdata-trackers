# Job posting teardown: 2026-12-17

What companies are hiring people to DO, read from the full text of every open job posting (11,432 postings at 67 listed companies). Themes, spikes, product names the SEC filings don't mention, open top seats, pulled roles.

<!-- why:start -->
> **Why it matters** (what the flags below usually mean, the likely reasons, and what each one means for you. Rule-based and free; edit `why.yaml` to change it.)
>
> **How this data works:** Job ads are the one place companies describe their plans in detail before they tell investors: to hire, they must say what the person will DO. A wave of "collections" or "loss mitigation" roles is a lender bracing for credit losses; "CAPA" and "warning letter" mean an FDA problem being fixed; "S/4HANA cutover" means an ERP go-live (a classic cause of missed quarters); "transition services agreement" means a spin-off or sale is being prepared; a product name with a version number that the 10-K doesn't mention is often an unannounced launch. Postings are cheap to put up and pull down, so one week is a lead and 3+ weeks is a signal.
>
> - **Collections / credit-loss hiring spike** (ENVA). _Likely why:_ (1) delinquencies are rising and the lender is staffing up to work bad loans (most common for consumer lenders and BNPL); (2) loan growth: more loans need more servicing even at flat loss rates; (3) bringing outsourced collections in-house (a cost move, not a credit one). _What it means for you:_ Short lead for lenders and fintechs: hiring leads reported charge-offs by roughly 1-2 quarters. For a restructuring lens, it is an early stress read on that borrower base. _Check next:_ Compare with loan growth in the last 10-Q and the monthly master-trust (ABS) delinquency data if it has one.
> - **Restructuring / cost-cutting hiring** (CLOV). _Likely why:_ (1) a cost program already planned but not yet announced; (2) a turnaround team after a miss; (3) lender reporting / 13-week cash flow roles = liquidity is tight (restructuring tell). _What it means for you:_ Mixed for a short (cost cuts can lift margins); a clear lead for restructuring if the ads mention liquidity, covenants or lenders. _Check next:_ Read the example sentence; liquidity/lender words matter more than generic "transformation".
> - **Quality / FDA remediation hiring** (RKLB, HIMS, SEZL, SOFI, S +2 more). _Likely why:_ (1) an FDA inspection (Form 483) or warning letter being fixed; (2) a recall clean-up; (3) normal growth of a quality team at a scaling device maker. _What it means for you:_ Short lead for medtech: remediation costs margin, slows launches and sometimes halts shipments. _Check next:_ Search FDA warning letters and data/device_complaints/ for the company; look for "483" or "warning letter" in the example.
> - **Investigation / regulator hiring** (RXRX, SEZL, SOFI, HIMS, ESTC +1 more). _Likely why:_ (1) a live government investigation; (2) a consent order being complied with; (3) normal compliance build-out at a bank or fintech. _What it means for you:_ Short lead if not disclosed; check the 10-K legal note. _Check next:_ data/lawsuits/ and the 10-K "Legal proceedings" note.
> - **CFO / controller / GC seat open** (ABNB, AFRM, CLOV, CRWV, GTLB +10 more). _Likely why:_ (1) normal turnover or growth (a divisional controller is routine); (2) a planned exit not yet announced; (3) someone left in a hurry (an "interim" title is the tell). _What it means for you:_ Short lead only for top seats (CFO, CAO, GC) not yet announced; the backtest showed CFO exits matter most with other red flags. _Check next:_ Check the last 8-K item 5.02 and data/exits/. Group, divisional and plant controllers are noise.
> - **Your watch word in job ads** (COCO). _Likely why:_ The posting describes work on that product, market or problem. _What it means for you:_ What they hire for on your thesis variable tells you what management is actually working on. _Check next:_ Track the count weekly in data/jobs_teardown/ (watch words line).
> - _...and 2 more signal types; see why.yaml._
<!-- why:end -->

## Your names

**PODD**
- PODD: job board didn't load this week (Workday answered 429). For Workday sites blocked from GitHub, run `python jobs_teardown.py --only PODD` on your Mac.

**COCO**
- COCO: 14 open postings on greenhouse (14 with full text); first snapshot.
- Themes: New plant / capacity build 2 (14% vs typical 1%); Pricing / revenue management 2 (14% vs typical 1%); ERP / systems cutover 1 (7% vs typical 0%); Quality / FDA remediation 1 (7% vs typical 4%); Investigations / regulators 1 (7% vs typical 5%)
  - New plant / capacity build, e.g. *Director, Product Strategy and Innovation*: "...r; represent product intent at Design Lock and through scale-up and launch. Partner with Regulatory and Quality to kee..."
  - Pricing / revenue management, e.g. *Director, Sales Commercialization*: "...with Category Management, Marketing, Sales Operations, Revenue Management, Inventory Management, and DSD leadership to ensure co..."
  - ERP / systems cutover, e.g. *Director, Data Engineering & Integrations*: "...chain modules using standard connectors; SAP HANA and S/4HANA data models. • Databases & Scripting: Strong foundatio..."
  - Quality / FDA remediation, e.g. *Quality Manager*: "...gation and effective corrective and preventive action (CAPA). The role combines hands-on factory engagement, disci..."
- Watch words: coconut 14, Costco 1, pricing 1, margin 1, supply 6
  - "coconut" in *Brand Manager, Vita Coco*: "Brand Manager, Vita Coco . Vita Coco is the leading coconut water brand in the world, built on a simple idea: bring b..."
  - "Costco" in *Senior Manager, Strategic Accounts (Costco East & Canada)*: "Senior Manager, Strategic Accounts (Costco East & Canada) . Vita Coco is the leading coconut water brand in the worl..."
  - "pricing" in *Head of Retail Sales Germany m/w/d*: "...nce and Petrol customers. Negotiate annual agreements, pricing and promotional plans. Drive distribution, visibility..."
  - "margin" in *Director, Product Strategy and Innovation*: "...ring strategic fit, consumer proposition, feasibility, margin, complexity, and speed to shelf. Provide clear decisio..."
  - "supply" in *Director, Data Engineering & Integrations*: "...AP: SAP ECC data extraction across finance, sales, and supply chain modules using standard connectors; SAP HANA and..."
- Watch words in no posting: private label, Copra, Philippines, Indonesia, Sri Lanka, Treats, Walmart, freight, procurement

## Theme spikes (hiring far above normal for a theme)

| Ticker | Theme | Postings | Share | Normal | Compared with | Example posting | What it says |
|---|---|---|---|---|---|---|---|
| [RKLB](https://finance.yahoo.com/quote/RKLB) | Quality / FDA remediation | 567 of 567 | 100% | 4% | typical company | Account Manager I | ...Initiate Corrective Action and stop the process when a nonconformance is identified YOU’LL BRING THESE QUALIFICATIONS Bache... |
| [RXRX](https://finance.yahoo.com/quote/RXRX) | Investigations / regulators | 28 of 28 | 100% | 5% | typical company | Associate Director, Clinical Supply Chain | .... Recursion is advancing a portfolio of differentiated investigational medicines across its wholly owned and partnered pipe... |
| [SEZL](https://finance.yahoo.com/quote/SEZL) | Investigations / regulators | 62 of 162 | 38% | 5% | typical company | Data Engineer II, Credit Reporting | ...debug SQL and Python workflows, and carry issues from investigation through verified resolution. You will partner with Cus... |
| [KIND](https://finance.yahoo.com/quote/KIND) | Pricing / revenue management | 6 of 26 | 23% | 1% | typical company | Designer, Search | ...mfortable around revenue. You've worked beside ads and monetization teams and can design paid placements that feel like he... |
| [APP](https://finance.yahoo.com/quote/APP) | Pricing / revenue management | 8 of 36 | 22% | 1% | typical company | Analyst, Business Development | ...support company growth on both User Acquisition and Ad Monetization in Japan. Collaborate directly with mobile game & app... |
| [DUOL](https://finance.yahoo.com/quote/DUOL) | Pricing / revenue management | 13 of 60 | 22% | 1% | typical company | General Manager, India | ...e measured on Duolingo's core metrics: user growth and monetization. Like most leaders at Duolingo, you'll work in a matri... |
| [HIMS](https://finance.yahoo.com/quote/HIMS) | New plant / capacity build | 27 of 141 | 19% | 1% | typical company | Manager, Sterile Operations (Night Shift) | ...execution - Work with R&D Teams on the development and scale-up of new compounded sterile preparations - Follow all sa... |
| [NBIS](https://finance.yahoo.com/quote/NBIS) | New plant / capacity build | 58 of 324 | 18% | 1% | typical company | Associate Data Center Technician | ...the data center. Perform installation, upgrades, and decommissioning of IT hardware in accordance with operational requirem... |
| [PTON](https://finance.yahoo.com/quote/PTON) | New product launch | 8 of 47 | 17% | 0% | typical company | Dimensional & Metrology Engineer III | ...ns on prototypes to resolve field failures and improve NPI success Partner with Supplier Quality and Hardware tea... |
| [LMND](https://finance.yahoo.com/quote/LMND) | Pricing / revenue management | 9 of 53 | 17% | 1% | typical company | Senior Growth Product Manager | ...o launch, focusing on user acquisition, retention, and monetization - Understand customer behavior and pain points, levera... |
| [HIMS](https://finance.yahoo.com/quote/HIMS) | Quality / FDA remediation | 27 of 141 | 19% | 4% | typical company | Learning Lead, Pharmacy (Nights) | ...velopment across assigned operational areas. • Conduct remediation and retraining sessions as needed to address performan... |
| [LIF](https://finance.yahoo.com/quote/LIF) | Pricing / revenue management | 6 of 40 | 15% | 1% | typical company | Senior Director, Product, Ads | ...disciplined build, buy, and partner decisions. Balance monetization with member trust: define guardrails for frequency, lo... |
| [SEZL](https://finance.yahoo.com/quote/SEZL) | Quality / FDA remediation | 29 of 162 | 18% | 4% | typical company | Principal Infrastructure Engineer | ...t, including hands-on incident response and postmortem remediation. Willingness to participate in an on-call rotation and... |
| [SPT](https://finance.yahoo.com/quote/SPT) | New country / market entry | 3 of 24 | 12% | 0% | typical company | Account Executive, Enterprise | ...our customers and where we can expand our offerings by expansion into new business units or increasing utilization of our pl... |
| [ROKU](https://finance.yahoo.com/quote/ROKU) | Pricing / revenue management | 12 of 90 | 13% | 1% | typical company | Analyst, Inventory Enablement and Optimization | ...rous data analysis, and modern tooling to optimize the monetization of advertising inventory and unlock actionable insight... |
| [ENVA](https://finance.yahoo.com/quote/ENVA) | Collections / credit losses | 4 of 33 | 12% | 0% | typical company | Contact Center Team Lead - Outbound Collections (Hybrid) | ...primary responsibility is to mentor and coach Outbound Collections Representatives to ensure success and a positive customer experience.... |
| [CRWV](https://finance.yahoo.com/quote/CRWV) | New plant / capacity build | 38 of 330 | 12% | 1% | typical company | Account Executive - Greenfield | Account Executive - Greenfield . CoreWeave is The Essential Cloud for AI™. Built for pioneers by pioneers, CoreWeave del... |
| [SOFI](https://finance.yahoo.com/quote/SOFI) | Investigations / regulators | 10 of 64 | 16% | 5% | typical company | Fraud and Disputes Member Treatment & Operations Lead | ...impacts of fraud controls, decisioning, restrictions, investigations, and resolution processes. Strong executive communicat... |
| [HIMS](https://finance.yahoo.com/quote/HIMS) | Investigations / regulators | 22 of 141 | 16% | 5% | typical company | Manager, Technical Services | ...Director, Technical Services, and support any related investigations. Cleaning Validation - Execute the site's cleaning val... |
| [ABNB](https://finance.yahoo.com/quote/ABNB) | New country / market entry | 18 of 176 | 10% | 0% | typical company | Account Executive (Hotels) | ...els team is a fun, fast-growing group leading Airbnb’s expansion into the hotel sector. Operating with an entrepreneurial sp... |
| [SOFI](https://finance.yahoo.com/quote/SOFI) | Quality / FDA remediation | 9 of 64 | 14% | 4% | typical company | Fraud and Disputes Member Treatment & Operations Lead | ...mber messaging, escalation pathways, and post-incident remediation. Lead Cross-Functional Treatment Design (20%): Partner... |
| [ROKU](https://finance.yahoo.com/quote/ROKU) | New product launch | 9 of 90 | 10% | 0% | typical company | Client Associate | ...ver deals to clients for Private Marketplace deals Own launch readiness by building launch cases, verifying flight accuracy, m... |
| [ESTC](https://finance.yahoo.com/quote/ESTC) | Investigations / regulators | 46 of 310 | 15% | 5% | typical company | Consulting Architect - Security (EMEA / Public Sector eligible )  | ...ows: AI assistants, automated triage, and agent-driven investigation Experience as a Tier-2/Tier-3 SOC Analyst, Threat Hunt... |
| [COIN](https://finance.yahoo.com/quote/COIN) | Investigations / regulators | 32 of 225 | 14% | 5% | typical company | Broker Dealer Operations, Senior Associate | ...ex operational issues across multiple systems, driving investigation, escalation, remediation, and closure without relying... |
| [S](https://finance.yahoo.com/quote/S) | Quality / FDA remediation | 22 of 174 | 13% | 4% | typical company | Director, Customer Experience, Partner Program | ...ecurring service failures addressed through measurable remediation; and better customer experience without unnecessary ex... |
| [NET](https://finance.yahoo.com/quote/NET) | Quality / FDA remediation | 70 of 557 | 13% | 4% | typical company | Cloudforce One REACT Analyst | ...at intelligence to enable expedited threat hunting and remediation. Members of Cloudforce One are at the helm of using a... |
| [RDDT](https://finance.yahoo.com/quote/RDDT) | Pricing / revenue management | 17 of 180 | 9% | 1% | typical company | Front End Software Engineer, Consumer Engineering | ...ation, Notifications, Social Sharing, SEO, Onboarding. Monetization & Conversion: Paid User Acquisition, Conversion Funnel... |
| [ACHR](https://finance.yahoo.com/quote/ACHR) | New plant / capacity build | 7 of 78 | 9% | 1% | typical company | Battery Test Technician - Electrical/BMS | ...nce of battery test equipment Support installation and commissioning of new cyclers, chambers, vibration tables in Archer’s... |
| [NU](https://finance.yahoo.com/quote/NU) | Quality / FDA remediation | 11 of 91 | 12% | 4% | typical company | Senior Legal Counsel, Privacy, AI & Consumer Protection  | ...safeguards; and coordinate privacy incident response, remediation, documentation, and regulatory readiness. Partner with... |
| [CLOV](https://finance.yahoo.com/quote/CLOV) | Restructuring / cost cutting | 5 of 52 | 10% | 1% | typical company | Lead Medical Director, Utilization Management | ...es with sound clinical judgment and within established turnaround expectations. Ensure clinical decisions are consistent... |

## Names in job ads that the SEC filings don't mention

Product-like names (version numbers, (R)/TM, CamelCase, "Project X") in 2+ postings that are NOT in the company's latest 10-K/10-Q text. Many are internal tools or ordinary trademarks; the ones that read like an unannounced product, market or partner are the leads.

None this week (or the SEC site didn't load).

## Open top seats (CFO, controller, GC, quality head, interim roles)

| Ticker | Seat | Postings | Location | First seen |
|---|---|---|---|---|
| [ABNB](https://finance.yahoo.com/quote/ABNB) | [Legal Intern, General Counsel](https://careers.airbnb.com/positions/8431597?gh_jid=8431597) | 1 | United States | 2026-12-17 |
| [AFRM](https://finance.yahoo.com/quote/AFRM) | [Internal Auditor I, Early Career](https://job-boards.greenhouse.io/affirm/jobs/8206173003) | 1 | New York, New York, United States | 2026-12-17 |
| [AFRM](https://finance.yahoo.com/quote/AFRM) | [Vice President, Deputy General Counsel, Product, Regulatory & Litigation](https://job-boards.greenhouse.io/affirm/jobs/8194342003) | 1 | Remote US | 2026-12-17 |
| [ASAN](https://finance.yahoo.com/quote/ASAN) | [Internal Audit Manager](https://www.asana.com/jobs/apply/8465352?gh_jid=8465352) | 1 | San Francisco | 2026-12-17 |
| [CLOV](https://finance.yahoo.com/quote/CLOV) | [Associate General Counsel, SEC & Corporate Governance](https://job-boards.greenhouse.io/cloverhealth/jobs/8406330) | 1 | Remote - USA | 2026-12-17 |
| [COIN](https://finance.yahoo.com/quote/COIN) | [Internal Audit Intern](https://www.coinbase.com/careers/positions/8175432?gh_jid=8175432) | 1 | Hybrid - New York, NY | 2026-12-17 |
| [COIN](https://finance.yahoo.com/quote/COIN) | [Internal Audit Senior Associate, Operations & Compliance](https://www.coinbase.com/careers/positions/8114684?gh_jid=8114684) | 1 | Remote - USA | 2026-12-17 |
| [CRWV](https://finance.yahoo.com/quote/CRWV) | [Associate General Counsel, Product Regulatory](https://coreweave.com/careers/job?4708357006&board=coreweave&gh_jid=4708357006) | 1 | Livingston, NJ / New York, NY / Sunnyvale, CA / Bellevue, WA / Washington, D.C. / Dallas, TX | 2026-12-17 |
| [CRWV](https://finance.yahoo.com/quote/CRWV) | [Chief of Staff to the CFO](https://coreweave.com/careers/job?4629535006&board=coreweave&gh_jid=4629535006) | 1 | Sunnyvale, CA | 2026-12-17 |
| [CRWV](https://finance.yahoo.com/quote/CRWV) | [Director & Managing Associate General Counsel, Capital Markets](https://coreweave.com/careers/job?4733527006&board=coreweave&gh_jid=4733527006) | 1 | New York, NY | 2026-12-17 |
| [CRWV](https://finance.yahoo.com/quote/CRWV) | [Vice President & Deputy General Counsel, Energy](https://coreweave.com/careers/job?4727427006&board=coreweave&gh_jid=4727427006) | 1 | Livingston, NJ / New York, NY / Sunnyvale, CA / San Francisco, CA / Bellevue, WA | 2026-12-17 |
| [CVNA](https://finance.yahoo.com/quote/CVNA) | [Senior Auditor, Internal Audit](https://www.carvana.com/careers/apply?gh_jid=8474764) | 1 | Tempe, AZ | 2026-12-17 |
| [DASH](https://finance.yahoo.com/quote/DASH) | [Senior Director, Internal Audit](https://job-boards.greenhouse.io/doordashusa/jobs/7406475) | 1 | San Francisco, CA; Seattle, WA; Los Angeles, CA; New York, NY | 2026-12-17 |
| [DBX](https://finance.yahoo.com/quote/DBX) | [Finance Transformation Project Manager, FP&A, Record to Report & Internal Audit](https://jobs.dropbox.com/listing/8381092?gh_jid=8381092) | 2 | Remote - US: Select locations | 2026-12-17 |
| [DOCS](https://finance.yahoo.com/quote/DOCS) | [Internal Auditor](https://job-boards.greenhouse.io/doximity/jobs/8439586) | 1 | San Francisco, CA or Remote (U.S.) | 2026-12-17 |
| [GTLB](https://finance.yahoo.com/quote/GTLB) | [Executive Assistant, Office of the CFO](https://job-boards.greenhouse.io/gitlab/jobs/8928552002) | 1 | Remote, United States | 2026-12-17 |
| [HOOD](https://finance.yahoo.com/quote/HOOD) | [Assistant General Counsel, Canada](https://boards.greenhouse.io/robinhood/jobs/8093267?t=gh_src=&gh_jid=8093267) | 1 | Toronto, Canada | 2026-12-17 |
| [HOOD](https://finance.yahoo.com/quote/HOOD) | [Assistant General Counsel, Derivatives](https://boards.greenhouse.io/robinhood/jobs/7997547?t=gh_src=&gh_jid=7997547) | 1 | Menlo Park, CA; New York, NY; Washington, DC | 2026-12-17 |
| [HOOD](https://finance.yahoo.com/quote/HOOD) | [Director and Associate General Counsel, Banking and Credit Cards](https://boards.greenhouse.io/robinhood/jobs/8379461?t=gh_src=&gh_jid=8379461) | 1 | Menlo Park, CA; New York, NY; Washington, DC | 2026-12-17 |
| [HOOD](https://finance.yahoo.com/quote/HOOD) | [Internal Audit Intern (Summer 2027)](https://boards.greenhouse.io/robinhood/jobs/8412547?t=gh_src=&gh_jid=8412547) | 1 | Chicago, IL; Menlo Park, CA | 2026-12-17 |
| [HOOD](https://finance.yahoo.com/quote/HOOD) | [Internal Audit Manager](https://boards.greenhouse.io/robinhood/jobs/8402673?t=gh_src=&gh_jid=8402673) | 1 | Luxembourg, Luxembourg (Bitstamp) | 2026-12-17 |
| [LMND](https://finance.yahoo.com/quote/LMND) | [Associate General Counsel, Securities & Corporate Legal](https://jobs.ashbyhq.com/Lemonade/486bead9-04c4-4bb3-81b6-17fabfc5f52a) | 1 | NYC | 2026-12-17 |
| [MDB](https://finance.yahoo.com/quote/MDB) | [VP, Corporate Controller](https://www.mongodb.com/careers/job/?gh_jid=8256571) | 1 | Palo Alto; San Francisco | 2026-12-17 |
| [NET](https://finance.yahoo.com/quote/NET) | [Internal Audit Manager](https://boards.greenhouse.io/cloudflare/jobs/8359926?gh_jid=8359926) | 1 | Hybrid | 2026-12-17 |
| [NU](https://finance.yahoo.com/quote/NU) | [Internal Audit Senior Specialist](https://jobs.ashbyhq.com/nubank/3cd09792-96e2-4769-997e-ec0687565f9a) | 2 | Zurich | 2026-12-17 |
| [NU](https://finance.yahoo.com/quote/NU) | [CFO of NuColombia](https://jobs.ashbyhq.com/nubank/8aa0d342-de4d-4d09-b4fa-1e4897738670) | 1 | Bogota | 2026-12-17 |
| [OKTA](https://finance.yahoo.com/quote/OKTA) | [Internal Audit Manager](https://www.okta.com/company/careers/job-listing/?gh_jid=8484338) | 1 | Bengaluru | 2026-12-17 |
| [OKTA](https://finance.yahoo.com/quote/OKTA) | [Vice President, Associate General Counsel and Chief Compliance Officer](https://www.okta.com/company/careers/job-listing/?gh_jid=8463935) | 1 | San Francisco, CA, United States | 2026-12-17 |
| [OSCR](https://finance.yahoo.com/quote/OSCR) | [Internal Audit Lead](https://oscarhealth.com/careers/jobs?gh_jid=8417400) | 1 | New York, New York, United States | 2026-12-17 |
| [PATH](https://finance.yahoo.com/quote/PATH) | [Strategic Engagement Executive, Office of CFO](https://jobs.ashbyhq.com/uipath/f000969a-ec2c-4209-b55c-536d133dd0c3) | 1 | Remote-Texas | 2026-12-17 |
| [PATH](https://finance.yahoo.com/quote/PATH) | [Principal Finance Process Expert – Office of the CFO](https://jobs.ashbyhq.com/uipath/346e2eed-8251-4d66-96eb-32c7c0cb731b) | 1 | Bangalore | 2026-12-17 |
| [PAYO](https://finance.yahoo.com/quote/PAYO) | [Treasurer, PAYO Digital Bank](https://www.payoneer.com/careers/position/8210294/?gh_jid=8210294) | 1 | New York, US | 2026-12-17 |
| [RDDT](https://finance.yahoo.com/quote/RDDT) | [Associate General Counsel, Ads Product](https://job-boards.greenhouse.io/reddit/jobs/8148089) | 1 | Remote - United States | 2026-12-17 |
| [RDDT](https://finance.yahoo.com/quote/RDDT) | [Associate General Counsel, Tech Transactions](https://job-boards.greenhouse.io/reddit/jobs/8473292) | 1 | Remote - United States | 2026-12-17 |
| [ROKU](https://finance.yahoo.com/quote/ROKU) | [Assistant General Counsel, Business & Legal Affairs - Content Distribution and Acquisition](https://www.weareroku.com/jobs/8352981?gh_jid=8352981) | 2 | Santa Monica, California | 2026-12-17 |
| [SNOW](https://finance.yahoo.com/quote/SNOW) | [Industry Principal, Office of the CFO (Regulated Industries)](https://jobs.ashbyhq.com/snowflake/8c7f0983-2a21-47b5-8c40-74dba33368cd) | 1 | US-MA-Remote | 2026-12-17 |
| [SOFI](https://finance.yahoo.com/quote/SOFI) | [Staff Internal Auditor](https://sofi.com/careers/job/8220063003?gh_jid=8220063003) | 1 | CA - San Francisco; NY - New York City | 2026-12-17 |
| [TWLO](https://finance.yahoo.com/quote/TWLO) | [Senior Internal Auditor](https://job-boards.greenhouse.io/twilio/jobs/8256912) | 2 | Remote - Canada | 2026-12-17 |
| [CHYM](https://finance.yahoo.com/quote/CHYM) | [Senior Manager, Investor Relations](https://boards.greenhouse.io/chime/jobs/8609153002?gh_jid=8609153002) | 1 | San Francisco, CA, USA | 2026-12-17 |
| [DDOG](https://finance.yahoo.com/quote/DDOG) | [VP, Investor Relations](https://careers.datadoghq.com/detail/8243782/?gh_jid=8243782) | 1 | New York, New York, USA | 2026-12-17 |

## Pulled postings (freezes and cancelled projects)

Nothing big pulled (or this is the first run; pulled roles show from next week).

## What the typical company is hiring for

| Theme | Typical share of postings | Companies with any | Most |
|---|---|---|---|
| Restructuring / cost cutting | 1.4% | 47 | CLOV 10% |
| Collections / credit losses | 0.0% | 22 | ENVA 12% |
| Quality / FDA remediation | 3.9% | 54 | RKLB 100% |
| Accounting controls / restatement fixes | 0.0% | 19 | CRWV 5% |
| ERP / systems cutover | 0.3% | 32 | COCO 7% |
| M&A integration | 0.0% | 13 | LIF 2% |
| Separation / spin-off prep | 0.0% | 8 | NBIS 2% |
| New product launch | 0.0% | 30 | PTON 17% |
| New plant / capacity build | 0.7% | 38 | HIMS 19% |
| New country / market entry | 0.0% | 23 | SPT 12% |
| Pricing / revenue management | 0.9% | 45 | KIND 23% |
| Investigations / regulators | 5.0% | 58 | RXRX 100% |
| Wind-down / exits | 0.0% | 13 | NBIS 6% |
| AI build-out | 18.7% | 59 | COIN 100% |

## Run status

67 companies read, 39 didn't load. SEC filings compared for 0 companies.

Didn't load (fix the board word in jobs_teardown.yaml, or delete the line): ALHC (no public Greenhouse/Lever/Ashby board under alignmenthealth); ASTS (no public Greenhouse/Lever/Ashby board under ast-science); BBNX (no public Greenhouse/Lever/Ashby board under betabionics/beta-bionics); BIRD (no public Greenhouse/Lever/Ashby board under allbirds); BLSH (no public Greenhouse/Lever/Ashby board under bullish); BMBL (no public Greenhouse/Lever/Ashby board under bumble); BRCC (no public Greenhouse/Lever/Ashby board under blackriflecoffee/brcc); BROS (no public Greenhouse/Lever/Ashby board under dutchbros/dutchbroscoffee); CAVA (no public Greenhouse/Lever/Ashby board under cava); CELH (no public Greenhouse/Lever/Ashby board under celsius/celsiusholdings); CFLT (no public Greenhouse/Lever/Ashby board under confluent); CHWY (Workday answered 429); DLO (no public Greenhouse/Lever/Ashby board under dlocal); DOCN (no public Greenhouse/Lever/Ashby board under digitalocean); DXCM (Workday answered 429); ETOR (no public Greenhouse/Lever/Ashby board under etoro); ETSY (no public Greenhouse/Lever/Ashby board under etsy); FIGS (no public Greenhouse/Lever/Ashby board under figs/wearfigs); FRSH (no public Greenhouse/Lever/Ashby board under freshworks); GRND (no public Greenhouse/Lever/Ashby board under grindr); JOBY (no public Greenhouse/Lever/Ashby board under jobyaviation/joby); KLAR (no public Greenhouse/Lever/Ashby board under klarna); LC (no public Greenhouse/Lever/Ashby board under lendingclub); LUNR (no public Greenhouse/Lever/Ashby board under intuitivemachines); MQ (no public Greenhouse/Lever/Ashby board under marqeta); OPEN (no public Greenhouse/Lever/Ashby board under opendoor); OTLY (no public Greenhouse/Lever/Ashby board under oatly); PODD (Workday answered 429); PRVA (no public Greenhouse/Lever/Ashby board under privia); QS (no public Greenhouse/Lever/Ashby board under quantumscape); RELY (no public Greenhouse/Lever/Ashby board under remitly); RIVN (no public Greenhouse/Lever/Ashby board under rivian); ROOT (no public Greenhouse/Lever/Ashby board under root/rootinsurance); SPOT (no public Greenhouse/Lever/Ashby board under spotify); TDOC (no public Greenhouse/Lever/Ashby board under teladoc); TEM (no public Greenhouse/Lever/Ashby board under tempus); TNDM (Workday answered 429); U (no public Greenhouse/Lever/Ashby board under unity/unity3d); WRBY (no public Greenhouse/Lever/Ashby board under warbyparker)

Sources: public Greenhouse, Lever, Ashby and Workday job-board feeds; SEC EDGAR filings. Phrase lists and companies: jobs_teardown.yaml. Guide: JOBS_TEARDOWN.md.
