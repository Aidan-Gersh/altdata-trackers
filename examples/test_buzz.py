"""Offline test for buzz_watch.py (no internet): fake Reddit archive -> two weekly runs -> report + why box.
Run:  python examples/test_buzz.py
"""
import os
import shutil
import sys
import tempfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import buzz_watch as bw  # noqa: E402
import why  # noqa: E402
from altdata import common, reddit  # noqa: E402


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        raise SystemExit(1)


rx = bw.alias_regex(["on running", "hoka"])
check(bool(rx.search("Love my On Running shoes")) and bool(rx.search("hoka clifton")), "alias regex matches brand words")
check(not rx.search("hokaido trip") and not rx.search("on runningboards"), "alias regex ignores look-alikes")
check(bw.last_full_week("2026-12-21") == pd.Timestamp("2026-12-14"), "Monday run -> last full Mon-Sun week")
check(bw.last_full_week("2026-12-16") == pd.Timestamp("2026-12-07"), "midweek run -> last complete week")

cfg = bw.load(str(ROOT / "buzz.yaml"))
STATE = {"week": 0}


def fake_posts(sub, start=None, end=None, max_posts=0, **kw):
    """Week 0: Vita Coco 10 posts, Harmless 10. Week 1: Vita Coco 30 (half complaining), Harmless 10."""
    rows = []
    vc = 10 if STATE["week"] == 0 else 30
    if sub == "Costco":
        for i in range(vc):
            txt = "the vita coco price increase is overpriced" if (STATE["week"] == 1 and i % 2) else "I love vita coco"
            rows.append({"date": pd.Timestamp(start), "subreddit": sub, "title": f"post {i}", "score": i, "comments": 1,
                         "text": txt, "url": f"https://reddit.com/r/{sub}/{STATE['week']}/{i}"})
        for i in range(10):
            rows.append({"date": pd.Timestamp(start), "subreddit": sub, "title": "Harmless Harvest pink?", "score": 1,
                         "comments": 0, "text": "", "url": f"https://reddit.com/r/{sub}/h{STATE['week']}/{i}"})
    if sub == "running":
        for i in range(20):
            rows.append({"date": pd.Timestamp(start), "subreddit": sub, "title": "hoka vs on running", "score": 2,
                         "comments": 3, "text": "switched to hoka", "url": f"https://reddit.com/r/run/{STATE['week']}/{i}"})
    return pd.DataFrame(rows)


def fake_counts(sub, text, kind="posts", start=None):
    # archive agrees with direct counts; 6 past weeks of flat history
    weeks = pd.date_range(pd.Timestamp(start), periods=18, freq="W-MON")
    base = {"vita coco": 10, "harmless harvest": 10, "hoka": 20, "on running": 20}.get(text, 0)
    if (sub == "Costco") != (text in ("vita coco", "harmless harvest")) or sub not in ("Costco", "running"):
        base = 0
    return pd.DataFrame({"week": weeks, "count": [base] * len(weeks)})


reddit.arctic_posts = fake_posts
reddit.arctic_weekly_counts = fake_counts
bw.time.sleep = lambda s: None

tmp = tempfile.mkdtemp()
cwd = os.getcwd()
shutil.copy(ROOT / "buzz.yaml", tmp)
os.chdir(tmp)
os.environ.pop("YOUTUBE_API_KEY", None)
try:
    common.today = lambda: pd.Timestamp("2026-12-14").date()
    bw.main()
    h = pd.read_csv("data/buzz/buzz_weekly.csv")
    check(h["week"].nunique() > 5, f"first run rebuilt history ({h['week'].nunique()} weeks)")
    w0 = h[(h["week"] == "2026-12-07") & (h["brand"] == "Vita Coco")].iloc[0]
    check(w0["posts"] == 10, "direct post count for Vita Coco = 10")

    STATE["week"] = 1
    common.today = lambda: pd.Timestamp("2026-12-21").date()
    bw.main()
    md = open("data/buzz/LATEST.md").read()
    check("SHARE GAIN: **Vita Coco** (COCO)" in md, "Vita Coco flagged as share gainer")
    check("SHARE LOSS: **Harmless Harvest**" in md, "Harmless Harvest flagged as share loser")
    check("SPIKE: **Vita Coco**" in md, "Vita Coco mention spike flagged")
    check("TONE TURNED: **Vita Coco** (COCO) net tone +0 vs +100" in md, "Vita Coco tone turn flagged (from all-love to half complaints)")
    check("Why it matters" in md or "why it matters" in md.lower(), "why box inserted")
    box = why.explain("buzz", md, why.load_rules(ROOT / "why.yaml"))
    # thesis notes live only in the private repo's why.yaml, so here just check the public explanation
    check("lost 17 points" in box, "why box explains the COCO share move")
    check("Off on purpose" in md, "report says the YouTube part is off and why")

    # third week: the time budget runs out before comment counts -> posts-only basis, no crash, no fake drop
    STATE["week"] = 0
    bw.DEADLINE = 0
    common.today = lambda: pd.Timestamp("2026-12-28").date()
    bw.main()
    md3 = open("data/buzz/LATEST.md").read()
    h = pd.read_csv("data/buzz/buzz_weekly.csv")
    r = h[(h["week"] == "2026-12-21") & (h["brand"] == "Vita Coco")].iloc[0]
    check(pd.isna(r["comment_mentions"]) and r["mentions"] == 10, "out of time: comments marked unknown, posts still counted")
    check("time budget used up" in md3, "run status says the time budget ran out")

    # the archive goes down: no zeros saved, plain message, no crash
    before = open("data/buzz/buzz_weekly.csv").read()
    bw._POSTS.clear()
    bw.reddit.arctic_posts = lambda *a, **k: pd.DataFrame()
    common.today = lambda: pd.Timestamp("2027-01-04").date()
    bw.main()
    check(open("data/buzz/buzz_weekly.csv").read() == before, "archive down: history untouched, no false zeros")
    check("not answering" in open("data/buzz/LATEST.md").read(), "archive down: report says so")
    print("\n" + md[:3000])
finally:
    os.chdir(cwd)
    shutil.rmtree(tmp)
print("\nAll buzz tests passed.")
