"""
mismatch.py: the weekly line-item mismatch scanner.

WHAT IT DOES, in plain words
    Your Samsung Biologics short started with one forensic link: PP&E (plants) kept growing
    while contract assets (contracted, not-yet-billed work) did not, so capacity was being
    built for orders that weren't there. This script runs that kind of check on EVERY listed
    US company, every Monday, for about a dozen pairs of line items that should move together
    (plants vs contracted work, deferred revenue vs revenue, interest expense vs debt, capex vs
    depreciation, bad-debt reserve vs receivables...). The pairs, thresholds and one-line
    meanings are in mismatch.yaml; the longer "why / so what / check next" text is in why.yaml.

    It uses the SEC's free XBRL "frames" API: one call returns one line item for one period
    for every company at once, so a market-wide scan takes a few minutes and no API key.

OUTPUT
    data/mismatch/LATEST.md            this week's report (read this first)
    data/mismatch/reports/<date>.md    every past week's report
    data/mismatch/history.csv          every mismatch ever found (so NEW ones stand out)
    data/mismatch/ranking_latest.csv   this week's companies, most mismatches first
    data/mismatch/run_log.csv          which checks worked (PASS) or broke (FAIL)

No Claude credits, no keys (just the ALTDATA_CONTACT name+email the SEC asks for).
GitHub runs it every Monday (.github/workflows/mismatch.yml). To run it yourself:
    python mismatch.py
    python mismatch.py --only ppe_vs_contract_assets     # one pair
"""
import argparse
import datetime as dt
import os
import traceback

import pandas as pd
import yaml

import redflags as rf     # reuse its SEC helpers: frame(), load_companies(), public float, quarters

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "mismatch")
TODAY = dt.date.today()
STATUS = []
FRAME = rf.frame          # swapped for a fake in examples/test_mismatch.py
_CACHE = {}


def log(check, ok, note):
    STATUS.append((check, ok, note))
    print(f"[{ok}] {check}: {note}")


def get(concepts, code):
    """One line item for every company for one period. Companies use different XBRL names for
    the same line, so we try each name; the first name in the list wins for a company."""
    key = (tuple(concepts), code)
    if key not in _CACHE:
        out = pd.Series(dtype=float)
        for c in reversed(concepts):            # preferred name goes last and overwrites
            s = FRAME("us-gaap", c, "USD", code)
            out = s.combine_first(out) if len(out) else s
        _CACHE[key] = out
    return _CACHE[key]


def concepts_of(side):
    c = side["concepts"]
    return rf.REV_CONCEPTS if c == "revenue" else list(c)


def code(kind, period, y, q):
    if period == "annual":
        return f"CY{y}Q4I" if kind == "instant" else f"CY{y}"
    return f"CY{y}Q{q}I" if kind == "instant" else f"CY{y}Q{q}"


def periods(period):
    """[(label, y, q)], older first so the newest period overwrites for each company."""
    if period == "annual":
        y = TODAY.year - 1 if TODAY.month >= 4 else TODAY.year - 2
        return [(f"FY{y}", y, 4)]
    return [(f"Q{q} {y}", y, q) for y, q in reversed(rf.recent_quarters(2))]


def pct(now, ago):
    return (now / ago - 1) * 100 if ago and ago > 0 and pd.notna(now) else float("nan")


def fmt_ratio(r, how):
    if pd.isna(r):
        return "n/a"
    if how == "pct":
        return f"{r * 100:.1f}%"
    if how == "days":
        return f"{r * 91:.0f} days"
    return f"{r:.2f}x"


def table(pair, st):
    """Every company's numbers for one pair (latest period it has data for)."""
    a, b, per = pair["a"], pair["b"], pair.get("period", "quarter")
    rows = {}
    for label, y, q in periods(per):
        d = pd.concat({
            "a": get(concepts_of(a), code(a["kind"], per, y, q)) * a.get("scale", 1),
            "a_ago": get(concepts_of(a), code(a["kind"], per, y - 1, q)) * a.get("scale", 1),
            "b": get(concepts_of(b), code(b["kind"], per, y, q)) * b.get("scale", 1),
            "b_ago": get(concepts_of(b), code(b["kind"], per, y - 1, q)) * b.get("scale", 1),
            "rev": get(rf.REV_CONCEPTS, code("flow", per, y, q)),
            "gw": get(["Goodwill"], code("instant", per, y, q)),
            "gw_ago": get(["Goodwill"], code("instant", per, y - 1, q)),
        }, axis=1)
        min_rev = st.get("min_quarter_revenue", 0) * (4 if per == "annual" else 1)
        d = d[d["a"].notna() & d["b"].notna() & (d["rev"].fillna(0) >= min_rev)]
        d["period"] = label
        for cik, r in d.iterrows():
            rows[cik] = r
    if not rows:
        return pd.DataFrame()
    d = pd.DataFrame.from_dict(rows, orient="index")
    d["ga"] = [pct(n, o) for n, o in zip(d["a"], d["a_ago"])]
    d["gb"] = [pct(n, o) for n, o in zip(d["b"], d["b_ago"])]
    d["ratio"] = d["a"] / d["b"].where(d["b"] > 0)
    d["ratio_ago"] = d["a_ago"] / d["b_ago"].where(d["b_ago"] > 0)
    d["change"] = (d["ratio"] / d["ratio_ago"].where(d["ratio_ago"] > 0) - 1) * 100
    d["gap"] = d["ga"] - d["gb"]
    # The test uses the RELATIVE gap: how much a grew compared with b, as growth factors
    # ((1+ga)/(1+gb) - 1). Same answer as the plain gap for normal numbers, but two lines that
    # BOTH jumped 1,800% after an acquisition (a tiny base) no longer look "apart".
    fa, fb = 1 + d["ga"] / 100, 1 + d["gb"] / 100
    d["rel"] = (fa / fb.where(fb > 0) - 1) * 100
    d.loc[(fb <= 0) & (fa > 0), "rel"] = float("inf")     # b went negative (e.g. operating loss)
    d["gw_g"] = [pct(n, o) for n, o in zip(d["gw"], d["gw_ago"])]
    return d


def hits(pair, d):
    """Which rows of table() break the pair's rule, plus a sort key."""
    if d.empty:
        return d, pd.Series(dtype=float)
    ok = pd.Series(True, index=d.index)
    t = pair["test"]
    if t == "gap":
        ok &= d["rel"] >= pair["min_gap"]
        sev = d["rel"].clip(upper=1e6)
    elif t == "ratio_change":
        if pair.get("direction", "up") == "up":
            ok &= d["change"] >= pair["min_change_pct"]
        else:
            ok &= d["change"] <= -pair["min_change_pct"]
        sev = d["change"].abs()
    elif t == "ratio_level":
        if "below" in pair:
            ok &= (d["ratio"] < pair["below"]) & (d["ratio"] >= 0)
            sev = -d["ratio"]
        else:
            ok &= d["ratio"] > pair["above"]
            sev = d["ratio"]
    else:
        raise ValueError(f"unknown test {t!r} in pair {pair['id']}")
    if t != "ratio_change" and "min_change_pct" in pair:      # e.g. capex/depreciation also FELL a lot
        ch = pair["min_change_pct"]
        ok &= (d["change"] >= ch) if pair.get("direction", "up") == "up" else (d["change"] <= -ch)
    for k, col, op in (("min_a_growth", "ga", "ge"), ("max_a_growth", "ga", "le"),
                       ("min_b_growth", "gb", "ge"), ("max_b_growth", "gb", "le"),
                       ("min_a", "a", "ge"), ("min_b", "b", "ge"), ("min_level", "ratio", "ge")):
        if k in pair:
            ok &= (d[col] >= pair[k]) if op == "ge" else (d[col] <= pair[k])
    if "min_a_vs_revenue" in pair:
        ok &= d["a"] >= pair["min_a_vs_revenue"] * d["rev"]
    if "min_b_vs_revenue" in pair:
        ok &= d["b"] >= pair["min_b_vs_revenue"] * d["rev"]
    if pair.get("b_ago_positive"):
        ok &= d["b_ago"] > 0
    ok &= ok.notna()
    return d[ok.fillna(False).astype(bool)], sev


def detail(pair, r):
    note = ""
    gw_add = (r.get("gw", 0) or 0) - (r.get("gw_ago", 0) or 0)
    if pd.notna(r.get("gw_g")) and r["gw_g"] >= 25 and gw_add >= 0.1 * (r.get("rev") or 0) \
            and pair.get("period", "quarter") == "quarter":
        note = f" [goodwill {r['gw_g']:+.0f}%: likely an acquisition, check before trusting the gap]"
    return _detail(pair, r) + note


def _detail(pair, r):
    a, b = pair["a"]["name"], pair["b"]["name"]
    if pair["test"] == "gap":
        return (f"{r['period']}: {a} {rf.money(r['a_ago'])} -> {rf.money(r['a'])} ({r['ga']:+.0f}%) vs "
                f"{b} {rf.money(r['b_ago'])} -> {rf.money(r['b'])} ({r['gb']:+.0f}%); gap {r['gap']:+.0f} pts YoY")
    how = pair.get("ratio_format", "x")
    if pair["test"] == "ratio_change":
        return (f"{r['period']}: {a} / {b} {fmt_ratio(r['ratio_ago'], how)} -> {fmt_ratio(r['ratio'], how)} "
                f"({r['change']:+.0f}%); {b} {rf.money(r['b'])} ({r['gb']:+.0f}% YoY)")
    return (f"{r['period']}: {a} {rf.money(r['a'])} = {fmt_ratio(r['ratio'], how)} {b} ({rf.money(r['b'])}); "
            f"a year earlier {fmt_ratio(r['ratio_ago'], how)}")


def edgar(cik, pair):
    form = "10-K" if pair.get("period") == "annual" else "10-Q"
    return f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={int(cik)}&type={form}"


def scan(cfg, only=None):
    """Run every pair. Returns (flags DataFrame, {pair id: full table} for the watchlist view)."""
    st, flags, tables = cfg.get("settings", {}), [], {}
    for pair in cfg["pairs"]:
        if only and pair["id"] != only:
            continue
        try:
            d = table(pair, st)
            tables[pair["id"]] = d
            h, sev = hits(pair, d)
            for cik, r in h.iterrows():
                flags.append({"cik": int(cik), "pair": pair["id"], "label": pair["label"],
                              "side": pair.get("side", ""), "weight": pair.get("weight", 1),
                              "detail": detail(pair, r), "link": edgar(cik, pair),
                              "severity": float(sev.get(cik, 0) if pd.notna(sev.get(cik, 0)) else 0)})
            log(pair["id"], "PASS" if len(d) else "FAIL",
                f"{len(h)} flagged of {len(d)} companies with both numbers" if len(d) else "no XBRL data returned")
        except Exception as e:  # noqa: BLE001
            log(pair["id"], "FAIL", f"{type(e).__name__}: {e}"[:200])
            traceback.print_exc()
    return pd.DataFrame(flags), tables


def build(cfg, flags, companies, floats):
    st = cfg.get("settings", {})
    if flags.empty:
        return flags, pd.DataFrame()
    f = flags[flags["cik"].isin(companies.index)].copy()            # listed companies only
    f["ticker"] = f["cik"].map(companies["ticker"])
    f["company"] = f["cik"].map(companies["name"]).astype(str).str.title()
    f["public_float"] = f["cik"].map(floats)
    if st.get("min_public_float"):
        f = f[f["public_float"].fillna(0) >= st["min_public_float"]]
    f["run_date"] = TODAY.isoformat()

    hist_path = os.path.join(OUT, "history.csv")
    hist = pd.read_csv(hist_path) if os.path.exists(hist_path) else pd.DataFrame(columns=["ticker", "pair", "run_date"])
    hist = hist[hist["run_date"].astype(str) < TODAY.isoformat()]   # a re-run replaces today's rows
    seen = set(zip(hist["ticker"], hist["pair"]))
    f["new"] = [(t, p) not in seen for t, p in zip(f["ticker"], f["pair"])]
    keep = ["run_date", "ticker", "cik", "company", "pair", "label", "side", "weight", "detail", "link"]
    pd.concat([hist, f[keep]], ignore_index=True).to_csv(hist_path, index=False)

    rank = []
    for t, g in f.groupby("ticker"):
        g = g.sort_values("weight", ascending=False)
        rank.append({"ticker": t, "company": g["company"].iloc[0], "public_float": g["public_float"].iloc[0],
                     "score": int(g["weight"].sum()), "count": len(g),
                     "sides": ", ".join(sorted(set(g["side"]))), "mismatches": "; ".join(g["label"]),
                     "new": bool(g["new"].any())})
    if not rank:
        return f, pd.DataFrame()
    rank = pd.DataFrame(rank).sort_values(["count", "score", "public_float"], ascending=False)
    rank.to_csv(os.path.join(OUT, "ranking_latest.csv"), index=False)
    return f, rank


def redflag_tickers():
    p = os.path.join(ROOT, "data", "redflags", "ranking_latest.csv")
    try:
        return set(pd.read_csv(p)["ticker"].astype(str))
    except Exception:  # noqa: BLE001
        return set()


def report(cfg, f, rank, tables, companies, watch):
    st = cfg.get("settings", {})
    top_n = st.get("top_n", 15)
    pairs = {p["id"]: p for p in cfg["pairs"]}
    L = [f"# Line-item mismatches: {TODAY}", "",
         "Pairs of numbers in each company's filings that should move together but came apart "
         "(your Samsung Biologics PP&E-vs-contract-assets check, run on every listed US company). "
         "Latest 10-Q vs the same quarter a year earlier (capex rows: last full year). "
         f"Public float of at least {rf.money(st.get('min_public_float', 0))}. Pairs and thresholds: "
         "`mismatch.yaml`. **NEW** = first time this company showed this mismatch. "
         "Receivables/inventory vs sales live in the red-flag tracker, so they are not repeated here.", ""]
    if rank.empty:
        L += ["_Nothing flagged this week._", ""]
    else:
        rfl = redflag_tickers()
        stacked = rank[rank["count"] >= 2]
        L += ["## Best leads this week", "",
              "Companies with two or more mismatches at once (one gap is common; two that tell the same "
              "story rarely are). **Also red flags** = on this week's short red-flag list too.", "",
              "| Company | Ticker | Public float | Score | Direction | Mismatches | Also red flags |",
              "|---|---|---|---|---|---|---|"]
        for _, r in stacked.head(top_n).iterrows():
            L.append(f"| {r['company']}{' **NEW**' if r['new'] else ''} | {r['ticker']} | {rf.money(r['public_float'])} "
                     f"| {r['score']} | {r['sides']} | {r['mismatches']} | {'yes' if r['ticker'] in rfl else ''} |")
        if stacked.empty:
            L.append("| _None this week_ | | | | | | |")
        L.append("")
        for _, r in stacked.head(top_n).iterrows():
            L.append(f"**{r['company']} ({r['ticker']})**")
            for _, x in f[f["ticker"] == r["ticker"]].sort_values("weight", ascending=False).iterrows():
                L.append(f"- {x['label']}: {x['detail']} ([filings]({x['link']}))")
            L.append("")

    if watch:
        L += ["## Your watchlist names", "",
              "Every pair for your names, flagged or not, so you can see where each one sits. "
              "Non-US names (e.g. 207940.KS) don't file XBRL with the SEC and can't be scanned here.", ""]
        tick2cik = {str(t).upper(): c for c, t in companies["ticker"].items()}
        for t in sorted(watch):
            cik = tick2cik.get(t)
            if cik is None:
                L += [f"**{t}**: not an SEC filer, skipped.", ""]
                continue
            rows = []
            for pid, d in tables.items():
                if d.empty or cik not in d.index:
                    continue
                r, p = d.loc[cik], pairs[pid]
                flagged = (not f.empty) and ((f["cik"] == cik) & (f["pair"] == pid)).any()
                rows.append(f"| {p['label']} | {detail(p, r)} | {'**FLAGGED**' if flagged else 'ok'} |")
            L += [f"**{t}**", ""]
            L += (["| Pair | Numbers | Status |", "|---|---|---|"] + rows) if rows else ["_No pair had both numbers in XBRL._"]
            L.append("")

    L += ["## Every mismatch", "", "One row per company and mismatch, grouped by type, biggest gap first.", "",
          "| Company | Ticker | Public float | Mismatch | Direction | Detail |", "|---|---|---|---|---|---|"]
    more = []
    for pid, p in pairs.items():
        g = f[f["pair"] == pid].sort_values(["severity", "public_float"], ascending=False) if not f.empty else f
        show = g.head(top_n)
        if watch and not g.empty:            # your names always show, even past the top rows
            show = pd.concat([show, g[g["ticker"].isin(watch) & ~g.index.isin(show.index)]])
        for _, x in show.iterrows():
            L.append(f"| {x['company']}{' **NEW**' if x['new'] else ''} | {x['ticker']} | {rf.money(x['public_float'])} "
                     f"| {x['label']} | {x['side']} | [{x['detail']}]({x['link']}) |")
        if len(g) > top_n:
            more.append(f"{p['label']}: {len(g) - top_n} more")
    if more:
        L += ["", f"_Plus {'; '.join(more)} (all in history.csv)._"]
    L.append("")

    L += ["## What each mismatch means", ""]
    for p in pairs.values():
        n = 0 if f.empty else int((f["pair"] == p["id"]).sum())
        L.append(f"- **{p['label']}** ({p.get('side', '')}, {n} this week): {' '.join(str(p.get('meaning', '')).split())}")
    L += ["", "## What to do with a lead", "",
          "1. Open the filings link and find both line items in the latest 10-Q; read the note that explains each.",
          "2. Pull 8-12 quarters (Edgar tools or the 10-Qs) to see whether the gap is a trend or one odd quarter.",
          "3. Ask Claude to run the **forensic-lead-hunter** skill on the ticker: it tests which story the numbers tell.",
          "4. If it holds, **consensus-variant-view** checks whether the Street has noticed, then **pitch-coach**.", ""]
    L += ["## Did every check work?", "", "| Check | Status | Note |", "|---|---|---|"]
    L += [f"| {c} | {ok} | {n} |" for c, ok, n in STATUS]
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", help="run one pair id from mismatch.yaml")
    a = ap.parse_args()
    with open(os.path.join(ROOT, "mismatch.yaml")) as fh:
        cfg = yaml.safe_load(fh)
    os.makedirs(os.path.join(OUT, "reports"), exist_ok=True)

    companies = rf.load_companies()
    try:
        floats = rf.load_public_float()
        log("public float lookup", "PASS", f"{len(floats)} companies")
    except Exception as e:  # noqa: BLE001
        floats = pd.Series(dtype=float)
        log("public float lookup", "FAIL", str(e)[:200])

    flags, tables = scan(cfg, a.only)
    f, rank = build(cfg, flags, companies, floats)
    md = report(cfg, f, rank, tables, companies, rf.watchlist_tickers())
    for p in (os.path.join(OUT, "LATEST.md"), os.path.join(OUT, "reports", f"{TODAY}.md")):
        with open(p, "w") as fh:
            fh.write(md)
    with open(os.path.join(OUT, "run_log.csv"), "a") as fh:
        if fh.tell() == 0:
            fh.write("run_date,check,status,note\n")
        for c, ok, n in STATUS:
            fh.write(f"{TODAY},{c},{ok},\"{str(n).replace(chr(34), chr(39))}\"\n")
    print(f"\n{len(rank)} companies flagged. Report: data/mismatch/LATEST.md")


if __name__ == "__main__":
    main()
