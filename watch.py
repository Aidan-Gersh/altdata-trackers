"""
watch.py: the weekly watcher. Reads watchlist.yaml, runs each company's checks, and ADDS the
results to CSV history files in data/<TICKER>/, so every week the time series gets longer.

You don't need to run this yourself: GitHub runs it every Monday (see
.github/workflows/weekly.yml). But you can, from this folder in Terminal:
    python watch.py                      # everything in the watchlist
    python watch.py --only ABNB          # one company
    python watch.py --only ABNB --checks jobs,app    # some checks for one company

HOW THE HISTORY FILES WORK (three kinds)
    append   : one new batch of rows per run, stamped with run_date. e.g. jobs_total.csv
               gets one row a week -> a weekly time series of open job counts.
    upsert   : a growing table of unique items (reviews, filings, Reddit posts). New items are
               added; items already saved are updated, never duplicated.
    snapshot : a full copy of a list on that date (all open jobs, all clinical trials), saved
               in data/<TICKER>/snapshots/<check>/<date>.csv. Comparing two snapshots shows
               exactly what changed (new jobs, a trial that got delayed).

Every run also writes:
    data/LATEST.md          plain-English summary of what changed this week (read this first)
    data/reports/<date>.md  the same summary, kept forever
    data/run_log.csv        PASS/FAIL for every check, every run (websites break sometimes)
"""
import argparse
import datetime as dt
import hashlib
import os
import re
import sys
import time
import traceback

import pandas as pd
import yaml

from altdata import apps, attention, common, dart, edgar, gov, jobs, reddit

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")
TODAY = dt.date.today()
RUN_DATE = TODAY.isoformat()


# ---------------------------------------------------------------------------
# Saving helpers
# ---------------------------------------------------------------------------
def _path(ticker, name):
    folder = os.path.join(DATA, ticker)
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, name)


def _read(path):
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return pd.read_csv(path)
    return pd.DataFrame()


def append(ticker, name, df):
    """Add this run's rows (stamped with run_date). Re-running on the same day replaces that day."""
    if df is None or df.empty:
        return 0
    path = _path(ticker, name)
    df = df.copy()
    df.insert(0, "run_date", RUN_DATE)
    old = _read(path)
    if not old.empty:
        old = old[old["run_date"].astype(str) != RUN_DATE]
    out = pd.concat([old, df], ignore_index=True)
    out.to_csv(path, index=False)
    return len(df)


def upsert(ticker, name, df, keys):
    """Merge new items into a table of unique items. Returns how many were NOT seen before."""
    if df is None or df.empty:
        return 0
    path = _path(ticker, name)
    df = df.copy()
    df["last_seen"] = RUN_DATE
    old = _read(path)
    if old.empty:
        df.insert(0, "first_seen", RUN_DATE)
        df.to_csv(path, index=False)
        return len(df)
    for k in keys:   # make keys comparable (CSV round-trips turn everything into text/numbers)
        df[k] = df[k].astype(str)
        old[k] = old[k].astype(str)
    old_keys = set(map(tuple, old[keys].values))
    is_new = [tuple(r) not in old_keys for r in df[keys].values]
    first = old.set_index(keys)["first_seen"] if "first_seen" in old.columns else None
    df.insert(0, "first_seen", RUN_DATE)
    if first is not None:
        idx = pd.MultiIndex.from_frame(df[keys]) if len(keys) > 1 else df[keys[0]]
        prev = first[~first.index.duplicated()].reindex(idx).values
        df["first_seen"] = [p if isinstance(p, str) and p else RUN_DATE for p in prev]
    out = pd.concat([old, df], ignore_index=True).drop_duplicates(subset=keys, keep="last")
    out.to_csv(path, index=False)
    return int(sum(is_new))


def snapshot(ticker, check, df):
    """Save today's full list, and return the previous snapshot (or an empty table)."""
    folder = _path(ticker, os.path.join("snapshots", check))
    os.makedirs(folder, exist_ok=True)
    earlier = sorted(f for f in os.listdir(folder) if f.endswith(".csv") and f[:10] < RUN_DATE)
    prev = pd.read_csv(os.path.join(folder, earlier[-1])) if earlier else pd.DataFrame()
    df.to_csv(os.path.join(folder, f"{RUN_DATE}.csv"), index=False)
    return prev


def _list(x):
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


def _pct(new, old):
    try:
        return f"{(new / old - 1) * 100:+.1f}%" if old else "n/a"
    except Exception:
        return "n/a"


# ---------------------------------------------------------------------------
# The checks. Each takes (ticker, settings) and returns a list of plain-English notes.
# ---------------------------------------------------------------------------
def check_jobs(t, cfg):
    cfg = {"board": cfg} if isinstance(cfg, str) else cfg
    if cfg.get("workday"):
        df = jobs.workday(cfg["workday"])
        cfg["board"] = cfg["workday"]
    else:
        df = jobs.find_board(cfg["board"])
    if df.empty:
        raise RuntimeError(f"no open jobs found for '{cfg['board']}'")
    prev = snapshot(t, "jobs", df)
    notes = []
    new = removed = None
    if not prev.empty and "url" in prev.columns:
        now_urls, old_urls = set(df["url"].dropna()), set(prev["url"].dropna())
        new, removed = len(now_urls - old_urls), len(old_urls - now_urls)
        notes.append(f"Jobs: {len(df)} open ({_pct(len(df), len(prev))} vs last run; {new} new, {removed} removed)")
        # departments that grew or shrank the most
        a = jobs.summarize(df, top=999).set_index("department")["openings"]
        b = jobs.summarize(prev, top=999).set_index("department")["openings"]
        d = a.subtract(b, fill_value=0).sort_values()
        moves = [f"{k} {int(v):+d}" for k, v in pd.concat([d.head(2), d.tail(2)]).items() if v]
        if moves:
            notes.append("Jobs biggest department moves: " + ", ".join(dict.fromkeys(moves)))
    else:
        notes.append(f"Jobs: {len(df)} open (first snapshot)")
    append(t, "jobs_total.csv", pd.DataFrame([{"board": cfg["board"], "source": df["source"].iloc[0],
                                               "open_jobs": len(df), "new_postings": new, "removed_postings": removed}]))
    append(t, "jobs_by_department.csv", jobs.summarize(df, top=100))
    append(t, "jobs_by_location.csv", jobs.summarize(df, by="location", top=50))
    if cfg.get("keywords"):
        append(t, "jobs_keywords.csv", jobs.keyword_hits(df, cfg["keywords"]))
    return notes


def check_app(t, cfg):
    cfg = {"name": cfg} if isinstance(cfg, str) else cfg
    found = apps.find_app(cfg.get("name") or str(cfg.get("app_id")), limit=10)
    if cfg.get("app_id"):
        found = found[found["app_id"].astype(str) == str(cfg["app_id"])]
    if found.empty:
        raise RuntimeError("app not found in the App Store search")
    a = found.iloc[0]
    rank = apps.rank_of(a["app_id"], genre_id=a["genre_id"])
    old = _read(_path(t, "app_store.csv"))
    row = a.to_dict()
    row["category_rank_free"] = rank
    append(t, "app_store.csv", pd.DataFrame([row]))
    revs = apps.apple_reviews(a["app_id"], pages=10)
    n_new = 0
    if len(revs):
        revs["app_id"] = a["app_id"]
        n_new = upsert(t, "app_reviews.csv", revs, keys=["date", "title", "text"])
    note = f"App Store ({a['name']}): {a['rating']:.2f} stars, {int(a['rating_count']):,} ratings, category rank {rank}"
    if not old.empty:
        last = old.iloc[-1]
        note += (f" (last run: {float(last['rating']):.2f} stars, ratings {_pct(a['rating_count'], float(last['rating_count']))},"
                 f" rank {last.get('category_rank_free')})")
    notes = [note, f"App reviews: {n_new} new saved" if len(revs) else
             "App reviews: Apple's review feed returned nothing this run (it does this sometimes)"]
    if len(revs):
        week = revs[revs["date"] >= pd.Timestamp(TODAY - dt.timedelta(days=7), tz="UTC")]
        if len(week):
            notes.append(f"App reviews last 7 days: {len(week)}, avg {week['rating'].mean():.2f} stars, "
                         f"{(week['rating'] == 1).mean() * 100:.0f}% one-star")
    return notes


def check_play(t, package):
    details, revs = apps.google_play(package, n_reviews=300)
    old = _read(_path(t, "google_play.csv"))
    details["package"] = package
    append(t, "google_play.csv", details)
    if len(revs):
        upsert(t, "google_play_reviews.csv", revs, keys=["date", "text"])
    d = details.iloc[0]
    note = f"Google Play: {d.get('installs')} installs (exact ~{d.get('realInstalls'):,}), {d.get('score'):.2f} stars"
    if not old.empty and pd.notna(old.iloc[-1].get("realInstalls")):
        note += f", installs {_pct(d.get('realInstalls'), float(old.iloc[-1]['realInstalls']))} vs last run"
    return [note]


def check_wikipedia(t, articles):
    notes = []
    start = (TODAY - dt.timedelta(days=60)).isoformat()
    for art in _list(articles):
        df = attention.wikipedia_views(art, start=start, granularity="daily")
        if df.empty:
            continue
        df["date"] = df["date"].dt.strftime("%Y-%m-%d")
        upsert(t, "wikipedia_daily.csv", df[["article", "date", "views"]], keys=["article", "date"])
        last7, prev7 = df["views"].tail(7).sum(), df["views"].iloc[-14:-7].sum()
        notes.append(f"Wikipedia '{art}': {last7:,} views last 7 days ({_pct(last7, prev7)} vs prior week)")
        time.sleep(0.5)
    return notes


def check_trends(t, terms):
    g = attention.google_trends(_list(terms)[:5], timeframe="today 3-m")
    long = g.melt(id_vars="date", var_name="term", value_name="interest")
    long["date"] = pd.to_datetime(long["date"]).dt.strftime("%Y-%m-%d")
    append(t, "google_trends.csv", long)
    last = g.tail(1).drop(columns="date").iloc[0]
    return ["Google Trends latest week (0-100 scale, this pull): " + ", ".join(f"{k} {v}" for k, v in last.items())]


def check_reddit(t, cfg):
    days = cfg.get("days", 8)
    start = (TODAY - dt.timedelta(days=days)).isoformat()
    words = cfg.get("keywords", [])
    rows, notes = [], []
    for sub in _list(cfg.get("subreddits")):
        posts = reddit.arctic_posts(sub, start=start, max_posts=3000)
        if posts.empty:
            notes.append(f"Reddit r/{sub}: no posts returned (archive may be lagging)")
            continue
        upsert(t, "reddit_posts.csv", posts, keys=["url"])
        recent = posts[posts["date"] >= pd.Timestamp(TODAY - dt.timedelta(days=7))]
        text = (recent["title"].fillna("") + " " + recent["text"].fillna("")).str.lower()
        rows.append({"subreddit": sub, "keyword": "(all posts)", "posts_7d": len(recent), "mentions_7d": len(recent)})
        hits = []
        for w in words:
            n = int(text.str.contains(w.lower(), regex=False).sum())
            rows.append({"subreddit": sub, "keyword": w, "posts_7d": len(recent), "mentions_7d": n})
            if n:
                hits.append(f"'{w}' {n}")
        notes.append(f"Reddit r/{sub}: {len(recent)} posts last 7 days" + (f"; mentions: {', '.join(hits)}" if hits else ""))
        time.sleep(2)
    append(t, "reddit_weekly.csv", pd.DataFrame(rows))
    return notes


IMPORTANT_FORMS = {"8-K", "4", "SC 13D", "SC 13G", "SC 13D/A", "SC 13G/A", "S-3", "424B5", "10-K", "10-Q", "DEF 14A", "S-1"}


def check_edgar(t, cfg):
    cfg = {} if cfg is True else cfg
    notes = []
    if cfg.get("filings", True):
        existed = os.path.exists(_path(t, "sec_filings.csv"))
        f = edgar.recent_filings(t, limit=200)
        before = set(_read(_path(t, "sec_filings.csv")).get("url", pd.Series(dtype=str)).astype(str))
        upsert(t, "sec_filings.csv", f, keys=["url"])
        fresh = f[~f["url"].astype(str).isin(before)]
        if existed and len(fresh):
            counts = fresh["form"].value_counts()
            notes.append("New SEC filings: " + ", ".join(f"{n}x {k}" for k, n in counts.items()))
            for _, r in fresh[fresh["form"].isin(["8-K", "SC 13D", "SC 13D/A", "S-3", "424B5"])].head(5).iterrows():
                notes.append(f"  - {r['filed']} {r['form']} items {r.get('items') or ''}: {r['url']}")
        elif not existed:
            notes.append(f"SEC filings: saved latest {len(f)} (first run)")
        else:
            notes.append("New SEC filings: none")
        time.sleep(0.5)
    own_cik = None
    for phrase in _list(cfg.get("mentions")):
        if own_cik is None:
            try:
                own_cik = edgar.cik_for(t)
            except Exception:
                own_cik = -1
        hits = edgar.full_text_search(phrase, forms=cfg.get("mention_forms", "10-K,10-Q,8-K,S-1,DEF 14A"),
                                      start=(TODAY - dt.timedelta(days=30)).isoformat(), max_hits=300)
        if len(hits):
            hits = hits[hits["cik"] != own_cik].copy()
        hits["phrase"] = phrase
        n_new = upsert(t, "sec_mentions.csv", hits, keys=["url"]) if len(hits) else 0
        append(t, "sec_mentions_count.csv", pd.DataFrame([{"phrase": phrase, "filings_last_30d": len(hits),
                                                            "companies_last_30d": hits["company"].nunique() if len(hits) else 0}]))
        top = ", ".join(hits["company"].str.split("  (", regex=False).str[0].str.strip().value_counts().head(5).index) if len(hits) else ""
        notes.append(f"SEC mentions of {phrase} by other filers: {len(hits)} filings in last 30 days, {n_new} not seen before"
                     + (f" (e.g. {top})" if top else ""))
        time.sleep(0.5)
    items = _list(cfg.get("items"))
    if items:
        facts = edgar.company_facts(t)
        frames = []
        for it in items:
            s = edgar.financial_series(t, it, facts=facts).rename(columns={it: "value"})
            s["item"] = it
            s["end"] = pd.to_datetime(s["end"]).dt.strftime("%Y-%m-%d")
            frames.append(s)
        n_new = upsert(t, "sec_xbrl_quarterly.csv", pd.concat(frames), keys=["item", "end"])
        notes.append(f"XBRL line items: {n_new} new quarter values" if n_new else "XBRL line items: no new quarters")
    return notes


def check_fda(t, drugs):
    notes = []
    start = (TODAY - dt.timedelta(days=730)).isoformat()
    for drug in _list(drugs):
        df = gov.fda_adverse_events_by_month(drug, start=start)
        if df.empty:
            notes.append(f"FDA {drug}: no adverse-event reports found")
            continue
        df["drug"] = drug
        df["time"] = pd.to_datetime(df["time"]).dt.strftime("%Y-%m")
        upsert(t, "fda_adverse_events_monthly.csv", df[["drug", "time", "reports"]], keys=["drug", "time"])
        full = df.iloc[:-1] if len(df) > 1 else df   # the current month is incomplete
        notes.append(f"FDA {drug}: {int(full['reports'].iloc[-1]):,} adverse-event reports in {full['time'].iloc[-1]} "
                     f"({_pct(full['reports'].iloc[-1], full['reports'].iloc[-13]) if len(full) > 12 else 'n/a'} YoY)")
        time.sleep(0.5)
    return notes


def check_dart(t, cfg):
    """Korean filings (DART). Contract wins, new plants, earnings, insider and major-holder changes."""
    notes = []
    existed = os.path.exists(_path(t, "dart_filings.csv"))
    start = (TODAY - dt.timedelta(days=365 if not existed else 45)).strftime("%Y%m%d")
    f = dart.search_filings(cfg.get("corp_name", ""), corp_code=cfg.get("corp_code", ""), start=start)
    before = set(_read(_path(t, "dart_filings.csv")).get("rcp_no", pd.Series(dtype=str)).astype(str))
    upsert(t, "dart_filings.csv", f, keys=["rcp_no"])
    fresh = f[~f["rcp_no"].astype(str).isin(before)] if len(f) else f
    if not existed:
        notes.append(f"DART filings: saved {len(f)} from the last year (first run)")
    elif len(fresh):
        notes.append(f"New DART filings: {len(fresh)}")
        for _, r in fresh.head(8).iterrows():
            notes.append(f"  - {r['date']} {r['report_en']}: {r['url']}")
    else:
        notes.append("New DART filings: none")
    wins = f[f["report_en"].str.contains("Contract", na=False)]
    if len(wins):
        notes.append(f"DART contract-win filings in saved window: {len(wins)} (latest {wins['date'].max()})")
    if dart.api_key():
        fin = dart.financials(cfg["corp_code"], years=cfg.get("years", 3))
        if len(fin):
            n_new = upsert(t, "dart_financials.csv", fin, keys=["period", "sj_div", "account_id", "account_nm"])
            notes.append(f"DART quarterly financials: {fin['period'].nunique()} periods, {n_new} new line-item values")
    else:
        notes.append("DART financials skipped (add the DART_API_KEY secret to turn on quarterly line items)")
    return notes


def check_fda_devices(t, brands):
    """Monthly medical-device adverse-event reports (FDA MAUDE via openFDA), e.g. OMNIPOD."""
    notes = []
    s = (TODAY - dt.timedelta(days=730)).strftime("%Y%m%d")
    e = TODAY.strftime("%Y%m%d")
    for b in _list(brands):
        try:
            data = common.get_json("https://api.fda.gov/device/event.json", params={
                "search": f'device.brand_name:"{b}" AND date_received:[{s} TO {e}]', "count": "date_received"})
        except Exception as err:
            if "404" in str(err):   # openFDA answers 404 when nothing matches
                data = {}
            else:
                raise
        df = pd.DataFrame(data.get("results", []))
        if df.empty:
            notes.append(f"FDA device {b}: no reports found")
            continue
        df["time"] = pd.to_datetime(df["time"])
        m = df.set_index("time").resample("ME")["count"].sum().rename("reports").reset_index()
        m["time"] = m["time"].dt.strftime("%Y-%m")
        m["device"] = b
        upsert(t, "fda_device_events_monthly.csv", m[["device", "time", "reports"]], keys=["device", "time"])
        full = m.iloc[:-1] if len(m) > 1 else m
        yoy = _pct(full["reports"].iloc[-1], full["reports"].iloc[-13]) if len(full) > 12 else "n/a"
        notes.append(f"FDA device {b}: {int(full['reports'].iloc[-1]):,} adverse-event reports in {full['time'].iloc[-1]} ({yoy} YoY)")
        time.sleep(0.5)
    return notes


def check_fda_recalls(t, cfg):
    cfg = {"company": cfg} if isinstance(cfg, str) else cfg
    try:
        df = gov.fda_recalls(cfg["company"], kind=cfg.get("kind", "drug"))
    except Exception as e:
        if "404" in str(e):   # openFDA answers 404 when nothing matches
            return [f"FDA recalls ({cfg['company']}): none on file"]
        raise
    if df.empty:
        return [f"FDA recalls ({cfg['company']}): none on file"]
    existed = os.path.exists(_path(t, "fda_recalls.csv"))
    n_new = upsert(t, "fda_recalls.csv", df, keys=["date", "product"])
    return [f"FDA recalls ({cfg['company']}): {n_new} new" + ("" if existed else " (first run)")]


def check_trials(t, cfg):
    cfg = {"sponsor": cfg} if isinstance(cfg, str) else cfg
    df = gov.clinical_trials(sponsor=cfg.get("sponsor"), condition=cfg.get("condition"), max_studies=cfg.get("max", 2000))
    if df.empty:
        raise RuntimeError("no trials returned")
    prev = snapshot(t, "trials", df)
    append(t, "trials_status_counts.csv", df["status"].value_counts().rename_axis("status").reset_index(name="trials"))
    if prev.empty:
        return [f"Clinical trials: {len(df)} studies saved (first snapshot)"]
    changes = []
    old = prev.set_index("nct_id")
    for _, r in df.iterrows():
        nid = r["nct_id"]
        if nid not in old.index:
            changes.append({"nct_id": nid, "title": r["title"], "field": "NEW TRIAL", "old": None, "new": r["status"]})
            continue
        o = old.loc[nid]
        if isinstance(o, pd.DataFrame):
            o = o.iloc[0]
        for field in ("status", "primary_completion", "enrollment", "phase", "why_stopped"):
            a, b = str(o.get(field)), str(r.get(field))
            if a.replace(".0", "") != b.replace(".0", "") and not (a in ("nan", "None") and b in ("nan", "None")):
                changes.append({"nct_id": nid, "title": r["title"], "field": field, "old": a, "new": b})
    ch = pd.DataFrame(changes)
    append(t, "trials_changes.csv", ch)
    if ch.empty:
        return [f"Clinical trials: {len(df)} studies, no changes since last run"]
    notes = [f"Clinical trials: {len(ch)} changes ({', '.join(f'{n} {k}' for k, n in ch['field'].value_counts().items())})"]
    for _, c in ch[ch["field"].isin(["status", "primary_completion", "why_stopped"])].head(6).iterrows():
        notes.append(f"  - {c['nct_id']} {str(c['title'])[:60]}: {c['field']} {c['old']} -> {c['new']}")
    return notes


def check_federal(t, cfg):
    cfg = {"recipient": cfg} if isinstance(cfg, str) else cfg
    who = cfg["recipient"]
    q = gov.federal_spending_by_quarter(who, start="2018-10-01")
    upsert(t, "federal_spending_quarterly.csv", q, keys=["fiscal_year", "quarter"])
    aw = gov.federal_awards(who, start=(TODAY - dt.timedelta(days=365)).isoformat())
    n_new = upsert(t, "federal_awards.csv", aw, keys=["Award ID"]) if len(aw) else 0
    note = "Federal contracts: "
    if len(q):
        last = q.iloc[-1]
        note += f"FY{last['fiscal_year']} Q{last['quarter']} ${last['obligated_usd'] / 1e6:,.1f}M obligated so far; "
    return [note + f"{n_new} awards not seen before"]


PRICE = re.compile(r"\$\s?(\d{1,5}(?:,\d{3})*(?:\.\d{2})?)(?![\d])")


def check_pages(t, pages):
    from bs4 import BeautifulSoup
    notes, rows = [], []
    old = _read(_path(t, "pages.csv"))
    for p in _list(pages):
        p = {"url": p} if isinstance(p, str) else p
        url = p["url"]
        html = common.get(url, headers={"Accept": "text/html"}, timeout=45).text
        soup = BeautifulSoup(html, "html.parser")
        for tag in soup(["script", "style", "noscript", "template", "svg"]):
            tag.decompose()
        text = " ".join((" ".join(el.get_text(" ") for el in soup.select(p["css"])) if p.get("css") else soup.get_text(" ")).split())
        digest = hashlib.sha1(text.encode()).hexdigest()[:12]
        prices = sorted({float(x.replace(",", "")) for x in PRICE.findall(text) if float(x.replace(",", "")) >= 0.5})
        row = {"url": url, "chars": len(text), "text_hash": digest,
               "prices": ", ".join(f"{x:g}" for x in prices[:30]) or None,
               "min_price": min(prices) if prices else None, "max_price": max(prices) if prices else None}
        for k in p.get("keywords", []):
            row[f"count: {k}"] = text.lower().count(k.lower())
        rows.append(row)
        prev = old[old["url"] == url].tail(1) if not old.empty else old
        changed = prev.empty or prev.iloc[0]["text_hash"] != digest
        if changed:   # keep the page text whenever it changes, so you can diff wording later
            slug = re.sub(r"[^a-z0-9]+", "_", url.lower().split("//")[-1])[:80]
            folder = _path(t, os.path.join("snapshots", "pages", slug))
            os.makedirs(folder, exist_ok=True)
            with open(os.path.join(folder, f"{RUN_DATE}.txt"), "w") as fh:
                fh.write(text)
        status = "first snapshot" if prev.empty else ("CHANGED" if changed else "unchanged")
        extra = ""
        if not prev.empty and changed and str(prev.iloc[0].get("prices")) != str(row["prices"]):
            extra = f"; prices were [{prev.iloc[0].get('prices')}] now [{row['prices']}]"
        notes.append(f"Page {url}: {status}{extra}")
        time.sleep(1)
    append(t, "pages.csv", pd.DataFrame(rows))
    return notes


CHECKS = {
    "jobs": check_jobs, "app": check_app, "play": check_play, "wikipedia": check_wikipedia,
    "trends": check_trends, "reddit": check_reddit, "edgar": check_edgar, "fda": check_fda,
    "fda_devices": check_fda_devices, "dart": check_dart, "fda_recalls": check_fda_recalls, "trials": check_trials, "federal": check_federal, "pages": check_pages,
}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="Run the weekly alt-data watchers.")
    ap.add_argument("--only", help="comma-separated tickers to run (default: all)")
    ap.add_argument("--checks", help="comma-separated checks to run (default: all listed in the watchlist)")
    ap.add_argument("--watchlist", default=os.path.join(ROOT, "watchlist.yaml"))
    args = ap.parse_args()

    with open(args.watchlist) as fh:
        wl = yaml.safe_load(fh) or {}
    only = {x.strip().upper() for x in args.only.split(",")} if args.only else None
    want = {x.strip() for x in args.checks.split(",")} if args.checks else None

    os.makedirs(DATA, exist_ok=True)
    report = [f"# Alt-data watch report, {RUN_DATE}", ""]
    log = []
    for co in wl.get("companies", []):
        t = str(co["ticker"]).upper()
        if only and t not in only:
            continue
        report += [f"## {t}", ""]
        for name, fn in CHECKS.items():
            if name not in co or co[name] in (None, False, []) or (want and name not in want):
                continue
            print(f"\n=== {t} / {name} ===", flush=True)
            started = time.time()
            try:
                notes = fn(t, co[name]) or []
                status, msg = "PASS", ""
                for n in notes:
                    print("  " + n)
                report += [f"- {n}" if not n.startswith("  ") else f"  {n.strip()}" for n in notes]
            except Exception as e:
                status, msg = "FAIL", f"{type(e).__name__}: {e}"[:300]
                traceback.print_exc(limit=3)
                report.append(f"- {name}: FAILED this run ({msg[:150]})")
            log.append({"run_date": RUN_DATE, "ticker": t, "check": name, "status": status,
                        "seconds": round(time.time() - started, 1), "message": msg})
        report.append("")

    lg = pd.DataFrame(log)
    if lg.empty:
        print("Nothing ran. Check watchlist.yaml (and --only / --checks).")
        return 1
    old = _read(os.path.join(DATA, "run_log.csv"))
    if not old.empty:
        old = old[old["run_date"].astype(str) != RUN_DATE] if not (only or want) else old
    pd.concat([old, lg], ignore_index=True).to_csv(os.path.join(DATA, "run_log.csv"), index=False)

    fails = lg[lg["status"] == "FAIL"]
    report.insert(2, f"{len(lg) - len(fails)} of {len(lg)} checks passed."
                     + (" Failed: " + ", ".join(fails["ticker"] + "/" + fails["check"]) if len(fails) else "") + "\n")
    text = "\n".join(report) + "\n"
    if not (only or want):   # partial test runs don't overwrite the weekly report
        os.makedirs(os.path.join(DATA, "reports"), exist_ok=True)
        with open(os.path.join(DATA, "reports", f"{RUN_DATE}.md"), "w") as fh:
            fh.write(text)
        with open(os.path.join(DATA, "LATEST.md"), "w") as fh:
            fh.write(text)
    print("\n" + text)
    # Only report failure to GitHub if EVERYTHING failed (one flaky website shouldn't count).
    return 1 if len(fails) == len(lg) else 0


if __name__ == "__main__":
    sys.exit(main())
