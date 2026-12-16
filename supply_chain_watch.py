"""
supply_chain_watch.py: a weekly map of who each company sells to, buys from, competes with
and partners with, built from SEC filings, and what changed.

WHAT IT DOES, in plain words
    For every ticker in watchlist.yaml (plus extra_tickers in supplychain.yaml):
      1. Reads the hidden XBRL tags in its last three 10-Ks and 10-Qs for "customer
         concentration" numbers: e.g. "Costco = 21% of revenue in 2025, 19% in 2024".
      2. Reads the latest 10-Ks' text and pulls out named customers, suppliers, competitors
         and partners, each with the sentence it came from (so you can check it).
      3. Asks SEC full-text search which OTHER companies named it in their filings in the last
         ~13 months (they are often customers, suppliers or rivals, seen from the other side).
      4. Compares: new or vanished counterparties vs last year's 10-K, concentration % moves,
         and companies that started naming it since last week.
    Only new filings are downloaded each week (the rest is remembered), so it's quick.

OUTPUT (all in data/supply_chain/)
    LATEST.md            summary across all companies (goes in the Monday digest email)
    <TICKER>.md          the full map for one company: read this when starting a pitch
    relationships.csv    every customer/supplier/competitor/partner found, by filing
    concentration.csv    every concentration number found (XBRL + "% of sales" sentences)
    named_by.csv         weekly snapshots of who names each company in their filings
    parsed.csv           which filings were already read (so they aren't downloaded again)
    run_log.csv          what worked / failed each run

Free: runs on GitHub Actions every Monday (.github/workflows/supply_chain.yml), no Claude credits.
On your own computer:  python supply_chain_watch.py
                       python supply_chain_watch.py --only COCO,CELH     (any US-listed tickers)
"""
import argparse
import datetime as dt
import os
import re
import sys
import traceback

import pandas as pd
import yaml

from altdata import supplychain as S
from altdata import langdiff as L

ROOT = os.path.dirname(os.path.abspath(__file__))
RUN = dt.date.today()
REL_ORDER = ["customer", "supplier", "competitor", "partner"]
REL_TITLES = {"customer": "Customers and sales channels", "supplier": "Suppliers and manufacturers",
              "competitor": "Competitors", "partner": "Partners, licensors and collaborators"}


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
def load_settings(only=None):
    with open(os.path.join(ROOT, "watchlist.yaml")) as f:
        wl = yaml.safe_load(f) or {}
    path = os.path.join(ROOT, "supplychain.yaml")
    cfg = {}
    if os.path.exists(path):
        with open(path) as f:
            cfg = yaml.safe_load(f) or {}
    names = {str(k).upper(): (v if isinstance(v, list) else [v]) for k, v in (cfg.get("names") or {}).items()}
    tickers = []
    if only:
        tickers = [t.strip().upper() for t in only.split(",") if t.strip()]
    else:
        for c in wl.get("companies") or []:
            t = str(c.get("ticker", "")).upper()
            if not t:
                continue
            tickers.append(t)
            # foreign names (not SEC filers): use the phrases already watched in edgar.mentions
            for m in ((c.get("edgar") or {}).get("mentions") or []):
                names.setdefault(t, [])
                p = str(m).strip('"')
                if p and p not in names[t] and "act" not in p.lower():
                    names[t].append(p)
        for t in cfg.get("extra_tickers") or []:
            t = str(t).upper()
            if t not in tickers:
                tickers.append(t)
    return tickers, names, cfg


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


def append_csv(out, name, df):
    if df is None or df.empty:
        return
    p = os.path.join(out, name)
    old = read_csv(out, name)
    pd.concat([old, df.astype(str)], ignore_index=True).to_csv(p, index=False)


def md_cell(x, n=None):
    s = "" if x is None or (isinstance(x, float) and pd.isna(x)) else str(x)
    s = s.replace("|", "/").replace("\n", " ").strip()
    if n and len(s) > n:
        s = s[: n - 1].rstrip() + "…"
    return s


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# One company
# ---------------------------------------------------------------------------
def collect(ticker, names, index, out, parsed, log):
    """Download and read any new filings for one company. Returns info dict."""
    info = {"ticker": ticker, "title": "", "cik": None, "new_filings": [], "search_names": list(names)}
    hit = index.by_ticker.get(ticker.replace(".", "-"))
    if hit:
        info["title"] = hit[1]
        info["cik"] = index.cik_of.get(hit[0])
    if info["title"]:
        sn = S.short_name(info["title"])
        if sn and sn not in info["search_names"]:
            info["search_names"].insert(0, sn)

    # 1+2. filings (only SEC filers)
    if info["cik"]:
        try:
            fl = S.periodic_filings(ticker)
        except Exception as e:
            log.append({"ticker": ticker, "step": "filing list", "ok": False, "note": str(e)[:200]})
            fl = pd.DataFrame()
        done = set(parsed["accession"]) if len(parsed) else set()
        for _, f in fl.iterrows():
            if f["accession"] in done:
                continue
            try:
                html = S.fetch_html(f["url"])
                meta = {"ticker_of": ticker, "form": f["form"], "filed": f["filed"], "period": f.get("period") or "",
                        "accession": f["accession"], "url": f["url"]}
                xc = S.xbrl_concentration(html)
                if len(xc):
                    xc = xc.assign(source="xbrl", evidence="", **meta)
                    append_csv(out, "concentration.csv", xc)
                n_rel = 0
                if f["form"] in ("10-K", "20-F", "40-F"):
                    # line breaks inside the HTML source are just spaces to a browser; without this,
                    # sentences that wrap in the source get cut in half
                    text = L.html_to_text(re.sub(r"\s*\n\s*", " ", html))
                    rel = S.text_relationships(text, info["search_names"] + [info["title"]], index, own_ticker=hit[0])
                    if len(rel):
                        append_csv(out, "relationships.csv", rel.assign(**meta))
                        n_rel = len(rel)
                    tc = S.text_concentration(text)
                    if len(tc):
                        tc = tc.assign(source="text", who="", kind="", **meta)
                        append_csv(out, "concentration.csv", tc)
                append_csv(out, "parsed.csv", pd.DataFrame([{**meta, "read_on": RUN.isoformat(),
                                                             "xbrl_rows": len(xc), "relationships": n_rel}]))
                info["new_filings"].append(meta)
                log.append({"ticker": ticker, "step": f"read {f['form']} {f['filed']}", "ok": True,
                            "note": f"{len(xc)} concentration tags, {n_rel} named counterparties"})
            except Exception as e:
                log.append({"ticker": ticker, "step": f"read {f['form']} {f['filed']}", "ok": False, "note": str(e)[:200]})

    # 3. who names it
    frames = []
    for phrase in info["search_names"][:3]:
        try:
            nb = S.named_by(phrase, own_cik=info["cik"], index=index)
            if len(nb):
                frames.append(nb.assign(phrase=phrase))
            log.append({"ticker": ticker, "step": f'named by "{phrase}"', "ok": True, "note": f"{len(nb)} companies"})
        except Exception as e:
            log.append({"ticker": ticker, "step": f'named by "{phrase}"', "ok": False, "note": str(e)[:200]})
    if frames:
        nb = pd.concat(frames).sort_values("filings", ascending=False).drop_duplicates("cik")
        old = read_csv(out, "named_by.csv")
        if len(old):   # re-running on the same day replaces that day's snapshot
            old = old[~((old["run_date"] == RUN.isoformat()) & (old["ticker_of"] == ticker))]
            old.to_csv(os.path.join(out, "named_by.csv"), index=False)
        append_csv(out, "named_by.csv", nb.assign(run_date=RUN.isoformat(), ticker_of=ticker))
    return info


# ---------------------------------------------------------------------------
# Analysis on the stored history
# ---------------------------------------------------------------------------
def _months(x):
    try:
        return int(round(float(x)))
    except (TypeError, ValueError):
        return None


def _measure(bench, kind):
    b = bench if bench in ("revenue", "receivables", "purchases/payables") else ""
    lab = f"% of {b}" if b else "% (base not tagged; see the note)"
    if kind and kind != "customer":
        lab += f" ({kind})"
    return lab


def concentration_view(conc, ticker):
    """XBRL concentration %: latest value per (who, measure) and the same period a year earlier."""
    c = conc[(conc["ticker_of"] == ticker) & (conc["source"] == "xbrl")].copy() if len(conc) else pd.DataFrame()
    if c.empty:
        return pd.DataFrame()
    if "other_dims" not in c:
        c["other_dims"] = ""
    c["pctf"] = c["pct"].map(fnum)
    c = c[c["pctf"].notna()]
    if c.empty:
        return c
    c["m"] = c["months"].map(_months)
    c["end"] = pd.to_datetime(c["period_end"], errors="coerce")
    # the newest filing wins when two filings report the same number
    c = c.sort_values("filed").drop_duplicates(["who", "benchmark", "kind", "other_dims", "period_end", "m", "pctf"], keep="last")
    rows = []
    for (who, bench, kind, other), g in c.groupby(["who", "benchmark", "kind", "other_dims"]):
        g = g.sort_values(["end", "m", "filed"], ascending=[False, False, False])
        latest = g.iloc[0]
        same = g[(g["m"] == latest["m"]) & ((latest["end"] - g["end"]).dt.days.between(330, 400))]
        prior = same.iloc[0]["pctf"] if len(same) else None
        annual = g[g["m"] == 12].sort_values("filed").drop_duplicates("period_end", keep="last").sort_values("end")
        label = who + (f" [{other}]" if other else "")
        period = f"{latest['m']}m to {latest['period_end']}" if latest["m"] else f"at {latest['period_end']}"
        rows.append({"who": label, "kind": kind, "bench": bench, "measure": _measure(bench, kind), "months": latest["m"],
                     "period": period, "pct": latest["pctf"], "year_before": prior,
                     "change_pts": round(latest["pctf"] - prior, 1) if prior is not None else None,
                     "history": ", ".join(f"{str(r['period_end'])[:4]}: {r['pctf']:g}%" for _, r in annual.iterrows()),
                     "source": f"{latest['form']} filed {latest['filed']}",
                     "note": latest.get("note", "") if "note" in latest else ""})
    return pd.DataFrame(rows).sort_values(["kind", "pct"], ascending=[True, False]).reset_index(drop=True)


def text_conc_view(conc, ticker):
    c = conc[(conc["ticker_of"] == ticker) & (conc["source"] == "text")] if len(conc) else pd.DataFrame()
    if c.empty:
        return c
    c = c[c["filed"] == c["filed"].max()]
    return c.drop_duplicates("evidence").head(6)


def relationship_changes(rel, ticker):
    """Latest 10-K vs the previous 10-K: names that appeared / disappeared, per relation."""
    r = rel[rel["ticker_of"] == ticker] if len(rel) else pd.DataFrame()
    if r.empty:
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), None, None
    filings = sorted(r["filed"].unique(), reverse=True)
    latest = r[r["filed"] == filings[0]].copy()
    if len(filings) < 2:
        return latest, pd.DataFrame(), pd.DataFrame(), filings[0], None
    prev = r[r["filed"] == filings[1]]
    key = lambda d: set(zip(d["relation"], d["ticker"].where(d["ticker"] != "", d["name"].str.lower())))
    lk, pk = key(latest), key(prev)
    latest["_k"] = list(zip(latest["relation"], latest["ticker"].where(latest["ticker"] != "", latest["name"].str.lower())))
    prev = prev.copy()
    prev["_k"] = list(zip(prev["relation"], prev["ticker"].where(prev["ticker"] != "", prev["name"].str.lower())))
    added = latest[latest["_k"].isin(lk - pk)]
    dropped = prev[prev["_k"].isin(pk - lk)]
    return latest, added, dropped, filings[0], filings[1]


def named_by_changes(nb, ticker):
    n = nb[nb["ticker_of"] == ticker] if len(nb) else pd.DataFrame()
    if n.empty:
        return n, n
    runs = sorted(n["run_date"].unique())
    cur = n[n["run_date"] == runs[-1]].copy()
    cur["filings_n"] = cur["filings"].map(lambda x: int(float(x)) if fnum(x) is not None else 0)
    cur = cur.sort_values("filings_n", ascending=False)
    if len(runs) < 2:
        return cur, pd.DataFrame()
    prev = set(n[n["run_date"] == runs[-2]]["cik"])
    return cur, cur[~cur["cik"].isin(prev)]


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------
def company_report(info, conc, rel, nb):
    t, title = info["ticker"], info["title"] or info["ticker"]
    cv = concentration_view(conc, t)
    tcv = text_conc_view(conc, t)
    latest, added, dropped, lf, pf = relationship_changes(rel, t)
    nbcur, nbnew = named_by_changes(nb, t)
    L_ = [f"# Supply chain map: {t} ({title}), {RUN.isoformat()}", ""]
    L_.append("Built from SEC filings. Concentration numbers come from the company's own XBRL tags (reliable). "
              "Named customers/suppliers/competitors are pulled from 10-K wording, so check the evidence "
              "sentence before using one. Tickers are matched from the SEC's list of listed companies.")
    L_.append("")
    changes = []
    if info["new_filings"]:
        changes.append("New filing(s) read this week: " + ", ".join(f"{f['form']} filed {f['filed']}" for f in info["new_filings"]))
    for _, r in cv.iterrows() if len(cv) else []:
        recent = r["period"].split(" to ")[-1].replace("at ", "") >= (RUN - dt.timedelta(days=460)).isoformat()
        if recent and r["change_pts"] is not None and pd.notna(r["change_pts"]) and abs(r["change_pts"]) >= 2:
            changes.append(f"**{r['who']}** {r['measure']}: {r['year_before']:g}% -> {r['pct']:g}% "
                           f"({r['change_pts']:+g} pts, {r['period']})")
    if pf:
        for _, r in added.iterrows():
            changes.append(f"New {r['relation']} in the {lf} 10-K vs {pf}: **{r['name']}**"
                           + (f" ({r['ticker']})" if r['ticker'] else ""))
        for _, r in dropped.iterrows():
            changes.append(f"No longer named as {r['relation']} ({pf} 10-K had it, {lf} doesn't): **{r['name']}**"
                           + (f" ({r['ticker']})" if r['ticker'] else ""))
    for _, r in nbnew.head(10).iterrows():
        changes.append(f"Newly naming {t} in its filings: **{r['company']}**" + (f" ({r['ticker']})" if r.get('ticker') else "")
                       + f", {r['forms']}, last {r['last_filed']}")
    L_.append("## What changed")
    L_.append("")
    L_ += [f"- {c}" for c in changes[:25]] or ["- Nothing new since the last run."]
    if len(changes) > 25:
        L_.append(f"- ...and {len(changes) - 25} more (see the sections below).")
    L_.append("")

    L_.append("## Customer and supplier concentration (from XBRL tags)")
    L_.append("")
    if len(cv):
        L_.append("| Who | Measure | Latest period | % | Year before | Change (pts) | Annual history | Source |")
        L_.append("|---|---|---|---|---|---|---|---|")
        for _, r in cv.head(20).iterrows():
            yb = "" if r["year_before"] is None or pd.isna(r["year_before"]) else f"{r['year_before']:g}%"
            ch = "" if r["change_pts"] is None or pd.isna(r["change_pts"]) else f"{r['change_pts']:+g}"
            L_.append(f"| {md_cell(r['who'], 40)} | {md_cell(r['measure'])} | {r['period']} | {r['pct']:g}% | {yb} | {ch} | "
                      f"{md_cell(r['history'], 60)} | {r['source']} |")
        notes = [n for n in dict.fromkeys(cv["note"].fillna("")) if n]
        if notes:
            L_.append("")
            L_.append("How the filing introduces these numbers (the company usually hides the names; the 10-K "
                      "text or earnings calls often say who 'Customer A' is):")
            L_.append("")
            L_ += [f"- {md_cell(n, 220)}" for n in notes[:4]]
    else:
        L_.append("No concentration tags found (the company may not disclose any customer above 10%, "
                  "or it isn't an SEC filer).")
    if len(tcv):
        L_.append("")
        L_.append("What the 10-K text says about concentration:")
        L_.append("")
        for _, r in tcv.iterrows():
            L_.append(f"- {md_cell(r['evidence'], 400)}")
    L_.append("")

    for relname in REL_ORDER:
        sub = latest[latest["relation"] == relname] if len(latest) else pd.DataFrame()
        L_.append(f"## {REL_TITLES[relname]} (named in the {lf or 'latest'} 10-K)")
        L_.append("")
        if sub.empty:
            L_.append("None found.")
            L_.append("")
            continue
        sub = sub.copy()
        sub["n"] = sub["sentences"].map(lambda x: int(float(x)) if fnum(x) is not None else 0)
        sub["listed"] = sub["ticker"] != ""
        sub = sub.sort_values(["listed", "n"], ascending=[False, False]).head(25)
        L_.append("| Name | Ticker | Sentences | Evidence |")
        L_.append("|---|---|---|---|")
        for _, r in sub.iterrows():
            L_.append(f"| {md_cell(r['name'], 40)} | {r['ticker'] or 'unlisted?'} | {r['n']} | {md_cell(r['evidence'], 260)} |")
        L_.append("")

    L_.append(f"## Named in other companies' filings (last ~13 months; searched: {', '.join(info['search_names'][:3])})")
    L_.append("")
    if len(nbcur):
        L_.append("Often a customer, supplier, distributor or rival describing the relationship from its side. "
                  "Open the link to read the mention.")
        L_.append("")
        L_.append("| Company | Ticker | Filings | Forms | Last filed | In an exhibit? | Example |")
        L_.append("|---|---|---|---|---|---|---|")
        for _, r in nbcur.head(25).iterrows():
            ex = "yes" if str(r.get("in_exhibit")) == "True" else ""
            L_.append(f"| {md_cell(r['company'], 45)} | {r.get('ticker', '')} | {r['filings_n']} | {md_cell(r['forms'])} | "
                      f"{r['last_filed']} | {ex} | [link]({r['url']}) |")
    else:
        L_.append("No other filer mentioned it.")
    L_.append("")
    # second-order plays: listed counterparties, biggest links first
    if len(latest):
        listed = latest[latest["ticker"] != ""]
        if len(listed):
            L_.append("## Listed counterparties (for second-order ideas)")
            L_.append("")
            for relname in REL_ORDER:
                ts = sorted(set(listed[listed["relation"] == relname]["ticker"]))
                if ts:
                    L_.append(f"- {relname.capitalize()}s: {', '.join(ts)}")
            L_.append("")
    return "\n".join(L_), changes, cv


def summary_report(results, log):
    L_ = [f"# Supply chain map: {RUN.isoformat()}", ""]
    L_.append("Who each company sells to, buys from and competes with (from SEC filings), and what changed. "
              "Open a company's file for the full map with evidence sentences.")
    L_.append("")
    L_.append("## What changed this week")
    L_.append("")
    any_change = False
    for r in results:
        real = [c for c in r["changes"] if not c.startswith("New filing(s) read")]
        if real:
            any_change = True
            L_.append(f"**{r['ticker']}**")
            L_ += [f"- {c}" for c in real[:8]]
            if len(real) > 8:
                L_.append(f"- ...{len(real) - 8} more in [{r['ticker']}.md]({r['ticker']}.md)")
            L_.append("")
    if not any_change:
        L_.append("No new customers, suppliers, concentration moves or new mentions since last week.")
        L_.append("")
    L_.append("## Biggest customer per company")
    L_.append("")
    L_.append("| Company | Biggest disclosed customer | % | Period | Year before | Full map |")
    L_.append("|---|---|---|---|---|---|")
    for r in results:
        cv = r["cv"]
        rev = cv[cv["kind"].isin(["customer", ""]) & ~cv["bench"].isin(["receivables", "purchases/payables"])
                 & (cv["who"] != "(unnamed)")] if len(cv) else cv
        if len(rev):
            rev = rev.sort_values(["months", "pct"], ascending=[False, False])
        if len(rev):
            top = rev.iloc[0]
            yb = "" if top["year_before"] is None or pd.isna(top["year_before"]) else f"{top['year_before']:g}%"
            L_.append(f"| {r['ticker']} | {md_cell(top['who'], 40)} | {top['pct']:g}% | {top['period']} | {yb} | [{r['ticker']}.md]({r['ticker']}.md) |")
        else:
            L_.append(f"| {r['ticker']} | none disclosed | | | | [{r['ticker']}.md]({r['ticker']}.md) |")
    L_.append("")
    fails = [l for l in log if not l["ok"]]
    L_.append("## Run status")
    L_.append("")
    L_.append(f"{len(log) - len(fails)} steps worked, {len(fails)} failed.")
    for l in fails[:10]:
        L_.append(f"- {l['ticker']}: {l['step']} failed: {md_cell(l['note'], 150)}")
    return "\n".join(L_) + "\n"


FOLDER_README = """# Supply chain data (written by supply_chain_watch.py, every Monday)

- `LATEST.md`: this week's summary. `<TICKER>.md`: the full map for one company.
- `relationships.csv`: ticker_of (company mapped), relation (customer/supplier/competitor/partner),
  name, ticker (the counterparty's, blank if unlisted), sentences, evidence, form, filed, accession, url.
- `concentration.csv`: ticker_of, source (xbrl = tagged by the company, text = '% of sales' sentence),
  who, benchmark (revenue / receivables / purchases), kind, period_end, months, pct, usd, filed, url.
- `named_by.csv`: weekly snapshot (run_date) of other filers mentioning each company (phrase searched).
- Add companies: watchlist.yaml, or extra_tickers in supplychain.yaml. One-off: Actions > Supply chain map >
  Run workflow > type tickers.
"""


# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="comma-separated tickers instead of the watchlist")
    ap.add_argument("--out", default=os.path.join(ROOT, "data", "supply_chain"))
    a = ap.parse_args()
    out = a.out
    os.makedirs(out, exist_ok=True)
    tickers, names, cfg = load_settings(a.only)
    print("Supply chain map for:", ", ".join(tickers))
    index = S.NameIndex()
    parsed = read_csv(out, "parsed.csv")
    log, results = [], []
    for t in tickers:
        try:
            info = collect(t, names.get(t, []), index, out, parsed, log)
        except Exception as e:
            traceback.print_exc()
            log.append({"ticker": t, "step": "everything", "ok": False, "note": str(e)[:200]})
            continue
        results.append(info)
    # re-read history and write reports
    conc = read_csv(out, "concentration.csv")
    rel = read_csv(out, "relationships.csv")
    nb = read_csv(out, "named_by.csv")
    # In every file, 'ticker_of' = the company being mapped; 'ticker' = the counterparty's ticker.
    for info in results:
        md, changes, cv = company_report(info, conc, rel, nb)
        with open(os.path.join(out, f"{info['ticker']}.md"), "w") as f:
            f.write(md + "\n")
        info["changes"], info["cv"] = changes, cv
    with open(os.path.join(out, "LATEST.md"), "w") as f:
        f.write(summary_report(results, log))
    append_csv(out, "run_log.csv", pd.DataFrame(log).assign(run_date=RUN.isoformat()))
    with open(os.path.join(out, "README.md"), "w") as f:
        f.write(FOLDER_README)
    print(open(os.path.join(out, "LATEST.md")).read())
    if results and all(not l["ok"] for l in log):
        sys.exit(1)


if __name__ == "__main__":
    main()
