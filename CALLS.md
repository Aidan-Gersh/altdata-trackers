# Earnings call lie detector (plain-English guide)

**What it does:** every Monday and Thursday, a free GitHub computer reads every US earnings call
transcript from the last 8 days, plus the latest call of every company you care about, and
flags executives who sounded **unlike their usual selves**: hedging more, dodging questions,
making analysts re-ask, or quietly dropping a talking point or a numeric target they used to
repeat. No Claude credits, no API keys.

**Where to look:**

| File | What it is |
|---|---|
| `data/calls/LATEST.md` | This week's summary. Start here. Also goes in the Monday digest email. |
| `data/calls/companies/<TICKER>.md` | Full report for one company: score history, the most evasive answers quoted, analysts pushing back, talking points that disappeared, numbers they promised and didn't repeat. |
| `data/calls/scores.csv` | Every scored call with every measure (open in Excel; one row per call). |
| `data/calls/BACKTEST.md` | Does a high score actually predict the stock? Results summarized below. |
| `data/calls/reports/` | Every past weekly summary. |
| `calls.yaml` | The knobs: extra tickers, size floor, how many past calls count as "normal". |

## Which companies

* Every US ticker in `watchlist.yaml`
* Every name the pitch idea screen flagged in the last 14 days
* `extra_tickers` in `calls.yaml` and `earnings.yaml`
* Market-wide: every company that held a call in the last 8 days (only names over $300M market
  cap make the "biggest changes" table)

Non-US companies (like Samsung Biologics) aren't in the free source.

## Where the transcripts come from

An open dataset on Hugging Face ("defeatbeta", license ODC-BY): about 240,000 verbatim US
earnings call transcripts from 2005 to this week, split by speaker, refreshed daily from Yahoo
Finance's earnings call pages. It's one 2.3 GB file; GitHub downloads it in about a minute.
Before settling on it we checked the alternatives: EarningsCall's free tier is Apple and
Microsoft only, Motley Fool / Seeking Alpha pages block or paywall automated readers, and the
SEC only has transcripts for the few companies that file them.

## How the score works

Each call is split into the **prepared remarks** (the script) and the **Q&A** (live). The Q&A
is split into exchanges: an analyst's question and management's answer. We tell analysts from
executives using the operator's introductions ("next question comes from Robbie Marcus with
JPMorgan") and who spoke in the script.

| Measure | What it catches | Why it matters |
|---|---|---|
| Hedging in answers | "we think", "maybe", "kind of", "too early", "hard to say" per 1,000 words | Uncertainty they don't put in the press release |
| Non-answers | "we don't break that out", "not going to comment", "too early to say", "we'll follow up offline" | Gow, Larcker & Zakolyukina (2021): ~11% of questions get one; they cluster where managers have something to hide |
| Answers that miss the question | the answer uses under 20% of the question's key words | Talking past the question |
| Analysts re-asking | "just to clarify", "sorry to press", "I didn't hear you repeat the 20% target" | The analysts' own evasion detector |
| Analyst skepticism + tone | "help me understand", "reconcile", "concern", "push back" | Smart people getting nervous. Analyst tone is the measure that predicted returns in the backtest |
| Script gap | script tone minus Q&A tone | A rosy script with a nervous Q&A |
| "As you know / obviously" | general-knowledge phrases | Larcker & Zakolyukina (2012): more common in calls later found to hide misreporting |
| Extreme positive words | "fantastic", "tremendous", "unprecedented" | Same study: deceptive CEOs overdo extreme praise |
| Negations | "not", "never", "don't" in answers | Same study: deceptive CFOs use more |
| Shareholder value talk | "value creation", "shareholder return" | Same study: deceptive execs use **less** |

Each measure is compared with the company's own previous 8 calls (a z-score: how many "normal
wiggles" away from its usual level), the bad-direction moves are weighted and added up, and
that is ranked against every call scored so far: the **shift score** (0-100). 90 = this call moved
toward evasive more than 90% of all calls did; 50 = a typical quarter; 10 = unusually
forthcoming. Weights are in `SIGNALS` in `altdata/calls.py`.

"Evasive vs all" is a separate percentile: how this call's non-answers, re-asks, hedging
and missed questions compare with every call in `scores.csv`. Some management teams are
always cagey; the shift score ignores that, the percentile doesn't.

**Talking points:** 3-word phrases from the script used in at least 3 of the last 4 calls but
not this one ("record new customer starts" disappearing), plus new phrases. **Numbers they
promised:** forward-looking sentences with a number from last call ("we remain on track for
30% operating margin by 2027") whose key words don't come back. These reuse the phrase engine
from the language diff tool (`altdata/langdiff.py`), which does the same for 10-Ks and press
releases.

## How to use it in a pitch

1. A high score is a reason to **read the call**, starting with the quoted answers in the
   company report. It is not proof of anything.
2. Cross-check with the hard data: does the dodged topic match a line item the forensic tools
   flag (receivables, inventory, deferred revenue)? Did a dropped talking point line up with a
   KPI that stopped being disclosed? That combination is the forensic link judges love.
3. For a short pitch, a dropped numeric target + re-asks + a rising score over 2 to 3 calls is
   a strong slide ("management stopped repeating its 2027 margin target in Q3; three analysts
   asked about it; the CFO declined to reaffirm").
4. For a long pitch, a LOW score after bad news (management answering everything directly) is
   a credibility point.

## What the backtest found (Dec 2026, 12,197 calls from 1,153 companies, 2023-2026)

Honest answer: **the shift score on its own does not predict the stock.** The most evasive fifth
of calls did about the same as the most forthcoming fifth over the next 3 months (t-stat 1.5,
and slightly the wrong way). Single measures like non-answers and hedging were flat too. That
fits the research: Larcker & Zakolyukina found the CEO language model alone didn't earn
returns either; markets hear evasive answers quickly.

**What did predict returns: analyst mood.** Sort calls by how negative the analysts' own
questions were. The sourest fifth trailed the S&P 500 by about 4.2% over the next 3 months;
the friendliest fifth by about 1.9%. The spread is steady across all five groups and strong
(t-stat 3.6 at 3 months, 4.0 at 1 month). It's probably the market under-reacting to bad news
the analysts already sense (post-earnings drift). So the weekly report has an **Analyst mood**
column and a "Sourest analyst Q&As" table.

**How to use that:** the shift score is a **reading list** (where to look for forensic leads,
dropped targets, dodged topics), not a trading signal. Analyst mood is the closest thing to a
signal here, and best used with your own fundamental work. Full tables, including every
measure: `data/calls/BACKTEST.md`.

**In the paper fund:** calls in the sourest 20% become the fund's "Sour analysts on the earnings
call" short signal (`analyst_sour` in `fund.yaml`), backtested there against small caps like every
other signal. The friendliest 20% are tracked as a shadow signal. See `FUND.md`.

## Caveats (say these if a judge asks)

* Word lists are blunt. Sarcasm, industry jargon ("negative pressure wound therapy") and new
  CEOs (different speaking style) can move the score. That's why we compare a company with
  itself and quote the actual answers.
* Academic results are averages over thousands of calls; any single call is noisy.
* Transcripts sometimes arrive incomplete; calls with under 20 paragraphs or 2,500 words are
  skipped.
* Audio (voice stress, pauses) isn't scored. Research on vocal cues exists (Mayew &
  Venkatachalam 2012) but needs per-speaker audio, which isn't free in bulk. Text is where the
  stronger evidence is.

## Run it now / change it

* Run now: github.com > this repo > **Actions** > "Earnings call lie detector" > **Run workflow**.
* Add a company: put it under `extra_tickers` in `calls.yaml` (or in `watchlist.yaml`).
* One company on your own computer: `python calls_watch.py --only PODD` (needs `pip install duckdb`).
* Self-test, no internet: `python examples/test_calls.py`.
* Backtest: Actions > "Earnings call lie detector backtest" > Run workflow (about 30 to 60 minutes,
  free). Writes `data/calls/BACKTEST.md`.
