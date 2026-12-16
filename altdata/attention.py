"""
attention.py: how much the public is paying attention to something, over time.

WHY THIS IS USEFUL FOR A PITCH
    Search interest and Wikipedia page views are rough, free proxies for consumer demand
    and brand heat. Good uses:
      * Compare a company vs. its competitor ("Hims" vs "Ro") over 5 years
      * Search for the PROBLEM, not the brand ("ozempic side effects", "cancel peloton")
      * Track a new product name right after launch
    Always compare against something (a competitor, last year) because the raw level
    means little on its own.

WHERE THE DATA COMES FROM
    Google Trends via the 'pytrends' package (unofficial; Google sometimes rate-limits it,
    in which case wait a few minutes and retry, or use the Trends website and download CSV).
    Wikipedia page views via the official Wikimedia API (reliable, daily data back to 2015).

HOW TO RUN
    python -m altdata.attention "Airbnb" "Vrbo"
"""
import sys
import datetime as dt
from urllib.parse import quote

import pandas as pd

from .common import get_json, save


def google_trends(keywords, timeframe="today 5-y", geo="US"):
    """
    Google search interest, scaled 0-100 (100 = the peak for any keyword in the window).
    keywords: a list of up to 5 search terms. timeframe examples: 'today 12-m', 'today 5-y',
    '2022-01-01 2024-06-30'. geo='' for worldwide.
    """
    try:
        from pytrends.request import TrendReq
    except ImportError:
        raise ImportError("Run:  pip install pytrends")
    if isinstance(keywords, str):
        keywords = [keywords]
    py = TrendReq(hl="en-US", tz=300)
    py.build_payload(keywords, timeframe=timeframe, geo=geo)
    df = py.interest_over_time()
    if "isPartial" in df.columns:
        df = df.drop(columns="isPartial")
    return df.reset_index()


def wikipedia_views(article, start="2016-01-01", end=None, granularity="monthly", lang="en"):
    """
    Page views of a Wikipedia article (use the exact article title, e.g. 'Airbnb' or
    'Semaglutide'). granularity: 'daily' or 'monthly'.
    """
    end = end or dt.date.today().isoformat()
    s = start.replace("-", "") + "00"
    e = end.replace("-", "") + "00"
    url = (f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/{lang}.wikipedia/"
           f"all-access/user/{quote(article.replace(' ', '_'), safe='')}/{granularity}/{s}/{e}")
    items = get_json(url).get("items", [])
    df = pd.DataFrame([{"date": pd.to_datetime(i["timestamp"][:8]), "views": i["views"]} for i in items])
    df["article"] = article
    return df


def compare_wikipedia(articles, **kw):
    """Side-by-side monthly page views for several articles, plus year-over-year growth."""
    frames = [wikipedia_views(a, **kw).set_index("date")["views"].rename(a) for a in articles]
    df = pd.concat(frames, axis=1)
    for a in articles:
        if kw.get("granularity", "monthly") == "monthly":
            df[f"{a} YoY %"] = (df[a].pct_change(12) * 100).round(1)
    return df.reset_index()


if __name__ == "__main__":
    terms = sys.argv[1:] or ["Airbnb", "Vrbo"]
    w = compare_wikipedia(terms, start="2021-01-01")
    print("Wikipedia monthly views (last 12 months):")
    print(w.tail(12).to_string(index=False))
    save(w, "wikipedia_" + "_vs_".join(t.lower() for t in terms))
    try:
        g = google_trends(terms, timeframe="today 5-y")
        print("\nGoogle Trends (last 8 weeks):")
        print(g.tail(8).to_string(index=False))
        save(g, "trends_" + "_vs_".join(t.lower() for t in terms))
    except Exception as e:
        print("\nGoogle Trends didn't answer this time (common, it rate-limits):", e)
