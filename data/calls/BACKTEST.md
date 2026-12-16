# Earnings call lie detector backtest: 2026-12-15

12,197 past calls from 1,153 randomly chosen US companies, 2023-01-01 onward, each scored exactly like the weekly report (vs. that company's previous 8 calls). Returns are vs. the S&P 500 (SPY), starting at the first close AFTER the call, so no peeking. Extremes trimmed at the 1st/99th percentile.

## Do evasive calls lead to worse stock returns?

| Shift score group | Calls | Avg score | Next 1 month vs S&P | Next 3 months vs S&P | % beating S&P (3 mo) |
|---|---|---|---|---|---|
| 1 (most forthcoming) | 2,440 | 42 | -1.11% | -3.70% | 36% |
| 2 | 2,439 | 47 | -0.90% | -3.06% | 37% |
| 3 | 2,439 | 50 | -1.27% | -3.20% | 36% |
| 4 | 2,439 | 53 | -0.85% | -3.27% | 38% |
| 5 (most evasive) | 2,440 | 58 | -1.20% | -2.71% | 38% |

**Most forthcoming minus most evasive, 3 months: -0.99% (t-stat -1.5; above ~2 means unlikely to be luck).**

Top 10% of shift scores (shift score 90+ in the weekly report): 1,250 calls, next 3 months vs S&P -2.84% on average, 38% beat the S&P.

## Levels, not changes: sort all calls into fifths by each raw measure

Same test, but on how high each measure is in absolute terms (not vs. the company's own history). t-stat = fifth 5 minus fifth 1; with 13 measures tested, treat anything under about 3 as possibly luck.

| Measure | Fifth 1 (lowest) | 2 | 3 | 4 | Fifth 5 (highest) | t-stat |
|---|---|---|---|---|---|---|
| hedging in answers | -3.31% | -2.48% | -3.64% | -3.13% | -3.39% | -0.1 |
| non-answers | -3.11% | -3.47% | -3.02% | -3.04% | -3.30% | -0.3 |
| answers that miss the question | -3.23% | -3.80% | -2.85% | -3.45% | -2.61% | +0.9 |
| analysts re-asking | -3.08% | -3.14% | -3.19% | -3.56% | -2.98% | +0.2 |
| analyst skepticism | -3.17% | -3.30% | -2.98% | -3.35% | -3.15% | +0.0 |
| script much rosier than Q&A | -3.88% | -3.83% | -3.05% | -3.03% | -2.16% | +2.7 |
| "as you know / obviously" phrases | -3.31% | -3.49% | -3.27% | -3.19% | -2.68% | +0.9 |
| extreme-positive words in the script | -3.47% | -2.98% | -3.95% | -2.86% | -2.69% | +1.2 |
| negations in answers | -3.36% | -2.72% | -3.58% | -2.74% | -3.55% | -0.3 |
| analyst tone | -4.23% | -3.52% | -3.35% | -2.95% | -1.90% | +3.6 |
| management tone in Q&A | -3.58% | -3.17% | -4.13% | -2.34% | -2.74% | +1.3 |
| shareholder-value talk | -3.15% | -3.04% | -4.18% | -3.03% | -2.54% | +1.0 |
| hedging in the script | -3.10% | -2.54% | -4.01% | -2.25% | -4.04% | -1.5 |

## Which single signals carry the information?

Correlation between each measure's change vs. the company's own history (z-score) and the next 3 months vs S&P. Negative = when this goes up, the stock tends to do worse. Rank correlation, so outliers don't dominate.

| Signal | Correlation with 3-month return | Calls |
|---|---|---|
| hedging in answers (`hedge_answers`) | -0.008 | 12,197 |
| non-answers (`nonanswer_rate`) | -0.003 | 12,197 |
| answers that miss the question (`low_relevance_rate`) | +0.006 | 12,197 |
| analysts re-asking (`reask_rate`) | +0.012 | 12,197 |
| analyst skepticism (`analyst_skeptic`) | +0.003 | 12,197 |
| script much rosier than Q&A (`script_gap`) | +0.031 | 12,197 |
| "as you know / obviously" phrases (`general_knowledge`) | +0.008 | 12,197 |
| extreme-positive words in the script (`extreme_pos_prepared`) | +0.028 | 12,197 |
| negations in answers (`negation_answers`) | -0.004 | 12,197 |
| analyst tone (`analyst_tone`) | +0.021 | 12,197 |
| management tone in Q&A (`tone_answers`) | +0.007 | 12,197 |
| shareholder-value talk (`shareholder_value`) | +0.005 | 12,197 |
| hedging in the script (`hedge_prepared`) | -0.003 | 12,197 |

## How to read this

- Correlations of 0.02 to 0.05 sound tiny but are normal for real stock signals over thousands of calls; a weekly signal with a reliable spread of 1 to 2% a quarter would interest a hedge fund.
- If a signal's sign is the wrong way round (positive), consider lowering its weight in `SIGNALS` in `altdata/calls.py`. Re-run this backtest after any change. Don't over-tune: the more you tweak to fit the past, the less it will work in the future.
- Biases to mention to a judge: only companies still in the dataset today (survivorship), and free price data that may not adjust for every split (the 1%/99% trim limits the damage).

Run took 22 minutes. Every call with its score and returns: `data/calls/backtest_calls.csv`.
