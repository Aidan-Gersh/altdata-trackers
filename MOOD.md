# Employee mood tracker (plain-English guide)

**What it answers:** do the people who work at a company sound worse (or better) than usual?
Morale tends to break before execution does: understaffed stores, hours cuts, layoff rumors and
quitting waves show up in what workers write weeks before they show up as slower service, missed
deliveries, weaker same-store sales or a guidance cut.

**Evidence it can matter:** Green, Huang, Wen and Zhou, "Crowdsourced employer reviews and stock
returns", *Journal of Financial Economics* (2019): firms whose Glassdoor ratings improved beat firms
whose ratings fell, mostly around the next earnings announcements. This tracker hasn't been
backtested in the paper fund yet, so treat its flags as leads to check, not trades.

**When it runs:** Mondays 12:05 UTC (7:05 AM Michigan), free on GitHub's computers. The report is
`data/mood/LATEST.md`; it is in the Monday digest email and on Pitch HQ.

## Where the data comes from (all free and allowed)

| Source | What it gives | How |
|---|---|---|
| Worker subreddits (e.g. r/AmazonFC, r/starbucksbaristas, r/uberdrivers) | Posts per day, share mentioning each stress topic, average tone | Arctic Shift, a free public archive of Reddit (no key). About one request every 2 seconds, capped per run. Only counts and a few example titles are saved. |
| Career subreddits (r/biotech, r/medicaldevices) | Posts naming small companies (Insulet, Samsung Biologics) | Same archive, keyword search |
| Glassdoor and Indeed | Star rating, % recommend to a friend, % CEO approval, back to 2019 | **Only the Internet Archive's saved copies** (web.archive.org). Glassdoor's and Indeed's terms forbid bots, so the tracker never visits them. One copy per quarter, ~60 per run, so history fills in over a few Mondays. Some saved copies are bot-check pages; those are skipped. |
| Worker apps (Amazon A to Z, Me@Walmart, Uber Driver, Dasher...) | Average stars, one-star share, topics | Apple's official public review feed |

Tone uses VADER, a standard free scorer for short social posts: -1 is angry, +1 is happy. Worker
subreddits always run a bit negative, so only a CHANGE matters.

## How to read the report

- **Mood souring / improving:** last 4 weeks vs the same subreddit's previous 26 weeks. Needs 40+
  posts in 4 weeks. If the same weeks LAST year were just as bad (holiday peak in retail and
  logistics), it is listed as "looks seasonal" instead of flagged.
- **Topic spikes:** which stress topic jumped (layoffs, hours_cut, understaffed, quitting, pay,
  union, management, rto, quality). Topic words are in `mood.yaml`.
- **Posting volume jumps:** something happened; the topic lines say what.
- **Glassdoor and Indeed ratings:** latest saved rating vs about a year earlier, with a link to the copy.
- **Worker app reviews:** for gig platforms, angry drivers usually mean the company squeezed driver
  pay to lift its take rate (good for margins now, a supply risk later).
- **Your watchlist names:** PODD, Samsung Biologics, Vita Coco and peers are too small for their own
  worker subreddits, so this is thin. Use it to plan former-employee expert calls.
- The "Why it matters" box at the top explains each flag (likely reasons, what it means for you,
  what to check next). It comes from `why.yaml`.

## Limits (be honest about these in a pitch)

- Subreddit posters are self-selected and skew negative; one viral thread can move a month.
- No Korean sources (Blind, JobPlanet) for Samsung Biologics: their terms forbid scraping. Check by hand.
- Glassdoor/Indeed history depends on what the Internet Archive happened to save.
- First run builds 12 weeks of post history; older weeks (back to ~60 weeks) fill in on later Mondays.

## Change what it tracks

Edit `mood.yaml` on github.com (pencil icon): add a company block with its worker subreddits,
career-subreddit search words, the start of its Glassdoor/Indeed page address, or its worker app.

## Files

`mood_watch.py` (the tracker), `mood.yaml` (what it follows), `.github/workflows/mood.yml` (schedule),
`examples/test_mood.py` (offline test). Data in `data/mood/`: `reddit_daily.csv` (counts per
subreddit per day), `reddit_weekly_volume.csv` (posts per week since 2023), `mentions_weekly.csv`,
`ratings.csv`, `app_reviews.csv`, `examples.csv` (recent example posts), `scores.csv`, `run_log.csv`.
