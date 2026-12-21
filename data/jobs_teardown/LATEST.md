# Job posting teardown: 2026-12-21

What companies are hiring people to DO, read from the full text of every open job posting (11,315 postings at 67 listed companies). Themes, spikes, product names the SEC filings don't mention, open top seats, pulled roles.

<!-- why:start -->
> **Why it matters** (what the flags below usually mean, the likely reasons, and what each one means for you. Rule-based and free; edit `why.yaml` to change it.)
>
> **How this data works:** Job ads are the one place companies describe their plans in detail before they tell investors: to hire, they must say what the person will DO. A wave of "collections" or "loss mitigation" roles is a lender bracing for credit losses; "CAPA" and "warning letter" mean an FDA problem being fixed; "S/4HANA cutover" means an ERP go-live (a classic cause of missed quarters); "transition services agreement" means a spin-off or sale is being prepared; a product name with a version number that the 10-K doesn't mention is often an unannounced launch. Postings are cheap to put up and pull down, so one week is a lead and 3+ weeks is a signal.
>
> - **Collections / credit-loss hiring spike** (ENVA). _Likely why:_ (1) delinquencies are rising and the lender is staffing up to work bad loans (most common for consumer lenders and BNPL); (2) loan growth: more loans need more servicing even at flat loss rates; (3) bringing outsourced collections in-house (a cost move, not a credit one). _What it means for you:_ Short lead for lenders and fintechs: hiring leads reported charge-offs by roughly 1-2 quarters. For a restructuring lens, it is an early stress read on that borrower base. _Check next:_ Compare with loan growth in the last 10-Q and the monthly master-trust (ABS) delinquency data if it has one.
> - **Restructuring / cost-cutting hiring** (ESTC). _Likely why:_ (1) a cost program already planned but not yet announced; (2) a turnaround team after a miss; (3) lender reporting / 13-week cash flow roles = liquidity is tight (restructuring tell). _What it means for you:_ Mixed for a short (cost cuts can lift margins); a clear lead for restructuring if the ads mention liquidity, covenants or lenders. _Check next:_ Read the example sentence; liquidity/lender words matter more than generic "transformation".
> - **Quality / FDA remediation hiring** (HIMS, S). _Likely why:_ (1) an FDA inspection (Form 483) or warning letter being fixed; (2) a recall clean-up; (3) normal growth of a quality team at a scaling device maker. _What it means for you:_ Short lead for medtech: remediation costs margin, slows launches and sometimes halts shipments. _Check next:_ Search FDA warning letters and data/device_complaints/ for the company; look for "483" or "warning letter" in the example.
> - **CFO / controller / GC seat open** (MDB, NU, PAYO). _Likely why:_ (1) normal turnover or growth (a divisional controller is routine); (2) a planned exit not yet announced; (3) someone left in a hurry (an "interim" title is the tell). _What it means for you:_ Short lead only for top seats (CFO, CAO, GC) not yet announced; the backtest showed CFO exits matter most with other red flags. _Check next:_ Check the last 8-K item 5.02 and data/exits/. Group, divisional and plant controllers are noise.
> - **Product name not in SEC filings** (DASH, CRWV, RKLB, SEZL, UPST +16 more). _Likely why:_ (1) an internal tool or system name (most common, ignore); (2) an ordinary brand too small for the 10-K; (3) an unannounced product, model, market or partner (the lead). _What it means for you:_ Only (3) matters. An unannounced product that changes revenue mix is a long catalyst; a quiet replacement of a flagship can be a short. _Check next:_ Search the name with the company name in news and the USPTO (data/trademarks_domains/).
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

## Theme spikes (hiring far above normal for a theme)

| Ticker | Theme | Postings | Share | Normal | Compared with | Example posting | What it says |
|---|---|---|---|---|---|---|---|
| [SPT](https://finance.yahoo.com/quote/SPT) | New country / market entry | 4 of 22 | 18% | 0% | typical company | Account Executive, Enterprise | ...our customers and where we can expand our offerings by expansion into new business units or increasing utilization of our pl... |
| [HIMS](https://finance.yahoo.com/quote/HIMS) | Quality / FDA remediation | 22 of 147 | 15% | 0% | typical company | Manager, Technical Services | ...t the site. - Drive corrective and preventive actions (CAPA) to closure, and verify effectiveness of implemented c... |
| [PTON](https://finance.yahoo.com/quote/PTON) | New product launch | 7 of 50 | 14% | 0% | typical company | Dimensional & Metrology Engineer III | ...ns on prototypes to resolve field failures and improve NPI success Partner with Supplier Quality and Hardware tea... |
| [LMND](https://finance.yahoo.com/quote/LMND) | Pricing / revenue management | 7 of 54 | 13% | 0% | typical company | Senior Insurance Product Manager, Property | ...ners product in new states, from market evaluation and pricing strategy to regulatory approval and go-live - Take products fro... |
| [ABNB](https://finance.yahoo.com/quote/ABNB) | New country / market entry | 23 of 187 | 12% | 0% | typical company | Account Executive (12 Month Fixed-Term Contract) | ...els team is a fun, fast-growing group leading Airbnb’s expansion into the hotel sector. Operating with an entrepreneurial sp... |
| [ENVA](https://finance.yahoo.com/quote/ENVA) | Collections / credit losses | 4 of 33 | 12% | 0% | typical company | Contact Center Team Lead - Outbound Collections (Hybrid) | ...primary responsibility is to mentor and coach Outbound Collections Representatives to ensure success and a positive customer experience.... |
| [ROKU](https://finance.yahoo.com/quote/ROKU) | New product launch | 9 of 90 | 10% | 0% | typical company | Client Associate | ...ver deals to clients for Private Marketplace deals Own launch readiness by building launch cases, verifying flight accuracy, m... |
| [ESTC](https://finance.yahoo.com/quote/ESTC) | Restructuring / cost cutting | 31 of 322 | 10% | 1% | typical company | Account Executive Public Sector | ...y, observability, vector/traditional search, and cloud cost optimization Relationship Building: Adept at establishing credibili... |
| [S](https://finance.yahoo.com/quote/S) | Quality / FDA remediation | 14 of 166 | 8% | 0% | typical company | Director, Customer Experience, Partner Program | ...icting service priorities. Experience in cybersecurity MDR, managed SIEM, incident response, or technical profess... |
| [HIMS](https://finance.yahoo.com/quote/HIMS) | New plant / capacity build | 12 of 147 | 8% | 0% | typical company | Manager, Technical Services | ...ecuting process verification, cleaning validation, and technology transfer activities, driving process optimization, and resolvin... |

## Names in job ads that the SEC filings don't mention

Product-like names (version numbers, (R)/TM, CamelCase, "Project X") in 2+ postings that are NOT in the company's latest 10-K/10-Q text. Many are internal tools or ordinary trademarks; the ones that read like an unannounced product, market or partner are the leads.

| Ticker | Name | Postings | Example posting | Where it appears |
|---|---|---|---|---|
| [DASH](https://finance.yahoo.com/quote/DASH) | DashMart | 86 | Area Manager, DashMart - Atlanta | About the Team DashMart is a local-fulfillment center owned and operated by DoorDash, offering customers household ess... |
| [CRWV](https://finance.yahoo.com/quote/CRWV) | AstraZeneca | 10 | Engineering Manager, Weave - W&B | ...g been trusted by over 1,500 organizations — including AstraZeneca, Canva, Cohere, OpenAI, Meta, Snowflake, Square, Toyot... |
| [RKLB](https://finance.yahoo.com/quote/RKLB) | EcosimPro | 10 | Electric Propulsion Engineer II  | ...idation using test data using software such as Amesim, EcosimPro, Simulink, Simscape, or similar. Experience working on... |
| [SEZL](https://finance.yahoo.com/quote/SEZL) | NetworkPolicy | 8 | Senior Security Engineer, Network & Zero Trust | ...Deep, practical Kubernetes networking knowledge: CNI, NetworkPolicy semantics, DNS, ingress/egress — and experience rollin... |
| [UPST](https://finance.yahoo.com/quote/UPST) | MidSenior | 7 | Capital Markets Manager | ...t (unsecured PL, auto, HELOC) is a plus #LI-REMOTE #LI-MidSenior At Upstart, your base pay is one part of your total co... |
| [NET](https://finance.yahoo.com/quote/NET) | AppDev | 7 | Enterprise Account Executive | ...ying committees (Security, Networking, Infrastructure, AppDev, and Procurement) and close seven-figure agreements. E... |
| [SNOW](https://finance.yahoo.com/quote/SNOW) | CoCo | 7 | Senior Manager, Product Data Science | ...ools and functions (e.g., Cortex AI functions, Agents, CoCo) to accelerate product development and data-driven dec... |
| [SNOW](https://finance.yahoo.com/quote/SNOW) | DataScience | 7 | Solution Engineer | ...fields, or equivalent experience preferred. Masters in DataScience or Business Administration is a plus. - Experience wit... |
| [RKLB](https://finance.yahoo.com/quote/RKLB) | StarCCM | 7 | Principal Combustion Devices Engineer | ...r a PhD. Advanced proficiency in NX, ANSYS Mechanical, StarCCM, MATLAB and GD&T. Proficiency in niche software like:... |
| [TOST](https://finance.yahoo.com/quote/TOST) | DropWizard | 6 | Engineering Manager II, International - Americas Growth  | ...oservice architecture written using Java and Kotlin on DropWizard; we use AWS extensively, ranging from S3 to RDS to Dyn... |
| [TOST](https://finance.yahoo.com/quote/TOST) | FireHydrant | 6 | Senior Infrastructure Engineer, Compute & Storage Platform | ...dog and Splunk for monitoring and observability and on FireHydrant for alerting and incident response. Infrastructure Eng... |
| [OKTA](https://finance.yahoo.com/quote/OKTA) | JetBlue | 6 | Manager, Engineering | ...Over 7,950 organizations, including 20th Century Fox, JetBlue, Nordstrom, Slack, Teach for America and Twilio, trust... |
| [NBIS](https://finance.yahoo.com/quote/NBIS) | FlashInfer | 6 | Senior Applied Scientist, Efficient LLM Inference & Model Optimization | ..., SGLang, TensorRT-LLM, NVIDIA Dynamo, FlashAttention, FlashInfer, Triton, CUDA, or PyTorch internals. Experience applyi... |
| [PLTR](https://finance.yahoo.com/quote/PLTR) | DataFusion | 6 | Software Engineer – Query Engines | ...ficiently. We build on and extend Apache Spark, Apache DataFusion, and Apache Iceberg, bringing advances in open-source... |
| [SEZL](https://finance.yahoo.com/quote/SEZL) | LiveAgent | 5 | Colombia Customer Support Team Lead | ...perience in a related field. Familiarity with Zendesk, LiveAgent, or Jira is a plus. #Li-remote #Full-time... |
| [MDB](https://finance.yahoo.com/quote/MDB) | AppArmor | 5 | Senior Site Reliability Engineer, InfraSec | ...ntainerized workloads using Linux security mechanisms (AppArmor, SELinux, seccomp, cgroups) and eBPF-based tooling (Ci... |
| [DBX](https://finance.yahoo.com/quote/DBX) | CorpFleet | 5 | Senior Client Platform Engineer, Endpoint Platform & Automation | ...le Description As a Senior Client Platform Engineer on CorpFleet Engineering, you will lead the migration to FleetDM an... |
| [DBX](https://finance.yahoo.com/quote/DBX) | CorpInfra | 5 | Senior Client Platform Engineer, Endpoint Platform & Automation | ...shared ownership. You will partner with Security, IAM, CorpInfra, and support teams to resolve dependencies and make pr... |
| [BRZE](https://finance.yahoo.com/quote/BRZE) | StaircaseAI | 5 | Customer Success Platform Administrator | ...ntiment, or early-warning signal tooling (for example, StaircaseAI), or the ability to ramp on it quickly. Experience man... |
| [CRWV](https://finance.yahoo.com/quote/CRWV) | JunOS | 5 | Data Center Manager - Plano, TX | ...or other scripting languages Cisco IOS and/or Juniper JunOS Bachelor’s degree in information technology, computer... |
| [NBIS](https://finance.yahoo.com/quote/NBIS) | WideEP | 5 | Senior Applied Scientist, Efficient LLM Inference & Model Optimization | ...-of-experts models, including wide expert parallelism (WideEP). Study expert placement, load imbalance, and computat... |
| [NBIS](https://finance.yahoo.com/quote/NBIS) | SmoothQuant | 5 | Senior Machine Learning Engineer, LLM Inference Optimization | ...tion, FP8 , INT8 , INT4 , NVFP4 , MXFP4 , AWQ , GPTQ , SmoothQuant. Experience with distillation, speculative decoding, E... |
| [SNOW](https://finance.yahoo.com/quote/SNOW) | HoLs | 5 | Account Engineer | ...reusable, high-impact programs, such as Hands-on Labs (HoLs) and webinars, to educate a wide customer audience on... |
| [RKLB](https://finance.yahoo.com/quote/RKLB) | ScanSAR | 5 | Director, Radar Payload | ...p knowledge of SAR imaging modes (stripmap, spotlight, ScanSAR, TOPS) and processing algorithms for space-based platf... |
| [TOST](https://finance.yahoo.com/quote/TOST) | DynamoDb | 4 | Senior Software Engineer, Backend | ...ntend SPAs leveraging Tailwind, GraphQL and Storybook. DynamoDb & Postgres as core persistence data-storage layers. Da... |
| [DASH](https://finance.yahoo.com/quote/DASH) | DashOS | 4 | Director, Analytics, DashOS | About the Team DashOS is DoorDash’s platform for helping restaurants grow. It connects Marketplace, direct ordering,... |
| [HIMS](https://finance.yahoo.com/quote/HIMS) | CSPT | 4 | Manager, Sterile Operations (Night Shift) | ...Certified Compounded Sterile Preparation Technician® (CSPT®) or willingness to complete in the first year of empl... |
| [HIMS](https://finance.yahoo.com/quote/HIMS) | TrackWise | 4 | Document Control Associate | ...d migrate controlled documents from shared drives into TrackWise. This is a time-bound project role. It adds capacity s... |
| [LMND](https://finance.yahoo.com/quote/LMND) | SoHo | 4 | Sr. Data Scientist | ...ecord of applied data science - Ability to work in our SoHo, NYC office 3 days per week Please note that we are un... |
| [DDOG](https://finance.yahoo.com/quote/DDOG) | DatadogLife | 4 | Compensation Specialist | ...stack to manage complexity at scale. Learn more about #DatadogLife on Instagram, LinkedIn, and Datadog Learning Center. E... |
| [MDB](https://finance.yahoo.com/quote/MDB) | SuccessFactors | 4 | Compensation Analyst | ...velopment. Maintain compensation data and processes in SuccessFactors; perform audits and validation to identify discrepanci... |
| [KVYO](https://finance.yahoo.com/quote/KVYO) | IndeedGTM | 4 | Account Executive, Mid-Enterprise | ...covering our use of Covey here #LI-Hybrid #LI-BAILEY #IndeedGTM Massachusetts Applicants: It is unlawful in Massachuse... |
| [ASAN](https://finance.yahoo.com/quote/ASAN) | LookML | 4 | Analytical Engineer | ...than replace rigor. Exposure to Unity Catalog, Looker/LookML, or reverse-ETL/activation (Salesforce, Marketo, Gains... |
| [RKLB](https://finance.yahoo.com/quote/RKLB) | InSAR | 4 | Director, Radar Payload | ...earance Experience with advanced SAR techniques (GMTI, InSAR, polarimetry, bistatic SAR) from space platforms Knowl... |
| [RKLB](https://finance.yahoo.com/quote/RKLB) | InfluxDB | 4 | IT Systems Engineer II  | ...r other languages Experience with Promethius, Grafana, InfluxDB Advanced problem solving and analytical skills – able... |
| [RKLB](https://finance.yahoo.com/quote/RKLB) | Teamcenter 4 | 4 | Senior PLM Business Analyst II - Teamcenter Development | ...experience (12+ years work experience) Experience with Teamcenter 4 tier Architecture and AWC Architecture Experience with... |
| [AFRM](https://finance.yahoo.com/quote/AFRM) | Canada 5 | 3 | Software Engineer II - CIAM | ...security teammates. Base Pay Grade - L Equity Grade - Canada 5 Employees new to Affirm typically come in at the start... |
| [PAYO](https://finance.yahoo.com/quote/PAYO) | BambooHR | 3 | Global HR Operations Specialist | ...ills • Familiarity with HR systems (e.g., Zoho People, BambooHR, or similar) is a plus The Payoneer Ways of Working Ac... |
| [PAYO](https://finance.yahoo.com/quote/PAYO) | FormAssembly | 3 | Salesforce Engineer | ...earset, Azure DevOps, OwnBackup, DocuSign, Docomotion, FormAssembly, Varonis . • Familiarity with Event Monitoring , Priva... |
| [PAYO](https://finance.yahoo.com/quote/PAYO) | OwnBackup | 3 | Salesforce Engineer | ...s On experience with tools like Gearset, Azure DevOps, OwnBackup, DocuSign, Docomotion, FormAssembly, Varonis . • Famil... |

## New names since last week

| Ticker | Name | Postings | Example posting | Where it appears |
|---|---|---|---|---|
| [OSCR](https://finance.yahoo.com/quote/OSCR) | BenAdmin | 3 | Workplace Benefits Growth Manager | ...Enrollment & HR Tech Integration: Partner with leading BenAdmin (Benefits Administration) and enrollment technology pl... |
| [ESTC](https://finance.yahoo.com/quote/ESTC) | NodeJS 2 | 3 | Backend Software Engineer - Response Ops (Application Experience) | ...re successfully resolved. What You Bring 2+ years with NodeJS 2+ years with TypeScript 3+ years in backend software de... |
| [ESTC](https://finance.yahoo.com/quote/ESTC) | TypeScript 3 | 3 | Backend Software Engineer - Response Ops (Application Experience) | ...ved. What You Bring 2+ years with NodeJS 2+ years with TypeScript 3+ years in backend software development Proficiency in... |
| [NET](https://finance.yahoo.com/quote/NET) | AfroTech | 3 | Intern Program Manager (12 month contract) | ...nd major industry conferences such as Grace Hopper and AfroTech. Cultivate strong relationships with target university... |
| [AFRM](https://finance.yahoo.com/quote/AFRM) | KeyValue | 2 | Staff Software Engineer, Backend (Online Storage)  | ...he technical roadmap for our Databases (Relational and KeyValue) identifying opportunities to improve how we build, pr... |
| [KIND](https://finance.yahoo.com/quote/KIND) | AdOps | 2 | Vice President, Software Engineering - Monetization | ...ill partner closely with Product, Sales, Partnerships, AdOps, and Legal leadership to unify demand, modernize self-... |
| [UPST](https://finance.yahoo.com/quote/UPST) | OffSec | 1 | Principal Security Engineer | ...leader: deep expertise in one of AppSec, InfraSec, or OffSec, and working knowledge of the other two. You will lead... |
| [TOST](https://finance.yahoo.com/quote/TOST) | ElasticGraph | 1 | Full Stack Software Engineer II, Fintech Intelligence & Reporting | ...ir output. Nice to Haves Experience with OpenSearch or ElasticGraph. Experience with GraphQL schemas and queries. Experien... |
| [CHYM](https://finance.yahoo.com/quote/CHYM) | TechGarden | 1 | IT Support Technician | ...asks and provides support during business hours at the TechGarden. Autonomy and Growth Documentation Use: Can locate, un... |
| [DASH](https://finance.yahoo.com/quote/DASH) | Nylon 12 | 1 | 3D Printing Technician | ...als inventory (filament, resin, and SLS powder such as Nylon 12) including dry storage, reorder points, and purchasing... |
| [DASH](https://finance.yahoo.com/quote/DASH) | PreForm | 1 | 3D Printing Technician | ...ation Slicer fluency (Bambu Studio, PrusaSlicer, Cura, PreForm, or equivalent) and the ability to build and tune a pr... |
| [DASH](https://finance.yahoo.com/quote/DASH) | PrusaSlicer | 1 | 3D Printing Technician | ...pair, not just operation Slicer fluency (Bambu Studio, PrusaSlicer, Cura, PreForm, or equivalent) and the ability to buil... |
| [LYFT](https://finance.yahoo.com/quote/LYFT) | EcoBici | 1 | Executive Business Partner | ...vvy in Chicago, Bicing in Barcelona, Bixi in Montreal, EcoBici in Mexico City, and many more. You will handle the cal... |
| [PTON](https://finance.yahoo.com/quote/PTON) | TeamUp | 1 | Associate, Studio Experience - UK Studio | ...el and reschedule live productions for members through TeamUp, our reservation system, assisting them with any accou... |
| [PTON](https://finance.yahoo.com/quote/PTON) | LeakCanary | 1 | Senior Android Engineer | ...usage using tools such as Android Profiler, Perfetto, LeakCanary, and systrace; experience reducing cold/warm start tim... |
| [PTON](https://finance.yahoo.com/quote/PTON) | OkHttp | 1 | Senior Android Engineer | ...g experience with Room for local persistence, Retrofit/OkHttp for networking, managing offline-first architectures,... |
| [PTON](https://finance.yahoo.com/quote/PTON) | ProGuard | 1 | Senior Android Engineer | ...ild variants and product flavors, managing signing and ProGuard/R8 configurations, and deploying releases through CI/C... |
| [PTON](https://finance.yahoo.com/quote/PTON) | WorkManager | 1 | Senior Android Engineer | ...ing and leveraging Jetpack and platform APIs including WorkManager for background processing, Push Notifications (FCM), p... |
| [HIMS](https://finance.yahoo.com/quote/HIMS) | MedisourceRx | 1 | Quality Specialist  | ...nd making quality care more accessible and affordable. MedisourceRx is our FDA-registered 503B Outsourcing Facility, manuf... |
| [NET](https://finance.yahoo.com/quote/NET) | MarketScapes | 1 | Analyst Relations Director | ...ding Gartner Magic Quadrants, Forrester Wave’s and IDC MarketScapes. Work with product marketing and sales leaders to deve... |
| [NET](https://finance.yahoo.com/quote/NET) | AvaTax | 1 | Principal Oracle Finance Lead | ...ication(s). Nice-to-Have Skills Direct experience with AvaTax, RevPro and Kyriba . Experience navigating a large-sca... |
| [OKTA](https://finance.yahoo.com/quote/OKTA) | KuppingerCole | 1 | Director, Product Marketing - Analyst Relations & Market Influence | ...rtner, Forrester, IDC) and specialized boutique firms (KuppingerCole, Omdia, SACR). Manage ongoing dialogues, shape perspec... |
| [OKTA](https://finance.yahoo.com/quote/OKTA) | TrustRadius | 1 | Director, Product Marketing - Analyst Relations & Market Influence | ...for peer review platforms (Gartner Peer Insights, G2, TrustRadius), aligning with Customer Marketing and Demand Gen lead... |
| [OKTA](https://finance.yahoo.com/quote/OKTA) | ProdSec | 1 | Manager, Software Engineering in Test | ...d threat analysis shape the product early Partner with ProdSec on adversarial testing and threat models; partner with... |
| [OKTA](https://finance.yahoo.com/quote/OKTA) | SecuresAI | 1 | Manager, Software Engineering in Test | The Okta SecuresAI Team The SecuresAI pillar builds Okta for AI Agents: the products that let enterprises discover, reg... |
| [KVYO](https://finance.yahoo.com/quote/KVYO) | WeChat | 1 | Head of Marketing, Asia | ...d partner ecosystems specific to China and Japan (e.g. WeChat, Baidu, LINE, and local partner and agency landscapes)... |
| [AMPL](https://finance.yahoo.com/quote/AMPL) | RudderStack | 1 | Partner Strategy Architect | ...th partners like AWS, Databricks, Snowflake, Snowplow, RudderStack, Braze, and whiteboard how Amplitude fits into their s... |
| [CRWV](https://finance.yahoo.com/quote/CRWV) | Haystack | 1 | Senior Controls Systems Engineer, Facilities Command Center | ...normalization or tagging standard (for example Project Haystack, Brick, or a comparable semantic model) across multipl... |
| [NBIS](https://finance.yahoo.com/quote/NBIS) | FloEFD | 1 | Mechanical & Thermal Engineer | ...ols (e.g., SW Flow Simulation, Ansys Fluent, Simcenter FloEFD or similar). • Strong understanding of thermal managem... |
| [NBIS](https://finance.yahoo.com/quote/NBIS) | SalesOps | 1 | Revenue Operations Manager - Tavily | ...needs a ruling or a fix, and the person who turns our SalesOps processes from design into practice. You’ll report to... |

## Open top seats (CFO, controller, GC, quality head, interim roles)

| Ticker | Seat | Postings | Location | First seen |
|---|---|---|---|---|
| [MDB](https://finance.yahoo.com/quote/MDB) | [VP, Corporate Controller](https://www.mongodb.com/careers/job/?gh_jid=8256571) | 1 | Palo Alto; San Francisco | 2026-12-17 |
| [NU](https://finance.yahoo.com/quote/NU) | [CFO of NuColombia](https://jobs.ashbyhq.com/nubank/8aa0d342-de4d-4d09-b4fa-1e4897738670) | 1 | Bogota | 2026-12-17 |
| [PAYO](https://finance.yahoo.com/quote/PAYO) | [Treasurer, PAYO Digital Bank](https://www.payoneer.com/careers/position/8210294/?gh_jid=8210294) | 1 | New York, US | 2026-12-17 |
| [DDOG](https://finance.yahoo.com/quote/DDOG) | [VP, Investor Relations](https://careers.datadoghq.com/detail/8243782/?gh_jid=8243782) | 1 | New York, New York, USA | 2026-12-17 |
| [HOOD](https://finance.yahoo.com/quote/HOOD) | [Chief Compliance Officer, RH Lithuania](https://boards.greenhouse.io/robinhood/jobs/8447266?t=gh_src=&gh_jid=8447266) | 1 | Vilnius, Lithuania | 2026-12-17 |
| [HOOD](https://finance.yahoo.com/quote/HOOD) | [Investor Relations, Senior Manager](https://boards.greenhouse.io/robinhood/jobs/8447883?t=gh_src=&gh_jid=8447883) | 1 | Menlo Park, CA | 2026-12-17 |
| [OMDA](https://finance.yahoo.com/quote/OMDA) | [Chief Revenue Officer](https://job-boards.greenhouse.io/omadahealth/jobs/7816243) | 1 | Remote, USA | 2026-12-17 |
| [SOFI](https://finance.yahoo.com/quote/SOFI) | [Investor Relations Manager](https://sofi.com/careers/job/8232873003?gh_jid=8232873003) | 1 | New York City - NY; San Francisco - CA  | 2026-12-17 |

## Pulled postings (freezes and cancelled projects)

| Ticker | Postings last week | Pulled | New | Pulled roles by theme |
|---|---|---|---|---|
| [CHYM](https://finance.yahoo.com/quote/CHYM) | 77 | 6 (8%) | 5 | Restructuring / cost cutting 3 |
| [BRZE](https://finance.yahoo.com/quote/BRZE) | 400 | 29 (7%) | 6 | AI build-out 4, New product launch 3 |

## Posted pay moves (median of posted salary ranges)

- VITL: median posted pay -15% ($140,000 -> $118,750)

## What the typical company is hiring for

| Theme | Typical share of postings | Companies with any | Most |
|---|---|---|---|
| Restructuring / cost cutting | 0.6% | 38 | ESTC 10% |
| Collections / credit losses | 0.0% | 22 | ENVA 12% |
| Quality / FDA remediation | 0.0% | 27 | HIMS 15% |
| Accounting controls / restatement fixes | 0.0% | 18 | CRWV 5% |
| ERP / systems cutover | 0.0% | 15 | COCO 7% |
| M&A integration | 0.0% | 13 | LIF 3% |
| Separation / spin-off prep | 0.0% | 7 | NBIS 2% |
| New product launch | 0.0% | 30 | DOCS 14% |
| New plant / capacity build | 0.0% | 8 | HIMS 8% |
| New country / market entry | 0.0% | 24 | SPT 18% |
| Pricing / revenue management | 0.0% | 23 | COCO 14% |
| Investigations / regulators | 0.0% | 25 | SOFI 4% |
| Wind-down / exits | 0.0% | 13 | NBIS 5% |
| AI build-out | 18.6% | 60 | ROKU 62% |

## Run status

67 companies read, 3 didn't load. SEC filings compared for 46 companies.

Didn't load (fix the board word in jobs_teardown.yaml, or delete the line): DXCM (Workday answered 429); PODD (Workday answered 429); TNDM (Workday answered 429)

Sources: public Greenhouse, Lever, Ashby and Workday job-board feeds; SEC EDGAR filings. Phrase lists and companies: jobs_teardown.yaml. Guide: JOBS_TEARDOWN.md.
