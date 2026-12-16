"""
contracts_patents_watch.py: weekly check of federal contracts and patents for every company
you follow, and what's new since last week.

WHAT IT DOES, in plain words
    For every ticker in watchlist.yaml (plus extra_tickers in contracts_patents.yaml):
      Contracts (USAspending.gov, no key needed)
        * new federal contracts, and existing ones that got bigger (modifications)
        * subcontracts: work it gets under someone else's prime contract
        * contract dollars per quarter, vs a year earlier (a revenue proxy)
      Patents (USPTO, free key needed, see CONTRACTS_PATENTS.md)
        * newly granted patents and newly published applications
        * applications filed per year (R&D intensity) and which technology classes the
          recent ones are in vs older ones (what they're moving into)
    Everything is remembered, so each week only shows what changed.

OUTPUT (all in data/contracts_patents/)
    LATEST.md         summary across all companies (goes in the Monday digest email)
    <TICKER>.md       full detail for one company: read this when starting a pitch
    awards.csv        every contract seen, with first_seen / last_seen and amount
    subawards.csv     every subcontract seen
    obligations.csv   contract $ per fiscal quarter (latest snapshot per company)
    patents.csv       every patent application seen, with first_seen
    patent_counts.csv applications filed / patents granted per year
    run_log.csv       what worked / failed each run

Free: runs on GitHub Actions every Monday (.github/workflows/contracts_patents.yml).
On your own computer:  python contracts_patents_watch.py
                       python contracts_patents_watch.py --only PLTR,LMT
"""
import argparse
import datetime as dt
import os
import sys
import traceback
from collections import Counter

import pandas as pd
import yaml

from altdata import contracts as C

ROOT = os.path.dirname(os.path.abspath(__file__))
RUN = dt.date.today()
DEBUG = os.environ.get("PATENT_DEBUG") == "1"


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
def sec_titles():
    """ticker -> SEC company title (used to guess the names the government/USPTO use)."""
    try:
        from altdata.supplychain import ticker_table
        out = {}
        for t, _, title in ticker_table():
            out.setdefault(t, title)
        return out
    except Exception:
        return {}


from altdata.supplychain import short_name  # noqa: E402  (shortest distinctive name)


def load_settings(only=None):
    with open(os.path.join(ROOT, "watchlist.yaml")) as f:
        wl = yaml.safe_load(f) or {}
    path = os.path.join(ROOT, "contracts_patents.yaml")
    cfg = {}
    if os.path.exists(path):
        with open(path) as f:
            cfg = yaml.safe_load(f) or {}
    per = {str(k).upper(): (v or {}) for k, v in (cfg.get("companies") or {}).items()}
    fed_from_watchlist = {}
    tickers = []
    for c in wl.get("companies") or []:
        t = str(c.get("ticker", "")).upper()
        if not t:
            continue
        if not only:
            tickers.append(t)
        fed = c.get("federal")
        if fed:
            fed_from_watchlist[t] = fed if isinstance(fed, str) else (fed.get("recipient") if isinstance(fed, dict) else None)
    if only:
        tickers = [t.strip().upper() for t in only.split(",") if t.strip()]
    else:
        for t in cfg.get("extra_tickers") or []:
            if str(t).upper() not in tickers:
                tickers.append(str(t).upper())
    titles = sec_titles()
    plan = []
    for t in tickers:
        p = per.get(t, {})
        sn = short_name(titles.get(t.replace(".", "-"), ""))
        recipient = p.get("recipient", fed_from_watchlist.get(t) or (sn.upper() if sn else None))
        applicant = p.get("applicant", sn or None)
        plan.append({"ticker": t, "title": titles.get(t.replace(".", "-"), ""),
                     "recipient": recipient or None, "applicant": applicant or None})
    return plan


# ---------------------------------------------------------------------------
# Storage helpers
# ---------------------------------------------------------------------------
def read_csv(out, name):
    p = os.path.join(out, name)
    if os.path.exists(p) and os.path.getsize(p) > 0:
        try:
            return pd.read_csv(p, dtype=str, keep_default_na=False)
        except Exception:
            pass
    return pd.DataFrame()


def write_csv(out, name, df):
    df.to_csv(os.path.join(out, name), index=False)


def money(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return ""
    for unit, div in (("B", 1e9), ("M", 1e6), ("K", 1e3)):
        if abs(x) >= div:
            return f"${x / div:,.1f}{unit}"
    return f"${x:,.0f}"


def cell(x, n=None):
    s = "" if x is None or (isinstance(x, float) and pd.isna(x)) else str(x)
    s = s.replace("|", "/").replace("\n", " ").strip()
    return s[: n - 1] + "…" if n and len(s) > n else s


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


# ---------------------------------------------------------------------------
# Contracts
# ---------------------------------------------------------------------------
def do_contracts(co, out, log, res):
    t, name = co["ticker"], co["recipient"]
    if not name:
        res["contracts_note"] = "Not checked (no government name set in contracts_patents.yaml)."
        return
    # 1. awards
    try:
        aw = C.recent_awards(name)
        log.append({"ticker": t, "step": f"contracts {name}", "ok": True, "note": f"{len(aw)} active awards"})
    except Exception as e:
        log.append({"ticker": t, "step": f"contracts {name}", "ok": False, "note": str(e)[:200]})
        aw = None
    if aw is not None:
        hist = read_csv(out, "awards.csv")
        first_time = hist.empty or not (hist["ticker"] == t).any()
        mine = hist[hist["ticker"] == t] if len(hist) else pd.DataFrame()
        prev_amt = dict(zip(mine["award_id"], mine["amount"])) if len(mine) else {}
        new, grew = [], []
        rows = []
        for _, r in aw.iterrows():
            aid = str(r.get("Award ID"))
            amt = fnum(r.get("Award Amount"))
            row = {"ticker": t, "award_id": aid, "recipient": r.get("Recipient Name"), "amount": amt,
                   "agency": r.get("Awarding Agency"), "sub_agency": r.get("Awarding Sub Agency"),
                   "start": r.get("Start Date"), "end": r.get("End Date"), "description": cell(r.get("Description"), 300),
                   "last_modified": r.get("Last Modified Date", ""), "link": r.get("link", ""),
                   "first_seen": RUN.isoformat(), "last_seen": RUN.isoformat()}
            if aid in prev_amt:
                row["first_seen"] = mine[mine["award_id"] == aid]["first_seen"].iloc[0]
                old = fnum(prev_amt[aid])
                if amt - old >= max(1e6, 0.1 * max(old, 1)):
                    grew.append({**row, "old_amount": old})
            elif not first_time:
                new.append(row)
            rows.append(row)
        keep = hist[~((hist["ticker"] == t) & hist["award_id"].isin([r["award_id"] for r in rows]))] if len(hist) else hist
        write_csv(out, "awards.csv", pd.concat([keep, pd.DataFrame(rows).astype(str)], ignore_index=True))
        res.update(awards=pd.DataFrame(rows), new_awards=new, grew_awards=grew, awards_baseline=first_time)
    # 2. subcontracts
    try:
        sa = C.subawards(name)
        log.append({"ticker": t, "step": f"subcontracts {name}", "ok": True, "note": f"{len(sa)} subawards"})
        hist = read_csv(out, "subawards.csv")
        seen = set(hist[hist["ticker"] == t]["sub_award_id"]) if len(hist) else set()
        first_time = not seen
        rows = []
        for _, r in sa.iterrows():
            sid = f"{r.get('Prime Award ID')}/{r.get('Sub-Award ID')}"
            rows.append({"ticker": t, "sub_award_id": sid, "sub_awardee": r.get("Sub-Awardee Name"),
                         "prime": r.get("Prime Recipient Name"), "prime_award": r.get("Prime Award ID"),
                         "amount": fnum(r.get("Sub-Award Amount")), "date": r.get("Sub-Award Date"),
                         "agency": r.get("Awarding Agency"), "description": cell(r.get("Sub-Award Description"), 250),
                         "first_seen": RUN.isoformat()})
        new_rows = [r for r in rows if r["sub_award_id"] not in seen]
        if new_rows:
            write_csv(out, "subawards.csv", pd.concat([hist, pd.DataFrame(new_rows).astype(str)], ignore_index=True))
        res.update(subs=pd.DataFrame(rows), new_subs=[] if first_time else new_rows)
    except Exception as e:
        log.append({"ticker": t, "step": f"subcontracts {name}", "ok": False, "note": str(e)[:200]})
    # 3. $ per quarter
    try:
        ob = C.obligations_by_quarter(name)
        log.append({"ticker": t, "step": f"contract $ by quarter {name}", "ok": True, "note": f"{len(ob)} quarters"})
        hist = read_csv(out, "obligations.csv")
        keep = hist[hist["ticker"] != t] if len(hist) else hist
        write_csv(out, "obligations.csv", pd.concat([keep, ob.assign(ticker=t, as_of=RUN.isoformat()).astype(str)], ignore_index=True))
        res["quarters"] = ob
    except Exception as e:
        log.append({"ticker": t, "step": f"contract $ by quarter {name}", "ok": False, "note": str(e)[:200]})


# ---------------------------------------------------------------------------
# Patents
# ---------------------------------------------------------------------------
def cpc_mix(df, since):
    """Top CPC subclasses (first 4 characters, e.g. A61M = medical devices for fluids) before/after a date."""
    if df.empty:
        return pd.DataFrame()
    d = df.copy()
    d["f"] = pd.to_datetime(d["filed"], errors="coerce")
    def count(sub):
        c = Counter()
        for s in sub["cpc"].fillna(""):
            for code in {x[:4] for x in s.split(";") if x}:
                c[code] += 1
        return c
    recent, older = count(d[d["f"] >= since]), count(d[d["f"] < since])
    nr, no = max(sum(recent.values()), 1), max(sum(older.values()), 1)
    rows = [{"cpc": k, "recent_share": round(100 * recent[k] / nr), "older_share": round(100 * older[k] / no),
             "recent_n": recent[k]} for k in set(recent) | set(older)]
    out = pd.DataFrame(rows)
    out["shift_pts"] = out["recent_share"] - out["older_share"]
    return out.sort_values(["recent_n", "shift_pts"], ascending=False).head(10)


def do_patents(co, out, log, res):
    t, name = co["ticker"], co["applicant"]
    if not name:
        res["patents_note"] = "Not checked (no applicant name set in contracts_patents.yaml)."
        return
    if not C.uspto_key():
        res["patents_note"] = ("Not set up yet: patents need a free USPTO API key saved as the "
                               "`USPTO_API_KEY` secret (steps in CONTRACTS_PATENTS.md).")
        return
    try:
        apps, total = C.patent_applications(name, limit=200, debug=DEBUG)
        grants, n_grants = C.recent_grants(name, debug=DEBUG)
        log.append({"ticker": t, "step": f"patents {name}", "ok": True,
                    "note": f"{total} applications on file, {n_grants} granted in last 120 days"})
    except Exception as e:
        log.append({"ticker": t, "step": f"patents {name}", "ok": False, "note": str(e)[:200]})
        return
    allp = pd.concat([apps, grants], ignore_index=True).drop_duplicates("application")
    hist = read_csv(out, "patents.csv")
    mine = hist[hist["ticker"] == t] if len(hist) else pd.DataFrame()
    first_time = mine.empty
    prev = {r["application"]: r for _, r in mine.iterrows()} if len(mine) else {}
    new_pub, new_grant, rows = [], [], []
    for _, r in allp.iterrows():
        row = {"ticker": t, **{k: ("" if pd.isna(v) else v) for k, v in r.items()}, "first_seen": RUN.isoformat()}
        p = prev.get(r["application"])
        if p is not None:
            row["first_seen"] = p["first_seen"]
            if row.get("granted") and not p.get("granted"):
                new_grant.append(row)
        elif not first_time:
            (new_grant if row.get("granted") and str(row["granted"]) >= (RUN - dt.timedelta(days=21)).isoformat()
             else new_pub).append(row)
        rows.append(row)
    keep = hist[~((hist["ticker"] == t) & hist["application"].isin(allp["application"]))] if len(hist) else hist
    write_csv(out, "patents.csv", pd.concat([keep, pd.DataFrame(rows).astype(str)], ignore_index=True))
    try:
        fy = C.patent_counts_by_year(name, "filingDate", debug=DEBUG)
        gy = C.patent_counts_by_year(name, "grantDate", debug=DEBUG)
        counts = fy.merge(gy, on="year")
        hist = read_csv(out, "patent_counts.csv")
        keep = hist[hist["ticker"] != t] if len(hist) else hist
        write_csv(out, "patent_counts.csv", pd.concat([keep, counts.assign(ticker=t, as_of=RUN.isoformat()).astype(str)], ignore_index=True))
        res["patent_counts"] = counts
    except Exception as e:
        log.append({"ticker": t, "step": f"patent counts {name}", "ok": False, "note": str(e)[:200]})
    res.update(apps=apps, total_apps=total, grants=grants, n_grants=n_grants, new_pubs=new_pub,
               new_grants=new_grant, patents_baseline=first_time,
               cpc=cpc_mix(apps, pd.Timestamp(RUN - dt.timedelta(days=730))))


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------
def yoy_quarters(q):
    if q is None or q.empty:
        return None
    q = q.sort_values(["fiscal_year", "quarter"]).copy()
    q = q[q["obligated_usd"].notna()]
    last4 = q.tail(4)["obligated_usd"].sum()
    prior4 = q.iloc[-8:-4]["obligated_usd"].sum() if len(q) >= 8 else None
    return last4, prior4


def news_lines(co, res):
    out = []
    for r in sorted(res.get("new_awards", []), key=lambda r: -r["amount"])[:8]:
        out.append(f"New contract: {money(r['amount'])} from {cell(r['agency'])} ({cell(r['sub_agency'])}): "
                   f"{cell(r['description'], 120)} [link]({r['link']})")
    for r in sorted(res.get("grew_awards", []), key=lambda r: -(r["amount"] - r["old_amount"]))[:5]:
        out.append(f"Contract grew {money(r['old_amount'])} -> {money(r['amount'])} ({cell(r['agency'])}): "
                   f"{cell(r['description'], 100)} [link]({r['link']})")
    for r in res.get("new_subs", [])[:5]:
        out.append(f"New subcontract from prime **{cell(r['prime'])}**: {money(r['amount'])}, {cell(r['description'], 100)}")
    for r in res.get("new_grants", [])[:6]:
        out.append(f"Patent granted {r.get('granted')}: {cell(r.get('title'), 110)} (US {r.get('patent_no')})")
    for r in res.get("new_pubs", [])[:6]:
        out.append(f"New patent application on file (filed {r.get('filed')}): {cell(r.get('title'), 110)}")
    return out


def company_report(co, res):
    t = co["ticker"]
    L = [f"# Government contracts and patents: {t} ({co['title'] or t}), {RUN.isoformat()}", ""]
    L.append(f"Names searched: government contracts = `{co['recipient'] or 'none'}`, patents (first applicant) = "
             f"`{co['applicant'] or 'none'}`. Wrong or missing results usually mean the name needs changing in "
             "contracts_patents.yaml.")
    L.append("")
    L.append("## What's new since last week")
    L.append("")
    news = news_lines(co, res)
    baseline = [w for w, k in (("contracts", "awards_baseline"), ("patents", "patents_baseline")) if res.get(k)]
    if baseline:
        L.append(f"- First run for {' and '.join(baseline)}: everything below is the starting point; "
                 "from next week this section lists only what's new.")
    L += [f"- {n}" for n in news] or (["- Nothing new."] if not baseline else [])
    L.append("")

    L.append("## Federal contracts")
    L.append("")
    if res.get("contracts_note"):
        L.append(res["contracts_note"])
        L.append("")
    q = res.get("quarters")
    if q is not None and len(q) and q["obligated_usd"].fillna(0).abs().sum() == 0:
        L.append(f"No federal contract dollars to `{co['recipient']}` in the last 4 years.")
        L.append("")
    elif q is not None and len(q):
        y = yoy_quarters(q)
        if y:
            last4, prior4 = y
            chg = f" vs {money(prior4)} the 4 quarters before ({(last4 / prior4 - 1) * 100:+.0f}%)" if prior4 else ""
            L.append(f"Contract $ obligated, last 4 fiscal quarters: **{money(last4)}**{chg}. "
                     "(Federal fiscal year starts Oct 1; the latest quarter fills in over time.)")
            L.append("")
        L.append("| Fiscal year | Q | Obligated |")
        L.append("|---|---|---|")
        for _, r in q.sort_values(["fiscal_year", "quarter"]).tail(8).iterrows():
            L.append(f"| FY{int(r['fiscal_year'])} | Q{int(r['quarter'])} | {money(r['obligated_usd'])} |")
        L.append("")
    aw = res.get("awards")
    if aw is not None and len(aw):
        L.append("Biggest contracts with activity in the last 120 days:")
        L.append("")
        L.append("| Amount | Agency | Start | End | What | Link |")
        L.append("|---|---|---|---|---|---|")
        for _, r in aw.sort_values("amount", ascending=False).head(12).iterrows():
            L.append(f"| {money(r['amount'])} | {cell(r['sub_agency'] or r['agency'], 40)} | {cell(r['start'])} | {cell(r['end'])} | "
                     f"{cell(r['description'], 120)} | [open]({r['link']}) |")
        L.append("")
    elif co["recipient"] and not res.get("contracts_note"):
        L.append("No federal contract activity in the last 120 days.")
        L.append("")
    subs = res.get("subs")
    if subs is not None and len(subs):
        L.append("Subcontracts (it works under these primes' contracts), last 12 months:")
        L.append("")
        L.append("| Amount | Prime contractor | Date | Agency | What |")
        L.append("|---|---|---|---|---|")
        for _, r in subs.sort_values("amount", ascending=False).head(10).iterrows():
            L.append(f"| {money(r['amount'])} | {cell(r['prime'], 40)} | {cell(r['date'])} | {cell(r['agency'], 30)} | {cell(r['description'], 100)} |")
        L.append("")

    L.append("## Patents")
    L.append("")
    if res.get("patents_note"):
        L.append(res["patents_note"])
        L.append("")
    pc = res.get("patent_counts")
    if pc is not None and len(pc):
        L.append(f"Applications on file (first applicant ~ `{co['applicant']}`): {res.get('total_apps', '?')}. "
                 "Filing counts for the last ~2 years look low because applications stay secret for 18 months.")
        L.append("")
        L.append("| Year | Applications filed | Patents granted |")
        L.append("|---|---|---|")
        for _, r in pc.iterrows():
            L.append(f"| {r['year']} | {r['filingDate']} | {r['grantDate']} |")
        L.append("")
    cpc = res.get("cpc")
    if cpc is not None and len(cpc):
        L.append("Technology mix (CPC class) of applications filed in the last 2 years vs earlier "
                 "(look the codes up at https://www.uspto.gov/web/patents/classification/cpc/html/cpc.html):")
        L.append("")
        L.append("| CPC | Recent share | Earlier share | Shift (pts) |")
        L.append("|---|---|---|---|")
        for _, r in cpc.iterrows():
            L.append(f"| {r['cpc']} | {r['recent_share']}% | {r['older_share']}% | {r['shift_pts']:+d} |")
        L.append("")
    g = res.get("grants")
    if g is not None and len(g):
        L.append(f"Granted in the last 120 days ({res.get('n_grants')}):")
        L.append("")
        for _, r in g.head(10).iterrows():
            L.append(f"- {r.get('granted')}: {cell(r.get('title'), 140)} (US {r.get('patent_no')}; CPC {cell(r.get('cpc'), 40)})")
        L.append("")
    a = res.get("apps")
    if a is not None and len(a):
        L.append("Most recently filed applications that are public:")
        L.append("")
        for _, r in a.head(12).iterrows():
            st = f", granted {r.get('granted')}" if r.get("granted") else ""
            L.append(f"- filed {r.get('filed')}: {cell(r.get('title'), 140)} ({cell(r.get('status'), 50)}{st})")
        L.append("")
    return "\n".join(L) + "\n", news


def summary_report(plan, results, log):
    L = [f"# Government contracts and patents: {RUN.isoformat()}", ""]
    L.append("New federal contracts, subcontracts and patents for the companies you follow. "
             "Open a company's file for the detail.")
    L.append("")
    L.append("## What's new this week")
    L.append("")
    anyn = False
    for co in plan:
        news = results.get(co["ticker"], {}).get("_news", [])
        if news:
            anyn = True
            L.append(f"**{co['ticker']}**")
            L += [f"- {n}" for n in news[:6]]
            L.append("")
    if not anyn:
        L.append("Nothing new this week.")
        L.append("")
    L.append("## Snapshot")
    L.append("")
    L.append("| Company | Contract $ last 4 qtrs | vs prior 4 | Active contracts | Patents granted (120d) | Detail |")
    L.append("|---|---|---|---|---|---|")
    for co in plan:
        r = results.get(co["ticker"], {})
        y = yoy_quarters(r.get("quarters"))
        last4 = money(y[0]) if y else ("n/a" if not co["recipient"] else "")
        chg = f"{(y[0] / y[1] - 1) * 100:+.0f}%" if y and y[1] else ""
        n_aw = len(r["awards"]) if r.get("awards") is not None else ""
        ng = r.get("n_grants", "key needed" if not C.uspto_key() and co["applicant"] else "")
        L.append(f"| {co['ticker']} | {last4} | {chg} | {n_aw} | {ng} | [{co['ticker']}.md]({co['ticker']}.md) |")
    L.append("")
    fails = [l for l in log if not l["ok"]]
    L.append("## Run status")
    L.append("")
    L.append(f"{len(log) - len(fails)} checks worked, {len(fails)} failed."
             + ("" if C.uspto_key() else " Patents are off until the free USPTO_API_KEY secret is added."))
    for l in fails[:10]:
        L.append(f"- {l['ticker']}: {l['step']} failed: {cell(l['note'], 150)}")
    return "\n".join(L) + "\n"


FOLDER_README = """# Government contracts and patents data (written by contracts_patents_watch.py, every Monday)

- `LATEST.md`: this week's summary. `<TICKER>.md`: full detail for one company.
- `awards.csv`: ticker, award_id, recipient, amount, agency, sub_agency, start, end, description, link,
  first_seen, last_seen (contracts with activity in the 120 days before each run).
- `subawards.csv`: subcontracts where the company is the sub (prime = who gives it work).
- `obligations.csv`: contract $ per federal fiscal quarter (FY starts Oct 1), latest snapshot.
- `patents.csv`: application, title, applicant, filed, published, granted, patent_no, status, cpc, first_seen.
- `patent_counts.csv`: applications filed / patents granted per calendar year.
- Names searched are set in contracts_patents.yaml. One-off: Actions > Contracts and patents > Run workflow.
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only")
    ap.add_argument("--out", default=os.path.join(ROOT, "data", "contracts_patents"))
    a = ap.parse_args()
    out = a.out
    os.makedirs(out, exist_ok=True)
    plan = load_settings(a.only)
    print("Contracts and patents for:", ", ".join(f"{p['ticker']} ({p['recipient']} / {p['applicant']})" for p in plan))
    log, results = [], {}
    for co in plan:
        res = {}
        try:
            do_contracts(co, out, log, res)
            do_patents(co, out, log, res)
        except Exception as e:
            traceback.print_exc()
            log.append({"ticker": co["ticker"], "step": "everything", "ok": False, "note": str(e)[:200]})
        md, news = company_report(co, res)
        res["_news"] = news
        results[co["ticker"]] = res
        with open(os.path.join(out, f"{co['ticker']}.md"), "w") as f:
            f.write(md)
    with open(os.path.join(out, "LATEST.md"), "w") as f:
        f.write(summary_report(plan, results, log))
    with open(os.path.join(out, "README.md"), "w") as f:
        f.write(FOLDER_README)
    old = read_csv(out, "run_log.csv")
    write_csv(out, "run_log.csv", pd.concat([old, pd.DataFrame(log).assign(run_date=RUN.isoformat()).astype(str)], ignore_index=True))
    print(open(os.path.join(out, "LATEST.md")).read())
    if log and all(not l["ok"] for l in log):
        sys.exit(1)


if __name__ == "__main__":
    main()
