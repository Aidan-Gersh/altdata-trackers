# Government contracts and patents

Every Monday at about **7:45 AM Michigan time**, GitHub checks every company in
`watchlist.yaml` for new federal contracts (USAspending.gov) and new patents (US Patent
Office), and tells you what changed since last week. Free: GitHub's computers, no Claude credits.

**Read:** [`data/contracts_patents/LATEST.md`](data/contracts_patents/LATEST.md) (summary, also in
the Monday email) and `data/contracts_patents/<TICKER>.md` (one company's detail).

## What it tracks

- **New contracts and contracts that grew** (a modification adding money), with agency and a
  link to the award page.
- **Subcontracts:** work the company gets under someone else's contract. Example from the first
  run: Palantir works as a subcontractor to General Dynamics IT and Northrop Grumman.
- **Contract dollars per quarter**, last 4 quarters vs the 4 before (a revenue proxy for
  government-heavy names). Federal fiscal years start October 1.
- **Patents:** newly granted patents, newly published applications, applications filed and
  patents granted per year, and which technology classes (CPC codes) recent applications are in
  vs older ones. A shift there is an early hint of what the company is building next.
  Applications stay secret for 18 months, so the last ~2 years of filing counts always look low.

## One-time setup for patents (about 10 minutes, free)

Contracts work right away. Patents need a free key from the US Patent Office:

1. Go to https://data.uspto.gov/apis/getting-started and sign in with (or create) a
   **USPTO.gov account**. The Patent Office asks you to verify your identity once (ID.me).
2. On that page, request an **API key** and copy it.
3. On github.com, open this repo > **Settings > Secrets and variables > Actions > New
   repository secret**. Name: `USPTO_API_KEY`. Value: the key. **Add secret**.
4. Test it: **Actions** tab > **Contracts and patents** > **Run workflow**.

The Patent Office deletes keys that go unused for 90 days; this runs weekly, so that won't happen.

## Everyday use

- **Wrong or missing results** usually mean the name needs changing in `contracts_patents.yaml`
  (`recipient` = the name on government contracts, `applicant` = the name on patents). By
  default it uses the first distinctive word of the company's name (e.g. `PALANTIR`).
- **Add a company:** `watchlist.yaml`, or `extra_tickers` in `contracts_patents.yaml`.
- **Check any company once:** Actions > **Contracts and patents** > **Run workflow** > type
  tickers. Results go to `data/contracts_patents/one_off/`.

## For Claude

Data: `awards.csv` (first_seen/last_seen per award), `subawards.csv`, `obligations.csv`,
`patents.csv`, `patent_counts.csv` in `data/contracts_patents/`. Code: `altdata/contracts.py`
(USAspending + USPTO Open Data Portal, `X-API-KEY` header) and `contracts_patents_watch.py`.
Offline test: `python examples/test_contracts_patents.py`. `PATENT_DEBUG=1` prints raw USPTO
replies. The USPTO request format was written from the API documentation and has not yet run
with a real key, so check the first run after the key is added.
