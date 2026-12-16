# Management language diff: what it is and how to read it

**Start here every Monday:** [data/LANGUAGE_LATEST.md](data/LANGUAGE_LATEST.md)

## What it does

Every Monday (after the main alt-data run), GitHub runs `language_watch.py` for free. For each
SEC-filing company in `watchlist.yaml` it compares management's own words:

| document | compared against | why |
|---|---|---|
| Earnings press release (8-K exhibit 99.1) | the previous quarter's release | catches changes in tone and guidance wording right away |
| 10-Q / 10-K **MD&A** | the same filing one year earlier | same season, so the comparison is fair; this is the "Lazy Prices" research setup |
| 10-Q / 10-K **Risk factors** | a year earlier, or the latest filing with the same kind of section | new risks get added here quietly |

Earnings call transcripts aren't included because there is no free, reliable source for them.

## How to read a report

1. **Similarity** (0-100%): how much of the text carried over word for word (number changes don't
   count). Press releases always change a lot; for MD&A and risk factors, anything under ~75% is
   unusual and worth reading.
2. **Guidance language**: "raised / lowered / reaffirmed / narrowed / withdrawn". A move from
   *raised* to *reaffirmed* is a quiet downgrade.
3. **Tone table**: hedging, negative, confident and guidance words per 10,000 words. Hedging up
   and confident down together = management getting nervous.
4. **Red-flag terms**: things like *covenant, waiver, material weakness, going concern,
   destocking, tariff* that newly appeared or vanished.
5. **Phrases they stopped using**: e.g. "record demand" used 3 times last quarter, zero now.
   Often the single best clue.
6. **Reworded sentences**: ~~old words~~ **new words**, most interesting first.

Each company's full report is in `data/<TICKER>/language/LATEST.md`; every past comparison is
saved there with its filing date, and `data/<TICKER>/language_scores.csv` keeps the numbers as a
time series.

## Changing it

* Add a company: put it in `watchlist.yaml` with `edgar: filings: true` (or add `language: true`).
  Turn one off with `language: false`.
* Tune the word lists: edit `WORDS` and `RED_FLAGS` near the top of `altdata/langdiff.py`.
* Run it now: Actions tab, **Language diff**, **Run workflow**.
* No Claude credits are used: it's plain Python on GitHub's free computers.
