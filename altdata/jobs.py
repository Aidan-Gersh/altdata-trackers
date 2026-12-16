"""
jobs.py: count and read a company's open job postings.

WHY THIS IS USEFUL FOR A PITCH
    Hiring is a leading indicator. Companies hire before they launch, and freeze hiring
    before they announce bad news. Things to look for:
      * Total openings falling sharply (hiring freeze -> weak guidance coming?)
      * A new department or city appearing (new product line, new market entry)
      * Mix shift: e.g. fewer engineers, more salespeople (growth -> harvest mode)
      * Job descriptions mentioning a product/partner that isn't public yet
    Save a snapshot every week and the history becomes data nobody else has.

WHERE THE DATA COMES FROM
    Many companies host their careers page on one of three services that have free,
    public, no-login APIs: Greenhouse, Lever and Ashby. You need the company's "board name",
    which is in the URL of their careers page, e.g.
        https://boards.greenhouse.io/airbnb      -> greenhouse board "airbnb"
        https://jobs.lever.co/palantir           -> lever board "palantir"
        https://jobs.ashbyhq.com/notion          -> ashby board "notion"
    Use find_board("airbnb") to try all three automatically.

HOW TO RUN (from the altdata-toolkit folder, in Terminal)
    python -m altdata.jobs airbnb
"""
import sys
import time
import datetime as dt

import pandas as pd

from .common import get_json, save


def greenhouse(board):
    """All open jobs on a Greenhouse board, one row per job."""
    data = get_json(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs", params={"content": "true"})
    rows = []
    for j in data.get("jobs", []):
        rows.append({
            "source": "greenhouse",
            "title": j.get("title"),
            "department": ", ".join(d["name"] for d in j.get("departments", [])) or None,
            "location": (j.get("location") or {}).get("name"),
            "updated": j.get("updated_at"),
            "url": j.get("absolute_url"),
        })
    return pd.DataFrame(rows)


def lever(board):
    """All open jobs on a Lever board."""
    data = get_json(f"https://api.lever.co/v0/postings/{board}", params={"mode": "json"})
    rows = []
    for j in data:
        cats = j.get("categories", {}) or {}
        created = j.get("createdAt")
        rows.append({
            "source": "lever",
            "title": j.get("text"),
            "department": cats.get("department") or cats.get("team"),
            "location": cats.get("location"),
            # Lever gives time in milliseconds since 1970; convert to a normal date
            "updated": dt.datetime.utcfromtimestamp(created / 1000).isoformat() if created else None,
            "url": j.get("hostedUrl"),
        })
    return pd.DataFrame(rows)


def ashby(board):
    """All open jobs on an Ashby board (includes pay ranges when the company publishes them)."""
    data = get_json(f"https://api.ashbyhq.com/posting-api/job-board/{board}", params={"includeCompensation": "true"})
    rows = []
    for j in data.get("jobs", []):
        comp = (j.get("compensation") or {}).get("compensationTierSummary")
        rows.append({
            "source": "ashby",
            "title": j.get("title"),
            "department": j.get("department") or j.get("team"),
            "location": j.get("location"),
            "updated": j.get("publishedAt"),
            "url": j.get("jobUrl"),
            "pay": comp,
        })
    return pd.DataFrame(rows)


def workday(url, max_jobs=3000):
    """
    All open jobs on a Workday careers site (most big companies use Workday).
    url: the careers page address, e.g. https://insulet.wd5.myworkdayjobs.com/insuletcareers
    Workday has a hidden JSON feed behind every such page; we read it 20 jobs at a time.
    """
    import re as _re
    import requests as _rq
    from .common import user_agent
    m = _re.match(r"https?://([^.]+)\.(wd\d+)\.myworkdayjobs\.com/(?:[a-z]{2}-[A-Z]{2}/)?([^/?#]+)", url)
    if not m:
        raise ValueError("Workday url should look like https://COMPANY.wd5.myworkdayjobs.com/SITE")
    tenant, wd, site = m.groups()
    api = f"https://{tenant}.{wd}.myworkdayjobs.com/wday/cxs/{tenant}/{site}/jobs"
    head = {"Accept": "application/json", "Content-Type": "application/json", "User-Agent": user_agent()}
    rows, offset, total = [], 0, None
    while offset < max_jobs:
        r = _rq.post(api, json={"appliedFacets": {}, "limit": 20, "offset": offset, "searchText": ""},
                     headers=head, timeout=30)
        if r.status_code != 200:
            raise RuntimeError(f"Workday answered {r.status_code}: {r.text[:150]}")
        data = r.json()
        if total is None:
            total = data.get("total") or 0
        posts = data.get("jobPostings", [])
        if not posts:
            break
        for j in posts:
            rows.append({
                "source": "workday",
                "title": j.get("title"),
                "department": None,      # Workday's list view doesn't show departments
                "location": j.get("locationsText"),
                "updated": j.get("postedOn"),
                "url": f"https://{tenant}.{wd}.myworkdayjobs.com/{site}" + (j.get("externalPath") or ""),
            })
        offset += len(posts)
        if offset >= total:
            break
        time.sleep(0.5)
    return pd.DataFrame(rows)


def find_board(board):
    """
    Try Greenhouse, then Lever, then Ashby, and return the first one that has jobs.
    Returns an empty table if none work (the company may use Workday or its own site;
    for those, try the Wayback Machine on their careers page instead, see wayback.py).
    """
    for fn in (greenhouse, lever, ashby):
        try:
            df = fn(board)
            if len(df):
                print(f"Found {len(df)} jobs on {fn.__name__}")
                return df
        except Exception:
            pass   # that service doesn't host this company; try the next one
    print("No public Greenhouse/Lever/Ashby board found for", board)
    return pd.DataFrame()


def summarize(df, by="department", top=15):
    """Count openings by department (or 'location'), biggest first."""
    if df.empty:
        return df
    return (df.fillna({by: "(none)"}).groupby(by).size()
              .sort_values(ascending=False).head(top).rename("openings").reset_index())


def keyword_hits(df, words):
    """How many job titles mention each keyword, e.g. ['AI', 'robotics', 'Mexico']."""
    out = []
    for w in words:
        mask = df["title"].str.contains(w, case=False, na=False)
        out.append({"keyword": w, "postings": int(mask.sum())})
    return pd.DataFrame(out)


if __name__ == "__main__":
    board = sys.argv[1] if len(sys.argv) > 1 else "airbnb"
    df = find_board(board)
    if len(df):
        print(summarize(df).to_string(index=False))
        print()
        print(summarize(df, by="location", top=10).to_string(index=False))
        save(df, f"{board}_jobs")
