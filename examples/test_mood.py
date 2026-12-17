"""Offline test for mood_watch.py (no internet): fake history in a temp folder -> report + why box.
Run:  python examples/test_mood.py
"""
import os
import shutil
import sys
import tempfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import mood_watch as mw  # noqa: E402
import why  # noqa: E402


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        raise SystemExit(1)


cfg = mw.load(str(ROOT / "mood.yaml"))
groups = mw.compile_groups(cfg["stress_groups"])
check(set(mw.tag_post("They cut hours again and we're short staffed", groups)) >= {"hours_cut", "understaffed"},
      "stress words: hours cut + short staffed")
check("layoffs" in mw.tag_post("Layoffs announced at our FC", groups), "stress words: Layoffs (plural, capital)")
check(mw.tag_post("I love my store manager", groups) == [], "no false hit on a happy post")
check("union" not in mw.tag_post("reunion party this weekend", groups), "word-start match: 'reunion' is not 'union'")

r, rec, ceo, note = mw.parse_rating_page('<script>{"@type": "EmployerAggregateRating", "ratingValue": "3.4"}</script> 72% Recommend to a friend 81% Approve of CEO')
check((r, rec, ceo) == (3.4, 72, 81), "rating page: JSON rating, recommend, CEO approval")
check(mw.parse_rating_page("<title>Help Us Protect Glassdoor</title>")[0] is None, "bot-check page is skipped")
check(mw.parse_rating_page('{"reviewRating": {"ratingValue": 5}}')[0] is None, "a single review's 5 stars is not the company rating")
check(mw.page_ok("glassdoor", "glassdoor.com/Overview/Working-at-On", "https://www.glassdoor.com/Overview/Working-at-On-EI_IE1234.11,13.htm"),
      "Glassdoor page match")
check(not mw.page_ok("glassdoor", "glassdoor.com/Overview/Working-at-On", "https://www.glassdoor.com/Overview/Working-at-Oneida-EI_IE99.11,17.htm"),
      "Glassdoor look-alike company rejected")
check(mw.page_ok("indeed", "indeed.com/cmp/Insulet", "https://www.indeed.com/cmp/Insulet/reviews?start=20"), "Indeed reviews page match")

tmp = tempfile.mkdtemp()
old = os.getcwd()
os.chdir(tmp)
try:
    os.makedirs(mw.OUT)
    mw.TODAY = pd.Timestamp("2026-12-14")
    days = pd.date_range(mw.TODAY - pd.Timedelta(weeks=30), mw.TODAY)
    rows = []
    for d in days:
        recent = d > mw.TODAY - pd.Timedelta(weeks=4)
        # r/AmazonFC: 30 posts a day; layoff talk jumps from 1 to 6 a day in the last 4 weeks, tone drops
        rows.append({"sub": "AmazonFC", "day": str(d.date()), "posts": 30, "stress_posts": 14 if recent else 8,
                     "tone_sum": (-6 if recent else 0), "tone_n": 30, "layoffs": 6 if recent else 1, "hours_cut": 2,
                     "understaffed": 3, "quitting": 2, "pay": 2, "union": 1, "management": 2, "rto": 0, "quality": 0})
        # r/Costco: steady and fine
        rows.append({"sub": "Costco", "day": str(d.date()), "posts": 20, "stress_posts": 4, "tone_sum": 4, "tone_n": 20,
                     "layoffs": 0, "hours_cut": 1, "understaffed": 1, "quitting": 1, "pay": 1, "union": 0,
                     "management": 0, "rto": 0, "quality": 0})
    pd.DataFrame(rows).to_csv(mw.p("reddit_daily.csv"), index=False)
    pd.DataFrame([{"ticker": "AMZN", "sub": "AmazonFC", "day": "2026-12-10", "title": "Layoffs at our site | again",
                   "topics": "layoffs", "score": 400, "comments": 90, "url": "https://www.reddit.com/r/AmazonFC/comments/abc"}]
                 ).to_csv(mw.p("examples.csv"), index=False)
    pd.DataFrame([
        {"ticker": "SBUX", "site": "glassdoor", "date": "2025-11-20", "timestamp": "20251120000000", "rating": 3.9,
         "recommend_pct": 75, "ceo_approval_pct": 80, "snapshot": "https://web.archive.org/web/20251120/x"},
        {"ticker": "SBUX", "site": "glassdoor", "date": "2026-11-20", "timestamp": "20261120000000", "rating": 3.5,
         "recommend_pct": 61, "ceo_approval_pct": 55, "snapshot": "https://web.archive.org/web/20261120/x"},
        {"ticker": "PODD", "site": "indeed", "date": "2026-10-01", "timestamp": "20261001000000", "rating": 3.8,
         "recommend_pct": "", "ceo_approval_pct": "", "snapshot": "https://web.archive.org/web/20261001/y"},
    ]).to_csv(mw.p("ratings.csv"), index=False)
    revs = []
    for i in range(40):
        d = mw.TODAY - pd.Timedelta(days=i * 2)
        revs.append({"date": d.tz_localize("UTC").isoformat(), "rating": 1 if i < 14 else 3, "title": f"t{i}", "text": "pay cut",
                     "version": "1", "ticker": "UBER", "app_id": "1", "app": "Uber - Driver", "topics": "pay"})
    pd.DataFrame(revs).to_csv(mw.p("app_reviews.csv"), index=False)
    pd.DataFrame([{"ticker": "PODD", "week": "2026-12-07", "mentions": 3, "stress": 1, "tone": 0.1},
                  {"ticker": "PODD", "week": "2026-09-07", "mentions": 2, "stress": 0, "tone": 0.2}]).to_csv(mw.p("mentions_weekly.csv"), index=False)

    md = mw.report(cfg, [{"step": "test", "ok": True, "note": "fake data"}])
    check(md.startswith("# Employee mood tracker: 2026-12-14"), "date on line 1 (digest needs it)")
    sour = md.split("## Mood souring")[1].split("##")[0]
    check("AMZN" in sour and "COST" not in sour, "Amazon flagged souring, Costco not")
    check("layoffs talk" in md and "AMZN" in md.split("## Topic spikes")[1].split("##")[0], "layoff topic spike listed")
    check("Rating fell 3.9 to 3.5" in md, "Glassdoor rating drop line")
    check("Uber - Driver: Worker app reviews 4 wk" in md, "worker app line")
    check("**PODD**" in md.split("## Your watchlist names")[1], "watchlist section shows PODD")
    check("Layoffs at our site / again" in md, "example post title is table-safe")
    box = why.explain("mood", md, why.load_rules(ROOT / "why.yaml"))
    out = why.insert(md, box)
    for t in ("Worker mood souring", "Layoff talk spiking", "Glassdoor or Indeed rating fell", "Worker app reviews turned sour",
              "Mood data on your watchlist names"):
        check(t in out, f"why box has {t!r}")
    print("\n" + out[:2500])
finally:
    os.chdir(old)
    shutil.rmtree(tmp)
print("\nAll mood tests passed.")
