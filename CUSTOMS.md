# US customs imports tracker (plain-English guide)

**What it answers:** How much coconut water the US is importing, what importers pay per liter,
what ocean freight costs per liter, and how much tariff they pay. Vita Coco imports everything, so
these three per-liter costs are the "weather report" for its gross margin, about 5-6 weeks after
each month ends and well before the company reports.

**Where to read it:** `data/customs/LATEST.md` (also on Pitch HQ and in the Monday email).
**Why some year-over-year cells say n/a:** coconut water only got its own US customs codes on Feb 1,
2026. Until Feb 2027 the report compares a "basket" instead: the old mixed juice code against the
three codes it was split into (coconut water plus other juices). Read it as a direction.

History: `data/customs/monthly.csv` (one row per month x product code x country).

**How it works:** Every Monday a free GitHub Actions job (`customs_watch.py`) asks the US Census
trade API for every 10-digit product code under heading 2009.89 whose official description says
COCONUT, for every country. It keeps the value paid to the seller, the "import charges"
(freight + insurance), the duty paid, and the liters. No Claude credits.

## One-time setup (waiting on you): free Census key

1. Go to https://api.census.gov/data/key_signup.html, enter your organization ("University of
   Michigan") and your email, and accept the terms. The key arrives by email in a few minutes.
   Click the activation link in that email.
2. In GitHub: repo `altdata-trackers` > **Settings** > **Secrets and variables** > **Actions** >
   **New repository secret**. Name: `CENSUS_API_KEY`. Secret: paste the key. **Add secret**.
3. Go to **Actions** > **US customs imports** > **Run workflow**. The report fills in.
   (The same key also turns on the US-import part of the Korea exports tracker.)

## ImportYeti (by hand only)

ImportYeti's free-account terms ban "any robot, spider, script... or other automated device",
so nothing here logs in to ImportYeti. Instead you download an export yourself once a month
and upload it to `data/customs/manual/` (steps in that folder's README). The tracker counts
shipments per month and lists the top buyers in each file. Never put your ImportYeti login
in the repo.

What we already know (15 Dec 2026, public page): Copra's Thai factory, CB Coconuts (Bangkok),
ships almost everything to Copra itself (2,017 shipments since 2017). The other buyers are tiny:
Acme Food Sales (Seattle), Demakes Enterprises (Lynn, MA), Azure Standard. So customs records
show Copra's monthly volume, not which retailer buys its private label. That needs an expert call.

## Change what it tracks

Edit `customs.yaml`: add another product with its heading (`hts_prefix`) and a word from the
official description (`hts_search`), e.g. for avocados, olive oil or another import-heavy pitch.

## Named-company shipments (no key needed)

For WHO is shipping (by named foreign factory) see [IMPORT_LINES.md](IMPORT_LINES.md): the FDA's
monthly import-line files cover coconut water packers (including CB Coconuts, Copra's factory),
Samsung Biologics and Insulet, with no key and no bot rules to break.
