"""
power_watch.py: grid interconnection queues, planned power plants and data center power deals.

What it does, in plain English:
  1. Grid queues. Every power plant, battery or giant load that wants to plug into the US grid
     must first join a public waiting line ("interconnection queue") at its grid operator.
     This reads all 7 big US queues (Texas, PJM, Midwest, plains, California, New York, New
     England) with the free gridstatus library, saves a slim copy, and compares it with last
     week's: what joined, what quit (withdrew), what finished, whose finish date slipped.
     It sums the line by fuel (gas, battery, solar...) because what developers ask to build
     today is what turbine, battery and solar makers sell 1-3 years from now.
  2. Data center tells. Projects whose name or owner looks like a data center or hyperscaler.
  3. EIA-860M. Every month utilities tell the US Energy Information Administration which
     plants they are building and when they will switch on, and which old plants they plan
     to close. Comparing two months shows new plans, delays, cancellations and postponed
     retirements (utilities keeping old coal/gas plants alive = they need the power).
  4. SEC full-text search for 8-Ks naming a power deal AND a data center (PPAs, electric
     service agreements, turbine reservations) in the last 8 days.
  5. FERC: filings to the federal power regulator mentioning data centers or large loads
     (co-location fights, special tariffs) in the last 8 days, from FERC's daily notices in
     the Federal Register (FERC's own eLibrary search blocks scripts).
  6. Writes data/power/LATEST.md (why.py adds the "Why it matters" box) + CSV history.

Free, no keys, no Claude credits. Each part fails on its own without breaking the others.
"""
import datetime as dt
import io
import os
import re
import sys
import time

import pandas as pd
import requests
import yaml

from altdata import common, edgar

OUT = "data/power"
SNAP = f"{OUT}/queue_snapshot.csv.gz"
COLS = {"Queue ID": "qid", "Project Name": "name", "Interconnecting Entity": "entity",
        "State": "state", "County": "county", "Generation Type": "gen_type",
        "Capacity (MW)": "mw", "Status": "status", "Queue Date": "queue_date",
        "Proposed Completion Date": "cod", "Withdrawn Date": "withdrawn_date",
        "Actual Completion Date": "done_date"}
FUELS = ["Gas", "Battery", "Solar", "Solar + battery", "Wind", "Nuclear", "Coal", "Load", "Other", "Not disclosed"]


def load():
    with open("power.yaml") as f:
        return yaml.safe_load(f)


def words_regex(words):
    words = [w.strip() for w in words if w and w.strip()]
    return re.compile(r"(?<![A-Za-z0-9])(?:" + "|".join(re.escape(w) for w in words) + r")(?![A-Za-z0-9])", re.I)


def fuel_of(t):
    t = str(t or "").lower()
    if not t.strip() or t.strip() in ("nan", "<na>", "none"):
        return "Not disclosed"
    has = lambda *ks: any(re.search(r"(?<![a-z])" + re.escape(k) + r"(?![a-z])", t) for k in ks)
    if has("load"):
        return "Load"
    solar, batt = has("solar", "photovoltaic", "pv"), has("battery", "batteries", "storage", "bess", "energy storage", "es")
    if solar and batt:
        return "Solar + battery"
    if batt:
        return "Battery"
    if solar:
        return "Solar"
    if has("wind", "offshore"):
        return "Wind"
    if has("nuclear", "uranium", "smr"):
        return "Nuclear"
    if has("coal"):
        return "Coal"
    if has("gas", "natural gas", "combustion turbine", "combined cycle", "ct", "cc", "ng", "reciprocating", "methane", "simple cycle"):
        return "Gas"
    return "Other"


def norm_status(s):
    s = str(s or "").lower()
    if "withdr" in s or "cancel" in s or "suspend" in s:
        return "Withdrawn"
    if "complet" in s or "operat" in s or "in service" in s or "commercial" in s or "done" in s:
        return "Completed"
    return "Active"


# ----------------------------------------------------------------------------- 1. grid queues
def pull_queues(cfg, log):
    try:
        import gridstatus
    except ImportError as e:
        log.append({"step": "gridstatus library", "ok": False, "note": f"not installed: {e}"})
        return pd.DataFrame()
    frames = []
    for iso in cfg.get("isos", []):
        try:
            cls = getattr(gridstatus, {"ERCOT": "Ercot"}.get(iso, iso))
            # PJM's class wants a key for its data API; the queue download doesn't use it. A free
            # official key (PJM Data Miner) can go in the PJM_API_KEY secret.
            obj = cls(api_key=os.environ.get("PJM_API_KEY") or "queue-only") if iso == "PJM" else cls()
            raw = obj.get_interconnection_queue()
            # fuel lives in different columns per grid operator (MISO often leaves fuelType blank)
            fcols = [c for c in raw.columns if c == "Generation Type" or re.search(
                r"fuel|technolog|facilitytype|^type", str(c), re.I)]
            gen = raw[fcols].astype("string").fillna("").agg(" ".join, axis=1).str.strip() if fcols else ""
            q = raw.reindex(columns=list(COLS)).rename(columns=COLS)
            q["gen_type"] = gen
            q.insert(0, "iso", iso)
            frames.append(q)
            log.append({"step": f"{iso} queue", "ok": True, "note": f"{len(q)} projects"})
        except Exception as e:
            log.append({"step": f"{iso} queue", "ok": False, "note": f"{type(e).__name__}: {str(e)[:160]}"})
        time.sleep(1)
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)
    df["qid"] = df["qid"].astype(str).str.strip()
    df["mw"] = pd.to_numeric(df["mw"], errors="coerce").fillna(0)
    df["fuel"] = df["gen_type"].map(fuel_of)
    other = df[df["fuel"] == "Other"].groupby("iso")["gen_type"].agg(lambda s: s.value_counts().head(4).to_dict())
    for iso, top in other.items():
        log.append({"step": f"{iso} fuel labels not sorted", "ok": True, "note": str(top)[:160]})
    df["status"] = df["status"].map(norm_status)
    for c in ["queue_date", "cod", "withdrawn_date", "done_date"]:
        df[c] = pd.to_datetime(df[c], errors="coerce", utc=True).dt.tz_localize(None).dt.date.astype("string")
    for c in ["name", "entity", "state", "county", "gen_type"]:
        df[c] = df[c].astype("string").str.strip().str.slice(0, 120)
    return df.drop_duplicates(["iso", "qid"], keep="first")


def diff_queues(old, new):
    """What changed since the last saved copy of the queues."""
    if old.empty or new.empty:
        return {}
    o = old.set_index(["iso", "qid"])
    n = new.set_index(["iso", "qid"])
    isos_now = set(new["iso"])
    o = o[o.index.get_level_values(0).isin(isos_now)]      # don't call an ISO's whole queue "gone" if its download failed
    n = n[n.index.get_level_values(0).isin(set(old["iso"]))]   # an ISO seen for the first time isn't all "new"
    both = n.index.intersection(o.index)
    added = n.loc[n.index.difference(o.index)].reset_index()
    added = added[added["status"] == "Active"]
    s_old, s_new = o.loc[both, "status"], n.loc[both, "status"]
    quit_ = n.loc[both][(s_new == "Withdrawn") & (s_old != "Withdrawn")].reset_index()
    gone = o.loc[o.index.difference(n.index)].reset_index()
    gone = gone[gone["status"] == "Active"].assign(status="Dropped off list")   # vanished = usually withdrawn
    withdrawn = pd.concat([quit_, gone], ignore_index=True)
    done = n.loc[both][(s_new == "Completed") & (s_old != "Completed")].reset_index()
    c_old = pd.to_datetime(o.loc[both, "cod"], errors="coerce")
    c_new = pd.to_datetime(n.loc[both, "cod"], errors="coerce")
    later = (c_new - c_old).dt.days
    sl = n.loc[both][(later > 60) & (s_new == "Active")].reset_index()
    sl["slip_days"] = later[(later > 60) & (s_new == "Active")].values
    sl["old_cod"] = o.loc[both, "cod"][(later > 60) & (s_new == "Active")].values
    return {"added": added, "withdrawn": withdrawn, "done": done, "slipped": sl}


def gw(mw):
    return f"{mw / 1000:,.1f} GW"


def fuel_table(df, read_across):
    L = ["| Fuel | Projects | MW | Read-across (who sells into this) |", "|---|---|---|---|"]
    g = df.groupby("fuel").agg(n=("qid", "count"), mw=("mw", "sum"))
    for f in FUELS:
        if f in g.index and g.loc[f, "n"]:
            L.append(f"| {f} | {int(g.loc[f, 'n'])} | {g.loc[f, 'mw']:,.0f} | {read_across.get(f, '')} |")
    return L


def project_rows(df, cols_ticker=None, limit=25):
    L = ["| ISO | Project | Owner / entity | State | Fuel | MW | Status | Queue date | Ticker |",
         "|---|---|---|---|---|---|---|---|---|"]
    for _, r in df.sort_values("mw", ascending=False).head(limit).iterrows():
        tk = cols_ticker(r) if cols_ticker else ""
        L.append(f"| {r['iso']} | {clean(r['name'])} | {clean(r['entity'])} | {clean(r['state'])} | {r['fuel']} | "
                 f"{r['mw']:,.0f} | {r['status']} | {clean(r.get('queue_date'))} | {tk} |")
    return L


def clean(x):
    s = "" if x is None or (isinstance(x, float) and pd.isna(x)) or str(x) in ("<NA>", "nan", "NaT") else str(x)
    return s.replace("|", "/").replace("\n", " ").strip()


def queue_section(cfg, q, old, log, company_re, ticker_of, dc_re):
    ra = cfg.get("read_across", {})
    L = ["\n## Grid interconnection queues (US grid operators)\n"]
    if q.empty:
        L.append("No queue data this run (see Run status).")
        return L, {}
    act = q[q["status"] == "Active"]
    today = pd.Timestamp(common.today())
    qd = pd.to_datetime(q["queue_date"], errors="coerce")
    last12 = q[(qd > today - pd.Timedelta(days=365))]
    prev12 = q[(qd <= today - pd.Timedelta(days=365)) & (qd > today - pd.Timedelta(days=730))]
    # shares use only projects whose fuel is public (MISO/PJM leave new requests blank for a while)
    share = lambda d, f: 100 * d.loc[d["fuel"] == f, "mw"].sum() / max(d.loc[d["fuel"] != "Not disclosed", "mw"].sum(), 1)
    gas_now, gas_then = share(last12, "Gas"), share(prev12, "Gas")
    L.append(f"- Active projects waiting in line: {len(act):,} ({gw(act['mw'].sum())}), across "
             f"{q['iso'].nunique()} grid operators.")
    for f in ["Gas", "Battery", "Solar", "Nuclear", "Load"]:
        a = act[act["fuel"] == f]
        if len(a):
            L.append(f"- Active {f.lower()} in queues: {gw(a['mw'].sum())} ({len(a):,} projects).")
    L.append(f"- Gas share of new queue requests: {gas_now:.0f}% (last 12 months, by MW) vs {gas_then:.0f}% the year before.")
    nd = last12.loc[last12["fuel"] == "Not disclosed", "mw"].sum()
    if nd:
        L.append(f"- Fuel not yet disclosed for {gw(nd)} of last-12-month requests (mostly MISO/PJM new cycles); shares above leave them out.")
    bat_now, bat_then = share(last12, "Battery"), share(prev12, "Battery")
    L.append(f"- Battery share of new queue requests: {bat_now:.0f}% (last 12 months) vs {bat_then:.0f}% the year before.")
    # withdrawal rate: share of projects that entered 2-5 years ago that have since quit
    old_cohort = q[(qd <= today - pd.Timedelta(days=730)) & (qd > today - pd.Timedelta(days=1825))]
    if len(old_cohort):
        wr = 100 * (old_cohort["status"] == "Withdrawn").mean()
        L.append(f"- Of projects that joined 2-5 years ago, {wr:.0f}% have since withdrawn, "
                 f"{100 * (old_cohort['status'] == 'Completed').mean():.0f}% are built.")
    d = diff_queues(old, q)
    if d:
        a, w, dn, sl = d["added"], d["withdrawn"], d["done"], d["slipped"]
        L.append(f"- New since last run: {len(a)} projects, {a['mw'].sum():,.0f} MW "
                 f"(gas {a.loc[a['fuel'] == 'Gas', 'mw'].sum():,.0f} MW).")
        L.append(f"- Withdrawn since last run: {len(w)} projects, {w['mw'].sum():,.0f} MW.")
        L.append(f"- Finished (now built) since last run: {len(dn)} projects, {dn['mw'].sum():,.0f} MW.")
        L.append(f"- Completion dates pushed later since last run: {len(sl)} projects, {sl['mw'].sum():,.0f} MW.")
    else:
        L.append("- Week-on-week changes start next run (this run saved the first copy of the queues).")

    L.append("\n### What developers asked to build in the last 12 months, by fuel\n")
    L += fuel_table(last12, ra)
    L.append("\nRead it like an order book 1-3 years out: a project needs a queue spot before it orders turbines, "
             "batteries or panels. Most solar/wind requests never get built (see withdrawal line); gas and "
             "battery requests backed by utilities convert much more often.")

    if d and len(d["added"]):
        L.append("\n### Biggest new projects since last run\n")
        L += project_rows(d["added"], ticker_of, 15)
    if d and len(d["withdrawn"]):
        L.append("\n### Biggest withdrawals since last run\n")
        L += project_rows(d["withdrawn"], ticker_of, 10)
    if d and len(d["slipped"]):
        L.append("\n### Biggest finish-date slips since last run\n")
        L.append("| ISO | Project | Owner / entity | Fuel | MW | Was due | Now due | Ticker |")
        L.append("|---|---|---|---|---|---|---|---|")
        for _, r in d["slipped"].sort_values("mw", ascending=False).head(10).iterrows():
            L.append(f"| {r['iso']} | {clean(r['name'])} | {clean(r['entity'])} | {r['fuel']} | {r['mw']:,.0f} | "
                     f"{clean(r['old_cod'])} | {clean(r['cod'])} | {ticker_of(r)} |")

    # data center tells
    txt = (q["name"].fillna("") + " " + q["entity"].fillna("")).astype(str)
    dc = q[txt.str.contains(dc_re) | (q["fuel"] == "Load")]
    dc = dc[dc["status"] != "Withdrawn"]
    L.append("\n## Data-center-linked projects in the queues\n")
    if len(dc):
        L.append(f"- Data-center-linked projects: {len(dc)} active or built ({gw(dc['mw'].sum())}). "
                 "(Name/owner mentions a data center, hyperscaler or compute company, or the request is a LOAD.)")
        if d:
            newdc = d["added"][d["added"]["qid"].isin(dc["qid"])]
            L.append(f"- New data-center-linked projects since last run: {len(newdc)}.")
        L.append("")
        L += project_rows(dc, ticker_of, 25)
    else:
        L.append("None matched by name this run. Most data centers hide behind LLC names; the EIA and SEC "
                 "sections below and utility load forecasts are the better tell.")

    # watched companies
    txt_ent = q["entity"].fillna("") + " " + q["name"].fillna("")
    q = q.assign(ticker=txt_ent.map(lambda s: (company_re(s) or "")))
    hit = q[q["ticker"] != ""]
    L.append("\n## Listed companies in the queues\n")
    if len(hit):
        L.append("| Ticker | Active projects | Active MW | Gas MW | Battery MW | Built | Withdrawn | New since last run |")
        L.append("|---|---|---|---|---|---|---|---|")
        newk = set(zip(d["added"]["iso"], d["added"]["qid"])) if d else set()
        quiet = []
        for tk, g in sorted(hit.groupby("ticker"), key=lambda kv: -kv[1].loc[kv[1]["status"] == "Active", "mw"].sum()):
            a = g[g["status"] == "Active"]
            nn = sum((i, x) in newk for i, x in zip(g["iso"], g["qid"]))
            if not len(a) and not nn:
                quiet.append(f"{tk} ({(g['status'] == 'Completed').sum()} built, {(g['status'] == 'Withdrawn').sum()} withdrawn)")
                continue
            L.append(f"| {tk} | {len(a)} | {a['mw'].sum():,.0f} | {a.loc[a['fuel'] == 'Gas', 'mw'].sum():,.0f} | "
                     f"{a.loc[a['fuel'] == 'Battery', 'mw'].sum():,.0f} | {(g['status'] == 'Completed').sum()} | "
                     f"{(g['status'] == 'Withdrawn').sum()} | {nn} |")
        if quiet:
            L.append("\nIn the queues only as finished or withdrawn projects: " + ", ".join(quiet) + ".")
        L.append("\nOnly projects filed under the company's own name show up here; many developers use project LLCs, "
                 "so treat these as a floor, not a total.")
    else:
        L.append("No watched company names matched (most queue entries are filed under project LLCs).")

    # history (one row per run per ISO x fuel)
    hist = act.groupby(["iso", "fuel"]).agg(projects=("qid", "count"), mw=("mw", "sum")).reset_index()
    hist.insert(0, "run_date", str(common.today()))
    path = f"{OUT}/queue_history.csv"
    old_h = pd.read_csv(path) if os.path.exists(path) else pd.DataFrame()
    if len(old_h):
        old_h = old_h[old_h["run_date"] != str(common.today())]
        prev = old_h[old_h["run_date"] == old_h["run_date"].max()]
        prev_gas = prev.loc[prev["fuel"] == "Gas", "mw"].sum()
        if prev_gas:
            now_gas = act.loc[act["fuel"] == "Gas", "mw"].sum()
            L.insert(3, f"- Active gas in queues vs last run: {100 * (now_gas / prev_gas - 1):+.1f}%.")
    pd.concat([old_h, hist], ignore_index=True).to_csv(path, index=False)
    return L, d


# ----------------------------------------------------------------------------- 3. EIA-860M
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
          "september", "october", "november", "december"]


def eia_file(year, month):
    url = f"https://www.eia.gov/electricity/data/eia860m/xls/{MONTHS[month - 1]}_generator{year}.xlsx"
    r = requests.get(url, headers={"User-Agent": common.user_agent()}, timeout=120)
    if r.status_code != 200 or r.content[:2] != b"PK":
        # older months move to the archive folder
        url = url.replace("/xls/", "/archive/xls/")
        r = requests.get(url, headers={"User-Agent": common.user_agent()}, timeout=120)
        if r.status_code != 200 or r.content[:2] != b"PK":
            return None, url
    return r.content, url


def eia_sheet(blob, name):
    raw = pd.read_excel(io.BytesIO(blob), sheet_name=name, header=None, dtype=str)
    hdr = next(i for i in range(min(10, len(raw))) if "Entity ID" in set(raw.iloc[i].astype(str)))
    df = raw.iloc[hdr + 1:].copy()
    df.columns = [str(c).strip() for c in raw.iloc[hdr]]
    df = df[pd.to_numeric(df["Plant ID"], errors="coerce").notna()]
    df["key"] = df["Plant ID"].astype(str) + "/" + df["Generator ID"].astype(str)
    mw = "Nameplate Capacity (MW)" if "Nameplate Capacity (MW)" in df else next(c for c in df if "Capacity" in c)
    df["mw"] = pd.to_numeric(df[mw], errors="coerce").fillna(0)
    return df


def ym(df, m, y):
    yy = pd.to_numeric(df.get(y), errors="coerce")
    mm = pd.to_numeric(df.get(m), errors="coerce").fillna(6)
    return yy * 12 + mm


def eia_section(cfg, log, company_re):
    L = ["\n## Power plants being built (EIA-860M, monthly government survey)\n"]
    today = common.today()
    got = []
    for back in range(1, 8):
        d = (pd.Timestamp(today) - pd.DateOffset(months=back))
        blob, url = eia_file(d.year, d.month)
        if blob:
            got.append((d, blob, url))
        if len(got) == 2:
            break
        time.sleep(0.5)
    if len(got) < 2:
        log.append({"step": "EIA-860M", "ok": False, "note": f"could not download two recent months (last tried {url})"})
        L.append("No EIA data this run (see Run status).")
        return L
    (d1, b1, u1), (d0, b0, _) = got
    try:
        p1, p0 = eia_sheet(b1, "Planned"), eia_sheet(b0, "Planned")
        o1, o0 = eia_sheet(b1, "Operating"), eia_sheet(b0, "Operating")
    except Exception as e:
        log.append({"step": "EIA-860M", "ok": False, "note": f"{type(e).__name__}: {str(e)[:160]}"})
        L.append("EIA file format changed (see Run status).")
        return L
    log.append({"step": "EIA-860M", "ok": True, "note": f"{d1:%B %Y} vs {d0:%B %Y}"})
    for df in (p1, p0, o1, o0):
        df["fuel"] = df.get("Technology", pd.Series("", index=df.index)).map(fuel_of)
        df["ticker"] = df["Entity Name"].fillna("").map(lambda s: company_re(s) or "")
    L.append(f"Latest month: {d1:%B %Y} (compared with {d0:%B %Y}). Source: {u1}\n")
    p1["when"] = ym(p1, "Planned Operation Month", "Planned Operation Year")
    p0["when"] = ym(p0, "Planned Operation Month", "Planned Operation Year")
    new = p1[~p1["key"].isin(p0["key"]) & ~p1["key"].isin(o0["key"])]
    m = p1.merge(p0[["key", "when", "Planned Operation Month", "Planned Operation Year"]], on="key", suffixes=("", "_old"))
    delayed = m[(m["when"] - m["when_old"]) >= 3]
    built = p0[p0["key"].isin(o1["key"])]
    dropped = p0[~p0["key"].isin(p1["key"]) & ~p0["key"].isin(o1["key"])]
    L.append(f"- Planned capacity in the pipeline: {gw(p1['mw'].sum())} ({len(p1):,} units); "
             f"gas {gw(p1.loc[p1['fuel'] == 'Gas', 'mw'].sum())}, battery {gw(p1.loc[p1['fuel'] == 'Battery', 'mw'].sum())}, "
             f"solar {gw(p1.loc[p1['fuel'].str.startswith('Solar'), 'mw'].sum())}.")
    L.append(f"- New planned units this month: {len(new)} ({new['mw'].sum():,.0f} MW; gas {new.loc[new['fuel'] == 'Gas', 'mw'].sum():,.0f} MW).")
    L.append(f"- Planned units delayed 3+ months: {len(delayed)} ({delayed['mw'].sum():,.0f} MW).")
    L.append(f"- Switched on this month: {len(built)} units ({built['mw'].sum():,.0f} MW).")
    L.append(f"- Dropped from plans (cancelled or postponed indefinitely): {len(dropped)} units ({dropped['mw'].sum():,.0f} MW).")
    # retirements pushed back = utilities keeping old plants for load growth
    rm, ry = "Planned Retirement Month", "Planned Retirement Year"
    if ry in o1 and ry in o0:
        o1["ret"], o0["ret"] = ym(o1, rm, ry), ym(o0, rm, ry)
        r = o1.merge(o0[["key", "ret", ry]], on="key", suffixes=("", "_old"))
        pushed = r[r["ret_old"].notna() & ((r["ret"].isna()) | (r["ret"] - r["ret_old"] >= 6))]
        fossil = pushed[pushed["Technology"].fillna("").str.contains("Coal|Gas|Petroleum", case=False)]
        L.append(f"- Retirements postponed or cancelled this month: {len(pushed)} units ({pushed['mw'].sum():,.0f} MW), "
                 f"of which coal/gas/oil {fossil['mw'].sum():,.0f} MW.")
        if len(pushed):
            L.append("\n### Old plants given a reprieve (retirement pushed 6+ months or scrapped)\n")
            L.append("| Owner | Ticker | Plant | State | Technology | MW | Was retiring | Now |")
            L.append("|---|---|---|---|---|---|---|---|")
            for _, x in pushed.sort_values("mw", ascending=False).head(12).iterrows():
                now = clean(x.get(ry)) or "no date (kept open)"
                L.append(f"| {clean(x['Entity Name'])} | {x['ticker']} | {clean(x['Plant Name'])} | {clean(x.get('Plant State'))} | "
                         f"{clean(x.get('Technology'))} | {x['mw']:,.0f} | {clean(x.get(ry + '_old'))} | {now} |")
    if len(delayed):
        L.append("\n### Biggest delays (planned start pushed 3+ months)\n")
        L.append("| Owner | Ticker | Plant | State | Technology | MW | Was | Now |")
        L.append("|---|---|---|---|---|---|---|---|")
        for _, x in delayed.sort_values("mw", ascending=False).head(12).iterrows():
            L.append(f"| {clean(x['Entity Name'])} | {x['ticker']} | {clean(x['Plant Name'])} | {clean(x.get('Plant State'))} | "
                     f"{clean(x.get('Technology'))} | {x['mw']:,.0f} | {clean(x['Planned Operation Month_old'])}/{clean(x['Planned Operation Year_old'])} | "
                     f"{clean(x['Planned Operation Month'])}/{clean(x['Planned Operation Year'])} |")
    if len(new):
        L.append("\n### Biggest new plans this month\n")
        L.append("| Owner | Ticker | Plant | State | Technology | MW | Planned start |")
        L.append("|---|---|---|---|---|---|---|")
        for _, x in new.sort_values("mw", ascending=False).head(12).iterrows():
            L.append(f"| {clean(x['Entity Name'])} | {x['ticker']} | {clean(x['Plant Name'])} | {clean(x.get('Plant State'))} | "
                     f"{clean(x.get('Technology'))} | {x['mw']:,.0f} | {clean(x['Planned Operation Month'])}/{clean(x['Planned Operation Year'])} |")
    tk = p1[p1["ticker"] != ""]
    if len(tk):
        L.append("\n### Listed companies' build plans (EIA)\n")
        L.append("| Ticker | Planned units | Planned MW | Gas MW | Battery MW | Delayed this month (MW) |")
        L.append("|---|---|---|---|---|---|")
        dl = delayed.groupby("ticker")["mw"].sum()
        for t, g in sorted(tk.groupby("ticker"), key=lambda kv: -kv[1]["mw"].sum()):
            L.append(f"| {t} | {len(g)} | {g['mw'].sum():,.0f} | {g.loc[g['fuel'] == 'Gas', 'mw'].sum():,.0f} | "
                     f"{g.loc[g['fuel'] == 'Battery', 'mw'].sum():,.0f} | {dl.get(t, 0):,.0f} |")
    # monthly history
    h = pd.DataFrame([{"month": f"{d1:%Y-%m}", "planned_mw": p1["mw"].sum(), "planned_gas_mw": p1.loc[p1["fuel"] == "Gas", "mw"].sum(),
                       "new_mw": new["mw"].sum(), "delayed_mw": delayed["mw"].sum(), "built_mw": built["mw"].sum(),
                       "dropped_mw": dropped["mw"].sum()}])
    path = f"{OUT}/eia_history.csv"
    old = pd.read_csv(path) if os.path.exists(path) else pd.DataFrame()
    pd.concat([old, h], ignore_index=True).drop_duplicates("month", keep="last").to_csv(path, index=False)
    return L


# ----------------------------------------------------------------------------- 4. SEC deals
TICKER_IN_NAME = re.compile(r"\(([A-Z][A-Z0-9.\-]{0,6})(?:,\s*[A-Z0-9.\-]+)*\)")


def sec_section(cfg, log, company_re=lambda s: ""):
    L = ["\n## SEC filings: power deals naming data centers (8-K / 6-K, last 8 days)\n"]
    start = common.today() - dt.timedelta(days=8)
    hits = []
    for q in cfg.get("sec_queries", []):
        try:
            r = edgar.full_text_search(q, forms="8-K,6-K", start=str(start), end=str(common.today()), max_hits=100)
            if len(r):
                r = r.assign(query=q.replace('"', ""))
                hits.append(r)
            time.sleep(0.4)
        except Exception as e:
            log.append({"step": f"SEC search {q}", "ok": False, "note": f"{type(e).__name__}: {str(e)[:120]}"})
    if not hits:
        L.append("No matching 8-Ks this week.")
        L.append("- SEC power-deal filings this week: 0.")
        return L
    df = pd.concat(hits, ignore_index=True)
    df["ticker"] = df["company"].map(lambda s: (TICKER_IN_NAME.search(s or "") or [None, ""])[1])
    df["who"] = df["company"].str.replace(r"\s*\(.*$", "", regex=True)
    df["ticker"] = [t or company_re(w) for t, w in zip(df["ticker"], df["who"])]
    g = df.groupby(["who", "ticker"]).agg(form=("form", "first"), filed=("filed", "max"), url=("url", "first"),
                                          what=("query", lambda s: "; ".join(sorted(set(s))))).reset_index()
    L.append(f"- SEC power-deal filings this week: {len(g)} companies.")
    L.append("\n| Company | Ticker | Form | Filed | Mentions | Link |")
    L.append("|---|---|---|---|---|---|")
    for _, r in g.sort_values("filed", ascending=False).head(30).iterrows():
        L.append(f"| {clean(r['who'])} | {r['ticker']} | {r['form']} | {r['filed']:%Y-%m-%d} | {r['what']} | [filing]({r['url']}) |")
    path = f"{OUT}/sec_hits.csv"
    old = pd.read_csv(path) if os.path.exists(path) else pd.DataFrame()
    pd.concat([old, df.astype(str)], ignore_index=True).drop_duplicates(["url", "query"]).to_csv(path, index=False)
    return L


# ----------------------------------------------------------------------------- 5. FERC
# FERC's own eLibrary search refuses scripts (403), so this reads FERC's notices in the
# Federal Register (official free API, no key). FERC prints a daily "Combined Notice of
# Filings" listing every filing (docket, who filed, what it is); we keep the entries that
# mention our words.
FR = "https://www.federalregister.gov/api/v1/documents.json"


def ferc_section(cfg, log, company_re=lambda s: ""):
    L = ["\n## FERC filings mentioning data centers or large loads (last 8 days)\n"]
    end = common.today()
    start = end - dt.timedelta(days=8)
    rows = []
    for q in cfg.get("ferc_queries", []):
        try:
            r = requests.get(FR, timeout=60, headers={"User-Agent": common.user_agent()}, params={
                "conditions[agencies][]": "federal-energy-regulatory-commission",
                "conditions[term]": f'"{q}"', "conditions[publication_date][gte]": str(start),
                "per_page": 50, "order": "newest",
                "fields[]": ["title", "document_number", "html_url", "publication_date", "raw_text_url", "docket_ids"]})
            r.raise_for_status()
            docs = r.json().get("results") or []
            n0 = len(rows)
            for d in docs:
                entries = []
                try:
                    txt = requests.get(d["raw_text_url"], timeout=60, headers={"User-Agent": common.user_agent()}).text
                    for blk in re.split(r"(?=Docket Numbers?:)", txt):
                        if q.lower() in blk.lower() and re.match(r"Docket Numbers?:", blk):
                            entries.append(blk)
                except Exception:
                    pass
                if not entries:      # a stand-alone notice or order: keep the document itself
                    rows.append({"query": q, "filed": d["publication_date"], "docket": ", ".join(d.get("docket_ids") or [])[:60],
                                 "who": clean(d["title"].split(";")[0])[:80] if ";" in d["title"] else "", "title": clean(d["title"])[:160], "url": d["html_url"]})
                for e in entries[:10]:
                    g = lambda k: (re.search(k + r":\s*(.+?)(?:\n\s*\n|\n[A-Z][a-z]+(?: [A-Za-z]+)*:)", e, re.S) or [None, ""])[1]
                    rows.append({"query": q, "filed": d["publication_date"],
                                 "docket": clean(" ".join(g(r"Docket Numbers?").split()))[:60],
                                 "who": clean(" ".join(g(r"Applicants?").split()))[:80],
                                 "title": clean(" ".join(g("Description").split()))[:200],
                                 "url": d["html_url"]})
                time.sleep(0.3)
            log.append({"step": f"FERC notices '{q}'", "ok": True, "note": f"{len(rows) - n0} entries"})
        except Exception as e:
            log.append({"step": f"FERC notices '{q}'", "ok": False, "note": f"{type(e).__name__}: {str(e)[:140]}"})
    if not rows:
        L.append("- FERC filings mentioning data centers or large loads this week: 0.")
        return L
    df = pd.DataFrame(rows).drop_duplicates(["docket", "who", "title"])
    df["ticker"] = df["who"].map(company_re)
    L.append(f"- FERC filings mentioning data centers or large loads this week: {len(df)}.")
    L.append("\n| Notice date | Docket | Filed by | Ticker | What | Link |")
    L.append("|---|---|---|---|---|---|")
    for _, r in df.sort_values("filed", ascending=False).head(30).iterrows():
        L.append(f"| {r['filed']} | {r['docket']} | {r['who']} | {r['ticker']} | {r['title']} | [notice]({r['url']}) |")
    path = f"{OUT}/ferc_hits.csv"
    old = pd.read_csv(path) if os.path.exists(path) else pd.DataFrame()
    pd.concat([old, df], ignore_index=True).drop_duplicates(["docket", "who", "title"]).to_csv(path, index=False)
    return L


# ----------------------------------------------------------------------------- main
def main():
    cfg = load()
    os.makedirs(OUT, exist_ok=True)
    log = []
    pats = {t: words_regex(n) for t, n in (cfg.get("companies") or {}).items()}

    def company_re(s):
        s = str(s or "")
        for t, p in pats.items():
            if p.search(s):
                return t
        return ""

    ticker_of = lambda r: company_re(f"{r.get('entity', '')} {r.get('name', '')}")
    dc_re = words_regex(cfg.get("datacenter_words", []))

    old = pd.read_csv(SNAP, dtype=str) if os.path.exists(SNAP) else pd.DataFrame()
    if len(old):
        old["mw"] = pd.to_numeric(old["mw"], errors="coerce").fillna(0)
    q = pull_queues(cfg, log)

    L = [f"# Power queues and data centers: {common.today()}\n",
         "Every new power plant, battery or giant data center must join a public grid waiting line before it can "
         "plug in, and utilities report the plants they are building to the government every month. This is the "
         "order book for turbines, batteries and solar 1-3 years out, and the clearest public read on how much "
         "power data centers really need."]
    try:
        part, _ = queue_section(cfg, q, old, log, company_re, ticker_of, dc_re)
    except Exception as e:
        log.append({"step": "queue analysis", "ok": False, "note": f"{type(e).__name__}: {str(e)[:160]}"})
        part = ["\n## Grid interconnection queues\n", "Analysis failed (see Run status)."]
    L += part
    for fn in (eia_section, sec_section, ferc_section):
        try:
            L += fn(cfg, log, company_re)
        except Exception as e:
            log.append({"step": fn.__name__, "ok": False, "note": f"{type(e).__name__}: {str(e)[:160]}"})

    if len(q):
        # keep the slim copy for next week's comparison; keep ISOs whose download failed from the old copy
        keep = old[~old["iso"].isin(set(q["iso"]))] if len(old) else pd.DataFrame()
        snap = pd.concat([keep, q], ignore_index=True)
        snap.to_csv(SNAP, index=False, compression="gzip")

    bad = [l for l in log if not l["ok"]]
    L.append("\n## Run status\n")
    L.append(f"{len(log) - len(bad)} steps worked, {len(bad)} failed." + "".join(f"\n- {b['step']}: {b['note']}" for b in bad)
             + "".join(f"\n- {l['step']}: {l['note']}" for l in log if l["ok"]))
    L.append("\nSources: ERCOT, PJM, MISO, SPP, CAISO, NYISO and ISO-NE interconnection queues (via the open-source "
             "gridstatus library); US EIA Form 860M; SEC EDGAR full-text search; FERC notices in the Federal Register.")
    md = "\n".join(L) + "\n"
    with open(f"{OUT}/LATEST.md", "w") as f:
        f.write(md)
    print(md)
    if len(bad) == len(log):
        sys.exit(1)


if __name__ == "__main__":
    main()
