# Permit and construction radar (plain-English guide)

**What it answers:** Is a company opening, remodeling or closing sites faster or slower than a year
ago, and is it building something big it hasn't talked about yet? Construction paperwork is filed
months before a store opens, a plant runs or a closure is announced, so this is a 2-3 quarter early
read on unit growth, capacity and footprint cuts.

**Where to read it:** `data/permits/LATEST.md` (also on Pitch HQ and in the Monday email).
History: `data/permits/projects.csv` (one row per project or permit, with the date it was filed and
the date this tracker first saw it) and `data/permits/epa_sites.csv`.

**When it runs:** every Monday 12:05 UTC (7:05 AM Michigan), free on GitHub's computers, no keys,
no Claude credits. Big new projects also trigger an email alert (see `alerts.yaml`, `big_project`).

## The three sources (all free and public)

| Source | What's in it | Why it's useful | Limits |
|---|---|---|---|
| **Texas TABS registry** (Texas Dept. of Licensing and Regulation) | Every commercial building project in Texas costing $50K+: project name, cost, new build vs remodel, planned start/finish, owner, tenant, square feet | Statewide, filed 3-9 months before construction, has dollars. Texas is the biggest state for new stores. Dutch Bros alone has 270+ projects on file. | One state. Franchisees sometimes file under their own name. |
| **City and county building permits** (Socrata open data): Chicago, New York, Los Angeles, San Francisco, Seattle, Austin, Dallas, Collin County TX, Montgomery County MD (permits + occupancy certificates), New Orleans | Permits whose description or owner names the company ("tenant build-out for Starbucks", "remove signage, vacant store") | Catches openings, remodels and closures in big cities; Montgomery County covers Samsung Biologics' Rockville plant | Only names the company when the description does; landlord-filed permits can miss it |
| **EPA facility registry (ECHO)** | Every site with an air, water or hazardous-waste permit (state permits included), with compliance status and penalties | A new site under the company's name = a new plant or lab | EPA throttles GitHub's shared computers, so some weeks it is skipped (it says so) |

What I tested and left out (Dec 2026): EPA's construction stormwater notices (no public API that
works from GitHub), Texas air permits by name (only reachable through ECHO, which is included), and
Cook County demolition permits (no owner names, so they can't be tied to a company).

## How to read the report

- **Headlines** are the lines that crossed a threshold: Texas pipeline up or down 30%+ vs a year
  ago, a $10M+ project filed in the last 30 days, 3+ closure-like permits in 90 days, a capex theme
  (data centers, warehouses, battery storage) moving 30%+, a new EPA site, activity at a watched
  address. The green "Why it matters" box explains each one.
- **Opening pipeline by company:** Texas registrations in the last 13 weeks vs the same 13 weeks a
  year ago, new builds vs remodels, dollars, and how many have a planned start in the next 6 months.
- **Registrations by quarter:** the trend. Compare it with the company's reported openings 2-3
  quarters later to see how well it leads.
- **Opening / remodel / closure labels** are guesses from the words in the filing. Click through
  before you quote one in a pitch.

**Forensic uses:** (1) Texas new-build registrations vs management's opening guidance; (2) average
cost per new unit over time (rising = build-cost inflation squeezing new-unit returns); (3) planned
start dates bunching late in the year = openings slipping into next year; (4) closure permits
before a footprint "optimization" is announced; (5) capex themes as a read-through for suppliers.

## Change what it tracks

Edit `permits.yaml`:
- **Add a company:** copy a block under `companies:`, set `ticker` and `names` (the words that appear
  in project names, e.g. "Dutch Bros"). Add `owner_names` for companies that own their sites,
  `addresses` to watch a known plant, `epa_names` for the EPA lookup.
- **Add a theme:** under `themes:` (e.g. "semiconductor", "hospital", "car wash").
- **Add a city:** find its building-permits dataset on its open-data site (the id is the xxxx-xxxx code
  in the URL) and copy a line under `cities:`.
- Thresholds: `big_project_usd`, `pipeline_change_pct`, `min_projects_for_signal`.

Test: `python examples/test_permits.py` (offline). Run one source: `python permits_watch.py --only tabs`.
