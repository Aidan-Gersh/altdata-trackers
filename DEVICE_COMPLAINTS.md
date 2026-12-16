# FDA device complaints tracker (MAUDE)

**What it answers:** are more people reporting problems with a company's medical devices than
a year ago, faster than its sales are growing, and faster than its rivals?

**Where to read it:** `data/device_complaints/LATEST.md` (also in the Monday email).

## How it works, in plain words
When a medical device malfunctions or hurts someone, the maker must file a report with the FDA.
Those reports sit in a public database called MAUDE, and the FDA's free openFDA website can count
them. Every Monday at 12:20 UTC (7:20 AM Michigan) GitHub runs `device_complaints.py`, which:

1. Counts reports per month for the whole maker (every product) and for each brand.
2. Compares the last 3 full months with the same months a year earlier, split by type
   (death / injury / malfunction) and by the FDA's "product problem" code. The table of
   **fastest-rising problems** is where leads come from (e.g. "Occlusion" doubling its share).
3. Divides by revenue from SEC filings: **reports per $1M of sales**. If that ratio climbs, it's
   not just more users.
4. Runs the same count for rivals (Tandem, Beta Bionics, Medtronic, Dexcom for Insulet). If
   everyone jumps together it's probably an FDA rule or reporting change, not a company problem.

## Changing what it covers
Edit `device_complaints.yaml`. Any watchlist company with `fda_devices:` is added automatically.
Give the maker name as the FDA writes it (one distinctive word, e.g. `INSULET`).

## How to use it in a pitch (and the caveats a judge will raise)
- Counts are **not failure rates**. Makers file in batches; new products and label changes move counts.
- Pair a spike with other evidence: app-store reviews, Reddit, recalls (all in `data/PODD/`), and
  the 10-Q lines for warranty, returns and inventory write-downs.
- The best slide is usually the ratio (reports per $1M of sales) next to the rival control group.

## The optional free key (fixes "allowance used up")
openFDA gives each internet address ~1,000 free requests a day without a key. GitHub's computers
share addresses with strangers, so that allowance is sometimes gone. A free key fixes it:
1. Go to https://open.fda.gov/apis/authentication/ and press **Get API Key** (just an email).
2. In this repo on GitHub: Settings > Secrets and variables > Actions > New repository secret,
   name `OPENFDA_API_KEY`, paste the key.
