# Distress contagion map: 2026-12-16

Who else gets hurt (or helped) when a company is in trouble: public suppliers, landlords, lenders and rivals that name each distressed company in their own 10-K / 10-Q. Pattern matching, not AI: read the evidence sentence before you rely on a row. Guide: `CONTAGION.md`.

**35** distressed names checked; **12** exposed companies found (**3** big: 10%+ of sales/rent, a 'major customer', or a non-accrual loan); **10** rivals that could gain.

<!-- why:start -->
> **Why it matters** (what the flags below usually mean, the likely reasons, and what each one means for you. Rule-based and free; edit `why.yaml` to change it.)
>
> **How this data works:** Distress spreads along contracts. Companies must disclose customers over 10% of sales, big tenants and every loan a BDC holds, so a filing names who is exposed before the hit shows up in their results. The market usually prices the distressed company in days but the counterparties a quarter later, when the bad-debt charge, lost rent or loan mark is reported.
>
> - **Big customer is in Chapter 11** (CALX). A supplier to a bankrupt company. _Likely why:_ (1) the debtor stops paying pre-filing bills, which become unsecured claims; (2) it closes stores/plants, so volume falls; (3) it squeezes suppliers for better terms as a condition of 'critical vendor' status. Offset: goods shipped in the last 20 days get 503(b)(9) priority. _What it means for you:_ Short lead: if the customer is 10%+ of sales, guidance usually comes down the next quarter. Size the receivable against the filer's quarterly EBITDA; under ~10% is a shrug, over ~30% is a story. Long lead the other way only if the filer has credit insurance and the Street overreacts. _Check next:_ The filer's latest 10-Q receivables note and whether it is on the debtor's critical-vendor or top-30 unsecured creditor list (first-day filings).
> - **Big customer is stressed (not filed yet)** (VISN, DBMM, ADEA, DTST). A supplier to a company in trouble. _Likely why:_ (1) the customer stretches payment terms to save cash; (2) it cuts orders; (3) it asks for price cuts. A filing would freeze its bills. _What it means for you:_ Early warning: watch the supplier's DSO and receivables share; this is when the risk is cheapest to short or hedge. _Check next:_ Is the customer's share of the supplier's receivables rising faster than its share of sales (slow payment)?
> - **Lender holds the distressed company's loan** (SAR, Blue Owl Credit Income Corp., HOG, SLR Private Credit BDC II LLC, Steele Creek Capital Corp +2 more). A BDC or lender with a loan to a troubled borrower. _Likely why:_ (1) the loan gets marked down; (2) it goes on non-accrual, cutting income; (3) in Chapter 11 the lender may provide the DIP or take the equity. _What it means for you:_ For BDCs, non-accruals over ~2-3% of the book often lead to dividend cuts. For RX, the lender list tells you who sits on the ad hoc group. _Check next:_ The BDC's schedule of investments (fair value vs cost) and its non-accrual list next quarter.
> - **Rival could gain share** (VERI, NKTR, LLYVA, LYV, JELD +5 more). _Likely why:_ The distressed rival cuts marketing, closes locations and loses customers who fear it will fail. _What it means for you:_ Long lead. But liquidation sales can crush prices short-term, and a rival that comes out of Chapter 11 with less debt can price more aggressively. _Check next:_ The debtor's store/plant closing list vs the rival's footprint, and the rival's next-quarter commentary on share.
<!-- why:end -->

## What's new this week

- NEW Lender: SARATOGA INVESTMENT CORP. (SAR) names Hertz [Bonds trade at distressed prices]: marked at 56% of cost
- NEW Lender: Blue Owl Credit Income Corp. names Cable One [Bonds trade at distressed prices]: marked at 77% of cost
- NEW Customer: Vistance Networks, Inc. (VISN) names Optimum Communications [Stressed (warning signs)]: named (no %)
- NEW Customer: CALIX, INC (CALX) names Brightspeed [Chapter 11]: named (no %)
- NEW Lender: HARLEY-DAVIDSON, INC. (HOG) names LiveWire Group [Chapter 11]: named (no %)
- NEW Lender: SLR Private Credit BDC II LLC names Childrens Place [Chapter 11]: named (no %)
- NEW Lender: Steele Creek Capital Corp names Xerox [Bonds trade at distressed prices]: 0.7% of net assets; marked at 103% of cost
- NEW Lender: Millrose Properties, Inc. (MRP) names Dream Finders Homes [LME / distressed exchange]: named (no %)
- NEW Customer: Digital Brand Media & Marketing Group, Inc. (DBMM) names Xerox [Bonds trade at distressed prices]: named (no %)
- NEW Lender: Blackstone Private Credit Fund names Xerox [Bonds trade at distressed prices]: marked at 101% of cost
- NEW Competitor: Veritone, Inc. (VERI) names Getty Images Holdings [Chapter 11]: named (no %)
- NEW Competitor: NEKTAR THERAPEUTICS (NKTR) names Sangamo Therapeutics [Chapter 11]: named (no %)
- NEW Competitor: Liberty Live Holdings, Inc. (LLYVA) names Vivid Seats [RSA signed (Ch 11 likely)]: named (no %)
- NEW Competitor: Live Nation Entertainment, Inc. (LYV) names Vivid Seats [RSA signed (Ch 11 likely)]: named (no %)
- NEW Customer: Adeia Inc. (ADEA) names Optimum Communications [Stressed (warning signs)]: named (no %)

## Biggest second-order exposures

Ranked by how bad the distress is x how big the link is. ★ = big link. 'Also distressed' = the exposed company is itself on a distress list (double trouble).

| # | Exposed company | Ticker | Channel | Exposure | Big? | Distressed name | Distress stage | What it means | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| 1 | SARATOGA INVESTMENT CORP. | SAR | Lender | marked at 56% of cost | ★ Yes | Hertz | Bonds trade at distressed prices | Holds its loan or securities: a mark under ~90% of cost says the lender already sees trouble; watch the next quarter's mark, PIK switches and the non-accrual list. | [10-Q 2026-10-06](https://www.sec.gov/Archives/edgar/data/1377936/000121390026107187/ea0306042-10q_saratoga.htm): "Hertz Corporation (The) / / Transportation: Consumer / / Term Loan B / / Loan / / 3M USD SOFR+ / / 3.75 % / / / 0.00 / % / / / 7.57 / % / / 6/30/2028 / / / 2,051,410 / / / / 2,024,252 / / / / 1,128,275" |
| 2 | Blue Owl Credit Income Corp. |  | Lender | marked at 77% of cost | ★ Yes | Cable One | Bonds trade at distressed prices | Holds its loan or securities: a mark under ~90% of cost says the lender already sees trouble; watch the next quarter's mark, PIK switches and the non-accrual list. | [10-Q 2026-11-05](https://www.sec.gov/Archives/edgar/data/1812554/000181255426000060/ocicslf-09302026.htm): "Cable One, Inc.(5) / / First lien senior secured loan / / S+ / 2.00 / % / / / 05/2028 / / 972 / / / $ / 972 / / / $ / 753" |
| 3 | Vistance Networks, Inc. | VISN | Customer | named (no %) | ★ Yes | Optimum Communications | Stressed (warning signs) | Slower payment (watch DSO), price cuts or lost orders come first; a filing would freeze its receivable. Check for credit insurance or a 2nd big customer. | [10-K 2026-02-26](https://www.sec.gov/Archives/edgar/data/1517228/000119312526072523/visn-20251231.htm): "…t Corporation (Comcast); TD SYNNEX Corporation; Charter Communications, Inc.; WAV, LLC; Rogers Communication Inc.; Optimum Communications, Inc.; and Exclusive Networks USA, Inc…" |
| 4 | CALIX, INC | CALX | Customer | named (no %) |  | Brightspeed | Chapter 11 | Its unpaid bills become unsecured claims (often cents on the dollar) unless it wins 'critical vendor' status; goods shipped in the 20 days before filing get priority (503(b)(9)). Watch for a bad-debt charge and lost volume from closures. | [10-K 2026-02-20](https://www.sec.gov/Archives/edgar/data/1406666/000140666626000005/calx-20251231.htm): "Our service provider customers include: ALLO Communications, LLC; Connect Holding II LLC (dba Brightspeed); CityFibre Holdings Limited; Conexon Connect, LLC; Cox Communications, Inc.; Gridiron Fiber Corp" |
| 5 | HARLEY-DAVIDSON, INC. | HOG | Lender | named (no %) |  | LiveWire Group | Chapter 11 | Holds its loan or securities (BDC/fund): loan marked down and often put on non-accrual (cuts income and dividend cover); the lender may fund the DIP or end up owning the company. | [10-Q 2026-11-04](https://www.sec.gov/Archives/edgar/data/793952/000079395226000070/hog-20260930.htm): "entered into a Convertible Delayed Draw Term Loan Agreement (Convertible Term Loan) with LiveWire Group, Inc" |
| 6 | SLR Private Credit BDC II LLC |  | Lender | named (no %) |  | Childrens Place | Chapter 11 | Holds its loan or securities (BDC/fund): loan marked down and often put on non-accrual (cuts income and dividend cover); the lender may fund the DIP or end up owning the company. | [10-Q 2026-11-03](https://www.sec.gov/Archives/edgar/data/1932591/000119312526445324/ck0001932591-20260930.htm): "…tment in ONS MSO, LLC, partially offset by unrealized appreciation on our investments in MRI Software, LLC and The Children's Place, Inc…" |
| 7 | Steele Creek Capital Corp |  | Lender | 0.7% of net assets; marked at 103% of cost |  | Xerox | Bonds trade at distressed prices | Holds its loan or securities: a mark under ~90% of cost says the lender already sees trouble; watch the next quarter's mark, PIK switches and the non-accrual list. | [10-K 2026-03-25](https://www.sec.gov/Archives/edgar/data/1817825/000121390026034052/ea0275882-10k_steele.htm): "Xerox Corporation (4) / / First Lien - Term Loan / / 11/17/2029 / / / 8.36 / % / / / S + 4.00% / / / / 4.36 / % / / / 401 / / / / 391 / / / / 401 / / / / 0.7 / %" |
| 8 | Millrose Properties, Inc. | MRP | Lender | named (no %) |  | Dream Finders Homes | LME / distressed exchange | Holds its loan or securities: a mark under ~90% of cost says the lender already sees trouble; watch the next quarter's mark, PIK switches and the non-accrual list. | [10-Q 2026-11-04](https://www.sec.gov/Archives/edgar/data/2017206/000119312526447297/ck0002017206-20260930.htm): "As of September 30, 2026, Preferred instruments, net consisted of the Company's purchase of a preferred instrument issued by Dream Finders Homes, Inc" |
| 9 | Digital Brand Media & Marketing Group, Inc. | DBMM | Customer | named (no %) |  | Xerox | Bonds trade at distressed prices | Slower payment (watch DSO), price cuts or lost orders come first; a filing would freeze its receivable. Check for credit insurance or a 2nd big customer. | [10-Q 2026-07-15](https://www.sec.gov/Archives/edgar/data/1127475/000118518526002983/dbmm10q053126.htm): "Digital Clarity's client roster has included marquee B2B technology brands: Adobe Workfront, Xerox, Aurigo, Atos, Business Optix, Revo, Britannic Technologies, Bentley Systems, Kahua, Text Anywhere, and Synergy Sky" |
| 10 | Blackstone Private Credit Fund |  | Lender | marked at 101% of cost |  | Xerox | Bonds trade at distressed prices | Holds its loan or securities: a mark under ~90% of cost says the lender already sees trouble; watch the next quarter's mark, PIK switches and the non-accrual list. | [10-K 2026-03-13](https://www.sec.gov/Archives/edgar/data/1803498/000180349826000014/bcred-20251231.htm): "Xerox Corp / (9) / SOFR + / 4.00 % / 8.34 % / 11/17/2023 / 11/17/2029 / 2,357 / 2,331 / 2,360 / 1.52" |
| 11 | Adeia Inc. | ADEA | Customer | named (no %) |  | Optimum Communications | Stressed (warning signs) | Slower payment (watch DSO), price cuts or lost orders come first; a filing would freeze its receivable. Check for credit insurance or a 2nd big customer. | [10-K 2026-02-26](https://www.sec.gov/Archives/edgar/data/1803696/000119312526076549/adea-20251231.htm): "…ing Sky), Cox, DISH Network (including Sling TV), Google (including YouTube TV), Hulu + Live TV, Optimum (formerly Altice USA), Verizon and Vodafone…" |
| 12 | Data Storage Corp | DTST | Customer | named (no %) |  | Optimum Communications | Stressed (warning signs) | Slower payment (watch DSO), price cuts or lost orders come first; a filing would freeze its receivable. Check for credit insurance or a 2nd big customer. | [10-K 2026-04-14](https://www.sec.gov/Archives/edgar/data/1419951/000173112226000564/e7502_10k.htm): "Altice USA is one of the largest broadband communications and video services providers in the United States, delivering broadband, pay television, mobile, proprietary content and advertising services to approximately 4.9 million r…" |

## Possible winners (rivals of distressed companies)

| Rival | Ticker | Channel | Distressed name | Distress stage | Evidence |
|---|---|---|---|---|---|
| Veritone, Inc. | VERI | Competitor | Getty Images Holdings | Chapter 11 | [10-K 2026-04-15](https://www.sec.gov/Archives/edgar/data/1615165/000162828026025214/veri-20251231.htm): "… third parties for our content licensing Managed Services, including IMG, Thomson Reuters Getty Images and Shutterstock, particularly in North America; however, many content owners…" |
| NEKTAR THERAPEUTICS | NKTR | Competitor | Sangamo Therapeutics | Chapter 11 | [10-Q 2026-05-08](https://www.sec.gov/Archives/edgar/data/906709/000119312526212596/nktr-20260331.htm): "…Therapeutics, Janssen, AstraZeneca and Tizona Therapeutics), regulatory T cell therapies (Sangamo Therapeutics, Inc., Quell Therapeutics, Ltd, TxCell, Inc., Sonoma Biotherapeutics,…" |
| Liberty Live Holdings, Inc. | LLYVA | Competitor | Vivid Seats | RSA signed (Ch 11 likely) | [10-K 2026-02-26](https://www.sec.gov/Archives/edgar/data/2078416/000110465926020657/tmb-20251231x10k.htm): "…rite, eTix, SeatGeek, Ticketek, and Fever; secondary ticketing companies such as StubHub, Vivid Seats, Viagogo and SeatGeek; and many others, including large technology and ecommer…" |
| Live Nation Entertainment, Inc. | LYV | Competitor | Vivid Seats | RSA signed (Ch 11 likely) | [10-K 2026-02-19](https://www.sec.gov/Archives/edgar/data/1335258/000133525826000009/lyv-20251231.htm): "…brite, eTix, SeatGeek, Ticketek and Fever; secondary ticketing companies such as StubHub, Vivid Seats, Viagogo and SeatGeek; and many others, including large technology and ecommer…" |
| JELD-WEN Holding, Inc. | JELD | Competitor | Cornerstone Building Brands | Bonds trade at distressed prices | [10-K 2026-02-23](https://www.sec.gov/Archives/edgar/data/1674335/000167433526000043/jeld-20251231.htm): "…ented, with sizable competitors including Andersen, Pella, Marvin, Ply-Gem (a division of Cornerstone Building Brands, formerly NCI Building Systems), and Milgard (a division of MI…" |
| HP INC | HPQ | Competitor | Xerox | Bonds trade at distressed prices | [10-K 2026-12-04](https://www.sec.gov/Archives/edgar/data/47217/000004721726000057/hpq-20261031.htm): "Our primary competitors include Brother Industries, Ltd., Canon Inc., Pantum International Limited, Seiko Epson Corporation, The Ricoh Company Ltd., and Xerox Corporation" |
| AVIS BUDGET GROUP, INC. | CAR | Competitor | Hertz | Bonds trade at distressed prices | [10-K 2026-02-19](https://www.sec.gov/Archives/edgar/data/723612/000072361226000012/car-20251231.htm): "Our vehicle rental operations compete primarily with Enterprise Holdings, Inc., Hertz Global Holdings, Inc., Europcar Mobility Group and Sixt SE" |
| AdaptHealth Corp. | AHCO | Competitor | Accendra Health | Bonds trade at distressed prices | [10-K 2026-02-24](https://www.sec.gov/Archives/edgar/data/1725255/000162828026011213/ahco-20251231.htm): "AdaptHealth competes with other large national providers, including Accendra Health, Lincare Holdings Inc., Rotech Healthcare, Inc., Cardinal Health, Inc" |
| GILAT SATELLITE NETWORKS LTD | GILT | Competitor | COMTECH TELECOMMUNICATIONS CORP /D… | SEC distress warnings | [20-F 2026-03-16](https://www.sec.gov/Archives/edgar/data/897322/000117891326000929/zk2634518.htm): "…aSat Inc., or ViaSat, Singapore Technologies Engineering Ltd., or ST Engineering iDirect, Comtech Telecommunications Corp, or Comtech, and Kratos Defense & Security, or Kratos…" |
| T-Mobile US, Inc. | TMUS | Competitor | Optimum Communications | Stressed (warning signs) | [10-K 2026-02-11](https://www.sec.gov/Archives/edgar/data/1283699/000128369926000010/tmus-20251231.htm): "…c., Comcast Corporation, EchoStar Corporation ("EchoStar"), Cox Communications, Inc., and Altice USA, Inc., many of which offer no-contract, postpaid and prepaid service plans…" |

## By distressed name

- Brightspeed [Chapter 11; from war room]: CALIX, INC (customer)
- Getty Images Holdings (GETYQ) [Chapter 11; from war room]: Veritone, Inc. (competitor)
- Childrens Place (PLCEQ) [Chapter 11; from war room]: SLR Private Credit BDC II LLC (lender)
- Karyopharm Therapeutics (KPTIQ) [Chapter 11]: no other public company names it this year (searched: Karyopharm Therapeutics).
- LiveWire Group (LVWR) [Chapter 11; from distress watch, war room]: HARLEY-DAVIDSON, INC. (lender)
- Sangamo Therapeutics (SGMOQ) [Chapter 11; from war room]: NEKTAR THERAPEUTICS (competitor)
- Innventure (INVVQ) [Chapter 11]: no other public company names it this year (searched: Innventure).
- Pyxus International (PYYX) [RSA signed (Ch 11 likely)]: no other public company names it this year (searched: Pyxus International).
- Vivid Seats (SEAT) [RSA signed (Ch 11 likely); from distress watch, war room]: Liberty Live Holdings, Inc. (competitor); Live Nation Entertainment, In… (competitor)
- Community Health Systems (CYH) [LME / distressed exchange]: no other public company names it this year (searched: Community Health Systems, CHS/Community Health).
- Dream Finders Homes (DFH) [LME / distressed exchange; from distress watch, war room]: Millrose Properties, Inc. (lender)
- JELD-WEN Holding (JELD) [LME / distressed exchange]: no other public company names it this year (searched: Jeld-wen).
- Xerox (XRX) [Bonds trade at distressed prices; from bond prices, war room]: Steele Creek Capital Corp (lender, 0.7% of net assets; marked at 103% of cost); Digital Brand Media & Marketi… (customer); Blackstone Private Credit Fund (lender, marked at 101% of cost); HP INC (competitor)
- Cable One (CABO) [Bonds trade at distressed prices; from bond prices, distress watch, war room]: Blue Owl Credit Income Corp. (lender, marked at 77% of cost)
- Embarq [Bonds trade at distressed prices]: no other public company names it this year (searched: Embarq).
- Cornerstone Building Brands [Bonds trade at distressed prices; from bond prices]: JELD-WEN Holding, Inc. (competitor)
- Realtruck Group [Bonds trade at distressed prices]: no other public company names it this year (searched: Realtruck).
- Accendra Health (ACCH) [Bonds trade at distressed prices; from bond prices]: AdaptHealth Corp. (competitor)
- Graftech Global Enterprises [Bonds trade at distressed prices]: no other public company names it this year (searched: Graftech Global Enterprises).
- Qwest (CTGG) [Bonds trade at distressed prices]: no other public company names it this year (searched: Qwest).
- Hertz (HTZ) [Bonds trade at distressed prices; from bond prices]: SARATOGA INVESTMENT CORP. (lender, marked at 56% of cost); AVIS BUDGET GROUP, INC. (competitor)
- Mercer International (MERCQ) [Bonds trade at distressed prices]: no other public company names it this year (searched: Mercer International).
- Optimum Communications (OPTU) [Stressed (warning signs); from war room]: Vistance Networks, Inc. (customer); Adeia Inc. (customer); Data Storage Corp (customer); T-Mobile US, Inc. (competitor)
- INNOVATE (VATE) [Stressed (warning signs)]: no other public company names it this year (searched: skipped, name too generic: add it under phrases: in contagion.yaml).
- PennantPark Floating Rate Capital Ltd. (PFLT) [SEC distress warnings]: no other public company names it this year (searched: Pennantpark Floating Rate Capital).
- New Fortress Energy Inc. (NFE) [SEC distress warnings]: no other public company names it this year (searched: New Fortress Energy).
- Brand Engagement Network Inc. (BNAI) [SEC distress warnings]: no other public company names it this year (searched: Brand Engagement Network).
- Mediaco Holding (MDIA) [Stressed (warning signs)]: no other public company names it this year (searched: Mediaco).
- FARADAY FUTURE INTELLIGENT ELECTRIC INC. (FFAI) [SEC distress warnings]: no other public company names it this year (searched: Faraday Future Intelligent Electric).
- Liminatus Pharma, Inc. (LIMN) [SEC distress warnings]: no other public company names it this year (searched: Liminatus Pharma).
- KINGSWAY Corp (KWY) [SEC distress warnings]: no other public company names it this year (searched: Kingsway).
- ONE Nuclear Energy Inc. (ONEN) [SEC distress warnings]: no other public company names it this year (searched: One Nuclear Energy).
- COMTECH TELECOMMUNICATIONS CORP /DE/ (CMTL) [SEC distress warnings; from distress watch]: GILAT SATELLITE NETWORKS LTD (competitor)
- SmartRent, Inc. (SMRT) [SEC distress warnings]: no other public company names it this year (searched: Smartrent).

## How the contagion works (bankruptcy plumbing in one minute)

- **Customers who file stop paying.** Everything owed before the filing date becomes an unsecured claim, paid at the plan's recovery (often 5-50 cents). Exceptions: goods delivered in the 20 days before filing get admin priority (Bankruptcy Code s.503(b)(9)), and a supplier the debtor can't live without may be paid in full as a 'critical vendor'. Payments received in the 90 days before filing can be clawed back as preferences.
- **Tenants who file can walk away from leases** (s.365). The landlord's claim for the lost rent is capped at the greater of one year or 15% of the remaining term, up to three years (s.502(b)(6)). Retail and office REITs feel this first.
- **Lenders mark the loan down.** BDCs list every loan at fair value each quarter; a loan going to non-accrual stops counting toward income and can threaten the dividend.
- **Rivals can win:** the distressed company cuts marketing, closes locations or loses customers who fear it will fail. That is where long ideas come from.
- **Pitch use:** a 10%+ customer in Chapter 11 is a short catalyst the market often misses for a quarter, because the hit shows up in the filer's results only after the fact (bad-debt charge, lower guidance). Check the size of the receivable against the filer's quarterly EBITDA.

## Run notes

- 38 SEC searches/filings OK, 0 failed.
- Names to check come from data/warroom, data/lme, data/distress, data/bonds and data/ratings. Add, rename or ignore names in contagion.yaml.
