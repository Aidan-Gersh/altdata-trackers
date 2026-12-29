# altdata-watchers

Free alternative-data scrapers for stock pitches, plus a **weekly watcher** that runs them on
GitHub's free computers every Monday and saves the results here, so a time series builds up
for every company you care about. It uses no Claude credits. Claude reads the saved history
when you start a pitch.

## Every report explains itself ("Why it matters")

Each tracker report starts with a green **Why it matters**
box. For every signal in that week's report it says the **likely reasons** it happens (most
common first), **what it means for you** (long, short, restructuring, interviews), the one
**check** that tells the reasons apart, whether the signal **worked in your own backtest**
(the paper fund's 2023-2026 test). It's rule-based and free: `why.py` reads the reports,
`why.yaml` holds the explanations in plain English (edit it to change any wording or add a
signal). Newsletter pages also get a "Why it happened, in the author's own words" list.

## Public scrapers, private notes

This repo holds only the scrapers and the data they collect from public sources, so it runs on
GitHub's free unlimited minutes for public repos. The owner's notes, theses, newsletter library,
dashboard, digest email and alerts live in a separate private repo that reads this one's `data/`.

## 0. The weekly watcher (start here)

**What happens every Monday at 6 AM (Michigan time):** GitHub starts a free computer, runs
`watch.py` on every company in `watchlist.yaml`, and saves the new data into the `data/`
folder of this repo. Your Mac can be off.

**Where things are:**

| Path | What it is |
|---|---|
| `watchlist.yaml` | The only file you edit: which companies, which checks. Instructions are inside it. |
| `data/LATEST.md` | Plain-English summary of what changed this week. Read this first. |
| `data/reports/` | Every past weekly summary. |
| `data/<TICKER>/` | The history CSVs for one company (open them in Excel). |
| `data/<TICKER>/snapshots/` | Full lists on each date (all open jobs, all trials, page text) for diffs. |
| `data/run_log.csv` | PASS/FAIL for every check on every run. |
| `watch.py` | The runner. |
| `.github/workflows/weekly.yml` | The schedule GitHub follows. |
| `data/earnings/LATEST.md` | Earnings season tracker: beats/misses, guidance, stock reactions, upcoming reports (section 0d). |
| `data/macro/LATEST.md` | Macro + market dashboard: yields, credit spreads, stocks, oil, Fed expectations, economy, with weekly changes and what they mean (section 0f). |
| `data/comp_radar/LATEST.md` | Competition radar: new stock pitch / restructuring comps and deadlines coming up (see `COMP_RADAR.md`). |
| `data/footnotes/LATEST.md` | Footnote diff: quiet changes in 10-Q/10-K footnotes (revenue recognition, segments, reserves, related parties, accounting policies), scored vs. each note's usual churn (see `FOOTNOTES.md`). |
| `data/comment_letters/LATEST.md` | SEC comment letters: which companies the SEC is questioning about their accounting, and how they replied (section 0j). |
| `data/events/LATEST.md` | Market-wide event calendar: IPOs, lock-up expiries, spinoffs, FDA decision dates, investor days (section 0j). |
| `data/bankruptcy/LATEST.md` | Chapter 11 docket watcher: new cases, first-day filings, DIP loans, plan milestones (section 0h). |
| `data/bonds/LATEST.md` | Distressed bond prices from FINRA: live restructuring candidates with each company's bond ladder (section 0h). |
| `data/fund/LATEST.md` | Paper hedge fund: scoreboard vs the S&P, this week's trades with reasons, holdings, which signals work (section 0m, `FUND.md`). |
| `data/calls/LATEST.md` | Earnings call lie detector: executives who hedged, dodged questions or dropped talking points vs their own past calls (section 0l, `CALLS.md`). |
| `data/conferences/LATEST.md` | Conference vs earnings call tone: mid-quarter investor-conference remarks (Reg FD 8-Ks) vs the last call: guidance walked up/down, "reaffirmed but softer", quarter-to-date quotes (section 0l2, `CONFERENCES.md`). |
| `data/best_lead/LATEST.md` | **Daily best-lead email**: the ONE company flagged by the most independent trackers today, with what each saw, why (ranked reasons), so what (long / short / restructuring), "is it priced in?" and what to check. Every morning (`BEST_LEAD.md`). |
| `data/alerts/LATEST.md` | Big-event email alerts: Chapter 11s on your list, insider clusters, sour calls, activists, downgrades, broken trackers. Emailed within minutes, not Mondays (`ALERTS.md`). |
| `data/lme/LATEST.md` | LME tracker: uptiers, drop-downs, double-dips and distressed exchanges as they happen, each with a plain-English "what it is" and "interview angle". Weekdays; primer with the landmark cases in `LME.md`. |
| `data/ratings/LATEST.md` | Credit rating downgrades, upgrades, watches and outlook changes (section 0h). |
| `data/traffic/LATEST.md` | Web traffic + app ranks: App Store new ratings (download proxy), exact Google Play installs, Apple chart ranks, a screen of public-company apps climbing/falling, website traffic rank, and years of ratings vs revenue. Daily (`TRAFFIC.md`). |
| `data/buzz/LATEST.md` | Social product buzz: Reddit share of voice for consumer brands vs their rivals in the same subreddits (pumps, coconut water, coffee, running shoes, western wear, rentals, dating apps, bowls), tone of the mentions, and the most-discussed posts. Mondays (`BUZZ.md`). |
| `data/contagion/LATEST.md` | Distress contagion map: for every distressed company, the public suppliers, landlords, lenders (BDCs) and rivals that name it in their own 10-K/10-Q, with the % exposure and what it means in a Chapter 11. Mondays; guide in `CONTAGION.md`. |
| `data/trials/LATEST.md` | Clinical trial registry changes: every listed drug/device company's ClinicalTrials.gov edits vs the previous version (endpoint swaps, delays, enrollment changes, dropped arms, stopped trials), scored, with the stock move vs XBI and a 'quiet' check. Mondays (`TRIALS.md`). |

**Add or change a company:** on github.com open `watchlist.yaml`, click the pencil icon
(top right of the file), edit, then click the green **Commit changes** button. That's it; the
next Monday run picks it up.

**Run it right now instead of waiting:** github.com > this repo > **Actions** tab >
"Weekly alt-data watch" on the left > **Run workflow** button > green **Run workflow**. Takes
a few minutes; refresh to see the green check (worked) or red X (click it to see the error).

**Secrets (your email and keys stay out of the code):** Settings > Secrets and variables >
Actions > **New repository secret**.
- `ALTDATA_CONTACT` = your name and email, e.g. `Jane Doe jane@example.com` (the SEC requires it)
- Optional: `DART_API_KEY` = free key from https://opendart.fss.or.kr, turns on quarterly
  financial line items for Korean companies (filings work without it)
- Optional: `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET` (only for live Reddit search; the watcher
  uses Arctic Shift, which needs no key)

**Expected hiccups:** Google Trends often blocks GitHub's computers, and Arctic Shift (Reddit)
is sometimes busy. Those checks show as FAILED in that week's report and the rest still run.
GitHub also pauses scheduled runs in a repo with no activity for 60 days; the weekly data
commits count as activity, so it keeps itself alive. If you ever get an email that the
workflow was disabled, go to the Actions tab and click **Enable workflow**.

**Cost:** free. Private repos get 2,000 free GitHub Actions minutes a month; a weekly run
uses roughly 5 to 15.

**For Claude, at the start of a pitch:** read `data/LATEST.md`, then `data/<TICKER>/` for the
pitch company and its peers. Each CSV has a `run_date` (append files) or
`first_seen`/`last_seen` (item files) column, so changes over time are visible. If the
company isn't in `watchlist.yaml` yet, add it so history starts building today.

**Mac backup (only if GitHub ever stops working for you):** see `mac/`. In Terminal, from
this folder (after the one-time setup below):
```
sed "s|REPLACE_ME_PATH|$PWD|g" mac/com.altdata.weekly.plist > ~/Library/LaunchAgents/com.altdata.weekly.plist
launchctl load ~/Library/LaunchAgents/com.altdata.weekly.plist
```
It then runs Mondays at 9 AM when the Mac is awake. To turn it off:
`launchctl unload ~/Library/LaunchAgents/com.altdata.weekly.plist`.

---

## 0m. The paper hedge fund (every tracker's signals, traded on paper)

Every Monday at 8:45 AM Michigan time, `fund.py` turns the trackers' findings (insider clusters,
activist 13Ds, distress signs, red flags, SEC letters, short interest, lock-ups, the idea screen,
distressed bonds) into a scored long/short stock portfolio plus a small corporate-bond sleeve. Every
trade comes with a plain-English reason, and a backtest since 2023 shows which signals actually beat
the S&P 500. Read **`data/fund/LATEST.md`** and the trade journal **`data/fund/TRADES.md`**; rules in
**`fund.yaml`**; full guide in **`FUND.md`**. Paper money only, free, no Claude credits.

## 0c. The weekly pitch idea screen

Every Monday at about 7 AM Michigan time, GitHub runs `screen.py`, which scans the whole
US market for classic pitch starting points and writes a ranked shortlist to
**`data/screener/LATEST.md`**. Like the watchers, it's free and uses no Claude credits.

| Screen | What it flags | Pitch angle |
|---|---|---|
| Insider buying | Executives/directors buying their own stock with their own money (OpenInsider) | What do they see that the market doesn't? |
| Earnings drop | Stocks that fell 10%+ more than the S&P 500 since their earnings 8-K | Over-reaction long, or first crack short? |
| Beaten-down grower | Near the 52-week low, 40%+ off the high, but revenue still growing 10%+ | Find what the market fears and test it |
| Spinoffs / activists | New Form 10 spinoff filings, spinoff 8-Ks, new activist 13D stakes | Forced selling and built-in catalysts |

Names that hit more than one screen rank first. "Flagged before" shows repeat appearances
(history in `data/screener/history.csv`). Change any threshold in **`screener.yaml`**.
To run it right now: Actions tab, "Weekly pitch idea screen", "Run workflow".

How to use it with Claude: open the shortlist, pick 2-3 names that interest you, then ask
Claude to run the forensic-lead-hunter or pitch-coach skill on one. The screen finds the
lead; the skills do the digging.
## 0d. The earnings season tracker

Every weekday at 8 AM Michigan time, GitHub runs `earnings.py` for every company in
`watchlist.yaml` (plus any `extra_tickers` in **`earnings.yaml`**, handy for peers) and writes
**`data/earnings/LATEST.md`**. Monday's version goes into the digest email. Free, no Claude
credits, no API keys.

For each company's latest earnings report it shows:

| Column | What it means | Where it comes from |
|---|---|---|
| EPS / Revenue (actual vs est) | Beat or miss vs the Wall Street consensus going into the print | Yahoo Finance |
| Guidance | Management's new forecast vs last quarter's (raised / lowered / maintained) and vs the Street | The press release on SEC EDGAR, read automatically |
| Stock, 1 day | First full trading day after the news, and vs the market (S&P 500, or KOSPI for Korea) | Yahoo prices |
| Usual move | Average size of its last 8 earnings-day moves. **big** = this one was 1.5x that | Yahoo prices |

Plus a **Coming up** table for the next 3 weeks: report date, consensus EPS and revenue,
whether analysts raised or cut EPS in the last 30 days, and the move the options market is
pricing (at-the-money straddle) next to the stock's usual move.

**Why it runs every weekday:** Yahoo only shows today's consensus. Each run saves it in
`data/earnings/consensus_snapshots.csv`, and after a report the tracker uses the last copy
saved *before* the report. So revenue beat/miss and guidance-vs-Street become exact from the
first report after a company is added (EPS works from day one because Yahoo keeps EPS history).

**Check the guidance rows against the quote** printed under each table: it's pattern matching,
not a human. It handles most styles ("$810 million to $820 million", "$61.5 billion ± $1.5
billion", tables), but a stray number can slip in. A Street comparison more than 40% off is
dropped as a likely misread. Companies that only guide on the call show no guidance.

Files: `results.csv` (one row per company per report, open in Excel), `reports/<date>.md`
(every run), `run_log.csv`. Run it now: Actions tab > "Earnings season tracker" > Run workflow.

## 0b. The distressed-company watcher (restructuring practice cases)

**What happens every Monday at 6:30 AM (Michigan time):** GitHub runs `distress.py`, which
searches the full text of every SEC filing from the past week for warning signs (bankruptcy
filings, skipped bond coupons, forbearance agreements, covenant waivers, debt exchange offers,
restructuring/transaction support agreements, going-concern warnings, late filings, delisting
notices). It ranks listed companies by how many different signs they show and writes a
digest. No Claude credits, no API keys.

| Path | What it is |
|---|---|
| `data/distress/LATEST.md` | This week's ranked shortlist with links to each filing. Read this first. |
| `data/distress/reports/` | Every past weekly digest. |
| `data/distress/signals.csv` | Every hit ever found, with `first_seen` (open in Excel). |
| `data/distress/ranking_latest.csv` | This week's ranking as a spreadsheet. |
| `distress_signals.yaml` | The phrases it searches for, their weights and plain-English meanings. Edit to add or tune signs. |

**Run it now:** Actions tab > "Weekly distressed company watch" > **Run workflow**. You can
type a number of days (e.g. `30`) to look further back on the first run.

**What it can't see:** private companies (no SEC filings), and bond prices (no free source).
Loan agreements and indentures are skipped on purpose because their boilerplate ("grace
period", "event of default") would flag healthy companies.

## 0e. The deal tracker (restructuring + M&A, for interviews)

**What happens every Monday at 7:45 AM (Michigan time):** GitHub runs `deals.py`, which finds
the past week's deals in SEC filings (Chapter 11 filings, plan confirmations, DIP loans,
restructuring/transaction support agreements, debt exchanges and other liability management,
merger agreements, tender offers, take-privates), opens each deal's press release, and pulls
out the one-line story, the deal size, the court and case website for bankruptcies, and the
**advisors** (banks, law firms, restructuring firms, claims agents, and who they worked for).
It also keeps a running "busiest advisors" league table. No Claude credits, no API keys.

How it differs from the distress watcher (0b): that one finds companies *starting* to get into
trouble (practice cases). This one reports deals that *happened* and who worked on them
(live-deal talking points for RX and M&A interviews).

| Path | What it is |
|---|---|
| `data/deals/LATEST.md` | This week's RX deals, big M&A ($1B+), deal notes, smaller M&A, busiest advisors. |
| `data/deals/deals.csv` | Every deal ever found (open in Excel). |
| `data/deals/advisors.csv` | Every advisor credit ever found: firm, role, client, deal, the sentence it came from. |
| `data/deals/reports/` | Every past weekly report. |
| `deals.yaml` | The deal types it searches for and the list of advisor firms it recognizes. |

**Run it now:** Actions tab > "Weekly deal tracker (RX + M&A)" > **Run workflow** (type `30`
to look back a month).

**What it can't see:** private companies with no SEC-registered stock or bonds (many
sponsor-backed bankruptcies), and deals between two foreign or private companies. Advisors
appear only when the press release names them; deal values are read by a program from the
press release, so check one before quoting it.

## 0d. The short-idea red-flag scanner

Every Monday at 8 AM Michigan time, GitHub runs `redflags.py`, which looks across every listed
US company (public float over $200M) for the warning signs that start most good short pitches,
and writes a ranked shortlist to **`data/redflags/LATEST.md`**. Free, no Claude credits.

It checks three groups of signs:

| Group | Signs | Source |
|---|---|---|
| Events (this week) | restatement (8-K 4.02), auditor quit or changed (4.01), CFO/chief accountant left (5.02), late 10-K/10-Q, exchange late-filing warning, internal investigation, SEC Wells notice or subpoena, company answering a short seller, material weakness | SEC full-text search |
| Accounting (latest quarter) | receivables or inventory growing 25+ points faster than revenue, profit not turning into operating cash | SEC XBRL data for every company |
| Insiders (last 2 weeks) | 3+ insiders selling, or a CEO/CFO selling 20%+ of their stake | OpenInsider (SEC Form 4s) |

Companies with signs in two or more groups rank first. **NEW** marks a sign seen for the first
time (history in `data/redflags/history.csv`). Change any phrase, weight or threshold in
**`redflags.yaml`**. To run it now: Actions tab, "Weekly short red flags", "Run workflow"
(type 30 in the box for a bigger first run).

A flag is a lead, not a thesis: open the filing, then ask Claude to run the
forensic-lead-hunter skill on the ticker.

## 0n. The exit-sign tracker (who is leaving, and what's late)

Every Monday at 8:10 AM Michigan time, `exits_watch.py` finds the moments when the people who sign
the numbers leave, or the numbers can't be delivered: CFO / chief accounting officer / controller /
general counsel exits, directors quitting over a disagreement, auditor changes, restatements (4.02),
late 10-K / 10-Q filings, fiscal year changes and segment recasts. Unlike the red-flag scanner (which
counts these), it **reads each filing and grades it**: "effective immediately", interim successor,
missing "no disagreement" line, left after the quarter ended but before its 10-Q was filed, Big 4
auditor swapped for a small firm, the reason a late filer gave. It then links each company's signs
over ~6 months into **exit chains** (CFO leaves -> late 10-Q -> auditor quits). Report:
**`data/exits/LATEST.md`**. Each sign is also a shadow signal in the paper fund, so the backtest
shows which ones actually predicted returns. Guide: **`EXITS.md`**. Settings: **`exits.yaml`**.

## 0d2. The line-item mismatch scanner (your Samsung Biologics check, market-wide)

Every Monday at 8:25 AM Michigan time, GitHub runs `mismatch.py`. It takes pairs of numbers
that should move together and flags every listed US company (public float over $200M) where
they came apart versus a year earlier. Report: **`data/mismatch/LATEST.md`**; guide:
[MISMATCH.md](MISMATCH.md). Free, no Claude credits, SEC XBRL data for every company.

Pairs: PP&E vs contract assets (the Samsung pattern), PP&E vs revenue, contract assets vs
revenue, deferred revenue vs revenue (both ways: shrinking = short, accelerating = long),
payables vs cost of sales, bad-debt reserve vs receivables, warranty reserve vs sales, interest
expense vs debt, debt vs operating income, capex vs depreciation (both ways), R&D vs revenue,
SG&A vs revenue. Companies with two or more gaps rank first and are marked if they are also on
the red-flag list. Your watchlist names get a table of every pair, flagged or not. A new gap on
one of your names sends a big-event email. Change pairs and thresholds in **`mismatch.yaml`**.

## 0l. The earnings call lie detector (evasive executives)

Every Monday and Thursday, GitHub reads every US earnings call transcript from the last 8 days
(free open dataset, ~240,000 calls back to 2005) plus the latest call of every watchlist and
idea-screen name, and flags executives who sounded unlike their usual selves: more hedging,
more dodged questions ("we don't break that out", "too early to say"), analysts having to
re-ask, and talking points or numeric targets that quietly disappeared. Each call is compared
with the same company's previous 8 calls and ranked 0-100 (90 = a bigger shift toward evasive than
90% of calls).

Start with **`data/calls/LATEST.md`** (also in the Monday digest), then
`data/calls/companies/<TICKER>.md` for the quoted answers. Knobs: `calls.yaml`. Full guide,
research basis and caveats: **`CALLS.md`**. Does it predict returns? Run the backtest
(Actions > "Earnings call lie detector backtest") and read `data/calls/BACKTEST.md`.

## 0l2. Conference vs earnings call tone (mid-quarter tells)

Every Monday and Thursday, GitHub searches SEC EDGAR for 8-Ks filed under Reg FD (Item 7.01)
around investor conferences, fireside chats and investor days: mid-quarter update press
releases, conference slide decks and the occasional full transcript. Each is compared with the
same company's last earnings call (free transcript dataset) or last earnings release: guidance
"high end / low end / reaffirmed", quarter-to-date comments, guidance numbers, tone gap, and
talking points dropped on stage. Start with **`data/conferences/LATEST.md`**, then
`data/conferences/companies/<TICKER>.md`. The call lie detector's company reports also show
"At investor conferences since". Guide: **`CONFERENCES.md`**. Knobs: `conferences.yaml`.

## 0g. Smart money trackers (insiders, activists + top funds, short interest)

Every Monday at 8:15 AM Michigan time, GitHub runs three small trackers
(`.github/workflows/smart_money.yml`). Free, no Claude credits, all knobs in **`smartmoney.yaml`**.
Each writes a `LATEST.md` that goes into the Monday email automatically.

| Tracker | Report | What it tells you |
|---|---|---|
| `insider_clusters.py` | `data/insiders/LATEST.md` | 3+ insiders (or 2 incl. the CEO/CFO) buying the same stock within ~10 days, with how far the stock had already fallen and how much each insider grew their stake. Also any insider trade at your watchlist names, and a **scoreboard** of how past clusters did vs the S&P 500. |
| `activists_13f.py` | `data/activists/LATEST.md` | New 13D stakes (5%+ owners who want change), known activists first, plus their 13D/A escalations. Then 20 famous funds' 13Fs compared quarter over quarter: new buys, big adds, exits, and **consensus buys/sells** (2+ funds doing the same thing). |
| `short_interest.py` | `data/short_interest/LATEST.md` | FINRA short interest (twice a month) as % of shares and days to cover, for your watchlist + this week's idea-screen and red-flag names, with a trend; daily short volume; and market-wide lists: shorts piling in, most crowded, shorts covering. |

To add a fund, a known activist or an extra short-interest ticker, edit `smartmoney.yaml`.
To run now: Actions tab, "Smart money (insiders, activists, short interest)", "Run workflow".

## 0j. SEC comment letters + market-wide event calendar

Two more free Monday trackers (8:30 and 8:35 AM Michigan time). Both go into the Monday email automatically.

**SEC comment letters** (`comment_letters.py`, settings `comment_letters.yaml`, report `data/comment_letters/LATEST.md`).
When the SEC's staff reviews a 10-K and doesn't like something, it writes a letter ("Please tell us why you record this
revenue gross instead of net..."). The company replies. Both are published 20+ business days after the review ends, and
almost nobody reads them: the SEC is doing free forensic accounting for you. The tracker reads every new letter (PDFs
included), tags what was asked (revenue recognition, non-GAAP, segments, impairment, restatements, controls, going
concern, KPIs...) and ranks companies: accounting topics in a 10-K/10-Q review score most, and **several rounds** (the SEC
wasn't satisfied with the answer) score extra. Company replies that "respectfully" push back, or that agree to "revise in
future filings", are flagged: both point at the soft spot. Your watchlist companies' letters from the last 3 years are listed too.
Every letter read is kept in `data/comment_letters/letters.csv`.

**Market event calendar** (`events_calendar.py`, settings `events_calendar.yaml`, report `data/events/LATEST.md`,
calendar file `data/events/events.ics`). The catalyst calendar (`CATALYSTS.md`) covers *your* companies; this one scans
*the whole market* for dated events that make good pitch ideas:
- **IPOs** this week and next, recent pricings (with the move since), and new IPO filings (Nasdaq's free IPO calendar; SPACs left out).
- **Lock-up expiries** in the next ~2.5 months, with the stock vs its IPO price. For the biggest deals it reads the prospectus
  for the real lock-up length; otherwise it assumes 180 days and says so. Below-IPO-price lock-ups are the classic short setup.
- **Spinoffs**: every company that filed a Form 10 in the last ~10 months, whether it's still pending or already trading, plus
  dated record / when-issued / distribution dates from 8-Ks.
- **FDA decision (PDUFA) dates** from companies' own 8-Ks and 10-Qs, and **FDA advisory committee meetings** (Federal Register).
- **Investor days** announced in 8-Ks.
Each row has the quote or link it came from. Dates that moved since last week are listed at the top.

To run either now: Actions tab, "SEC comment letters" or "Market event calendar", "Run workflow".
## 0h. Credit trackers: bankruptcies, distressed bonds, rating changes

Three free trackers for restructuring cases, all in `.github/workflows/credit.yml`, settings in
**`credit.yaml`**. They show up in the Monday digest email. No Claude credits, no keys.

| Tracker | When | What it shows | Where it gets it |
|---|---|---|---|
| `bankruptcy_watch.py` -> `data/bankruptcy/` | Every day | New Chapter 11 / 15 cases (affiliates grouped, so a big company shows once with its debtor count), first-day motions, DIP loan motions and approvals, RSAs, 363 sales, plans | Free public docket feeds (RSS) of the 10 courts where big companies file, Google News headlines, and public companies' bankruptcy 8-Ks from the deal tracker |
| `bond_watch.py` -> `data/bonds/` | Mondays | Every US corporate bond trading at or below 80 cents, grouped by company. **Live restructuring candidates** (junk-rated, median price 20-80) with a **bond ladder** (all their bonds, shortest maturity first) to see where the fulcrum sits; week-over-week moves; your watchlist + distressed-list names always shown. Banks' structured notes are left out | FINRA's free TRACE bond data, asked the way finra.org's own bond pages ask (browser-style headers, OK'd Dec 15) |
| `ratings_watch.py` -> `data/ratings/` | Every day | Downgrades (fallen angels first), CreditWatch / review / negative outlook, upgrades; your names flagged | Google News rating headlines (Fitch posts every action publicly); structured finance and government ratings are counted but left out |

**Why the bankruptcy one runs daily:** court feeds only show roughly the last day of docket
entries, so the watcher saves them every day into `data/bankruptcy/docket.csv` and the report
covers the past 7 days. Houston (Texas Southern) has no public feed, so its cases come from
news and 8-Ks.

**Fulcrum rule of thumb (bond ladder):** 90+ = expected to be paid in full; 20-70 = the usual
fulcrum zone (likely to get the equity); under 20 = little or nothing. FINRA doesn't say which
bonds are secured, so confirm with the 10-K debt note.

**Tune it:** in `credit.yaml` add courts, news searches, the distressed price cutoff, issuers whose bonds to always show (`bonds: issuers:`),
or extra names to flag (`ratings: extra_names:`). Run now: Actions tab >
"Credit trackers (bankruptcies, bonds, ratings)" > Run workflow. Tests: `python examples/test_credit.py`.

## 0k. Restructuring war room (live cases you can talk about cold)

`warroom.py` -> `data/warroom/` (weekdays 13:40 UTC, in the Monday digest). For every big live
restructuring (Chapter 11, RSA, LME, or a big junk bond complex in distress) it builds a **case
file**: cap table from the latest 10-Q/10-K with leverage through each tranche, bond prices and the
market-implied fulcrum, ratings, a two-year "road to here" timeline (going concern, late filings,
executive/auditor changes, defaults, petition, DIP, docket milestones), advisors on each side,
every newsletter piece that covers it, and a one-page **interview brief** with blanks for your own
view. It features the top 2-3 live cases. Settings in `warroom.yaml` (pin / hide / watch / aliases).
Full guide: [WARROOM.md](WARROOM.md). Tests: `python examples/test_warroom.py`.

**Docket reader** (`docket.py`, runs right after the war room): for each live case it reads the free
court records (CourtListener's copy of PACER), the 8-Ks, your newsletters and headlines, and writes
"who is fighting whom": parties and sides, every objection, DIP terms, plan votes, quotes and
interview questions. It goes into each case file, Pitch HQ and `data/docket/LATEST.md` (Monday
email). Guide: [DOCKET.md](DOCKET.md). Tests: `python examples/test_docket.py`.

**Claims trading watch** (`claims_watch.py`, runs right after the docket reader): reads the court
notices filed whenever someone buys a bankruptcy claim (Rule 3001(e)) and shows who is buying which
claims (trade-claim shops vs distressed funds vs bank desks), flags a fund buying or one buyer piling
into a case (possible blocking stake), and explains why and what it means. Goes into each case file,
Pitch HQ and `data/claims/LATEST.md` (Monday email). Guide: [CLAIMS.md](CLAIMS.md). Tests:
`python examples/test_claims.py`.

## 0f. The macro + market dashboard

Every Monday at about 8:15 AM Michigan time, GitHub runs `macro.py` and writes
**`data/macro/LATEST.md`** (it also goes into the Monday digest email). Free, no keys, no Claude credits.

What's in it:
- **What moved this week**: every number that moved more than its "notable" size, with one plain-English line on why it matters.
- **Cross-checks**: where two markets disagree (stocks vs junk spreads, the S&P vs the equal-weight S&P, copper vs gold vs the
  10-year, gold vs real yields, tight spreads vs rising bankruptcies), plus the yield-curve and Sahm-rule recession signals and a rough equity risk premium.
- **30-second market rundown**: the facts to say when an interviewer asks "what's going on in the markets?".
- **Coming up**: the next Fed meeting and the big BLS/BEA releases (CPI, jobs, PPI, GDP, PCE) in the next 14 days.
- Tables for **rates, credit, stocks, commodities & FX, the economy** (level, weekly change, 1-month change, 5-year percentile),
  **fed funds futures** (how many hikes/cuts the market expects), a **sector ETF scoreboard**, and **weekly public-company bankruptcy 8-Ks**.

Sources: FRED's free CSV links (no key needed; if FRED refuses, the Treasury, NY Fed, BLS, Cboe and Freddie Mac directly, and two later retries that day), Yahoo Finance (yfinance), SEC full-text search, federalreserve.gov, BLS and BEA calendars.
To add or remove a number, edit `macro.yaml` (instructions inside). Every number on every run is kept in `data/macro/history.csv`.

---

## 0g. Freight and trucking cycle (FMCSA carriers, inspections, freight indexes)

Every Monday at 7:50 AM Michigan time, free, no keys. Guide: [FREIGHT.md](FREIGHT.md). Report:
`data/freight/LATEST.md` (also on Pitch HQ and in the Monday email).
- **Cycle read**: how many of 7 signals say trucking capacity is tightening (carrier exits, new
  entrants, net fleet change, English-proficiency enforcement, truckload prices, Cass rates and
  volumes), plus a flag when the trucking stocks disagree with the data.
- **Carrier capacity** from the federal trucking regulator's daily files: new authorities, exit
  notices, authorities that actually ended, liability insurance cancelled, broker entries/exits,
  shut-down orders, new DOT numbers, English-proficiency out-of-service violations.
- **Public carriers**: roadside inspections of each carrier's trucks (activity and market-share
  read), out-of-service rate (maintenance), registered trucks and drivers.
- **Freight indexes** (Cass, ATA, truckload PPI, diesel, jobs, truck sales, rail) and **trucking stocks** vs the S&P.

## 0h. Three more trackers: device complaints, Korea exports, hiring + pricing

All free, every Monday morning, all in the Monday email. Each has its own plain-English guide:
- **FDA device clearances** ([DEVICE_CLEARANCES.md](DEVICE_CLEARANCES.md)): who just got FDA
  permission (510(k)) to sell a new insulin pump or algorithm, plus a waiting-for list. Mondays and Thursdays.
- **FDA device complaints** ([DEVICE_COMPLAINTS.md](DEVICE_COMPLAINTS.md)): MAUDE adverse-event
  reports for Insulet vs a year ago, vs sales and vs rivals, with the fastest-rising problem types.
- **Korea biologic exports** ([KOREA_EXPORTS.md](KOREA_EXPORTS.md)): Korean customs exports of
  biologic drugs split into bulk (Samsung Biologics-type) vs finished doses, by destination country,
  plus fresher US-import data.
- **Hiring + pricing** ([HIRING_PRICING.md](HIRING_PRICING.md)): open jobs and freezes, Vita Coco's
  online-store prices/discounts/sold-outs, and changes on Omnipod pricing pages.
- **US customs imports** ([CUSTOMS.md](CUSTOMS.md)): official monthly US Census import data for
  coconut water: liters, price paid per liter, ocean freight per liter, and tariff per liter, by
  country. Plus a folder for ImportYeti exports you download by hand (no bots, per their rules).
- **FDA import shipments** ([IMPORT_LINES.md](IMPORT_LINES.md)): free bill-of-lading-style data. Every US import
  line of food, drugs, devices and cosmetics with the foreign maker's name: Samsung Biologics' US-bound
  shipments and the client molecules they name, Insulet Malaysia's Omnipod shipments, every coconut
  water packer's share, a market-wide movers screen, and fresher EU customs data (Eurostat).
- **Government healthcare spending** ([GOV_HEALTH.md](GOV_HEALTH.md)): what Medicare (Part B and D)
  and Medicaid paid for each healthcare company's drugs and devices (claims, spend per claim, fastest
  risers and fallers), how exposed each company is to Medicare price negotiation, and what each
  company paid doctors (Open Payments). Covers your PODD and Samsung Bioepis plus big pharma.
- **Permit and construction radar** ([PERMITS.md](PERMITS.md)): the Texas statewide registry of
  every commercial project over $50K, building permits in 10 cities and counties, and the EPA
  facility registry, searched for store chains, your watchlist and capex themes (data centers,
  warehouses, battery storage). Opening pipeline vs a year ago, big new projects, closure permits.
- **Web traffic + app ranks** ([TRAFFIC.md](TRAFFIC.md)), daily: new App Store ratings per week
  (a download proxy), exact Google Play installs, Apple top-chart ranks, a market screen of
  public-company apps moving fast, Tranco website rank, and a Wayback Machine rebuild of years of
  rating counts lined up against revenue. Companies and peers are in `traffic.yaml`.
- **Social product buzz** ([BUZZ.md](BUZZ.md)), Mondays: how often each consumer brand is
  talked about on Reddit vs its rivals in the same subreddits (share of voice), the tone of those
  mentions (bought / love / switched to vs cancel / returned / switched from), and the posts to read.
  Groups and brands are in `buzz.yaml`.
- **Clinical trial registry changes** ([TRIALS.md](TRIALS.md)): compares every changed
  ClinicalTrials.gov record of a listed company with its previous version. Flags swapped primary
  endpoints, delayed readouts, raised/cut enrollment targets, dropped dose arms and stopped trials
  (reason sorted into safety, futility, funding, enrollment, business), small-pipeline and 'quiet' changes.
- **WARN layoff notices** ([WARN.md](WARN.md)): every state's WARN Act layoff and plant-closing
  notices (~40 states), matched to listed tickers. Flags big layoffs the company hasn't put in an
  SEC filing yet, site closures, first notices in a year, your names and peers, and a labor-market read.
- **Product recalls and safety** ([RECALLS.md](RECALLS.md)): every US recall from CPSC, NHTSA, USDA and
  FDA (plus company announcements and NHTSA's defect probes, which come before recalls), matched to listed
  tickers. Flags serious, repeat and "no fix yet" recalls, a rough cost as % of EBITDA, whether the stock has
  reacted, retailers selling recalled goods, and keyword hits for your names (Omnipod, coconut water).
- **Government contract awards** ([GOV_AWARDS.md](GOV_AWARDS.md)): every Pentagon contract of
  $7.5M+ from the daily 5 PM list (war.gov), big new civilian contracts and each listed contractor's
  12-month federal money trend (USAspending), matched to tickers. Flags wins that are big versus the
  winner's revenue, headline ceilings with little money obligated, sole-source and single-bidder awards,
  foreign buyers, and material wins with no 8-K and no stock move. Mondays, free, no keys.
- **Satellite + shipping** ([SATSHIP.md](SATSHIP.md)): ships through Suez, Panama, Hormuz, Bab
  el-Mandeb and other chokepoints, and at coconut-origin and US ports (IMF PortWatch, from AIS ship
  beacons), plus Sentinel-2 satellite pictures of Samsung Biologics' Songdo campus, Insulet's Acton
  site and three coconut farm areas, a year ago vs now. Free, no keys.
- **Weather + crop exposure** ([WEATHER.md](WEATHER.md)): drought, heat, frost and storms in 30
  growing regions for 11 crops that public companies buy (coconuts for COCO, coffee for SBUX/BROS,
  cocoa for HSY/MDLZ, sugar, feed grain for TSN/PPC/CALM, wheat, cattle pasture, potatoes for LW,
  avocados, cotton). Soil moisture and rain ranked against every year since 1991 (NASA POWER), a
  16-day frost/rain forecast, the El Nino state, GDACS storm alerts, US Drought Monitor, and a
  "priced in?" check against futures and the exposed stocks. Mondays, free, no keys.
- **Trademark + domain filings** ([TRADEMARKS_DOMAINS.md](TRADEMARKS_DOMAINS.md)): the paper trail
  before a launch. New US trademark filings by your companies and their rivals (intent-to-use = not
  on sale yet), new HTTPS subdomains from the public certificate logs, and newly registered domains
  with your brand words (with a guess at whether the company or a squatter registered them).
  Trademarks need the free `USPTO_API_KEY` secret (the same one patents use).
- **Lawsuit radar** ([LAWSUITS.md](LAWSUITS.md)): new securities class actions (from law firm press
  releases, CourtListener court dockets and SEC 8-Ks) and big commercial suits (antitrust, patent,
  fraud, trade secrets) against listed companies that are not in bankruptcy. Each case shows the
  class period, the stock drop it is about, how many law firms piled on, what is alleged, and a
  why-it-matters note. Weekdays, uses the `COURTLISTENER_TOKEN` secret you already added.
- **Power queues and data centers** ([POWER.md](POWER.md)): every US grid operator's
  interconnection queue (what gas, battery, solar and data center projects joined, quit, finished
  or slipped), the EIA's monthly list of plants being built and old plants kept open, 8-Ks naming
  data center power deals, and FERC filings about data centers. No keys.

## 0h2. Retail prices and stock-outs (DAILY)

**[RETAIL_PRICES.md](RETAIL_PRICES.md)**. Every morning, prices, "was $X" markdowns and sold-out
flags on 22 brand online stores (Vita Coco, Alani Nu (Celsius), Zevia, Liquid I.V., Ghost, Black Rifle,
Laird, Allbirds, Olaplex, e.l.f.'s Rhode and Naturium, Kylie (Coty), Lovesac) next to private peers as
a control group (Harmless Harvest, Olipop, Liquid Death, Hint, Vuori, Skims, Rare Beauty, Glossier,
Stanley). Flags list price increases (pricing power), markdowns jumping or running above peers,
cosmetic "was" prices, long stock-outs and range cuts, each with a "Why it matters" note.
Kroger and Best Buy are off on purpose: their API rules ban saving a price history.
Output `data/retail_prices/`. Follows each site's robots.txt; never scrapes Amazon/Walmart/Target.

## 0h2b. Job posting teardown (what companies hire people to DO)

**[JOBS_TEARDOWN.md](JOBS_TEARDOWN.md)**. Every Monday, the full text of every open job posting at ~120
listed companies (your names, rivals, lenders/fintechs, consumer, software, medtech) from the public
Greenhouse, Lever, Ashby and Workday feeds. Tags each posting by theme (restructuring, collections and
credit losses, FDA remediation, accounting-control fixes, ERP cutovers, M&A integration, spin-off prep,
launches, new plants, new countries, pricing, investigations, wind-downs, AI), flags theme spikes vs
normal, product names in job ads that the 10-K/10-Q don't mention, open CFO/controller/GC seats, and
pulled postings by theme. Your names get every theme and watch word with an example sentence.
Output `data/jobs_teardown/`. Settings `jobs_teardown.yaml`. Keyless.

## 0h3. Corporate jet tracker (M&A tell)

Every day, free: where S&P 500 companies' own jets (plus your watchlist names) flew, from the open
adsb.lol flight archive and FAA owner names. Flags a company's jet landing again and again near
ANOTHER company's HQ (repeat visits, first-ever visits), trips abroad and roadshow-like bursts.
Only company-registered planes; FAA privacy-list planes are skipped. Guide: [JETS.md](JETS.md).
Report: `data/jets/LATEST.md`.

## 0i. Newsletter learning library (Pari Passu, PETITION, Unhedged...)

Every newsletter you get is saved here (privately) and turned into a study library: clean pages
with terms defined, a restructuring case table, a glossary, flashcards, and a Monday quiz in the
digest. Collecting runs in your Google account (Apps Script), building runs on GitHub: free.
**Setup (5 minutes) and everyday use: [NEWSLETTERS.md](NEWSLETTERS.md).** Start reading at
[newsletters/README.md](newsletters/README.md).

## The scraper library

Free alternative-data scrapers for stock pitches, written for someone who is new to code.
Every scraper is one Python file with plain-English comments at the top explaining **why the
data matters for a pitch**, **where it comes from**, and **how to run it**.

| File | What it pulls | Pitch use |
|---|---|---|
| `altdata/jobs.py` | Open job postings (Greenhouse, Lever, Ashby) | Hiring freezes, new markets, mix shift (eng vs. sales) |
| `altdata/apps.py` | App Store / Google Play ratings, reviews, chart rank | Download momentum, complaint spikes, pricing backlash |
| `altdata/attention.py` | Google Trends, Wikipedia page views | Brand heat vs. competitors, problem searches |
| `altdata/reddit.py` | Reddit posts and mention trends (Arctic Shift full history, or live API) | Customer and employee chatter, quotes for slides |
| `altdata/edgar.py` | SEC full-text search, XBRL line items, recent filings | Supply-chain mentions, forensic ratio breaks, insider/8-K events |
| `altdata/gov.py` | openFDA, ClinicalTrials.gov, USAspending, city permits | Safety signals, trial delays, federal revenue, new sites |
| `altdata/dart.py` | Korean DART filings (translated), quarterly financials with a free key | Contract wins, new plants, PP&E vs contract assets |
| `altdata/wayback.py` | Internet Archive snapshots of any web page | Price history, product counts, wording changes |

---

## 1. One-time setup (about 5 minutes)

You'll type commands into **Terminal** (press Cmd+Space, type "Terminal", hit Enter).
A "command" is just a line you paste in and press Enter.

1. **Check Python is installed.** Paste:
   ```
   python3 --version
   ```
   If you see `Python 3.10` or higher, you're good. If not, install it from python.org/downloads.

2. **Go to this folder.** `cd` means "change directory" (move into a folder):
   ```
   cd ~/Documents/altdata-watchers
   ```

3. **Install the libraries the scrapers use** (requests = downloads web pages, pandas = tables,
   beautifulsoup = reads HTML, pytrends = Google Trends, google-play-scraper = Play Store):
   ```
   python3 -m venv .venv
   source .venv/bin/activate
   python -m pip install -r requirements.txt
   ```
   The first line makes a private "virtual environment" (a sandbox for this project's
   libraries). Already done on your Mac. Each new Terminal window, run
   `cd ~/Documents/altdata-watchers && source .venv/bin/activate` before using the toolkit;
   you'll see `(.venv)` at the start of the line when it's on.

4. **Add your email** so the SEC doesn't block you. In Terminal run
   `export ALTDATA_CONTACT="Your Name you@example.com"` (lasts until you close the window), or type it
   into `altdata/config.py` but then don't push that file to GitHub.

   *Optional*: for live Reddit search, also fill in `REDDIT_CLIENT_ID` and `REDDIT_CLIENT_SECRET` in the
   same file (steps are written right there). Reddit blocks scripts without them.

5. **Test everything:**
   ```
   python3 examples/test_all.py
   ```
   You'll get a PASS/FAIL line per data source. A FAIL usually means a website changed or is
   rate-limiting you (Google Trends and Reddit do this); wait a few minutes and retry.

## 2. Running a scraper

Each file runs on its own with a company as the input:

```
python3 -m altdata.jobs airbnb                 # Airbnb's open jobs by department and city
python3 -m altdata.apps "Airbnb"               # App Store rating, review trend, complaint words
python3 -m altdata.attention "Airbnb" "Vrbo"   # Wikipedia + Google Trends, side by side
python3 -m altdata.reddit "Airbnb cleaning fee"
python3 -m altdata.edgar ABNB                  # 8-Ks, revenue vs receivables, who mentions them
python3 -m altdata.gov                         # FDA / trials / federal contracts / permits demo
python3 -m altdata.wayback https://www.netflix.com/signup/planform
```

Results print on screen and are saved as CSVs in an `outputs/` folder (open them in Excel).
Every file name has today's date, so running the same thing weekly builds a history.

## 3. Using it from your own script (where it gets powerful)

Make a new file, e.g. `my_pitch.py`, in this folder:

```python
from altdata import edgar, jobs, apps, common

# Forensic check: does PP&E growth lead contract assets? (Samsung Biologics style)
print(edgar.list_items("ABNB", "Receivable"))          # find the exact line-item names
table = edgar.compare_growth("ABNB", ["Revenues", "AccountsReceivableNetCurrent"])
print(table.tail(8))
common.save(table, "abnb_rev_vs_ar")

# Who else names this company in their 10-K? (customers, suppliers, competitors)
hits = edgar.full_text_search('"Airbnb"', forms="10-K", start="2024-01-01")
print(hits["company"].value_counts().head(20))
```

Run it with `python3 my_pitch.py`.

Reddit history without any key (Arctic Shift archive):

```python
from altdata import reddit
posts = reddit.arctic_posts("starbucksbaristas", start="2023-01-01")
print(reddit.keyword_share(posts, ["understaffed", "hours cut", "slow", "mobile order"]).tail(12))
```

**Easiest way to work:** ask Claude to write the `my_pitch.py` for your company using these
functions. Paste the error back if it breaks. Reading what it wrote line by line is the fastest
way to learn.

## 4. Quick Python glossary

- **Function**: a named recipe, e.g. `jobs.greenhouse("airbnb")`. The thing in parentheses is the input.
- **DataFrame (`df`)**: a table, like an Excel sheet. `df.head()` shows the first 5 rows, `df.tail()` the last 5.
- **`import`**: loads another file's functions so you can use them.
- **API**: a web address that returns data (usually JSON) instead of a web page.
- **JSON**: data written as `{"name": "value"}` pairs; Python turns it into dictionaries and lists.
- **Rate limit / 429 error**: the website is saying "slow down". Wait and retry.
- **403 error**: "forbidden". For the SEC this almost always means CONTACT in config.py is empty.

## 5. Notes and limits

- Everything here uses free, public, no-login sources. Be polite: don't loop these thousands of times a minute.
- Google Trends (pytrends) is unofficial and sometimes returns error 429 ("too many requests"); wait a few minutes and retry. City permit sites occasionally time out; just rerun.
- Many big companies use Workday instead of Greenhouse/Lever/Ashby. For those, track their careers page with `wayback.track(...)` or use LinkedIn manually.
- `edgar.py` only covers SEC filers. Foreign companies (like Samsung Biologics) file elsewhere (Korea's DART, etc.).
