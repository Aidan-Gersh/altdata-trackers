# The paper hedge fund (`fund.py`)

A pretend $1M fund that trades **only** on what this repo's free trackers find, explains every
trade in plain English, and keeps an honest track record against the S&P 500. No real money,
no Claude credits: it runs on GitHub's free computers every Monday at 8:45 AM Michigan time,
right after the trackers and before the 9 AM digest email (which shows its scoreboard and trades).

**Read first:** `data/fund/LATEST.md` (this week) and `data/fund/TRADES.md` (every trade ever, with
its reason). Knobs: `fund.yaml`. Same report as a web page: `docs/index.html`.

## How it decides, in five steps

1. **Collect signals.** Every finding from the trackers becomes a "signal event" with a side
   (long or short) and a strength from 0 to 1, saved forever in `data/fund/signal_log.csv`.

   | Signal | Side | From | Why it should work |
   |---|---|---|---|
   | Insider buying cluster | long | `data/insiders` | Several insiders buying with their own money |
   | New activist stake (13D) | long | `data/activists` | Activists push for sales, buybacks, cost cuts |
   | New 5%+ stake (13D) | long | `data/activists` | Weaker version of the above |
   | Spinoff | long | `data/screener` | Forced selling by holders who didn't ask for it |
   | Beaten-down grower | long | `data/screener` | Priced for collapse, numbers still growing |
   | Big drop after earnings | shadow | `data/screener` | Tracked, not traded (could go either way) |
   | Distress warning signs | short | `data/distress` | Equity is last in line in a restructuring |
   | Accounting red flags | short | `data/redflags` | Restatements, auditor/CFO exits come before bad news |
   | SEC questioning the accounting | short | `data/comment_letters` | The SEC pushed and the company pushed back |
   | Heavily shorted and rising | short | `data/short_interest` | Short sellers are usually well informed |
   | IPO lock-up expiring | short | `data/events` | Insiders become free to sell |
   | Sour analysts on the earnings call | short | `data/calls` | Analysts' questions in the sourest 20% of all calls: estimate cuts and drift tend to follow |
   | Friendly analysts on the earnings call | shadow | `data/calls` | The mirror image; tracked, not traded (even these lagged the S&P) |
   | Bonds falling hard | short | `data/bonds` | Bond investors often react before stock investors |
   | Credit rating cut | short | `data/bonds` | Higher funding costs, forced selling |

2. **Score each stock.** Score = sum of (side × weight × strength × fade). Each signal fades in a
   straight line to zero over its `hold_weeks`. If a tracker flags the same thing every week, only
   the strongest copy counts. Long signals add, short signals subtract, so a stock with an insider
   cluster AND accounting red flags nets out (conflicting evidence = smaller or no position).

3. **Build the book.** The top 20 positive scores are longs (100% of the stock sleeve), the 15 most
   negative are shorts (50%), sized by score, capped at 8% per long and 5% per short. Rules a real
   fund would face: minimum price and daily dollar volume (shorts need more, because hard-to-borrow
   small caps can't really be shorted), no pending merger targets, no bankrupt companies, a
   stop-loss (-25% on a long, +30% against a short) and a 4-week cool-off after a stop.

4. **Trade at a price we could really get.** The decision is made Monday morning; trades happen at
   Monday's close. Costs: 0.10% per trade and 3% a year to borrow shares for shorts. Cash earns 0.

5. **Bond sleeve (20% of capital).** Corporate bonds priced weekly from FINRA TRACE (`fund/credit.py`):
   - **Fallen angels:** bonds just cut from investment grade to junk. Funds that may only own
     investment grade all sell at once, the price overshoots, and it tends to recover.
   - **Insider-backed credit:** insiders are buying the stock while the bonds trade below par.
     Equity ranks below bonds, so insiders buying equity is a strong vote the bonds get paid.
   - **Activist-backed credit:** activists push for asset sales or a sale of the company, which
     often takes out discounted bonds at 100-101.
   Bonds are sold after 26 weeks, at a 20% loss (coupons included), back near par, or if cut to CCC.
   Benchmark: HYG (the big high-yield bond ETF).

## Which signals work? (the backtest)

`fund/history.py` rebuilds the past (2023 onward) for the signals that free sources can rebuild
(insider clusters, 13Ds, distress, accounting red flags, SEC letters, lock-ups, and analyst mood on
earnings calls). Two tests:

- **Event study:** for every past event, did the stock beat the S&P 500 over the next week, month,
  3 months, 6 months? "Edge" is signed so + always means the signal was right. t-stat above 2 means
  the result is unlikely to be luck.
- **Simulated fund:** the exact live rules run week by week since 2023, with costs, with the fixed
  `fund.yaml` weights (no hindsight).

The live fund then **tilts its weights** toward signals that worked (up to 1.5x) and away from ones
that didn't (down to 0.25x). Turn that off with `tilt_live_weights: false` in `fund.yaml`.

The first history download is big; it's saved month by month in `data/fund/backtest/` and each run
spends at most ~60 minutes on it; after the first full download each run only fetches the newest month.

**Honest caveats (say these in an interview, judges love it):**
- Survivorship bias: Yahoo has no prices for most delisted companies, so bankrupt/acquired names
  drop out. This makes short signals look *worse* than they really were.
- Full-text search finds words, it doesn't read the filing, so some hits are boilerplate.
- Lock-ups are assumed to be 180 days in the backtest; the SEC-letter backtest uses a simpler rule
  (a 2nd letter within a year) than the live tracker's classifier.
- Bonds and short interest have no free history, so those parts only have a live record.
- Analyst mood history comes from the call scorer's backtest: 1,153 randomly picked US companies
  (not every company), plus every call the weekly scorer has read since. Each call is ranked only
  against calls held before it, so no hindsight; the first 1,000 calls (Jan-Feb 2023) are ranked
  against each other. Same survivorship caveat: only companies still in the transcript dataset today.

## Files

| Path | What it is |
|---|---|
| `fund.yaml` | All the rules. Change a number, commit, next Monday uses it |
| `fund.py` | The weekly runner |
| `fund/engine.py` | Scoring, sizing, NAV, attribution, event study (pure math, tested offline) |
| `fund/live.py` | Reads the trackers' outputs |
| `fund/history.py` | Rebuilds past signals for the backtest |
| `fund/credit.py` | The bond sleeve |
| `fund/report.py` | Writes the pages and charts |
| `data/fund/LATEST.md` | This week's report |
| `data/fund/TRADES.md`, `trades.csv` | The trade journal |
| `data/fund/nav.csv` | Live track record, one row per week |
| `data/fund/live_rebalances.csv` | Every weekly portfolio |
| `data/fund/credit/` | Bond holdings and bond sleeve value |
| `data/fund/backtest/` | Rebuilt history, event study, simulated fund |
| `examples/test_fund.py` | Offline test: `python examples/test_fund.py` |

**Run it now:** Actions tab > "Paper hedge fund" > Run workflow. Re-running in the same week replaces
that week's stock decision (it doesn't double-trade).

**Using it in a pitch or interview:** "I built a systematic paper fund on my own alt-data trackers;
insider clusters earned X% over the S&P over 3 months across N events, distress shorts did Y, and
here's the trade journal." Then open a trade from `TRADES.md` and walk through the evidence.
