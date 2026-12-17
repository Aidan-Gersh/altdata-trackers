# Job posting teardown: 2026-12-17

What companies are hiring people to DO, read from the full text of every open job posting (11,434 postings at 67 listed companies). Themes, spikes, product names the SEC filings don't mention, open top seats, pulled roles.

<!-- why:start -->
> **Why it matters** (what the flags below usually mean, the likely reasons, and what each one means for you. Rule-based and free; edit `why.yaml` to change it.)
>
> **How this data works:** Job ads are the one place companies describe their plans in detail before they tell investors: to hire, they must say what the person will DO. A wave of "collections" or "loss mitigation" roles is a lender bracing for credit losses; "CAPA" and "warning letter" mean an FDA problem being fixed; "S/4HANA cutover" means an ERP go-live (a classic cause of missed quarters); "transition services agreement" means a spin-off or sale is being prepared; a product name with a version number that the 10-K doesn't mention is often an unannounced launch. Postings are cheap to put up and pull down, so one week is a lead and 3+ weeks is a signal.
>
> - **Collections / credit-loss hiring spike** (ENVA). _Likely why:_ (1) delinquencies are rising and the lender is staffing up to work bad loans (most common for consumer lenders and BNPL); (2) loan growth: more loans need more servicing even at flat loss rates; (3) bringing outsourced collections in-house (a cost move, not a credit one). _What it means for you:_ Short lead for lenders and fintechs: hiring leads reported charge-offs by roughly 1-2 quarters. For a restructuring lens, it is an early stress read on that borrower base. _Check next:_ Compare with loan growth in the last 10-Q and the monthly master-trust (ABS) delinquency data if it has one.
> - **Restructuring / cost-cutting hiring** (ESTC). _Likely why:_ (1) a cost program already planned but not yet announced; (2) a turnaround team after a miss; (3) lender reporting / 13-week cash flow roles = liquidity is tight (restructuring tell). _What it means for you:_ Mixed for a short (cost cuts can lift margins); a clear lead for restructuring if the ads mention liquidity, covenants or lenders. _Check next:_ Read the example sentence; liquidity/lender words matter more than generic "transformation".
> - **Quality / FDA remediation hiring** (HIMS, S). _Likely why:_ (1) an FDA inspection (Form 483) or warning letter being fixed; (2) a recall clean-up; (3) normal growth of a quality team at a scaling device maker. _What it means for you:_ Short lead for medtech: remediation costs margin, slows launches and sometimes halts shipments. _Check next:_ Search FDA warning letters and data/device_complaints/ for the company; look for "483" or "warning letter" in the example.
> - **CFO / controller / GC seat open** (MDB, NU, PAYO). _Likely why:_ (1) normal turnover or growth (a divisional controller is routine); (2) a planned exit not yet announced; (3) someone left in a hurry (an "interim" title is the tell). _What it means for you:_ Short lead only for top seats (CFO, CAO, GC) not yet announced; the backtest showed CFO exits matter most with other red flags. _Check next:_ Check the last 8-K item 5.02 and data/exits/. Group, divisional and plant controllers are noise.
> - **Product name not in SEC filings** (DASH, SNOW, RKLB, TOST, CRWV +13 more). _Likely why:_ (1) an internal tool or system name (most common, ignore); (2) an ordinary brand too small for the 10-K; (3) an unannounced product, model, market or partner (the lead). _What it means for you:_ Only (3) matters. An unannounced product that changes revenue mix is a long catalyst; a quiet replacement of a flagship can be a short. _Check next:_ Search the name with the company name in news and the USPTO (data/trademarks_domains/).
> - **Your watch word in job ads** (COCO). _Likely why:_ The posting describes work on that product, market or problem. _What it means for you:_ What they hire for on your thesis variable tells you what management is actually working on. _Check next:_ Track the count weekly in data/jobs_teardown/ (watch words line).
> - _...and 2 more signal types; see why.yaml._
<!-- why:end -->

## Your names

**PODD**
- PODD: job board didn't load this week (Workday answered 429). For Workday sites blocked from GitHub, run `python jobs_teardown.py --only PODD` on your Mac.

**COCO**
- COCO: 14 open postings on greenhouse (14 with full text); 0 new, 0 pulled since last week.
- Themes: Pricing / revenue management 2 (14% vs typical 0%); ERP / systems cutover 1 (7% vs typical 0%); Quality / FDA remediation 1 (7% vs typical 0%)
  - Pricing / revenue management, e.g. *Director, Sales Commercialization*: "...with Category Management, Marketing, Sales Operations, Revenue Management, Inventory Management, and DSD leadership to ensure co..."
  - ERP / systems cutover, e.g. *Director, Data Engineering & Integrations*: "...chain modules using standard connectors; SAP HANA and S/4HANA data models. • Databases & Scripting: Strong foundatio..."
  - Quality / FDA remediation, e.g. *Quality Manager*: "...gation and effective corrective and preventive action (CAPA). The role combines hands-on factory engagement, disci..."
- Watch words: Costco 1, pricing 1, margin 1, supply 6
  - "Costco" in *Senior Manager, Strategic Accounts (Costco East & Canada)*: "Senior Manager, Strategic Accounts (Costco East & Canada) . Part of Something Bigger: We’re committed to uplifting t..."
  - "pricing" in *Head of Retail Sales Germany m/w/d*: "...nce and Petrol customers. Negotiate annual agreements, pricing and promotional plans. Drive distribution, visibility..."
  - "margin" in *Director, Product Strategy and Innovation*: "...ring strategic fit, consumer proposition, feasibility, margin, complexity, and speed to shelf. Provide clear decisio..."
  - "supply" in *Director, Data Engineering & Integrations*: "...AP: SAP ECC data extraction across finance, sales, and supply chain modules using standard connectors; SAP HANA and..."
- Watch words in no posting: coconut, private label, Copra, Philippines, Indonesia, Sri Lanka, Treats, Walmart, freight, procurement
- Open top seat: COCO is hiring a [Quality Manager](https://job-boards.greenhouse.io/thevitacococompany/jobs/4464168009) (Singapore)

## Theme spikes (hiring far above normal for a theme)

| Ticker | Theme | Postings | Share | Normal | Compared with | Example posting | What it says |
|---|---|---|---|---|---|---|---|
| [PTON](https://finance.yahoo.com/quote/PTON) | New product launch | 8 of 47 | 17% | 0% | typical company | Dimensional & Metrology Engineer III | ...ns on prototypes to resolve field failures and improve NPI success Partner with Supplier Quality and Hardware tea... |
| [HIMS](https://finance.yahoo.com/quote/HIMS) | Quality / FDA remediation | 20 of 143 | 14% | 0% | typical company | Manager, Technical Services | ...t the site. - Drive corrective and preventive actions (CAPA) to closure, and verify effectiveness of implemented c... |
| [LMND](https://finance.yahoo.com/quote/LMND) | Pricing / revenue management | 7 of 53 | 13% | 0% | typical company | Senior Insurance Product Manager, Property | ...ners product in new states, from market evaluation and pricing strategy to regulatory approval and go-live - Take products fro... |
| [SPT](https://finance.yahoo.com/quote/SPT) | New country / market entry | 3 of 24 | 12% | 0% | typical company | Account Executive, Enterprise | ...our customers and where we can expand our offerings by expansion into new business units or increasing utilization of our pl... |
| [ENVA](https://finance.yahoo.com/quote/ENVA) | Collections / credit losses | 4 of 33 | 12% | 0% | typical company | Contact Center Team Lead - Outbound Collections (Hybrid) | ...primary responsibility is to mentor and coach Outbound Collections Representatives to ensure success and a positive customer experience.... |
| [ABNB](https://finance.yahoo.com/quote/ABNB) | New country / market entry | 18 of 176 | 10% | 0% | typical company | Account Executive (Hotels) | ...els team is a fun, fast-growing group leading Airbnb’s expansion into the hotel sector. Operating with an entrepreneurial sp... |
| [ROKU](https://finance.yahoo.com/quote/ROKU) | New product launch | 9 of 90 | 10% | 0% | typical company | Client Associate | ...ver deals to clients for Private Marketplace deals Own launch readiness by building launch cases, verifying flight accuracy, m... |
| [S](https://finance.yahoo.com/quote/S) | Quality / FDA remediation | 15 of 174 | 9% | 0% | typical company | Director, Customer Experience, Partner Program | ...icting service priorities. Experience in cybersecurity MDR, managed SIEM, incident response, or technical profess... |
| [HIMS](https://finance.yahoo.com/quote/HIMS) | New plant / capacity build | 12 of 143 | 8% | 0% | typical company | Manager, Technical Services | ...ecuting process verification, cleaning validation, and technology transfer activities, driving process optimization, and resolvin... |
| [ESTC](https://finance.yahoo.com/quote/ESTC) | Restructuring / cost cutting | 28 of 310 | 9% | 1% | typical company | Account Executive Public Sector | ...y, observability, vector/traditional search, and cloud cost optimization Relationship Building: Adept at establishing credibili... |

## Names in job ads that the SEC filings don't mention

Product-like names (version numbers, (R)/TM, CamelCase, "Project X") in 2+ postings that are NOT in the company's latest 10-K/10-Q text. Many are internal tools or ordinary trademarks; the ones that read like an unannounced product, market or partner are the leads.

| Ticker | Name | Postings | Example posting | Where it appears |
|---|---|---|---|---|
| [DASH](https://finance.yahoo.com/quote/DASH) | DashMart | 89 | Area Manager, DashMart - Atlanta | About the Team DashMart is a local-fulfillment center owned and operated by DoorDash, offering customers household ess... |
| [SNOW](https://finance.yahoo.com/quote/SNOW) | SnowPro | 21 | Sales Enablement, Principal | ...OLAP/OLTP, SQL, and/or Python - Snowflake experience, SnowPro Core, and/or SnowPro Advanced is a plus - Data science... |
| [RKLB](https://finance.yahoo.com/quote/RKLB) | GED 2 | 11 | Aerospace Test Technician II | ...N AEROSPACE TEST TECHNICIAN II: High school diploma or GED 2+ years of experience in aerospace environmental testin... |
| [RKLB](https://finance.yahoo.com/quote/RKLB) | EcosimPro | 10 | Electric Propulsion Engineer II  | ...idation using test data using software such as Amesim, EcosimPro, Simulink, Simscape, or similar. Experience working on... |
| [TOST](https://finance.yahoo.com/quote/TOST) | DropWizard | 9 | Engineering Manager II, International - Americas Growth  | ...oservice architecture written using Java and Kotlin on DropWizard; we use AWS extensively, ranging from S3 to RDS to Dyn... |
| [CRWV](https://finance.yahoo.com/quote/CRWV) | AstraZeneca | 9 | Engineering Manager, Weave - W&B | ...g been trusted by over 1,500 organizations — including AstraZeneca, Canva, Cohere, OpenAI, Meta, Snowflake, Square, Toyot... |
| [RKLB](https://finance.yahoo.com/quote/RKLB) | GED 8 | 9 | AFP Operator - All Levels | ...CATIONS AS SENIOR AFP OPERATOR: High School Diploma or GED 8+ years of experience in composites production and manu... |
| [SEZL](https://finance.yahoo.com/quote/SEZL) | NetworkPolicy | 8 | Senior Security Engineer, Network & Zero Trust | ...Deep, practical Kubernetes networking knowledge: CNI, NetworkPolicy semantics, DNS, ingress/egress — and experience rollin... |
| [RKLB](https://finance.yahoo.com/quote/RKLB) | GED 5 | 8 | Aerospace Test Technician III | ...AEROSPACE TEST TECHNICIAN III: High school diploma or GED 5+ years of experience in aerospace environmental testin... |
| [UPST](https://finance.yahoo.com/quote/UPST) | MidSenior | 7 | Capital Markets Manager | ...t (unsecured PL, auto, HELOC) is a plus #LI-REMOTE #LI-MidSenior At Upstart, your base pay is one part of your total co... |
| [TOST](https://finance.yahoo.com/quote/TOST) | FireHydrant | 7 | Senior Infrastructure Engineer, Compute & Storage Platform | ...dog and Splunk for monitoring and observability and on FireHydrant for alerting and incident response. Infrastructure Eng... |
| [PTON](https://finance.yahoo.com/quote/PTON) | PELOTON 2 | 7 | Coordinator, Programming | ...operational health of the Creative Studio YOU BRING TO PELOTON 2–4 years of experience in project coordination, product... |
| [NET](https://finance.yahoo.com/quote/NET) | SEK 1 | 7 | Account Executive -  Startups, Sweden | ...Sweden based hires: Estimated annual salary is between SEK 1,217,000 - 1,673,000. This role is eligible to earn inc... |
| [NET](https://finance.yahoo.com/quote/NET) | AppDev | 7 | Enterprise Account Executive | ...ying committees (Security, Networking, Infrastructure, AppDev, and Procurement) and close seven-figure agreements. E... |
| [SNOW](https://finance.yahoo.com/quote/SNOW) | CoCo | 7 | Senior Manager, Product Data Science | ...ools and functions (e.g., Cortex AI functions, Agents, CoCo) to accelerate product development and data-driven dec... |
| [S](https://finance.yahoo.com/quote/S) | Fortune 10 | 7 | Staff Windows Low Level C++ Engineer - Endpoint security | ...se & government customers across the globe (incl. 4 of Fortune 10 and hundreds of Global 2000). You’ll also be encourage... |
| [RKLB](https://finance.yahoo.com/quote/RKLB) | InSAR | 7 | Director, Radar Payload | ...earance Experience with advanced SAR techniques (GMTI, InSAR, polarimetry, bistatic SAR) from space platforms Knowl... |
| [RKLB](https://finance.yahoo.com/quote/RKLB) | StarCCM | 7 | Principal Combustion Devices Engineer | ...r a PhD. Advanced proficiency in NX, ANSYS Mechanical, StarCCM, MATLAB and GD&T. Proficiency in niche software like:... |
| [OKTA](https://finance.yahoo.com/quote/OKTA) | JetBlue | 6 | Manager, Engineering | ...Over 7,950 organizations, including 20th Century Fox, JetBlue, Nordstrom, Slack, Teach for America and Twilio, trust... |
| [NBIS](https://finance.yahoo.com/quote/NBIS) | FlashInfer | 6 | Senior Applied Scientist, Efficient LLM Inference & Model Optimization | ..., SGLang, TensorRT-LLM, NVIDIA Dynamo, FlashAttention, FlashInfer, Triton, CUDA, or PyTorch internals. Experience applyi... |
| [PLTR](https://finance.yahoo.com/quote/PLTR) | DataFusion | 6 | Software Engineer – Query Engines | ...ficiently. We build on and extend Apache Spark, Apache DataFusion, and Apache Iceberg, bringing advances in open-source... |
| [TOST](https://finance.yahoo.com/quote/TOST) | DynamoDb | 5 | Senior Software Engineer, Backend | ...ntend SPAs leveraging Tailwind, GraphQL and Storybook. DynamoDb & Postgres as core persistence data-storage layers. Da... |
| [SEZL](https://finance.yahoo.com/quote/SEZL) | LiveAgent | 5 | Colombia Customer Support Team Lead | ...perience in a related field. Familiarity with Zendesk, LiveAgent, or Jira is a plus. #Li-remote #Full-time... |
| [PINS](https://finance.yahoo.com/quote/PINS) | PinFlex | 5 | Industry Manager II | ...n is not eligible for relocation assistance. Visit our PinFlex page to learn more about our working mode In-Office Re... |
| [MDB](https://finance.yahoo.com/quote/MDB) | SuccessFactors | 5 | Compensation Analyst | ...velopment. Maintain compensation data and processes in SuccessFactors; perform audits and validation to identify discrepanci... |
| [MDB](https://finance.yahoo.com/quote/MDB) | AppArmor | 5 | Senior Site Reliability Engineer, InfraSec | ...ntainerized workloads using Linux security mechanisms (AppArmor, SELinux, seccomp, cgroups) and eBPF-based tooling (Ci... |
| [MDB](https://finance.yahoo.com/quote/MDB) | InfraSec | 5 | Senior Site Reliability Engineer, InfraSec | ...i-cloud database service. The Infrastructure Security (InfraSec) team sits within Site Reliability Engineering (SRE) i... |
| [DBX](https://finance.yahoo.com/quote/DBX) | CorpFleet | 5 | Senior Client Platform Engineer, Endpoint Platform & Automation | ...le Description As a Senior Client Platform Engineer on CorpFleet Engineering, you will lead the migration to FleetDM an... |
| [DBX](https://finance.yahoo.com/quote/DBX) | CorpInfra | 5 | Senior Client Platform Engineer, Endpoint Platform & Automation | ...shared ownership. You will partner with Security, IAM, CorpInfra, and support teams to resolve dependencies and make pr... |
| [BRZE](https://finance.yahoo.com/quote/BRZE) | StaircaseAI | 5 | Customer Success Platform Administrator | ...ntiment, or early-warning signal tooling (for example, StaircaseAI), or the ability to ramp on it quickly. Experience man... |
| [IOT](https://finance.yahoo.com/quote/IOT) | ADR I | 5 | Account Development Representative - DACH | ...nd work with mentors to progress through three levels: ADR I — focus on inbound leads: a high volume of conversatio... |
| [IOT](https://finance.yahoo.com/quote/IOT) | ADR II | 5 | Account Development Representative - DACH | ...ft, Lusha), product knowledge, and objection handling. ADR II — work on top-of-funnel movement, creating high-qualit... |
| [IOT](https://finance.yahoo.com/quote/IOT) | ADR III | 5 | Account Development Representative - DACH | ...sed messaging, cold calling 2.0, and AE collaboration. ADR III — work hand-in-hand with field Account Executives and... |
| [CRWV](https://finance.yahoo.com/quote/CRWV) | JunOS | 5 | Data Center Manager - Plano, TX | ...or other scripting languages Cisco IOS and/or Juniper JunOS Bachelor’s degree in information technology, computer... |
| [NBIS](https://finance.yahoo.com/quote/NBIS) | WideEP | 5 | Senior Applied Scientist, Efficient LLM Inference & Model Optimization | ...-of-experts models, including wide expert parallelism (WideEP). Study expert placement, load imbalance, and computat... |
| [NBIS](https://finance.yahoo.com/quote/NBIS) | SmoothQuant | 5 | Senior Machine Learning Engineer, LLM Inference Optimization | ...tion, FP8 , INT8 , INT4 , NVFP4 , MXFP4 , AWQ , GPTQ , SmoothQuant. Experience with distillation, speculative decoding, E... |
| [SNOW](https://finance.yahoo.com/quote/SNOW) | DataScience | 5 | Solution Engineer | ...fields, or equivalent experience preferred. Masters in DataScience or Business Administration is a plus. - Experience wit... |
| [RKLB](https://finance.yahoo.com/quote/RKLB) | ScanSAR | 5 | Director, Radar Payload | ...p knowledge of SAR imaging modes (stripmap, spotlight, ScanSAR, TOPS) and processing algorithms for space-based platf... |
| [RKLB](https://finance.yahoo.com/quote/RKLB) | InfluxDB | 5 | Ground Software Engineer II  | ...d/or Rust Frontend – Typescript and Angular Database – InfluxDB, PostgreSQL, or equivalent Experience with end-to-end... |
| [DASH](https://finance.yahoo.com/quote/DASH) | DashOS | 4 | Director, Analytics, DashOS | About the Team DashOS is DoorDash’s platform for helping restaurants grow. It connects Marketplace, direct ordering,... |

## Open top seats (CFO, controller, GC, quality head, interim roles)

| Ticker | Seat | Postings | Location | First seen |
|---|---|---|---|---|
| [MDB](https://finance.yahoo.com/quote/MDB) | [VP, Corporate Controller](https://www.mongodb.com/careers/job/?gh_jid=8256571) | 1 | Palo Alto; San Francisco | 2026-12-17 |
| [NU](https://finance.yahoo.com/quote/NU) | [CFO of NuColombia](https://jobs.ashbyhq.com/nubank/8aa0d342-de4d-4d09-b4fa-1e4897738670) | 1 | Bogota | 2026-12-17 |
| [PAYO](https://finance.yahoo.com/quote/PAYO) | [Treasurer, PAYO Digital Bank](https://www.payoneer.com/careers/position/8210294/?gh_jid=8210294) | 1 | New York, US | 2026-12-17 |
| [ABNB](https://finance.yahoo.com/quote/ABNB) | [Quality Assurance & Standards Manager](https://careers.airbnb.com/positions/8259224?gh_jid=8259224) | 1 | San Francisco, CA | 2026-12-17 |
| [CVNA](https://finance.yahoo.com/quote/CVNA) | [Quality Control Lead](https://www.carvana.com/careers/apply?gh_jid=8488223) | 1 | Heath, OH | 2026-12-17 |
| [CVNA](https://finance.yahoo.com/quote/CVNA) | [Quality Control Line Lead](https://www.carvana.com/careers/apply?gh_jid=8430620) | 1 | Fairburn, GA | 2026-12-17 |
| [CVNA](https://finance.yahoo.com/quote/CVNA) | [Quality Control Line Lead - Blue Mound - 1st Shift](https://www.carvana.com/careers/apply?gh_jid=8496255) | 1 | Blue Mound, TX | 2026-12-17 |
| [CVNA](https://finance.yahoo.com/quote/CVNA) | [Quality Control Line Lead - San Antonio, TX](https://www.carvana.com/careers/apply?gh_jid=8485019) | 1 | San Antonio, TX | 2026-12-17 |
| [DDOG](https://finance.yahoo.com/quote/DDOG) | [VP, Investor Relations](https://careers.datadoghq.com/detail/8243782/?gh_jid=8243782) | 1 | New York, New York, USA | 2026-12-17 |
| [HIMS](https://finance.yahoo.com/quote/HIMS) | [Quality Director Peptide API & Development](https://jobs.ashbyhq.com/hims-and-hers/d2cfc29a-6c6e-4cff-a350-dfcdfac0b289) | 1 | Menlo Park, California | 2026-12-17 |
| [HIMS](https://finance.yahoo.com/quote/HIMS) | [Quality Control Supervisor, Incoming](https://jobs.ashbyhq.com/hims-and-hers/0c5defe1-93e5-4edf-a40a-e11a30697824) | 1 | Mesa, Arizona | 2026-12-17 |
| [HOOD](https://finance.yahoo.com/quote/HOOD) | [Chief Compliance Officer, RH Lithuania](https://boards.greenhouse.io/robinhood/jobs/8447266?t=gh_src=&gh_jid=8447266) | 1 | Vilnius, Lithuania | 2026-12-17 |
| [HOOD](https://finance.yahoo.com/quote/HOOD) | [Investor Relations, Senior Manager](https://boards.greenhouse.io/robinhood/jobs/8447883?t=gh_src=&gh_jid=8447883) | 1 | Menlo Park, CA | 2026-12-17 |
| [OMDA](https://finance.yahoo.com/quote/OMDA) | [Chief Revenue Officer](https://job-boards.greenhouse.io/omadahealth/jobs/7816243) | 1 | Remote, USA | 2026-12-17 |
| [SOFI](https://finance.yahoo.com/quote/SOFI) | [Investor Relations Manager](https://sofi.com/careers/job/8232873003?gh_jid=8232873003) | 1 | New York City - NY; San Francisco - CA  | 2026-12-17 |

## Pulled postings (freezes and cancelled projects)

Nothing big pulled (or this is the first run; pulled roles show from next week).

## What the typical company is hiring for

| Theme | Typical share of postings | Companies with any | Most |
|---|---|---|---|
| Restructuring / cost cutting | 0.7% | 40 | ESTC 9% |
| Collections / credit losses | 0.0% | 22 | ENVA 12% |
| Quality / FDA remediation | 0.0% | 26 | HIMS 14% |
| Accounting controls / restatement fixes | 0.0% | 19 | CRWV 5% |
| ERP / systems cutover | 0.0% | 15 | COCO 7% |
| M&A integration | 0.0% | 13 | LIF 2% |
| Separation / spin-off prep | 0.0% | 8 | NBIS 2% |
| New product launch | 0.0% | 30 | PTON 17% |
| New plant / capacity build | 0.0% | 8 | HIMS 8% |
| New country / market entry | 0.0% | 23 | SPT 12% |
| Pricing / revenue management | 0.0% | 24 | COCO 14% |
| Investigations / regulators | 0.0% | 24 | SOFI 5% |
| Wind-down / exits | 0.0% | 13 | NBIS 6% |
| AI build-out | 18.7% | 59 | ROKU 62% |

## Run status

67 companies read, 3 didn't load. SEC filings compared for 49 companies.

Didn't load (fix the board word in jobs_teardown.yaml, or delete the line): DXCM (Workday answered 429); PODD (Workday answered 429); TNDM (Workday answered 422)

Sources: public Greenhouse, Lever, Ashby and Workday job-board feeds; SEC EDGAR filings. Phrase lists and companies: jobs_teardown.yaml. Guide: JOBS_TEARDOWN.md.
