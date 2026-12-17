# Conference vs earnings call tone (conf_watch.py)

**One line:** what a CEO/CFO says on stage at a mid-quarter investor conference, compared with
what they said on the last earnings call. It is the only on-the-record update between earnings
calls, and companies often pre-signal a bad (or good) quarter there.

Free: runs on GitHub's computers every Monday and Thursday (7:40 AM Michigan time). No Claude credits.

## Where the words come from

Bank conferences (Goldman Sachs Retail in September, Morgan Stanley TMT, UBS Media in December,
J.P. Morgan Healthcare in January...) are mostly webcast, and the webcasts are not free text. But
**Regulation FD** says anything material told to investors must be made public, so companies file
it with the SEC as an **8-K, Item 7.01**. Three kinds show up:

| Kind | What it is | Example |
|---|---|---|
| press release | a "business update" issued right before or during the conference | Boot Barn, Sept 2026: "same store sales improved in fiscal August and early September... EPS expected at the high end of guidance" |
| slides | the deck shown on stage (often with an updated outlook slide) | most industrials and medtechs |
| transcript | the full fireside chat, word for word (rarer) | Dollar Tree at Goldman Sachs Retailing, Sept 2021 |

The tracker searches EDGAR full-text search for every 8-K mentioning a conference, fireside chat,
investor day or analyst day, and keeps only Item 7.01 exhibits that are **not** earnings releases
(Item 2.02). Companies under $300M market cap are skipped (your names always pass).

**Blind spot:** many companies only webcast and file nothing. For those, the free route is the
replay on the company's IR site (listen to the Q&A), or the Quartr connector in Claude for a
one-off transcript (not automated, since it isn't free to run on GitHub).

## What it compares with

* **Transcripts** are compared with the **last earnings call** (management's words only; the
  same free transcript dataset as the earnings call lie detector, `CALLS.md`).
* **Press releases and slides** are compared with the **last earnings press release**, so like is
  compared with like (a written document vs a written document).
* **Guidance numbers** in the conference document are matched against the numbers in the last
  earnings release (same code as the earnings tracker, `altdata/guidance.py`).

## What it measures (`altdata/conftone.py`)

1. **Guidance stance sentences**, quoted verbatim:
   * *above plan*: "raise", "high end", "ahead of plan", "better than expected"
   * *below plan*: "lower", "low end", "below our guidance", "softer than we expected"
   * *reaffirmed*: "reaffirm", "reiterate", "on track", "comfortable with consensus"
   * *softer / stronger*: business color words in sentences about sales, demand, margins, orders
   * *quarter-to-date*: "first six weeks", "October trends", "so far this quarter", "holiday weekend"
2. **Verdict** for each document, worst first: `below plan / low end`, `above plan / high end`,
   `softer tone`, `reaffirmed, but softer`, `upbeat tone`, `reaffirmed`, `no update`.
3. **Tone gap**: net tone (confident minus negative words per 1,000) on stage minus the same
   number on the call/release. Only computed when both have 150+ words.
4. **Transcripts only**: 3-word phrases said 3+ times on the call and never on stage, and numeric
   promises from the call that were not repeated.

## Reading the report (`data/conferences/LATEST.md`)

* **Your names (last 120 days)**: anything your watchlist/idea-screen names said on stage.
* **Guidance moved mid-quarter**: the biggest tells of the week.
* **Sounded worse than on the last call**: softer words or a big negative tone gap.
* **Quarter-to-date comments**: the sentences that usually move the stock, verbatim.
* **Did it work?**: stock return vs the S&P 500 5 and 21 trading days after each filing, by
  verdict, from this repo's own history. Fill it once with Actions > "Conference vs earnings call
  tone" > Run workflow > backfill_days = 365.

Every quote has a link to the SEC filing. Full detail per company: `data/conferences/companies/<TICKER>.md`.

## Caveats (say these if a judge asks)

* Word lists, not understanding. "Low end" can be about a cost range (good news). Always read the quote.
* Some companies *always* say "high end" on stage. Look at the company's own history before you call it news.
* Conference sessions are short, so "a phrase dropped" is weaker evidence than on an earnings call.
* Coverage is only companies that file. No filing does not mean nothing was said.

## Files

`conf_watch.py` (runner), `altdata/conftone.py` (the measuring), `conferences.yaml` (knobs),
`.github/workflows/conferences.yml` (schedule), `examples/test_conferences.py` (offline test),
`why.yaml` > `conferences` (the "Why it matters" box). History: `data/conferences/history.csv`.
