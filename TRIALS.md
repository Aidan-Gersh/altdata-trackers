# Clinical trial registry changes (trials_watch.py)

**What it is:** every Monday, a free robot reads every company-sponsored trial whose
ClinicalTrials.gov record changed in the past week, matches the sponsor to a listed stock, and
compares the record with **its own previous version** (the registry keeps every version; it's
the "History of Changes" tab on each trial page). It flags the edits that usually come before
news:

| Flag | What it usually means |
|---|---|
| **Terminated / Suspended / Withdrawn** (with the reason sorted into safety, efficacy/futility, funding, slow enrollment, business) | Safety/futility = the drug; funding = the company (restructuring tell); "business reasons" is often a polite futility. |
| **Primary endpoint changed** | The original endpoint may not hit, so it's swapped for an easier one (or the FDA asked for a change: check filings). |
| **Endpoint timing changed** | Measured later (needs longer to show an effect) or earlier (data in hand sooner). |
| **Delay 3-6 / 6+ months** | Readout pushed back: slow enrollment, more patients needed, or cash conservation. |
| **Enrollment target raised** | Often a "sample-size re-estimate" after an interim look: the drug works, but less than planned. |
| **Enrollment target cut / closed short / finished under-enrolled** | Patients hard to find or money short; less statistical power. |
| **Arm dropped** | A dose removed at an interim look (high dose = safety, low dose = didn't work). |
| **Pipeline-concentrated** | The company runs 8 or fewer active trials, so this one matters a lot to the stock. |
| **Quiet (no SEC filing names it)** | No 8-K/10-Q/10-K in 45 days names the trial's NCT number or acronym. |
| **Stock hasn't reacted** | Quiet, and the stock moved within 5 points of the biotech index (XBI) since the edit. |
| **Your name / Peer of PODD** | Insulet, Tandem, Dexcom, Medtronic, Beta Bionics, Abbott diabetes, Lilly and Novo (GLP-1s/insulin). |

**Read it:** `data/trials/LATEST.md` (also in the Monday digest email and on Pitch HQ). Every trial
name links to its History tab so you can see the old and new text side by side. History of every
flag: `data/trials/changes.csv` (open in Excel).

**Change what it tracks:** edit `trials.yaml` on github.com (pencil icon): your names/peers
(`focus`), sponsor-to-ticker fixes (`aliases`, e.g. Genentech -> RHHBY), and thresholds.

**How it works, step by step**
1. ClinicalTrials.gov API v2: every industry-sponsored interventional trial updated since the last run.
2. Sponsor -> ticker with the SEC's company list plus `aliases` (lead sponsor first, then industry collaborators, tagged "Partner trial").
3. For matched trials (your names first, then Phase 3, Phase 2, bigger trials), the registry's version
   history gives the last version from before the window; the two versions are compared field by field.
4. Score = points for the change x phase weight (Phase 3 = 3, Phase 2 = 2, device/NA = 1.5), x1.5 for a small pipeline.
5. Stock move since the change vs XBI (Yahoo prices), and SEC full-text search for the "quiet" check.

**Limits:** free and keyless, but polite (about 50 registry calls a minute), so it compares up to
`max_history` (650) lower-priority trials a week; your names and peers are always compared. Name
matching can misfire on generic names (check the sponsor column). If the version history is ever
unreadable it falls back to its own saved snapshot (`snapshot.json.gz`), which works from the 2nd week.

**Test it offline:** `python examples/test_trials.py`. Rebuild the report from saved data: `python trials_watch.py --offline`.
