# FDA device clearances

**What it does.** Most medical devices need the FDA's OK, called a 510(k) clearance, before they can
be sold in the US. Twice a week (Monday and Thursday) `device_clearances.py` asks the FDA's free
database who got one, and writes `data/device_clearances/LATEST.md`.

**What you see**
- **NEW clearance** lines: posted since the last run.
- **Waiting for**: products people are waiting on. A line flips to CLEARED by itself.
- **How long the FDA took**: median days from application to clearance, by maker.
- **Latest clearances**: the newest 20, with a link to each FDA file.

**Why it helps.** Clearance starts the launch clock. The search also covers whole product categories,
so a new entrant shows up even if nobody listed it.

**Read it with care**
- A clearance is permission, not a launch.
- The database can run days to weeks behind a company's press release.
- Pending filings are secret, so "not posted" never means "rejected".

**Change what it follows:** edit `device_clearances.yaml` (makers, product codes, waiting list).
**Run it yourself:** `python device_clearances.py`. Offline check: `python examples/test_device_clearances.py`.
