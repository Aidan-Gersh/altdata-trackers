# Lawsuit radar (plain-English guide)

**What it is.** Every weekday this tracker lists new lawsuits against listed companies that are
*not* in bankruptcy (bankrupt ones live in the war room), and says what each one means for you:

1. **Securities class actions**: shareholders suing because the stock fell after the company
   allegedly misled them.
2. **Law firm "investigations"**: the step before a suit. Firms advertise right after a big drop.
3. **Big commercial suits** in federal court: antitrust, patent, fraud, trade secrets and RICO,
   where a listed company worth $1bn+ is a party (as defendant or as plaintiff).

Report: [`data/lawsuits/LATEST.md`](data/lawsuits/LATEST.md). It is also in the Monday digest email
and on Pitch HQ (shelf "Pitch ideas"). Runs weekdays 13:15 UTC (8:15 AM Michigan). Free, no Claude credits.

## Where the data comes from (all free)

| Source | What it gives | Notes |
|---|---|---|
| Law firm press releases (found through Bing News and Google News RSS) | Ticker, class period, lead-plaintiff deadline, court, which firm, what is alleged | Firms like Rosen, Pomerantz and Robbins Geller publish a release for every case. The tracker opens each release and reads it. |
| CourtListener (Free Law Project's copy of the federal courts' PACER system) | New federal cases by type of suit ("nature of suit"): securities, antitrust, patent, fraud... | Uses your `COURTLISTENER_TOKEN` secret. Party names are matched to tickers with the SEC's company list (strict match, so "Apple Hospitality" is not Apple). |
| SEC full-text search | 8-Ks where a company tells investors it was sued | The company itself thinks it is material. |
| Yahoo Finance | The stock drop right after the class period ends, the move since, market cap | Free, through the `yfinance` library. |

## Words you need (interview vocabulary too)

- **Class period**: the dates the company allegedly misled investors. Anyone who bought then can join.
- **Corrective disclosure**: the news at the end of the class period that made the stock fall. The
  "drop" column measures it (lowest close in the 3 trading days after, vs the day before).
- **Lead plaintiff deadline**: under the PSLRA (a 1995 law), the first firm to sue must publish a
  notice, and investors have **60 days** to ask to lead the case. That's why firms keep putting out
  "deadline reminder" releases, and why the tracker estimates the filing date as deadline minus 60 days.
- **Pile-on**: many firms advertising the same case. They do it when they expect big damages
  (a big drop times lots of retail shareholders). Volume firms (Rosen, Pomerantz, Levi & Korsinsky...)
  advertise nearly everything; **institutional** firms (Robbins Geller, Bernstein Litowitz, Labaton,
  Kessler Topaz...) represent pension funds and take fewer, stronger cases.
- **Merger-vote investigations** (Halper Sadeh, Monteverde...) chase almost every deal and usually
  end with extra disclosure. Counted but not listed: noise.
- **Dismissal**: roughly half of securities class actions are dismissed (Cornerstone Research / NERA
  yearly reviews), mostly because plaintiffs can't show the company *knew* (scienter).
- **Section 510(b)**: in Chapter 11, shareholder securities-fraud claims rank below every creditor.

## How to read the why-it-matters notes

The notes are rule-based (no AI, labelled inference). The main rules:

- A big drop already happened, so the suit is a **lagging** signal. It matters through costs,
  distraction and what discovery uncovers, not as a new price shock.
- **Accounting / restatement** allegations are the most serious: they settle for more and lead to
  CFO and auditor changes. For a short, check the red-flag and comment-letter trackers.
- **After a short-seller report**: the suit borrows the short's thesis. Read the original report.
- **A regulator is involved**: government cases feed plaintiffs evidence, so suits get stronger.
- **Public company vs public company** (commercial): a fight over a market, read it as a moat signal.
- **Patent suit from a non-listed plaintiff**: often a patent-licensing firm, usually noise.
- **Your names and rivals** (from `lawsuits.yaml`) are always listed first.

## Settings (`lawsuits.yaml`)

`watch` = your companies, their other names, and their rivals. `days`, `active_days`, `pile_on`,
`min_market_cap`, the news searches and the kinds of commercial suit can all be changed there.

## Test it

`python examples/test_lawsuits.py` (offline, fake releases). `python lawsuit_watch.py --offline`
rebuilds the report from saved history. `LAWSUIT_DEBUG=1 python lawsuit_watch.py` prints samples.
