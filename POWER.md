# Power queues and data centers tracker (plain-English guide)

**What it answers:** How much new power the US is trying to build, what kind (gas, batteries,
solar, nuclear), who is building it, which projects are quitting or running late, and where data
centers show up. It's the public order book for turbines, batteries and solar 1-3 years ahead, and
the best free scoreboard for the "AI needs power" trade (GEV, VST, CEG, TLN, NRG, VRT, ETN, PWR,
FSLR, FLNC, utilities, hyperscalers) and for spotting distress in renewable developers.

**Where to read it:** `data/power/LATEST.md` (also on Pitch HQ and in the Monday email).
History: `data/power/queue_history.csv` (active MW per grid operator x fuel, every week),
`eia_history.csv` (monthly), `sec_hits.csv`, `ferc_hits.csv`. Last week's full copy of the
queues: `queue_snapshot.csv.gz` (used to spot changes).

**How it works:** Every Monday at 7:50 AM Michigan time a free GitHub Actions job
(`power_watch.py`, schedule in `.github/workflows/power.yml`) does five things. No keys, no
Claude credits.

1. **Grid queues.** Before anything big plugs into the grid it must join a public waiting line
   (an "interconnection queue") at its grid operator. The tracker downloads all 7 US queues
   (ERCOT = Texas, PJM = mid-Atlantic/Virginia "data center alley", MISO = Midwest, SPP = plains,
   CAISO = California, NYISO, ISO-NE) using the free open-source `gridstatus` library, and compares
   them with last week's copy: new projects, withdrawals, newly built, and finish dates pushed later.
   It also shows gas and battery shares of new requests (12 months vs the year before).
2. **Data center tells.** Projects whose name or owner mentions a data center, hyperscaler or AI
   compute company, plus requests filed as a LOAD (a big user, not a plant). Most data centers
   hide behind LLC names, so this is a floor.
3. **EIA-860M.** Every month utilities report each plant they are building and its planned start
   date, and each plant they plan to close. Comparing the two newest months shows new plans,
   delays, cancellations, plants switched on, and **old plants whose retirement got pushed back**
   (a hard-to-fake sign the grid needs the power).
4. **SEC 8-Ks** from the last 8 days that mention a power deal (PPA, electric service agreement,
   behind-the-meter, turbine reservation) AND a data center.
5. **FERC filings** from the last 8 days mentioning data centers or large loads (the co-location
   fights that move TLN, CEG, VST). Read from FERC's daily "Combined Notice of Filings" in the
   Federal Register (free official API), because FERC's own eLibrary search blocks scripts.

**What to change:** `power.yaml`. Add a company (ticker + the names it files under, including
subsidiaries) to `companies:`; add words to `datacenter_words:`; add SEC searches to
`sec_queries:`. Commit, and the next Monday run uses them. To run it now: **Actions** >
**Power queues and data centers** > **Run workflow**.

**How to read it like an analyst:**
- Queue totals are inflated by speculative requests (historically most solar and wind requests
  withdraw), so look at trends, shares and named projects, not the raw GW.
- Gas share rising + retirements postponed + finish dates slipping = the grid is short of firm
  power: good for owners of existing plants and turbine makers.
- A listed company's name appearing in the queue before it announces a project is the kind of
  early, unpriced data a pitch can lean on. Confirm with county agendas and local news.
- The "Why it matters" box at the top (from `why.yaml`) explains each flag.

**Known limits:** Weekly changes start from the second run (the first run saves the baseline).
PJM and some operators study projects in batches ("cycles"), so new requests arrive in lumps.
EIA-860M lags about 2 months. MISO and SPP hide developer names on active projects, so the
listed-company table mostly reflects ERCOT, PJM, CAISO and NYISO. PJM works without a key; if
it ever starts asking for one, add a free PJM Data Miner key as the `PJM_API_KEY` secret.
