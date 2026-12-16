"""
activists_13f.py: weekly ACTIVIST + TOP FUND tracker.

WHAT IT DOES, in plain words
  Part 1, activists (Schedule 13D). Anyone who buys 5%+ of a company AND wants to influence
     it (push for a sale, new board members, buybacks, a breakup) must file a "13D" within
     10 days. A new 13D from a known activist (Elliott, Starboard, Trian...) is a ready-made
     catalyst: you can read their demands in Item 4 of the filing. Every week this lists:
       - new 13Ds from known activists (list in smartmoney.yaml)
       - 13D/A amendments from known activists: often the moment a fight escalates (new
         letter, proxy fight, settlement)
       - other new 13Ds at listed companies (less famous investors, still a catalyst)
  Part 2, famous funds (Form 13F). Every fund managing $100M+ must list its US stock
     holdings 45 days after each quarter. This compares each fund on your list (smartmoney.yaml)
     quarter over quarter: new positions, big adds, exits, big trims. Then it looks ACROSS
     funds: a stock that several of them bought in the same quarter is a "consensus buy",
     worth knowing whether you're long (you have company) or short (you're fighting them).
     13Fs are old news by the time they come out (up to 45 days late) and show only longs,
     so treat them as idea leads and "who owns this" context, not timing signals.

OUTPUT (data/activists/)
    LATEST.md              this week's report (the Monday email shows the top of it)
    reports/<date>.md      every week's report
    13d_history.csv        every 13D/13D-A seen, so repeat filers stand out
    13f/<cik>_<quarter>.csv  each fund's holdings, saved once per quarter (no re-downloading)
    cusip_map.csv          CUSIP (the ID on a 13F) -> ticker, from the free OpenFIGI service
    run_log.csv            PASS/FAIL for each step

Costs nothing: GitHub's free computers (.github/workflows/smart_money.yml), free SEC data.
To run by hand:  python activists_13f.py
"""
import datetime as dt
import os
import re
import sys
import time
import traceback
import xml.etree.ElementTree as ET

import pandas as pd
import requests
import yaml

from altdata import common
from screen import fts_forms, load_tickers

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "activists")
TODAY = dt.date.today()
RUN_DATE = TODAY.isoformat()
LOG = []


def log(step, status, note=""):
    print(f"[{status}] {step}: {note}")
    LOG.append({"run_date": RUN_DATE, "step": step, "status": status, "note": str(note)[:300]})


def musd(x):
    return f"${x / 1e6:,.0f}M" if x >= 1e6 else f"${x / 1e3:,.0f}k"


# ===========================================================================
# Part 1: 13D activist stakes
# ===========================================================================
def is_known(name, known):
    return next((k for k in known if re.search(r"\b" + re.escape(k), name, re.I)), None)


def collect_13d(cfg, tickers):
    start = (TODAY - dt.timedelta(days=cfg["lookback_days"])).isoformat()
    # Two searches: asking for originals and amendments together returns only amendments.
    parts = []
    for forms in ("SC 13D,SCHEDULE 13D", "SC 13D/A,SCHEDULE 13D/A"):
        try:
            parts.append(fts_forms(forms, start))
        except Exception:  # noqa: BLE001  (if the SEC insists on search words, give it some)
            parts.append(fts_forms(forms, start, query='"purpose of transaction"'))
    parts = [p for p in parts if len(p)]
    df = pd.concat(parts, ignore_index=True).drop_duplicates("adsh") if parts else pd.DataFrame()
    rows = []
    for _, r in df.iterrows():
        pairs = list(zip(r["ciks"], r["names"]))
        tgt = [(c, nm) for c, nm in pairs if c in tickers.index]
        if not tgt:
            continue    # target isn't a listed US stock
        investors = [nm for c, nm in pairs if c != tgt[0][0]]
        who = "; ".join(investors[:3]) or "?"
        rows.append(dict(run_date=RUN_DATE, filed=r["filed"].date(), form=r["form"],
                         amendment=str(r["form"]).endswith("/A"),
                         ticker=tickers.loc[tgt[0][0], "ticker"], company=tgt[0][1], investor=who,
                         known_activist=is_known(who, cfg["known_activists"]) or "", link=r["link"]))
    return pd.DataFrame(rows)


# ===========================================================================
# Part 2: 13F holdings of famous funds
# ===========================================================================
def fund_filings(cik):
    """The fund's name on file at the SEC and its 13F-HR filings, newest first."""
    d = common.get_json(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json")
    r = d["filings"]["recent"]
    f = pd.DataFrame({"form": r["form"], "acc": r["accessionNumber"], "filed": r["filingDate"],
                      "period": r["reportDate"]})
    f = f[f["form"] == "13F-HR"].drop_duplicates("period")   # original filings, one per quarter
    return d.get("name", "?"), f.reset_index(drop=True)


def strip_ns(root):
    for el in root.iter():
        if "}" in el.tag:
            el.tag = el.tag.split("}", 1)[1]
    return root


def holdings(cik, acc, period):
    """One 13F's holdings, aggregated by CUSIP. Saved to disk so each quarter downloads once."""
    cache = os.path.join(OUT, "13f", f"{int(cik)}_{period}.csv")
    if os.path.exists(cache):
        return pd.read_csv(cache, dtype={"cusip": str})
    base = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc.replace('-', '')}/"
    items = common.get_json(base + "index.json")["directory"]["item"]
    xmls = [i["name"] for i in items if i["name"].lower().endswith(".xml") and "primary_doc" not in i["name"].lower()]
    if not xmls:
        raise RuntimeError(f"no information table in {base}")
    root = strip_ns(ET.fromstring(common.get(base + xmls[0]).content))
    rows = []
    for it in root.iter("infoTable"):
        g = lambda tag: (it.findtext(tag) or "").strip()  # noqa: E731
        rows.append(dict(issuer=g("nameOfIssuer"), cusip=g("cusip").upper(), put_call=g("putCall"),
                         value=float(g("value") or 0), shares=float(it.findtext("shrsOrPrnAmt/sshPrnamt") or 0)))
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    # Values are in dollars since 2023 (thousands before). Some funds still file in thousands,
    # so check: if the implied share price is mostly under $1, it's thousands.
    implied = (df["value"] / df["shares"].where(df["shares"] > 0)).median()
    if period < "2022-12-31" or (pd.notna(implied) and implied < 1):
        df["value"] *= 1000
    df = df[df["put_call"] == ""]       # stock only; puts/calls are bets, not ownership
    df = df.groupby("cusip", as_index=False).agg(issuer=("issuer", "first"), value=("value", "sum"),
                                                  shares=("shares", "sum"))
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    df.to_csv(cache, index=False)
    time.sleep(0.3)
    return df


def compare(new, old, cfg):
    """Quarter-over-quarter changes for one fund."""
    m = new.merge(old[["cusip", "shares", "value"]], on="cusip", how="outer", suffixes=("", "_old"))
    m["issuer"] = m["issuer"].fillna(m["cusip"].map(old.set_index("cusip")["issuer"]))
    m = m.fillna({"shares": 0, "value": 0, "shares_old": 0, "value_old": 0})
    total = new["value"].sum() or 1
    m["weight"] = m["value"] / total * 100
    m["chg_pct"] = (m["shares"] / m["shares_old"].where(m["shares_old"] > 0) - 1) * 100
    floor = cfg["min_position_musd"] * 1e6
    big = cfg["big_change_pct"]
    m["action"] = ""
    m.loc[(m["shares_old"] == 0) & (m["value"] >= floor), "action"] = "NEW"
    m.loc[(m["shares"] == 0) & (m["value_old"] >= floor), "action"] = "EXIT"
    m.loc[(m["shares_old"] > 0) & (m["chg_pct"] >= big) & (m["value"] >= floor), "action"] = "ADD"
    m.loc[(m["shares"] > 0) & (m["chg_pct"] <= -big) & (m["value_old"] >= floor), "action"] = "TRIM"
    return m


def map_cusips(cusips):
    """CUSIP -> ticker via OpenFIGI (free, no key: 25 requests a minute, 10 CUSIPs each).
    Results are cached in cusip_map.csv so each CUSIP is looked up only once ever."""
    path = os.path.join(OUT, "cusip_map.csv")
    known = pd.read_csv(path, dtype=str).fillna("") if os.path.exists(path) else pd.DataFrame(columns=["cusip", "ticker"])
    have = dict(zip(known["cusip"], known["ticker"]))
    todo = [c for c in dict.fromkeys(cusips) if c and c not in have]
    for i in range(0, len(todo), 10):
        batch = todo[i:i + 10]
        jobs = [{"idType": "ID_CUSIP", "idValue": c, "exchCode": "US"} for c in batch]
        try:
            r = requests.post("https://api.openfigi.com/v3/mapping", json=jobs, timeout=30,
                              headers={"Content-Type": "application/json"})
            if r.status_code == 429:
                time.sleep(30)
                r = requests.post("https://api.openfigi.com/v3/mapping", json=jobs, timeout=30,
                                  headers={"Content-Type": "application/json"})
            r.raise_for_status()
            for c, res in zip(batch, r.json()):
                data = res.get("data") or []
                have[c] = data[0].get("ticker", "") if data else ""
        except Exception as e:  # noqa: BLE001
            log("cusip->ticker", "FAIL", f"{type(e).__name__}: {e}")
            break
        time.sleep(2.5)
    pd.DataFrame({"cusip": list(have), "ticker": list(have.values())}).to_csv(path, index=False)
    return have


def collect_13f(full):
    funds, cfg = full["funds"], full["thirteen_f"]
    changes, summary, fails = [], [], []
    for f in funds:
        try:
            sec_name, fl = fund_filings(f["cik"])
            if len(fl) < 1:
                fails.append(f"{f['name']}: no 13F-HR filings for CIK {f['cik']} ({sec_name})")
                continue
            new = holdings(f["cik"], fl.loc[0, "acc"], fl.loc[0, "period"])
            old = holdings(f["cik"], fl.loc[1, "acc"], fl.loc[1, "period"]) if len(fl) > 1 else new.iloc[0:0]
            m = compare(new, old, cfg)
            m["fund"], m["period"] = f["name"], fl.loc[0, "period"]
            changes.append(m)
            summary.append(dict(fund=f["name"], sec_name=sec_name, period=fl.loc[0, "period"],
                                filed=fl.loc[0, "filed"], positions=len(new), value=new["value"].sum(),
                                new=(m["action"] == "NEW").sum(), exits=(m["action"] == "EXIT").sum()))
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            fails.append(f"{f['name']}: {type(e).__name__}: {str(e)[:120]}")
        time.sleep(0.5)
    ch = pd.concat(changes, ignore_index=True) if changes else pd.DataFrame()
    summ = pd.DataFrame(summary)
    if len(summ):
        # A fund whose newest 13F is 2+ quarters older than everyone else's probably files under a
        # new SEC number now. Search recent 13Fs for its name and suggest the CIK to use instead.
        newest = pd.Timestamp(summ["period"].max())
        for i, s in summ.iterrows():
            if pd.Timestamp(s["period"]) < newest - pd.Timedelta(days=100):
                word = re.sub(r"\(.*\)", "", s["fund"]).strip()
                hint = ""
                try:
                    start = (TODAY - dt.timedelta(days=200)).isoformat()
                    hits = fts_forms("13F-HR", start, query=f'"{word}"', max_hits=50)
                    cand = {(c, n) for cs, ns in zip(hits.get("ciks", []), hits.get("names", []))
                            for c, n in zip(cs, ns) if word.split()[0].lower() in n.lower()}
                    hint = "; ".join(f"{n} = CIK {c}" for c, n in sorted(cand)[:3])
                except Exception:  # noqa: BLE001
                    pass
                summ.loc[i, "stale"] = (f"newest 13F found is {s['period']}: the fund may have stopped filing "
                                        f"or moved to a new SEC number" + (f" (candidates: {hint})" if hint else ""))
    return ch, summ, fails


# ===========================================================================
# Report
# ===========================================================================
def table_13d(df, limit=None):
    L = ["| Ticker | Company | Investor | Form | Filed |", "|---|---|---|---|---|"]
    for _, r in (df.head(limit) if limit else df).iterrows():
        L.append(f"| [{r['ticker']}]({r['link']}) | {str(r['company'])[:30]} | {str(r['investor'])[:45]} | "
                 f"{r['form']} | {pd.Timestamp(r['filed']):%b %d} |")
    return L + [""]


def write_report(d13, ok13, ch, summ, fails, tickers_of, watch, cfg_a):
    L = [f"# Activists and top funds: week of {RUN_DATE}", ""]
    L += ["New activist stakes (13D) are ready-made catalysts: read Item 4 of the filing for their demands. "
          "Fund moves (13F) are up to 45 days old, so use them for ideas and 'who owns this', not timing.", ""]

    # ---- 13D
    if not ok13:
        L += ["**The 13D search FAILED this week** (see run_log.csv).", ""]
    d13 = d13 if d13 is not None else pd.DataFrame()
    new = d13[~d13["amendment"]] if len(d13) else d13
    amend = d13[d13["amendment"]] if len(d13) else d13
    known_new = new[new["known_activist"] != ""] if len(new) else new
    known_amend = amend[amend["known_activist"] != ""] if len(amend) else amend
    other = new[new["known_activist"] == ""] if len(new) else new
    L += ["## New stakes from known activists", ""]
    L += table_13d(known_new) if len(known_new) else ["None this week.", ""]
    L += ["## Known activists stepping up an existing campaign (13D/A)", ""]
    L += table_13d(known_amend) if len(known_amend) else ["None this week.", ""]
    L += [f"## Other new 13D stakes ({len(other)})", ""]
    L += table_13d(other, cfg_a["max_other_13ds"]) if len(other) else ["None this week.", ""]
    if len(watch) and len(d13):
        hit = d13[d13["ticker"].isin(watch)]
        if len(hit):
            L += ["**Your watchlist:**"] + table_13d(hit)

    # ---- 13F
    L += ["## Top funds (13F): what they bought and sold last quarter", ""]
    if summ is None or summ.empty:
        L += ["No 13F data this week (see run_log.csv).", ""]
    else:
        latest_q = summ["period"].max()
        cur = ch[ch["period"] == latest_q]
        fresh = summ[pd.to_datetime(summ["filed"]) >= pd.Timestamp(TODAY - dt.timedelta(days=8))]
        L += [f"Latest quarter: **{latest_q}** ({(summ['period'] == latest_q).sum()} of {len(summ)} funds have filed it). "
              + (f"Filed this week: {', '.join(fresh['fund'])}." if len(fresh) else "No fund on your list filed this week."), ""]
        # Consensus: several funds buying the same stock in the same quarter
        buys = cur[cur["action"].isin(["NEW", "ADD"])]
        sells = cur[cur["action"].isin(["EXIT", "TRIM"])]
        for title, grp, note in [("Consensus buys (2+ funds new or adding)", buys, "bought"),
                                 ("Consensus sells (2+ funds exiting or trimming)", sells, "sold")]:
            c = grp.groupby("cusip").agg(issuer=("issuer", "first"), n=("fund", "nunique"),
                                         funds=("fund", lambda s: ", ".join(sorted(set(s)))),
                                         value=("value", "sum"), value_old=("value_old", "sum"))
            c = c[c["n"] >= 2].sort_values(["n", "value"], ascending=False)
            L += [f"### {title}", ""]
            if c.empty:
                L += ["None.", ""]
                continue
            L += ["| Ticker | Company | # funds | Who |", "|---|---|---|---|"]
            for cu, r in c.head(12).iterrows():
                L.append(f"| {tickers_of.get(cu, '') or '?'} | {str(r['issuer'])[:28]} | {r['n']} | {r['funds'][:70]} |")
            L.append("")
        # Per fund
        L += ["### Fund by fund (biggest moves)", ""]
        for _, s in summ.sort_values("value", ascending=False).iterrows():
            m = ch[(ch["fund"] == s["fund"]) & (ch["period"] == s["period"])]
            moves = []
            for act in ["NEW", "ADD", "TRIM", "EXIT"]:
                a = m[m["action"] == act]
                a = a.sort_values("value_old" if act == "EXIT" else "value", ascending=False).head(4)
                if len(a):
                    items = [f"{tickers_of.get(r['cusip'], '') or str(r['issuer'])[:18]}"
                             + (f" ({r['weight']:.1f}%)" if act != "EXIT" else "") for _, r in a.iterrows()]
                    moves.append(f"{act.lower()}: {', '.join(items)}")
            L.append(f"- **{s['fund']}** ({s['period']}, {musd(s['value'])}, {s['positions']} stocks; SEC name: "
                     f"{s['sec_name']}): " + ("; ".join(moves) if moves else "no big moves")
                     + (f" **STALE: {s['stale']}; fix its cik in smartmoney.yaml**" if pd.notna(s.get("stale")) else ""))
        L.append("")
        L.append("(%) = share of the fund's US stock portfolio. new/exit = first appearance or gone; "
                 "add/trim = shares up or down 50%+.")
        L.append("")
        # Watchlist ownership
        if len(watch):
            rev = {}
            for cu, t in tickers_of.items():
                rev.setdefault(t, []).append(cu)
            own = cur[cur["cusip"].isin([c for t in watch for c in rev.get(t, [])]) & (cur["shares"] > 0)]
            L += ["### Do these funds own your watchlist names?", ""]
            if own.empty:
                L += [f"None of the funds above own {', '.join(watch)} (as of {latest_q}).", ""]
            else:
                for _, r in own.iterrows():
                    L.append(f"- {tickers_of.get(r['cusip'])}: {r['fund']} owns {musd(r['value'])} "
                             f"({r['weight']:.1f}% of fund){', ' + r['action'] if r['action'] else ''}")
                L.append("")
    if fails:
        L += ["Funds that couldn't be read this week: " + "; ".join(fails), ""]
    L += ["---", "Source: SEC EDGAR (13D full-text search, 13F filings); tickers from OpenFIGI. "
          "Fund list and known activists: smartmoney.yaml."]
    text = "\n".join(L) + "\n"
    os.makedirs(os.path.join(OUT, "reports"), exist_ok=True)
    for p in (os.path.join(OUT, "LATEST.md"), os.path.join(OUT, "reports", f"{RUN_DATE}.md")):
        with open(p, "w") as f:
            f.write(text)
    print(text)


def main():
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(ROOT, "smartmoney.yaml")) as f:
        full = yaml.safe_load(f)
    with open(os.path.join(ROOT, "watchlist.yaml")) as f:
        watch = [c["ticker"] for c in (yaml.safe_load(f) or {}).get("companies", []) if "." not in str(c["ticker"])]

    d13, ok13 = pd.DataFrame(), True
    try:
        tickers = load_tickers()
        d13 = collect_13d(full["activists"], tickers)
        log("13D", "PASS", f"{len(d13)} filings ({(~d13['amendment']).sum() if len(d13) else 0} new stakes)")
        if len(d13):
            p = os.path.join(OUT, "13d_history.csv")
            hist = pd.concat([pd.read_csv(p), d13], ignore_index=True) if os.path.exists(p) else d13
            hist.drop_duplicates("link", keep="first").to_csv(p, index=False)
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        log("13D", "FAIL", f"{type(e).__name__}: {e}")
        ok13 = False

    ch, summ, fails = pd.DataFrame(), pd.DataFrame(), []
    tickers_of = {}
    try:
        ch, summ, fails = collect_13f(full)
        log("13F", "PASS" if len(summ) else "FAIL", f"{len(summ)} of {len(full['funds'])} funds read" +
            (f"; problems: {'; '.join(fails)}" if fails else ""))
        if len(ch):
            latest_q = summ["period"].max()
            cur = ch[ch["period"] == latest_q]
            # every stock any fund holds or just sold (cached, so only new CUSIPs are looked up)
            tickers_of = map_cusips(list(cur.sort_values("value", ascending=False)["cusip"]))
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        log("13F", "FAIL", f"{type(e).__name__}: {e}")

    write_report(d13, ok13, ch, summ, fails, tickers_of, watch, full["activists"])
    p = os.path.join(OUT, "run_log.csv")
    pd.DataFrame(LOG).to_csv(p, mode="a", index=False, header=not os.path.exists(p))
    sys.exit(0 if ok13 and len(summ) else 1)


if __name__ == "__main__":
    main()
