# Distressed company watch: 2026-12-14

Filings from 2026-11-14 to 2026-12-14, searched in SEC full text. 299 listed companies showed at least one warning sign. Ranked by distress score (sum of the weights of their different signs; see distress_signals.yaml). **NEW** = first time this filing was flagged.

<!-- why:start -->
> **Why it matters** (what the flags below usually mean, the likely reasons, and what each one means for you. Rule-based and free; edit `why.yaml` to change it.)
>
> **How this data works:** Companies in trouble must disclose it: going-concern doubt, forbearance, missed coupons, delisting warnings, hired restructuring advisors. These come in a typical order, so the stage of a company tells you how close a restructuring is and which security is the fulcrum.
>
> **Your backtest:** this tracker's main signal worked: across 12,765 past cases the stocks lagged small caps by 7.9% on average over the next 3 months (right 67% of the time, t-stat 16.0; 2 or more = real). Caveat: delisted names often drop out of the price data, so the real number is likely better.
>
> - **Forbearance agreement** (POLA, HYFM, BNAI, REBN, BOXL +16 more). _Likely why:_ The company already broke a loan term (missed a payment or covenant) and lenders agreed not to act for now. _What it means for you:_ Lenders hold the cards; a deal (amend-and-extend, LME or Chapter 11) usually follows within months. _Check next:_ Read the forbearance 8-K for the end date and the milestones lenders demanded.
> - **Skipped an interest payment** (CABO, VATE). _Likely why:_ Using the 30-day grace period to negotiate; companies skip coupons on purpose to force creditors to the table. _What it means for you:_ Restructuring is near; the bonds' price says how much the market expects to recover. _Check next:_ Look up the bond prices in data/bonds/LATEST.md and the grace period end date.
> - **Going-concern warning** (POLA, HYFM, BOXL, ONFO, MDIA +45 more). _Likely why:_ The auditor or management doubts the company can pay its bills for the next 12 months. _What it means for you:_ Common in tiny companies that raise equity constantly; serious in companies with real debt. _Check next:_ Compare cash with the next 12 months of burn and debt maturities.
> - **Hired restructuring advisors** (HYFM, RIME, XCUR, STEM). _Likely why:_ Management is preparing options before a deadline. _What it means for you:_ The best stage for a restructuring case: the outcome is open and the work is to predict it. _Check next:_ Find the maturity or covenant that is forcing the timeline.
> - **Filed for bankruptcy** (LVWR). _Likely why:_ Talks failed or a pre-packaged deal needed a court to bind holdouts. _What it means for you:_ Read the first-day declaration; it is the company's own story of what went wrong. _Check next:_ The docket tracker shows who is fighting whom.
<!-- why:end -->

## Best practice cases this week

Companies with a serious sign (bankruptcy, skipped coupon, RSA, acceleration, forbearance) or two or more different signs. Bigger public float = more likely to have public bonds, analyst coverage and enough info to build a full case.

| # | Company | Ticker | Public float | Score | Signs | First flagged |
|---|---|---|---|---|---|---|
| 1 | Polar Power, Inc. **NEW** | POLA (Nasdaq) | $3M | 15 | Forbearance agreement; Late filing notice; Going-concern warning; Exchange delisting warning | 2026-12-14 |
| 2 | HYDROFARM HOLDINGS GROUP, INC. **NEW** | HYFM (Nasdaq) | $16M | 13 | Forbearance agreement; Hired restructuring advisors / strategic alternatives; Going-concern warning | 2026-12-14 |
| 3 | Brand Engagement Network Inc. **NEW** | BNAI (Nasdaq) | $298M | 12 | Forbearance agreement; Late filing notice; Exchange delisting warning | 2026-12-14 |
| 4 | LiveWire Group, Inc. **NEW** | LVWR (NYSE) | $105M | 12 | Filed for bankruptcy (Chapter 11); Exchange delisting warning | 2026-12-14 |
| 5 | Reborn Coffee, Inc. **NEW** | REBN (Nasdaq) | $11M | 12 | Forbearance agreement; Late filing notice; Exchange delisting warning | 2026-12-14 |
| 6 | Boxlight Corp **NEW** | BOXL (Nasdaq) | $4M | 12 | Forbearance agreement; Going-concern warning; Exchange delisting warning | 2026-12-14 |
| 7 | Onfolio Holdings, Inc **NEW** | ONFO (Nasdaq) | $4M | 12 | Forbearance agreement; Going-concern warning; Exchange delisting warning | 2026-12-14 |
| 8 | Mediaco Holding Inc. **NEW** | MDIA (Nasdaq) | $14M | 11 | Debt accelerated / event of default; Going-concern warning | 2026-12-14 |
| 9 | Cable One, Inc. **NEW** | CABO (NYSE) | $572M | 10 | Skipped an interest payment (grace period); Exchange delisting warning | 2026-12-14 |
| 10 | INTRUSION INC **NEW** | INTZ (Nasdaq) | $44M | 10 | Forbearance agreement; Going-concern warning | 2026-12-14 |
| 11 | VERU INC. **NEW** | VERU (Nasdaq) | $32M | 10 | Forbearance agreement; Going-concern warning | 2026-12-14 |
| 12 | Vivakor, Inc. **NEW** | VIVK (Nasdaq) | $22M | 10 | Forbearance agreement; Late filing notice | 2026-12-14 |
| 13 | Sky Quarry Inc. **NEW** | SKYQ (Nasdaq) | $14M | 10 | Forbearance agreement; Going-concern warning | 2026-12-14 |
| 14 | PodcastOne, Inc. **NEW** | PODC (Nasdaq) | $12M | 10 | Forbearance agreement; Going-concern warning | 2026-12-14 |
| 15 | EON Resources Inc. **NEW** | EONR (NYSE) | $11M | 10 | Forbearance agreement; Late filing notice | 2026-12-14 |
| 16 | Apimeds Pharmaceuticals US, Inc. **NEW** | APUS (NYSE) | $8M | 10 | Forbearance agreement; Going-concern warning | 2026-12-14 |
| 17 | HCW Biologics Inc. **NEW** | HCWB (Nasdaq) | $6M | 10 | Forbearance agreement; Going-concern warning | 2026-12-14 |
| 18 | Algorhythm Holdings, Inc. **NEW** | RIME (Nasdaq) | $6M | 10 | Forbearance agreement; Hired restructuring advisors / strategic alternatives | 2026-12-14 |
| 19 | Vision Marine Technologies Inc. **NEW** | VMAR (Nasdaq) | $3M | 10 | Forbearance agreement; Going-concern warning | 2026-12-14 |
| 20 | Exyn Technologies, Inc. **NEW** | EXYN (Nasdaq) | n/a | 10 | Forbearance agreement; Late filing notice | 2026-12-14 |
| 21 | Vivid Seats Inc. **NEW** | SEAT (Nasdaq) | $123M | 9 | Transaction support agreement; Exchange delisting warning | 2026-12-14 |
| 22 | EXICURE, INC. **NEW** | XCUR (Nasdaq) | $16M | 9 | Hired restructuring advisors / strategic alternatives; Late filing notice; Going-concern warning | 2026-12-14 |
| 23 | RAPID MICRO BIOSYSTEMS, INC. **NEW** | RPID (Nasdaq) | $104M | 8 | Late filing notice; Going-concern warning; Exchange delisting warning | 2026-12-14 |
| 24 | STEM, INC. **NEW** | STEM (NYSE) | $50M | 8 | Hired restructuring advisors / strategic alternatives; Going-concern warning; Exchange delisting warning | 2026-12-14 |
| 25 | TECHPRECISION CORP **NEW** | TPCS (Nasdaq) | $45M | 8 | Late filing notice; Going-concern warning; Exchange delisting warning | 2026-12-14 |
| 26 | INNOVATE Corp. **NEW** | VATE (NYSE) | $27M | 8 | Skipped an interest payment (grace period) | 2026-12-14 |
| 27 | AZIO AI HOLDINGS, INC. **NEW** | AZIO (Nasdaq) | $6M | 8 | Late filing notice; Going-concern warning; Exchange delisting warning | 2026-12-14 |
| 28 | reAlpha Tech Corp. **NEW** | AIRE (Nasdaq) | $6M | 8 | Late filing notice; Going-concern warning; Exchange delisting warning | 2026-12-14 |
| 29 | LiveOne, Inc. **NEW** | LVO (Nasdaq) | $78M | 7 | Forbearance agreement | 2026-12-14 |
| 30 | FRANKLIN WIRELESS CORP **NEW** | FKWL (Nasdaq) | $38M | 7 | Forbearance agreement | 2026-12-14 |
| 31 | Future FinTech Group Inc. **NEW** | FTFT (Nasdaq) | $13M | 7 | Forbearance agreement | 2026-12-14 |
| 32 | Parabolic Technologies, Inc. **NEW** | PARA (Nasdaq) | $12M | 7 | Forbearance agreement | 2026-12-14 |
| 33 | Niki BioSolutions, Inc. **NEW** | NIKI (Nasdaq) | n/a | 6 | Late filing notice; Going-concern warning | 2026-12-14 |
| 34 | Liminatus Pharma, Inc. **NEW** | LIMN (Nasdaq) | $221M | 6 | Late filing notice; Going-concern warning | 2026-12-14 |
| 35 | Zone Frontier Inc. **NEW** | ZONE (NYSE) | $52M | 6 | Late filing notice; Going-concern warning | 2026-12-14 |
| 36 | Local Bounti Corporation/DE **NEW** | LOCL (NYSE) | $43M | 6 | Late filing notice; Going-concern warning | 2026-12-14 |
| 37 | Lantern Pharma Inc. **NEW** | LTRN (Nasdaq) | $34M | 6 | Late filing notice; Going-concern warning | 2026-12-14 |
| 38 | QUANTUM X LABS INC. **NEW** | QXL (Nasdaq) | $21M | 6 | Late filing notice; Going-concern warning | 2026-12-14 |
| 39 | TOMI Environmental Solutions, Inc. **NEW** | TOMZ (Nasdaq) | $12M | 6 | Late filing notice; Going-concern warning | 2026-12-14 |
| 40 | ADDENTAX GROUP CORP. **NEW** | ATXG (Nasdaq) | $11M | 6 | Late filing notice; Going-concern warning | 2026-12-14 |
| 41 | EQUUS TOTAL RETURN, INC. **NEW** | EQS (NYSE) | $9M | 6 | Late filing notice; Going-concern warning | 2026-12-14 |
| 42 | DeFi Capital Markets, Inc. **NEW** | DCM (NYSE) | $8M | 6 | Late filing notice; Going-concern warning | 2026-12-14 |
| 43 | Edible Garden AG Inc **NEW** | EDBL (Nasdaq) | $8M | 6 | Late filing notice; Going-concern warning | 2026-12-14 |
| 44 | CID Holdco, Inc. **NEW** | DAIC (Nasdaq) | $7M | 6 | Late filing notice; Going-concern warning | 2026-12-14 |
| 45 | BioNexus Gene Lab Corp **NEW** | BGLC (Nasdaq) | $5M | 6 | Late filing notice; Going-concern warning | 2026-12-14 |
| 46 | Sow Good Inc. **NEW** | SOWG (Nasdaq) | $5M | 6 | Late filing notice; Going-concern warning | 2026-12-14 |
| 47 | Global Interactive Technologies, Inc. **NEW** | GITS (Nasdaq) | $4M | 6 | Late filing notice; Going-concern warning | 2026-12-14 |
| 48 | XWELL, Inc. **NEW** | XWEL (Nasdaq) | $4M | 6 | Late filing notice; Going-concern warning | 2026-12-14 |
| 49 | Expion Energy, Inc. **NEW** | XPON (Nasdaq) | $3M | 6 | Late filing notice; Going-concern warning | 2026-12-14 |
| 50 | iSpecimen Inc. **NEW** | ISPC (Nasdaq) | $2M | 6 | Late filing notice; Going-concern warning | 2026-12-14 |
| 51 | Aeon Acquisition I Corp. **NEW** | AESP (Nasdaq) | $0K | 6 | Late filing notice; Going-concern warning | 2026-12-14 |
| 52 | Shreya Acquisition Group **NEW** | SAGU (NYSE) | $0K | 6 | Late filing notice; Going-concern warning | 2026-12-14 |
| 53 | Southern Cross Acquisition I Corp. **NEW** | NCO (Nasdaq) | n/a | 6 | Late filing notice; Going-concern warning | 2026-12-14 |
| 54 | FARADAY FUTURE INTELLIGENT ELECTRIC INC. **NEW** | FFAI (Nasdaq) | $224M | 5 | Going-concern warning; Exchange delisting warning | 2026-12-14 |
| 55 | Blaize Holdings, Inc. **NEW** | BZAI (Nasdaq) | $217M | 5 | Late filing notice; Exchange delisting warning | 2026-12-14 |
| 56 | Abacus Global Management, Inc. **NEW** | ABX (NYSE) | $142M | 5 | Late filing notice; Exchange delisting warning | 2026-12-14 |
| 57 | American Resources Corp **NEW** | AREC (Nasdaq) | $64M | 5 | Late filing notice; Exchange delisting warning | 2026-12-14 |
| 58 | GD Culture Group Ltd **NEW** | GDC (Nasdaq) | $63M | 5 | Late filing notice; Exchange delisting warning | 2026-12-14 |
| 59 | CENTURY CASINOS INC /CO/ **NEW** | CNTY (Nasdaq) | $55M | 5 | Late filing notice; Exchange delisting warning | 2026-12-14 |
| 60 | CLOUDASTRUCTURE, INC. **NEW** | CSAI (Nasdaq) | $38M | 5 | Going-concern warning; Exchange delisting warning | 2026-12-14 |
| 61 | Scilex Holding Co **NEW** | SCLX (Nasdaq) | $32M | 5 | Late filing notice; Exchange delisting warning | 2026-12-14 |
| 62 | Borealis Foods Inc. **NEW** | BRLS (Nasdaq) | $31M | 5 | Late filing notice; Exchange delisting warning | 2026-12-14 |
| 63 | Celularity Inc **NEW** | CELU (Nasdaq) | $28M | 5 | Late filing notice; Exchange delisting warning | 2026-12-14 |
| 64 | PALATIN TECHNOLOGIES INC **NEW** | PTN (Nasdaq) | $26M | 5 | Going-concern warning; Exchange delisting warning | 2026-12-14 |
| 65 | Pulmatrix, Inc. **NEW** | PULM (Nasdaq) | $25M | 5 | Going-concern warning; Exchange delisting warning | 2026-12-14 |
| 66 | Beam Global **NEW** | BEEM (Nasdaq) | $23M | 5 | Late filing notice; Exchange delisting warning | 2026-12-14 |
| 67 | FibroBiologics, Inc. **NEW** | FBLG (Nasdaq) | $22M | 5 | Going-concern warning; Exchange delisting warning | 2026-12-14 |
| 68 | POWERCOMPUTE, INC. **NEW** | PWCM (Nasdaq) | $15M | 5 | Going-concern warning; Exchange delisting warning | 2026-12-14 |
| 69 | BioRestorative Therapies, Inc. **NEW** | BRTX (Nasdaq) | $11M | 5 | Late filing notice; Exchange delisting warning | 2026-12-14 |
| 70 | Clean Energy Technologies, Inc. **NEW** | CETY (Nasdaq) | $9M | 5 | Late filing notice; Exchange delisting warning | 2026-12-14 |
| 71 | ATLANTIC AMERICAN CORP **NEW** | AAME (Nasdaq) | $9M | 5 | Late filing notice; Exchange delisting warning | 2026-12-14 |
| 72 | Interactive Strength, Inc. **NEW** | TRNR (Nasdaq) | $8M | 5 | Late filing notice; Exchange delisting warning | 2026-12-14 |
| 73 | OLENOX INDUSTRIES INC. **NEW** | OLOX (Nasdaq) | $8M | 5 | Late filing notice; Exchange delisting warning | 2026-12-14 |
| 74 | CALLAN JMB INC. **NEW** | CJMB (Nasdaq) | $7M | 5 | Going-concern warning; Exchange delisting warning | 2026-12-14 |
| 75 | IP STRATEGY HOLDINGS, INC. **NEW** | IPST (Nasdaq) | $5M | 5 | Late filing notice; Exchange delisting warning | 2026-12-14 |
| 76 | Shuttle Pharmaceuticals Holdings, Inc. **NEW** | SHPH (Nasdaq) | $5M | 5 | Late filing notice; Exchange delisting warning | 2026-12-14 |
| 77 | My Size, Inc. **NEW** | MYSZ (Nasdaq) | $4M | 5 | Late filing notice; Exchange delisting warning | 2026-12-14 |
| 78 | 60 DEGREES PHARMACEUTICALS, INC. **NEW** | SXTP (Nasdaq) | $3M | 5 | Going-concern warning; Exchange delisting warning | 2026-12-14 |
| 79 | Virtuix Holdings Inc. **NEW** | VTIX (Nasdaq) | $0K | 5 | Going-concern warning; Exchange delisting warning | 2026-12-14 |
| 80 | VenHub Global, Inc. **NEW** | VHUB (Nasdaq) | $0K | 5 | Going-concern warning; Exchange delisting warning | 2026-12-14 |
| 81 | CYABRA, INC. **NEW** | CYAB (Nasdaq) | $0K | 5 | Going-concern warning; Exchange delisting warning | 2026-12-14 |
| 82 | AIAI Holdings Corp **NEW** | AIAI (Nasdaq) | n/a | 5 | Late filing notice; Exchange delisting warning | 2026-12-14 |

### The filings behind each case

**Polar Power, Inc. (POLA)**
- 2026-12-09 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1622345/000149315226055998/form8-k.htm))
- 2026-11-23 10-Q: Forbearance agreement ([filing](https://www.sec.gov/Archives/edgar/data/1622345/000149315226053820/form10-q.htm))
- 2026-11-23 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1622345/000149315226053820/form10-q.htm))
- 2026-11-16 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1622345/000149315226052571/formnt10-q.htm))

**HYDROFARM HOLDINGS GROUP, INC. (HYFM)**
- 2026-11-16 10-Q: Forbearance agreement ([filing](https://www.sec.gov/Archives/edgar/data/1695295/000143774926037211/hyfm20260930_10q.htm))
- 2026-11-16 8-K: Forbearance agreement ([filing](https://www.sec.gov/Archives/edgar/data/1695295/000143774926037201/ex_1006538.htm))
- 2026-11-16 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1695295/000143774926037211/hyfm20260930_10q.htm))
- 2026-11-16 8-K: Hired restructuring advisors / strategic alternatives ([filing](https://www.sec.gov/Archives/edgar/data/1695295/000143774926037201/ex_1006538.htm))

**Brand Engagement Network Inc. (BNAI)**
- 2026-12-11 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1838163/000149315226056491/form8-k.htm))
- 2026-11-23 10-Q: Forbearance agreement ([filing](https://www.sec.gov/Archives/edgar/data/1838163/000149315226053627/form10-q.htm))
- 2026-11-17 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1838163/000149315226052683/formnt10-q.htm))
- 2026-11-17 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1838163/000149315226052679/form8-k.htm))

**LiveWire Group, Inc. (LVWR)**
- 2026-12-10 8-K: Filed for bankruptcy (Chapter 11) ([filing](https://www.sec.gov/Archives/edgar/data/1898795/000189879526000141/lvwr-20261209.htm))
- 2026-11-17 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1898795/000189879526000125/lvwr-20261111.htm))

**Reborn Coffee, Inc. (REBN)**
- 2026-12-11 10-Q: Forbearance agreement ([filing](https://www.sec.gov/Archives/edgar/data/1707910/000121390026128751/ea0311942-10q_reborn.htm))
- 2026-12-02 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1707910/000121390026126063/ea0314307-8k_reborn.htm))
- 2026-11-16 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1707910/000121390026120286/ea0312389-nt10q_reborn.htm))

**Boxlight Corp (BOXL)**
- 2026-11-20 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1624512/000121390026122576/ea0313090-8k_boxlight.htm))
- 2026-11-16 10-Q: Forbearance agreement ([filing](https://www.sec.gov/Archives/edgar/data/1624512/000143774926037195/boxl20260930_10q.htm))
- 2026-11-16 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1624512/000143774926037195/boxl20260930_10q.htm))

**Onfolio Holdings, Inc (ONFO)**
- 2026-11-19 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1825452/000121390026122229/ea0312936-8k_onfolio.htm))
- 2026-11-16 10-Q: Forbearance agreement ([filing](https://www.sec.gov/Archives/edgar/data/1825452/000121390026120579/ea0312347-10q_onfolio.htm))
- 2026-11-16 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1825452/000121390026120579/ea0312347-10q_onfolio.htm))

**Mediaco Holding Inc. (MDIA)**
- 2026-12-04 8-K: Debt accelerated / event of default ([filing](https://www.sec.gov/Archives/edgar/data/1784254/000178425426000059/mdia-20261130.htm))
- 2026-11-16 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1784254/000178425426000053/mdia-20260930.htm))

**Cable One, Inc. (CABO)**
- 2026-12-07 8-K: Skipped an interest payment (grace period) ([filing](https://www.sec.gov/Archives/edgar/data/1632127/000095015726001319/form8-k.htm))
- 2026-11-16 8-K: Skipped an interest payment (grace period) ([filing](https://www.sec.gov/Archives/edgar/data/1632127/000095015726001261/form8-k.htm))
- 2026-11-16 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1632127/000095015726001261/form8-k.htm))

**INTRUSION INC (INTZ)**
- 2026-11-16 10-Q: Forbearance agreement ([filing](https://www.sec.gov/Archives/edgar/data/736012/000168316826008849/intrusion_i10q-093026.htm))
- 2026-11-16 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/736012/000168316826008849/intrusion_i10q-093026.htm))

**VERU INC. (VERU)**
- 2026-12-09 10-K: Forbearance agreement ([filing](https://www.sec.gov/Archives/edgar/data/863894/000143774926039188/veru20260930_10k.htm))
- 2026-12-09 10-K: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/863894/000143774926039188/veru20260930_10k.htm))

**Vivakor, Inc. (VIVK)**
- 2026-11-20 10-Q: Forbearance agreement ([filing](https://www.sec.gov/Archives/edgar/data/1450704/000182912626012700/vivakor_10q.htm))
- 2026-11-16 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1450704/000182912626012493/vivakorinc_nt10q.htm))

**Sky Quarry Inc. (SKYQ)**
- 2026-11-16 10-Q: Forbearance agreement ([filing](https://www.sec.gov/Archives/edgar/data/1812447/000162828026073981/skyq-20260930.htm))
- 2026-11-16 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1812447/000162828026073981/skyq-20260930.htm))

**PodcastOne, Inc. (PODC)**
- 2026-11-16 10-Q: Forbearance agreement ([filing](https://www.sec.gov/Archives/edgar/data/1940177/000143774926037229/podc20260930_10q.htm))
- 2026-11-16 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1940177/000143774926037229/podc20260930_10q.htm))

**EON Resources Inc. (EONR)**
- 2026-11-23 10-Q: Forbearance agreement ([filing](https://www.sec.gov/Archives/edgar/data/1842556/000143774926038029/eonr20260930_10q.htm))
- 2026-11-17 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1842556/000143774926037296/eonr20261116_nt10q.htm))

**Apimeds Pharmaceuticals US, Inc. (APUS)**
- 2026-11-16 10-Q: Forbearance agreement ([filing](https://www.sec.gov/Archives/edgar/data/1894525/000121390026120578/ea0311125-10q_apimeds.htm))
- 2026-11-16 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1894525/000121390026120578/ea0311125-10q_apimeds.htm))

**HCW Biologics Inc. (HCWB)**
- 2026-11-16 10-Q: Forbearance agreement ([filing](https://www.sec.gov/Archives/edgar/data/1828673/000149315226052055/form10-q.htm))
- 2026-11-16 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1828673/000149315226052055/form10-q.htm))

**Algorhythm Holdings, Inc. (RIME)**
- 2026-11-17 8-K: Hired restructuring advisors / strategic alternatives ([filing](https://www.sec.gov/Archives/edgar/data/923601/000149315226052740/ex99-1.htm))
- 2026-11-16 10-Q: Forbearance agreement ([filing](https://www.sec.gov/Archives/edgar/data/923601/000149315226052447/form10-q.htm))

**Vision Marine Technologies Inc. (VMAR)**
- 2026-11-18 10-K: Forbearance agreement ([filing](https://www.sec.gov/Archives/edgar/data/1813783/000110465926129700/vmar-20260831x10k.htm))
- 2026-11-18 10-K: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1813783/000110465926129700/vmar-20260831x10k.htm))

**Exyn Technologies, Inc. (EXYN)**
- 2026-11-23 10-Q: Forbearance agreement ([filing](https://www.sec.gov/Archives/edgar/data/1960355/000110465926131113/exyn-20260930x10q.htm))
- 2026-11-17 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1960355/000110465926128618/tm2624524d2_nt10q.htm))

**Vivid Seats Inc. (SEAT)**
- 2026-12-11 8-K: Transaction support agreement ([filing](https://www.sec.gov/Archives/edgar/data/1856031/000119312526494647/seat-20261208.htm))
- 2026-12-11 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1856031/000119312526494647/seat-20261208.htm))
- 2026-11-19 8-K: Transaction support agreement ([filing](https://www.sec.gov/Archives/edgar/data/1856031/000114036126044808/ef20085996_8-k.htm))

**EXICURE, INC. (XCUR)**
- 2026-12-02 8-K: Hired restructuring advisors / strategic alternatives ([filing](https://www.sec.gov/Archives/edgar/data/1698530/000119312526484116/xcur-ex99_1.htm))
- 2026-11-20 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1698530/000119312526470486/xcur-20260930.htm))
- 2026-11-16 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1698530/000119312526463381/xcur_nt-11.16.26_.htm))

**RAPID MICRO BIOSYSTEMS, INC. (RPID)**
- 2026-12-09 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1380106/000110465926135829/tm2629893d6_8k.htm))
- 2026-11-19 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1380106/000138010626000120/rmb-20260930.htm))
- 2026-11-16 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1380106/000138010626000115/rpid-20260930xnt.htm))

**STEM, INC. (STEM)**
- 2026-12-14 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1758766/000175876626000100/stem-20261211.htm))
- 2026-12-14 8-K: Hired restructuring advisors / strategic alternatives ([filing](https://www.sec.gov/Archives/edgar/data/1758766/000175876626000100/stem_nyselistingstandardre.htm))
- 2026-11-16 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1758766/000175876626000095/stem-20260930.htm))
- 2026-11-16 8-K: Hired restructuring advisors / strategic alternatives ([filing](https://www.sec.gov/Archives/edgar/data/1758766/000175876626000092/exhibit99-8xkx20261116xq32.htm))

**TECHPRECISION CORP (TPCS)**
- 2026-12-03 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1328792/000110465926134346/tpcs-20260930x10q.htm))
- 2026-12-01 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1328792/000110465926133426/tm2630952d1_8k.htm))
- 2026-11-17 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1328792/000110465926129049/tm2629980d1_nt10q.htm))

**INNOVATE Corp. (VATE)**
- 2026-12-01 8-K: Skipped an interest payment (grace period) ([filing](https://www.sec.gov/Archives/edgar/data/1006837/000100683726000144/hchc-20261130.htm))

**AZIO AI HOLDINGS, INC. (AZIO)**
- 2026-12-07 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1563568/000143774926038976/adom20261204_8k.htm))
- 2026-11-18 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1563568/000143774926037564/adom20260930c_10q.htm))
- 2026-11-16 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1563568/000143774926037189/adom20261116_nt10q.htm))

**reAlpha Tech Corp. (AIRE)**
- 2026-12-04 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1859199/000121390026126938/ea0314585-8k_realpha.htm))
- 2026-11-17 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1859199/000121390026121458/ea0312117-10q_realpha.htm))
- 2026-11-17 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1859199/000121390026121450/ea0312566-nt10q_realpha.htm))

**LiveOne, Inc. (LVO)**
- 2026-11-16 10-Q: Forbearance agreement ([filing](https://www.sec.gov/Archives/edgar/data/1491419/000143774926037225/lvo20260930_10q.htm))

**FRANKLIN WIRELESS CORP (FKWL)**
- 2026-11-16 10-Q: Forbearance agreement ([filing](https://www.sec.gov/Archives/edgar/data/722572/000168316826008847/franklin_i10q-093026.htm))

**Future FinTech Group Inc. (FTFT)**
- 2026-11-16 10-Q: Forbearance agreement ([filing](https://www.sec.gov/Archives/edgar/data/1066923/000121390026120700/ea0311100-10q_future.htm))

**Parabolic Technologies, Inc. (PARA)**
- 2026-11-16 10-Q: Forbearance agreement ([filing](https://www.sec.gov/Archives/edgar/data/1826011/000149315226052424/form10-q.htm))

**Niki BioSolutions, Inc. (NIKI)**
- 2026-11-23 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1734005/000121390026122909/ea0312450-10q_nikibio.htm))
- 2026-11-17 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1734005/000121390026121442/ea0311720-nt10q_nikibio.htm))

**Liminatus Pharma, Inc. (LIMN)**
- 2026-11-23 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1971387/000110465926131161/limn-20260930x10q.htm))
- 2026-11-17 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1971387/000110465926128711/tm2624488d2_nt10q.htm))

**Zone Frontier Inc. (ZONE)**
- 2026-11-18 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1956741/000121390026121558/ea0312107-10q_zone.htm))
- 2026-11-17 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1956741/000121390026121023/ea0312550-nt10q_zone.htm))

**Local Bounti Corporation/DE (LOCL)**
- 2026-11-23 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1840780/000162828026075561/locl-20260930.htm))
- 2026-11-16 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1840780/000162828026074258/local_bountixntx10-q.htm))

**Lantern Pharma Inc. (LTRN)**
- 2026-11-17 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1763950/000149315226052848/form10-q.htm))
- 2026-11-17 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1763950/000149315226052845/formnt10-q.htm))

**QUANTUM X LABS INC. (QXL)**
- 2026-11-18 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/797542/000149315226053069/form10-q.htm))
- 2026-11-16 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/797542/000149315226052399/formnt10-q.htm))

**TOMI Environmental Solutions, Inc. (TOMZ)**
- 2026-11-17 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/314227/000165495426009881/tomz_10q.htm))
- 2026-11-17 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/314227/000165495426009879/tomz_nt10q.htm))

**ADDENTAX GROUP CORP. (ATXG)**
- 2026-11-23 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1650101/000149315226053782/form10-q.htm))
- 2026-11-16 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1650101/000149315226052561/fromnt10-q.htm))

**EQUUS TOTAL RETURN, INC. (EQS)**
- 2026-11-20 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/878932/000171254326000063/f10q_equus09302026.htm))
- 2026-11-17 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/878932/000171254326000058/nt10q_equus09302026.htm))

**DeFi Capital Markets, Inc. (DCM)**
- 2026-11-23 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/102109/000110465926131101/dcm-20260930x10q.htm))
- 2026-11-16 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/102109/000110465926128408/tm2624528d2_nt10q.htm))

**Edible Garden AG Inc (EDBL)**
- 2026-11-20 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1809750/000147793226007209/edbl_10q.htm))
- 2026-11-16 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1809750/000147793226007058/edbl_nt10q.htm))

**CID Holdco, Inc. (DAIC)**
- 2026-11-23 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/2033770/000121390026123252/ea0312526-10q_cidholdco.htm))
- 2026-11-17 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/2033770/000121390026121425/ea0312484-nt10q_cidhold.htm))

**BioNexus Gene Lab Corp (BGLC)**
- 2026-11-19 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1737523/000147793226007192/bglc_10q.htm))
- 2026-11-16 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1737523/000147793226007061/bglc_nt10q.htm))

**Sow Good Inc. (SOWG)**
- 2026-11-23 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1490161/000121390026123214/ea0312859-10q_sowgood.htm))
- 2026-11-16 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1490161/000182912626012514/sowgood_nt10q.htm))

**Global Interactive Technologies, Inc. (GITS)**
- 2026-11-20 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1911545/000149315226053376/form10-q.htm))
- 2026-11-17 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1911545/000149315226052837/formnt10-q.htm))

**XWELL, Inc. (XWEL)**
- 2026-11-23 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1410428/000110465926131163/xwel-20260930x10q.htm))
- 2026-11-16 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1410428/000110465926128534/tm2629965d1_nt10q.htm))

**Expion Energy, Inc. (XPON)**
- 2026-11-17 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1894954/000190359626000436/xpon_10q.htm))
- 2026-11-17 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1894954/000190359626000439/xpon_nt10q.htm))

**iSpecimen Inc. (ISPC)**
- 2026-11-17 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1558569/000121390026121078/ea0311746-10q_ispecimen.htm))
- 2026-11-17 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1558569/000121390026120913/ea0312541-nt10q_ispecimen.htm))

**Aeon Acquisition I Corp. (AESP)**
- 2026-11-18 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/2082526/000149315226053104/form10-q.htm))
- 2026-11-17 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/2082526/000149315226052707/formnt10-q.htm))

**Shreya Acquisition Group (SAGU)**
- 2026-11-23 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/2083452/000182912626012748/shreyaacq_10q.htm))
- 2026-11-18 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/2083452/000182912626012616/shreyaacq_nt10q.htm))

**Southern Cross Acquisition I Corp. (NCO)**
- 2026-11-17 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/2116230/000192998026000605/sxgc_10q.htm))
- 2026-11-16 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/2116230/000192998026000597/sxgc_nt10q.htm))

**FARADAY FUTURE INTELLIGENT ELECTRIC INC. (FFAI)**
- 2026-12-04 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1805521/000121390026126904/ea0314531-8k_faraday.htm))
- 2026-11-16 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1805521/000162828026074167/ffie-20260930.htm))

**Blaize Holdings, Inc. (BZAI)**
- 2026-12-02 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1871638/000187163826000095/blz-20261125.htm))
- 2026-11-17 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1871638/000187163826000092/blaize-form12bx25q32026.htm))

**Abacus Global Management, Inc. (ABX)**
- 2026-11-30 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1814287/000162828026076124/abl-20261125.htm))
- 2026-11-17 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1814287/000162828026074362/form12b-2510xqxabacusgloba.htm))

**American Resources Corp (AREC)**
- 2026-11-24 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1590715/000165495426010103/arec_8k.htm))
- 2026-11-17 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1590715/000147793226007118/arec_nt10q.htm))

**GD Culture Group Ltd (GDC)**
- 2026-12-07 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1641398/000121390026127306/ea0314714-8k_gdculture.htm))
- 2026-11-16 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1641398/000121390026120699/ea0312422-nt10q_gdculture.htm))

**CENTURY CASINOS INC /CO/ (CNTY)**
- 2026-12-04 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/911147/000091114726000061/cnty-20261130x8k.htm))
- 2026-11-20 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/911147/000091114726000059/cnty-20261118x8k.htm))
- 2026-11-16 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/911147/000091114726000053/cnty-20261116corresp.htm))

**CLOUDASTRUCTURE, INC. (CSAI)**
- 2026-11-30 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1709628/000168316826009186/cloud_8k.htm))
- 2026-11-16 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1709628/000168316826008864/cloud_i10q-093026.htm))

**Scilex Holding Co (SCLX)**
- 2026-11-25 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1820190/000119312526478695/sclx-20261124.htm))
- 2026-11-20 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1820190/000119312526470221/sclx-20261117.htm))
- 2026-11-17 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1820190/000119312526465558/scilex_10q_q3_nt.htm))

**Borealis Foods Inc. (BRLS)**
- 2026-12-08 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1852973/000121390026127668/ea0314844-8k_borealis.htm))
- 2026-11-16 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1852973/000121390026120661/ea0312464-nt10q_borealis.htm))

**Celularity Inc (CELU)**
- 2026-12-11 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1752828/000149315226056475/form8-k.htm))
- 2026-11-16 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1752828/000149315226052572/formnt10-q.htm))

**PALATIN TECHNOLOGIES INC (PTN)**
- 2026-11-25 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/911216/000149315226054237/form8-k.htm))
- 2026-11-16 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/911216/000149315226052443/form10-q.htm))

**Pulmatrix, Inc. (PULM)**
- 2026-11-24 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1574235/000149315226054011/form8-k.htm))
- 2026-11-16 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1574235/000149315226052355/form10-q.htm))

**Beam Global (BEEM)**
- 2026-12-01 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1398805/000143774926038587/beem20261201_8k.htm))
- 2026-11-16 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1398805/000143774926037220/beem20261116_nt10q.htm))

**FibroBiologics, Inc. (FBLG)**
- 2026-12-08 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1958777/000119312526489977/fblg-20261207.htm))
- 2026-11-30 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1958777/000119312526482057/fblg-20261123.htm))
- 2026-11-16 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1958777/000119312526463445/fblg-20260930.htm))

**POWERCOMPUTE, INC. (PWCM)**
- 2026-11-25 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1640384/000119312526478631/lmfa-20261120.htm))
- 2026-11-16 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1640384/000164038426000019/lmfa-20260930.htm))

**BioRestorative Therapies, Inc. (BRTX)**
- 2026-12-07 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1505497/000121390026127055/ea0314664-8k_biorestor.htm))
- 2026-11-16 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1505497/000121390026120589/ea0312485-nt10q_bio.htm))

**Clean Energy Technologies, Inc. (CETY)**
- 2026-12-02 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1329606/000149315226054872/form8-k.htm))
- 2026-11-16 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1329606/000149315226052585/formnt10-q.htm))

**ATLANTIC AMERICAN CORP (AAME)**
- 2026-11-30 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/8177/000114036126046110/ef20086773_8k.htm))
- 2026-11-17 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/8177/000114036126044497/ef20085868_nt10q.htm))

**Interactive Strength, Inc. (TRNR)**
- 2026-11-27 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1785056/000119312526480235/trnr-20261125.htm))
- 2026-11-16 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1785056/000119312526463790/q326_delayed_filing.htm))

**OLENOX INDUSTRIES INC. (OLOX)**
- 2026-12-11 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1023994/000121390026128974/ea0315263-8k_olenox.htm))
- 2026-11-16 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1023994/000121390026120667/ea0312482-nt10q_olenox.htm))

**CALLAN JMB INC. (CJMB)**
- 2026-12-09 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/2032545/000149315226056027/form8-k.htm))
- 2026-11-16 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/2032545/000149315226051892/form10-q.htm))

**IP STRATEGY HOLDINGS, INC. (IPST)**
- 2026-11-27 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1788230/000178823026000098/ipst-20261124.htm))
- 2026-11-17 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1788230/000178823026000095/ipst-form12bx25q3x2610q.htm))

**Shuttle Pharmaceuticals Holdings, Inc. (SHPH)**
- 2026-12-04 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1757499/000149315226055421/form8-k.htm))
- 2026-11-17 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1757499/000149315226052859/formnt10-q.htm))

**My Size, Inc. (MYSZ)**
- 2026-12-11 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1211805/000149315226056471/form8-k.htm))
- 2026-11-16 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/1211805/000149315226052393/formnt10-q.htm))

**60 DEGREES PHARMACEUTICALS, INC. (SXTP)**
- 2026-11-27 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1946563/000121390026124592/ea0313765-8k_60degrees.htm))
- 2026-11-20 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1946563/000121390026122759/ea0313095-8k_60degrees.htm))
- 2026-11-16 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1946563/000155485526002390/sxtp-20260930.htm))

**Virtuix Holdings Inc. (VTIX)**
- 2026-11-25 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1606242/000121390026124221/ea0313426-8k_virtuix.htm))
- 2026-11-16 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1606242/000121390026120710/ea0310081-10q_virtuix.htm))

**VenHub Global, Inc. (VHUB)**
- 2026-12-03 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/1972234/000121390026126506/ea0314462-8k_venhub.htm))
- 2026-11-16 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/1972234/000121390026120683/ea0309901-10q_venhub.htm))

**CYABRA, INC. (CYAB)**
- 2026-12-11 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/2032341/000121390026128917/ea0315245-8k_cyabra.htm))
- 2026-11-16 10-Q: Going-concern warning ([filing](https://www.sec.gov/Archives/edgar/data/2032341/000121390026120875/ea0311421-10q_cyabra.htm))

**AIAI Holdings Corp (AIAI)**
- 2026-12-07 8-K: Exchange delisting warning ([filing](https://www.sec.gov/Archives/edgar/data/2096362/000149315226055665/form8-k.htm))
- 2026-11-17 NT 10-Q: Late filing notice ([filing](https://www.sec.gov/Archives/edgar/data/2096362/000149315226052882/formnt10-q.htm))

## Watch list (one milder sign)

Mostly going-concern warnings, late filings and delisting notices. Worth a glance if the company is big or you know it.

| Company | Ticker | Public float | Sign | Filing |
|---|---|---|---|---|
| NVIDIA CORP **NEW** | NVDA | $4000.0B | Late filing notice | [NT 10-Q 2026-12-04](https://www.sec.gov/Archives/edgar/data/1045810/000104581026000095/q3fy27nt10-q.htm) |
| CRH PUBLIC LTD CO **NEW** | CRH | $61.8B | Debt exchange offer + consent solicitation | [8-K 2026-11-19](https://www.sec.gov/Archives/edgar/data/849395/000119312526468114/d32801dex991.htm) |
| FLEX LTD. **NEW** | FLEX | $21.1B | Hired restructuring advisors / strategic alternatives | [8-K 2026-12-14](https://www.sec.gov/Archives/edgar/data/866374/000119312526495915/d176167dex991.htm) |
| Victoria's Secret & Co. **NEW** | VSXY | $1.5B | Hired restructuring advisors / strategic alternatives | [8-K 2026-12-03](https://www.sec.gov/Archives/edgar/data/1856437/000185643726000029/ex991vsxyq32026earningsrel.htm) |
| Fluence Energy, Inc. **NEW** | FLNC | $905M | Creditor cooperation agreement | [10-K 2026-11-23](https://www.sec.gov/Archives/edgar/data/1868941/000186894126000057/flnc-20260930.htm) |
| PennantPark Floating Rate Capital Ltd. **NEW** | PFLT | $791M | Going-concern warning | [10-K 2026-11-23](https://www.sec.gov/Archives/edgar/data/1504619/000119312526472327/pflt-ex99_5.htm) |
| Huckleberry.ai, Inc. **NEW** | HUCK | $579M | Late filing notice | [NT 10-Q 2026-12-10](https://www.sec.gov/Archives/edgar/data/1505952/000162828026078393/nt10-qq3.htm) |
| New Fortress Energy Inc. **NEW** | NFE | $558M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1749723/000174972326000185/nfe-20260930.htm) |
| Dream Finders Homes, Inc. **NEW** | DFH | $478M | Debt exchange offer + consent solicitation | [8-K 2026-11-23](https://www.sec.gov/Archives/edgar/data/1825088/000162828026075482/dream-20261123.htm) |
| Cantor Equity Partners IV, Inc. **NEW** | CEPF | $463M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/2034267/000121390026120666/ea0311806-10q_cantor4.htm) |
| COMMUNITY HEALTH SYSTEMS INC **NEW** | CYH | $415M | Debt exchange offer + consent solicitation | [8-K 2026-11-24](https://www.sec.gov/Archives/edgar/data/1108109/000119312526473339/d76571d8k.htm) |
| JELD-WEN Holding, Inc. **NEW** | JELD | $324M | Debt exchange offer + consent solicitation | [8-K 2026-12-01](https://www.sec.gov/Archives/edgar/data/1674335/000167433526000146/exhibit991toformxfinalse.htm) |
| Pioneer Acquisition I Corp **NEW** | PACH | $318M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/2040381/000182912626012517/pioneeracq1_10q.htm) |
| Lionheart Holdings **NEW** | CUB | $242M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/2015955/000121390026120714/ea0310980-10q_lionheart.htm) |
| KINGSWAY Corp **NEW** | KWY | $218M | Covenant waiver or relief | [8-K 2026-11-23](https://www.sec.gov/Archives/edgar/data/1072627/000143774926037972/kfs20261122_8k.htm) |
| ONE Nuclear Energy Inc. **NEW** | ONEN | $200M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1846416/000149315226052448/form10-q.htm) |
| COMTECH TELECOMMUNICATIONS CORP /DE/ **NEW** | CMTL | $163M | Covenant waiver or relief | [8-K 2026-12-10](https://www.sec.gov/Archives/edgar/data/23197/000002319726000134/fy27q1ex991earningsrelease.htm) |
| SmartRent, Inc. **NEW** | SMRT | $116M | Covenant waiver or relief | [8-K 2026-12-11](https://www.sec.gov/Archives/edgar/data/1837014/000119312526494548/smrt-20261210.htm) |
| Instil Bio, Inc. **NEW** | TIL | $83M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1789769/000178976926000067/til-20260930.htm) |
| Jasper Therapeutics, Inc. **NEW** | JSPR | $75M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1788028/000121390026120161/ea0310332-10q_jasper.htm) |
| Greenwich LifeSciences, Inc. **NEW** | GLSI | $56M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1799788/000149315226052438/form10-q.htm) |
| Senti Biosciences Holdings, Inc. **NEW** | SNTI | $53M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1854270/000162828026074183/snti-20260930.htm) |
| Greenland Mines Ltd **NEW** | GRML | $53M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1907223/000162828026074054/grml-20260930.htm) |
| Invivyd, Inc. **NEW** | IVVD | $51M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1832038/000119312526462034/ivvd-20260930.htm) |
| OS Therapies Inc **NEW** | OSTX | $50M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1795091/000121390026120639/ea0312267-10q_ostherapies.htm) |
| Connect Biopharma Holdings Ltd **NEW** | CNTB | $40M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1835268/000183526826000047/cntb-20260930.htm) |
| T3 Defense Inc. **NEW** | DFNS | $40M | Late filing notice | [NT 10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1787518/000118518526005490/t3defnt10q093026.htm) |
| Sidus Space Inc. **NEW** | SIDU | $31M | Late filing notice | [NT 10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1879726/000149315226052429/formnt10-q.htm) |
| Z Squared Inc. **NEW** | ZSQR | $28M | Late filing notice | [NT 10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1759186/000118518526005485/zsqrnt10q093026.htm) |
| Cadrenal Therapeutics, Inc. **NEW** | CVKD | $25M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1937993/000121390026120837/ea0311341-10q_cadrenal.htm) |
| Starfighters Space, Inc. **NEW** | FJET | $25M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1947016/000106299326006081/form10q.htm) |
| Verde Clean Fuels, Inc. **NEW** | VGAS | $23M | Hired restructuring advisors / strategic alternatives | [8-K 2026-12-01](https://www.sec.gov/Archives/edgar/data/1841425/000162828026076490/verde1201268kexhibit991.htm) |
| 5E Advanced Materials, Inc. **NEW** | FEAM | $21M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1888654/000119312526463406/feam-20260930.htm) |
| Estrella Immunopharma, Inc. **NEW** | ESLA | $20M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1844417/000121390026120047/ea0309377-10q_estrella.htm) |
| Acrivon Therapeutics, Inc. **NEW** | ACRV | $20M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1781174/000119312526463419/acrv-20260930.htm) |
| BranchOut Food Inc. **NEW** | BOF | $20M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1962481/000149315226052363/form10-q.htm) |
| Aspire-Lakewood Holdings, Inc. **NEW** | ASBP | $17M | Late filing notice | [NT 10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1847345/000149315226052513/formnt10-q.htm) |
| MIRA PHARMACEUTICALS, INC. **NEW** | MIRA | $16M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1904286/000149315226052357/form10-q.htm) |
| OneMedNet Corp **NEW** | ONMD | $14M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1849380/000149315226052480/form10-q.htm) |
| Aterian, Inc. **NEW** | ATER | $13M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1757715/000143774926037245/ater20260930_10q.htm) |
| Momentus Inc. **NEW** | MNTS | $13M | Late filing notice | [NT 10-Q 2026-11-17](https://www.sec.gov/Archives/edgar/data/1781162/000114036126044415/ef20085772_nt10q.htm) |
| Host Digital Inc. **NEW** | HOST | $11M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1948864/000121390026120876/ea0311804-10q_host.htm) |
| ZeroStack Corp. **NEW** | ZSTK | $11M | Late filing notice | [NT 10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1790169/000106299326006047/formnt10q.htm) |
| Cycurion, Inc. **NEW** | CYCU | $10M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1868419/000186841926000072/cycu-20260930.htm) |
| TREASURE GLOBAL INC **NEW** | TSGB | $10M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1905956/000121390026120669/ea0311337-10q_treasure.htm) |
| AEON Biopharma, Inc. **NEW** | AEON | $9M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1837607/000183760726000089/aeon-20260930x10q.htm) |
| Stratum Holdings Corp. **NEW** | SRTM | $8M | Late filing notice | [NT 10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1879403/000121390026120735/ea0312476-nt10q_stratum.htm) |
| Nexentis Technologies Inc. **NEW** | NXTS | $6M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1789192/000149315226052070/form10-q.htm) |
| Pineapple Financial Inc. **NEW** | PTIV | $5M | Late filing notice | [NT 10-K 2026-12-01](https://www.sec.gov/Archives/edgar/data/1938109/000149315226054841/formnt10-k.htm) |
| Valion Bio, Inc. **NEW** | VBIO | $4M | Late filing notice | [NT 10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1787740/000168316826008846/valion_ext.htm) |
| NOCERA, INC. **NEW** | NCRA | $1M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1756180/000168316826008867/nocera_i10q-093026.htm) |
| Greenlane Holdings, Inc. **NEW** | GNLN | $1M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1743745/000149315226052491/form10-q.htm) |
| Stewards, Inc. **NEW** | SWRD | n/a | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1795851/000179585126000016/swrd-20260930.htm) |
| AMASS BRANDS **NEW** | AMSS | n/a | Late filing notice | [NT 10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/1851491/000157587226000798/amass054_nt10q.htm) |
| Retension Pharmaceuticals, Inc. **NEW** | RTSN | n/a | Going-concern warning | [10-Q 2026-11-18](https://www.sec.gov/Archives/edgar/data/2002988/000110465926129357/rtsn-20260930x10q.htm) |
| Cantor Equity Partners V, Inc. **NEW** | CEPV | $256M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/2034266/000121390026120662/ea0310997-10q_cantor5.htm) |
| Teamshares Inc **NEW** | TMS | $246M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/2048951/000204895126000041/tms-20260930.htm) |
| Cantor Equity Partners I, Inc. **NEW** | CEPO | $238M | Going-concern warning | [10-Q 2026-11-16](https://www.sec.gov/Archives/edgar/data/2027708/000121390026120664/ea0310993-10q_cantor1.htm) |
| Texas Ventures Acquisition III Corp **NEW** | TVA | $230M | Late filing notice | [NT 10-Q 2026-11-17](https://www.sec.gov/Archives/edgar/data/2033991/000110465926128654/tm2624492d2_nt10q.htm) |
| U.S. GOLD CORP. **NEW** | USAU | $210M | Going-concern warning | [10-Q 2026-12-14](https://www.sec.gov/Archives/edgar/data/27093/000149315226056505/form10-q.htm) |

_157 more in data/distress/ranking_latest.csv._

## What each sign means

- **Filed for bankruptcy (Chapter 11)**: The company told the SEC it filed for bankruptcy (8-K Item 1.03). Look for the first-day declaration in the court docket (kroll / stretto / epiq claims-agent sites), the DIP loan size, and whether there is a restructuring support agreement already.
- **Restructuring support agreement**: Creditors signed up to a restructuring plan. Usually a pre-packaged or pre-negotiated bankruptcy, or an out-of-court deal, is coming within weeks.
- **Transaction support agreement**: Like an RSA but for an out-of-court deal (often a liability management exercise that swaps old debt for new debt).
- **Skipped an interest payment (grace period)**: The company used the grace period on a bond coupon instead of paying on time. Classic sign it is negotiating with creditors. Check whether it pays before the grace period ends (often 30 days).
- **Chose not to pay interest**: Management chose to skip a coupon. Almost always means a restructuring is being negotiated.
- **Debt accelerated / event of default**: A default triggered (or could trigger) lenders demanding repayment early (8-K Item 2.04).
- **Forbearance agreement**: Lenders agreed not to enforce a default for a while. Buys time, but signals the company is already in default or about to be.
- **Covenant waiver or relief**: The company asked lenders to waive or loosen a financial test (like max debt/EBITDA). One waiver is common; repeated waivers are a warning.
- **Debt exchange offer + consent solicitation**: Offering bondholders new debt for old, while asking them to strip protections from the old bonds. Often a distressed exchange or liability management exercise (LME).
- **Creditor cooperation agreement**: Creditors banded together so the company can't pick them off one group at a time in an LME. A sign a fight over the debt is coming.
- **Going-concern warning**: Management or the auditor says the company may not survive the next 12 months without new money. Very common for tiny companies, so it matters most when combined with other signs or for a bigger company.
- **Late filing notice**: The company says it can't file its quarterly or annual report on time. Often covers for auditor problems, covenant breaches or restatements.
- **Exchange delisting warning**: NYSE or Nasdaq warned the company it is breaking a listing rule (usually stock under $1 or market value too low).
- **Hired restructuring advisors / strategic alternatives**: Often how companies announce they hired investment bankers and lawyers to look at a sale, refinancing or restructuring.

## How to turn a case into practice

1. Open the newest 10-Q/10-K: write down the debt stack (each loan and bond, its amount, rate, maturity, secured or not), cash, and last twelve months EBITDA.
2. Find the maturity wall and liquidity runway (cash + undrawn revolver vs. cash burn and coupons due).
3. Read the credit agreement covenants (exhibit 10.x) for LME room: baskets for unrestricted subsidiaries, non-pro-rata exchanges, how many lenders are needed to amend.
4. Build the waterfall: what is the business worth, and which class is the fulcrum (the first class that doesn't get paid in full)?
5. Ask Claude to run the restructuring-analysis skill or pitch-coach on it.

## Run status

| Check | Status | Note |
|---|---|---|
| chapter11 | PASS | 3 filings (45 raw search hits) |
| rsa | PASS | 2 filings (3 raw search hits) |
| tsa | PASS | 6 filings (13 raw search hits) |
| grace_period | PASS | 3 filings (172 raw search hits) |
| elected_not_to_pay | PASS | 0 filings (0 raw search hits) |
| acceleration | PASS | 2 filings (801 raw search hits, 400 fetched) CAPPED: raise max_hits_per_signal |
| forbearance | PASS | 38 filings (52 raw search hits) |
| covenant_waiver | PASS | 3 filings (104 raw search hits) |
| exchange_offer | PASS | 8 filings (42 raw search hits) |
| cooperation_agreement | PASS | 6 filings (22 raw search hits) |
| going_concern | PASS | 386 filings (618 raw search hits, 400 fetched) CAPPED: raise max_hits_per_signal |
| late_filing | PASS | 235 filings (236 raw search hits) |
| delisting_notice | PASS | 176 filings (406 raw search hits, 400 fetched) CAPPED: raise max_hits_per_signal |
| strategic_alternatives | PASS | 13 filings (21 raw search hits) |
