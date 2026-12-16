# Exit-sign tracker (exits_watch.py)

**What it is:** a weekly, free scan of SEC filings for the moments when the people who sign the
numbers walk away, or the numbers can't be produced on time. Report: `data/exits/LATEST.md`.
It also appears in Pitch HQ ("Pitch ideas" shelf), the Monday digest, and big-event emails.

## Why this kind of data works

The CFO, the chief accounting officer and the auditor see problems months before investors do.
SEC rules force a filing when they leave (8-K Item 5.02 or 4.01) or when a report is late (NT 10-K /
NT 10-Q). Most exits are ordinary career moves, so a raw count is weak. The edge is in the
**details** most people don't read: the wording, the timing, and what happens next.

## What it looks for, and how each filing is graded

Every filing found is opened and read. Severity starts at a base and moves with what it says:

| Sign | Base | Points added (worse) | Points removed (better) |
|---|---|---|---|
| Finance / legal chief left (5.02) | CFO or CAO 3, controller or GC 2, treasurer 1 | "effective immediately" +2; fired for cause +3 / terminated +2; no "not due to a disagreement" line +1; mentions a disagreement +2; interim or no successor +1; under 2 years in the job +1; **left after the quarter ended but before its 10-Q/10-K was filed +2**; auditor also changed in the last year +1 | permanent successor named -1; retirement -1; stays on to help the handover -1 |
| Director quit over a disagreement (5.02(a)) | 6 | letter attached as an exhibit +1 | |
| Auditor fired or quit (4.01) | 2 | auditor quit +3; Big 4 -> smaller firm +2; disagreement disclosed +3; reportable event / material weakness +2; going-concern doubt +1; mid-close timing +2 | upgraded to a Big 4 firm -1 |
| Restatement (4.02) | 7 | the AUDITOR told the company +2; revenue involved +1 | |
| Late filing (NT 10-Q / NT 10-K) | 2 (10-K: 3) | reason given: restatement or investigation +5; auditor problem +3; money trouble +3; weak controls or lost staff +2; impairment +1; warns results will change a lot +1; repeat late filer +2 | |
| Fiscal year change (5.03) | 2 | | |
| Segment change | 1 | goodwill moved between units +1; follows a new CEO +1 | |

## Exit chains

A company's signs over the last 180 days are linked. Chain score = the worst sign of each kind,
added up, **+3 if a finance/legal exit came FIRST and a late filing, auditor exit, restatement or
director dispute followed** (the classic order in accounting blow-ups), +2 for three or more
different kinds. Chains rank first in the report.

## Did it work? (the paper fund's backtest)

Each sign below is rebuilt back to 2023 from SEC full-text search (`exits.yaml`, `backtest:`) and
scored as a **shadow signal** in the paper fund (weight 0: tracked, not traded). The report's
"Did these signs work in the past?" table shows the result, and `exit_cfo_retire` is a deliberate
control group: planned retirements should NOT predict anything. Only signs that prove themselves
(t-stat above ~2 with enough cases) should get a real weight in `fund.yaml`.

**First backtest (Dec 16 2026; 2023-26, 3 months after the filing, vs small caps IWM, short side: + = the stock lagged):**

| Sign | Cases | Edge | Right | t-stat | In the fund |
|---|---|---|---|---|---|
| Late 10-Q (NT 10-Q) | 1,156 | +13.0% | 70% | 8.6 | traded, weight 0.5 |
| Exit chain | 776 | +8.9% | 68% | 4.8 | traded, weight 0.5 |
| Late 10-K (NT 10-K) | 763 | +8.8% | 68% | 4.7 | traded, weight 0.4 |
| Finance chief left "effective immediately" | 2,250 | +5.4% | 62% | 7.5 | traded, weight 0.3 |
| Interim finance chief named | 1,529 | +4.3% | 59% | 4.5 | shadow |
| Finance chief retiring (control group) | 3,050 | +1.7% | 56% | 4.2 | shadow |
| Big 4 auditor out | 288 | +2.5% | 61% | 1.0 | shadow |
| Segment recast | 547 | +1.7% | 54% | 2.1 | shadow |
| Restatement (4.02) | 314 | +2.3% | 62% | 0.8 | shadow |
| Late filing citing restatement / investigation | 149 | +1.5% | 64% | 0.4 | shadow |
| Fiscal year change | 41 | -0.9% | 56% | -0.1 | shadow |
| Auditor quit | 264 | -0.6% | 63% | -0.1 | shadow |

Read it like this: the quiet, boring signs (a late 10-Q, a CFO gone with no notice) worked; the loud
headline signs (restatements, auditors quitting, late filings that SAY "investigation") did not,
probably because the stock drops the same day, before you could act. A planned retirement (the
control) barely moves, so the edge is in HOW the CFO left, not that they left. Caveats: these are
mostly small caps; delisted companies drop out of the price data (which hurts shorts, so the real
numbers are likely better); late filers are often expensive to borrow (the fund charges 20%/yr).

Earlier evidence from the red-flag scanner's history (2023-26, 3 months, vs small caps, short side):
CFO exits +2.9% (t 5.1), auditor changes +5.6% (t 3.7), exchange late-filing warnings +7.9% (t 3.1),
but auditor RESIGNATIONS showed no edge (232 cases) and restatements weren't significant (+3.8%, t 1.2).

## Changing it

Edit `exits.yaml` on github.com (pencil icon, "Commit changes"): search phrases, minimum company size
(`min_public_float`, default $100M), chain window, how many filings to read. To run it now: Actions tab,
"Weekly exit signs", "Run workflow" (type 60 in the box to rebuild two months of chains).

## Limits

- Text search finds the words; the reader then checks the sentence, but odd wording can slip through
  (open the filing before you pitch it).
- Severity points are judgment calls, not fitted to returns. The backtest is the check.
- Companies under the float bar, and foreign filers (6-K instead of 8-K), are not covered.
