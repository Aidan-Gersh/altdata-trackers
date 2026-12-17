"""
mood_watch.py: employee mood tracker (do the people who work there sound worse than usual?).

Why: morale breaks before execution does. Understaffed stores, hours cuts, layoff rumors and
quitting waves show up in what workers write weeks before they show up as missed deliveries,
lower same-store sales or a guidance cut. Academic evidence: firms whose Glassdoor ratings
improve beat firms whose ratings fall (Green, Huang, Wen & Zhou, Journal of Financial
Economics 2019), mostly around the next earnings report.

What it does, in plain English (every Monday on GitHub's free computers, no Claude credits):
  1. REDDIT. For each company's worker subreddits (r/AmazonFC, r/starbucksbaristas...) it
     reads every post from the Arctic Shift archive (free, no key) and saves, per day: number
     of posts, how many mention each stress topic in mood.yaml (layoffs, hours cut,
     understaffed, quitting, pay, union, management, return to office, quality), and the
     average TONE of the posts (VADER score, -1 = angry, +1 = happy). Only counts are kept,
     plus a handful of example post titles, so the repo stays small.
     It also saves weekly post counts back to 2023 (one cheap request per subreddit).
  2. MENTIONS. For companies too small for their own subreddit (Insulet, Samsung Biologics)
     it counts posts naming them in career subs (r/biotech, r/medicaldevices).
  3. RATINGS. Glassdoor and Indeed star ratings, read ONLY from the Internet Archive's saved
     copies (their own terms forbid bots, so the tracker never visits them). One page per
     quarter back to 2019, a few dozen per run, so the history fills in over a few Mondays.
  4. WORKER APPS. App Store reviews of the apps staff and gig workers use (Amazon A to Z,
     Me@Walmart, Uber Driver): average stars and one-star share, latest 4 weeks vs before.
  Then it compares each company's last 4 weeks with its own previous 26 weeks and writes
  data/mood/LATEST.md (with a "why it matters" box from why.yaml) + CSV history.

Run it yourself:  python mood_watch.py
                  python mood_watch.py --skip-wayback --skip-apps     (faster)
"""
import datetime as dt
import os
import re
import sys
import time

import pandas as pd
import yaml

from altdata import apps, common

OUT = "data/mood"
ARCTIC = "https://arctic-shift.photon-reddit.com/api/posts/search"
TODAY = pd.Timestamp(dt.datetime.utcnow().date())

try:                                     # VADER: a free, standard tone scorer for short social posts
    from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
    _VADER = SentimentIntensityAnalyzer()
except Exception:                        # still runs without it (tone columns stay blank)
    _VADER = None


# ----------------------------------------------------------------------------- small helpers
def load(path="mood.yaml"):
    with open(path) as f:
        return yaml.safe_load(f)


def p(name):
    return os.path.join(OUT, name)


def read(name, **kw):
    path = p(name)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return pd.read_csv(path, **kw)
    return pd.DataFrame()


def upsert(name, new, keys):
    """Add rows to a CSV, replacing any old row with the same keys (re-runs don't duplicate)."""
    old = read(name, dtype=str, keep_default_na=False)
    new = new.astype(object).where(new.notna(), "").astype(str).replace({"nan": "", "None": ""})
    df = pd.concat([old, new], ignore_index=True) if len(old) else new
    df = df.drop_duplicates(keys, keep="last").sort_values(keys)
    df.to_csv(p(name), index=False)
    return df


def epoch(ts):
    return int(pd.Timestamp(ts).tz_localize("UTC").timestamp()) if pd.Timestamp(ts).tzinfo is None \
        else int(pd.Timestamp(ts).timestamp())


def tone(text):
    if _VADER is None or not text:
        return None
    return _VADER.polarity_scores(text[:1500])["compound"]


def compile_groups(groups):
    """Each stress group -> one regex. A word matches at the start of a word, any case."""
    out = {}
    for g, words in (groups or {}).items():
        alts = "|".join(re.escape(w.lower()).replace(r"\ ", r"\s+") for w in words)
        out[g] = re.compile(rf"(?<![a-z0-9])(?:{alts})", re.I)
    return out


def tag_post(text, groups):
    return [g for g, rx in groups.items() if rx.search(text or "")]


def fmt_pct(x, plus=False):
    if x is None or pd.isna(x):
        return "n/a"
    return f"{x:+.0f}%" if plus else f"{x:.0f}%"


def fmt_pts(x):
    return "n/a" if x is None or pd.isna(x) else f"{x:+.1f} pts"


def fmt_tone(x, plus=False):
    if x is None or pd.isna(x):
        return "n/a"
    return f"{x:+.2f}" if plus else f"{x:.2f}"


class Budget:
    """Counts Arctic Shift requests so one run stays polite (about one request every 2 s),
    and stops the Reddit part after a time limit so the whole run fits in GitHub's job limit."""
    def __init__(self, n, minutes=40):
        self.left = n
        self.deadline = time.time() + minutes * 60

    def take(self):
        if self.left <= 0 or time.time() > self.deadline:
            return False
        self.left -= 1
        return True


def arctic(params, budget, path=ARCTIC):
    if not budget.take():
        raise RuntimeError("request budget for this run used up")
    last = None
    for attempt in range(2):
        try:
            data = common.get_json(path, params=params, timeout=45, tries=1)
            time.sleep(1.5)
            return data
        except Exception as e:
            last = e
            time.sleep(5)
    raise last


# ----------------------------------------------------------------------------- 1. Reddit
def fetch_range(sub, start, end, budget, cap, desc=False, query=None):
    """Posts in a subreddit between two times (oldest first unless desc). Returns (rows, complete)."""
    rows, after, before = [], epoch(start), epoch(end)
    while len(rows) < cap:
        params = {"subreddit": sub, "after": after, "before": before, "limit": 100,
                  "sort": "desc" if desc else "asc",
                  "fields": "id,created_utc,title,selftext,score,num_comments,link_flair_text"}
        if query:
            params["query"] = query
        try:
            batch = (arctic(params, budget) or {}).get("data") or []
        except Exception as e:
            return rows, False, str(e)[:90]
        rows += batch
        if len(batch) < 100:
            return rows, True, ""
        edge = int(batch[-1]["created_utc"])
        if desc:
            if edge >= before:
                return rows, True, ""
            before = edge
        else:
            if edge <= after:
                return rows, True, ""
            after = edge
    return rows, False, "post cap for this run reached"


def daily_counts(sub, raw, groups):
    """Raw posts -> one row per day: posts, stress posts, posts per topic, tone sum."""
    if not raw:
        return pd.DataFrame(), pd.DataFrame()
    recs = []
    for d in raw:
        text = f"{d.get('title') or ''} {d.get('selftext') or ''}"
        if (d.get("selftext") or "") in ("[removed]", "[deleted]"):
            text = d.get("title") or ""
        hits = tag_post(text, groups)
        recs.append({"day": dt.datetime.utcfromtimestamp(int(d["created_utc"])).date(), "hits": hits,
                     "tone": tone(text), "title": (d.get("title") or "")[:140], "score": d.get("score") or 0,
                     "comments": d.get("num_comments") or 0,
                     "url": f"https://www.reddit.com/r/{sub}/comments/{d.get('id')}"})
    df = pd.DataFrame(recs).drop_duplicates("url")
    rows = []
    for day, g in df.groupby("day"):
        r = {"sub": sub, "day": str(day), "posts": len(g), "stress_posts": int((g["hits"].str.len() > 0).sum()),
             "tone_sum": round(g["tone"].dropna().sum(), 3), "tone_n": int(g["tone"].notna().sum())}
        for grp in groups:
            r[grp] = int(g["hits"].apply(lambda h: grp in h).sum())
        rows.append(r)
    return pd.DataFrame(rows), df


def pull_reddit(cfg, groups, log):
    ac = cfg.get("arctic") or {}
    budget = Budget(int(ac.get("max_requests_per_run", 600)), float(ac.get("max_minutes", 40)))
    cap = int(ac.get("max_posts_per_sub_per_run", 6000))
    target_start = TODAY - pd.Timedelta(weeks=int(ac.get("backfill_weeks", 52)))
    first = TODAY - pd.Timedelta(weeks=int(ac.get("first_pull_weeks", 12)))
    state = read("arctic_state.csv", dtype=str, keep_default_na=False)   # blanks stay "" (not NaN)
    st = {r["sub"]: r for _, r in state.iterrows()} if len(state) else {}
    subs = [(c["ticker"], s) for c in cfg["companies"] for s in (c.get("reddit") or [])]
    new_state, examples = [], []

    # weekly post counts back to 2023 (one request per subreddit, no text needed). Arctic Shift's
    # count endpoint often times out (checked Dec 2026), so stop trying after the first failure.
    vol, vol_fail = [], ""
    for t, sub in subs:
        if vol_fail:
            break
        try:
            data = common.get_json(ARCTIC + "/aggregate", timeout=60, tries=1,
                                   params={"subreddit": sub, "aggregate": "created_utc", "frequency": "week",
                                           "after": "2023-01-01"})
            budget.take()
            time.sleep(1.5)
            for x in (data or {}).get("data") or []:
                when = x.get("created_utc") or x.get("date") or x.get("key")
                cnt = x.get("count") or x.get("doc_count")
                if when is not None and cnt is not None:
                    w = pd.to_datetime(when, unit="s" if str(when).isdigit() else None, utc=True)
                    vol.append({"sub": sub, "week": str(w.date()), "posts": int(cnt)})
        except Exception as e:
            vol_fail = str(e)[:80]
    if vol:
        upsert("reddit_weekly_volume.csv", pd.DataFrame(vol), ["sub", "week"])
    log.append({"step": "Reddit weekly volume since 2023 (Arctic Shift aggregate)", "ok": True,
                "note": f"{len(set(v['sub'] for v in vol))} of {len(subs)} subreddits"
                        + (f"; count endpoint unavailable ({vol_fail}), daily history below is used instead" if vol_fail else "")})

    # post-level counts: newest posts first (forward), then older history with what's left
    got_subs, empty_subs, notes, later = 0, [], [], []
    for t, sub in subs:
        s = st.get(sub)
        newest = pd.Timestamp(s["newest_day"]) if s is not None and s.get("newest_day") else None
        oldest = pd.Timestamp(s["oldest_day"]) if s is not None and s.get("oldest_day") else None
        if newest is None:
            # first time: read newest posts first (now back to `first`), so the latest weeks exist
            # even if the run stops early
            raw, complete, why = fetch_range(sub, first, pd.Timestamp.utcnow().tz_localize(None), budget, cap, desc=True)
            daily, posts = daily_counts(sub, raw, groups)
            if len(daily):
                daily = daily.sort_values("day")
                if not complete:                    # the oldest day fetched is partial
                    daily = daily.iloc[1:]
                    posts = posts[posts["day"].astype(str) >= daily["day"].min()] if len(daily) else posts.iloc[0:0]
        else:
            raw, complete, why = fetch_range(sub, newest, pd.Timestamp.utcnow().tz_localize(None), budget, cap)
            daily, posts = daily_counts(sub, raw, groups)
            if not complete and len(daily):            # stopped mid-way: the last day is partial
                daily = daily.iloc[:-1]
                posts = posts[posts["day"].astype(str) <= daily["day"].max()] if len(daily) else posts.iloc[0:0]
        if len(daily):
            upsert("reddit_daily.csv", daily, ["sub", "day"])
            if newest is None:
                oldest = pd.Timestamp(daily["day"].min())
            newest = pd.Timestamp(daily["day"].max()) if newest is None or complete else max(newest, pd.Timestamp(daily["day"].max()))
            oldest = oldest if oldest is not None else pd.Timestamp(daily["day"].min())
            got_subs += 1
        elif not raw:
            empty_subs.append(sub)
        if why:
            notes.append(f"r/{sub}: {why}")
        if len(posts):
            posts = posts[pd.to_datetime(posts["day"]) > TODAY - pd.Timedelta(days=28)]
            posts = posts[posts["hits"].str.len() > 0].sort_values(["score", "comments"], ascending=False).head(8)
            for _, x in posts.iterrows():
                examples.append({"ticker": t, "sub": sub, "day": str(x["day"]), "title": x["title"], "topics": ",".join(x["hits"]),
                                 "score": x["score"], "comments": x["comments"], "url": x["url"]})
        later.append((t, sub))
        row = {"sub": sub, "newest_day": "" if newest is None else str(newest.date()),
               "oldest_day": "" if oldest is None else str(oldest.date())}
        new_state.append(row)
        upsert("arctic_state.csv", pd.DataFrame([row]), ["sub"])   # saved after every subreddit
    # second pass: older history for every subreddit, newest-first, with whatever budget is left
    cur = read("arctic_state.csv", dtype=str, keep_default_na=False)
    cur = {r["sub"]: r for _, r in cur.iterrows()} if len(cur) else {}
    for t, sub in later:
        if budget.left <= 20 or time.time() > budget.deadline:
            break
        s = cur.get(sub)
        if s is None or not s.get("oldest_day"):
            continue
        oldest = pd.Timestamp(s["oldest_day"])
        if oldest <= target_start:
            continue
        raw2, complete2, why2 = fetch_range(sub, target_start, oldest, budget, cap, desc=True)
        d2, _ = daily_counts(sub, raw2, groups)
        if len(d2):
            d2 = d2.sort_values("day")
            if not complete2:                   # the oldest day fetched is partial: drop it
                d2 = d2.iloc[1:]
            if len(d2):
                upsert("reddit_daily.csv", d2, ["sub", "day"])
                oldest = pd.Timestamp(d2["day"].min())
        if complete2:
            oldest = min(oldest, target_start)
        upsert("arctic_state.csv", pd.DataFrame([{"sub": sub, "newest_day": s.get("newest_day", ""),
                                                  "oldest_day": str(oldest.date())}]), ["sub"])
    if examples:
        ex = upsert("examples.csv", pd.DataFrame(examples), ["url"])
        ex = ex[pd.to_datetime(ex["day"]) > TODAY - pd.Timedelta(days=60)]
        ex.to_csv(p("examples.csv"), index=False)
    log.append({"step": "Reddit posts scored (Arctic Shift)", "ok": got_subs > 0 or not subs,
                "note": f"{got_subs} of {len(subs)} subreddits updated, {budget.left} requests left"
                        + (f"; empty: {', '.join(empty_subs[:6])}" if empty_subs else "")
                        + (f"; {'; '.join(notes[:3])}" if notes else "")})
    return budget


def pull_mentions(cfg, groups, budget, log):
    """Posts naming a company in career subreddits. Arctic Shift's keyword search times out, so
    the tracker reads every post in these (small) subreddits and looks for the names itself."""
    terms = {}
    for c in cfg["companies"]:
        m = c.get("mentions") or {}
        for sub in m.get("subs") or []:
            terms.setdefault(sub, []).append((c["ticker"], [w.lower() for w in m.get("terms") or []]))
    state = read("mentions_state.csv", dtype=str, keep_default_na=False)
    st = dict(zip(state.get("sub", []), state.get("newest_day", [])))
    rows, ex, new_state, notes = [], [], [], []
    for sub, wanted in terms.items():
        start = pd.Timestamp(st[sub]) if st.get(sub) else TODAY - pd.Timedelta(weeks=26)
        raw, complete, why = fetch_range(sub, start, pd.Timestamp.utcnow().tz_localize(None), budget, 4000)
        if why:
            notes.append(f"r/{sub}: {why}")
        if not raw:
            continue
        days = [dt.datetime.utcfromtimestamp(int(d["created_utc"])).date() for d in raw]
        newest = max(days) if complete else max(days) - dt.timedelta(days=1)
        new_state.append({"sub": sub, "newest_day": str(newest)})
        for d, day in zip(raw, days):
            text = f"{d.get('title') or ''} {d.get('selftext') or ''}"
            low = text.lower()
            for t, words in wanted:
                if not any(w in low for w in words):
                    continue
                hits = tag_post(text, groups)
                rows.append({"ticker": t, "sub": sub, "id": d.get("id"), "day": str(day), "tone": tone(text),
                             "stress": bool(hits), "title": (d.get("title") or "")[:140]})
                if pd.Timestamp(day) > TODAY - pd.Timedelta(days=28):
                    ex.append({"ticker": t, "sub": sub, "day": str(day), "title": (d.get("title") or "")[:140],
                               "topics": ",".join(hits) or "mention", "score": d.get("score") or 0,
                               "comments": d.get("num_comments") or 0,
                               "url": f"https://www.reddit.com/r/{sub}/comments/{d.get('id')}"})
    if rows:
        upsert("mention_posts.csv", pd.DataFrame(rows), ["ticker", "id"])
    if new_state:
        upsert("mentions_state.csv", pd.DataFrame(new_state), ["sub"])
    if ex:
        upsert("examples.csv", pd.DataFrame(ex), ["url"])
    mp = read("mention_posts.csv")
    if len(mp):
        mp["day"] = pd.to_datetime(mp["day"])
        mp["week"] = (mp["day"] - pd.to_timedelta(mp["day"].dt.weekday, unit="D")).dt.date.astype(str)
        mp["tone"] = pd.to_numeric(mp["tone"], errors="coerce")
        mp["stress"] = mp["stress"].astype(str).str.lower().eq("true")
        wk = mp.groupby(["ticker", "week"]).agg(mentions=("id", "count"), stress=("stress", "sum"),
                                                tone=("tone", "mean")).reset_index()
        wk["tone"] = wk["tone"].round(3)
        wk.to_csv(p("mentions_weekly.csv"), index=False)
    log.append({"step": "Career-subreddit mentions", "ok": True,
                "note": f"{len(terms)} subreddits read, {len(rows)} posts naming a company"
                        + (f"; {'; '.join(notes[:2])}" if notes else "")})


# ----------------------------------------------------------------------------- 3. ratings via the Wayback Machine
# Only the COMPANY-WIDE rating counts. Individual reviews on the same page carry their own
# "ratingValue" (often 1 or 5), so a bare "ratingValue" is never trusted.
RATING_PATTERNS = [
    r'"@type"\s*:\s*"(?:Employer)?AggregateRating"[^}]{0,300}?"ratingValue"\s*:\s*"?(\d(?:\.\d+)?)',
    r'"aggregateRating"\s*:\s*\{[^}]{0,300}?"ratingValue"\s*:\s*"?(\d(?:\.\d+)?)',
    r'"ratingValue"\s*:\s*"?(\d(?:\.\d+)?)"?[^}]{0,200}?"@type"\s*:\s*"(?:Employer)?AggregateRating"',
    r'"overallRating"\s*:\s*"?(\d\.\d+)',
]
BLOCKED = ("Help Us Protect Glassdoor", "Just a moment", "hCaptcha", "Security Check", "Access Denied", "verify you are a human")


def parse_rating_page(html):
    """Star rating, % recommend to a friend, % CEO approval from a saved Glassdoor/Indeed page."""
    if any(b.lower() in html[:20000].lower() for b in BLOCKED) and "ratingValue" not in html:
        return None, None, None, "bot-check page saved, not the real page"
    rating = None
    for pat in RATING_PATTERNS:
        m = re.search(pat, html)
        if m and 1.0 <= float(m.group(1)) <= 5.0:
            rating = float(m.group(1))
            break
    text = re.sub(r"<[^>]+>", " ", html)
    text = " ".join(text.split())
    rec = re.search(r"(\d{1,3})\s*%\s*(?:would\s+)?[Rr]ecommend to a friend", text)
    ceo = re.search(r"(\d{1,3})\s*%\s*[Aa]pprove of (?:the )?CEO", text)
    return rating, int(rec.group(1)) if rec else None, int(ceo.group(1)) if ceo else None, "" if rating else "no rating on page"


def page_ok(site, prefix, original):
    """Keep only the company's own overview / reviews page (not 'Working-at-Oneida' for 'On')."""
    u = original.split("?")[0].split("#")[0].lower()
    slug = prefix.rstrip("/").split("/")[-1].lower()
    if site == "glassdoor":
        return re.search(rf"/overview/{re.escape(slug)}-ei_ie\d+", u) is not None
    return re.search(rf"/cmp/{re.escape(slug)}(?:/reviews)?/?$", u) is not None


def pull_ratings(cfg, log):
    wb = cfg.get("wayback") or {}
    budget, start = int(wb.get("per_run", 60)), int(wb.get("start_year", 2019))
    tried = read("ratings_tried.csv", dtype=str)
    seen = set(zip(tried.get("site", []), tried.get("timestamp", []), tried.get("ticker", [])))
    rows, tries, fetched, errs = [], [], 0, []
    for c in cfg["companies"]:
        for site in ("glassdoor", "indeed"):
            prefix = c.get(site)
            if not prefix or fetched >= budget:
                continue
            try:
                got = common.get_json("https://web.archive.org/cdx/search/cdx", timeout=90, tries=2,
                                      params={"url": prefix, "matchType": "prefix", "output": "json", "from": str(start),
                                              "filter": "statuscode:200", "collapse": "timestamp:6",
                                              "fl": "timestamp,original", "limit": 3000})
            except Exception as e:
                errs.append(f"{c['ticker']} {site}: {str(e)[:50]}")
                time.sleep(2)
                continue
            snaps = [{"timestamp": x[0], "original": x[1]} for x in (got or [])[1:] if page_ok(site, prefix, x[1])]
            time.sleep(1)
            if not snaps:
                continue
            s = pd.DataFrame(snaps).drop_duplicates("timestamp")
            s["q"] = pd.PeriodIndex(pd.to_datetime(s["timestamp"].str[:8]), freq="Q").astype(str)
            # newest quarters first, so the "vs 12 months ago" comparison works soonest
            s = s.sort_values("timestamp").groupby("q").last().reset_index().sort_values("q", ascending=False)
            for _, sn in s.iterrows():
                if fetched >= budget:
                    break
                if (site, sn["timestamp"], c["ticker"]) in seen:
                    continue
                fetched += 1
                note = ""
                try:
                    html = common.get(f"https://web.archive.org/web/{sn['timestamp']}id_/{sn['original']}", timeout=60, tries=2).text
                    rating, rec, ceo, note = parse_rating_page(html)
                    if rating:
                        rows.append({"ticker": c["ticker"], "site": site, "date": str(pd.to_datetime(sn["timestamp"][:8]).date()),
                                     "timestamp": sn["timestamp"], "rating": rating, "recommend_pct": rec, "ceo_approval_pct": ceo,
                                     "snapshot": f"https://web.archive.org/web/{sn['timestamp']}/{sn['original']}"})
                except Exception as e:
                    note = str(e)[:80]
                tries.append({"ticker": c["ticker"], "site": site, "timestamp": sn["timestamp"], "note": note})
                time.sleep(1.5)
    if rows:
        upsert("ratings.csv", pd.DataFrame(rows), ["ticker", "site", "timestamp"])
    if tries:
        upsert("ratings_tried.csv", pd.DataFrame(tries), ["ticker", "site", "timestamp"])
    total = len(read("ratings.csv"))
    log.append({"step": "Glassdoor + Indeed ratings (Wayback copies only)", "ok": fetched == 0 or bool(rows) or total > 0,
                "note": f"{len(rows)} ratings read this run ({fetched} pages fetched), {total} saved in all"
                        + (f"; {'; '.join(errs[:2])}" if errs else "")})


def rating_moves(cfg):
    r = read("ratings.csv")
    if r.empty:
        return pd.DataFrame()
    r["date"] = pd.to_datetime(r["date"])
    out = []
    names = {c["ticker"]: c.get("name", c["ticker"]) for c in cfg["companies"]}
    for (t, site), g in r.sort_values("date").groupby(["ticker", "site"]):
        last = g.iloc[-1]
        ago = g[(g["date"] <= last["date"] - pd.Timedelta(days=300)) & (g["date"] >= last["date"] - pd.Timedelta(days=500))]
        prev = ago.iloc[-1] if len(ago) else None
        out.append({"ticker": t, "company": names.get(t, t), "site": site, "rating": last["rating"], "as_of": last["date"].date(),
                    "rating_1y_ago": None if prev is None else prev["rating"],
                    "change_1y": None if prev is None else round(last["rating"] - prev["rating"], 2),
                    "recommend_pct": last.get("recommend_pct"), "ceo_approval_pct": last.get("ceo_approval_pct"),
                    "points": len(g), "since": g["date"].min().date(), "snapshot": last["snapshot"]})
    return pd.DataFrame(out)


# ----------------------------------------------------------------------------- 4. worker apps
def pull_apps(cfg, groups, log):
    out, notes, n = [], [], 0
    for c in cfg["companies"]:
        for a in c.get("apps") or []:
            try:
                found = apps.find_app(a["apple"], limit=8)
                found = found[found["developer"].fillna("").str.contains(a.get("developer", ""), case=False)]
                if found.empty:
                    notes.append(f"not found: {a['apple']}")
                    continue
                hit = found.iloc[0]
                rv = apps.apple_reviews(hit["app_id"], pages=4)
                n += 1
            except Exception as e:
                notes.append(f"{a['apple']}: {str(e)[:50]}")
                continue
            if rv.empty:
                continue
            rv["ticker"], rv["app_id"], rv["app"] = c["ticker"], str(hit["app_id"]), hit["name"]
            rv["topics"] = [",".join(tag_post(f"{x.title} {x.text}", groups)) for x in rv.itertuples()]
            rv["text"] = rv["text"].fillna("").str.slice(0, 300)
            out.append(rv)
            time.sleep(1)
    if out:
        df = pd.concat(out, ignore_index=True)
        df["date"] = df["date"].astype(str)
        all_ = upsert("app_reviews.csv", df, ["app_id", "date", "title"])
        all_["d"] = pd.to_datetime(all_["date"], utc=True, errors="coerce")
        all_ = all_[all_["d"] > pd.Timestamp(TODAY, tz="UTC") - pd.Timedelta(days=400)].drop(columns="d")
        all_.to_csv(p("app_reviews.csv"), index=False)
    log.append({"step": "Worker app reviews (App Store feed)", "ok": n > 0 or not any(c.get("apps") for c in cfg["companies"]),
                "note": f"{n} apps" + (f"; {'; '.join(notes[:4])}" if notes else "")})


def app_moves():
    rv = read("app_reviews.csv")
    if rv.empty:
        return pd.DataFrame()
    rv["date"] = pd.to_datetime(rv["date"], utc=True, errors="coerce")
    rv["rating"] = pd.to_numeric(rv["rating"], errors="coerce")
    now = pd.Timestamp(TODAY, tz="UTC")
    rows = []
    for (t, app), g in rv.groupby(["ticker", "app"]):
        cur = g[g["date"] > now - pd.Timedelta(days=28)]
        base = g[(g["date"] <= now - pd.Timedelta(days=28)) & (g["date"] > now - pd.Timedelta(days=28 + 84))]
        if len(cur) < 5:
            continue
        top = cur["topics"].fillna("").str.split(",").explode()
        top = top[top != ""].value_counts().head(2)
        rows.append({"ticker": t, "app": app, "reviews_4w": len(cur), "stars_4w": round(cur["rating"].mean(), 2),
                     "one_star_4w": round((cur["rating"] == 1).mean() * 100),
                     "stars_before": round(base["rating"].mean(), 2) if len(base) >= 10 else None,
                     "one_star_before": round((base["rating"] == 1).mean() * 100) if len(base) >= 10 else None,
                     "top_topics": ", ".join(f"{k} {v}" for k, v in top.items())})
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------- 5. the comparison
def company_scores(cfg):
    """Per company: latest 4 weeks of worker posts vs the 26 weeks before."""
    sig = cfg.get("signal") or {}
    rw, bw = int(sig.get("recent_weeks", 4)), int(sig.get("baseline_weeks", 26))
    d = read("reddit_daily.csv")
    if d.empty:
        return pd.DataFrame(), pd.DataFrame()
    d["day"] = pd.to_datetime(d["day"])
    groups = list((cfg.get("stress_groups") or {}).keys())
    for col in ["posts", "stress_posts", "tone_sum", "tone_n"] + groups:
        if col not in d:
            d[col] = 0
        d[col] = pd.to_numeric(d[col], errors="coerce").fillna(0)
    end = d["day"].max()
    cur_from = end - pd.Timedelta(weeks=rw)
    base_from = cur_from - pd.Timedelta(weeks=bw)
    rows, topics = [], []
    for c in cfg["companies"]:
        subs = c.get("reddit") or []
        g = d[d["sub"].isin(subs)]
        if g.empty:
            continue
        cur, base = g[g["day"] > cur_from], g[(g["day"] > base_from) & (g["day"] <= cur_from)]
        # need nearly every day of the last 4 weeks; history arrives over several runs
        if cur["day"].nunique() < rw * 7 - 3:
            continue
        base_weeks = base["day"].nunique() / 7 if len(base) else 0
        if base_weeks < 4:
            base = base.iloc[0:0]

        def share(x, col):
            return round(x[col].sum() / x["posts"].sum() * 100, 1) if x["posts"].sum() else None

        def tn(x):
            return round(x["tone_sum"].sum() / x["tone_n"].sum(), 3) if x["tone_n"].sum() else None

        r = {"ticker": c["ticker"], "company": c.get("name", c["ticker"]), "source": ", ".join(f"r/{s}" for s in subs),
             "posts_4w": int(cur["posts"].sum()), "posts_per_wk_4w": round(cur["posts"].sum() / rw, 1),
             "posts_per_wk_before": round(base["posts"].sum() / base_weeks, 1) if len(base) else None,
             "stress_4w": share(cur, "stress_posts"), "stress_before": share(base, "stress_posts") if len(base) else None,
             "tone_4w": tn(cur), "tone_before": tn(base) if len(base) else None,
             "baseline_weeks": round(base_weeks), "peer_of": c.get("peer_of", "")}
        ly = g[(g["day"] > cur_from - pd.Timedelta(weeks=52)) & (g["day"] <= end - pd.Timedelta(weeks=52))]
        r["stress_last_year"] = share(ly, "stress_posts") if ly["posts"].sum() >= 20 else None
        r["stress_change"] = None if r["stress_before"] is None or r["stress_4w"] is None else round(r["stress_4w"] - r["stress_before"], 1)
        r["tone_change"] = None if r["tone_before"] is None or r["tone_4w"] is None else round(r["tone_4w"] - r["tone_before"], 3)
        r["volume_change_pct"] = None if not r["posts_per_wk_before"] else round((r["posts_per_wk_4w"] / r["posts_per_wk_before"] - 1) * 100)
        best = None
        for grp in groups:
            a, b = share(cur, grp), share(base, grp) if len(base) else None
            if a is None or b is None:
                continue
            topics.append({"ticker": c["ticker"], "company": r["company"], "source": r["source"], "topic": grp,
                           "share_4w": a, "share_before": b, "change": round(a - b, 1), "posts_4w": r["posts_4w"]})
            if best is None or a - b > best[1]:
                best = (grp, round(a - b, 1))
        r["top_topic"] = "" if best is None or best[1] <= 0 else f"{best[0]} {best[1]:+.1f} pts"
        rows.append(r)
    return pd.DataFrame(rows), pd.DataFrame(topics)


def mention_scores(cfg):
    m = read("mentions_weekly.csv")
    if m.empty:
        return pd.DataFrame()
    m["week"] = pd.to_datetime(m["week"])
    for col in ("mentions", "stress", "tone"):
        m[col] = pd.to_numeric(m[col], errors="coerce")
    cut = TODAY - pd.Timedelta(weeks=4)
    rows = []
    names = {c["ticker"]: c.get("name", c["ticker"]) for c in cfg["companies"]}
    for t, g in m.groupby("ticker"):
        cur, base = g[g["week"] > cut], g[(g["week"] <= cut) & (g["week"] > cut - pd.Timedelta(weeks=26))]
        rows.append({"ticker": t, "company": names.get(t, t), "mentions_4w": int(cur["mentions"].sum()),
                     "per_wk_before": round(base["mentions"].sum() / 22, 1) if len(base) else 0,
                     "stress_4w": int(cur["stress"].sum()),
                     "tone_4w": round((cur["tone"] * cur["mentions"]).sum() / cur["mentions"].sum(), 2) if cur["mentions"].sum() else None})
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------- report
def table(df, cols, heads):
    if df is None or df.empty:
        return ["_None this week._", ""]
    L = ["| " + " | ".join(heads) + " |", "|" + "---|" * len(heads)]
    for _, r in df.iterrows():
        L.append("| " + " | ".join(str(r[c]) if not (isinstance(r[c], float) and pd.isna(r[c])) else "n/a" for c in cols) + " |")
    return L + [""]


def example_for(t, ex):
    if ex is None or ex.empty:
        return ""
    e = ex[ex["ticker"] == t]
    if e.empty:
        return ""
    e = e.assign(score=pd.to_numeric(e["score"], errors="coerce")).sort_values("score", ascending=False).iloc[0]
    title = str(e["title"]).replace("|", "/")[:90]
    return f"[{title}]({e['url']})"


def report(cfg, log):
    sig = cfg.get("signal") or {}
    min_posts = int(sig.get("min_posts", 40))
    jump, tdrop = float(sig.get("stress_jump_pts", 5)), float(sig.get("tone_drop", 0.05))
    tjump, vjump = float(sig.get("topic_jump_pts", 4)), float(sig.get("volume_jump_pct", 50))
    rdrop = float(sig.get("rating_drop", 0.2))
    scores, topics = company_scores(cfg)
    ratings = rating_moves(cfg)
    appm = app_moves()
    ments = mention_scores(cfg)
    ex = read("examples.csv")

    L = [f"# Employee mood tracker: {TODAY.date()}", "",
         "How the people who WORK at a company sound this month vs their own normal: worker subreddits "
         "(share of posts about layoffs, hours cuts, understaffing, quitting, pay, unions; average tone), "
         "Glassdoor + Indeed ratings from the Internet Archive's saved copies, and App Store reviews of the "
         "apps staff and gig workers use. Morale tends to break before execution does. Guide: MOOD.md.", ""]

    if len(scores):
        s = scores.copy()
        s["ex"] = [example_for(t, ex) for t in s["ticker"]]
        for col, f in (("stress_4w", fmt_pct), ("stress_before", fmt_pct)):
            s[col + "_f"] = s[col].apply(f)
        s["stress_change_f"] = s["stress_change"].apply(fmt_pts)
        s["tone_4w_f"] = s["tone_4w"].apply(fmt_tone)
        s["tone_change_f"] = s["tone_change"].apply(lambda x: fmt_tone(x, plus=True))
        s["ly_f"] = s["stress_last_year"].apply(fmt_pct)
        s["vol_f"] = s["volume_change_pct"].apply(lambda x: fmt_pct(x, plus=True))
        thick = s[s["posts_4w"] >= min_posts]
        sour = thick[(thick["stress_change"].fillna(0) >= jump) | (thick["tone_change"].fillna(0) <= -tdrop)]
        # seasonal check: if the same 4 weeks LAST year were just as stressed, it's the season, not news
        seasonal = sour[sour["stress_last_year"].notna() & (sour["stress_4w"] <= sour["stress_last_year"].fillna(0) + 2)]
        sour = sour[~sour["ticker"].isin(seasonal["ticker"])].sort_values("stress_change", ascending=False)
        better = thick[(thick["stress_change"].fillna(0) <= -jump) | (thick["tone_change"].fillna(0) >= tdrop)]
        better = better[~better["ticker"].isin(sour["ticker"])].sort_values("stress_change")
        cols = ["ticker", "company", "source", "posts_4w", "stress_4w_f", "stress_change_f", "tone_4w_f", "tone_change_f", "top_topic", "ex"]
        heads = ["Ticker", "Company", "Source", "Posts (4 wk)", "Stress share", "Stress vs prior 26 wk", "Tone",
                 "Tone vs prior 26 wk", "Biggest topic jump", "Example post"]
        L += ["## Mood souring (worker posts, last 4 weeks vs prior 26)", ""] + table(sour, cols, heads)
        if len(seasonal):
            L += ["Looks seasonal (the same weeks last year were as bad, so not flagged): "
                  + ", ".join(f"{r['ticker']} ({r['stress_4w']:.0f}% now vs {r['stress_last_year']:.0f}% a year ago)"
                              for _, r in seasonal.iterrows()), ""]
        L += ["## Mood improving", ""] + table(better, cols, heads)

        if len(topics):
            tp = topics[(topics["change"] >= tjump) & (topics["posts_4w"] >= min_posts)].sort_values("change", ascending=False).head(15)
            L += ["## Topic spikes", ""]
            if tp.empty:
                L += ["_None this week._", ""]
            for _, r in tp.iterrows():
                L.append(f"- **{r['ticker']}** {r['source']}: {r['topic']} talk {r['share_4w']:.0f}% of posts (4 wk) vs "
                         f"{r['share_before']:.0f}% before ({r['change']:+.1f} pts)")
            L.append("")

        vol = s[(s["volume_change_pct"].abs() >= vjump) & (s["posts_4w"] >= min_posts)].sort_values("volume_change_pct", ascending=False)
        L += ["## Posting volume jumps", ""]
        if vol.empty:
            L += ["_None this week._", ""]
        for _, r in vol.iterrows():
            L.append(f"- **{r['ticker']}** {r['source']}: Posts per week {r['posts_per_wk_4w']:.0f} vs {r['posts_per_wk_before']:.0f} "
                     f"before ({r['volume_change_pct']:+.0f}%)")
        L.append("")
    else:
        L += ["## Mood souring (worker posts, last 4 weeks vs prior 26)", "",
              "_No Reddit history yet (first runs build it; see What ran)._", ""]

    L += ["## Glassdoor and Indeed ratings (from saved Internet Archive copies)", ""]
    if len(ratings):
        rt = ratings.copy()
        rt["chg"] = rt["change_1y"].apply(lambda x: "n/a" if x is None or pd.isna(x) else f"{x:+.1f}")
        rt["rec"] = rt["recommend_pct"].apply(lambda x: "n/a" if x is None or pd.isna(x) or x == "" else f"{float(x):.0f}%")
        rt["ceo"] = rt["ceo_approval_pct"].apply(lambda x: "n/a" if x is None or pd.isna(x) or x == "" else f"{float(x):.0f}%")
        rt["link"] = rt["snapshot"].apply(lambda u: f"[copy]({u})")
        drops = rt[rt["change_1y"].fillna(0) <= -rdrop]
        for _, r in drops.iterrows():
            L.append(f"- **{r['ticker']}** {r['site'].title()}: Rating fell {r['rating_1y_ago']:.1f} to {r['rating']:.1f} in a year "
                     f"(as of {r['as_of']})")
        for _, r in rt[rt["change_1y"].fillna(0) >= rdrop].iterrows():
            L.append(f"- **{r['ticker']}** {r['site'].title()}: Rating rose {r['rating_1y_ago']:.1f} to {r['rating']:.1f} in a year "
                     f"(as of {r['as_of']})")
        L.append("")
        L += table(rt.sort_values("change_1y", na_position="last"),
                   ["ticker", "company", "site", "rating", "as_of", "rating_1y_ago", "chg", "rec", "ceo", "points", "link"],
                   ["Ticker", "Company", "Site", "Rating", "As of", "1 yr earlier", "Change", "Recommend", "CEO approval",
                    "Saved copies read", "Latest copy"])
    else:
        L += ["_No ratings read yet: the Internet Archive history fills in over a few Mondays._", ""]

    L += ["## Worker and gig-driver app reviews (App Store)", ""]
    if len(appm):
        for _, r in appm.sort_values("one_star_4w", ascending=False).iterrows():
            before = (f" (before: {r['stars_before']:.2f} stars, {r['one_star_before']:.0f}% one-star)"
                      if r["stars_before"] is not None and not pd.isna(r["stars_before"]) else "")
            L.append(f"- **{r['ticker']}** {r['app']}: Worker app reviews 4 wk: {r['reviews_4w']}, {r['stars_4w']:.2f} stars, "
                     f"{r['one_star_4w']:.0f}% one-star{before}" + (f"; topics: {r['top_topics']}" if r["top_topics"] else ""))
        L.append("")
    else:
        L += ["_No worker app reviews this week._", ""]

    L += ["## Your watchlist names", ""]
    any_w = False
    for t in ["PODD", "TNDM", "COCO", "207940.KS", "LONN.SW"]:
        bits = []
        if len(ments) and t in set(ments["ticker"]):
            m = ments[ments["ticker"] == t].iloc[0]
            bits.append(f"{m['mentions_4w']} career-subreddit posts name it in 4 wk (vs {m['per_wk_before']}/wk before), "
                        f"{m['stress_4w']} about stress topics" + (f", tone {m['tone_4w']:+.2f}" if m["tone_4w"] is not None and not pd.isna(m["tone_4w"]) else ""))
        if len(ratings) and t in set(ratings["ticker"]):
            for _, r in ratings[ratings["ticker"] == t].iterrows():
                bits.append(f"{r['site'].title()} {r['rating']:.1f} ({r['as_of']})"
                            + (f", {r['change_1y']:+.1f} vs a year earlier" if r["change_1y"] is not None and not pd.isna(r["change_1y"]) else ""))
        if bits:
            any_w = True
            L.append(f"- **{t}**: " + "; ".join(bits))
    if not any_w:
        L.append("_Nothing yet for your watchlist names (small companies have thin data; ratings fill in over a few runs)._")
    L.append("")

    if len(scores):
        L += ["## Every company with worker subreddits", ""]
        L += table(s.sort_values("stress_change", ascending=False, na_position="last"),
                   ["ticker", "company", "source", "posts_4w", "stress_4w_f", "stress_before_f", "stress_change_f", "tone_4w_f",
                    "ly_f", "tone_change_f", "vol_f", "baseline_weeks", "peer_of"],
                   ["Ticker", "Company", "Source", "Posts (4 wk)", "Stress share", "Before", "Change", "Tone",
                    "Same weeks last year", "Tone change", "Volume change", "Weeks of baseline", "Peer of"])
    L += ["## What ran", ""]
    for x in log:
        L.append(f"- {'OK' if x['ok'] else 'PROBLEM'}: {x['step']}: {x['note']}")
    L += ["", "_Stress share = % of posts mentioning any stress topic in mood.yaml. Tone = average VADER score "
          "(-1 angry to +1 happy; worker subs usually sit a bit below 0). A move needs 40+ posts in 4 weeks to count._"]
    if len(scores):
        scores.to_csv(p("scores.csv"), index=False)
    return "\n".join(L) + "\n"


def main():
    cfg = load()
    os.makedirs(OUT, exist_ok=True)
    groups = compile_groups(cfg.get("stress_groups"))
    log = []
    if _VADER is None:
        log.append({"step": "Tone scorer", "ok": False, "note": "vaderSentiment not installed; tone left blank"})
    budget = Budget(0)
    try:
        budget = pull_reddit(cfg, groups, log)
    except Exception as e:
        log.append({"step": "Reddit", "ok": False, "note": str(e)[:120]})
    try:
        pull_mentions(cfg, groups, budget if budget.left > 0 else Budget(150), log)
    except Exception as e:
        log.append({"step": "Mentions", "ok": False, "note": str(e)[:120]})
    if "--skip-wayback" not in sys.argv:
        try:
            pull_ratings(cfg, log)
        except Exception as e:
            log.append({"step": "Ratings", "ok": False, "note": str(e)[:120]})
    if "--skip-apps" not in sys.argv:
        try:
            pull_apps(cfg, groups, log)
        except Exception as e:
            log.append({"step": "Worker apps", "ok": False, "note": str(e)[:120]})
    md = report(cfg, log)
    try:   # add the "why it matters" box now (hq.yml also does it after every run)
        import why
        md = why.insert(md, why.explain("mood", md, why.load_rules()))
    except Exception as e:
        print("why box skipped:", e)
    with open(p("LATEST.md"), "w") as f:
        f.write(md)
    pd.DataFrame(log).assign(run_date=str(TODAY.date())).to_csv(p("run_log.csv"), mode="a", index=False,
                                                                 header=not os.path.exists(p("run_log.csv")))
    print(md[:3000])


if __name__ == "__main__":
    main()
