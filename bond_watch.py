"""
bond_watch.py: weekly distressed bond prices (where the market thinks the fulcrum is).

WHAT IT DOES, in plain words
    Every corporate bond trade in the US is reported to FINRA's TRACE system, and FINRA shows
    the last trade price of every bond for free on finra.org. This script reads that same free
    public data once a week and answers three questions:

      1. WHO IS DISTRESSED? Every bond that traded in the last 10 days at or below 80 cents on
         the dollar (the rule of thumb for "distressed"). Grouped by company, worst first.
      2. WHERE IS THE FULCRUM? For each distressed company it lists ALL its bonds side by side,
         shortest maturity first, with price and yield. Bonds near par (90+) are expected to be
         paid in full; bonds at 20-70 are usually where the fulcrum sits (the class that gets
         the equity in a restructuring); bonds under 20 are expected to get little or nothing.
         TRACE doesn't say which bonds are secured, so check the 10-K debt note before calling it.
      3. WHAT MOVED? Price change vs last week for every distressed bond, plus companies whose
         Moody's or S&P rating changed (saved for ratings_watch.py).

    It always includes the companies on your watchlist, the top of this week's distressed list
    (distress.py) and any issuers you add in credit.yaml, even if their bonds are fine.

OUTPUT (data/bonds/)
    LATEST.md           this week's report (also in the Monday digest email)
    reports/            every past week
    prices.csv          every week's price for every distressed / watched bond (the history)
    issuers_latest.csv  this week's issuer summary (open in Excel)
    ratings_snapshot.csv  each issuer's Moody's / S&P rating this week (to spot changes)
    rating_changes.csv  every rating change ever detected (ratings_watch.py shows them)
    run_log.csv         did the FINRA download work

Source: FINRA's free public TRACE data service (the one behind finra.org > Finra Data >
Fixed Income > Corporate and Agency), asked the same way those pages ask. No key, no Claude credits. Settings: credit.yaml "bonds:".
    python bond_watch.py              # normal run
    python bond_watch.py --dry-run    # print, save nothing
"""
import argparse
import datetime as dt
import os
import re
import sys
import time

import pandas as pd
import requests
import yaml

from bankruptcy_watch import cell, load, stem, TODAY

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "bonds")
TRACE = "https://services-dynarep.ddwa.finra.org/public/reporting/v2/data/group/FixedIncomeMarket/name/"
DATASET = "CorporateAndAgencySecurities"   # the first visit (gets the cookie token)
QUERY_DATASET = "corporateAndAgencySecurities"   # the data query (FINRA's name is case-sensitive)
# FINRA's data service only answers requests that look like they come from its own bond pages on
# finra.org (the owner OK'd sending the same headers those pages send, Dec 15 2026).
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/140.0.0.0 Safari/537.36")
PAGE_HEADERS = {"Origin": "https://www.finra.org",
                "Referer": "https://www.finra.org/finra-data/fixed-income/corp-and-agency/trade"}
FIELDS = ["cusip", "issueSymbolIdentifier", "issuerName", "productSubTypeCode", "couponRate", "maturityDate",
          "isConvertible", "is144A", "industryGroup", "traceGradeCode", "moodysRating", "moodyRatingDate",
          "standardAndPoorsRating", "standardAndPoorsRatingDate", "lastSalePrice", "lastSaleYield",
          "lastTradeDate", "priceChangePercent"]
PRICE_COLS = ["run_date", "cusip", "symbol", "issuer", "coupon", "maturity", "price", "yield", "last_trade",
              "moodys", "sp", "convertible"]
CHANGE_COLS = ["detected", "issuer", "agency", "old", "new", "direction", "rating_date", "price"]

STRUCTURED_NOTES = re.compile(r"\bFINL?\.? (?:LLC|CO|CORP)\b|RAPID ISSUANCE|MEDIUM TERM|BOOK ENTRY|\bMTN\b|"
                              r"\bBK\b|\bBANK\b|BANCORP|STRUCTURED", re.I)

# Rating scales, best to worst, so we can tell an upgrade from a downgrade.
SP_SCALE = ["AAA", "AA+", "AA", "AA-", "A+", "A", "A-", "BBB+", "BBB", "BBB-", "BB+", "BB", "BB-", "B+", "B", "B-",
            "CCC+", "CCC", "CCC-", "CC", "C", "SD", "D"]
MD_SCALE = ["Aaa", "Aa1", "Aa2", "Aa3", "A1", "A2", "A3", "Baa1", "Baa2", "Baa3", "Ba1", "Ba2", "Ba3", "B1", "B2", "B3",
            "Caa1", "Caa2", "Caa3", "Ca", "C"]


class Trace:
    """A session on FINRA's public TRACE data service. The service hands every visitor a
    cookie token on the first request and expects it back on later ones (standard web
    security, the same thing a browser does on finra.org)."""

    def __init__(self):
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": UA, "Accept": "application/json"})
        r = self.s.get(TRACE + DATASET, timeout=60)
        self.token = self.s.cookies.get("XSRF-TOKEN", "")
        print(f"FINRA first visit: HTTP {r.status_code}, token issued: {bool(self.token)}")

    def page(self, payload, offset, limit=5000):
        h = {"Content-Type": "application/json", "Accept": "application/json, text/plain, */*", **PAGE_HEADERS}
        if self.token:
            h["X-XSRF-TOKEN"] = self.token
        for attempt in range(3):
            r = self.s.post(TRACE + QUERY_DATASET, json={**payload, "offset": offset, "limit": limit}, headers=h, timeout=120)
            if r.status_code in (429, 502, 503, 524) and attempt < 2:
                time.sleep(5 * (attempt + 1))
                continue
            break
        if r.status_code == 404 and offset == 0 and not getattr(self, "_tried", False):
            self._tried = True   # try the other spelling of the dataset name once
            r = self.s.post(TRACE + DATASET, json={**payload, "offset": offset, "limit": limit}, headers=h, timeout=120)
            print(f"FINRA retry with {DATASET}: HTTP {r.status_code}")
        if r.status_code != 200:
            raise RuntimeError(f"FINRA answered HTTP {r.status_code}: {r.text[:200]}")
        body = r.json()
        if body.get("status") != "success":
            raise RuntimeError(f"FINRA refused the query: {body.get('statusMessage') or body.get('status')}")
        ret = body.get("returnBody") or {}
        data = ret.get("data")
        import json
        rows = json.loads(data) if isinstance(data, str) and data.strip() else (data or [])
        total = (ret.get("headers") or {}).get("Record-Total") or [len(rows)]
        return rows, int(total[0])

    def query(self, payload, max_rows=60000):
        rows, off = [], 0
        while off < max_rows:
            got, total = self.page(payload, off)
            rows += got
            off += len(got)
            if not got or off >= total:
                break
            time.sleep(0.5)
        return rows


def compare(field, value, op):
    return {"fieldName": field, "fieldValue": str(value), "compareType": op}


def to_frame(rows):
    df = pd.DataFrame(rows)
    for c in FIELDS:
        if c not in df.columns:
            df[c] = None
    for c in ("lastSalePrice", "lastSaleYield", "couponRate", "priceChangePercent"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    for c in ("maturityDate", "lastTradeDate", "moodyRatingDate", "standardAndPoorsRatingDate"):
        df[c] = df[c].astype(str).str[:10].replace({"None": "", "nan": ""})
    for c in ("moodysRating", "standardAndPoorsRating", "issuerName"):
        df[c] = df[c].fillna("").astype(str).str.strip()
    df["isConvertible"] = df["isConvertible"].astype(str).str.upper().isin(["Y", "TRUE", "1"])
    return df


def mode(s):
    s = s[s != ""]
    return s.mode().iloc[0] if not s.empty else ""


def _clean_rating(r):
    return re.sub(r"\s*\(.*|\*.*|/.*|u$", "", str(r or "")).strip()   # drop "(P)", "*-", "/A-1"


def is_junk(r, scale, first_junk):
    r = _clean_rating(r)
    return r in scale and scale.index(r) >= scale.index(first_junk)


def direction(old, new, scale):
    o, n = _clean_rating(old), _clean_rating(new)
    if o in scale and n in scale:
        return "Downgrade" if scale.index(n) > scale.index(o) else "Upgrade"
    return "Changed"


def watch_names(cfg):
    """Issuer names to always show: watchlist companies, top distressed list, credit.yaml extras."""
    names = {}
    try:
        with open(os.path.join(ROOT, "watchlist.yaml")) as f:
            tick = [c.get("ticker", "") for c in (yaml.safe_load(f) or {}).get("companies", [])]
        r = requests.get("https://www.sec.gov/files/company_tickers.json", timeout=30,
                         headers={"User-Agent": f"altdata-watchers {os.environ.get('ALTDATA_CONTACT', 'student research')}"})
        t = pd.DataFrame(r.json().values())
        hit = t[t["ticker"].str.upper().isin([x.upper() for x in tick])]
        os.makedirs(OUT, exist_ok=True)
        hit.rename(columns={"title": "name"})[["ticker", "name"]].to_csv(os.path.join(OUT, "watchlist_names.csv"), index=False)
        for _, x in hit.iterrows():
            names[x["title"]] = f"watchlist ({x['ticker']})"
    except Exception as e:
        print("watchlist names skipped:", e)
    p = os.path.join(ROOT, "data", "distress", "ranking_latest.csv")
    if os.path.exists(p):
        d = pd.read_csv(p).fillna("")
        d = d[pd.to_numeric(d["public_float"], errors="coerce").fillna(0) >= float(cfg.get("distress_min_float_usd", 50e6))]
        d = d[pd.to_numeric(d["score"], errors="coerce").fillna(0) >= 7]   # real distress only
        for _, x in d.head(int(cfg.get("distress_top_n", 30))).iterrows():
            names[x["company"]] = f"distress list ({x['ticker']})"
    # live restructuring cases from the war room (warroom.py), so their bonds are priced even
    # when they trade above the distressed cut-off (e.g. the senior secured notes of a bankrupt company)
    p = os.path.join(ROOT, "data", "warroom", "cases.csv")
    if os.path.exists(p):
        try:
            w = pd.read_csv(p, dtype=str).fillna("")
            w = w[w["last_seen"] == w["last_seen"].max()]
            w["score"] = pd.to_numeric(w["score"], errors="coerce").fillna(0)
            for _, x in w.sort_values("score", ascending=False).head(int(cfg.get("warroom_top_n", 20))).iterrows():
                for n in [x["name"]] + [a.strip() for a in x.get("bond_names", "").split(";") if a.strip()]:
                    names.setdefault(n, f"war room ({x['stage']})")
        except Exception as e:
            print("war room names skipped:", e)
    for n in cfg.get("issuers", []) or []:
        names[n] = "credit.yaml"
    return names


def issuer_filter(name):
    words = [w for w in re.sub(r"[^\w ]", " ", stem(name)).split() if len(w) > 1][:2]
    return [{"searchValue": w, "fuzzy": False, "synonym": False, "fields": [{"name": "issuerName", "boost": 1}]}
            for w in words]


def ladder(g):
    g = g.sort_values("maturityDate")
    parts = []
    for _, b in g.head(8).iterrows():
        cv = " cv" if b["isConvertible"] else ""
        y = f", {b['lastSaleYield']:.0f}%" if pd.notna(b["lastSaleYield"]) and b["lastSaleYield"] < 500 else ""
        cpn = f"{b['couponRate']:.2f}%" if pd.notna(b["couponRate"]) else "n/a"
        parts.append(f"{cpn} '{str(b['maturityDate'])[2:4]}{cv}: **{b['lastSalePrice']:.0f}**{y}")
    more = f" (+{len(g) - 8} more)" if len(g) > 8 else ""
    return "; ".join(parts) + more


def zone(p):
    if p >= 90:
        return "near par (expected to be paid)"
    if p >= 70:
        return "stressed"
    if p >= 20:
        return "fulcrum zone"
    return "deep out of the money"


def run(cfg, dry):
    tr = Trace()
    today = TODAY.isoformat()
    recent = (TODAY - dt.timedelta(days=int(cfg.get("recent_trade_days", 10)))).isoformat()
    month = (TODAY - dt.timedelta(days=30)).isoformat()
    health = [("FINRA token", "issued" if tr.token else "not issued (trying without)")]

    # 1. Every bond that traded in the last 30 days and hasn't matured: prices + ratings.
    base = {"fields": FIELDS, "sortFields": ["lastSalePrice"],
            "compareFilters": [compare("lastTradeDate", month, "GTE"), compare("maturityDate", today, "GREATER")]}
    allb = to_frame(tr.query(base, max_rows=int(cfg.get("max_bonds", 80000))))
    allb = allb[allb["issuerName"] != ""]
    # Banks' structured notes (market-linked, often zero coupon) trade at odd prices for reasons
    # that have nothing to do with credit risk, so leave them out.
    note = allb["issuerName"].str.contains(STRUCTURED_NOTES) | (allb["industryGroup"].fillna("").astype(str) == "BANK")
    allb = allb[~note]
    allb = allb[allb["lastSalePrice"] > 0.5]   # prints at ~0 are reporting errors, not prices
    health.append(("FINRA bonds traded in last 30 days", f"{len(allb):,} bonds"))

    # 2. Names to always show (some may have no bond trading under 80).
    names = watch_names(cfg)
    watched = []
    for n, why in names.items():
        f = issuer_filter(n)
        if not f:
            continue
        pats = [re.compile(r"\b" + re.escape(w["searchValue"]) + r"\b") for w in f]
        first = f[0]["searchValue"]
        sub = allb[allb["issuerName"].str.lower().map(lambda x: x.startswith(first) and all(p.search(x) for p in pats))]
        if not sub.empty:
            sub = sub.assign(why=why)
            watched.append(sub)
    watched = pd.concat(watched).drop_duplicates("cusip") if watched else pd.DataFrame(columns=list(allb.columns) + ["why"])
    health.append(("Watched names with traded bonds", f"{watched['issuerName'].nunique()} of {len(names)}"))

    # 3. Distressed universe: traded in the last 10 days at <= max_price.
    maxp = float(cfg.get("max_price", 80))
    dist = allb[(allb["lastSalePrice"] <= maxp) & (allb["lastTradeDate"] >= recent) & (allb["lastSalePrice"] > 0)]
    if cfg.get("skip_convertibles", True):
        dist = dist[~dist["isConvertible"]]
    big = set(dist["issuerName"])
    # all bonds (any price) of each distressed issuer, for the fulcrum ladder
    ladders = allb[allb["issuerName"].isin(big) & ~(allb["isConvertible"] & cfg.get("skip_convertibles", True))]

    # 4. Week-over-week prices
    prices_p = os.path.join(OUT, "prices.csv")
    hist = load(prices_p, PRICE_COLS)
    keep = pd.concat([ladders, watched]).drop_duplicates("cusip")
    now = pd.DataFrame({"run_date": today, "cusip": keep["cusip"], "symbol": keep["issueSymbolIdentifier"],
                        "issuer": keep["issuerName"], "coupon": keep["couponRate"], "maturity": keep["maturityDate"],
                        "price": keep["lastSalePrice"].round(2), "yield": keep["lastSaleYield"].round(2),
                        "last_trade": keep["lastTradeDate"], "moodys": keep["moodysRating"],
                        "sp": keep["standardAndPoorsRating"], "convertible": keep["isConvertible"]})
    prev = hist[hist["run_date"] < today]
    last_px = {}
    if not prev.empty:
        lastrun = prev["run_date"].max()
        pv = prev[prev["run_date"] == lastrun]
        last_px = dict(zip(pv["cusip"], pd.to_numeric(pv["price"], errors="coerce")))

    # 5. Issuer summary
    rows = []
    for iss, g in ladders.groupby("issuerName"):
        d = g[g["lastSalePrice"] <= maxp]
        chg = [b["lastSalePrice"] - last_px[b["cusip"]] for _, b in g.iterrows() if b["cusip"] in last_px and pd.notna(last_px[b["cusip"]])]
        rows.append({"issuer": iss, "bonds": len(g), "distressed_bonds": len(d),
                     "lowest_price": round(g["lastSalePrice"].min(), 1), "median_price": round(g["lastSalePrice"].median(), 1),
                     "wk_change_pts": round(sum(chg) / len(chg), 1) if chg else None,
                     "moodys": mode(g["moodysRating"]), "sp": mode(g["standardAndPoorsRating"]),
                     "industry": mode(g["industryGroup"].fillna("").astype(str)),
                     "flag": names.get(next((n for n in names if stem(n) and stem(n) in stem(iss)), ""), ""),
                     "ladder": ladder(g)})
    iss = pd.DataFrame(rows)
    if not iss.empty:
        iss = iss.sort_values(["median_price"])

    # 6. Ratings snapshot + changes (issuer level, by the most common rating across its bonds)
    snap_p, chg_p = os.path.join(OUT, "ratings_snapshot.csv"), os.path.join(OUT, "rating_changes.csv")
    rated = allb[(allb["moodysRating"] != "") | (allb["standardAndPoorsRating"] != "")]
    snap = (rated.groupby("issuerName").agg(moodys=("moodysRating", mode), sp=("standardAndPoorsRating", mode),
                                            moodys_date=("moodyRatingDate", "max"), sp_date=("standardAndPoorsRatingDate", "max"),
                                            price=("lastSalePrice", "median")).reset_index())
    changes = []
    old = load(snap_p, ["issuerName", "moodys", "sp", "moodys_date", "sp_date", "price"])
    if not old.empty:
        o = old.set_index("issuerName")
        for _, r in snap.iterrows():
            if r["issuerName"] not in o.index:
                continue
            ob = o.loc[r["issuerName"]]
            for ag, col, dcol, scale in (("Moody's", "moodys", "moodys_date", MD_SCALE), ("S&P", "sp", "sp_date", SP_SCALE)):
                if r[col] and ob[col] and r[col] != ob[col]:
                    changes.append({"detected": today, "issuer": r["issuerName"], "agency": ag, "old": ob[col],
                                    "new": r[col], "direction": direction(ob[col], r[col], scale),
                                    "rating_date": r[dcol], "price": round(r["price"], 1)})
    health.append(("Rating snapshot", f"{len(snap):,} rated issuers; {len(changes)} changes vs last run"
                   + ("" if not old.empty else " (first run: changes start next week)")))
    allchg = pd.concat([load(chg_p, CHANGE_COLS), pd.DataFrame(changes, columns=CHANGE_COLS)], ignore_index=True)

    md = report(iss, watched, dist, changes, names, health, maxp)
    print(md)
    if dry:
        return
    os.makedirs(os.path.join(OUT, "reports"), exist_ok=True)
    pd.concat([hist[hist["run_date"] != today], now], ignore_index=True).to_csv(prices_p, index=False)
    iss.to_csv(os.path.join(OUT, "issuers_latest.csv"), index=False)
    snap.to_csv(snap_p, index=False)
    allchg.to_csv(chg_p, index=False)
    for p in (os.path.join(OUT, "LATEST.md"), os.path.join(OUT, "reports", f"{today}.md")):
        with open(p, "w") as f:
            f.write(md)
    log_p = os.path.join(OUT, "run_log.csv")
    pd.concat([load(log_p, ["run_date", "source", "result"]),
               pd.DataFrame([{"run_date": today, "source": s, "result": r} for s, r in health])]).to_csv(log_p, index=False)


def report(iss, watched, dist, changes, names, health, maxp):
    L = [f"# Distressed bond prices: {TODAY.isoformat()}", "",
         f"Every US corporate bond that traded in the last 10 days at or below {maxp:.0f} cents on the dollar "
         f"({len(dist):,} bonds from {dist['issuerName'].nunique():,} companies), from FINRA's free TRACE data. "
         "Prices are the last trade (cents per $1 of face value). Convertibles left out.", "",
         "**How to read a ladder:** each company's bonds, shortest maturity first. 90+ = market expects full "
         "repayment. 20-70 = the usual **fulcrum zone** (the class likely to get the equity in a restructuring). "
         "Under 20 = little or nothing expected. TRACE doesn't say which bonds are secured: check the 10-K debt "
         "note before you call the fulcrum.", ""]
    if not iss.empty:
        fl = iss[iss["flag"] != ""]
        if not fl.empty:
            L += ["## Your names (watchlist / distressed list) with distressed bonds", "",
                  "| Company | Why | Median px | Wk chg | Moody's / S&P | Bond ladder |", "|---|---|---|---|---|---|"]
            for _, r in fl.iterrows():
                L.append(f"| {cell(r['issuer'], 45)} | {r['flag']} | {r['median_price']} | {_chg(r['wk_change_pts'])} | "
                         f"{r['moodys'] or '-'} / {r['sp'] or '-'} | {r['ladder']} |")
            L.append("")
        movers = iss.dropna(subset=["wk_change_pts"])
        movers = movers[movers["wk_change_pts"].abs() >= 5].sort_values("wk_change_pts")
        if not movers.empty:
            L += ["## Biggest movers vs last week (average change, points)", "",
                  "| Company | Wk chg | Median px | Moody's / S&P |", "|---|---|---|---|"]
            for _, r in movers.head(15).iterrows():
                L.append(f"| {cell(r['issuer'], 45)} | {_chg(r['wk_change_pts'])} | {r['median_price']} | "
                         f"{r['moodys'] or '-'} / {r['sp'] or '-'} |")
            L.append("")
        main = iss[(iss["distressed_bonds"] >= 1) & (iss["bonds"] >= 2)].copy()
        rated = main["moodys"].map(lambda r: is_junk(r, MD_SCALE, "Ba1")) | main["sp"].map(lambda r: is_junk(r, SP_SCALE, "BB+"))
        live = main[(main["median_price"] >= 20) & (main["median_price"] <= 80) & rated]
        dead = main[main["median_price"] < 20]
        L += ["## Live restructuring candidates (best practice cases)", "",
              "Companies with 2+ bonds, a junk rating (below BBB- / Baa3), and a median bond price between 20 and 80: the market "
              "expects a haircut but not a wipeout, so the fulcrum question is open. Lowest price first.", "",
              "| Company | Industry | Bonds | Median px | Wk chg | Moody's / S&P | Bond ladder |",
              "|---|---|---|---|---|---|---|"]
        for _, r in live.head(30).iterrows():
            L.append(f"| {cell(r['issuer'], 40)} | {cell(r['industry'], 12)} | {r['bonds']} | {r['median_price']} | "
                     f"{_chg(r['wk_change_pts'])} | {r['moodys'] or '-'} / {r['sp'] or '-'} | {r['ladder']} |")
        if len(live) > 30:
            L.append(f"| ...{len(live) - 30} more in issuers_latest.csv | | | | | | |")
        L.append("")
        if not dead.empty:
            L += ["## Deep distress / already defaulted (median under 20)", "",
                  "Mostly companies already in default or bankruptcy (bonds trade on expected recovery).", "",
                  "| Company | Bonds | Median px | Moody's / S&P | Bond ladder |", "|---|---|---|---|---|"]
            for _, r in dead.head(15).iterrows():
                L.append(f"| {cell(r['issuer'], 40)} | {r['bonds']} | {r['median_price']} | "
                         f"{r['moodys'] or '-'} / {r['sp'] or '-'} | {r['ladder']} |")
            L.append("")
    if not watched.empty:
        w = watched[~watched["issuerName"].isin(set(iss["issuer"]) if not iss.empty else set())]
        if not w.empty:
            L += ["## Your names whose bonds are NOT distressed", "", "| Company | Why | Bonds | Median px | Moody's / S&P |",
                  "|---|---|---|---|---|"]
            for n, g in w.groupby("issuerName"):
                L.append(f"| {cell(n, 45)} | {g['why'].iloc[0]} | {len(g)} | {g['lastSalePrice'].median():.1f} | "
                         f"{mode(g['moodysRating']) or '-'} / {mode(g['standardAndPoorsRating']) or '-'} |")
            L.append("")
    if changes:
        L += [f"## Rating changes in the bond data ({len(changes)}): details in data/ratings/LATEST.md", ""]
    L += ["## How the scan went", "", "| Step | Result |", "|---|---|"] + [f"| {s} | {r} |" for s, r in health]
    L += ["", "Next step: pick a company, ask Claude to run the restructuring-analysis skill, and compare this "
              "ladder with its debt table. Bankruptcy filings are in data/bankruptcy/LATEST.md."]
    return "\n".join(L) + "\n"


def _chg(x):
    return "" if x is None or pd.isna(x) else f"{x:+.1f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    with open(os.path.join(ROOT, "credit.yaml")) as f:
        cfg = yaml.safe_load(f).get("bonds", {})
    try:
        run(cfg, args.dry_run)
    except Exception as e:
        os.makedirs(OUT, exist_ok=True)
        msg = (f"# Distressed bond prices: {TODAY.isoformat()}\n\nFAILED this week: could not read FINRA's bond "
               f"data ({type(e).__name__}: {str(e)[:200]}). The other trackers are unaffected.\n")
        print(msg)
        if not args.dry_run:
            with open(os.path.join(OUT, "LATEST.md"), "w") as f:
                f.write(msg)
        sys.exit(1)


if __name__ == "__main__":
    main()
