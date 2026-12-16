"""
wayback.py: travel back in time on any web page using the Internet Archive.

WHY THIS IS USEFUL FOR A PITCH
    The Wayback Machine has saved copies of most company websites going back years.
    That lets you build history that the company never published:
      * Price history: menu prices, subscription tiers, SaaS pricing pages, MSRPs
        (did they quietly raise prices? cut them? add a cheaper tier = demand problem?)
      * Product/SKU counts: how many products, locations, or plans were listed each month
      * Careers page size for companies not on Greenhouse/Lever (hiring trend)
      * Wording changes: "industry-leading" claims dropped, a partner logo removed,
        "now shipping" changed to "coming soon"

LIMITS
    Pages built mostly with JavaScript (e.g. Netflix's plan picker) store little text in the
    snapshot, so prices may come back empty. Pick simpler pages: menus, help-center pricing
    articles, press pages, or a "compare plans" page.

WHERE THE DATA COMES FROM
    The Internet Archive's free CDX API (list of snapshots) and raw snapshot pages.

HOW TO RUN
    python -m altdata.wayback https://www.netflix.com/signup/planform
"""
import re
import sys
import time

import pandas as pd
from bs4 import BeautifulSoup

from .common import get, get_json, save

# A price is a "$" followed by digits, e.g. $15.49 or $1,299. Requiring the $ sign avoids
# picking up random numbers; MIN_PRICE drops tiny junk matches.
PRICE = re.compile(r"\$\s?(\d{1,5}(?:,\d{3})*(?:\.\d{2})?)(?![\d])")
MIN_PRICE = 0.5


def snapshots(url, start_year=2018, end_year=None, per="month"):
    """
    List saved copies of a URL. per='month' keeps one per month ('day' or 'year' also work).
    Returns timestamp, the snapshot link, and the status code.
    """
    collapse = {"day": 8, "month": 6, "year": 4}[per]
    params = {"url": url, "output": "json", "from": str(start_year), "filter": "statuscode:200",
              "collapse": f"timestamp:{collapse}", "fl": "timestamp,original,statuscode,digest"}
    if end_year:
        params["to"] = str(end_year)
    rows = get_json("https://web.archive.org/cdx/search/cdx", params=params, timeout=60)
    if not rows or len(rows) < 2:
        return pd.DataFrame(columns=["date", "timestamp", "original", "snapshot_url"])
    df = pd.DataFrame(rows[1:], columns=rows[0])
    df["date"] = pd.to_datetime(df["timestamp"], format="%Y%m%d%H%M%S")
    # 'id_' asks for the page exactly as captured, without the Wayback toolbar
    df["snapshot_url"] = "https://web.archive.org/web/" + df["timestamp"] + "id_/" + df["original"]
    return df[["date", "timestamp", "original", "digest", "snapshot_url"]]


def page_text(snapshot_url):
    """Download one snapshot and return its visible text."""
    html = get(snapshot_url, timeout=60).text
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    return " ".join(soup.get_text(" ").split())


def track(url, start_year=2018, per="month", css=None, find_prices=True, keywords=(), max_snapshots=60):
    """
    Visit each monthly snapshot and record what the page said.
      css       : optional CSS selector for the exact element you care about (e.g. ".price")
      find_prices: pull every $ amount on the page
      keywords  : count how often each word appears (e.g. ['sold out', 'new', 'AI'])
    Pages that didn't change since the previous snapshot are skipped (same 'digest').
    """
    snaps = snapshots(url, start_year=start_year, per=per)
    snaps = snaps.drop_duplicates("digest").tail(max_snapshots)
    rows = []
    for _, s in snaps.iterrows():
        try:
            html = get(s["snapshot_url"], timeout=60).text
        except Exception as e:
            rows.append({"date": s["date"], "error": str(e)[:100]})
            continue
        soup = BeautifulSoup(html, "html.parser")
        for tag in soup(["script", "style", "noscript", "template", "svg"]):
            tag.decompose()
        text = " ".join(soup.get_text(" ").split())
        row = {"date": s["date"], "chars": len(text), "snapshot": s["snapshot_url"]}
        if css:
            row["selected"] = " | ".join(el.get_text(" ", strip=True) for el in soup.select(css))[:500]
        if find_prices:
            prices = [float(p.replace(",", "")) for p in PRICE.findall(row.get("selected") or text)]
            prices = sorted(set(p for p in prices if p >= MIN_PRICE))
            row["prices"] = ", ".join(f"{p:g}" for p in prices[:20]) or None
            row["min_price"] = min(prices) if prices else None
            row["max_price"] = max(prices) if prices else None
        for k in keywords:
            row[f"'{k}' count"] = text.lower().count(k.lower())
        rows.append(row)
        time.sleep(1)   # the Internet Archive is a non-profit: be gentle
    return pd.DataFrame(rows)


if __name__ == "__main__":
    u = sys.argv[1] if len(sys.argv) > 1 else "https://www.chipotle.com/"
    print(f"Snapshots of {u}:")
    s = snapshots(u, start_year=2022)
    print(len(s), "monthly snapshots; newest:", s["date"].max() if len(s) else None)
    t = track(u, start_year=2024, max_snapshots=8)
    print(t.drop(columns=["snapshot"], errors="ignore").to_string(index=False))
    save(t, "wayback_track")
