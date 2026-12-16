"""
altdata: a beginner-friendly toolkit for pulling free alternative data for stock pitches.

Each file in this folder is one "source":
    jobs.py      -> job postings (Greenhouse, Lever, Ashby career pages)
    apps.py      -> Apple App Store + Google Play ratings, reviews, chart ranks
    attention.py -> Google Trends + Wikipedia page views (consumer interest)
    reddit.py    -> Reddit posts and mention counts
    edgar.py     -> SEC filings: full-text search, XBRL financial line items, recent filings
    gov.py       -> openFDA, ClinicalTrials.gov, USAspending (federal contracts), city permits
    wayback.py   -> Internet Archive snapshots (old prices, old product pages)

Every function returns a pandas DataFrame (think: a spreadsheet in Python).
Use altdata.common.save(df, "name") to write it to a CSV you can open in Excel.
"""
