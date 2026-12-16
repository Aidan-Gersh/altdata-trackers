# Satellite + shipping tracker (plain-English guide)

**What it answers:** Are ships getting through the canals and straits that set freight costs? Are
the ports that ship your companies' goods busier or quieter than a year ago? Is anything being built
at Samsung Biologics' Songdo campus or Insulet's Acton site? Are the coconut farm areas behind Vita
Coco's supply greener or browner than last year?

**Where to read it:** `data/satship/LATEST.md` (also on Pitch HQ and in the Monday email).
Side-by-side pictures (a year ago vs now) are in `data/satship/img/`. History: `data/satship/history.csv`.

**How it works:** Every Monday a free GitHub Actions job (`satship_watch.py`) does three things.
No keys, no sign-ups, no Claude credits.

1. **Ships.** The IMF's PortWatch turns ship radio beacons (AIS: every big ship broadcasts its
   position) into daily counts of ships at each port and chokepoint, plus estimated tonnes loaded and
   unloaded. The tracker compares the last 28 days with the same 28 days a year ago (52 weeks back,
   so the weekday mix matches).
2. **Sites.** Sentinel-2 is a pair of European satellites that photograph all land every ~5 days at
   10 m per pixel. The pictures are free on Amazon's cloud. For each site box it finds the clearest
   recent picture and the clearest one from a year earlier, then counts the pixels whose greenness or
   brightness changed a lot ("site changed"). It saves both pictures side by side so you can check.
3. **Crops.** Same pictures over coconut farm areas. NDVI ("greenness") is a standard number from
   the red and near-infrared light: about 0.8 for lush trees, 0.2 for bare ground.

**What to change:** everything is in `satship.yaml`: chokepoints, ports (PortWatch names), country
list, site boxes, crop boxes and alert thresholds. A box is `[west lon, south lat, east lon, north lat]`.

**Honest limits** are printed at the bottom of every report. The short version: ship tonnes are IMF
estimates for ALL goods at a port, not your company's; 10 m pictures see buildings and land, not cars;
tropical clouds hide crop areas for weeks in the wet season; Samsung Biologics and Insulet ship by air,
so their ports are context only.

## Backlog: more free satellite + shipping ideas (ranked by edge for your pitches)

All free. "Key" = needs a free sign-up you would do once.

1. **Sentinel-1 radar on plant sites and tropical areas** (keyless on Planetary Computer). Sees through
   clouds and at night, so the coconut areas and Songdo get a reading every week instead of whenever
   the sky clears. Also counts ships waiting at anchor outside a port (congestion = freight spikes).
2. **Ship queues at anchor** (Sentinel-1 radar, bright dots on dark water): count ships waiting off
   Manila, Long Beach, Laem Chabang. Queues lead freight rates by weeks.
3. **NASA Black Marble night lights** (key: free NASA Earthdata login). Night brightness of a plant or
   industrial zone tracks shifts worked; a dark plant at night means one shift. Best on 1+ km areas
   (Songdo bio cluster, Insulet's Johor plant zone, a mall or factory town).
4. **Sentinel-5P NO2** (keyless on Planetary Computer): exhaust over steel mills, refineries, cement and
   chemical clusters. A classic hedge-fund factory-activity proxy, best for industrials and China/Korea.
5. **Construction tracker for any capex story**: point a site box at any announced plant (fabs,
   battery plants, data centers, CDMO plants, casino resorts) and watch whether the build is on
   schedule vs what management says. Good short fodder when capex guidance is late.
6. **Stockpile and inventory piles**: coal, iron ore, copper concentrate, lumber, or new-car lots at
   ports (bigger bright area = more inventory). Car lots at ports were a famous auto-sales tell.
7. **Mine and quarry pit growth** (Sentinel-2 + elevation): pit and waste-dump area growth vs reported
   tonnes for miners and aggregates names (Vulcan, Martin Marietta).
8. **Retail/park/hotel parking lot fill** is NOT doable at 10 m (cars are 2 m wide). Free 0.5-1 m
   pictures exist only as occasional aerial photos (USDA NAIP, every 2 years in the US): fine for
   "did they add a building", not weekly traffic. Paid data needed for car counts; skip.
9. **Crop health for any ag-input or food name**: palm oil (Indonesia/Malaysia, for food makers),
   cocoa (Ghana/Ivory Coast, for Hershey/Mondelez), coffee (Brazil, for BROS/SBUX), avocado (Michoacan,
   for Mission Produce). Same NDVI-vs-year-ago method already built.
10. **Flaring at oil fields** (VIIRS Nightfire, key: free EOG login): flare intensity by field as a
   production and pipeline-constraint proxy for E&Ps and midstream.
11. **Panama Canal draft and Gatun Lake level** (free ACP site): lower water = fewer, lighter ships
   = freight spikes on US East Coast imports.
12. **Air cargo**: Incheon and Johor airport freight volumes (monthly airport stats, free) for
   Samsung Biologics and Insulet, which ship by air.
