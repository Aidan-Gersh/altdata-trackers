"""Offline test for traffic_watch.py (no internet): fake history in a temp folder -> report + why box.
Run:  python examples/test_traffic.py
"""
import os
import shutil
import sys
import tempfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import traffic_watch as tw  # noqa: E402
import why  # noqa: E402


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        raise SystemExit(1)


check(tw.parse_count("2.6M") == 2_600_000 and tw.parse_count("12,345") == 12345 and tw.parse_count("100M+") == 100_000_000,
      "parse_count reads 2.6M / 12,345 / 100M+")
check(tw.parse_app_page("Airbnb  4.8 • 2.6M Ratings  Free") == (4.8, 2_600_000), "parse_app_page new App Store layout")
check(tw.parse_app_page("Customer Ratings 12,345 Ratings")[1] == 12345, "parse_app_page old layout")
check(tw.norm_name("Uber Technologies, Inc.") == tw.norm_name("UBER TECHNOLOGIES INC"), "norm_name matches SEC style")
check(tw.ticker_for("Hinge, Inc.", {"Hinge, Inc.": "MTCH"}, {}) == "MTCH", "manual developer map")
check(tw.ticker_for("DoorDash, Inc.", {}, {"doordash": "DASH"}) == "DASH", "automatic SEC name match")

cfg = tw.load(str(ROOT / "traffic.yaml"))
real_podd = next(c for c in cfg["companies"] if c["ticker"] == "PODD")
assert real_podd.get("clean_from"), "PODD should skip the iPhone launch wave (clean_from)"
cfg_clean = {"companies": [dict(c) for c in cfg["companies"]]}
for c in cfg["companies"]:      # main test: plain 12-month comparison
    c.pop("clean_from", None)
    c.pop("caveat", None)
tmp = tempfile.mkdtemp()
old_cwd = os.getcwd()
os.chdir(tmp)
try:
    os.makedirs(tw.OUT)
    today = pd.Timestamp("2026-12-16")
    days = pd.date_range(today - pd.Timedelta(days=40), today)
    # Omnipod 5: ~70 new ratings a day, then 140/day in the last week (a jump)
    cnt, rows = 2000, []
    for d in days:
        cnt += 140 if d > today - pd.Timedelta(days=7) else 70
        rows.append({"date": d.date(), "ticker": "PODD", "store": "apple", "app_id": "1528575090", "name": "Omnipod 5 App",
                     "rating": 3.5, "rating_count": cnt, "version": "2.4", "url": "https://apps.apple.com/us/app/omnipod-5-app/id1528575090"})
    inst = 5_000_000
    for d in days:
        inst += 2000 if d > today - pd.Timedelta(days=7) else 4000   # Tinder Play installs slowing
        rows.append({"date": d.date(), "ticker": "MTCH", "store": "play", "app_id": "com.tinder", "name": "Tinder",
                     "rating": 3.9, "rating_count": 6_000_000, "installs": inst})
    pd.DataFrame(rows).to_csv(f"{tw.OUT}/apps_daily.csv", index=False)
    resolved = pd.DataFrame([{"ticker": "PODD", "store": "apple", "query": "Omnipod 5", "app_id": "1528575090",
                              "name": "Omnipod 5 App", "developer": "Insulet Corporation", "genre_id": "6020", "genre": "Medical"},
                             {"ticker": "MTCH", "store": "play", "query": "Tinder", "app_id": "com.tinder", "name": "Tinder",
                              "developer": "Tinder", "genre_id": "", "genre": "Dating"}])
    # charts: Omnipod climbs in Medical; DoorDash jumps on overall grossing
    ch = []
    for d in pd.date_range(today - pd.Timedelta(days=13), today):
        recent = d > today - pd.Timedelta(days=7)
        ch.append({"date": d.date(), "chart": "topfreeapplications", "genre_id": "6020", "genre": "Medical",
                   "rank": 12 if recent else 30, "app_id": "1528575090", "name": "Omnipod 5 App", "developer": "Insulet Corporation", "ticker": "PODD"})
        ch.append({"date": d.date(), "chart": "topgrossingapplications", "genre_id": "", "genre": "Overall",
                   "rank": 20 if recent else 60, "app_id": "719972451", "name": "DoorDash", "developer": "DoorDash, Inc.", "ticker": "DASH"})
    pd.DataFrame(ch).to_csv(f"{tw.OUT}/chart_history.csv", index=False)
    # web: vitacoco.com improving, airbnb flat
    web = []
    for d in pd.date_range(today - pd.Timedelta(days=35), today):
        web.append({"ticker": "COCO", "domain": "vitacoco.com", "date": d.date(), "rank": 80000 if d > today - pd.Timedelta(days=7) else 120000})
        web.append({"ticker": "ABNB", "domain": "airbnb.com", "date": d.date(), "rank": 300})
    pd.DataFrame(web).to_csv(f"{tw.OUT}/web_ranks.csv", index=False)
    # Wayback back-history for Omnipod: ratings grew fast, revenue (faked) slower
    bf = [{"ticker": "PODD", "app_id": "1528575090", "name": "Omnipod 5 App", "date": d, "timestamp": d.replace("-", "") + "000000",
           "rating": 3.6, "rating_count": c, "snapshot": "x"}
          for d, c in [("2024-11-20", 200), ("2025-12-10", 600), ("2026-12-01", 2000)]]
    pd.DataFrame(bf).to_csv(f"{tw.OUT}/backfill_apple.csv", index=False)
    tw.edgar.financial_series = lambda t, c: pd.DataFrame(
        {"end": pd.date_range("2024-12-31", periods=8, freq="QE"), "Revenues": [100, 105, 110, 115, 120, 126, 132, 138]})
    rv = pd.DataFrame([{"date": str(today - pd.Timedelta(days=i % 6)), "rating": 1 if i % 2 else 5, "title": f"t{i}",
                        "text": "pod failure, support was slow" if i % 2 else "great", "version": "2.4",
                        "ticker": "PODD", "app_id": "1528575090", "app": "Omnipod 5 App"} for i in range(30)])
    rv.to_csv(f"{tw.OUT}/reviews.csv", index=False)

    log = [{"step": "fake", "ok": True, "note": "offline test"}]
    md = tw.report(cfg, resolved, today.date(), log)
    box = why.explain("traffic", md, why.load_rules(ROOT / "why.yaml"), stats={})
    out = why.insert(md, box)
    print(out)
    check("+100% vs prior 4-week average" in md, "ratings jump measured (+100%)")
    check("-50% vs prior 4-week average" in md, "Play installs slowdown measured (-50%)")
    check("climbed 18 places" in md, "Omnipod Medical chart climb")
    check("**DASH** DoorDash climbed 40 places on Top Grossing" in md, "market screen finds DoorDash")
    check("improved 33% vs a month ago" in md, "web rank change")
    check("gap" in md and "**PODD**: new ratings" in md, "ratings vs revenue line")
    check("Downloads speeding up" in box and "Downloads slowing" in box, "why box: download signals")
    check("Public-company app surging on Top Grossing" in box, "why box: market screen")
    check("Website traffic rising" in box, "why box: web")
    check("Downloads growing faster than revenue" in box, "why box: ratings vs revenue")
    rc = tw.ratings_vs_revenue(resolved, [], cfg_clean)
    podd = rc[rc["ticker"] == "PODD"].iloc[0]
    check(int(podd["window_months"]) == 6 and "uses data from 2025-07-01" in podd["note"],
          "clean_from: PODD switches to a 6-month comparison after the launch wave")
    print("\nAll traffic tests passed.")
finally:
    os.chdir(old_cwd)
    shutil.rmtree(tmp)
