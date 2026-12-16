# Distressed bond prices: 2026-12-15

Every US corporate bond that traded in the last 10 days at or below 80 cents on the dollar (1,874 bonds from 770 companies), from FINRA's free TRACE data. Prices are the last trade (cents per $1 of face value). Convertibles left out.

**How to read a ladder:** each company's bonds, shortest maturity first. 90+ = market expects full repayment. 20-70 = the usual **fulcrum zone** (the class likely to get the equity in a restructuring). Under 20 = little or nothing expected. TRACE doesn't say which bonds are secured: check the 10-K debt note before you call the fulcrum.

<!-- why:start -->
> **Why it matters** (what the flags below usually mean, the likely reasons, and what each one means for you. Rule-based and free; edit `why.yaml` to change it.)
>
> **How this data works:** Bond prices are the market's estimate of recovery. 90+ means full repayment expected; 20-70 is the fulcrum zone, the class likely to get the equity in a restructuring; under 20 is little or nothing. Different prices across one company's bonds show which class the market thinks is senior in practice.
>
> - **Bonds in the fulcrum zone** (XEROX CORP, ALTICE FING S A, CSC HLDGS LLC, JELD-WEN HLDG INC, COMMUNITY HEALTH NETWORK INC +27 more). _Likely why:_ The market expects a haircut but not a wipeout. _What it means for you:_ The interesting question in any restructuring case: which class converts to equity and at what value. _Check next:_ Build the waterfall: enterprise value vs each class in order of seniority.
<!-- why:end -->

## Your names (watchlist / distressed list) with distressed bonds

| Company | Why | Median px | Wk chg | Moody's / S&P | Bond ladder |
|---|---|---|---|---|---|
| XEROX HLDGS CORP | war room (stressed) | 11.3 |  | Caa3 / CCC- | 5.50% '28: **13**; 5.50% '28: **14**, 187%; 8.88% '29: **4**; 8.88% '29: **9**, 148% |
| CABLE ONE INC | distress list (CABO) | 15.5 |  | C / CC | 4.00% '30: **15**; 4.00% '30: **16**, 66% |
| XEROX CORP | war room (stressed) | 20.9 |  | Ca / CCC- | 10.25% '30: **51**, 34%; 10.25% '30: **59**; 13.50% '31: **18**, 89%; 13.50% '31: **24**; 4.80% '35: **10**, 55%; 6.75% '39: **10**, 68% |
| ALTICE FING S A | war room (stressed) | 47.0 |  | Caa2 / CCC | 9.62% '27: **46**, 207%; 5.00% '28: **47**, 91%; n/a '28: **47**; 5.75% '29: **45**, 41%; 5.75% '29: **47** |
| CSC HLDGS LLC | war room (stressed) | 50.9 |  | Caa2 / CCC- | 5.50% '27: **54**, 264%; 5.38% '28: **52**, 76%; 5.38% '28: **49**; 7.50% '28: **18**, 205%; 11.25% '28: **56**, 63%; 11.25% '28: **55**; 11.75% '29: **52**, 51%; 6.50% '29: **52** (+10 more) |
| JELD-WEN HLDG INC | war room (lme) | 54.0 |  | Caa3 / CCC | 7.00% '32: **45**, 26%; 7.00% '32: **63** |
| COMMUNITY HEALTH NETWORK INC | war room (lme) | 61.4 |  | - / A | 3.10% '50: **61**, 6% |
| DREAM FINDERS HOMES INC | war room (lme) | 81.9 |  | B1 / B+ | 8.25% '28: **90**, 15%; 8.25% '28: **93**; 6.88% '30: **81**, 14%; 7.50% '31: **75**, 16%; 7.50% '31: **83**; 8.00% '32: **72**, 16% |
| GETTY IMAGES INC | war room (ch11) | 89.5 |  | NR / D | 14.00% '28: **60**; 14.00% '28: **61**; 11.25% '30: **90**; 11.25% '30: **92**; 11.25% '30: **92** |

## Live restructuring candidates (best practice cases)

Companies with 2+ bonds, a junk rating (below BBB- / Baa3), and a median bond price between 20 and 80: the market expects a haircut but not a wipeout, so the fulcrum question is open. Lowest price first.

| Company | Industry | Bonds | Median px | Wk chg | Moody's / S&P | Bond ladder |
|---|---|---|---|---|---|---|
| XEROX CORP | TRON | 6 | 20.9 |  | Ca / CCC- | 10.25% '30: **51**, 34%; 10.25% '30: **59**; 13.50% '31: **18**, 89%; 13.50% '31: **24**; 4.80% '35: **10**, 55%; 6.75% '39: **10**, 68% |
| DOMTAR CORP | OTHI | 2 | 25.8 |  | Caa3 / CCC | 6.25% '42: **26**, 25%; 6.75% '44: **25**, 28% |
| TIME WARNER INC NEW | CABL | 6 | 27.6 |  | - / BB- | 3.80% '27: **99**, 7%; 6.50% '36: **22**, 35%; 6.10% '40: **28**, 24%; 4.90% '42: **22**, 25%; 4.65% '44: **30**, 18%; 4.85% '45: **27**, 20% |
| HERTZ CORP | OTHS | 4 | 29.0 |  | B3 / CCC+ | 12.62% '29: **44**; 12.62% '29: **46**, 53%; 5.00% '29: **10**, 120%; 5.00% '29: **14** |
| ARAGVI FIN INTL DAC | OTHF | 4 | 29.9 |  | - / D | 11.12% '29: **26**, 78%; 11.12% '29: **34**, 63%; 12.75% '31: **24**, 70%; 12.75% '31: **34** |
| METROPOLITAN OPERA | FUNN | 2 | 34.9 |  | - / BB- | 4.35% '32: **41**; 4.52% '42: **28**, 19% |
| VANKE REAL ESTATE HONG KONG CO LTD |  | 2 | 36.4 |  | - / CCC- | 3.98% '27: **35**; 3.50% '29: **38** |
| VIRGIN MEDIA O2 VENDOR FING NTS VI DESIG | OTHF | 2 | 40.0 |  | Caa1 / B- | 8.50% '33: **38**, 32%; 8.50% '33: **42** |
| CAMELOT RETURN MERGER SUB INC | BLDG | 2 | 40.7 |  | Caa3 / CCC+ | 8.75% '28: **40**; 8.75% '28: **41**, 79% |
| CSN RES S A | OTHF | 2 | 41.2 |  | Caa1 / - | 8.88% '30: **42**, 38%; 5.88% '32: **40**, 28% |
| CSN RESOURCES S A |  | 3 | 43.5 |  | Caa1 / - | 8.88% '30: **44**; 4.62% '31: **44**; 5.88% '32: **42** |
| ABRA GLOBAL FIN | OTHF | 4 | 43.6 |  | Caa1 / - | 5.00% '28: **41**; 5.00% '28: **41**; 14.00% '29: **46**; 14.00% '29: **48**, 49% |
| CSN INOVA VENTURES | OTHF | 2 | 43.7 |  | - / B- | 11.00% '30: **44**; 11.00% '30: **44**, 43% |
| LCPR SR SECD FING DESIGNATED ACTIVITY CO | OTHF | 2 | 44.0 |  | Caa3 / CCC | 6.75% '27: **45**, 132%; 5.12% '29: **43**, 44% |
| CP ATLAS BUYER INC | OTHF | 2 | 44.2 |  | Caa3 / CCC+ | 9.75% '30: **64**; 12.75% '31: **25**, 70% |
| ASTON MARTIN CAP HLDGS LTD | OTHF | 2 | 44.6 |  | Caa2 / CCC | 10.00% '29: **44**; 10.00% '29: **46**, 54% |
| FMC CORP | OTHI | 7 | 45.3 |  | B1 / B+ | 3.45% '29: **61**, 23%; 8.00% '31: **83**, 13%; 8.00% '31: **84**; 5.65% '33: **45**, 22%; 4.50% '49: **36**, 14%; 6.38% '53: **40**, 16%; 8.45% '55: **28** |
| DISCOVERY COMMUNICATIONS LLC | CABL | 15 | 46.0 |  | B2 / BB- | 3.95% '28: **93**, 10%; 3.95% '28: **94**, 9%; 4.12% '29: **79**, 15%; 4.12% '29: **80**, 14%; 3.62% '30: **70**, 15%; 5.00% '37: **46**, 15%; 6.35% '40: **46**, 16%; 6.35% '40: **52**, 15% (+7 more) |
| ALTICE FING S A | OTHF | 5 | 47.0 |  | Caa2 / CCC | 9.62% '27: **46**, 207%; 5.00% '28: **47**, 91%; n/a '28: **47**; 5.75% '29: **45**, 41%; 5.75% '29: **47** |
| SAPPI PAPIER HLDG AG | OTHI | 2 | 48.4 |  | Caa1 / NR | 7.50% '32: **41**, 30%; 7.50% '32: **56** |
| COMPANIA LATINOAMERICANA DE IN FRAESTRUC |  | 2 | 50.6 |  | - / CCC+ | 5.25% '27: **70**; 7.00% '34: **31** |
| CSC HLDGS LLC | CABL | 18 | 50.9 |  | Caa2 / CCC- | 5.50% '27: **54**, 264%; 5.38% '28: **52**, 76%; 5.38% '28: **49**; 7.50% '28: **18**, 205%; 11.25% '28: **56**, 63%; 11.25% '28: **55**; 11.75% '29: **52**, 51%; 6.50% '29: **52** (+10 more) |
| VIACOM INC NEW | CABL | 8 | 52.4 |  | B2 / B+ | 4.85% '34: **54**, 15%; 6.75% '37: **70**, 12%; 4.50% '42: **47**, 12%; 4.38% '43: **50**, 11%; 4.88% '43: **43**, 14%; 5.85% '43: **56**, 12%; 5.25% '44: **50**, 12%; 6.25% '57: **56** |
| JELD-WEN HLDG INC | BLDG | 2 | 54.0 |  | Caa3 / CCC | 7.00% '32: **45**, 26%; 7.00% '32: **63** |
| CONDUENT BUSINESS SVCS LLC / CONDUENT ST | OTHS | 2 | 54.5 |  | B3 / B- | 6.00% '29: **51**, 34%; 6.00% '29: **58** |
| TRONOX INC | CHEM | 4 | 54.8 |  | Caa2 / B | 4.62% '29: **40**, 53%; 4.62% '29: **41**; 9.12% '30: **69**, 21%; 9.12% '30: **70** |
| IHEARTCOMMUNICATIONS INC | CABL | 9 | 55.5 |  | Caa3 / CCC+ | 8.38% '27: **82**, 67%; 4.75% '28: **59**, 62%; 4.75% '28: **61**; 9.12% '29: **56**; 9.12% '29: **59**, 36%; 10.88% '30: **18**; 10.88% '30: **18**, 92%; 7.75% '30: **55**, 28% (+1 more) |
| LBM ACQUISITION LLC | OTHF | 2 | 55.8 |  | Caa1 / CCC+ | 9.50% '31: **54**, 28%; 9.50% '31: **58** |
| BRASKEM NETH FIN B V | OTHF | 10 | 56.3 |  | - / D | 4.50% '28: **57**; 4.50% '28: **58**; 4.50% '30: **56**; 4.50% '30: **56**; 8.50% '31: **59**; 1.00% '33: **56**; 8.00% '34: **56**; 8.00% '34: **58** (+2 more) |
| AOL TIME WARNER INC | CABL | 2 | 57.0 |  | - / BB- | 7.62% '31: **63**, 21%; 7.70% '32: **51**, 25% |
| ...59 more in issuers_latest.csv | | | | | | |

## Deep distress / already defaulted (median under 20)

Mostly companies already in default or bankruptcy (bonds trade on expected recovery).

| Company | Bonds | Median px | Moody's / S&P | Bond ladder |
|---|---|---|---|---|
| UNIGEL LUXEMBOURG S A | 2 | 2.4 | - / - | 15.00% '27: **2**; 13.50% '27: **3** |
| BLH ESCROW 1 LLC | 2 | 3.7 | - / NR | 11.00% '30: **4**, 297%; 11.00% '30: **4** |
| COUNTRY GARDEN HOLDINGS COMPANY LIMITED | 2 | 4.9 | - / - | 0.00% '31: **4**; 2.25% '34: **6** |
| CORNERSTONE BLDG BRANDS INC | 3 | 5.0 | Ca / CCC- | 6.12% '29: **2**, 421%; 6.12% '29: **5**; 9.50% '29: **41**, 53% |
| Accendra Health, Inc. | 3 | 7.1 | Caa2 / B- | 9.00% '32: **60**, 22%; 9.75% '33: **3**, 308%; 9.75% '33: **7** |
| QWEST CORP | 3 | 8.0 | Caa1 / B | 6.50% '51: **61**, 11%; 6.50% '56: **7**; 6.75% '57: **8** |
| XEROX HLDGS CORP | 4 | 11.3 | Caa3 / CCC- | 5.50% '28: **13**; 5.50% '28: **14**, 187%; 8.88% '29: **4**; 8.88% '29: **9**, 148% |
| CABLE ONE INC | 2 | 15.5 | C / CC | 4.00% '30: **15**; 4.00% '30: **16**, 66% |
| Mercer International Inc. | 2 | 17.6 | NR / D | 12.88% '28: **20**; 5.12% '29: **15** |
| SCC PWR PLC | 3 | 19.0 | Ca / - | 8.00% '28: **67**; 4.00% '32: **19**; 4.00% '32: **19**, 43% |
| OT MIDCO INC | 2 | 19.4 | Ca / CCC | 10.00% '30: **19**; 10.00% '30: **20**, 88% |

## Your names whose bonds are NOT distressed

| Company | Why | Bonds | Median px | Moody's / S&P |
|---|---|---|---|---|
| ALTICE FRANCE LUX 3 | war room (stressed) | 2 | 85.8 | - / CCC- |
| ALTICE FRANCE SAS | war room (stressed) | 4 | 95.1 | Caa1 / CCC+ |
| INNOVATE CORP | war room (stressed) | 1 | 90.2 | - / - |
| INSULET CORP | watchlist (PODD) | 2 | 99.6 | B1 / B+ |
| JELD-WEN INC | war room (lme) | 2 | 90.2 | Caa2 / B- |
| PYXUS HLDGS INC | war room (rsa) | 1 | 87.2 | - / - |
| STEM INC | distress list (STEM) | 2 | 46.5 | - / - |

## Rating changes in the bond data (11): details in data/ratings/LATEST.md

## How the scan went

| Step | Result |
|---|---|
| FINRA token | issued |
| FINRA bonds traded in last 30 days | 20,743 bonds |
| Watched names with traded bonds | 17 of 37 |
| Rating snapshot | 3,609 rated issuers; 11 changes vs last run |

Next step: pick a company, ask Claude to run the restructuring-analysis skill, and compare this ladder with its debt table. Bankruptcy filings are in data/bankruptcy/LATEST.md.
