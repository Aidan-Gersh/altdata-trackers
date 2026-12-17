# Job posting teardown: 2026-12-17

What companies are hiring people to DO, read from the full text of every open job posting (11,434 postings at 67 listed companies). Themes, spikes, product names the SEC filings don't mention, open top seats, pulled roles.

<!-- why:start -->
> **Why it matters** (what the flags below usually mean, the likely reasons, and what each one means for you. Rule-based and free; edit `why.yaml` to change it.)
>
> **How this data works:** Job ads are the one place companies describe their plans in detail before they tell investors: to hire, they must say what the person will DO. A wave of "collections" or "loss mitigation" roles is a lender bracing for credit losses; "CAPA" and "warning letter" mean an FDA problem being fixed; "S/4HANA cutover" means an ERP go-live (a classic cause of missed quarters); "transition services agreement" means a spin-off or sale is being prepared; a product name with a version number that the 10-K doesn't mention is often an unannounced launch. Postings are cheap to put up and pull down, so one week is a lead and 3+ weeks is a signal.
>
> - **Collections / credit-loss hiring spike** (ENVA). _Likely why:_ (1) delinquencies are rising and the lender is staffing up to work bad loans (most common for consumer lenders and BNPL); (2) loan growth: more loans need more servicing even at flat loss rates; (3) bringing outsourced collections in-house (a cost move, not a credit one). _What it means for you:_ Short lead for lenders and fintechs: hiring leads reported charge-offs by roughly 1-2 quarters. For a restructuring lens, it is an early stress read on that borrower base. _Check next:_ Compare with loan growth in the last 10-Q and the monthly master-trust (ABS) delinquency data if it has one.
> - **Restructuring / cost-cutting hiring** (CLOV). _Likely why:_ (1) a cost program already planned but not yet announced; (2) a turnaround team after a miss; (3) lender reporting / 13-week cash flow roles = liquidity is tight (restructuring tell). _What it means for you:_ Mixed for a short (cost cuts can lift margins); a clear lead for restructuring if the ads mention liquidity, covenants or lenders. _Check next:_ Read the example sentence; liquidity/lender words matter more than generic "transformation".
> - **Quality / FDA remediation hiring** (HIMS, SEZL, SOFI, S, NET +1 more). _Likely why:_ (1) an FDA inspection (Form 483) or warning letter being fixed; (2) a recall clean-up; (3) normal growth of a quality team at a scaling device maker. _What it means for you:_ Short lead for medtech: remediation costs margin, slows launches and sometimes halts shipments. _Check next:_ Search FDA warning letters and data/device_complaints/ for the company; look for "483" or "warning letter" in the example.
> - **CFO / controller / GC seat open** (ABNB, AFRM, CLOV, CRWV, GTLB +10 more). _Likely why:_ (1) normal turnover or growth (a divisional controller is routine); (2) a planned exit not yet announced; (3) someone left in a hurry (an "interim" title is the tell). _What it means for you:_ Short lead only for top seats (CFO, CAO, GC) not yet announced; the backtest showed CFO exits matter most with other red flags. _Check next:_ Check the last 8-K item 5.02 and data/exits/. Group, divisional and plant controllers are noise.
> - **Product name not in SEC filings** (HOOD, DASH, NU, CVNA, NET +15 more). _Likely why:_ (1) an internal tool or system name (most common, ignore); (2) an ordinary brand too small for the 10-K; (3) an unannounced product, model, market or partner (the lead). _What it means for you:_ Only (3) matters. An unannounced product that changes revenue mix is a long catalyst; a quiet replacement of a flagship can be a short. _Check next:_ Search the name with the company name in news and the USPTO (data/trademarks_domains/).
> - **Your watch word in job ads** (COCO). _Likely why:_ The posting describes work on that product, market or problem. _What it means for you:_ What they hire for on your thesis variable tells you what management is actually working on. _Check next:_ Track the count weekly in data/jobs_teardown/ (watch words line).
> - _...and 2 more signal types; see why.yaml._
<!-- why:end -->

## Your names

**PODD**
- PODD: job board didn't load this week (Workday answered 429). For Workday sites blocked from GitHub, run `python jobs_teardown.py --only PODD` on your Mac.

**COCO**
- COCO: 14 open postings on greenhouse (14 with full text); 0 new, 0 pulled since last week.
- Themes: Pricing / revenue management 2 (14% vs typical 0%); ERP / systems cutover 1 (7% vs typical 0%); Quality / FDA remediation 1 (7% vs typical 4%)
  - Pricing / revenue management, e.g. *Director, Sales Commercialization*: "...with Category Management, Marketing, Sales Operations, Revenue Management, Inventory Management, and DSD leadership to ensure co..."
  - ERP / systems cutover, e.g. *Director, Data Engineering & Integrations*: "...chain modules using standard connectors; SAP HANA and S/4HANA data models. • Databases & Scripting: Strong foundatio..."
  - Quality / FDA remediation, e.g. *Quality Manager*: "...gation and effective corrective and preventive action (CAPA). The role combines hands-on factory engagement, disci..."
- Watch words: Costco 1, pricing 1, margin 1, supply 6
  - "Costco" in *Senior Manager, Strategic Accounts (Costco East & Canada)*: "Senior Manager, Strategic Accounts (Costco East & Canada) . Part of Something Bigger: We’re committed to uplifting t..."
  - "pricing" in *Head of Retail Sales Germany m/w/d*: "...nce and Petrol customers. Negotiate annual agreements, pricing and promotional plans. Drive distribution, visibility..."
  - "margin" in *Director, Product Strategy and Innovation*: "...ring strategic fit, consumer proposition, feasibility, margin, complexity, and speed to shelf. Provide clear decisio..."
  - "supply" in *Director, Data Engineering & Integrations*: "...AP: SAP ECC data extraction across finance, sales, and supply chain modules using standard connectors; SAP HANA and..."
- Watch words in no posting: coconut, private label, Copra, Philippines, Indonesia, Sri Lanka, Treats, Walmart, freight, procurement
- Not in COCO's latest 10-K/10-Q: "OneLake" (1 postings), e.g. *Director, Data Engineering & Integrations*: "...Microsoft Fabric: Hands-on with Lakehouse, Warehouse, OneLake, Data Factory pipelines, notebooks (PySpark, Spark SQL..."
- Not in COCO's latest 10-K/10-Q: "ClickUp" (1 postings), e.g. *Director, Enterprise Delivery*: "...strong plus. • Project and portfolio management tools: ClickUp, Microsoft Planner, Microsoft Project, SharePoint, Mic..."
- Not in COCO's latest 10-K/10-Q: "HaloIT" (1 postings), e.g. *Director, Enterprise Delivery*: "...oft 365, Copilot, Power BI, and ITSM platforms such as HaloIT, ServiceNow, or Jira This is a reasonable estimate of..."

## Theme spikes (hiring far above normal for a theme)

| Ticker | Theme | Postings | Share | Normal | Compared with | Example posting | What it says |
|---|---|---|---|---|---|---|---|
| [NBIS](https://finance.yahoo.com/quote/NBIS) | New plant / capacity build | 58 of 324 | 18% | 0% | typical company | Associate Data Center Technician | ...the data center. Perform installation, upgrades, and decommissioning of IT hardware in accordance with operational requirem... |
| [PTON](https://finance.yahoo.com/quote/PTON) | New product launch | 8 of 47 | 17% | 0% | typical company | Dimensional & Metrology Engineer III | ...ns on prototypes to resolve field failures and improve NPI success Partner with Supplier Quality and Hardware tea... |
| [HIMS](https://finance.yahoo.com/quote/HIMS) | Quality / FDA remediation | 27 of 143 | 19% | 4% | typical company | Learning Lead, Pharmacy (Nights) | ...velopment across assigned operational areas. • Conduct remediation and retraining sessions as needed to address performan... |
| [SEZL](https://finance.yahoo.com/quote/SEZL) | Quality / FDA remediation | 29 of 162 | 18% | 4% | typical company | Principal Infrastructure Engineer | ...t, including hands-on incident response and postmortem remediation. Willingness to participate in an on-call rotation and... |
| [LMND](https://finance.yahoo.com/quote/LMND) | Pricing / revenue management | 7 of 53 | 13% | 0% | typical company | Senior Insurance Product Manager, Property | ...ners product in new states, from market evaluation and pricing strategy to regulatory approval and go-live - Take products fro... |
| [SPT](https://finance.yahoo.com/quote/SPT) | New country / market entry | 3 of 24 | 12% | 0% | typical company | Account Executive, Enterprise | ...our customers and where we can expand our offerings by expansion into new business units or increasing utilization of our pl... |
| [ENVA](https://finance.yahoo.com/quote/ENVA) | Collections / credit losses | 4 of 33 | 12% | 0% | typical company | Contact Center Team Lead - Outbound Collections (Hybrid) | ...primary responsibility is to mentor and coach Outbound Collections Representatives to ensure success and a positive customer experience.... |
| [HIMS](https://finance.yahoo.com/quote/HIMS) | New plant / capacity build | 16 of 143 | 11% | 0% | typical company | Manager, Technical Services | ...ecuting process verification, cleaning validation, and technology transfer activities, driving process optimization, and resolvin... |
| [ABNB](https://finance.yahoo.com/quote/ABNB) | New country / market entry | 18 of 176 | 10% | 0% | typical company | Account Executive (Hotels) | ...els team is a fun, fast-growing group leading Airbnb’s expansion into the hotel sector. Operating with an entrepreneurial sp... |
| [SOFI](https://finance.yahoo.com/quote/SOFI) | Quality / FDA remediation | 9 of 64 | 14% | 4% | typical company | Fraud and Disputes Member Treatment & Operations Lead | ...mber messaging, escalation pathways, and post-incident remediation. Lead Cross-Functional Treatment Design (20%): Partner... |
| [ROKU](https://finance.yahoo.com/quote/ROKU) | New product launch | 9 of 90 | 10% | 0% | typical company | Client Associate | ...ver deals to clients for Private Marketplace deals Own launch readiness by building launch cases, verifying flight accuracy, m... |
| [CRWV](https://finance.yahoo.com/quote/CRWV) | New plant / capacity build | 30 of 330 | 9% | 0% | typical company | Associate Technical Program Manager, Data Center Security | ...) team and supports projects from commencement through commissioning and operational handover. This role focuses on two pri... |
| [S](https://finance.yahoo.com/quote/S) | Quality / FDA remediation | 22 of 174 | 13% | 4% | typical company | Director, Customer Experience, Partner Program | ...ecurring service failures addressed through measurable remediation; and better customer experience without unnecessary ex... |
| [NET](https://finance.yahoo.com/quote/NET) | Quality / FDA remediation | 70 of 557 | 13% | 4% | typical company | Cloudforce One REACT Analyst | ...at intelligence to enable expedited threat hunting and remediation. Members of Cloudforce One are at the helm of using a... |
| [CLOV](https://finance.yahoo.com/quote/CLOV) | Restructuring / cost cutting | 5 of 52 | 10% | 1% | typical company | Lead Medical Director, Utilization Management | ...es with sound clinical judgment and within established turnaround expectations. Ensure clinical decisions are consistent... |
| [NU](https://finance.yahoo.com/quote/NU) | Quality / FDA remediation | 11 of 91 | 12% | 4% | typical company | Senior Legal Counsel, Privacy, AI & Consumer Protection  | ...safeguards; and coordinate privacy incident response, remediation, documentation, and regulatory readiness. Partner with... |

## Names in job ads that the SEC filings don't mention

Product-like names (version numbers, (R)/TM, CamelCase, "Project X") in 2+ postings that are NOT in the company's latest 10-K/10-Q text. Many are internal tools or ordinary trademarks; the ones that read like an unannounced product, market or partner are the leads.

| Ticker | Name | Postings | Example posting | Where it appears |
|---|---|---|---|---|
| [HOOD](https://finance.yahoo.com/quote/HOOD) | Zone 3 | 135 | Accounts Receivable Operations Analyst | ..., CO; Westlake, TX; Chicago, IL) $75,000 — $88,000 USD Zone 3 (Lake Mary, FL; Clearwater, FL; Gainesville, FL) $66,0... |
| [DASH](https://finance.yahoo.com/quote/DASH) | August 21 | 106 | Account Executive | ...lications. We began using Covey Scout for Inbound from August 21, 2023, through December 21, 2023, and resumed using Co... |
| [DASH](https://finance.yahoo.com/quote/DASH) | December 21 | 105 | Account Executive | ...Covey Scout for Inbound from August 21, 2023, through December 21, 2023, and resumed using Covey Scout for Inbound again... |
| [DASH](https://finance.yahoo.com/quote/DASH) | June 29 | 105 | Account Executive | ...23, and resumed using Covey Scout for Inbound again on June 29, 2024. The Covey tool has been reviewed by an independ... |
| [DASH](https://finance.yahoo.com/quote/DASH) | DashMart | 89 | Area Manager, DashMart - Atlanta | About the Team DashMart is a local-fulfillment center owned and operated by DoorDash, offering customers household ess... |
| [NU](https://finance.yahoo.com/quote/NU) | NuCare | 79 | Senior Manager - Insider Threat Defense | ...c Transportation Commuting Benefit (Vale-Transporte) - NuCare – Psychological, Financial and Legal Assistance Progra... |
| [NU](https://finance.yahoo.com/quote/NU) | NuLanguage | 79 | Senior Manager - Insider Threat Defense | ...rogram - Life Insurance - Medical Plan - Dental Plan - NuLanguage – Language Course Program - Nucleo – Our learning plat... |
| [DASH](https://finance.yahoo.com/quote/DASH) | Career | 60 | DashMart Shift Lead | ...s for full-time employees) Employee Assistance Program Career advancement opportunities Notice to Applicants for Job... |
| [CVNA](https://finance.yahoo.com/quote/CVNA) | English 6 | 50 | CDL A Local Truck Driver | ...east 21 years of age Ability to read, write, and speak English 6 months of tractor trailer in last 3 years or equivalen... |
| [NET](https://finance.yahoo.com/quote/NET) | TLS 1.3 | 45 | Customer Engineer, Commercial Enterprise - Austin/Dallas,TX or Raleigh, NC | ...speed, latency, caching, video streaming, HTTP/2, and TLS 1.3. AI Proficiency: Familiarity with prompt engineering,... |
| [NU](https://finance.yahoo.com/quote/NU) | Hybrid 2 | 44 | Senior Manager - Insider Threat Defense | ...stance Package, if applicable WORK MODEL FOR THIS ROLE Hybrid 2-3 times/week: Our hybrid work model brings us to the o... |
| [CVNA](https://finance.yahoo.com/quote/CVNA) | Perks | 39 | Logistics Associate | ...rning your class A CDL in our Loader to Driver program Perks & Benefits Company-paid medical insurance Dental & vis... |
| [DBX](https://finance.yahoo.com/quote/DBX) | Zone 3 | 37 | Account Executive | ...ailable in Zone 1 US Zone 2 $187,900 — $254,100 USD US Zone 3 $166,900 — $225,900 USD... |
| [MDB](https://finance.yahoo.com/quote/MDB) | Ideally 8 | 30 | Senior Pre-Sales Solutions Architect | ...d working model. As an ideal candidate, you will have: Ideally 8 to 11 years of related experience in a customer facing... |
| [PLTR](https://finance.yahoo.com/quote/PLTR) | Require 3 | 26 | Commercial Contracts Specialist | ...k outside of standard business hours as needed What We Require 3+ years of legal contract drafting and negotiation expe... |
| [PLTR](https://finance.yahoo.com/quote/PLTR) | Require 5 | 26 | Deal Team - Business Affairs | ...outside of standard business hours as needed. What We Require 5+ years of commercial contracting, drafting or partners... |
| [OMDA](https://finance.yahoo.com/quote/OMDA) | Zone 3 | 26 | Associate Product Manager, Data Governance | ...one 1: $119,600 - $149,500 Zone 2: $114,400 - $143,000 Zone 3: $104,000 - $131,000 Please note that zones may be upd... |
| [DDOG](https://finance.yahoo.com/quote/DDOG) | Friendly | 22 | Art Director - Brand | ...g Internal mentor and cross-departmental buddy program Friendly and inclusive workplace culture Benefits and Growth li... |
| [KVYO](https://finance.yahoo.com/quote/KVYO) | April 3 | 22 | Account Executive Commercial, Italian Speaker | ...pplications. We began using Covey Scout for Inbound on April 3, 2025. Please see the independent bias audit report co... |
| [SPT](https://finance.yahoo.com/quote/SPT) | Within 6 | 22 | Account Executive, Corporate | ...ughout your interactions and become a trusted advisor. Within 6 months, you’ll be making a clear impact through: Own y... |
| [ASAN](https://finance.yahoo.com/quote/ASAN) | MacBooks | 21 | Analytical Engineer | ...l Health Support in Modern Health Group life insurance MacBooks with all necessary accessories For this role, the esti... |
| [PLTR](https://finance.yahoo.com/quote/PLTR) | Require 2 | 21 | Compliance Analyst | ...ep oneself on track with long-tail objectives. What We Require 2+ years of experience protecting or auditing modern and... |
| [SNOW](https://finance.yahoo.com/quote/SNOW) | SnowPro | 21 | Sales Enablement, Principal | ...OLAP/OLTP, SQL, and/or Python - Snowflake experience, SnowPro Core, and/or SnowPro Advanced is a plus - Data science... |
| [RKLB](https://finance.yahoo.com/quote/RKLB) | TECHNICIAN III | 21 | Aerospace Test Technician III | Space Force. AEROSPACE TEST TECHNICIAN III As a Aerospace Test Technician based at Rocket Lab’s site in Silver Spring, Maryl... |
| [SEZL](https://finance.yahoo.com/quote/SEZL) | NewRelic | 20 | Senior Payments Engineer — Acquiring & Payment Processing | ...ty platforms like Prometheus, or vendor solutions like NewRelic or Datadog to instrument your code for production moni... |
| [HOOD](https://finance.yahoo.com/quote/HOOD) | Series 7 | 17 | Customer Experience Associate, Pathway | ...services. You'll be paid while you study for your SIE, Series 7 and Series 63 licenses and learn the job through hands... |
| [SEZL](https://finance.yahoo.com/quote/SEZL) | Metro 2 | 16 | Data Engineer II, Credit Reporting | ...ence with credit reporting dispute workflows, e-OSCAR, Metro 2 format, and investigating escalations from customer su... |
| [SG](https://finance.yahoo.com/quote/SG) | ServSafe | 16 | Restaurant General Manager | ...perience with local, organic, and sustainable products ServSafe Manager or Regional Manager Food Safety Certification... |
| [CVNA](https://finance.yahoo.com/quote/CVNA) | Friday 8 | 16 | Auto Detailer I - ADESA Flint | ...ality control. Hourly Rate: $15.00 Schedule: Monday to Friday 8:00 AM - 4:30 PM ** Clean Background & Valid Drivers Li... |
| [CVNA](https://finance.yahoo.com/quote/CVNA) | Thurs 3 | 15 | Automotive Detailer | ...s need. First shift: Mon-Fri 6am-3pm Second shift: Mon-Thurs 3:30pm-2:30am Location: Our inspection center is located... |
| [PLTR](https://finance.yahoo.com/quote/PLTR) | Require 4 | 15 | Backend Software Engineer - Data Connectors | ...ervices, networks, and execution environments. What We Require 4+ years of professional software engineering experience... |
| [S](https://finance.yahoo.com/quote/S) | Workout | 14 | Director of Product Management, Agentic Security - Prompt Security  | ...nder-neutral parental leave Employee Assistant Program Workout sessions and a Wellness App Insurance & Financial Secu... |
| [CVNA](https://finance.yahoo.com/quote/CVNA) | Class 8 | 13 | Diesel Technician | ...team. If you’re a problem-solver who enjoys working on Class 8 trucks and trailers and is passionate about vehicle up... |
| [DDOG](https://finance.yahoo.com/quote/DDOG) | DiscoverOrg | 13 | Mid-Market Account Executive | ...portunities Leverage tools such as Sales Navigator and DiscoverOrg Strategically prospect into Chief Technology Officers,... |
| [BRZE](https://finance.yahoo.com/quote/BRZE) | BRING 3 | 13 | Account Manager, Enterprise - Open Application | ...eting with and selling to existing customers. WHAT YOU BRING 3+ years of experience in Sales or Account Management, S... |
| [COIN](https://finance.yahoo.com/quote/COIN) | LibreChat | 12 | Credit Risk Manager | ...esponsibly use generative AI tools and copilots (e.g., LibreChat, Gemini, Glean) in daily workflows, continuously learn... |
| [NET](https://finance.yahoo.com/quote/NET) | OpenCode | 12 | Industries & Solutions | ...ding with agentic development tools (e.g. Claude Code, OpenCode, Codex) Compensation Compensation may be adjusted depe... |
| [NET](https://finance.yahoo.com/quote/NET) | SaltStack | 11 | Network Deployment Engineer | ...ion Management: Hands-on experience with tools such as SaltStack, Ansible, Puppet, or Chef. Operational Drive: Proven c... |
| [DBX](https://finance.yahoo.com/quote/DBX) | Requirements 9 | 11 | Senior Atlassian Cloud Engineer, Confluence & AI Enablement | ...ility, and measure improvements in employee experience Requirements 9+ years of hands-on Confluence Cloud architecture and a... |
| [RKLB](https://finance.yahoo.com/quote/RKLB) | GED 2 | 11 | Aerospace Test Technician II | ...N AEROSPACE TEST TECHNICIAN II: High school diploma or GED 2+ years of experience in aerospace environmental testin... |

## New names since last week

| Ticker | Name | Postings | Example posting | Where it appears |
|---|---|---|---|---|
| [HIMS](https://finance.yahoo.com/quote/HIMS) | PivotTables | 1 | Operations Planner, Demand Planning | ...ncluding experience with data manipulations – Lookups, PivotTables, External Data Connections - Basic SQL and/or Python e... |
| [HIMS](https://finance.yahoo.com/quote/HIMS) | ClinOps | 1 | Lead Strategist, Care Operations | ...ion with the Care PMO. - Support program management of ClinOps-related projects, tracking timelines, dependencies, an... |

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
| Quality / FDA remediation | 3.9% | 54 | HIMS 19% |
| Accounting controls / restatement fixes | 0.0% | 19 | CRWV 5% |
| ERP / systems cutover | 0.0% | 15 | COCO 7% |
| M&A integration | 0.0% | 13 | LIF 2% |
| Separation / spin-off prep | 0.0% | 8 | NBIS 2% |
| New product launch | 0.0% | 30 | PTON 17% |
| New plant / capacity build | 0.0% | 18 | NBIS 18% |
| New country / market entry | 0.0% | 23 | SPT 12% |
| Pricing / revenue management | 0.0% | 24 | COCO 14% |
| Investigations / regulators | 0.0% | 24 | SOFI 5% |
| Wind-down / exits | 0.0% | 13 | NBIS 6% |
| AI build-out | 18.7% | 59 | ROKU 62% |

## Run status

67 companies read, 3 didn't load. SEC filings compared for 59 companies.

Didn't load (fix the board word in jobs_teardown.yaml, or delete the line): DXCM (Workday answered 429); PODD (Workday answered 429); TNDM (Workday answered 429)

Sources: public Greenhouse, Lever, Ashby and Workday job-board feeds; SEC EDGAR filings. Phrase lists and companies: jobs_teardown.yaml. Guide: JOBS_TEARDOWN.md.
