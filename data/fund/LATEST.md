# Paper hedge fund: 2026-12-28

**Wolverine Signals Fund (paper)**: a pretend $1M fund that trades ONLY on what this repo's free trackers find. Stocks (80% of capital, long/short) and corporate bonds (20%). No real money. Every trade below says why. Guide: `FUND.md`.

## Scoreboard

Live since **2026-12-21** (1 weeks).

| | Fund | Stock sleeve | Bond sleeve | S&P 500 (SPY) | High-yield bonds (HYG) | 80/20 SPY/HYG |
|---|---|---|---|---|---|---|
| This week | +3.0% | +3.8% | -0.3% | +0.6% | +0.2% | +0.5% |
| Since inception | +1.3% | +3.8% | -8.4% | +0.6% | +0.2% | +0.5% |

Fund value: **$1,013,348** (started at $1,000,000). Stock sleeve exposure: 80% long, 50% short (net +30%). Bonds held: 12.

![Live performance](performance.png)

## This week's trades (23)

**SELL BKD** (long, was 8.0%), score +nan
- Why: score +0.33 is below the 0.35 bar.
- Result: stock +3.1% since we bought on 2026-12-21 vs the S&P 500 +0.6% over the same days, so this long made 3.1%.

**SELL DEI** (long, was 8.0%), score +nan
- Why: score +0.31 is below the 0.35 bar.
- Result: stock +1.8% since we bought on 2026-12-21 vs the S&P 500 +0.6% over the same days, so this long made 1.8%.

**SELL BFH** (long, was 8.0%), score +nan
- Why: score +0.30 is below the 0.35 bar.
- Result: stock +3.3% since we bought on 2026-12-21 vs the S&P 500 +0.6% over the same days, so this long made 3.3%.

**SELL RELY** (long, was 8.0%), score +nan
- Why: score +0.27 is below the 0.35 bar.
- Result: stock -0.3% since we bought on 2026-12-21 vs the S&P 500 +0.6% over the same days, so this long lost 0.3%.

**SELL FRME** (long, was 8.0%), score +nan
- Why: score +0.27 is below the 0.35 bar.
- Result: stock +1.7% since we bought on 2026-12-21 vs the S&P 500 +0.6% over the same days, so this long made 1.7%.

**COVER (buy back) VYLR** (short, was 3.2%), score +nan
- Why: no price data (Yahoo doesn't know this ticker).

**COVER (buy back) NKE** (short, was 2.7%), score +nan
- Why: ranked below the top 15 shorts this week.
- Result: stock +2.6% since we shorted on 2026-12-21 vs the S&P 500 +0.6% over the same days, so this short lost 2.6%.

**COVER (buy back) ASTS** (short, was 2.7%), score +nan
- Why: ranked below the top 15 shorts this week.
- Result: stock -18.1% since we shorted on 2026-12-21 vs the S&P 500 +0.6% over the same days, so this short made 18.1%.

**COVER (buy back) ADPT** (short, was 2.4%), score +nan
- Why: ranked below the top 15 shorts this week.
- Result: stock -3.9% since we shorted on 2026-12-21 vs the S&P 500 +0.6% over the same days, so this short made 3.9%.

**COVER (buy back) AGLT** (short, was 2.4%), score +nan
- Why: ranked below the top 15 shorts this week.
- Result: stock +4.8% since we shorted on 2026-12-21 vs the S&P 500 +0.6% over the same days, so this short lost 4.8%.

**COVER (buy back) S** (short, was 2.3%), score +nan
- Why: ranked below the top 15 shorts this week.
- Result: stock +0.0% since we shorted on 2026-12-21 vs the S&P 500 +0.6% over the same days, so this short lost 0.0%.

**BUY USA** (long, 8.0% of the stock sleeve), score +0.43
- **New activist stake (13D)** (pushes long +0.43, new this week): Saba Capital filed a 13D on LIBERTY ALL STAR EQUITY FUND. ([source](https://www.sec.gov/Archives/edgar/data/799195/000106299326006686/0001062993-26-006686-index.htm))
  - Why this signal matters: A known activist crossed 5% and filed a 13D, which means they plan to push for change (sale, buyback, board seats, cost cuts). Activist campaigns tend to unlock value over months.
  - Track record: Backfires. In the backtest the 74 past cases beat small caps by -3.0% on average over the next 3 months (median -0.5%, right 47% of the time, t-stat -2.1).
- Exit plan: the signal fades over about 26 weeks; exit earlier if a stronger name needs the room, or at the stop-loss (-25% from our entry price).
- What would make us wrong: the activist settles for little, or sells out; the stock already jumped on the 13D.

**BUY CSV** (long, 8.0% of the stock sleeve), score +0.42
- **New activist stake (13D)** (pushes long +0.42, new this week): Engine Capital filed a 13D on CARRIAGE SERVICES INC. ([source](https://www.sec.gov/Archives/edgar/data/1016281/000092189526003369/0000921895-26-003369-index.htm))
  - Why this signal matters: A known activist crossed 5% and filed a 13D, which means they plan to push for change (sale, buyback, board seats, cost cuts). Activist campaigns tend to unlock value over months.
  - Track record: Backfires. In the backtest the 74 past cases beat small caps by -3.0% on average over the next 3 months (median -0.5%, right 47% of the time, t-stat -2.1).
- Exit plan: the signal fades over about 26 weeks; exit earlier if a stronger name needs the room, or at the stop-loss (-25% from our entry price).
- What would make us wrong: the activist settles for little, or sells out; the stock already jumped on the 13D.

**BUY GLNG** (long, 8.0% of the stock sleeve), score +0.41
- **Insider buying cluster** (pushes long +0.37, new this week): 2 insiders (CEO, Dir) bought $5.2M of stock between 2026-12-22 and 2026-12-22 at about $45.19, with the stock 18% below its 52-week high. ([source](http://openinsider.com/GLNG))
  - Why this signal matters: Several executives bought their own stock with their own money within days of each other. Insiders sell for many reasons but buy for one: they think it's cheap.
  - Track record: Backfires. In the backtest the 1040 past cases beat small caps by -1.9% on average over the next 3 months (median -3.7%, right 42% of the time, t-stat -2.0).
- **New 5%+ stake (13D, not a known activist)** (pushes long +0.04, 2 weeks old): Rubric Capital Management LP filed a 13D on GOLAR LNG LTD. ([source](https://www.sec.gov/Archives/edgar/data/1207179/000110465926136489/0001104659-26-136489-index.htm))
  - Why this signal matters: An investor bought more than 5% with intent to influence the company. Weaker than a famous activist, but still someone putting serious money behind a view.
  - Track record: Backfires. In the backtest the 1409 past cases beat small caps by -7.7% on average over the next 3 months (median -11.0%, right 32% of the time, t-stat -5.8).
- Exit plan: the signal fades over about 13 weeks; exit earlier if a stronger name needs the room, or at the stop-loss (-25% from our entry price).
- What would make us wrong: insiders sometimes buy to send a signal before bad news, or buy small amounts relative to their wealth; check the 10-Q for what they might be reacting to.

**BUY OXLC** (long, 8.0% of the stock sleeve), score +0.37
- **New activist stake (13D)** (pushes long +0.37, 3 weeks old): Saba Capital filed a 13D on Oxford Lane Capital Corp. ([source](https://www.sec.gov/Archives/edgar/data/1495222/000106299326006364/0001062993-26-006364-index.htm))
  - Why this signal matters: A known activist crossed 5% and filed a 13D, which means they plan to push for change (sale, buyback, board seats, cost cuts). Activist campaigns tend to unlock value over months.
  - Track record: Backfires. In the backtest the 74 past cases beat small caps by -3.0% on average over the next 3 months (median -0.5%, right 47% of the time, t-stat -2.1).
- Exit plan: the signal fades over about 26 weeks; exit earlier if a stronger name needs the room, or at the stop-loss (-25% from our entry price).
- What would make us wrong: the activist settles for little, or sells out; the stock already jumped on the 13D.

**BUY IE** (long, 8.0% of the stock sleeve), score +0.37
- **Insider buying cluster** (pushes long +0.37, new this week): 2 insiders (CFO, Pres, CEO) bought $216k of stock between 2026-12-17 and 2026-12-18 at about $5.62, with the stock 71% below its 52-week high. ([source](http://openinsider.com/IE))
  - Why this signal matters: Several executives bought their own stock with their own money within days of each other. Insiders sell for many reasons but buy for one: they think it's cheap.
  - Track record: Backfires. In the backtest the 1040 past cases beat small caps by -1.9% on average over the next 3 months (median -3.7%, right 42% of the time, t-stat -2.0).
- Exit plan: the signal fades over about 13 weeks; exit earlier if a stronger name needs the room, or at the stop-loss (-25% from our entry price).
- What would make us wrong: insiders sometimes buy to send a signal before bad news, or buy small amounts relative to their wealth; check the 10-Q for what they might be reacting to.

**BUY EQBK** (long, 8.0% of the stock sleeve), score +0.36
- **Insider buying cluster** (pushes long +0.36, 1 weeks old): 3 insiders (CEO, Bank, Dir) bought $292k of stock between 2026-12-09 and 2026-12-16 at about $43.39, with the stock 19% below its 52-week high. ([source](http://openinsider.com/EQBK))
  - Why this signal matters: Several executives bought their own stock with their own money within days of each other. Insiders sell for many reasons but buy for one: they think it's cheap.
  - Track record: Backfires. In the backtest the 1040 past cases beat small caps by -1.9% on average over the next 3 months (median -3.7%, right 42% of the time, t-stat -2.0).
- Exit plan: the signal fades over about 13 weeks; exit earlier if a stronger name needs the room, or at the stop-loss (-25% from our entry price).
- What would make us wrong: insiders sometimes buy to send a signal before bad news, or buy small amounts relative to their wealth; check the 10-Q for what they might be reacting to.

**SHORT RACC** (short, 4.0% of the stock sleeve), score -1.42
- **Accounting red flags** (pushes short -0.99, new this week): Score 22: cfo departure, material weakness, auditor resigned, auditor change, auditor weakness. ([source](https://www.sec.gov/Archives/edgar/data/2118032/000119312526508575/0001193125-26-508575-index.htm))
  - Why this signal matters: Filings show accounting warning signs (restatement, auditor resigned, CFO left, late filing, internal investigation). These often come before bad news.
  - Track record: Works. In the backtest the 13760 past cases lagged small caps by +5.3% on average over the next 3 months (median +7.7%, right 64% of the time, t-stat 16.9).
- **Finance chief left "effective immediately"** (pushes short -0.43, new this week): exit_cfo_immediate ([source](https://www.sec.gov/Archives/edgar/data/2118032/000119312526508575/0001193125-26-508575-index.htm))
  - Why this signal matters: The CFO or chief accounting officer left with no notice. Planned exits come with a transition period; an immediate exit suggests a dispute, a firing or a problem nobody wants to sign.
  - Track record: Works. In the backtest the 1487 past cases lagged small caps by +5.8% on average over the next 3 months (median +6.7%, right 63% of the time, t-stat 6.4).
- Exit plan: the signal fades over about 13 weeks; exit earlier if a stronger name needs the room, or at the stop-loss (+30% from our entry price).
- What would make us wrong: the company fixes the problem (refinancing, clean audit, a buyer shows up); shorts lose fast on good news.

**SHORT GSHD** (short, 3.6% of the stock sleeve), score -1.27
- **Accounting red flags** (pushes short -0.67, 4 weeks old): Score 14: non reliance, exchange late notice. ([source](https://www.sec.gov/Archives/edgar/data/1726978/000172697826000079/0001726978-26-000079-index.htm))
  - Why this signal matters: Filings show accounting warning signs (restatement, auditor resigned, CFO left, late filing, internal investigation). These often come before bad news.
  - Track record: Works. In the backtest the 13760 past cases lagged small caps by +5.3% on average over the next 3 months (median +7.7%, right 64% of the time, t-stat 16.9).
- **Late quarterly report (NT 10-Q)** (pushes short -0.35, 7 weeks old): exit_late_10q ([source](https://www.sec.gov/Archives/edgar/data/1726978/000172697826000074/0001726978-26-000074-index.htm))
  - Why this signal matters: Couldn't file the 10-Q on time.
  - Track record: Works. In the backtest the 812 past cases lagged small caps by +11.9% on average over the next 3 months (median +15.8%, right 72% of the time, t-stat 6.5).
- **Distress warning signs** (pushes short -0.25, 4 weeks old): Score 5: late filing, delisting notice. ([source](https://www.sec.gov/Archives/edgar/data/1726978/000172697826000079/0001726978-26-000079-index.htm))
  - Why this signal matters: The company's SEC filings show restructuring warning signs (going-concern doubt, forbearance, skipped coupons, covenant waivers, delisting notices). Equity is last in line in a restructuring.
  - Track record: Works. In the backtest the 8785 past cases lagged small caps by +8.2% on average over the next 3 months (median +13.3%, right 69% of the time, t-stat 13.5).
- Exit plan: the signal fades over about 13 weeks; exit earlier if a stronger name needs the room, or at the stop-loss (+30% from our entry price).
- What would make us wrong: the company fixes the problem (refinancing, clean audit, a buyer shows up); shorts lose fast on good news.

**SHORT SUPN** (short, 3.3% of the stock sleeve), score -1.15
- **Accounting red flags** (pushes short -0.53, 4 weeks old): Score 8: cfo departure, auditor change. ([source](https://www.sec.gov/Archives/edgar/data/1625297/000162529726000036/0001625297-26-000036-index.htm))
  - Why this signal matters: Filings show accounting warning signs (restatement, auditor resigned, CFO left, late filing, internal investigation). These often come before bad news.
  - Track record: Works. In the backtest the 13760 past cases lagged small caps by +5.3% on average over the next 3 months (median +7.7%, right 64% of the time, t-stat 16.9).
- **Exit chain (finance exit, then late filing / restatement / auditor exit)** (pushes short -0.47, 4 weeks old): cfo departure on 2026-11-02, then exit auditor big4 out ([source](https://www.sec.gov/Archives/edgar/data/1625297/000162529726000036/0001625297-26-000036-index.htm))
  - Why this signal matters: The finance chief left and within six months the company filed late, restated or lost its auditor. The classic order in accounting blow-ups.
  - Track record: Works. In the backtest the 528 past cases lagged small caps by +8.6% on average over the next 3 months (median +13.9%, right 67% of the time, t-stat 3.9).
- **Heavily shorted and rising** (pushes short -0.16, 1 weeks old): 16% of shares sold short (up 2.4 pts in two weeks), 7 days to cover (FINRA, positions as of 2026-11-30). ([source](https://finance.yahoo.com/quote/SUPN))
  - Why this signal matters: A big and growing share of the stock is sold short. On average heavily shorted stocks lag, because short sellers are usually well-informed. (Squeezes are the risk: hence the stop-loss.)
  - Track record: not testable on past data yet; it builds a live record from now on.
- Exit plan: the signal fades over about 13 weeks; exit earlier if a stronger name needs the room, or at the stop-loss (+30% from our entry price).
- What would make us wrong: a short squeeze: good news forces short sellers to buy back all at once.

**SHORT ECPG** (short, 2.7% of the stock sleeve), score -0.96
- **Distress warning signs** (pushes short -0.96, new this week): Distress score 12 from SEC filings: grace period, covenant waiver. ([source](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=1084961))
  - Why this signal matters: The company's SEC filings show restructuring warning signs (going-concern doubt, forbearance, skipped coupons, covenant waivers, delisting notices). Equity is last in line in a restructuring.
  - Track record: Works. In the backtest the 8785 past cases lagged small caps by +8.2% on average over the next 3 months (median +13.3%, right 69% of the time, t-stat 13.5).
- Exit plan: the signal fades over about 13 weeks; exit earlier if a stronger name needs the room, or at the stop-loss (+30% from our entry price).
- What would make us wrong: the company fixes the problem (refinancing, clean audit, a buyer shows up); shorts lose fast on good news.

**SHORT WGS** (short, 2.7% of the stock sleeve), score -0.96
- **Accounting red flags** (pushes short -0.62, 2 weeks old): Red-flag score 7 (Accounting): Inventory growing faster than sales; Receivables growing faster than sales. ([source](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=WGS&type=8-K))
  - Why this signal matters: Filings show accounting warning signs (restatement, auditor resigned, CFO left, late filing, internal investigation). These often come before bad news.
  - Track record: Works. In the backtest the 13760 past cases lagged small caps by +5.3% on average over the next 3 months (median +7.7%, right 64% of the time, t-stat 16.9).
- **Heavily shorted and rising** (pushes short -0.34, new this week): 25% of shares sold short (up 2.2 pts in two weeks), 9 days to cover (FINRA, positions as of 2026-12-15). ([source](https://finance.yahoo.com/quote/WGS))
  - Why this signal matters: A big and growing share of the stock is sold short. On average heavily shorted stocks lag, because short sellers are usually well-informed. (Squeezes are the risk: hence the stop-loss.)
  - Track record: not testable on past data yet; it builds a live record from now on.
- Exit plan: the signal fades over about 13 weeks; exit earlier if a stronger name needs the room, or at the stop-loss (+30% from our entry price).
- What would make us wrong: a short squeeze: good news forces short sellers to buy back all at once.

**SHORT ETD** (short, 2.6% of the stock sleeve), score -0.92
- **Accounting red flags** (pushes short -0.50, new this week): Score 5: cfo departure. ([source](https://www.sec.gov/Archives/edgar/data/896156/000143774926040677/0001437749-26-040677-index.htm))
  - Why this signal matters: Filings show accounting warning signs (restatement, auditor resigned, CFO left, late filing, internal investigation). These often come before bad news.
  - Track record: Works. In the backtest the 13760 past cases lagged small caps by +5.3% on average over the next 3 months (median +7.7%, right 64% of the time, t-stat 16.9).
- **Finance chief left "effective immediately"** (pushes short -0.43, new this week): exit_cfo_immediate ([source](https://www.sec.gov/Archives/edgar/data/896156/000143774926040677/0001437749-26-040677-index.htm))
  - Why this signal matters: The CFO or chief accounting officer left with no notice. Planned exits come with a transition period; an immediate exit suggests a dispute, a firing or a problem nobody wants to sign.
  - Track record: Works. In the backtest the 1487 past cases lagged small caps by +5.8% on average over the next 3 months (median +6.7%, right 63% of the time, t-stat 6.4).
- Exit plan: the signal fades over about 13 weeks; exit earlier if a stronger name needs the room, or at the stop-loss (+30% from our entry price).
- What would make us wrong: the company fixes the problem (refinancing, clean audit, a buyer shows up); shorts lose fast on good news.

## What the fund holds now

### Stocks

**Longs** (80% of the stock sleeve)

| Ticker | Weight | Score | Signals behind it | Held since | Return since entry |
|---|---|---|---|---|---|
| [BKV](https://finance.yahoo.com/quote/BKV) | 8.0% | +0.51 | Insider buying cluster, Beaten-down grower | 2026-12-21 | +3.2% |
| [USA](https://finance.yahoo.com/quote/USA) | 8.0% | +0.43 | New activist stake (13D) | 2026-12-28 | from next week |
| [CSV](https://finance.yahoo.com/quote/CSV) | 8.0% | +0.42 | New activist stake (13D) | 2026-12-28 | from next week |
| [BORR](https://finance.yahoo.com/quote/BORR) | 8.0% | +0.41 | Insider buying cluster, New 5%+ stake (13D, not a known activist) | 2026-12-21 | -2.3% |
| [APLD](https://finance.yahoo.com/quote/APLD) | 8.0% | +0.41 | Insider buying cluster, Beaten-down grower | 2026-12-21 | +0.9% |
| [GLNG](https://finance.yahoo.com/quote/GLNG) | 8.0% | +0.41 | Insider buying cluster, New 5%+ stake (13D, not a known activist) | 2026-12-28 | from next week |
| [ACP](https://finance.yahoo.com/quote/ACP) | 8.0% | +0.39 | New activist stake (13D) | 2026-12-21 | +0.7% |
| [OXLC](https://finance.yahoo.com/quote/OXLC) | 8.0% | +0.37 | New activist stake (13D) | 2026-12-28 | from next week |
| [IE](https://finance.yahoo.com/quote/IE) | 8.0% | +0.37 | Insider buying cluster | 2026-12-28 | from next week |
| [EQBK](https://finance.yahoo.com/quote/EQBK) | 8.0% | +0.36 | Insider buying cluster | 2026-12-28 | from next week |

**Shorts** (50% of the stock sleeve)

| Ticker | Weight | Score | Signals behind it | Held since | Return since entry |
|---|---|---|---|---|---|
| [BNAI](https://finance.yahoo.com/quote/BNAI) | 4.6% | -1.61 | Distress warning signs, Late quarterly report (NT 10-Q), Accounting red flags | 2026-12-21 | -30.3% |
| [RACC](https://finance.yahoo.com/quote/RACC) | 4.0% | -1.42 | Accounting red flags, Finance chief left "effective immediately" | 2026-12-28 | from next week |
| [BYND](https://finance.yahoo.com/quote/BYND) | 3.9% | -1.38 | Accounting red flags, Exit chain (finance exit, then late filing / restatement / auditor exit), Late quarterly report (… | 2026-12-21 | -21.1% |
| [GSHD](https://finance.yahoo.com/quote/GSHD) | 3.6% | -1.27 | Accounting red flags, Late quarterly report (NT 10-Q), Distress warning signs | 2026-12-28 | from next week |
| [DRVN](https://finance.yahoo.com/quote/DRVN) | 3.5% | -1.23 | Accounting red flags, Late quarterly report (NT 10-Q), Distress warning signs | 2026-12-21 | +6.1% |
| [FLNC](https://finance.yahoo.com/quote/FLNC) | 3.5% | -1.23 | Accounting red flags, Distress warning signs, Finance chief left "effective immediately" | 2026-12-21 | -6.4% |
| [SUPN](https://finance.yahoo.com/quote/SUPN) | 3.3% | -1.15 | Accounting red flags, Exit chain (finance exit, then late filing / restatement / auditor exit), Heavily shorted and ris… | 2026-12-28 | from next week |
| [FRHC](https://finance.yahoo.com/quote/FRHC) | 3.3% | -1.14 | Late quarterly report (NT 10-Q), Exit chain (finance exit, then late filing / restatement / auditor exit), Accounting r… | 2026-12-21 | -1.5% |
| [CTVA](https://finance.yahoo.com/quote/CTVA) | 3.1% | -1.10 | Distress warning signs, Late quarterly report (NT 10-Q), Exit chain (finance exit, then late filing / restatement / aud… | 2026-12-21 | -0.7% |
| [FLEX](https://finance.yahoo.com/quote/FLEX) | 3.1% | -1.09 | Accounting red flags, Finance chief left "effective immediately", Distress warning signs, Spinoff | 2026-12-21 | -3.8% |
| [AAON](https://finance.yahoo.com/quote/AAON) | 3.0% | -1.04 | Accounting red flags, Exit chain (finance exit, then late filing / restatement / auditor exit), Distress warning signs | 2026-12-21 | -1.9% |
| [BLBD](https://finance.yahoo.com/quote/BLBD) | 2.9% | -1.02 | Accounting red flags, Sour analysts on the earnings call, Beaten-down grower | 2026-12-21 | +3.0% |
| [ECPG](https://finance.yahoo.com/quote/ECPG) | 2.7% | -0.96 | Distress warning signs | 2026-12-28 | from next week |
| [WGS](https://finance.yahoo.com/quote/WGS) | 2.7% | -0.96 | Accounting red flags, Heavily shorted and rising | 2026-12-28 | from next week |
| [ETD](https://finance.yahoo.com/quote/ETD) | 2.6% | -0.92 | Accounting red flags, Finance chief left "effective immediately" | 2026-12-28 | from next week |

### Bonds

| Bond | Strategy | Bought | Price then → now | Return incl. coupons | Rating now |
|---|---|---|---|---|---|
| CLEVELAND-CLIFFS INC NEW (CLF) 4.88% '31 | insider backed credit | 2026-12-15 | 91.8 → 92.3 | +0.8% | B2/- |
| TRONOX INC (TROX) 9.12% '30 | insider backed credit | 2026-12-15 | 70.0 → 71.0 | +1.9% | -/B |
| BORR DRILLING LTD (BORR) 5.00% '28 | insider backed credit | 2026-12-15 | 94.5 → 94.5 | +0.2% | / |
| TTM TECHNOLOGIES INC (TTMI) 4.00% '29 | insider backed credit | 2026-12-15 | 94.9 → 95.2 | +0.5% | Ba3/B+ |
| BRIGHTHOUSE FINL INC 5.62% '30 | fallen angel | 2026-12-15 | 94.9 → 88.7 | -6.3% | Ba1/BBB- |
| MEDLINE BORROWER LP / MEDLINE CO-ISSUER… 5.25% '33 | fallen angel | 2026-12-15 | 96.6 → 96.1 | -0.3% | Ba1/BBB- |
| HESS MIDSTREAM OPERATIONS LP 4.25% '30 | fallen angel | 2026-12-15 | 94.0 → 94.2 | +0.4% | Ba1/BBB- |
| WORTHINGTON ENTERPRISES INC (WOR) 4.30% '32 | fallen angel | 2026-12-15 | 89.0 → 88.8 | -0.1% | Ba1/BBB- |
| SBA COMMUNICATIONS CORP NEW (SBAC) 3.12% '29 | fallen angel | 2026-12-15 | 94.7 → 94.6 | +0.0% | Ba1/BBB |
| EQUIPMENTSHARE COM INC (EQPT) 8.62% '32 | insider backed credit | 2026-12-15 | 92.0 → 92.5 | +0.8% | B3/B |
| SOLARIS ENERGY INFRASTRUCTURE LLC (SEI) 7.00% '32 | insider backed credit | 2026-12-15 | 96.6 → 98.0 | +1.7% | Ba3/BB- |
| STONEX ESCROW ISSUER LLC (SNEX) 6.88% '32 | insider backed credit | 2026-12-21 | 97.0 → 97.1 | +0.2% | Ba3/BB |

## Which signals actually work? (backtest 2023 to now)

**Edge** = how much the stock beat **small caps (IWM, the Russell 2000)** after the signal, on average (for SHORT signals, how much it LAGGED, so + always means the signal was right). Why small caps and not the S&P: these signals fire mostly on small and mid caps, and 2023-26 was a mega-cap market, so 'lagged the S&P' mostly means 'wasn't big tech'. The 'vs S&P' column shows that version for comparison. Entry is the close of the trading day after the filing. t-stat above 2 means the result is unlikely to be luck. **Live weight** = the weight the live fund uses now: the fund.yaml weight, scaled up for signals that worked and down for ones that didn't.

| Signal | Side | Events | Edge 1 wk | Edge 1 mo | Edge 3 mo | Edge 6 mo | 3 mo vs S&P | Right how often (3 mo) | t-stat (3 mo) | Verdict | Live weight |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Accounting red flags | short | 23,130 | +0.6% | +1.7% | +5.3% | +7.3% | +5.3% | 64% | 16.9 | **Works** | 1.05 (×1.50) |
| SEC questioning the accounting | short | 12,634 | +1.3% | +4.7% | +9.2% | +19.8% | +9.2% | 65% | 16.0 | **Works** | 0.45 (×1.50) |
| Distress warning signs | short | 15,217 | +0.4% | +2.2% | +8.2% | +13.4% | +8.2% | 69% | 13.5 | **Works** | 1.20 (×1.50) |
| Late quarterly report (NT 10-Q) | short | 1,393 | +0.1% | +2.9% | +11.9% | +16.2% | +11.9% | 72% | 6.5 | **Works** | 0.75 (×1.50) |
| Finance chief left "effective immediately" | short | 2,590 | +1.1% | +2.2% | +5.8% | +9.3% | +5.8% | 63% | 6.4 | **Works** | 0.45 (×1.50) |
| Finance chief retiring (control group) | short | 3,471 | +0.4% | +0.8% | +3.1% | +4.4% | +3.1% | 60% | 6.1 | **Works** | 0.00 |
| Sour analysts on the earnings call | short | 2,474 | +0.1% | +0.3% | +2.4% | +3.2% | +2.4% | 61% | 4.4 | **Works** | 0.75 (×1.50) |
| Exit chain (finance exit, then late filing / restatement / auditor exit) | short | 882 | -0.6% | +1.4% | +8.6% | +14.3% | +8.6% | 67% | 3.9 | **Works** | 0.75 (×1.50) |
| Finance chief replaced by an interim | short | 1,773 | +0.6% | +1.4% | +4.5% | +6.4% | +4.5% | 61% | 3.7 | **Works** | 0.00 |
| Late annual report (NT 10-K) | short | 834 | +0.7% | +2.3% | +8.8% | +18.6% | +8.8% | 70% | 3.7 | **Works** | 0.60 (×1.50) |
| Segment recast | short | 611 | -0.1% | +0.4% | +3.0% | +4.6% | +3.0% | 59% | 3.0 | **Works** | 0.00 |
| Restatement (past numbers can't be trusted) | short | 356 | -0.5% | +0.6% | +6.9% | +14.4% | +6.9% | 65% | 2.0 | Promising | 0.00 |
| Big 4 auditor out | short | 316 | +1.8% | +2.1% | +3.5% | +6.6% | +3.5% | 61% | 1.2 | Promising | 0.00 |
| IPO lock-up expiring | short | 273 | -0.2% | -2.0% | +3.3% | +9.7% | +3.3% | 62% | 1.0 | Promising | 0.75 (×1.25) |
| Late filing citing a restatement, investigation or weakness | short | 176 | -3.2% | -5.7% | -0.4% | +3.4% | -0.4% | 64% | -0.1 | No edge so far | 0.00 |
| Fiscal year change | short | 54 | -1.4% | +0.8% | -2.0% | +15.5% | -2.0% | 64% | -0.2 | No edge so far | 0.00 |
| Auditor quit | short | 296 | +2.3% | -0.5% | -2.1% | +9.8% | -2.1% | 59% | -0.4 | No edge so far | 0.00 |
| Friendly analysts on the earnings call | long | 3,452 | +0.4% | +0.5% | -0.9% | -0.9% | -0.9% | 42% | -1.5 | **Backfires** | 0.00 |
| Insider buying cluster | long | 1,961 | +0.4% | -0.6% | -1.9% | -3.8% | -1.9% | 42% | -2.0 | **Backfires** | 0.49 (×0.49) |
| New activist stake (13D) | long | 137 | -1.1% | +1.1% | -3.0% | -8.9% | -3.0% | 47% | -2.1 | **Backfires** | 0.43 (×0.48) |
| New 5%+ stake (13D, not a known activist) | long | 2,547 | -1.2% | -4.2% | -7.7% | -15.2% | -7.7% | 32% | -5.8 | **Backfires** | 0.07 (×0.25) |

**The whole strategy, simulated** (same rules as the live fund, weekly rebalancing, with trading and borrow costs, fixed fund.yaml weights so no hindsight):

| | Total return | Per year | Volatility | Sharpe | Worst drawdown | Beta to S&P | Alpha per year |
|---|---|---|---|---|---|---|---|
| Simulated stock sleeve | +95.2% | +18.7% | 21.4% | 0.91 | -20.3% | 0.40 | +12.2% |
|   of which: long book alone (100% long) | +65.4% | +13.7% | 23.1% | 0.67 | -26.7% | 1.01 | -2.6% |
|   of which: short book alone (50% short, rest cash) | +8.6% | +2.1% | 18.6% | 0.21 | -21.0% | -0.60 | +14.7% |
| S&P 500 (SPY) | +93.1% | +18.3% | 15.5% | 1.17 | -18.8% | 1.00 | -0.0% |
| Small caps (IWM) | +93.1% | +18.3% | 15.5% | 1.17 | -18.8% | 1.00 | -0.0% |

| Year | Simulated fund | S&P 500 | Small caps |
|---|---|---|---|
| 2023 | +22.1% | +20.5% | +20.5% |
| 2024 | +7.1% | +24.9% | +24.9% |
| 2025 | +30.4% | +17.7% | +17.7% |
| 2026 | +14.4% | +9.1% | +9.1% |

**Read this like a skeptical PM:** a backtest this good is an UPPER bound. Reasons it's too rosy: (1) survivorship: companies that went bust and delisted mostly vanish from Yahoo, which flatters the long book (insider buys at later-bankrupt companies drop out) while hiding some short winners; (2) shorting tiny distressed stocks is often impossible or costs far more than the 20% a year assumed; (3) free price data on small stocks has errors; (4) the SEC-letter history uses a crude rule that also catches companies raising money (S-1 reviews), so part of that 'edge' is really 'dilutive issuers lag'. The live record from today onward is the real test.

![Backtest](backtest.png)

**Biggest winners in the simulation** (check these by hand: one huge winner can carry a backtest, and a bad price on a tiny stock can fake one):

| Ticker | Side | Weeks held | First held | Profit (% of starting capital) | Best week | Worst week | Signals |
|---|---|---|---|---|---|---|---|
| ALMS | long | 18 | 2024-07-08 | +22.2 | +153.8% | -20.5% | Insider buying cluster |
| PMI | short | 7 | 2026-06-08 | +10.3 | +15.6% | -49.1% | Late quarterly report (NT 10-Q), Exit chain (finance exit, then late filing / r… |
| AMLX | long | 6 | 2024-09-30 | +9.8 | +30.2% | -4.9% | Insider buying cluster |
| BENF | short | 14 | 2024-07-08 | +9.4 | +30.9% | -36.7% | Accounting red flags, Distress warning signs, Late quarterly report (NT 10-Q), … |
| CING | short | 8 | 2024-01-02 | +8.8 | +1.4% | -60.1% | SEC questioning the accounting, Distress warning signs |
| SCTX | long | 5 | 2026-08-03 | +8.1 | +75.8% | -18.0% | Insider buying cluster, New 5%+ stake (13D, not a known activist) |
| GPUS | short | 7 | 2025-05-12 | +8.0 | +10.6% | -57.7% | Distress warning signs, Late quarterly report (NT 10-Q), Accounting red flags, … |
| BRUN | short | 16 | 2026-06-01 | +8.0 | +26.4% | -25.5% | Accounting red flags, Late quarterly report (NT 10-Q), Distress warning signs |
| ASST | long | 11 | 2025-09-15 | +7.9 | +89.8% | -57.3% | Insider buying cluster |
| CDT | short | 5 | 2026-06-22 | +7.7 | -0.7% | -61.1% | Accounting red flags, Distress warning signs, Late quarterly report (NT 10-Q), … |

**Biggest losers in the simulation** (check these by hand: one huge winner can carry a backtest, and a bad price on a tiny stock can fake one):

| Ticker | Side | Weeks held | First held | Profit (% of starting capital) | Best week | Worst week | Signals |
|---|---|---|---|---|---|---|---|
| APLD | short | 28 | 2024-07-22 | -9.6 | +37.8% | -27.8% |  |
| IDAI | short | 7 | 2023-08-14 | -8.0 | +223.5% | -48.5% | Late quarterly report (NT 10-Q), Distress warning signs, Accounting red flags, … |
| BBGI | short | 1 | 2026-04-13 | -7.7 | +82.8% | +82.8% | Distress warning signs, Exit chain (finance exit, then late filing / restatemen… |
| SKYQ | short | 2 | 2025-10-06 | -7.0 | +132.4% | -16.8% | Distress warning signs, Accounting red flags |
| OPTT | short | 2 | 2024-12-23 | -6.4 | +166.7% | -16.3% | Accounting red flags, Distress warning signs |
| BORR | long | 16 | 2026-06-22 | -6.2 | +18.8% | -12.5% | Insider buying cluster, New 5%+ stake (13D, not a known activist) |
| ADRX | long | 5 | 2026-10-05 | -5.5 | +1.0% | -12.4% | Insider buying cluster, New 5%+ stake (13D, not a known activist) |
| BBD | long | 6 | 2026-09-21 | -4.8 | +29.4% | -25.6% | Insider buying cluster |
| CTEV | long | 14 | 2025-06-09 | -4.8 | +16.2% | -29.5% | Insider buying cluster |
| FLNA | short | 2 | 2024-07-22 | -4.8 | +94.7% | +40.5% | Accounting red flags, Finance chief left "effective immediately" |

Where the simulated profit came from. 'Profit' includes riding the market up (the fund is net long), so the fairer column is 'profit above small caps': what each signal added beyond just owning stocks.

| Signal | Position-weeks | Different stocks | Profit (% of starting capital) | Profit above small caps | Beat small caps |
|---|---|---|---|---|---|
| Accounting red flags | 2,765 | 585 | +16.5 | +34.9 | 54% |
| Late quarterly report (NT 10-Q) | 545 | 97 | +20.9 | +24.1 | 61% |
| SEC questioning the accounting | 727 | 199 | +17.9 | +21.1 | 59% |
| Distress warning signs | 1,458 | 270 | +11.7 | +16.7 | 57% |
| Exit chain (finance exit, then late filing / restatement / auditor exit) | 663 | 112 | +10.6 | +14.9 | 57% |
| Finance chief left "effective immediately" | 1,092 | 279 | +3.9 | +8.9 | 53% |
| Late annual report (NT 10-K) | 403 | 85 | +3.7 | +6.2 | 55% |
| New 5%+ stake (13D, not a known activist) | 258 | 52 | +2.4 | +2.3 | 49% |
| IPO lock-up expiring | 30 | 24 | +0.1 | +0.6 | 43% |
| Insider buying cluster | 2,839 | 436 | +68.4 | +0.2 | 48% |
| New activist stake (13D) | 367 | 35 | +13.2 | -2.0 | 51% |
| Sour analysts on the earnings call | 470 | 138 | -9.9 | -6.5 | 50% |

Not testable on past data (live record only): Spinoff, Beaten-down grower, Big drop after earnings, Heavily shorted and rising, Bonds falling hard (credit leads equity), Credit rating cut. The bond sleeve is live-only too (no free bond price history).

**Live attribution** (real paper trades since inception):

| Signal | Position-weeks | Different stocks | Profit (% of starting capital) | Profit above small caps | Beat small caps |
|---|---|---|---|---|---|
| Accounting red flags | 14 | 14 | +1.2 | +1.3 | 71% |
| Distress warning signs | 9 | 9 | +0.9 | +0.9 | 78% |
| Late quarterly report (NT 10-Q) | 5 | 5 | +0.6 | +0.6 | 80% |
| Insider buying cluster | 8 | 8 | +0.6 | +0.3 | 75% |
| Exit chain (finance exit, then late filing / restatement / auditor exit) | 4 | 4 | +0.3 | +0.3 | 100% |
| Heavily shorted and rising | 1 | 1 | +0.2 | +0.2 | 100% |
| New activist stake (13D) | 2 | 2 | +0.2 | +0.1 | 100% |
| Spinoff | 1 | 1 | +0.1 | +0.1 | 100% |
| Finance chief left "effective immediately" | 4 | 4 | +0.0 | +0.1 | 75% |
| Beaten-down grower | 2 | 2 | +0.1 | +0.1 | 100% |
| New 5%+ stake (13D, not a known activist) | 1 | 1 | -0.0 | -0.0 | 0% |
| Sour analysts on the earnings call | 2 | 2 | -0.1 | -0.1 | 0% |

**Other caveats:** text search can catch boilerplate; lock-ups are assumed to be 180 days; the SEC-letter backtest uses a simpler rule (2nd letter within a year) than the live tracker.

## Run health

| Step | Status | Note |
|---|---|---|
| SEC ticker list | PASS | 10,317 companies |
| live: insider clusters | PASS | 26 signal events |
| live: activists / 13D | PASS | 85 signal events |
| live: idea screen | PASS | 247 signal events |
| live: distress | PASS | 34 signal events |
| live: red flags | PASS | 318 signal events |
| live: comment letters | PASS | 30 signal events |
| live: exit signs | PASS | 14 signal events |
| live: short interest | PASS | 69 signal events |
| live: lock-ups | PASS | 21 signal events |
| live: analyst mood (earnings calls) | PASS | 124 signal events |
| live: bond prices + rating cuts | PASS | 7 signal events |
| signal log | PASS | 975 events this run, 1,522 saved in total |
| history: insider_cluster | PASS | 1 months fetched, 0 failed, 1961 rows saved |
| history: thirteen_d | PASS | 1 months fetched, 0 failed, 3026 rows saved |
| history: distress_v2 | PASS | 1 months fetched, 0 failed, 15879 rows saved |
| history: accounting_redflag_v2 | PASS | 1 months fetched, 0 failed, 24603 rows saved |
| history: letters | PASS | 1 months fetched, 0 failed, 30535 rows saved |
| history: lockup_expiry | PASS | 0 months fetched, 1 failed, 273 rows saved |
| history: exit_signs_v2 | PASS | 1 months fetched, 0 failed, 11870 rows saved |
| history events | PASS | 74,605 events: accounting_redflag 23130, distress 15217, comment_letter 12634, exit_cfo_retire 3471, analyst_warm 3452, exit_cfo_immediate 2590, stake_13d 2547… |
| prices (Yahoo) | PASS | 3,739 of 5,944 tickers, 1031 days |
| event study | PASS | 74,577 events, 45,161 with prices |
| backtest portfolio | PASS | 205 weeks, total +95.2% vs SPY +93.1% |
| live decision | PASS | 10 longs, 15 shorts, 23 trades |
| credit: FINRA bond universe | PASS | 14,502 bonds priced 40-103 |
| credit: candidate bonds | PASS | 12 candidates |
| total run time | PASS | 15.0 minutes |
