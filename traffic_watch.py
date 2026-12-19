"""
traffic_watch.py: web traffic and app store tracker (downloads, ranks, ratings, website rank).

What it does, in plain English (runs every day on GitHub's free computers):
  1. APPS. For each app in traffic.yaml it records the App Store star rating and the TOTAL
     number of ratings. The total only goes up, so today's total minus yesterday's = new
     ratings per day, a proxy for downloads (roughly 1-3% of people who download an app rate it).
     For Google Play it records the EXACT install count (the page says "100M+"; the data behind
     the page has the real number), so the daily increase is installs per day.
  2. CHARTS. It saves Apple's top 200 free and top-grossing charts (overall + categories) and
     finds every app made by a PUBLIC company (developer name matched to the SEC's list), so
     it can flag public-company apps climbing or falling fast. Grossing rank = in-app spending.
  3. WEBSITES. Tranco rank for each domain (a research ranking of the top 1M sites that
     averages several traffic panels; lower number = more traffic).
  4. BACK-HISTORY. The Wayback Machine kept old copies of App Store pages, which show the
     rating count on that date. That rebuilds years of history, so "new ratings per year" can
     be lined up against REVENUE growth from SEC filings. A gap between the two is the signal.
  5. REVIEWS. Newest App Store reviews: one-star share and complaint words.
  Writes data/traffic/LATEST.md (with a "why it matters" box from why.yaml) + CSV history.

Run it yourself:  python traffic_watch.py            (everything)
                  python traffic_watch.py --skip-backfill
"""
import os
import re
import sys
import time

import pandas as pd
import requests
import yaml
from bs4 import BeautifulSoup

from altdata import apps, common, edgar

OUT = "data/traffic"


# ----------------------------------------------------------------------------- small helpers
def load(path="traffic.yaml"):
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
    """Add rows to a CSV, replacing any old row with the same keys (so re-runs don't duplicate)."""
    old = read(name, dtype=str, keep_default_na=False)
    new = new.astype(object).where(new.notna(), "").astype(str).replace({"nan": "", "None": ""})
    df = pd.concat([old, new], ignore_index=True) if len(old) else new
    df = df.drop_duplicates(keys, keep="last")
    df.to_csv(p(name), index=False)
    return df


SUFFIXES = {"inc", "incorporated", "corp", "corporation", "co", "company", "llc", "ltd", "limited",
            "plc", "sa", "ag", "nv", "bv", "ab", "as", "holdings", "holding", "group", "the", "usa", "us",
            "lp", "l", "p", "de", "se"}


def norm_name(s):
    """'Uber Technologies, Inc.' and 'UBER TECHNOLOGIES INC' both become 'uber technologies'."""
    words = re.sub(r"[^a-z0-9 ]", " ", str(s).lower().replace("&", " and ")).split()
    while words and words[-1] in SUFFIXES:
        words.pop()
    while words and words[0] == "the":
        words.pop(0)
    return " ".join(words)


def parse_count(s):
    """'2.6M' -> 2600000, '12,345' -> 12345, '1.2K' -> 1200, '100M+' -> 100000000."""
    if s is None:
        return None
    s = str(s).strip().replace(",", "").replace("+", "").replace(" ", "")
    m = re.fullmatch(r"([\d.]+)([KMB]?)", s, re.I)
    if not m:
        return None
    mult = {"": 1, "K": 1e3, "M": 1e6, "B": 1e9}[m.group(2).upper()]
    return int(round(float(m.group(1)) * mult))


RATINGS_RE = [
    re.compile(r"([0-5][.,]\d)\s*[•·,]\s*([\d.,]+\s?[KMB]?)\s*Ratings", re.I),   # "4.8 • 2.6M Ratings"
    re.compile(r"([\d.,]+\s?[KMB]?)\s*Ratings", re.I),                          # "12,345 Ratings"
]


def parse_app_page(text):
    """Pull (star rating, rating count) out of an App Store page's text. Either may be None."""
    m = RATINGS_RE[0].search(text)
    if m:
        return float(m.group(1).replace(",", ".")), parse_count(m.group(2))
    m = RATINGS_RE[1].search(text)
    return None, (parse_count(m.group(1)) if m else None)


def pct(a, b):
    try:
        a, b = float(a), float(b)
    except (TypeError, ValueError):
        return None
    if not b or pd.isna(a) or pd.isna(b):
        return None
    return round((a / b - 1) * 100, 1)


def fmt_pct(x):
    return "n/a" if x is None or pd.isna(x) else f"{x:+.0f}%"


def fmt_n(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return "n/a"
    if pd.isna(x):
        return "n/a"
    for div, suf in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(x) >= div:
            return f"{x / div:.1f}{suf}"
    return f"{x:,.0f}"


# ----------------------------------------------------------------------------- 1. find the apps
def resolve_apps(cfg, log):
    """Turn store search names into app ids once; remember them in resolved.csv."""
    cache = read("resolved.csv", dtype=str)
    rows = []
    for c in cfg["companies"]:
        for a in c.get("apps") or []:
            dev = (a.get("developer") or "").lower()
            for store in ("apple", "play"):
                q = a.get(store)
                if not q:
                    continue
                hit = cache[(cache["store"] == store) & (cache["query"] == q)] if len(cache) else cache
                if len(hit):
                    rows.append(hit.iloc[-1].to_dict())
                    continue
                try:
                    if store == "apple":
                        res = apps.find_app(q, limit=15)
                        res = res[res["developer"].fillna("").str.lower().str.contains(dev, regex=False)]
                        if res.empty:
                            raise LookupError(f"no app by a developer containing '{dev}'")
                        r = res.sort_values("rating_count", ascending=False).iloc[0]
                        rows.append({"ticker": c["ticker"], "store": "apple", "query": q, "app_id": str(r["app_id"]),
                                     "name": r["name"], "developer": r["developer"], "genre_id": str(r["genre_id"]),
                                     "genre": r["genre"]})
                    else:
                        from google_play_scraper import search
                        res = [x for x in search(q, n_hits=10) if dev in (x.get("developer") or "").lower()]
                        if not res:
                            raise LookupError(f"no Play app by a developer containing '{dev}'")
                        r = res[0]
                        rows.append({"ticker": c["ticker"], "store": "play", "query": q, "app_id": r["appId"],
                                     "name": r["title"], "developer": r["developer"], "genre_id": "", "genre": r.get("genre", "")})
                    time.sleep(1)
                except Exception as e:
                    log.append({"step": f"find {store} app '{q}' ({c['ticker']})", "ok": False, "note": str(e)[:160]})
    df = pd.DataFrame(rows)
    if len(df):
        df["ticker"] = [next((c["ticker"] for c in cfg["companies"]
                              for a in c.get("apps") or [] if a.get(r["store"]) == r["query"]), r["ticker"])
                        for _, r in df.iterrows()]
        upsert("resolved.csv", df, ["store", "query"])
    return df


# ----------------------------------------------------------------------------- 2. daily app numbers
def apple_lookup(ids):
    """Apple's free lookup API: rating + total rating count for many apps in one call."""
    data = common.get_json("https://itunes.apple.com/lookup", params={"id": ",".join(ids), "country": "us"})
    out = {}
    for a in data.get("results", []):
        out[str(a.get("trackId"))] = {"rating": a.get("averageUserRating"), "rating_count": a.get("userRatingCount"),
                                      "version": a.get("version"), "last_update": a.get("currentVersionReleaseDate"),
                                      "url": (a.get("trackViewUrl") or "").split("?")[0]}
    return out


def pull_apps(resolved, log, today):
    rows = []
    ap = resolved[resolved["store"] == "apple"] if len(resolved) else resolved
    if len(ap):
        try:
            info = apple_lookup(list(ap["app_id"]))
            for _, r in ap.iterrows():
                i = info.get(str(r["app_id"]))
                if i:
                    rows.append({"date": today, "ticker": r["ticker"], "store": "apple", "app_id": r["app_id"],
                                 "name": r["name"], **{k: i[k] for k in ("rating", "rating_count", "version", "url")}})
            log.append({"step": "App Store ratings", "ok": True, "note": f"{len(rows)} apps"})
        except Exception as e:
            log.append({"step": "App Store ratings", "ok": False, "note": str(e)[:160]})
    pl = resolved[resolved["store"] == "play"] if len(resolved) else resolved
    n = 0
    for _, r in pl.iterrows():
        try:
            from google_play_scraper import app as gp_app
            i = gp_app(r["app_id"], lang="en", country="us")
            rows.append({"date": today, "ticker": r["ticker"], "store": "play", "app_id": r["app_id"], "name": r["name"],
                         "rating": i.get("score"), "rating_count": i.get("ratings"), "installs": i.get("realInstalls"),
                         "installs_bucket": i.get("installs"), "version": i.get("version"),
                         "url": f"https://play.google.com/store/apps/details?id={r['app_id']}"})
            n += 1
            time.sleep(1)
        except Exception as e:
            log.append({"step": f"Google Play {r['app_id']}", "ok": False, "note": str(e)[:160]})
    if len(pl):
        log.append({"step": "Google Play installs", "ok": n > 0, "note": f"{n} of {len(pl)} apps"})
    df = pd.DataFrame(rows)
    if len(df):
        upsert("apps_daily.csv", df, ["date", "store", "app_id"])
    return df


def flows(daily, store, app_id, col):
    """New ratings (or installs) in the last 7 days vs the average week in the 4 weeks before."""
    d = daily[(daily["store"] == store) & (daily["app_id"].astype(str) == str(app_id))].copy()
    d["date"] = pd.to_datetime(d["date"])
    d[col] = pd.to_numeric(d[col], errors="coerce")
    d = d.dropna(subset=[col]).sort_values("date").set_index("date")[col]
    if len(d) < 2:
        return None
    s = d.resample("D").last().interpolate(limit_area="inside")
    end = s.index[-1]

    def at(day):
        v = s[s.index <= day]
        return v.iloc[-1] if len(v) else None

    now, wk = at(end), at(end - pd.Timedelta(days=7))
    out = {"total": now, "days": (end - s.index[0]).days}
    if wk is not None and (end - s.index[0]).days >= 7:
        out["last7"] = now - wk
        old = at(end - pd.Timedelta(days=35))
        if old is not None and (end - s.index[0]).days >= 35:
            out["prior_avg"] = (wk - old) / 4
    else:   # fewer than 7 days of history: scale what we have to a week
        span = max((end - s.index[0]).days, 1)
        out["per_day"] = (now - d.iloc[0]) / span
    return out


# ----------------------------------------------------------------------------- 3. top charts
def chart_list(cfg, resolved):
    genres = {str(k): v for k, v in (cfg.get("genres") or {}).items()}
    if len(resolved):
        for _, r in resolved[resolved["store"] == "apple"].iterrows():
            if r.get("genre_id") and str(r["genre_id"]) not in genres:
                genres[str(r["genre_id"])] = r.get("genre") or f"genre {r['genre_id']}"
    out = []
    for chart in cfg.get("charts") or ["topfreeapplications", "topgrossingapplications"]:
        out.append((chart, "", "Overall"))
        for gid, gname in genres.items():
            out.append((chart, gid, gname))
    return out


def chart_name(chart):
    return {"topfreeapplications": "Top Free", "toppaidapplications": "Top Paid",
            "topgrossingapplications": "Top Grossing"}.get(chart, chart)


def sec_names():
    data = common.get_json("https://www.sec.gov/files/company_tickers.json")
    out = {}
    for v in data.values():
        out.setdefault(norm_name(v["title"]), v["ticker"].upper())
    return out


def ticker_for(dev, manual, sec, not_public=()):
    if dev in not_public:
        return None
    if dev in manual:
        return manual[dev]
    n = norm_name(dev)
    mn = {norm_name(k): v for k, v in manual.items()}
    return mn.get(n) or sec.get(n)


def pull_charts(cfg, resolved, log, today):
    manual = cfg.get("developer_tickers") or {}
    try:
        sec = sec_names()
    except Exception as e:
        sec = {}
        log.append({"step": "SEC company list (to spot public-company apps)", "ok": False, "note": str(e)[:160]})
    ours = set(resolved[resolved["store"] == "apple"]["app_id"].astype(str)) if len(resolved) else set()
    keep, ok, fails = [], 0, []
    for chart, gid, gname in chart_list(cfg, resolved):
        try:
            df = apps.apple_top_chart(chart, genre_id=gid or None, limit=200)
            ok += 1
        except Exception as e:
            fails.append(f"{chart_name(chart)} {gname}: {str(e)[:80]}")
            continue
        for _, r in df.iterrows():
            t = ticker_for(r["developer"] or "", manual, sec, set(cfg.get("not_public") or []))
            if t or str(r["app_id"]) in ours:
                keep.append({"date": today, "chart": chart, "genre_id": gid, "genre": gname, "rank": r["rank"],
                             "app_id": r["app_id"], "name": r["name"], "developer": r["developer"], "ticker": t or ""})
        time.sleep(0.5)
    log.append({"step": "Apple top charts", "ok": ok > 0,
                "note": f"{ok} charts saved" + (f"; failed: {'; '.join(fails[:4])}" if fails else "")})
    df = pd.DataFrame(keep)
    if len(df):
        upsert("chart_history.csv", df, ["date", "chart", "genre_id", "app_id"])
    return df


def chart_moves(hist, today):
    """Average rank last 7 days vs the 7 days before, for each public-company app on each chart.
    A day the app was missing from the top 200 counts as rank 201."""
    if hist.empty:
        return pd.DataFrame()
    h = hist.copy()
    h["date"] = pd.to_datetime(h["date"])
    h["rank"] = pd.to_numeric(h["rank"], errors="coerce")
    h["genre_id"] = h["genre_id"].fillna("").astype(str).str.replace(r"\.0$", "", regex=True)
    end = pd.Timestamp(today)
    days = sorted(h["date"].unique())
    cur_days = [d for d in days if d > end - pd.Timedelta(days=7)]
    prev_days = [d for d in days if end - pd.Timedelta(days=14) < d <= end - pd.Timedelta(days=7)]
    if not cur_days:
        return pd.DataFrame()
    rows = []
    for (chart, gid, app_id), g in h.groupby(["chart", "genre_id", "app_id"]):
        r = g.sort_values("date").drop_duplicates("date", keep="last").set_index("date")["rank"]
        cur = sum(float(r.get(d, 201)) for d in cur_days) / len(cur_days)
        prev = sum(float(r.get(d, 201)) for d in prev_days) / len(prev_days) if prev_days else None
        last = g.sort_values("date").iloc[-1]
        rows.append({"chart": chart, "genre_id": gid, "genre": last["genre"], "app_id": app_id, "name": last["name"],
                     "developer": last["developer"], "ticker": last["ticker"] if isinstance(last["ticker"], str) else "",
                     "avg_rank": round(cur, 1), "prev_avg_rank": None if prev is None else round(prev, 1),
                     "today_rank": float(r.get(cur_days[-1], 201)), "days": len(cur_days), "prev_days": len(prev_days)})
    out = pd.DataFrame(rows)
    out["change"] = out["prev_avg_rank"] - out["avg_rank"]   # positive = climbed
    return out


# ----------------------------------------------------------------------------- 4. websites
def tranco(domain):
    """Tranco's free API: the domain's rank on each of the last ~30 daily lists."""
    r = requests.get(f"https://tranco-list.eu/api/ranks/domain/{domain}",
                     headers={"User-Agent": common.user_agent()}, timeout=30)
    if r.status_code == 429:
        time.sleep(5)
        r = requests.get(f"https://tranco-list.eu/api/ranks/domain/{domain}",
                         headers={"User-Agent": common.user_agent()}, timeout=30)
    r.raise_for_status()
    return [{"date": x["date"], "rank": x["rank"]} for x in r.json().get("ranks", [])]


def pull_web(cfg, log):
    rows, ok, fails = [], 0, []
    for c in cfg["companies"]:
        for d in c.get("domains") or []:
            try:
                got = tranco(d)
                ok += 1
                rows += [{"ticker": c["ticker"], "domain": d, **x} for x in got]
                if not got:
                    rows.append({"ticker": c["ticker"], "domain": d, "date": str(common.today()), "rank": ""})
            except Exception as e:
                fails.append(f"{d}: {str(e)[:60]}")
            time.sleep(1.2)   # Tranco asks for at most one request a second
    log.append({"step": "Tranco website ranks", "ok": ok > 0,
                "note": f"{ok} domains" + (f"; failed: {'; '.join(fails[:4])}" if fails else "")})
    df = pd.DataFrame(rows)
    if len(df):
        upsert("web_ranks.csv", df, ["domain", "date"])
    return df


def web_moves(web):
    """Latest Tranco rank vs ~30 days earlier, per domain. Rank 1 = most visited site."""
    if web.empty:
        return pd.DataFrame()
    w = web.copy()
    w["rank"] = pd.to_numeric(w["rank"], errors="coerce")
    w["date"] = pd.to_datetime(w["date"])
    rows = []
    for (t, d), g in w.groupby(["ticker", "domain"]):
        g = g.dropna(subset=["rank"]).sort_values("date")
        if g.empty:
            rows.append({"ticker": t, "domain": d, "rank": None})
            continue
        last = g.iloc[-1]
        # smooth: median of the last 7 lists vs median of 7 lists ending ~30 days earlier
        recent = g[g["date"] > last["date"] - pd.Timedelta(days=7)]["rank"].median()
        base = g[(g["date"] <= last["date"] - pd.Timedelta(days=23)) & (g["date"] > last["date"] - pd.Timedelta(days=37))]
        prior = base["rank"].median() if len(base) else None
        yr = g[(g["date"] <= last["date"] - pd.Timedelta(days=358)) & (g["date"] > last["date"] - pd.Timedelta(days=372))]
        rows.append({"ticker": t, "domain": d, "rank": recent, "prior": prior,
                     "year_ago": yr["rank"].median() if len(yr) else None, "date": last["date"].date()})
    out = pd.DataFrame(rows)
    # rank 10,000 -> 8,000 is MORE traffic. "better %" = how much the rank number shrank.
    out["better_pct"] = [None if not (pd.notna(r.get("prior")) and pd.notna(r["rank"])) else round((1 - r["rank"] / r["prior"]) * 100, 1)
                         for _, r in out.iterrows()]
    return out


# ----------------------------------------------------------------------------- 5. Wayback back-history
def wayback_urls(url, app_id):
    m = re.search(r"/app/([^/]+)/id\d+", url or "")
    slug = m.group(1) if m else None
    out = []
    for host in ("apps.apple.com", "itunes.apple.com"):
        if slug:
            out.append(f"{host}/us/app/{slug}/id{app_id}")
        out.append(f"{host}/us/app/id{app_id}")
    return out


def backfill(cfg, daily_today, log):
    """Download old App Store pages from the Wayback Machine, one per quarter, a few per run."""
    bf = cfg.get("backfill") or {}
    budget = int(bf.get("per_run", 70))
    start = int(bf.get("start_year", 2019))
    done = read("backfill_apple.csv", dtype=str)
    tried = read("backfill_tried.csv", dtype=str)
    seen = set(zip(tried.get("app_id", []), tried.get("timestamp", [])))
    ap = daily_today[daily_today["store"] == "apple"] if len(daily_today) else daily_today
    rows, tries, fetched, errs = [], [], 0, []
    for _, r in ap.iterrows():
        if fetched >= budget:
            break
        snaps = []
        for u in wayback_urls(r.get("url"), r["app_id"]):
            try:
                got = common.get_json("https://web.archive.org/cdx/search/cdx", timeout=60, tries=2,
                                      params={"url": u, "output": "json", "from": str(start), "filter": "statuscode:200",
                                              "collapse": "timestamp:6", "fl": "timestamp,original"})
                snaps += [{"timestamp": x[0], "original": x[1]} for x in got[1:]]
            except Exception as e:
                errs.append(f"CDX {r['name']}: {str(e)[:60]}")
            time.sleep(1)
        if not snaps:
            continue
        s = pd.DataFrame(snaps).drop_duplicates("timestamp")
        s["q"] = pd.PeriodIndex(pd.to_datetime(s["timestamp"].str[:8]), freq="Q").astype(str)
        s = s.sort_values("timestamp").groupby("q").last().reset_index()   # one per quarter (latest in it)
        for _, sn in s.iterrows():
            if fetched >= budget:
                break
            if (str(r["app_id"]), sn["timestamp"]) in seen:
                continue
            fetched += 1
            note = ""
            try:
                html = common.get(f"https://web.archive.org/web/{sn['timestamp']}id_/{sn['original']}", timeout=60, tries=2).text
                soup = BeautifulSoup(html, "html.parser")
                for tag in soup(["script", "style", "noscript"]):
                    tag.decompose()
                stars, cnt = parse_app_page(" ".join(soup.get_text(" ").split()))
                if cnt:
                    rows.append({"ticker": r["ticker"], "app_id": r["app_id"], "name": r["name"],
                                 "date": pd.to_datetime(sn["timestamp"][:8]).date(), "timestamp": sn["timestamp"],
                                 "rating": stars, "rating_count": cnt,
                                 "snapshot": f"https://web.archive.org/web/{sn['timestamp']}/{sn['original']}"})
                else:
                    note = "no rating count on page"
            except Exception as e:
                note = str(e)[:80]
            tries.append({"app_id": r["app_id"], "timestamp": sn["timestamp"], "note": note})
            time.sleep(1.5)
    if rows:
        upsert("backfill_apple.csv", pd.DataFrame(rows), ["app_id", "timestamp"])
    if tries:
        upsert("backfill_tried.csv", pd.DataFrame(tries), ["app_id", "timestamp"])
    total = len(read("backfill_apple.csv"))
    log.append({"step": "Wayback App Store back-history", "ok": fetched == 0 or bool(rows) or len(done) > 0,
                "note": f"{len(rows)} old pages read this run ({fetched} fetched), {total} saved in all"
                        + (f"; {'; '.join(errs[:2])}" if errs else "")})


def ratings_vs_revenue(resolved, log, cfg=None):
    """Per company: new App Store ratings in the latest 12 months vs the 12 months before,
    next to revenue growth over the same window from SEC filings.
    If traffic.yaml gives a company a clean_from date (a one-off wave before it, like an app
    launch or existing users switching phones), only data after that date is used; when that
    leaves under two years, it compares the last 6 months with the 6 months before instead."""
    bf = read("backfill_apple.csv")
    daily = read("apps_daily.csv")
    if bf.empty and daily.empty:
        return pd.DataFrame()
    comp = {c["ticker"]: c for c in (cfg or {}).get("companies", [])}
    pts = []
    if len(bf):
        pts.append(bf[["ticker", "app_id", "date", "rating_count"]].assign(src="wayback"))
    if len(daily):
        d = daily[daily["store"] == "apple"]
        pts.append(d[["ticker", "app_id", "date", "rating_count"]].assign(src="daily"))
    allp = pd.concat(pts, ignore_index=True)
    allp["date"] = pd.to_datetime(allp["date"])
    allp["rating_count"] = pd.to_numeric(allp["rating_count"], errors="coerce")
    allp = allp.dropna(subset=["rating_count"]).sort_values("date")
    rows = []
    for t, g in allp.groupby("ticker"):
        c = comp.get(t, {})
        clean = pd.Timestamp(str(c["clean_from"])) if c.get("clean_from") else None
        end = g["date"].max()
        notes = []
        if c.get("caveat"):
            notes.append(str(c["caveat"]).strip())
        # Old App Store pages round big counts ("1.9K"), so flows from them carry about +/-100 of error
        if ((g["src"] == "wayback") & (g["rating_count"] >= 1000)).any():
            notes.append("old App Store pages round big counts (1.9K, 1.1M), so a change smaller than ~15% here is noise")
        window = 365
        if clean is not None and (end - clean).days < 730:
            window = 182
        series = []
        for app_id, a in g.groupby("app_id"):
            s = a.set_index("date")["rating_count"].groupby(level=0).last().resample("D").last().interpolate(limit_area="inside")
            # Apple lets developers reset the rating count; a big drop breaks the series
            if (s.pct_change() < -0.3).any():
                notes.append("ratings reset seen")
                s = s[s.index > s[s.pct_change() < -0.3].index[-1]]
            if clean is not None:
                s = s[s.index >= clean]
            series.append(s)

        def flows_for(w):
            out = []
            for s in series:
                def at(day):
                    v = s[(s.index <= day) & (s.index > day - pd.Timedelta(days=75))]
                    return v.iloc[-1] if len(v) else None
                a0, a1, a2 = at(end), at(end - pd.Timedelta(days=w)), at(end - pd.Timedelta(days=2 * w))
                if None not in (a0, a1, a2):
                    out.append((a0 - a1, a1 - a2))
            return out

        fl = flows_for(window)
        if not fl and window == 365 and clean is None:
            continue
        if not fl:
            continue
        cur, prev = sum(f[0] for f in fl), sum(f[1] for f in fl)
        nq = 4 if window == 365 else 2
        rev_g = None
        try:
            rev = edgar.financial_series(t, "Revenues")
            rev["end"] = pd.to_datetime(rev["end"])
            rev = rev.sort_values("end").tail(2 * nq)
            if len(rev) == 2 * nq:
                rev_g = pct(rev["Revenues"].tail(nq).sum(), rev["Revenues"].head(nq).sum())
        except Exception as e:
            log.append({"step": f"SEC revenue {t}", "ok": True, "note": f"skipped: {str(e)[:80]}"})
        if clean is not None:
            notes.insert(0, f"uses data from {clean.date()} on")
        rows.append({"ticker": t, "apps": len(fl), "window_months": 12 if window == 365 else 6,
                     "new_ratings_12m": cur, "new_ratings_prior_12m": prev,
                     "ratings_growth": pct(cur, prev), "revenue_growth_ttm": rev_g,
                     "gap_pts": None if rev_g is None or pct(cur, prev) is None else round(pct(cur, prev) - rev_g, 1),
                     "as_of": end.date(), "note": "; ".join(dict.fromkeys(notes))})
    out = pd.DataFrame(rows)
    if len(out):
        out.to_csv(p("ratings_vs_revenue.csv"), index=False)
    return out


# ----------------------------------------------------------------------------- 6. reviews
def pull_reviews(resolved, log, today):
    ap = resolved[resolved["store"] == "apple"] if len(resolved) else resolved
    out, n = [], 0
    for _, r in ap.iterrows():
        try:
            rv = apps.apple_reviews(r["app_id"], pages=3)
            n += 1
        except Exception as e:
            log.append({"step": f"reviews {r['name']}", "ok": False, "note": str(e)[:100]})
            continue
        if rv.empty:
            continue
        rv["ticker"], rv["app_id"], rv["app"] = r["ticker"], r["app_id"], r["name"]
        out.append(rv)
        time.sleep(1)
    if out:
        df = pd.concat(out, ignore_index=True)
        df["date"] = df["date"].astype(str)
        all_ = upsert("reviews.csv", df, ["app_id", "date", "title"])
        # keep one year so the file doesn't grow forever
        all_["d"] = pd.to_datetime(all_["date"], utc=True, errors="coerce")
        all_ = all_[all_["d"] > pd.Timestamp(today, tz="UTC") - pd.Timedelta(days=365)].drop(columns="d")
        all_.to_csv(p("reviews.csv"), index=False)
    log.append({"step": "App Store reviews", "ok": n > 0 or ap.empty, "note": f"{n} apps"})


def review_lines(today):
    rv = read("reviews.csv")
    if rv.empty:
        return []
    rv["date"] = pd.to_datetime(rv["date"], utc=True, errors="coerce")
    rv["rating"] = pd.to_numeric(rv["rating"], errors="coerce")
    cut = pd.Timestamp(today, tz="UTC") - pd.Timedelta(days=7)
    L = []
    for (t, app), g in rv.groupby(["ticker", "app"]):
        wk, prev = g[g["date"] > cut], g[(g["date"] <= cut) & (g["date"] > cut - pd.Timedelta(days=28))]
        if wk.empty:
            continue
        one = round((wk["rating"] == 1).mean() * 100)
        prev_one = round((prev["rating"] == 1).mean() * 100) if len(prev) >= 10 else None
        words = apps.complaint_words(wk)
        words = words[words["reviews"] > 0].head(3)
        L.append(f"- **{t}** {app}: App reviews last 7 days: {len(wk)}, avg {wk['rating'].mean():.2f} stars, {one}% one-star"
                 + (f" (prior 4 weeks {prev_one}%)" if prev_one is not None else "")
                 + (f"; top complaint words: {', '.join(f'{w} {n}' for w, n in zip(words['word'], words['reviews']))}" if len(words) else ""))
    return L


# ----------------------------------------------------------------------------- report
def report(cfg, resolved, today, log):
    daily = read("apps_daily.csv", dtype={"app_id": str})
    peers = {c["ticker"]: c.get("peer_of") for c in cfg["companies"]}
    L = [f"# Web traffic and app ranks: {today}\n",
         "Downloads proxies (new App Store ratings per week, exact Google Play installs), Apple top-chart ranks "
         "(grossing = in-app spending), website traffic rank (Tranco), and years of rating history rebuilt "
         "from the Wayback Machine and lined up against reported revenue."]

    # --- apps
    L.append("\n## Your names: app downloads and ratings\n")
    app_lines = []
    if len(daily):
        last = daily.sort_values("date").drop_duplicates(["store", "app_id"], keep="last")
        for _, r in last.sort_values(["ticker", "store"]).iterrows():
            tag = f" (peer of {peers.get(r['ticker'])})" if peers.get(r["ticker"]) else ""
            col = "installs" if r["store"] == "play" else "rating_count"
            f = flows(daily, r["store"], r["app_id"], col) if col in daily.columns else None
            what = "installs" if r["store"] == "play" else "new ratings"
            store = "Google Play" if r["store"] == "play" else "App Store"
            stars = pd.to_numeric(r.get("rating"), errors="coerce")
            base = (f"- **{r['ticker']}**{tag} {r['name']} ({store}): "
                    f"{'n/a' if pd.isna(stars) else f'{stars:.2f}'} stars, "
                    f"{fmt_n(r.get('installs') if r['store'] == 'play' else r['rating_count'])} "
                    f"{'installs' if r['store'] == 'play' else 'ratings'} in total")
            if f and f.get("prior_avg") is not None:
                base += (f"; {fmt_n(f['last7'])} {what} last 7 days ({fmt_pct(pct(f['last7'], f['prior_avg']))} "
                         f"vs prior 4-week average)")
            elif f and f.get("last7") is not None:
                base += f"; {fmt_n(f['last7'])} {what} last 7 days (4-week comparison from week 5)"
            elif f and f.get("per_day") is not None:
                base += f"; about {fmt_n(f['per_day'])} {what} a day so far ({f['days']} days of history)"
            else:
                base += "; first snapshot (daily flows start tomorrow)"
            app_lines.append(base)
    L += app_lines or ["- No app data yet (see run status)."]

    # --- chart ranks for your apps + market movers
    hist = read("chart_history.csv", dtype={"app_id": str, "genre_id": str})
    mv = chart_moves(hist, today)
    ours = set(resolved[resolved["store"] == "apple"]["app_id"].astype(str)) if len(resolved) else set()
    L.append("\n## Your names: Apple top-chart ranks (average of the last 7 days; 201 = not in the top 200)\n")
    if len(mv):
        mine = mv[mv["app_id"].astype(str).isin(ours) & (mv["avg_rank"] < 201)].sort_values(["ticker", "avg_rank"])
        for _, r in mine.iterrows():
            ch = f"{chart_name(r['chart'])} ({r['genre']})"
            if r["prev_avg_rank"] is not None and pd.notna(r["prev_avg_rank"]) and r["prev_days"]:
                verb = "climbed" if r["change"] > 0 else "fell" if r["change"] < 0 else "held"
                L.append(f"- **{r['ticker'] or '?'}** {r['name']} {ch}: avg #{r['avg_rank']:.0f} vs #{r['prev_avg_rank']:.0f} "
                         f"the week before ({verb} {abs(r['change']):.0f} places)")
            else:
                L.append(f"- **{r['ticker'] or '?'}** {r['name']} {ch}: avg #{r['avg_rank']:.0f} ({r['days']} days so far)")
        if mine.empty:
            L.append("- None of your apps is in a tracked top 200 right now.")
    else:
        L.append("- No chart data yet.")

    L.append("\n## Market screen: public-company apps moving fast on Apple's charts\n")
    L.append("Any app on a saved top-200 chart whose developer is a public company. Climbers/fallers = change in "
             "7-day average rank vs the week before (at least 15 places, ending inside the top 150). Grossing moves "
             "are about spending; free-chart moves are about downloads.\n")
    if len(mv) and mv["prev_days"].max() > 0:
        m = mv[(mv["ticker"] != "") & mv["prev_avg_rank"].notna()]
        up = m[(m["change"] >= 15) & (m["avg_rank"] <= 150)].sort_values("change", ascending=False).head(12)
        down = m[(m["change"] <= -15) & (m["prev_avg_rank"] <= 150)].sort_values("change").head(12)
        L.append("**Climbers**\n")
        L += [f"- **{r['ticker']}** {r['name']} climbed {r['change']:.0f} places on {chart_name(r['chart'])} ({r['genre']}): "
              f"avg #{r['avg_rank']:.0f} vs #{r['prev_avg_rank']:.0f}" for _, r in up.iterrows()] or ["- none this week"]
        L.append("\n**Fallers**\n")
        L += [f"- **{r['ticker']}** {r['name']} fell {-r['change']:.0f} places on {chart_name(r['chart'])} ({r['genre']}): "
              f"avg #{r['avg_rank']:.0f} vs #{r['prev_avg_rank']:.0f}" for _, r in down.iterrows()] or ["- none this week"]
        # which public companies have the most top-grossing presence overall
        g = mv[(mv["chart"] == "topgrossingapplications") & (mv["genre_id"] == "") & (mv["ticker"] != "") & (mv["avg_rank"] <= 50)]
        if len(g):
            L.append("\n**Top 50 grossing (overall), public companies:** "
                     + ", ".join(f"{r['ticker']} {r['name'][:28]} #{r['avg_rank']:.0f}" for _, r in g.sort_values("avg_rank").head(20).iterrows()))
    else:
        L.append("- Needs 8+ days of daily charts before week-over-week moves show (history started "
                 f"{hist['date'].min() if len(hist) else today}).")
        if len(mv):
            g = mv[(mv["chart"] == "topgrossingapplications") & (mv["genre_id"] == "") & (mv["ticker"] != "")].sort_values("avg_rank").head(20)
            if len(g):
                L.append("\n**Top grossing (overall) today, public companies:** "
                         + ", ".join(f"{r['ticker']} {r['name'][:28]} #{r['today_rank']:.0f}" for _, r in g.iterrows()))

    # --- web
    L.append("\n## Website traffic rank (Tranco; lower = more visitors)\n")
    wm = web_moves(read("web_ranks.csv"))
    if len(wm):
        for _, r in wm.sort_values(["ticker", "domain"]).iterrows():
            tag = f" (peer of {peers.get(r['ticker'])})" if peers.get(r["ticker"]) else ""
            if r["rank"] is None or pd.isna(r["rank"]):
                L.append(f"- **{r['ticker']}**{tag} {r['domain']}: not in Tranco's top 1 million (too little traffic to rank)")
                continue
            s = f"- **{r['ticker']}**{tag} {r['domain']}: web rank #{r['rank']:,.0f}"
            if pd.notna(r.get("better_pct")):
                if abs(r["better_pct"]) < 1:
                    s += f", flat vs a month ago (#{r['prior']:,.0f})"
                else:
                    word = "improved" if r["better_pct"] > 0 else "worsened"
                    s += f", {word} {abs(r['better_pct']):.0f}% vs a month ago (#{r['prior']:,.0f})"
            else:
                s += " (month-over-month change shows once 30 days are saved)"
            if pd.notna(r.get("year_ago")):
                s += f"; a year ago #{r['year_ago']:,.0f}"
            L.append(s)
    else:
        L.append("- No website data yet.")

    # --- ratings vs revenue
    L.append("\n## Downloads vs revenue (Wayback back-history)\n")
    L.append("New App Store ratings in the last 12 months vs the 12 months before (rebuilt from old App Store pages), "
             "next to trailing-12-month revenue growth from SEC filings. Gap = ratings growth minus revenue growth.\n")
    rvr = ratings_vs_revenue(resolved, log, cfg)
    if len(rvr):
        for _, r in rvr.sort_values("ticker").iterrows():
            m = int(r.get("window_months", 12) or 12)
            vs = "YoY" if m == 12 else "vs the 6 months before"
            s = (f"- **{r['ticker']}**: new ratings {fmt_n(r['new_ratings_12m'])} last {m} months vs {fmt_n(r['new_ratings_prior_12m'])} "
                 f"({fmt_pct(r['ratings_growth'])} {vs})")
            if r["revenue_growth_ttm"] is not None and pd.notna(r["revenue_growth_ttm"]):
                s += f"; revenue {fmt_pct(r['revenue_growth_ttm'])} {vs if m == 6 else 'YoY'}; gap {r['gap_pts']:+.0f} pts"
            if r.get("note"):
                s += f" ({r['note']})"
            L.append(s)
    else:
        n = len(read("backfill_apple.csv"))
        L.append(f"- Back-history still loading ({n} old App Store pages saved so far; it adds ~{(cfg.get('backfill') or {}).get('per_run', 70)} a day). "
                 "Needs two years of points per app.")

    # --- reviews
    L.append("\n## App reviews this week\n")
    L += review_lines(today) or ["- No reviews saved yet."]

    bad = [l for l in log if not l["ok"]]
    L.append("\n## Run status\n")
    L.append(f"{len(log) - len(bad)} steps worked, {len(bad)} failed."
             + "".join(f"\n- FAILED {b['step']}: {b['note']}" for b in bad)
             + "".join(f"\n- {l['step']}: {l['note']}" for l in log if l["ok"]))
    L.append("\nSources: Apple iTunes lookup + RSS top charts, Google Play (google-play-scraper), Tranco list API "
             "(tranco-list.eu), Internet Archive Wayback Machine, SEC XBRL company facts. CSV history in data/traffic/.")
    return "\n".join(L) + "\n"


def main():
    cfg = load()
    os.makedirs(OUT, exist_ok=True)
    today = common.today()
    log = []
    resolved = resolve_apps(cfg, log)
    daily_today = pull_apps(resolved, log, str(today))
    pull_charts(cfg, resolved, log, str(today))
    pull_web(cfg, log)
    pull_reviews(resolved, log, today)
    if "--skip-backfill" not in sys.argv:
        backfill(cfg, daily_today, log)
    md = report(cfg, resolved, today, log)
    with open(p("LATEST.md"), "w") as f:
        f.write(md)
    try:   # add the "why it matters" box now (hq.yml also does it after every run)
        import why
        md = why.insert(md, why.explain("traffic", md, why.load_rules()))
        with open(p("LATEST.md"), "w") as f:
            f.write(md)
    except Exception as e:
        print("why box skipped:", e)
    print(md)
    if not any(l["ok"] for l in log):
        sys.exit(1)


if __name__ == "__main__":
    main()
