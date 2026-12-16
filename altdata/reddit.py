"""
reddit.py: what real users are saying on Reddit, and how much.

WHY THIS IS USEFUL FOR A PITCH
    Reddit is where customers, employees and suppliers complain in public. Search for:
      * The product + a pain word: "Peloton cancel", "Chipotle portion", "Tesla service wait"
      * Employee subreddits (r/starbucksbaristas, r/walmart, r/UPS): staffing, store traffic,
        new policies, sometimes leaked internal changes weeks before news
      * Industry subreddits (r/Truckers, r/HVAC, r/nursing) for B2B demand clues
    Mention COUNTS over time are the data; the actual posts are your quotes for the slide.

WHERE THE DATA COMES FROM
    Reddit's official API. Reddit now blocks anonymous scripts (403 "Blocked"), so you need
    a free app key: see the REDDIT_ lines in altdata/config.py (2 minutes to set up).
    Reddit limits search to roughly the last ~1,000 results, so use specific queries.

TWO WAYS TO GET REDDIT DATA
    1. arctic_posts() / arctic_activity(): Arctic Shift, a free archive of ALL of Reddit
       back to 2005. No key needed, and it isn't limited to the newest ~1,000 posts, so it's
       the better choice for building multi-year history. It must be scoped to one
       subreddit, and its servers are sometimes busy ("Timeout. Maybe slow down a bit"): the
       code waits and retries, but if it keeps failing, try again later.
    2. search() / subreddit_new(): Reddit's own API, live and up to the minute, but needs the
       free key in config.py.

HOW TO RUN
    python -m altdata.reddit "Airbnb cleaning fee"
    python -m altdata.reddit "schedule cut hours" starbucksbaristas
"""
import sys
import time
import datetime as dt

import pandas as pd

import requests

from . import config
from .common import get_json, save, user_agent

_TOKEN = None


def _reddit_json(path, params):
    """
    Call Reddit. With app keys in config.py we use the official API (oauth.reddit.com);
    without them we try the anonymous .json pages, which Reddit usually blocks.
    """
    global _TOKEN
    if config.REDDIT_CLIENT_ID and config.REDDIT_CLIENT_SECRET:
        if _TOKEN is None:
            r = requests.post("https://www.reddit.com/api/v1/access_token",
                              auth=(config.REDDIT_CLIENT_ID, config.REDDIT_CLIENT_SECRET),
                              data={"grant_type": "client_credentials"},
                              headers={"User-Agent": user_agent()}, timeout=30)
            r.raise_for_status()
            _TOKEN = r.json()["access_token"]
        return get_json("https://oauth.reddit.com" + path, params=params,
                        headers={"Authorization": f"bearer {_TOKEN}"})
    try:
        return get_json("https://www.reddit.com" + path + ".json", params=params)
    except requests.HTTPError as e:
        raise RuntimeError("Reddit blocked the anonymous request. Add REDDIT_CLIENT_ID and "
                           "REDDIT_CLIENT_SECRET in altdata/config.py (instructions there).") from e


def search(query, subreddit=None, sort="new", time_filter="year", max_posts=300):
    """
    Search Reddit posts. subreddit=None searches all of Reddit.
    sort: 'new', 'relevance', 'top', 'comments'. time_filter: 'week','month','year','all'.
    """
    path = f"/r/{subreddit}/search" if subreddit else "/search"
    params = {"q": query, "sort": sort, "t": time_filter, "limit": 100, "raw_json": 1}
    if subreddit:
        params["restrict_sr"] = 1
    rows, after = [], None
    while len(rows) < max_posts:
        if after:
            params["after"] = after
        data = _reddit_json(path, params).get("data", {})
        for c in data.get("children", []):
            d = c["data"]
            rows.append({
                "date": dt.datetime.utcfromtimestamp(d["created_utc"]),
                "subreddit": d.get("subreddit"),
                "title": d.get("title"),
                "score": d.get("score"),
                "comments": d.get("num_comments"),
                "text": (d.get("selftext") or "")[:1000],
                "url": "https://www.reddit.com" + d.get("permalink", ""),
            })
        after = data.get("after")
        if not after:
            break
        time.sleep(1.5)   # be polite: Reddit blocks scripts that go too fast
    return pd.DataFrame(rows)


def subreddit_new(subreddit, max_posts=300):
    """The newest posts in a subreddit (no search), e.g. an employee subreddit."""
    rows, after = [], None
    while len(rows) < max_posts:
        params = {"limit": 100, "raw_json": 1}
        if after:
            params["after"] = after
        data = _reddit_json(f"/r/{subreddit}/new", params).get("data", {})
        for c in data.get("children", []):
            d = c["data"]
            rows.append({"date": dt.datetime.utcfromtimestamp(d["created_utc"]), "title": d.get("title"),
                         "score": d.get("score"), "comments": d.get("num_comments"),
                         "text": (d.get("selftext") or "")[:1000],
                         "url": "https://www.reddit.com" + d.get("permalink", "")})
        after = data.get("after")
        if not after:
            break
        time.sleep(1.5)
    return pd.DataFrame(rows)


def mentions_over_time(posts, freq="W"):
    """Number of matching posts per week (freq="ME" monthly) and total engagement."""
    if posts.empty:
        return posts
    g = posts.set_index("date").resample(freq)
    return pd.DataFrame({"posts": g.size(), "total_score": g["score"].sum(),
                         "total_comments": g["comments"].sum()}).reset_index()


# ---------------------------------------------------------------------------
# Arctic Shift: full Reddit history, no key needed
# ---------------------------------------------------------------------------
ARCTIC = "https://arctic-shift.photon-reddit.com/api/posts/search"


def _to_epoch(day):
    """'2024-01-31' -> seconds since 1970 (what Arctic Shift uses for paging)."""
    return int(pd.Timestamp(day, tz="UTC").timestamp())


def arctic_posts(subreddit, start="2023-01-01", end=None, title=None, text=None, max_posts=5000):
    """
    Every post in a subreddit between two dates (oldest first), from the Arctic Shift archive.
      title : only posts whose title contains these words (e.g. "understaffed")
      text  : only posts whose title OR body contains these words
    Text filters are heavier for their servers; if they time out, pull without them and
    filter the table yourself afterwards (see the example in the README).
    """
    after = _to_epoch(start)
    before = _to_epoch(end) if end else int(time.time())
    rows = []
    while len(rows) < max_posts:
        params = {"subreddit": subreddit, "after": after, "before": before, "limit": 100, "sort": "asc",
                  "fields": "id,created_utc,title,selftext,score,num_comments,subreddit"}
        if title:
            params["title"] = title
        if text:
            params["query"] = text
        data = None
        for attempt in range(4):           # their servers are busy sometimes: wait and retry
            try:
                data = get_json(ARCTIC, params=params, timeout=60)
                break
            except Exception as e:
                last = e
                time.sleep(5 * (attempt + 1))
        if data is None:
            print(f"Arctic Shift didn't answer ({last}); returning the {len(rows)} posts pulled so far.")
            break
        batch = data.get("data") or []
        if not batch:
            break
        for d in batch:
            rows.append({
                "date": dt.datetime.utcfromtimestamp(int(d["created_utc"])),
                "subreddit": d.get("subreddit"),
                "title": d.get("title"),
                "score": d.get("score"),
                "comments": d.get("num_comments"),
                "text": (d.get("selftext") or "")[:1000],
                "url": f"https://www.reddit.com/r/{d.get('subreddit')}/comments/{d.get('id')}",
            })
        newest = int(batch[-1]["created_utc"])
        if newest <= after or len(batch) < 100:
            break
        after = newest                      # next page starts after the last post we got
        time.sleep(2)                       # Arctic Shift asks for about one request every 2 s
    return pd.DataFrame(rows)


def arctic_weekly_counts(subreddit, text, kind="posts", start="2026-01-01"):
    """
    How many posts (kind="posts") or comments (kind="comments") in a subreddit mention `text`,
    week by week since `start`, in ONE request (Arctic Shift's "aggregate" endpoint). This is
    how the buzz tracker gets months of history on its first run. Returns a table with
    week (the Monday the week starts) and count. Raises an error if the archive doesn't answer.
    """
    url = ARCTIC.replace("/posts/search", f"/{kind}/search") + "/aggregate"
    params = {"aggregate": "created_utc", "frequency": "week", "subreddit": subreddit,
              "after": start, ("query" if kind == "posts" else "body"): text}
    last = None
    for attempt in range(3):
        try:
            data = get_json(url, params=params, timeout=90).get("data") or []
            rows = []
            for d in data:
                # buckets are labelled in European local time (e.g. 22:00 UTC the day before),
                # so nudge forward a few hours before snapping to the Monday of that week
                ts = pd.Timestamp(d["created_utc"]).tz_localize(None) + pd.Timedelta(hours=6)
                rows.append({"week": (ts - pd.Timedelta(days=ts.weekday())).normalize(), "count": int(d["count"])})
            out = pd.DataFrame(rows, columns=["week", "count"])
            return out.groupby("week", as_index=False)["count"].sum()
        except Exception as e:
            last = e
            time.sleep(6 * (attempt + 1))
    raise RuntimeError(f"Arctic Shift aggregate didn't answer: {last}")


def keyword_share(posts, words, freq="ME"):
    """
    For each month, what % of posts mention each word. Using a SHARE (not a raw count)
    corrects for the subreddit simply getting bigger over time.
    Example: keyword_share(posts, ["understaffed", "hours cut", "slow"])
    """
    if posts.empty:
        return posts
    text = (posts["title"].fillna("") + " " + posts["text"].fillna("")).str.lower()
    df = pd.DataFrame({"date": posts["date"]})
    for w in words:
        df[w] = text.str.contains(w.lower(), regex=False)
    g = df.set_index("date").resample(freq)
    out = pd.DataFrame({"posts": g.size()})
    for w in words:
        out[f"% mentioning '{w}'"] = (g[w].mean() * 100).round(1)
    return out.reset_index()


if __name__ == "__main__":
    q = sys.argv[1] if len(sys.argv) > 1 else "Airbnb fees"
    sub = sys.argv[2] if len(sys.argv) > 2 else None
    posts = search(q, subreddit=sub)
    print(f"{len(posts)} posts found")
    print(mentions_over_time(posts, "ME").to_string(index=False))
    print("\nTop posts by score:")
    print(posts.sort_values("score", ascending=False).head(10)[["date", "subreddit", "score", "title"]].to_string(index=False))
    save(posts, "reddit_" + q.lower().replace(" ", "_")[:40])
