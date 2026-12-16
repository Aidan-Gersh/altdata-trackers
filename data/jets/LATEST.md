# Corporate jet tracker: 2026-12-16

Where company-owned jets flew, from free open flight data (adsb.lol). A company jet landing again and again near ANOTHER company's headquarters is a classic early sign of deal talks (M&A, partnerships, activist or financing meetings). Only company-registered planes; planes on the FAA privacy lists are skipped.

Data through 2026-12-15 (3 days in this report, 3 days of history). 35 company planes from 14 companies made 161 flights.

<!-- why:start -->
> **Why it matters** (what the flags below usually mean, the likely reasons, and what each one means for you. Rule-based and free; edit `why.yaml` to change it.)
>
> **How this data works:** CEOs do deal talks in person, and company jets are public: every plane broadcasts its position (ADS-B) and its registered owner is in the FAA registry. A jet landing again and again at a small airport next to another company's HQ, away from its usual routes, has preceded deals before: Occidental's jet was seen in Omaha the day before Berkshire's $10B investment (Apr 2019, flagged in a Gordon Haskett note), then in Paris just before its $8.8B asset sale to Total; hedge funds reportedly read J&J's Actelion deal (2017) the same way. But analysts call Occidental "the exception rather than the rule": most trips are customers, board seats, conferences or vacations, and careful CEOs fly NetJets or meet somewhere neutral. So the edge is in repeats, first-ever destinations and small airports with one or two HQs nearby, never a single landing.
>
> - **Repeat visits to another company's HQ** (FANG, SBAC, AWK, CMCSA). ConocoPhillips (COP)'s jet landed near Diamondback Energy (FANG) HQ on 2 different days this month. _Likely why:_ (1) an ongoing business relationship (big customer, supplier, joint venture), the most common reason; (2) a board member who sits on both boards flying to meetings; (3) deal talks (M&A, a stake, a partnership), most likely when the visits are new, clustered in a few weeks, and the plane is a big-cabin jet carrying the CEO's team; (4) a nearby non-business pull (a vacation home, a university, a hospital), which looks identical in this data. _What it means for you:_ Long the TARGET is the classic trade if it's deal talk (targets jump ~25-40% on announcement; buyers often fall). Before acting, rule out (1) and (2) in five minutes: check the 10-K for the target as a customer/supplier and the proxy for shared directors. _Check next:_ Search both 10-Ks for each other's names (customer or supplier?), compare board lists (shared director?), and look in data/jets/flights/ for whether this route ever happened before this month.
<!-- why:end -->

## Deal trips (a company's jet landed near another company's HQ)

- Repeat visits: ConocoPhillips (COP) jet landed near Diamondback Energy (FANG) HQ on 2 different days in 30 days
- Repeat visits: Jack Henry & Associates (JKHY) jet landed near SBA Communications (SBAC) HQ on 2 different days in 30 days
- Repeat visits: Jack Henry & Associates (JKHY) jet landed near American Water Works (AWK) HQ on 2 different days in 30 days
- Repeat visits: Jack Henry & Associates (JKHY) jet landed near Comcast (CMCSA) HQ on 2 different days in 30 days

| Jet owner | Landed near HQ of | Days visited | Last landing | Airport | First time there? | Other HQs nearby | Planes |
|---|---|---|---|---|---|---|---|
| ConocoPhillips (COP) | Diamondback Energy (FANG) | 2 | 2026-12-15 | Midland International Air and Space Port (KMAF) | too early to tell | 0 | N284CP |
| Jack Henry & Associates (JKHY) | SBA Communications (SBAC) | 2 | 2026-12-15 | Boca Raton Airport (KBCT) | too early to tell | 0 | N897JH |
| Jack Henry & Associates (JKHY) | American Water Works (AWK) | 2 | 2026-12-15 | Northeast Philadelphia Airport (KPNE) | too early to tell | 1 | N780JH, N895JH |
| Jack Henry & Associates (JKHY) | Comcast (CMCSA) | 2 | 2026-12-15 | Northeast Philadelphia Airport (KPNE) | too early to tell | 1 | N780JH, N895JH |
| Jack Henry & Associates (JKHY) | Roper Technologies (ROP) | 1 | 2026-12-15 | Sarasota Bradenton International Airport (KSRQ) | too early to tell | 0 | N897JH |
| Huntington Bancshares (HBAN) | Darden Restaurants (DRI) | 1 | 2026-12-13 | Orlando International Airport (KMCO) | too early to tell | 0 | N866HB |
| Jack Henry & Associates (JKHY) | Globe Life (GL) | 1 | 2026-12-14 | McKinney National Airport (KTKI) | too early to tell | 1 | N780JH, N781JH |
| Jack Henry & Associates (JKHY) | Tyler Technologies (TYL) | 1 | 2026-12-14 | McKinney National Airport (KTKI) | too early to tell | 1 | N780JH, N781JH |

## Your names

No company jets owned by or visiting your watchlist names this period (many smaller companies own no jet or fly charter, which this can't see).

## Flying much more than usual

Needs 5+ weeks of history to compare (have 3 days).

## Trips abroad (last 7 days)

None seen (coverage over oceans is thin, so long trips can show as 'signal lost').

## Busy business hubs (could be any of many companies)

Landings near 4+ headquarters (New York, Chicago, Bay Area...): bankers, lawyers, investors, or the target. Only meaningful when a company that rarely goes there suddenly does.
- Micron Technology (MU): 3 landings near San Jose (34 HQs nearby)
- Williams-Sonoma, Inc. (WSM): 1 landings near Miami (5 HQs nearby)
- Kimberly-Clark (KMB): 1 landings near Teterboro (48 HQs nearby)
- Huntington Bancshares (HBAN): 1 landings near Detroit (4 HQs nearby)
- Micron Technology (MU): 1 landings near Columbus (5 HQs nearby)
- Brown & Brown (BRO): 1 landings near Bedford (20 HQs nearby)

## Fleet followed

14 companies with a jet seen flying this period. Busiest: Quest Diagnostics (12 planes, 84 flights), Jack Henry & Associates (4 planes, 16 flights), Micron Technology (3 planes, 10 flights), ConocoPhillips (1 planes, 8 flights), Brown & Brown (2 planes, 7 flights), Weyerhaeuser (1 planes, 6 flights), Quanta Services (1 planes, 6 flights), Cummins (3 planes, 5 flights), Chevron Corporation (3 planes, 5 flights), Duke Energy (1 planes, 3 flights), Kimberly-Clark (1 planes, 3 flights), Huntington Bancshares (1 planes, 3 flights)

Full flight log: `data/jets/flights/`. Owner names matched to each ticker: `data/jets/owners_seen.csv` (spot a wrong match? add the word to skip_owner_words in jets.yaml).

## Run status

4 steps worked, 0 failed.
- companies: 506 companies; HQ found for 481 (no US map spot, mostly based abroad: ACN, ALLE, AMCR, AON, APTV, ACGL, XYZ, CB, CRH, ETN, EG, GRMN)
- archive 2026-12-13: 52,735 planes read (3.2 GB), 27,201 with an owner name, 10 company planes kept, 19 skipped for FAA privacy (LADD/PIA)
- archive 2026-12-14: 52,294 planes read (3.3 GB), 24,790 with an owner name, 21 company planes kept, 46 skipped for FAA privacy (LADD/PIA)
- archive 2026-12-15: 57,723 planes read (3.4 GB), 29,387 with an owner name, 31 company planes kept, 56 skipped for FAA privacy (LADD/PIA)

Sources: adsb.lol open flight archive (github.com/adsblol, ODbL 1.0); owner names from the FAA registry as carried in that archive; S&P 500 list + HQ cities (github.com/datasets); airports (OurAirports); SEC company names. Caveats: executives also fly charter and fractional jets (invisible here), many companies own jets through trusts, and a trip can be a customer, a board seat, a banker, or a vacation.
