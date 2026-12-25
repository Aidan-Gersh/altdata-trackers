# FDA import shipments tracker (plain-English guide)

**What it answers:** Who is shipping what into the US, by named foreign factory, and is it rising
or falling? This is the free, legal version of "bill of lading" data, for everything the FDA
regulates (food and drinks, drugs and biologics, medical devices, cosmetics).

**Why it works:** every one of those import lines must be declared to the FDA with the foreign
maker's legal name, country, product code, port and dates, plus the customs broker who filed it and
what the FDA decided (released, held, refused). The FDA publishes ALL of those lines, free, as one
big file per month (500-800 MB, about 15 million lines). Almost nobody reads them because they are
huge. GitHub's free computers can.

**Where to read it:** `data/import_lines/LATEST.md` (also on Pitch HQ and in the Monday email).

## What's in the report

For each name in `import_lines.yaml`:
- **The company's own plants**: lines per week in the newest file vs the prior 3 files and vs a
  year ago, plus 13 months of history.
- **Products shipped**: every product they ship. For a contract manufacturer this names the
  client's molecule (Samsung Biologics' lines name drugs such as BELATACEPT, which is Bristol
  Myers Squibb's Nulojix), so a NEW or VANISHED product tells you which client is ramping or leaving.
- **Held or refused** lines: an early quality flag.
- **Peers** side by side, and **the whole product category** with each maker's share (e.g. every
  packer shipping coconut water to the US, every factory shipping insulin pumps).

Plus a market-wide **biggest movers** screen (makers whose US shipments jumped or collapsed, an
idea generator) and **Eurostat** EU import data (EU customs, keyless, about 2.5 months behind:
roughly 10 months fresher than UN Comtrade for Korea).

## What the numbers are (and aren't)

- Counts are **entry lines** (one product line on one customs entry), not dollars or kilos. More
  lines = more shipments or more products: a volume proxy. Compare a company with itself and its
  peers over time, not lines with revenue.
- "Lines per week" fixes the fact that FDA files cover 4 or 5 weeks.
- There is no US buyer name in the FDA file (the "filer" is the customs broker), so it shows the
  seller side. For the buyer side, ImportYeti stays a by-hand download (see CUSTOMS.md).
- The FDA posts a new file about once a month (the November file was up by mid-December).

## How it runs (free)

Every Monday 11:05 UTC, `.github/workflows/import_lines.yml`:
1. asks the FDA which monthly files exist and which we haven't saved;
2. downloads each missing one on its own GitHub computer at the same time (~15 min each) and keeps
   only small summaries in `data/import_lines/months/<YYYY-MM>/` (your names' lines, the top 8,000
   makers, and what FDA decided);
3. writes the report. Most weeks there's no new file and the run takes about a minute.

The first run loads 13 months (a year plus the same month last year). That costs about 3-4 hours of
GitHub's free Actions minutes once; after that about 15-30 minutes a month.

## Change what it tracks

Edit `import_lines.yaml`:
- `makers`: words from a factory's legal name (e.g. "SAMSUNG BIOLOGICS", "INSULET").
- `products`: words from the FDA product description (e.g. "INSULIN PUMP", "COCONUT.*WATER").
- `peers`: other makers to show side by side.
New names only apply to months fetched after the change. To re-read old months, delete their
folders under `data/import_lines/months/` and press **Run workflow** on the Actions tab.

Source: [FDA Data Dashboard, Imports Shipment Details](https://datadashboard.fda.gov/oii/cd/imports-shipment-details.htm);
[Eurostat Comext](https://ec.europa.eu/eurostat/web/international-trade-in-goods/database) (dataset DS-045409).
