# Satellite + shipping: 2026-12-16

Free ship tracking (IMF PortWatch, from AIS beacons) and satellite pictures (Sentinel-2) for your names: chokepoints and ports that set freight costs and show export volumes, and pictures of plants and crop areas compared with a year ago.

<!-- why:start -->
> **Why it matters** (what the flags below usually mean, the likely reasons, and what each one means for you. Rule-based and free; edit `why.yaml` to change it.)
>
> **How this data works:** Ships and satellites measure physical activity directly, before any company reports it. Fewer ships through a chokepoint means longer routes and higher freight bills about 1-3 months later; fewer tonnes leaving an origin port means less product shipped; new roofs or cleared land at a plant means capacity is being built; browner crop land means a smaller harvest 6-12 months out. One week is noise: trust a move that persists 3-4 weeks and lines up with another tracker (US customs, Korea exports, company guidance).
>
> - **A shipping chokepoint is disrupted** (Strait of Hormuz). Strait of Hormuz transits are -95% vs a year ago. _Likely why:_ (1) security (Houthi attacks on Bab el-Mandeb / Red Sea, Iran tension at Hormuz) sending ships around Africa; (2) low water at the Panama Canal limiting slots (drought, El Nino); (3) weaker trade on that lane (tariffs, demand); (4) a one-off: storm, accident, canal works. _What it means for you:_ Rerouting adds 10-14 days Asia to US East Coast and pushes up spot container rates; importers with contracts feel it a quarter later. Long: shippers/forwarders with spot exposure. Short/ margin risk: low-margin importers of bulky goods. _Check next:_ Look at the Cape of Good Hope row; if it is UP while Suez/Bab el-Mandeb is down, it is rerouting, not lost trade.
> - **An origin port is shipping much less** (Manila, Cebu, Saigon). Manila is -44% vs a year ago. _Likely why:_ (1) weaker exports of that country's main goods (not necessarily your product); (2) typhoons, strikes or port congestion; (3) carriers skipping the port (blank sailings) after a lane cut; (4) AIS coverage gaps (rare, but check the data date). _What it means for you:_ For a coconut origin, lasting declines can mean supply tightness or higher freight from that country. _Check next:_ Match against US customs imports from that country (data/customs/) and Philippines/Vietnam/Thailand news.
> - **A coconut area is getting browner** (Ben Tre coconut belt (Vietnam)). Greenness is -0.06 vs a year ago (NDVI). _Likely why:_ (1) drought (El Nino years dry out the Philippines and Indonesia); (2) typhoon damage; (3) harvest or replanting in part of the box; (4) a hazy picture lowering the reading. _What it means for you:_ Coconut trees cut nut output 6-12+ months after drought, so brown palms now = tighter coconut supply and higher packer prices later. _Check next:_ Look at the cloud-free share (low = less reliable) and check PAGASA/El Nino news for that region.
> - **A port is much busier** (Davao, Colombo). Davao is +98% vs a year ago. _Likely why:_ (1) front-loading ahead of tariffs or Lunar New Year; (2) restocking; (3) rerouted ships calling more often; (4) genuine demand. _What it means for you:_ Front-loading pulls demand forward, so the following months often look weak. Read with the date. _Check next:_ Is a tariff deadline or holiday close? If so, expect a reversal.
<!-- why:end -->

## Chokepoints (ships passing, last 28 days to 13 Dec 2026)

| Chokepoint | Ships | vs year ago | vs prior 28d | Container ships vs yr ago | Tankers vs yr ago | Tonnage vs yr ago |
|---|---|---|---|---|---|---|
| Suez Canal | 1,245 | +8% | +2% | +74% | -6% | +17% |
| Panama Canal | 776 | -14% | -1% | -2% | -10% | -15% |
| Bab el-Mandeb Strait | 761 | -23% | +1% | -2% | -31% | -29% |
| Strait of Hormuz | 76 | -95% | -22% | -97% | -98% | -97% |
| Malacca Strait | 6,179 | -7% | -2% | -4% | -12% | -14% |
| Cape of Good Hope | 1,970 | -21% | -15% | -47% | -2% | -24% |
| Taiwan Strait | 6,222 | +6% | +0% | +5% | +3% | +1% |
| Korea Strait | 5,356 | -7% | -6% | -5% | -5% | -8% |

- Chokepoint alert: Strait of Hormuz transits -95% vs a year ago (last 28 days)

## Ports (ships calling + estimated tonnes, last 28 days vs a year ago)

| Port | Why it's here | Ship calls | Calls vs yr ago | Tonnes in vs yr ago | Tonnes out vs yr ago | Container out vs yr ago | Data to |
|---|---|---|---|---|---|---|---|
| Manila (COCO) | Philippines: biggest coconut water origin (COCO) | 554 | -5% | -8% | -44% | -26% | 11 Dec |
| Davao (COCO) | Mindanao coconut belt's export port (COCO) | 130 | +59% | +98% | +23% | +45% | 11 Dec |
| Cebu (COCO) | Visayas coconut + packer exports (COCO) | 190 | +9% | -31% | -48% | -31% | 11 Dec |
| Saigon (COCO) | Vietnam (Ben Tre coconuts) exports (COCO) | 743 | +1% | +12% | -26% | -24% | 11 Dec |
| Laem Chabang (COCO) | Thailand container exports, Nam Hom coconut (COCO) | 546 | +24% | -4% | +2% | +0% | 11 Dec |
| Colombo (COCO) | Sri Lanka coconut exports (COCO) | 306 | +1% | +6% | +33% | +38% | 11 Dec |
| Los Angeles-Long Beach (COCO) | US West Coast imports (COCO landed cost) | 276 | -2% | -3% | -13% | -4% | 11 Dec |
| New York-New Jersey (COCO) | US East Coast imports (COCO landed cost) | 249 | -13% | +1% | -3% | -10% | 11 Dec |
| Incheon (207940.KS) | Songdo's port; Samsung Biologics ships by AIR, so this is context only | 507 | -13% | +4% | -62% | -57% | 11 Dec |
| Johor (PODD) | Near Insulet's Malaysia pod plant (Iskandar Puteri); pods move by air too, context only | 303 | -15% | -14% | -15% | -25% | 11 Dec |

- Port alert: Manila tonnes exported -44% vs a year ago (COCO)
- Port alert: Davao tonnes imported +98% vs a year ago (COCO)
- Port alert: Cebu tonnes exported -48% vs a year ago (COCO)
- Port alert: Saigon tonnes exported -26% vs a year ago (COCO)
- Port alert: Colombo tonnes exported +33% vs a year ago (COCO)
- Port alert: Incheon tonnes exported -62% vs a year ago (207940.KS)

## Whole-country container trade (30-day average vs same days a year ago)

| Country | Container exports | Container imports | Container ship calls | Data to |
|---|---|---|---|---|
| Philippines (COCO) | -1% | -2% | +6% | 11 Dec |
| Vietnam (COCO) | +5% | -9% | -2% | 11 Dec |
| Thailand (COCO) | -4% | -8% | +9% | 11 Dec |
| South Korea (207940.KS) | +0% | +5% | -8% | 11 Dec |

## Sites from space (Sentinel-2, 10 m pixels)

| Site | Latest clear picture | Year-ago picture | Site changed | Green share now | Green share yr ago | Picture |
|---|---|---|---|---|---|---|
| Samsung Biologics Bio Campus I + II (Songdo) (207940.KS) | 2026-11-22 | 2025-11-22 | 8% of pixels | 7% | 4% | [compare](img/samsung_biologics_bio_campus_i___ii__son.jpg) |
|  ↳ _Plants 1-5 plus the Campus II construction zone (Plant 6 decision due around year-end 2026)_ | | | | | | |
| Insulet HQ + Acton plant (Massachusetts) (PODD) | 2026-12-01 | 2025-11-29 | 8% of pixels | 77% | 76% | [compare](img/insulet_hq___acton_plant__massachusetts.jpg) |
|  ↳ _Nagog Park campus: parking lots and any new building show hiring/production build-out (10 m pixels: cars are not countable, only lot-level change)_ | | | | | | |

## Crop areas from space (greenness = NDVI, 0 = bare, 0.8 = lush)

| Area | Latest clear | Greenness now | Year ago | Change | Cloud-free share used |
|---|---|---|---|---|---|
| Quezon coconut belt (Philippines) (COCO) | 2026-12-12 (vs 2025-12-02) | 0.78 | 0.71 | +0.07 | 84% |
| Ben Tre coconut belt (Vietnam) (COCO) | 2026-11-22 (vs 2025-11-30) | 0.72 | 0.78 | -0.06 | 83% |
| Ratchaburi Nam Hom coconut area (Thailand) (COCO) | 2026-11-21 (vs 2025-11-21) | 0.72 | 0.65 | +0.08 | 43% |

- Crop alert: Ben Tre coconut belt (Vietnam) greenness -0.06 NDVI vs a year ago (COCO)

## Honest limits (read before quoting any of this in a pitch)

- **Ships (PortWatch):** counts come from AIS radio beacons; tonnes are IMF *estimates* from ship size
  and draft, not customs records. A port's number mixes every product, so a coconut port moving fewer
  tonnes can be a different commodity. Use it as weather (freight, congestion, disruption), and confirm
  products with US customs data (data/customs/) and Korea exports (data/korea_exports/).
- **Samsung Biologics and Insulet ship by air**, so their ports are context only. Their satellite
  sites are the useful part.
- **Satellite pictures:** 10 m pixels see buildings, cleared land, roofs and full vs empty lots,
  not cars, trucks or people. "Site changed" also picks up seasons (trees, snow, shadows) and haze;
  open the side-by-side picture before believing a number. Tropical crop areas are cloudy for months
  in the wet season, so some weeks show no clear picture.
- **Greenness (NDVI)** falls with drought but also with harvest, replanting and season; the year-ago
  comparison removes most of the season. Coconut trees respond to drought with a 6-12+ month lag in nuts.
- **Not built yet (needs a free login):** NASA Black Marble night lights (factory/city activity at
  night) needs a free NASA Earthdata token; Sentinel-1 radar (sees through clouds) is the next upgrade.

## Run status

5 steps worked, 0 failed.
- PortWatch chokepoints: data to 2026-12-13
- PortWatch ports: 10 ports found
- PortWatch countries: 4 countries
- Sentinel-2 sites: 2 sites
- Sentinel-2 crops: 3 areas

Sources: IMF PortWatch (portwatch.imf.org, AIS data from UN Global Platform); Copernicus Sentinel-2 L2A via Element 84 Earth Search on AWS Open Data. All free, no keys.
