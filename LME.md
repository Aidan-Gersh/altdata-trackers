# LME tracker + primer: liability management exercises, explained for interviews

**What the tracker does:** every weekday (8:20 AM Michigan time) `lme_watch.py` searches SEC filings and
the news for new liability management exercises, labels each one (uptier, drop-down, double-dip,
distressed exchange, amend & extend, lender co-op, rating-agency default call), and writes
`data/lme/LATEST.md`. That report is in your Monday digest email, and every LME company becomes a
war room case with an "LME history" section in its case file. Free, no Claude credits.

| File | What it is |
|---|---|
| `data/lme/LATEST.md` | This week's LMEs, with "what it is" and "interview angle" for each. Read this. |
| `data/lme/events.csv` | Every LME event ever found (open in Excel). |
| `lme.yaml` | The searches, your watch list and ignore list. Edit on github.com (pencil icon). |
| `lme_watch.py` | The code. `TYPES` at the top lists the words that identify each LME type. |

Run it now: github.com > this repo > **Actions** > "LME tracker" > **Run workflow** (type 90 in the
box for a 90-day look-back the first time).

---

## 1. What an LME is, in one paragraph

A company with too much debt and a maturity coming up has two choices: file for Chapter 11 (slow,
public, expensive, a judge decides) or cut a deal out of court. An LME is the out-of-court deal, but
the aggressive kind: instead of treating all lenders the same, the company teams up with a
**majority group** of lenders (usually 50.1% or 66.7% of a loan, the vote needed to change most
terms). The majority provides new money or swaps into better debt, and in exchange they get moved
**ahead of** the lenders who weren't invited. It is legal only if the loan documents allow it, which
is why every big LME ends in a lawsuit about contract wording. In the rating agencies' counts, these
distressed exchanges are now more common than bankruptcies as a form of default.

**Why the company does it:** time (pushes out maturities), cash (new money), and cheaper debt
(the majority often swaps at a discount to par). **Why the majority lenders do it:** they move
from the middle of the line to the front, so their recovery goes up, paid for by the minority.

## 2. The toolbox

### Uptier (priming exchange) — the most common
The majority lenders vote to let the company issue **new super-priority debt** that ranks ahead of
the existing loan, then swap their own old loans into it (often at a discount, e.g. 75 cents of new
"second-out" debt per $1 of old), and add new money as "first-out" debt at the very top.

Tiny example: a $1,000m first lien loan, company worth $600m. Before: every lender recovers 60%.
After the uptier, $600m of lenders swap into $500m of new super-priority debt and add $100m of new
money ahead of that. The $600m enterprise value now pays the $100m first-out and $500m second-out in
full. The $400m of excluded lenders, still "first lien" on paper, recover **zero**.

The legal hooks: (1) the **pro rata sharing** clause (all lenders get paid equally) usually has an
exception for **"open market purchases"**, and (2) subordinating the liens often needs only a
majority vote, not every lender's ("sacred rights").

### Drop-down (asset transfer)
The company moves valuable assets (brand IP, a profitable division, shares of a subsidiary) into a
subsidiary the lenders have **no claim on**: an **unrestricted subsidiary** or a non-guarantor
restricted subsidiary, using the "investment baskets" the credit agreement allows. That subsidiary
then borrows against the assets. The old lenders still have their loan, but the collateral behind
it walked out the door.

Named after the deals: **J.Crew (2016-17)** moved trademark IP to an unrestricted subsidiary,
hence the **"J.Crew blocker"** clause. **PetSmart (2018)** moved part of its Chewy stake out of the
lenders' reach, hence the **"Chewy blocker"** (a guarantor isn't released just because it stops
being wholly owned).

### Double-dip
A finance subsidiary issues new debt, lends the cash to the parent through an **intercompany
loan**, and the parent (and other guarantors) also **guarantee** the new debt. The new lender now
has two claims against the same group: the guarantee, and the intercompany loan (pledged to it).
In bankruptcy it can recover on both until it is paid in full, which shrinks what is left for
everyone else. **Pari plus** is a cousin: new debt ranks equal ("pari") with the old, plus gets an
extra claim on a subsidiary the old lenders don't have.

### Distressed exchange (with exit consents)
Bondholders swap old bonds for new ones worth less (lower principal, later maturity, PIK interest)
or ranking higher. Holders who join also vote ("exit consents") to strip the covenants from the old
bonds, so anyone who refuses is left holding a worse bond. Classic prisoner's dilemma.

### Amend & extend (A&E)
Lenders push out the maturity for a fee or higher spread. Buys time without a write-down. Watch for
the "stub" lenders who didn't extend and still have the old, earlier maturity.

### The defenses
**Cooperation agreements (co-ops):** lenders sign a pact to negotiate only as a group. If 2/3+ of
the debt is in the co-op, the company can't find a majority to prime the rest. Now standard as soon
as a company hires restructuring advisors. **Blockers** in new loan documents (J.Crew, Chewy, Serta
blockers) close the specific loopholes after each famous deal.

## 3. Landmark cases (know these cold)

| Case | Type | What happened | Lesson |
|---|---|---|---|
| **J.Crew** (2016-17) | Drop-down | Trademark IP moved to an unrestricted sub, then used for an exchange. Settled. | Created the "J.Crew blocker". |
| **PetSmart / Chewy** (2018) | Drop-down | Part of the Chewy stake moved out of lenders' collateral. Settled. | "Chewy blocker". |
| **Serta Simmons** (2020) | Uptier | 5th Circuit (Dec 31, 2024) said it was not an "open market purchase", so the excluded lenders won; Supreme Court declined review (Nov 2025). On remand (July 7, 2026) the Houston bankruptcy court ordered the participating lenders to pay $261m plus 9% interest (over $400m); settlements later cut that to about $105m plus $57m interest. | "Open market purchase" means a real secondary market purchase, not a private swap. Participating lenders can owe damages. |
| **Mitel** (2022) | Uptier | New York appellate court (Dec 2024) sided with the company: its documents allowed non-pro-rata purchases. | Same deal, different words, opposite result. **The documents decide.** |
| **Incora (Wesco)** (2022) | Uptier | Bankruptcy court (2024) found the notes deal breached the indenture; the district court reversed in 2025; appeal at the 5th Circuit. | Still being fought: courts disagree. |
| **LATAM** (2022) | Double-dip | Court upheld the double-dip structure. | Two claims can survive in bankruptcy. |
| **Trinseo** (2023) | Double-dip + pari plus | Textbook double-dip; excluded lenders challenged it in its 2026 Chapter 11. | Watch the ruling. |
| **Optimum (Altice USA)** (2025-26) | Co-op fight | The company sued its own lenders' co-op on antitrust grounds. | Companies are now attacking the defense itself. |

Trend (Covenant Review via Ropes & Gray): 47 LMEs in 2025, 37 with an uptier element. Private
credit lenders do more of them, and the US playbook is moving to Europe (Altice International
drop-down, Victoria plc uptier).

## 4. Interview questions, with the answer shape

1. **"Walk me through an uptier."** Majority lenders vote to allow new super-priority debt, swap
   into it, add new money on top. Excluded lenders get primed. Give the tiny example above, then
   name Serta vs. Mitel: same structure, opposite rulings, because of the documents.
2. **"Drop-down vs. uptier: what's the difference?"** An uptier changes the **order** of claims on
   the same assets. A drop-down changes **which assets** the claims are on.
3. **"Why would a lender agree to an LME instead of Chapter 11?"** If you're in the majority, your
   recovery goes up and you avoid court costs. If you're not, you sign a co-op early.
4. **"Is an LME a default?"** Not to the lenders (nothing was missed), but S&P marks it 'SD', Fitch
   'RD', Moody's adds '/LD'. Then they re-rate the company, often to CCC.
5. **"Do LMEs work?"** They buy time, but often don't cut enough debt; many companies do a second
   LME or file Chapter 11 within a few years. The tracker's "LME first, Chapter 11 later" table
   lists the ones it sees.
6. **"You're a minority lender in a loan with weak documents. What do you do?"** Join (or form) a
   co-op, buy enough debt to block a majority, check whether the sacred rights cover lien
   subordination, and prepare to sue on pro rata sharing and the implied covenant of good faith.

## 5. Reading the tracker's labels

- **confidence high** = an SEC filing with LME words AND stress words (liquidity, discount,
  super-priority, ad hoc group...). **medium** = one or the other. **low** = a headline with no
  clear company.
- Private companies only show up through headlines. Open the source before quoting it.
- Healthy-company noise is filtered out: A/B registered exchange offers, employee option swaps,
  plain cash tender offers. The war room also drops "LME" cases with leverage under 3x and bonds near par.

Sources for the case outcomes: Cleary Gottlieb "LME Litigation Review" (2026), Ropes & Gray
"Distressed Debt Legal Insights: 2025 Takeaways and 2026 Outlook" (Feb 2026), Linklaters on the
Serta damages ruling (Sept 2026). Check a case's latest status before an interview; several are on appeal.
