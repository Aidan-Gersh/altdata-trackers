# Claims trading watch: who is buying bankruptcy claims

**What it is:** a free robot (GitHub Actions, no Claude credits, no AI) that reads the court notices
filed whenever someone buys a claim against a company in Chapter 11, and tells you who is buying,
in which cases, and what that likely means.

**Why it works:** when a creditor (say a trucking company owed $1.2m) sells its claim, the buyer must
file a "Transfer of Claim Other Than for Security" notice on the court docket (Bankruptcy Rule
3001(e)). The notice names the seller, the buyer, the claim number and usually the face amount. Buyers
underwrite the recovery before they pay, so the buyer list is a free look at what smart money thinks
each class will recover. Almost nobody reads these notices.

**Where to look:**
- `data/claims/LATEST.md`: war room cases, the signals worth a look, the most active buyers across
  all big courts, and the most traded cases (also in the Monday email and Pitch HQ).
- Each war room case file (`data/warroom/cases/<case>.md`) gets a **"Claims trading: who is buying"**
  section.
- `data/claims/transfers.csv`: every notice found, kept forever (open it in Excel).

**When it runs:** right after the war room and docket reader, every weekday at about 8:50 AM
Michigan time.

## Sources (all free)

| Source | What it gives |
|---|---|
| CourtListener (uses the `COURTLISTENER_TOKEN` secret you already added) | A sweep of every recent claim-transfer notice in the big bankruptcy courts, plus a search per war room case |
| Court RSS feeds | Same-day notices from the courts that publish a feed |
| The docket reader's saved filings | Notices it already downloaded, at no extra cost |

## How to read it

| Buyer type | Examples | What it usually means |
|---|---|---|
| Trade-claim shop | Argo, Cherokee, Hain, Bradford, Fair Harbor, ASM | Routine: vendors want cash now. Weak signal alone. |
| Distressed fund | Silver Point (SPCP Group), Contrarian, Whitebox, Owl Creek, Olympus Peak | The interesting one: the fund sees recovery above its price, or wants plan votes. |
| Bank desk | Goldman, JPMorgan, Jefferies | Usually a middleman; the real buyer shows up in a later notice. |

- **One buyer piling in:** a class accepts a plan only with 2/3 of the dollars and more than half of
  the holders that vote, so a buyer with just over 1/3 of a class's dollars can block the plan.
- **Amounts are face value, not price.** The price paid is private. Rule 3001(e)(2) means a filed
  proof of claim traded; (e)(1) means a claim on the company's own schedules.
- **No trading in a big case** usually means trade creditors are paid in full (a prepack), so nobody
  needs to sell.

Knobs (in `warroom.yaml`): `claims_cases`, `claims_days`, `claims_sweep_days`, `claims_sweep_pages`.
Buyer names and types live in the `BUYERS` list at the top of `claims_watch.py`.
