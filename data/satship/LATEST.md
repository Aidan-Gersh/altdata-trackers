# Satellite + shipping: 2026-12-21

Free ship tracking (IMF PortWatch, from AIS beacons) and satellite pictures (Sentinel-2) for your names: chokepoints and ports that set freight costs and show export volumes, and pictures of plants and crop areas compared with a year ago.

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

2 steps worked, 3 failed.
- PortWatch chokepoints: {'code': 429, 'message': 'Unable to perform query. Too many requests.', 'details': ['API calls quota exceeded (6286 request units)! maximum allowed request units (6000) per Minute. Retry after 60 sec.
- PortWatch ports: {'code': 429, 'message': 'Unable to perform query. Too many requests.', 'details': ['API calls quota exceeded (7185 request units)! maximum allowed request units (6000) per Minute. Retry after 60 sec.
- PortWatch countries: {'code': 429, 'message': 'Unable to perform query. Too many requests.', 'details': ['API calls quota exceeded (8213 request units)! maximum allowed request units (6000) per Minute. Retry after 60 sec.
- Sentinel-2 sites: 2 sites
- Sentinel-2 crops: 3 areas

Sources: IMF PortWatch (portwatch.imf.org, AIS data from UN Global Platform); Copernicus Sentinel-2 L2A via Element 84 Earth Search on AWS Open Data. All free, no keys.
