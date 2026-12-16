# Weather + crop exposure tracker (plain-English guide)

**What it answers:** "Is the weather hurting the crops my companies buy, and has the market noticed yet?"

Report: `data/weather/LATEST.md` (also on Pitch HQ, shelf "Your watchlist's alt data", and in the
Monday email). Runs every Monday at 8:10 AM Michigan time on GitHub's free computers. No keys,
no Claude credits. Settings: `weather.yaml`. Code: `weather_watch.py`. Offline test:
`python examples/test_weather.py`.

## What it checks, for each growing region

| Check | Source (free) | What it tells you |
|---|---|---|
| Root-zone soil moisture, last 30 days, ranked vs the same weeks of 1991-last year | NASA POWER | Drought. Under the 20th percentile is drought-like, under the 10th is severe |
| Rain, last 90 days, as % of normal and ranked | NASA POWER | Whether the dry spell is long enough to matter |
| Heat days and frost nights vs normal (last 30 days) | NASA POWER | Heat damage at flowering, frost on coffee/citrus |
| Next 16 days: rain vs normal and the lowest temperature | Open-Meteo forecast | Frost watches and dry spells coming |
| El Nino / La Nina (weekly Nino-3.4 + NOAA alert status) | NOAA CPC | The big tilt: El Nino dries Southeast Asia, India, West Africa, Australia |
| Cyclones, floods, droughts within 500 km | GDACS (EU/UN) | Typhoons on coconut belts, hurricanes on Florida citrus |
| % of the state in drought | US Drought Monitor | Official cross-check for the US regions |
| Futures 1- and 3-month moves; exposed stocks vs the S&P | Yahoo Finance | "Priced in?" |
| Coconut belts' greenness (NDVI) | the satellite tracker (`data/satship/`) | Whether the trees already show it |

## The score

Each region gets a 0-100 stress score: the worst of dryness, heat, frost and (cocoa only) too much
rain, halved outside the crop's critical months (e.g. US corn only really matters Jun-Aug). A crop's
score is the weighted average of its regions. It is a ranking of what to read this week, not a
yield forecast.

## Alert lines (the "why it matters" box explains each)

- **Weather alert**: a region scored 60+.
- **Persistent stress**: the same region 3 Mondays in a row (real drought, not one dry week).
- **Crop alert**: a crop's weighted score is 45+.
- **Not priced yet?**: crop stressed but its futures are up less than 5% in 3 months. The variant-view setup.
- **Rally without weather / Easing costs**: futures moved 15%+ while the growing regions look calm.
- **Frost watch / Dry spell ahead**: from the 16-day forecast.
- **Storm alert**: an orange/red GDACS cyclone, flood or drought within 500 km.
- **Coconut check**: weather vs satellite greenness for the three coconut belts the satellite tracker photographs.

## How it fits with the other trackers (for COCO)

Weather (this tracker) is the cause, months early. Satellite greenness (`data/satship/`) shows the
trees reacting 1-3 months later. Ports and ships (`data/satship/`) and US customs cost per liter
(`data/customs/`) show supply and price reaching Vita Coco a few quarters after that. A drought that
shows in all three is pitch-grade evidence.

## To add a crop or region

Edit `weather.yaml`: copy a region line, change the name, `at: [latitude, longitude]`, `weight`
(rough share of supply) and `critical` months. Add tickers to `hurt` (costs rise when the crop is
short) or `helped`. Nothing else needs changing.

## Limits

One ~50 km grid cell per region; NASA soil moisture can lag a few weeks (the table shows the date);
forecast skill fades after ~7 days; companies hedge and buy forward, so weather reaches their
margins slowly. Trust stress that persists and shows in 2+ regions.
