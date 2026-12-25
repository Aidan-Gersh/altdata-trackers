"""
buzz_watch.py: social product buzz tracker (Reddit share of voice + tone, optional video buzz).

What it does, in plain English (runs every Monday on GitHub's free computers):
  1. For each group in buzz.yaml (e.g. "Coconut water and hydration"), it reads every Reddit
     post from LAST WEEK (Monday to Sunday) in the subreddits where those customers talk, from
     the free Arctic Shift archive (no key), and counts how many posts mention each brand.
  2. Optionally (comments: true) it also counts COMMENTS mentioning each brand, using the
     archive's "count per week" feature, which also rebuilds months of history on the first run.
  3. Share of voice = a brand's mentions / all brands' mentions in the same subreddits. Because
     every brand in a group is measured in the same places, a subreddit getting busier lifts
     everyone equally and the SHARE stays fair. Share gains/losses are the signal.
  4. Tone: of the posts that mention a brand, how many use love/bought/"switched to" words vs
     cancel/returned/"switched from" words. Net tone = (positive - negative) / mentions.
  5. Video buzz (OFF: YouTube rules ban keeping the history, see BUZZ.md): new YouTube videos about each
     brand last week and their views. TikTok has no free data feed (see BUZZ.md for why).
  Writes data/buzz/LATEST.md (with a "Why it matters" box from why.yaml) + CSV history.

Run it yourself:  python buzz_watch.py
"""
import os
import re
import sys
import time

import pandas as pd
import requests
import yaml

from altdata import common, reddit

OUT = "data/buzz"
DEADLINE = time.time() + 100 * 60    # stop asking for history counts after this (the public repo's minutes are free)
HARD_STOP = time.time() + 150 * 60   # stop reading subreddits after this, so the report always gets written
_POSTS = {}                          # subreddits already read this run (some are in two groups)


# ----------------------------------------------------------------------------- small helpers
def load(path="buzz.yaml"):
    with open(path) as f:
        return yaml.safe_load(f)


def p(name):
    return os.path.join(OUT, name)


def read(name):
    path = p(name)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return pd.read_csv(path)
    return pd.DataFrame()


def upsert(name, new, keys):
    """Add rows to a CSV, replacing old rows with the same keys (so re-runs don't double count)."""
    old = read(name)
    df = pd.concat([old, new], ignore_index=True) if len(old) else new
    df = df.drop_duplicates(keys, keep="last").sort_values(keys)
    df.to_csv(p(name), index=False)
    return df


def last_full_week(today):
    """The Monday that starts the last COMPLETE Monday-Sunday week before `today`."""
    today = pd.Timestamp(today).normalize()
    this_monday = today - pd.Timedelta(days=today.weekday())
    return this_monday - pd.Timedelta(days=7)


def alias_regex(aliases):
    """One pattern that matches any alias as a whole word, any capitals ('hoka' but not 'hokaido')."""
    parts = [re.escape(a.lower()).replace(r"\ ", r"[\s\-]?") for a in aliases]
    return re.compile(r"(?<![a-z0-9])(?:" + "|".join(parts) + r")(?![a-z0-9])", re.I)


def tone_regex(words):
    return re.compile(r"(?<![a-z])(?:" + "|".join(re.escape(w.lower()) for w in words) + r")(?![a-z])", re.I)


def fmt_pct(x):
    return "n/a" if x is None or pd.isna(x) else f"{x:+.0f}%"


# ----------------------------------------------------------------------------- Reddit
def count_posts(posts, group, pos_re, neg_re):
    """Per brand: posts mentioning it, positive/negative tone counts, and the top posts to quote."""
    text = (posts["title"].fillna("") + " " + posts["text"].fillna("")) if len(posts) else pd.Series(dtype=str)
    rows, quotes = [], []
    for b in group["brands"]:
        rx = alias_regex(b["aliases"])
        hit = text.str.contains(rx) if len(posts) else pd.Series(dtype=bool)
        sub = posts[hit] if len(posts) else posts
        pos = neg = 0
        for t in text[hit] if len(posts) else []:
            # tone only counts words in the sentence(s) that name the brand, not the whole post
            near = " ".join(s for s in re.split(r"(?<=[.!?\n])\s+", t) if rx.search(s)) or t
            pos += bool(pos_re.search(near))
            neg += bool(neg_re.search(near))
        rows.append({"brand": b["brand"], "ticker": b["ticker"], "posts": int(len(sub)), "pos": pos, "neg": neg})
        if len(sub):
            top = sub.assign(heat=sub["score"].fillna(0) + 2 * sub["comments"].fillna(0)).sort_values("heat", ascending=False).head(2)
            for _, r in top.iterrows():
                quotes.append({"brand": b["brand"], "subreddit": r["subreddit"], "title": str(r["title"])[:140],
                               "score": int(r["score"] or 0), "comments": int(r["comments"] or 0), "url": r["url"]})
    return pd.DataFrame(rows), quotes


def source_down(today):
    """The Reddit archive isn't answering: say so plainly, save no numbers, keep the old history."""
    md = (f"# Social product buzz: {today}\n\n**No reading this week: the Reddit archive this tracker reads "
          "(Arctic Shift) is not answering.** Nothing was saved, so past weeks stay correct and no brand shows a "
          "false zero. The tracker tries again every Monday and picks up by itself if the archive returns. "
          "Background: BUZZ.md.\n")
    with open(p("LATEST.md"), "w") as f:
        f.write(md)
    print(md)


def pull_group(group, week, cfg, log, pos_re, neg_re):
    """Last week's posts in each subreddit of the group, counted per brand."""
    start, end = week, week + pd.Timedelta(days=7)
    frames = []
    for sub in group["subreddits"]:
        try:
            key = (sub.lower(), str(start))
            if key not in _POSTS:
                if time.time() > HARD_STOP:
                    log.append({"step": f"r/{sub}", "ok": False, "note": "run took too long; not read this week"})
                    continue
                _POSTS[key] = reddit.arctic_posts(sub, start=start.strftime("%Y-%m-%d"), end=end.strftime("%Y-%m-%d"), max_posts=6000)
                time.sleep(2)
            posts = _POSTS[key]
            print(f"[{time.strftime('%H:%M:%S')}] r/{sub}: {len(posts)} posts", flush=True)
            if posts.empty:
                log.append({"step": f"r/{sub}", "ok": False, "note": "no posts returned (archive lagging or subreddit renamed)"})
                continue
            frames.append(posts)
            log.append({"step": f"r/{sub}", "ok": True, "note": f"{len(posts)} posts"})
        except Exception as e:
            log.append({"step": f"r/{sub}", "ok": False, "note": str(e)[:160]})
    posts = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=["title", "text", "score", "comments", "subreddit", "url"])
    counts, quotes = count_posts(posts, group, pos_re, neg_re)
    counts["sample_posts"] = len(posts)
    return counts, quotes


def archive_counts(group, kind, start, log):
    """Weekly mention counts from the archive's count feature, summed over the group's subreddits."""
    rows = []
    for b in group["brands"]:
        print(f"[{time.strftime('%H:%M:%S')}] {group['name']}: counting {kind} for {b['brand']}", flush=True)
        for sub in group["subreddits"]:
            for alias in b["aliases"][:1]:          # the brand's main name (first alias in buzz.yaml)
                if time.time() > DEADLINE:
                    # a half-finished set would make some brands look tiny, so use none of it
                    log.append({"step": f"{group['name']} {kind} counts", "ok": False,
                                "note": "time budget used up; skipped this week (posts read directly are still counted)"})
                    return None
                try:
                    w = reddit.arctic_weekly_counts(sub, alias, kind=kind, start=start)
                    w["brand"] = b["brand"]
                    rows.append(w)
                except Exception as e:
                    log.append({"step": f"{kind} count r/{sub} '{alias}'", "ok": False, "note": str(e)[:120]})
                time.sleep(1.5)
    return _sum(rows)


def _sum(rows):
    if not rows:
        return pd.DataFrame(columns=["week", "brand", "count"])
    return pd.concat(rows).groupby(["week", "brand"], as_index=False)["count"].sum()


# ----------------------------------------------------------------------------- YouTube (optional)
def youtube_week(brand, aliases, week, key, region):
    """New videos last week whose title or description names the brand, and their total views."""
    start, end = week, week + pd.Timedelta(days=7)
    r = requests.get("https://www.googleapis.com/youtube/v3/search", timeout=30, params={
        "part": "snippet", "q": aliases[0], "type": "video", "maxResults": 50, "order": "viewCount",
        "publishedAfter": start.strftime("%Y-%m-%dT00:00:00Z"), "publishedBefore": end.strftime("%Y-%m-%dT00:00:00Z"),
        "regionCode": region, "relevanceLanguage": "en", "key": key})
    r.raise_for_status()
    rx = alias_regex(aliases)
    items = [i for i in r.json().get("items", [])
             if rx.search((i["snippet"].get("title") or "") + " " + (i["snippet"].get("description") or ""))]
    views = 0
    if items:
        v = requests.get("https://www.googleapis.com/youtube/v3/videos", timeout=30, params={
            "part": "statistics", "id": ",".join(i["id"]["videoId"] for i in items), "key": key})
        v.raise_for_status()
        views = sum(int(x["statistics"].get("viewCount", 0)) for x in v.json().get("items", []))
    top = items[0]["snippet"]["title"][:100] if items else ""
    return {"videos": len(items), "views": views, "top_video": top}


# ----------------------------------------------------------------------------- analysis
def metrics(hist, week, min_mentions):
    """
    For each group/brand: last week's mentions, the 4 weeks before, share of voice now vs then,
    and net tone. hist has one row per week/group/brand with 'mentions' (posts + comments).
    """
    if hist.empty:
        return pd.DataFrame()
    h = hist.copy()
    h["week"] = pd.to_datetime(h["week"])
    # if a group's comment counts are missing THIS week, compare posts with posts (same basis every week)
    cur = h[h["week"] == week]
    no_comments = set(cur[cur["comment_mentions"].isna()]["group"])
    h.loc[h["group"].isin(no_comments), "mentions"] = h.loc[h["group"].isin(no_comments), "posts"]
    tot = h.groupby(["group", "week"])["mentions"].transform("sum")
    h["share"] = (h["mentions"] / tot.where(tot > 0)) * 100
    out = []
    for (g, b), d in h.groupby(["group", "brand"]):
        now = d[d["week"] == week]
        prior = d[(d["week"] < week) & (d["week"] >= week - pd.Timedelta(weeks=4))]
        if now.empty:
            continue
        n = now.iloc[0]
        avg4 = prior["mentions"].mean() if len(prior) else None
        sh4 = prior["share"].mean() if len(prior) else None
        posts = n.get("posts", 0) or 0
        tone = ((n["pos"] - n["neg"]) / posts * 100) if posts and pd.notna(n.get("pos")) else None
        prior_tone = None
        pt = prior[prior["pos"].notna()]          # only weeks where the post text was read
        if len(pt) and pt["posts"].fillna(0).sum() >= 5:
            prior_tone = (pt["pos"].sum() - pt["neg"].sum()) / pt["posts"].sum() * 100
        out.append({"group": g, "brand": b, "ticker": n["ticker"], "mentions": int(n["mentions"]),
                    "posts": int(posts), "comments": int(n["comment_mentions"]) if pd.notna(n.get("comment_mentions")) else None,
                    "avg4": avg4, "vs4": (n["mentions"] / avg4 - 1) * 100 if avg4 else None,
                    "share": n["share"], "share4": sh4,
                    "share_chg": (n["share"] - sh4) if sh4 is not None and pd.notna(n["share"]) else None,
                    "tone": tone, "prior_tone": prior_tone,
                    "neg_share": (n["neg"] / posts * 100) if tone is not None else None,
                    "weeks": int(len(d[d["week"] <= week])), "big": n["mentions"] >= min_mentions or (avg4 or 0) >= min_mentions})
    return pd.DataFrame(out)


def movers(m):
    """The bullet lines that why.yaml explains. Only brands with enough mentions to mean anything."""
    L = []
    if m.empty:
        return L
    big = m[m["big"]]
    for _, r in big.sort_values("share_chg", ascending=False).iterrows():
        if r["share_chg"] is not None and pd.notna(r["share_chg"]) and r["share_chg"] >= 3:
            L.append(f"- SHARE GAIN: **{r['brand']}** ({r['ticker']}) share of voice {r['share']:.0f}% vs {r['share4']:.0f}% "
                     f"4-week average (+{r['share_chg']:.0f} pts) in {r['group']}")
    for _, r in big.sort_values("share_chg").iterrows():
        if r["share_chg"] is not None and pd.notna(r["share_chg"]) and r["share_chg"] <= -3:
            L.append(f"- SHARE LOSS: **{r['brand']}** ({r['ticker']}) share of voice {r['share']:.0f}% vs {r['share4']:.0f}% "
                     f"4-week average ({r['share_chg']:.0f} pts) in {r['group']}")
    for _, r in big.iterrows():
        if r["vs4"] is not None and pd.notna(r["vs4"]) and r["vs4"] >= 100 and r["mentions"] >= 15:
            L.append(f"- SPIKE: **{r['brand']}** ({r['ticker']}) {r['mentions']} mentions, {r['mentions'] / r['avg4']:.1f}x "
                     f"the 4-week average, in {r['group']}")
    for _, r in big.iterrows():
        if r["posts"] >= 5 and r["tone"] is not None and pd.notna(r["tone"]):
            if r["tone"] <= -20:
                L.append(f"- TONE SOUR: **{r['brand']}** ({r['ticker']}) net tone {r['tone']:+.0f} "
                         f"(negative words in {r['neg_share']:.0f}% of {r['posts']} posts) in {r['group']}")
            elif r["prior_tone"] is not None and pd.notna(r["prior_tone"]) and r["tone"] - r["prior_tone"] <= -25:
                L.append(f"- TONE TURNED: **{r['brand']}** ({r['ticker']}) net tone {r['tone']:+.0f} vs {r['prior_tone']:+.0f} "
                         f"the 4 weeks before, in {r['group']}")
    return L


def video_lines(vid, week):
    if vid.empty:
        return []
    v = vid.copy()
    v["week"] = pd.to_datetime(v["week"])
    L = []
    for (g, b), d in v.groupby(["group", "brand"]):
        now = d[d["week"] == week]
        prior = d[(d["week"] < week) & (d["week"] >= week - pd.Timedelta(weeks=4))]
        if now.empty:
            continue
        n = now.iloc[0]
        s = f"- **{b}** ({n['ticker']}): {int(n['videos'])} new videos, {int(n['views']):,} views"
        if len(prior) and prior["views"].mean() > 0:
            ch = (n["views"] / prior["views"].mean() - 1) * 100
            s += f" ({fmt_pct(ch)} vs 4-week average)"
            if ch >= 150 and n["views"] >= 200_000:
                s = s.replace("- **", "- VIDEO SURGE: **", 1)
        if isinstance(n.get("top_video"), str) and n["top_video"]:
            s += f"; most viewed: \"{n['top_video']}\""
        L.append(s)
    return L


# ----------------------------------------------------------------------------- report
def report(cfg, week, today, log, quotes, yt_note):
    hist = read("buzz_weekly.csv")
    m = metrics(hist, week, cfg.get("min_mentions", 8))
    wk = f"{week:%b %d}-{week + pd.Timedelta(days=6):%b %d, %Y}"
    L = [f"# Social product buzz: {today}\n",
         f"How much each brand was talked about on Reddit in the week of {wk}, next to its rivals in the SAME "
         "subreddits (share of voice), plus the tone of those mentions. "
         "Share of voice is the number to watch: it is fair across brands, and it moves before sales do "
         "for consumer products people talk about."]

    L.append("\n## Movers this week\n")
    mv = movers(m)
    hw = int(m["weeks"].max()) if len(m) else 0
    if mv:
        L += mv
    elif hw < 2:
        L.append(f"- History is being built ({hw} week(s) saved). Share-of-voice moves need at least 2 weeks.")
    else:
        L.append("- No brand gained or lost 3+ points of share, spiked, or soured this week.")

    for g in cfg["groups"]:
        d = m[m["group"] == g["name"]] if len(m) else pd.DataFrame()
        L.append(f"\n## {g['name']} (your {g.get('thesis', '')} lens)\n")
        L.append(f"Subreddits: {', '.join('r/' + s for s in g['subreddits'])}. "
                 f"Counting posts{' + comments' if g.get('comments') else ''}.\n")
        if d.empty:
            L.append("- No data this week (see run status).")
            continue
        L.append("| Brand | Ticker | Mentions | vs 4-wk avg | Share of voice | Share change (pts) | Net tone |")
        L.append("|---|---|---|---|---|---|---|")
        for _, r in d.sort_values("mentions", ascending=False).iterrows():
            share = "n/a" if pd.isna(r["share"]) else f"{r['share']:.0f}%"
            chg = "n/a" if r["share_chg"] is None or pd.isna(r["share_chg"]) else f"{r['share_chg']:+.1f}"
            tone = "n/a" if r["tone"] is None or pd.isna(r["tone"]) else f"{r['tone']:+.0f}"
            L.append(f"| {r['brand']} | {r['ticker']} | {r['mentions']} | {fmt_pct(r['vs4'])} | {share} | {chg} | {tone} |")
        q = [x for x in quotes if x["brand"] in set(d["brand"])]
        if q:
            L.append("\nMost-discussed posts (read these for the WHY):")
            for x in sorted(q, key=lambda x: -(x["score"] + 2 * x["comments"]))[:5]:
                L.append(f"- {x['brand']}: [{x['title']}]({x['url']}) (r/{x['subreddit']}, {x['score']} upvotes, {x['comments']} comments)")

    L.append("\n## Short-video buzz (YouTube; stand-in for TikTok)\n")
    vl = video_lines(read("video_weekly.csv"), week)
    L += vl or [f"- {yt_note}"]

    bad = [l for l in log if not l["ok"]]
    L.append("\n## Run status\n")
    L.append(f"{len(log) - len(bad)} steps worked, {len(bad)} failed."
             + "".join(f"\n- FAILED {b['step']}: {b['note']}" for b in bad[:25])
             + (f"\n- ...and {len(bad) - 25} more" if len(bad) > 25 else ""))
    L.append("\nHow to read it: mentions are Reddit posts (and comments where noted) naming the brand. Net tone runs "
             "from -100 (every mention negative) to +100. Tiny brands (under "
             f"{cfg.get('min_mentions', 8)} mentions a week) are shown but never flagged as movers.")
    L.append("\nSources: Arctic Shift Reddit archive (free, no key). "
             "CSV history in data/buzz/ (buzz_weekly.csv, video_weekly.csv, quotes.csv). Guide: BUZZ.md.")
    return "\n".join(L) + "\n"


def main():
    cfg = load()
    os.makedirs(OUT, exist_ok=True)
    today = common.today()
    week = last_full_week(today)
    pos_re, neg_re = tone_regex(cfg["tone"]["positive"]), tone_regex(cfg["tone"]["negative"])
    log, quotes, rows = [], [], []
    first_run = read("buzz_weekly.csv").empty
    back_start = (week - pd.Timedelta(weeks=cfg.get("backfill_weeks", 16))).strftime("%Y-%m-%d")

    for g in cfg["groups"]:
        counts, q = pull_group(g, week, cfg, log, pos_re, neg_re)
        if not counts["sample_posts"].iloc[0]:
            # Nothing at all came back: that means "couldn't look", not "nobody talked". Save no zeros.
            log.append({"step": g["name"], "ok": False, "note": "no subreddit answered; nothing saved for this group"})
            if not rows and g is not cfg["groups"][0]:     # the first two groups (12 subreddits) all silent
                return source_down(today)
            continue
        quotes += q
        counts["group"], counts["week"] = g["name"], week.strftime("%Y-%m-%d")
        counts["comment_mentions"] = 0
        # comments (and, on the first run, past weeks) from the archive's weekly counts
        need_hist = first_run or g.get("comments")
        if need_hist:
            start = back_start if first_run else (week - pd.Timedelta(weeks=1)).strftime("%Y-%m-%d")
            past = []
            comments_ok = False
            for kind in (["posts"] if first_run else []) + (["comments"] if g.get("comments") else []):
                w = archive_counts(g, kind, start, log)
                if w is None or w.empty:
                    continue
                comments_ok = comments_ok or kind == "comments"
                w["kind"] = kind
                past.append(w)
            past = pd.concat(past) if past else pd.DataFrame(columns=["week", "brand", "count", "kind"])
            # sanity check: the count feature must roughly agree with the posts we counted ourselves,
            # otherwise it is lagging and we don't trust it (better no history than wrong history)
            pw = past[(past["kind"] == "posts") & (pd.to_datetime(past["week"]) == week)]["count"].sum()
            ours = counts["posts"].sum()
            trust = (not first_run) or ours < 10 or (0.4 * ours <= pw <= 2.5 * ours)
            if first_run and not trust:
                log.append({"step": f"{g['name']} history", "ok": False,
                            "note": f"archive count feature says {pw} posts vs {ours} counted directly; history starts this week instead"})
            if g.get("comments") and not (trust and comments_ok):
                counts["comment_mentions"] = float("nan")     # unknown this week; shares fall back to posts
            if trust and len(past):
                cm = past[(past["kind"] == "comments") & (pd.to_datetime(past["week"]) == week)].set_index("brand")["count"]
                counts["comment_mentions"] = counts["brand"].map(cm).fillna(0).astype(int)
                if first_run:
                    tick = {b["brand"]: b["ticker"] for b in g["brands"]}
                    old = past[pd.to_datetime(past["week"]) < week].pivot_table(index=["week", "brand"], columns="kind",
                                                                                values="count", aggfunc="sum").reset_index()
                    if len(old):
                        old["posts"] = old.get("posts", 0)
                        old["comment_mentions"] = old.get("comments", 0) if g.get("comments") else 0
                        old = old.fillna(0)
                        old["mentions"] = old["posts"] + old["comment_mentions"]
                        old["ticker"] = old["brand"].map(tick)
                        old["group"] = g["name"]
                        old["week"] = pd.to_datetime(old["week"]).dt.strftime("%Y-%m-%d")
                        old["pos"] = old["neg"] = float("nan")   # tone needs the post text, so only from now on
                        old["source"] = "archive count (backfill)"
                        rows.append(old[["week", "group", "brand", "ticker", "posts", "comment_mentions",
                                         "mentions", "pos", "neg", "source"]])
                        log.append({"step": f"{g['name']} history", "ok": True, "note": f"rebuilt {old['week'].nunique()} past weeks"})
        counts["mentions"] = counts["posts"] + counts["comment_mentions"].fillna(0)
        counts["source"] = "posts read directly" + (" + archive comment count" if g.get("comments") else "")
        rows.append(counts[["week", "group", "brand", "ticker", "posts", "comment_mentions", "mentions", "pos", "neg", "source"]])
    if not rows:
        return source_down(today)

    upsert("buzz_weekly.csv", pd.concat(rows, ignore_index=True), ["week", "group", "brand"])
    if quotes:
        qd = pd.DataFrame(quotes)
        qd["week"] = week.strftime("%Y-%m-%d")
        upsert("quotes.csv", qd, ["week", "brand", "url"])

    # optional video buzz
    key, yt = os.environ.get("YOUTUBE_API_KEY", ""), cfg.get("youtube") or {}
    yt_note = ("Off on purpose: YouTube's API rules don't allow keeping a weekly history of its numbers (see BUZZ.md). "
               "TikTok has no free data feed for this either." if not yt.get("enabled", True) else
               "Not set up yet: add the free YOUTUBE_API_KEY secret (3 minutes, steps in BUZZ.md) to count new videos "
               "and views per brand each week. TikTok itself has no free data feed for this.")
    if key and yt.get("enabled", True):
        vrows = []
        for g in cfg["groups"]:
            for b in g["brands"]:
                try:
                    v = youtube_week(b["brand"], b["aliases"], week, key, yt.get("region", "US"))
                    vrows.append({"week": week.strftime("%Y-%m-%d"), "group": g["name"], "brand": b["brand"], "ticker": b["ticker"], **v})
                except Exception as e:
                    log.append({"step": f"YouTube {b['brand']}", "ok": False, "note": str(e)[:120]})
        if vrows:
            upsert("video_weekly.csv", pd.DataFrame(vrows), ["week", "group", "brand"])
            log.append({"step": "YouTube", "ok": True, "note": f"{len(vrows)} brands"})
        yt_note = "YouTube didn't answer this week (see run status)."

    md = report(cfg, week, today, log, quotes, yt_note)
    with open(p("LATEST.md"), "w") as f:
        f.write(md)
    try:   # add the "why it matters" box now (hq.yml also does it after every run)
        import why
        md = why.insert(md, why.explain("buzz", md, why.load_rules()))
        with open(p("LATEST.md"), "w") as f:
            f.write(md)
    except Exception as e:
        print("why box skipped:", e)
    print(md)
    if not any(l["ok"] for l in log):
        sys.exit(1)


if __name__ == "__main__":
    main()
