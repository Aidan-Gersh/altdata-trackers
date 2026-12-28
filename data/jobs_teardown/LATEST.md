# Job posting teardown: 2026-12-28

What companies are hiring people to DO, read from the full text of every open job posting (11,256 postings at 67 listed companies). Themes, spikes, product names the SEC filings don't mention, open top seats, pulled roles.

<!-- why:start -->
> **Why it matters** (what the flags below usually mean, the likely reasons, and what each one means for you. Rule-based and free; edit `why.yaml` to change it.)
>
> **How this data works:** Job ads are the one place companies describe their plans in detail before they tell investors: to hire, they must say what the person will DO. A wave of "collections" or "loss mitigation" roles is a lender bracing for credit losses; "CAPA" and "warning letter" mean an FDA problem being fixed; "S/4HANA cutover" means an ERP go-live (a classic cause of missed quarters); "transition services agreement" means a spin-off or sale is being prepared; a product name with a version number that the 10-K doesn't mention is often an unannounced launch. Postings are cheap to put up and pull down, so one week is a lead and 3+ weeks is a signal.
>
> - **Collections / credit-loss hiring spike** (ENVA, OPRT). _Likely why:_ (1) delinquencies are rising and the lender is staffing up to work bad loans (most common for consumer lenders and BNPL); (2) loan growth: more loans need more servicing even at flat loss rates; (3) bringing outsourced collections in-house (a cost move, not a credit one). _What it means for you:_ Short lead for lenders and fintechs: hiring leads reported charge-offs by roughly 1-2 quarters. For a restructuring lens, it is an early stress read on that borrower base. _Check next:_ Compare with loan growth in the last 10-Q and the monthly master-trust (ABS) delinquency data if it has one.
> - **Restructuring / cost-cutting hiring** (ESTC, SEZL). _Likely why:_ (1) a cost program already planned but not yet announced; (2) a turnaround team after a miss; (3) lender reporting / 13-week cash flow roles = liquidity is tight (restructuring tell). _What it means for you:_ Mixed for a short (cost cuts can lift margins); a clear lead for restructuring if the ads mention liquidity, covenants or lenders. _Check next:_ Read the example sentence; liquidity/lender words matter more than generic "transformation".
> - **Quality / FDA remediation hiring** (HIMS, S). _Likely why:_ (1) an FDA inspection (Form 483) or warning letter being fixed; (2) a recall clean-up; (3) normal growth of a quality team at a scaling device maker. _What it means for you:_ Short lead for medtech: remediation costs margin, slows launches and sometimes halts shipments. _Check next:_ Search FDA warning letters and data/device_complaints/ for the company; look for "483" or "warning letter" in the example.
> - **CFO / controller / GC seat open** (MDB, NU, PAYO). _Likely why:_ (1) normal turnover or growth (a divisional controller is routine); (2) a planned exit not yet announced; (3) someone left in a hurry (an "interim" title is the tell). _What it means for you:_ Short lead only for top seats (CFO, CAO, GC) not yet announced; the backtest showed CFO exits matter most with other red flags. _Check next:_ Check the last 8-K item 5.02 and data/exits/. Group, divisional and plant controllers are noise.
> - **Product name not in SEC filings** (DASH, LYFT, NBIS, SNOW, RKLB +16 more). _Likely why:_ (1) an internal tool or system name (most common, ignore); (2) an ordinary brand too small for the 10-K; (3) an unannounced product, model, market or partner (the lead). _What it means for you:_ Only (3) matters. An unannounced product that changes revenue mix is a long catalyst; a quiet replacement of a flagship can be a short. _Check next:_ Search the name with the company name in news and the USPTO (data/trademarks_domains/).
> - **Your watch word in job ads** (COCO). _Likely why:_ The posting describes work on that product, market or problem. _What it means for you:_ What they hire for on your thesis variable tells you what management is actually working on. _Check next:_ Track the count weekly in data/jobs_teardown/ (watch words line).
> - _...and 2 more signal types; see why.yaml._
<!-- why:end -->

## Your names

**PODD**
- PODD: job board didn't load this week (Workday answered 429). For Workday sites blocked from GitHub, run `python jobs_teardown.py --only PODD` on your Mac.

**COCO**
- COCO: 14 open postings on greenhouse (14 with full text); 1 new, 1 pulled since last week.
- Themes: Pricing / revenue management 2 (14% vs typical 0%); ERP / systems cutover 1 (7% vs typical 0%); Quality / FDA remediation 1 (7% vs typical 0%)
  - Pricing / revenue management, e.g. *Director, Sales Commercialization*: "...with Category Management, Marketing, Sales Operations, Revenue Management, Inventory Management, and DSD leadership to ensure co..."
  - ERP / systems cutover, e.g. *Director, Data Engineering & Integrations*: "...chain modules using standard connectors; SAP HANA and S/4HANA data models. • Databases & Scripting: Strong foundatio..."
  - Quality / FDA remediation, e.g. *Quality Manager*: "...gation and effective corrective and preventive action (CAPA). The role combines hands-on factory engagement, disci..."
- Watch words: Costco 1, pricing 1, margin 1, supply 7
  - "Costco" in *Senior Manager, Strategic Accounts (Costco East & Canada)*: "Senior Manager, Strategic Accounts (Costco East & Canada) . Part of Something Bigger: We’re committed to uplifting t..."
  - "pricing" in *Head of Retail Sales Germany m/w/d*: "...nce and Petrol customers. Negotiate annual agreements, pricing and promotional plans. Drive distribution, visibility..."
  - "margin" in *Director, Product Strategy and Innovation*: "...ring strategic fit, consumer proposition, feasibility, margin, complexity, and speed to shelf. Provide clear decisio..."
  - "supply" in *Director, Data Engineering & Integrations*: "...AP: SAP ECC data extraction across finance, sales, and supply chain modules using standard connectors; SAP HANA and..."
- Watch words in no posting: coconut, private label, Copra, Philippines, Indonesia, Sri Lanka, Treats, Walmart, freight, procurement
- Pulled this week: 1 (no tracked theme): Social Media Producer

## Theme spikes (hiring far above normal for a theme)

| Ticker | Theme | Postings | Share | Normal | Compared with | Example posting | What it says |
|---|---|---|---|---|---|---|---|
| [SPT](https://finance.yahoo.com/quote/SPT) | New country / market entry | 4 of 21 | 19% | 0% | typical company | Account Executive, Enterprise | ...our customers and where we can expand our offerings by expansion into new business units or increasing utilization of our pl... |
| [HIMS](https://finance.yahoo.com/quote/HIMS) | Quality / FDA remediation | 23 of 142 | 16% | 0% | typical company | Manager, Technical Services | ...t the site. - Drive corrective and preventive actions (CAPA) to closure, and verify effectiveness of implemented c... |
| [PTON](https://finance.yahoo.com/quote/PTON) | New product launch | 7 of 56 | 12% | 0% | typical company | Dimensional & Metrology Engineer III | ...ns on prototypes to resolve field failures and improve NPI success Partner with Supplier Quality and Hardware tea... |
| [ABNB](https://finance.yahoo.com/quote/ABNB) | New country / market entry | 23 of 198 | 12% | 0% | typical company | Account Executive (12 Month Fixed-Term Contract) | ...els team is a fun, fast-growing group leading Airbnb’s expansion into the hotel sector. Operating with an entrepreneurial sp... |
| [LMND](https://finance.yahoo.com/quote/LMND) | Pricing / revenue management | 6 of 57 | 11% | 0% | typical company | Senior Insurance Product Manager, Property | ...ners product in new states, from market evaluation and pricing strategy to regulatory approval and go-live - Take products fro... |
| [ENVA](https://finance.yahoo.com/quote/ENVA) | Collections / credit losses | 3 of 29 | 10% | 0% | typical company | Contact Center Team Lead - Outbound Collections (Hybrid) | ...primary responsibility is to mentor and coach Outbound Collections Representatives to ensure success and a positive customer experience.... |
| [ROKU](https://finance.yahoo.com/quote/ROKU) | New product launch | 9 of 93 | 10% | 0% | typical company | Client Associate | ...ver deals to clients for Private Marketplace deals Own launch readiness by building launch cases, verifying flight accuracy, m... |
| [HIMS](https://finance.yahoo.com/quote/HIMS) | New plant / capacity build | 12 of 142 | 8% | 0% | typical company | Manager, Technical Services | ...ecuting process verification, cleaning validation, and technology transfer activities, driving process optimization, and resolvin... |
| [ESTC](https://finance.yahoo.com/quote/ESTC) | Restructuring / cost cutting | 28 of 315 | 9% | 1% | typical company | Emerging Enterprise Account Executive, West | ...bility, security, vector/traditional search, and cloud cost optimization. Collaborative mindset & coachability: A learner who p... |
| [S](https://finance.yahoo.com/quote/S) | Quality / FDA remediation | 13 of 158 | 8% | 0% | typical company | Partner Solutions Engineer - Japan | ...Previous experience as a practitioner at an MSSP, MSP, MDR, or IR partner, or in a SOC. Strong familiarity with E... |
| [SEZL](https://finance.yahoo.com/quote/SEZL) | Restructuring / cost cutting | 11 of 126 | 9% | 1% | typical company | Principal Infrastructure Engineer | ...rove cloud cost efficiency through technical changes : right-size resources, improve utilization, tune autoscaling and... |
| [OPRT](https://finance.yahoo.com/quote/OPRT) | Collections / credit losses | 4 of 49 | 8% | 0% | typical company | AI Conversation Specialist (R14410) | ...s and support revenue growth, conversion optimization, loss mitigation, and operational performance. What You'll Do Your day-... |

## Names in job ads that the SEC filings don't mention

Product-like names (version numbers, (R)/TM, CamelCase, "Project X") in 2+ postings that are NOT in the company's latest 10-K/10-Q text. Many are internal tools or ordinary trademarks; the ones that read like an unannounced product, market or partner are the leads.

| Ticker | Name | Postings | Example posting | Where it appears |
|---|---|---|---|---|
| [DASH](https://finance.yahoo.com/quote/DASH) | DashMart | 90 | Area Manager, DashMart - Atlanta | About the Team DashMart is a local-fulfillment center owned and operated by DoorDash, offering customers household ess... |
| [LYFT](https://finance.yahoo.com/quote/LYFT) | WeRoad | 13 | Account Manager, Hospitality Sales | ...ssistance program Learning & Development opportunities WeRoad partnership Lyft highly values having employees workin... |
| [NBIS](https://finance.yahoo.com/quote/NBIS) | FlashInfer | 10 | Senior Applied Scientist, Efficient LLM Inference & Model Optimization | ..., SGLang, TensorRT-LLM, NVIDIA Dynamo, FlashAttention, FlashInfer, Triton, CUDA, or PyTorch internals. Experience applyi... |
| [SNOW](https://finance.yahoo.com/quote/SNOW) | DataScience | 10 | Senior Solution Engineer | ...fields, or equivalent experience preferred. Masters in DataScience or Business Administration is a plus. - Experience wit... |
| [RKLB](https://finance.yahoo.com/quote/RKLB) | EcosimPro | 10 | Electric Propulsion Engineer II  | ...idation using test data using software such as Amesim, EcosimPro, Simulink, Simscape, or similar. Experience working on... |
| [CRWV](https://finance.yahoo.com/quote/CRWV) | AstraZeneca | 9 | Engineering Manager, Weave - W&B | ...g been trusted by over 1,500 organizations — including AstraZeneca, Canva, Cohere, OpenAI, Meta, Snowflake, Square, Toyot... |
| [NBIS](https://finance.yahoo.com/quote/NBIS) | WideEP | 9 | Senior Applied Scientist, Efficient LLM Inference & Model Optimization | ...-of-experts models, including wide expert parallelism (WideEP). Study expert placement, load imbalance, and computat... |
| [SEZL](https://finance.yahoo.com/quote/SEZL) | NetworkPolicy | 8 | Senior Security Engineer, Network & Zero Trust | ...Deep, practical Kubernetes networking knowledge: CNI, NetworkPolicy semantics, DNS, ingress/egress — and experience rollin... |
| [NET](https://finance.yahoo.com/quote/NET) | AppDev | 7 | Enterprise Account Executive | ...ying committees (Security, Networking, Infrastructure, AppDev, and Procurement) and close seven-figure agreements. E... |
| [RKLB](https://finance.yahoo.com/quote/RKLB) | InfluxDB | 7 | Ground Software Engineer II | ...d/or Rust Frontend – Typescript and Angular Database – InfluxDB, PostgreSQL, or equivalent Experience with end-to-end... |
| [RKLB](https://finance.yahoo.com/quote/RKLB) | StarCCM | 7 | Principal Combustion Devices Engineer | ...r a PhD. Advanced proficiency in NX, ANSYS Mechanical, StarCCM, MATLAB and GD&T. Proficiency in niche software like:... |
| [UPST](https://finance.yahoo.com/quote/UPST) | MidSenior | 6 | Senior Enterprise Security Engineer | ...nness to future people leadership paths #LI-REMOTE #LI-MidSenior At Upstart, your base pay is one part of your total co... |
| [TOST](https://finance.yahoo.com/quote/TOST) | DropWizard | 6 | Engineering Manager II, International - Americas Growth  | ...oservice architecture written using Java and Kotlin on DropWizard; we use AWS extensively, ranging from S3 to RDS to Dyn... |
| [TOST](https://finance.yahoo.com/quote/TOST) | FireHydrant | 6 | Senior Infrastructure Engineer, Compute & Storage Platform | ...dog and Splunk for monitoring and observability and on FireHydrant for alerting and incident response. Infrastructure Eng... |
| [OKTA](https://finance.yahoo.com/quote/OKTA) | JetBlue | 6 | Manager, Engineering | ...Over 7,950 organizations, including 20th Century Fox, JetBlue, Nordstrom, Slack, Teach for America and Twilio, trust... |
| [PLTR](https://finance.yahoo.com/quote/PLTR) | DataFusion | 6 | Software Engineer – Query Engines | ...ficiently. We build on and extend Apache Spark, Apache DataFusion, and Apache Iceberg, bringing advances in open-source... |
| [SNOW](https://finance.yahoo.com/quote/SNOW) | CoCo | 6 | Senior Manager, Product Data Science | ...ools and functions (e.g., Cortex AI functions, Agents, CoCo) to accelerate product development and data-driven dec... |
| [SEZL](https://finance.yahoo.com/quote/SEZL) | LiveAgent | 5 | Colombia Customer Support Team Lead | ...perience in a related field. Familiarity with Zendesk, LiveAgent, or Jira is a plus. What Makes Working at Sezzle Aweso... |
| [DASH](https://finance.yahoo.com/quote/DASH) | DashMarts | 5 | Associate Manager - Dashmart, Operational Analytics | ...our first-party and third-party operations businesses. DashMarts are our first-party offering designed to provide on-de... |
| [MDB](https://finance.yahoo.com/quote/MDB) | AppArmor | 5 | Senior Site Reliability Engineer, InfraSec | ...ntainerized workloads using Linux security mechanisms (AppArmor, SELinux, seccomp, cgroups) and eBPF-based tooling (Ci... |
| [DBX](https://finance.yahoo.com/quote/DBX) | CorpFleet | 5 | Senior Client Platform Engineer, Endpoint Platform & Automation | ...le Description As a Senior Client Platform Engineer on CorpFleet Engineering, you will lead the migration to FleetDM an... |
| [DBX](https://finance.yahoo.com/quote/DBX) | CorpInfra | 5 | Senior Client Platform Engineer, Endpoint Platform & Automation | ...shared ownership. You will partner with Security, IAM, CorpInfra, and support teams to resolve dependencies and make pr... |
| [NBIS](https://finance.yahoo.com/quote/NBIS) | FlashAttention | 5 | Senior Applied Scientist, Efficient LLM Inference & Model Optimization | ...rience with vLLM, SGLang, TensorRT-LLM, NVIDIA Dynamo, FlashAttention, FlashInfer, Triton, CUDA, or PyTorch internals. Exper... |
| [NBIS](https://finance.yahoo.com/quote/NBIS) | SmoothQuant | 5 | Senior Machine Learning Engineer, LLM Inference Optimization | ...tization, FP8, INT8, INT4, NVFP4, MXFP4, AWQ, GPTQ, or SmoothQuant. Experience with distillation, speculative decoding, E... |
| [SNOW](https://finance.yahoo.com/quote/SNOW) | HoLs | 5 | Account Engineer | ...reusable, high-impact programs, such as Hands-on Labs (HoLs) and webinars, to educate a wide customer audience on... |
| [RKLB](https://finance.yahoo.com/quote/RKLB) | ScanSAR | 5 | Director, Radar Payload | ...p knowledge of SAR imaging modes (stripmap, spotlight, ScanSAR, TOPS) and processing algorithms for space-based platf... |
| [TOST](https://finance.yahoo.com/quote/TOST) | DynamoDb | 4 | Senior Software Engineer, Backend | ...ntend SPAs leveraging Tailwind, GraphQL and Storybook. DynamoDb & Postgres as core persistence data-storage layers. Da... |
| [DASH](https://finance.yahoo.com/quote/DASH) | DashOS | 4 | Director, Analytics, DashOS | About the Team DashOS is DoorDash’s platform for helping restaurants grow. It connects Marketplace, direct ordering,... |
| [HIMS](https://finance.yahoo.com/quote/HIMS) | TrackWise | 4 | Document Control Associate | ...d migrate controlled documents from shared drives into TrackWise. This is a time-bound project role. It adds capacity s... |
| [LMND](https://finance.yahoo.com/quote/LMND) | SoHo | 4 | Sr. Data Scientist | ...ecord of applied data science - Ability to work in our SoHo, NYC office 3 days per week Please note that we are un... |
| [DDOG](https://finance.yahoo.com/quote/DDOG) | DatadogLife | 4 | Compensation Specialist | ...stack to manage complexity at scale. Learn more about #DatadogLife on Instagram, LinkedIn, and Datadog Learning Center. E... |
| [RBRK](https://finance.yahoo.com/quote/RBRK) | AvePoint | 4 | Account Executive, M365 Product Specialist | ...has sold in this exact space before, at a company like AvePoint, CoreView, or Keepit, and understands both the buyer a... |
| [RBRK](https://finance.yahoo.com/quote/RBRK) | CoreView | 4 | Account Executive, M365 Product Specialist | ...n this exact space before, at a company like AvePoint, CoreView, or Keepit, and understands both the buyer and the com... |
| [RBRK](https://finance.yahoo.com/quote/RBRK) | OneDrive | 4 | Sales Engineer (Presales) - SaaS | ...understanding of Microsoft 365 (Exchange, SharePoint, OneDrive, Teams), and ideally Salesforce and/or Google Workspac... |
| [KVYO](https://finance.yahoo.com/quote/KVYO) | IndeedGTM | 4 | Account Executive, Mid-Enterprise | ...covering our use of Covey here #LI-Hybrid #LI-BAILEY #IndeedGTM Massachusetts Applicants: It is unlawful in Massachuse... |
| [ASAN](https://finance.yahoo.com/quote/ASAN) | LookML | 4 | Analytical Engineer | ...than replace rigor. Exposure to Unity Catalog, Looker/LookML, or reverse-ETL/activation (Salesforce, Marketo, Gains... |
| [CRWV](https://finance.yahoo.com/quote/CRWV) | JunOS | 4 | Data Center Manager - Plano, TX | ...or other scripting languages Cisco IOS and/or Juniper JunOS Bachelor’s degree in information technology, computer... |
| [RKLB](https://finance.yahoo.com/quote/RKLB) | Teamcenter 4 | 4 | Senior PLM Business Analyst II - Teamcenter Development | ...experience (12+ years work experience) Experience with Teamcenter 4 tier Architecture and AWC Architecture Experience with... |
| [PAYO](https://finance.yahoo.com/quote/PAYO) | FormAssembly | 3 | Salesforce Engineer | ...earset, Azure DevOps, OwnBackup, DocuSign, Docomotion, FormAssembly, Varonis . • Familiarity with Event Monitoring , Priva... |
| [PAYO](https://finance.yahoo.com/quote/PAYO) | OwnBackup | 3 | Salesforce Engineer | ...s On experience with tools like Gearset, Azure DevOps, OwnBackup, DocuSign, Docomotion, FormAssembly, Varonis . • Famil... |

## New names since last week

| Ticker | Name | Postings | Example posting | Where it appears |
|---|---|---|---|---|
| [LYFT](https://finance.yahoo.com/quote/LYFT) | WeRoad | 13 | Account Manager, Hospitality Sales | ...ssistance program Learning & Development opportunities WeRoad partnership Lyft highly values having employees workin... |
| [ROKU](https://finance.yahoo.com/quote/ROKU) | DoubleVerify | 2 | Account Manager | ...PMP Video campaigns Knowledge of verification vendors (DoubleVerify, Integral Ad Science, Nielsen, etc.) Knowledge of 3rd... |
| [HOOD](https://finance.yahoo.com/quote/HOOD) | BbRH | 1 | Markets & Risk Operations Specialist | ...derivatives products offered by Bitstamp by Robinhood (BbRH), so we can serve global institutional and retail clie... |
| [DASH](https://finance.yahoo.com/quote/DASH) | SuiteProficiency | 1 | Premium Onboarding Partner (POP) | ...esforce (or other CRM software), Microsoft Suite and G SuiteProficiency in Excel (can perform complex functions)Experience pro... |
| [DASH](https://finance.yahoo.com/quote/DASH) | SuiteExperience | 1 | Premium Resolution Partner (PRP) | ...esforce (or other CRM software), Microsoft suite and G SuiteExperience providing advisory and partnership-level support throu... |
| [PINS](https://finance.yahoo.com/quote/PINS) | PgMs | 1 | Sr. Staff Technical Program Manager, Monetization | ...and methodologies for the broader TPM org, and mentor PgMs and ICs across the company. What We’re Looking For Min... |
| [CART](https://finance.yahoo.com/quote/CART) | TripActions | 1 | Senior Executive Assistant | ...ks Experience using Google Suite, Expensify and Navan (TripActions) A college or vocational degree, or equivalent experie... |
| [PTON](https://finance.yahoo.com/quote/PTON) | Kaizen 4 | 1 | Senior Manufacturing Quality Engineer | ...nd resulting correct and preventative action plans. 3. Kaizen 4. Creating and maintaining data tracking and KPI analys... |
| [LMND](https://finance.yahoo.com/quote/LMND) | Minimaal 3 | 1 | Schadebehandelaar Particulier (Inboedel & Opstal) 36–40 uur | ...e onze processen continu verbeteren. Wat zoeken wij? - Minimaal 3 jaar ervaring als schadebehandelaar. Ervaring met inbo... |
| [DDOG](https://finance.yahoo.com/quote/DDOG) | RingCentral | 1 | Senior Enterprise IT Support | ...pace and applications such as Slack, Zoom, Confluence, RingCentral, and Jamf. You communicate clearly in writing and verb... |
| [MDB](https://finance.yahoo.com/quote/MDB) | OpenSSL | 1 | Associate Technical Services Engineer | ...such as curl, dig, nslookup, traceroute, tcpdump, and OpenSSL Supporting cloud-based or Software as a Service (SaaS)... |
| [NET](https://finance.yahoo.com/quote/NET) | SerDes | 1 | Senior Network Hardware Engineer | ...nd router silicon (ASICs, TCAMs, buffer architectures, SerDes, packet pipelines) Experience with Optical Line System... |
| [NET](https://finance.yahoo.com/quote/NET) | OpenTSDB | 1 | Systems Reliability Engineer (SRE), Edge | ...or Apache SQL databases Time series databases such as OpenTSDB, Graphite, Prometheus or Grafana Consul Bonus Points E... |
| [GTLB](https://finance.yahoo.com/quote/GTLB) | RubyGems | 1 | Staff Software Engineer, Security Platform: Dependency Firewall and Build Security | ...face. This includes ecosystems like npm, Maven, PyPI, RubyGems, and Go modules, as well as registries that follow Ope... |
| [GTLB](https://finance.yahoo.com/quote/GTLB) | Dax 40 | 1 | Strategic Pursuits Account Executive, DACH | ...argest prospective customers in your market, primarily Dax 40 companies that don’t use GitLab today. Reporting to th... |
| [IOT](https://finance.yahoo.com/quote/IOT) | MidWest | 1 | Regional Sales Director, Enterprise Select (MidWest) | ...s a remote position open to candidates residing in the MidWest region. This position requires travel up to 50% of the... |
| [RBRK](https://finance.yahoo.com/quote/RBRK) | MarketScape | 1 | Analyst Relations Manager  | ...market, including Magic Quadrant, Forrester Wave, IDC MarketScape and other analyst evaluations Bring your existing anal... |
| [KVYO](https://finance.yahoo.com/quote/KVYO) | CiCi | 1 | Large Enterprise Account Executive, Hospitality | ...e team. Restaurant and hotel brands such as Red Robin, CiCi's Pizza, Honeygrow, Dishoom and Proper Hotels use Klav... |
| [CRWV](https://finance.yahoo.com/quote/CRWV) | RedFish | 1 | Engineering Manager, Operations | ...lity, availability, and serviceability of the MetalDev RedFish services in production environment, ensuring that the... |
| [CRWV](https://finance.yahoo.com/quote/CRWV) | OpenConfig | 1 | Senior Network Automation & Observability Engineer II | ...olling to model-driven streaming telemetry (gNMI, YANG/OpenConfig), including collector design, metric normalization, an... |
| [SNOW](https://finance.yahoo.com/quote/SNOW) | FineBI | 1 | Principal Solution Engineer | ...护法》、《数据安全法》、数据出境相关规定)及云安全。 ● 熟悉 BI 工具(Tableau、Power BI、FineBI 等)、数据建模及 dbt 等开源生态。 ● 与全球及本地系统集成商合作的经验。 ● 有企业级 SaaS 销售... |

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
| [BRZE](https://finance.yahoo.com/quote/BRZE) | 377 | 26 (7%) | 35 | ERP / systems cutover 5, AI build-out 1 |

## Posted pay moves (median of posted salary ranges)

- LMND: median posted pay -13% ($146,250 -> $127,500)
- SEZL: median posted pay -11% ($191,250 -> $170,000)
- NU: median posted pay +14% ($237,000 -> $270,000)

## What the typical company is hiring for

| Theme | Typical share of postings | Companies with any | Most |
|---|---|---|---|
| Restructuring / cost cutting | 0.5% | 38 | ESTC 9% |
| Collections / credit losses | 0.0% | 20 | ENVA 10% |
| Quality / FDA remediation | 0.0% | 28 | HIMS 16% |
| Accounting controls / restatement fixes | 0.0% | 18 | CRWV 5% |
| ERP / systems cutover | 0.0% | 15 | COCO 7% |
| M&A integration | 0.0% | 13 | LIF 3% |
| Separation / spin-off prep | 0.0% | 6 | NBIS 2% |
| New product launch | 0.2% | 31 | DOCS 14% |
| New plant / capacity build | 0.0% | 7 | HIMS 8% |
| New country / market entry | 0.0% | 23 | SPT 19% |
| Pricing / revenue management | 0.0% | 23 | COCO 14% |
| Investigations / regulators | 0.0% | 25 | SOFI 4% |
| Wind-down / exits | 0.0% | 13 | NBIS 5% |
| AI build-out | 18.6% | 59 | ROKU 61% |

## Run status

67 companies read, 3 didn't load. SEC filings compared for 46 companies.

Didn't load (fix the board word in jobs_teardown.yaml, or delete the line): DXCM (Workday answered 429); PODD (Workday answered 429); TNDM (Workday answered 429)

Sources: public Greenhouse, Lever, Ashby and Workday job-board feeds; SEC EDGAR filings. Phrase lists and companies: jobs_teardown.yaml. Guide: JOBS_TEARDOWN.md.
