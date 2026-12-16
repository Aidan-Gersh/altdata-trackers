"""
apps.py: app store ratings, reviews and top-chart ranks.

WHY THIS IS USEFUL FOR A PITCH
    For any consumer company with an app, the app IS the storefront. Look for:
      * Chart rank moving (rank 40 -> rank 8 in a category = real download momentum)
      * Rating count growing faster/slower than revenue guidance implies
      * Review text: a sudden spike in 1-star reviews mentioning "price", "subscription",
        "crash", "cancel", or a competitor's name. Read the actual words.
      * Version history: how often they ship (engineering health)

WHERE THE DATA COMES FROM
    Apple: the free iTunes Search API and Apple's public RSS feeds (no login).
    Google Play: the 'google-play-scraper' Python package (optional; pip install google-play-scraper).

HOW TO RUN
    python -m altdata.apps "Airbnb"
"""
import sys

import pandas as pd

from .common import get_json, save


def find_app(name, country="us", limit=5):
    """Search the App Store. Returns app id, name, rating, rating count, last update."""
    data = get_json("https://itunes.apple.com/search",
                    params={"term": name, "entity": "software", "country": country, "limit": limit})
    rows = []
    for a in data.get("results", []):
        rows.append({
            "app_id": a.get("trackId"),
            "name": a.get("trackName"),
            "developer": a.get("sellerName"),
            "rating": a.get("averageUserRating"),
            "rating_count": a.get("userRatingCount"),
            "version": a.get("version"),
            "last_update": a.get("currentVersionReleaseDate"),
            "genre": a.get("primaryGenreName"),
            "genre_id": a.get("primaryGenreId"),
            "price": a.get("price"),
        })
    return pd.DataFrame(rows)


def apple_reviews(app_id, country="us", pages=10):
    """
    Most recent App Store reviews (up to ~500: Apple shows 50 per page, 10 pages max).
    Columns: date, rating (1-5), title, text, app version.
    """
    rows = []
    for page in range(1, pages + 1):
        url = f"https://itunes.apple.com/{country}/rss/customerreviews/page={page}/id={app_id}/sortby=mostrecent/json"
        try:
            feed = get_json(url).get("feed", {})
        except Exception:
            break
        entries = feed.get("entry", [])
        if isinstance(entries, dict):   # Apple returns a dict instead of a list when there's 1 entry
            entries = [entries]
        if not entries:
            break
        for e in entries:
            if "im:rating" not in e:
                continue
            rows.append({
                "date": e.get("updated", {}).get("label"),
                "rating": int(e["im:rating"]["label"]),
                "title": e.get("title", {}).get("label"),
                "text": e.get("content", {}).get("label"),
                "version": e.get("im:version", {}).get("label"),
            })
    df = pd.DataFrame(rows)
    if len(df):
        df["date"] = pd.to_datetime(df["date"], utc=True)
    return df


def review_trend(reviews, freq="W"):
    """Average star rating and number of reviews per week (freq="ME" for monthly)."""
    if reviews.empty:
        return reviews
    g = reviews.set_index("date").resample(freq)["rating"]
    return pd.DataFrame({"avg_rating": g.mean().round(2), "reviews": g.count(),
                         "pct_1_star": reviews.set_index("date").resample(freq)["rating"]
                         .apply(lambda s: round((s == 1).mean() * 100, 1) if len(s) else None)}).reset_index()


def complaint_words(reviews, words=("price", "expensive", "fee", "crash", "bug", "cancel",
                                    "refund", "support", "subscription", "ads", "slow", "scam")):
    """How many reviews mention each complaint word, and their average star rating."""
    out = []
    text = (reviews["title"].fillna("") + " " + reviews["text"].fillna("")).str.lower()
    for w in words:
        m = text.str.contains(w)
        out.append({"word": w, "reviews": int(m.sum()),
                    "avg_rating_when_mentioned": round(reviews.loc[m, "rating"].mean(), 2) if m.any() else None})
    return pd.DataFrame(out).sort_values("reviews", ascending=False)


def apple_top_chart(chart="topfreeapplications", genre_id=None, country="us", limit=200):
    """
    Today's App Store top chart. chart can be 'topfreeapplications', 'toppaidapplications'
    or 'topgrossingapplications'. genre_id narrows to a category (e.g. 6012 Lifestyle,
    6003 Travel, 6015 Finance, 6023 Food & Drink, 6024 Shopping); find_app() shows an app's genre_id.
    Save this daily to build a rank history.
    """
    g = f"/genre={genre_id}" if genre_id else ""
    data = get_json(f"https://itunes.apple.com/{country}/rss/{chart}/limit={limit}{g}/json")
    rows = []
    for i, e in enumerate(data.get("feed", {}).get("entry", []), start=1):
        rows.append({"rank": i, "name": e["im:name"]["label"],
                     "developer": e.get("im:artist", {}).get("label"),
                     "app_id": e["id"]["attributes"]["im:id"]})
    return pd.DataFrame(rows)


def rank_of(app_id, chart="topfreeapplications", genre_id=None, country="us"):
    """Where an app sits on a chart today (None if outside the top 200)."""
    df = apple_top_chart(chart, genre_id, country)
    hit = df[df["app_id"] == str(app_id)]
    return int(hit["rank"].iloc[0]) if len(hit) else None


def google_play(package_id, n_reviews=500):
    """
    Google Play details + newest reviews. package_id is in the Play Store URL,
    e.g. https://play.google.com/store/apps/details?id=com.airbnb.android -> 'com.airbnb.android'.
    Google Play shows install counts ("100,000,000+"), which Apple does not.
    """
    try:
        from google_play_scraper import app as gp_app, reviews as gp_reviews, Sort
    except ImportError:
        raise ImportError("Run:  pip install google-play-scraper")
    info = gp_app(package_id)
    details = pd.DataFrame([{k: info.get(k) for k in
                             ("title", "installs", "realInstalls", "score", "ratings", "reviews", "updated", "version")}])
    revs, _ = gp_reviews(package_id, sort=Sort.NEWEST, count=n_reviews)
    rv = pd.DataFrame([{"date": r["at"], "rating": r["score"], "text": r["content"],
                        "version": r.get("reviewCreatedVersion"), "thumbs_up": r.get("thumbsUpCount")} for r in revs])
    return details, rv


if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else "Airbnb"
    apps = find_app(name)
    print(apps.to_string(index=False))
    if len(apps):
        top = apps.iloc[0]
        revs = apple_reviews(top["app_id"])
        print(f"\nPulled {len(revs)} recent reviews for {top['name']}")
        print(review_trend(revs).tail(8).to_string(index=False))
        print(complaint_words(revs).head(8).to_string(index=False))
        print("\nRank in its category (free):", rank_of(top["app_id"], genre_id=top["genre_id"]))
        save(revs, f"{name.lower().replace(' ', '_')}_app_reviews")
