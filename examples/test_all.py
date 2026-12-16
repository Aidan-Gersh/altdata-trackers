"""
test_all.py: run every scraper once on real companies and print PASS/FAIL.

Run it from the altdata-toolkit folder:
    python3 examples/test_all.py

Use it any time something seems broken: websites change, and this tells you which piece.
"""
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from altdata import jobs, apps, attention, reddit, edgar, gov, wayback

results = []


def check(name, fn):
    print(f"\n=== {name} ===")
    try:
        summary = fn()
        print("PASS:", summary)
        results.append((name, "PASS", summary))
    except Exception as e:
        traceback.print_exc(limit=2)
        results.append((name, "FAIL", f"{type(e).__name__}: {e}"[:200]))


def t_jobs():
    df = jobs.find_board("airbnb")
    assert len(df) > 0, "no jobs"
    print(jobs.summarize(df).head(5).to_string(index=False))
    return f"Airbnb: {len(df)} open jobs on {df['source'].iloc[0]}"


def t_lever():
    df = jobs.lever("palantir")
    assert len(df) > 0
    return f"Palantir (Lever): {len(df)} jobs"


def t_ashby():
    df = jobs.ashby("notion")
    assert len(df) > 0
    return f"Notion (Ashby): {len(df)} jobs"


def t_apps():
    a = apps.find_app("Airbnb")
    assert len(a) > 0
    top = a.iloc[0]
    r = apps.apple_reviews(top["app_id"], pages=3)
    assert len(r) > 0, "no reviews"
    rank = apps.rank_of(top["app_id"], genre_id=top["genre_id"])
    return f"{top['name']}: {top['rating']:.2f} stars, {top['rating_count']:,} ratings, {len(r)} recent reviews, category rank {rank}"


def t_play():
    d, r = apps.google_play("com.airbnb.android", n_reviews=100)
    return f"Google Play Airbnb installs {d['installs'].iloc[0]}, {len(r)} reviews"


def t_wiki():
    w = attention.compare_wikipedia(["Airbnb", "Vrbo"], start="2023-01-01")
    assert len(w) > 0
    last = w.iloc[-2]
    return f"Wikipedia monthly views {last['date'].date()}: Airbnb {last['Airbnb']:,}, Vrbo {last['Vrbo']:,}"


def t_trends():
    g = attention.google_trends(["Airbnb", "Vrbo"], timeframe="today 12-m")
    assert len(g) > 0
    return f"Google Trends rows: {len(g)}; latest Airbnb={g['Airbnb'].iloc[-1]}, Vrbo={g['Vrbo'].iloc[-1]}"


def t_reddit():
    p = reddit.arctic_posts("airbnb_hosts", start="2025-01-01", end="2025-02-01", max_posts=300)
    assert len(p) > 0, "Arctic Shift returned nothing (its servers may be busy; retry later)"
    return f"Arctic Shift: {len(p)} r/airbnb_hosts posts in Jan 2025"


def t_reddit_live():
    p = reddit.search("Airbnb cleaning fee", max_posts=100)
    assert len(p) > 0
    return f"{len(p)} live Reddit posts, newest {p['date'].max()} (needs Reddit key)"


def t_edgar_fts():
    h = edgar.full_text_search('"Airbnb"', forms="10-K", start="2025-01-01", max_hits=200)
    assert len(h) > 0
    others = h[h["cik"] != edgar.cik_for("ABNB")]
    return f"{len(h)} 10-Ks since 2025 mention Airbnb ({others['company'].nunique()} other companies)"


def t_edgar_xbrl():
    t = edgar.compare_growth("ABNB", ["Revenues", "AccountsReceivableNetCurrent"])
    assert len(t) > 4
    print(t.tail(4).to_string(index=False))
    return f"ABNB XBRL: {len(t)} quarters, latest {t['end'].max().date()}"


def t_edgar_filings():
    f = edgar.recent_filings("ABNB", forms=["8-K"], limit=5)
    assert len(f) > 0
    return f"latest ABNB 8-K filed {f['filed'].iloc[0]}"


def t_fda():
    m = gov.fda_adverse_events_by_month("MOUNJARO", start="2023-01-01")
    assert len(m) > 0
    rc = gov.fda_recalls("Pfizer", limit=20)
    return f"Mounjaro: {m['reports'].sum():,} adverse-event reports since 2023; Pfizer recalls pulled: {len(rc)}"


def t_trials():
    ct = gov.clinical_trials(sponsor="Eli Lilly", max_studies=200)
    assert len(ct) > 0
    return f"{len(ct)} Eli Lilly trials; {(ct['status'] == 'RECRUITING').sum()} recruiting"


def t_usaspending():
    q = gov.federal_spending_by_quarter("PALANTIR", start="2023-10-01")
    a = gov.federal_awards("PALANTIR", limit=10)
    assert len(q) > 0
    return f"Palantir: ${q['obligated_usd'].sum()/1e6:,.0f}M federal contract $ since FY24; top award {a['Award Amount'].iloc[0]:,.0f}"


def t_permits():
    p = gov.city_permits("chicago", "Starbucks", limit=100)
    assert len(p) > 0
    return f"{len(p)} Chicago permits mention Starbucks"


def t_wayback():
    s = wayback.snapshots("chipotle.com", start_year=2023)
    assert len(s) > 0
    t = wayback.track("https://www.netflix.com/signup/planform", start_year=2024, max_snapshots=3)
    return f"{len(s)} monthly Chipotle snapshots; Netflix plan page prices found: {t['prices'].dropna().tolist()[:2] or 'none (JS-heavy page)'}"


for name, fn in [("Jobs: Greenhouse", t_jobs), ("Jobs: Lever", t_lever), ("Jobs: Ashby", t_ashby),
                 ("Apple App Store", t_apps), ("Google Play", t_play),
                 ("Wikipedia views", t_wiki), ("Google Trends", t_trends), ("Reddit (Arctic Shift)", t_reddit), ("Reddit live API", t_reddit_live),
                 ("EDGAR full-text search", t_edgar_fts), ("EDGAR XBRL line items", t_edgar_xbrl),
                 ("EDGAR recent filings", t_edgar_filings), ("openFDA", t_fda),
                 ("ClinicalTrials.gov", t_trials), ("USAspending", t_usaspending),
                 ("City permits (Chicago)", t_permits), ("Wayback Machine", t_wayback)]:
    check(name, fn)

print("\n\n================ SUMMARY ================")
for name, status, msg in results:
    print(f"{status:4}  {name:26}  {msg}")
