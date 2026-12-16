"""
freight_watch.py: the freight + trucking cycle, from free government data (every Monday).

What it does, in plain English:
  1. Asks the federal trucking regulator (FMCSA, data.transportation.gov) how many trucking
     companies got permission to haul for hire each day, how many had that permission revoked
     (nearly always because their insurance lapsed, i.e. they are going out of business), how
     many FMCSA shut down, how many drivers were pulled off the road for failing English
     checks, how many roadside inspections and crashes there were, and how many new DOT
     numbers were registered. Grants minus revocations = trucking capacity entering or leaving.
  2. Counts roadside inspections of each PUBLIC carrier's trucks (Knight-Swift, Werner, Old
     Dominion...) as a weekly read on how much its fleet is driving, its share of all US
     inspections (rough market share), and how often its trucks get put out of service
     (rising = maintenance being skimped, a cash-squeeze tell). Also saves each carrier's
     registered fleet size so changes show up.
  3. Pulls the classic freight indexes from FRED (Cass shipments and spend, ATA tonnage,
     truckload prices, diesel, trucking jobs, truck sales, rail carloads) and the trucking stocks.
  4. Scores the cycle (how many signals say capacity is tightening) and writes
     data/freight/LATEST.md (why.py adds a "why it matters" box) + CSV history.

Every source is keyless and free. Run: python freight_watch.py
"""
from __future__ import annotations

import datetime as dt
import io
import os
import sys
import time

import pandas as pd
import yaml

from altdata import common

OUT = "data/freight"
SODA = "https://data.transportation.gov/resource/{}.json"
DS = {  # FMCSA datasets on data.transportation.gov (all refreshed daily)
    "authhist": "9mw4-x3tu",      # legacy AuthHist (revocation notices; FMCSA froze it on 20 May 2026)
    "m_auth": "p9yb-q9bt",        # Motus Complete AuthHist - All With History (grants, status changes)
    "m_revoke": "nnvr-vhtn",      # Motus Complete RevokeSuspend - All With History (notices since 18 May 2026)
    "m_ins": "8smm-x75n",         # Motus Complete InsHist - All With History (insurance cancellations)
    "census": "az4n-8mr2",        # Company Census File (every DOT number, fleet size)
    "oos": "p2mt-9ige",           # Out of service orders
    "insp": "fx4q-ay7w",          # Vehicle Inspection File
    "crash": "aayw-vxb3",         # Crash File
    "viol": "8mt8-2mdr",          # SMS Input - Violation (24 months of violations)
}
LOG: list[dict] = []
MOTUS = pd.Timestamp("2026-05-18")   # FMCSA's switch to its new "Motus" registration system
# Series whose history before the switch was migrated or kept differently: until a full year of
# Motus data exists, compare the last 13 weeks with the 13 weeks before instead of a year ago.
MOTUS_KEYS = {"grants_carrier", "grants_broker", "revoke_carrier", "revoke_broker", "revoke_final", "ins_cancel"}
# The new system's first months were messy (backlogs, batch clean-ups), so comparisons only use
# weeks after CLEAN_START, as "last N weeks vs the N weeks before" (set in freight.yaml).
CLEAN_START = pd.Timestamp("2026-09-01")
MW = 6
NOTES: list[str] = []


def motus_mode(w):
    return bool(len(w)) and (w.index[-1] - pd.Timedelta(weeks=52 + MW)) < CLEAN_START


def declump(w, key):
    """Replace one-off batch weeks (over 3x the typical week, e.g. FMCSA clearing a backlog in one
    go) with the typical week, so a records clean-up doesn't look like an exodus."""
    base = w[w.index >= CLEAN_START]
    if len(base) < 4:
        return w
    med = base.median()
    big = base[base > 3 * med]
    for d, v in big.items():
        NOTES.append(f"{key}: week ending {d:%b %d %Y} had {v:,.0f} (over 3x a normal week, likely a records batch); counted as {med:,.0f}")
    w = w.copy()
    w[big.index] = med
    return w


def change(w, n, key):
    """% change used everywhere: vs a year ago, or (FMCSA-switch series, first year) last MW weeks vs the MW before."""
    if key in MOTUS_KEYS and motus_mode(w):
        if len(w[w.index >= CLEAN_START]) < 2 * MW:
            return float("nan")
        a, b = window(w, MW), window(w, MW, MW)
        return (a / b - 1) * 100 if b and b == b and a == a else float("nan")
    return yoy(w, n)


def log(step, ok, note=""):
    LOG.append({"step": step, "ok": ok, "note": str(note)[:220]})


def load():
    with open("freight.yaml") as f:
        return yaml.safe_load(f)


def today():
    return pd.Timestamp(common.today())


def soda(key, params, step):
    """One query to data.transportation.gov (Socrata). Returns a DataFrame (empty on failure)."""
    try:
        r = common.get(SODA.format(DS[key]), params={"$limit": 50000, **params}, timeout=240)
        df = pd.DataFrame(r.json())
        log(step, True, f"{len(df)} rows")
        return df
    except Exception as e:
        log(step, False, e)
        return pd.DataFrame()


# ---------------------------------------------------------------- pulling FMCSA data
def daily(df, date_col, fmt, value="count"):
    """Turn Socrata rows (date text + count) into a daily pandas Series."""
    if df.empty:
        return pd.Series(dtype=float)
    d = pd.to_datetime(df[date_col], format=fmt, errors="coerce")
    v = pd.to_numeric(df[value], errors="coerce").fillna(0)
    return v.groupby(d).sum().sort_index()


def pull_fmcsa(cfg):
    yrs = int(cfg.get("years", 3))
    start = today() - pd.DateOffset(years=yrs)
    s = {}

    # 1. Carriers entering and leaving. FMCSA moved to its new "Motus" registration system on
    #    18 May 2026, so exit notices are the old file before that date and the Motus file after.
    prop, brok = "Motor Carrier of Property (Except Household Goods)", "Broker of Property (Except Household Goods)"
    g = soda("m_auth", {"$select": "status_change_date, op_auth_type, count(*) as count",
                        "$where": f"upper(reason) = 'GRANTED' AND status_change_date between '{start:%Y%m%d}' and '{today():%Y%m%d}' "
                                  f"AND op_auth_type in ('{prop}', '{brok}')",
                        "$group": "status_change_date, op_auth_type"}, "FMCSA Motus authorities granted")
    if len(g):
        s["grants_carrier"] = daily(g[g.op_auth_type == prop], "status_change_date", "%Y%m%d")
        s["grants_broker"] = daily(g[g.op_auth_type == brok], "status_change_date", "%Y%m%d")
    years = [str(y) for y in range(start.year, MOTUS.year + 1)]
    like = " OR ".join(f"orig_served_date like '%/{y}'" for y in years)
    a = soda("authhist", {"$select": "orig_served_date, mod_col_1, count(*) as count",
                          "$where": f"original_action_desc = 'INVOLUNTARY REVOCATION' AND mod_col_1 in ('COMMON','BROKER') AND ({like})",
                          "$group": "orig_served_date, mod_col_1"}, "FMCSA legacy revocation notices (to May 2026)")
    r = soda("m_revoke", {"$select": "order1_serve_date, op_auth_type, count(*) as count",
                          "$where": "order1_type_desc like '%Involuntary%'", "$group": "order1_serve_date, op_auth_type"},
             "FMCSA Motus involuntary suspension notices")
    for key, old_kind, new_kind in [("revoke_carrier", "COMMON", prop), ("revoke_broker", "BROKER", brok)]:
        parts = []
        if len(a):
            o = daily(a[a.mod_col_1 == old_kind], "orig_served_date", "%m/%d/%Y")
            parts.append(o[o.index < MOTUS])
        if len(r):
            n = daily(r[r.op_auth_type == new_kind], "order1_serve_date", "%Y%m%d")
            parts.append(n[(n.index >= MOTUS) & (n.index <= today())])
        if parts:
            s[key] = pd.concat(parts).sort_index()
    # Authorities that actually ended (inactive because revoked / suspended for no insurance)
    f = soda("m_auth", {"$select": "status_change_date, count(*) as count",
                        "$where": f"op_auth_status = 'Inactive' AND op_auth_type = '{prop}' AND "
                                  f"(reason = 'Revoked' OR reason like 'Involuntary Suspension%' OR reason like 'Inactivated - insurance%') "
                                  f"AND status_change_date between '{start:%Y%m%d}' and '{today():%Y%m%d}'",
                        "$group": "status_change_date"}, "FMCSA Motus authorities ended")
    s["revoke_final"] = daily(f, "status_change_date", "%Y%m%d")
    # Liability (BIPD) insurance policies cancelled outright (not replaced by a new policy)
    i = soda("m_ins", {"$select": "cancl_effective_date, count(*) as count",
                       "$where": f"ins_type_desc = 'BIPD' AND filing_status_reason = 'CANCEL' AND "
                                 f"cancl_effective_date between '{start:%Y%m%d}' and '{today():%Y%m%d}'",
                       "$group": "cancl_effective_date"}, "FMCSA Motus liability insurance cancellations")
    s["ins_cancel"] = daily(i, "cancl_effective_date", "%Y%m%d")

    # 2. New DOT registrations (add_date is YYYYMMDD text, so text comparison works)
    c = soda("census", {"$select": "add_date, count(*) as count", "$where": f"add_date >= '{start:%Y%m%d}'",
                        "$group": "add_date"}, "FMCSA new DOT registrations")
    s["new_dot"] = daily(c, "add_date", "%Y%m%d")

    # 3. FMCSA out-of-service (shut-down) orders, by reason
    o = soda("oos", {"$select": "oos_date, oos_reason, count(*) as count", "$where": f"oos_date >= '{start:%Y-%m-%d}'",
                     "$group": "oos_date, oos_reason"}, "FMCSA out-of-service orders")
    if len(o):
        o["oos_reason"] = o["oos_reason"].fillna("")
        s["oos_all"] = daily(o, "oos_date", "%Y-%m-%d")
        s["oos_new_entrant"] = daily(o[o.oos_reason.str.startswith("New Entrant")], "oos_date", "%Y-%m-%d")
        s["oos_unfit"] = daily(o[o.oos_reason.str.contains("Unfit|Imminent", regex=True)], "oos_date", "%Y-%m-%d")
        s["oos_fines"] = daily(o[o.oos_reason.str.contains("fine", case=False)], "oos_date", "%Y-%m-%d")

    # 4. Roadside inspections nationwide + vehicle out-of-service orders written at the roadside
    i = soda("insp", {"$select": "insp_date, count(*) as count, sum(vehicle_oos_total::number) as voos",
                      "$where": f"insp_date >= '{start:%Y%m%d}'", "$group": "insp_date"},
             "FMCSA roadside inspections")
    s["insp"] = daily(i, "insp_date", "%Y%m%d")
    s["insp_voos"] = daily(i, "insp_date", "%Y%m%d", "voos") if "voos" in i else pd.Series(dtype=float)

    # 5. Truck and bus crashes reported
    k = soda("crash", {"$select": "report_date, count(*) as count", "$where": f"report_date >= '{start:%Y%m%d}'",
                       "$group": "report_date"}, "FMCSA crashes")
    s["crash"] = daily(k, "report_date", "%Y%m%d")

    # 6. English-language-proficiency violations (391.11(b)(2)); dates are DD-MON-YY text
    e = soda("viol", {"$select": "insp_date, oos_indicator, count(*) as count", "$where": "viol_code like '39111B2%'",
                      "$group": "insp_date, oos_indicator"}, "FMCSA English-proficiency violations")
    if len(e):
        s["elp_all"] = daily(e, "insp_date", "%d-%b-%y")
        s["elp_oos"] = daily(e[e.oos_indicator.astype(str).str.lower() == "true"], "insp_date", "%d-%b-%y")
    return s


def pull_carriers(cfg):
    """Inspections per public carrier per day, plus each carrier's registered fleet."""
    start = today() - pd.DateOffset(years=2)
    dots = sorted({d for c in cfg["carriers"].values() for d in c["dots"]})
    inlist = ",".join(f"'{d}'" for d in dots)
    i = soda("insp", {"$select": "dot_number, insp_date, count(*) as count, sum(vehicle_oos_total::number) as voos",
                      "$where": f"insp_date >= '{start:%Y%m%d}' AND dot_number in ({inlist})",
                      "$group": "dot_number, insp_date"}, "FMCSA inspections of public carriers")
    fleet = soda("census", {"$select": "dot_number, legal_name, power_units, total_drivers, mcs150_mileage, "
                                       "mcs150_mileage_year, mcs150_date, status_code",
                            "$where": f"dot_number in ({inlist})"}, "FMCSA registered fleets")
    return i, fleet


def pull_fred(cfg):
    out = {}
    start = (today() - pd.DateOffset(years=4)).date().isoformat()
    for item in cfg.get("fred", []):
        try:
            r = common.get("https://fred.stlouisfed.org/graph/fredgraph.csv",
                           params={"id": item["code"], "cosd": start}, timeout=60)
            df = pd.read_csv(io.StringIO(r.text))
            ser = pd.to_numeric(df[df.columns[1]], errors="coerce")
            ser.index = pd.to_datetime(df[df.columns[0]])
            out[item["code"]] = ser.dropna()
            log(f"FRED {item['code']}", True)
        except Exception as e:
            log(f"FRED {item['code']}", False, e)
        time.sleep(0.5)
    return out


def pull_stocks(cfg):
    tick = sorted({t for g in cfg.get("stocks", {}).values() for t in g} | {"SPY"})
    try:
        import yfinance as yf
        px = yf.download(tick, period="2y", interval="1d", auto_adjust=True, progress=False, threads=True)["Close"]
        log("Yahoo prices", True, f"{px.shape[1]} tickers")
        return px
    except Exception as e:
        log("Yahoo prices", False, e)
        return pd.DataFrame()


# ---------------------------------------------------------------- math helpers
def weekly(s, lag):
    """Daily -> weekly (Mon-Sun) totals, keeping only weeks that ended at least `lag` days ago."""
    if s is None or s.empty:
        return pd.Series(dtype=float)
    w = s.resample("W-SUN").sum()
    last = s[s > 0].index.max()
    return w[(w.index <= today() - pd.Timedelta(days=lag)) & (w.index <= last + pd.Timedelta(days=6))]


def window(w, n, back=0):
    """Sum of n weeks ending `back` weeks before the last complete week."""
    if len(w) < n + back:
        return float("nan")
    end = len(w) - back
    return float(w.iloc[end - n:end].sum())


def yoy(w, n):
    a, b = window(w, n), window(w, n, 52)
    return (a / b - 1) * 100 if b and b == b and a == a else float("nan")


def fp(x, d=0):
    return "n/a" if x != x else f"{x:+.{d}f}%"


def f1(x):
    return "n/a" if x != x else f"{x:.1f}"


def f2(x):
    return "n/a" if x != x else f"{x:.2f}%"


def fnum(x):
    return "n/a" if x != x else f"{x:,.0f}"


# ---------------------------------------------------------------- report sections
def capacity_section(s, lags):
    W = {}
    W["revoke_final"] = declump(weekly(s.get("revoke_final"), lags.get("authority", 3)), "Authorities ended")
    W["ins_cancel"] = declump(weekly(s.get("ins_cancel"), lags.get("authority", 3)), "Insurance cancelled")
    W["insp"] = weekly(s.get("insp"), lags.get("inspections", 14))
    W["insp_voos"] = weekly(s.get("insp_voos"), lags.get("inspections", 14))
    W["crash"] = weekly(s.get("crash"), lags.get("crashes", 60))
    W["elp_all"] = weekly(s.get("elp_all"), lags.get("elp", 45))
    W["elp_oos"] = weekly(s.get("elp_oos"), lags.get("elp", 45))
    W["new_dot"] = weekly(s.get("new_dot"), lags.get("registrations", 3))
    for k in ("grants_carrier", "grants_broker", "revoke_carrier", "revoke_broker"):
        W[k] = declump(weekly(s.get(k), lags.get("authority", 3)), k)
    for k in ("oos_all", "oos_new_entrant", "oos_unfit", "oos_fines"):
        W[k] = weekly(s.get(k), lags.get("oos_orders", 3))
    m = {}  # numbers the cycle score and the stocks check use

    def line(label, key, extra=""):
        w = W.get(key, pd.Series(dtype=float))
        if w.empty:
            return f"- {label}: no data this run (see Run status)"
        stale = w.index.max() < today() - pd.Timedelta(days=40)
        a4, a13 = change(w, 4, key), change(w, 13, key)
        if stale and key not in ("crash", "elp_oos", "elp_all"):
            extra += f" (WARNING: this source stops at {w.index.max():%b %d %Y}; left out of the cycle score)"
        else:
            m[key] = (a4, a13)
        if key in MOTUS_KEYS and motus_mode(w):
            return (f"- {label}: {fnum(window(w, 4) / 4)} a week over the last 4 weeks; last {MW} weeks "
                    f"{fp(a13)} vs the {MW} weeks before (year-over-year not comparable until late 2027: FMCSA system switch){extra}")
        return (f"- {label}: {fnum(window(w, 4) / 4)} a week over the last 4 weeks, "
                f"{fp(a4)} vs a year ago (last 13 weeks: {fp(a13)}){extra}")

    L = ["\n## Carrier capacity (FMCSA)\n",
         "Trucking is a commodity market: when too many trucks chase too little freight, rates fall, small carriers "
         "run out of cash, their insurance lapses and FMCSA revokes their authority. Fewer new entrants + more "
         "revocations = capacity leaving = rates turn up about 2-3 quarters later.\n"]
    L.append(line("New for-hire carrier authorities granted", "grants_carrier"))
    L.append(line("Carrier exit notices (insurance lapsed: revocation, since May 2026 'involuntary suspension')", "revoke_carrier"))
    L.append(line("Liability insurance policies cancelled (not replaced)", "ins_cancel"))
    L.append(line("Carrier authorities that actually ended (revoked or suspended)", "revoke_final"))
    if not W["grants_carrier"].empty and not W["revoke_final"].empty:
        mm = motus_mode(W["grants_carrier"])
        n, back = (MW, MW) if mm else (13, 52)
        g, r = window(W["grants_carrier"], n), window(W["revoke_final"], n)
        g0, r0 = window(W["grants_carrier"], n, back), window(W["revoke_final"], n, back)
        when = f"the {n} weeks before" if mm else "the same 13 weeks a year ago"
        m["net13"], m["net13_then"] = g - r, g0 - r0
        L.append(f"- Net change in for-hire carriers, last {n} weeks: {g - r:+,.0f} (new authorities minus authorities that ended; "
                 f"{when}: {g0 - r0:+,.0f}). Negative = the trucking fleet is shrinking")
    if not W["grants_carrier"].empty and not W["revoke_carrier"].empty:
        L.append(f"- Exit notices per new authority, last {MW} weeks: {window(W['revoke_carrier'], MW) / window(W['grants_carrier'], MW):.2f} "
                 "(most notices get fixed within 30 days; this is the stress gauge, the line above is the real exits)")
    L.append(line("Broker authorities granted", "grants_broker"))
    L.append(line("Broker exit notices", "revoke_broker"))
    L.append("- Note: FMCSA switched to its new Motus registration system on 18 May 2026 and renamed revocations "
             "'involuntary suspensions'. Its first months were messy (backlogs, batch clean-ups), so these lines compare "
             f"the last {MW} weeks with the {MW} before, using only weeks since {CLEAN_START:%b %Y}, until a clean year exists.")
    for note in NOTES:
        L.append(f"  - Adjusted: {note}")
    L.append(line("New DOT numbers registered (all kinds)", "new_dot"))
    L.append(line("FMCSA shut-down orders (all reasons)", "oos_all"))
    L.append(line("  of which new entrants failing or dodging their safety audit", "oos_new_entrant"))
    L.append(line("  of which unfit / imminent hazard", "oos_unfit"))
    L.append(line("English-proficiency out-of-service violations", "elp_oos",
                  " (drivers pulled off the road; 2025-26 enforcement)"))

    L.append("\n## Road activity (FMCSA)\n")
    L.append(line("Roadside inspections", "insp", " (also moves with police staffing and blitz weeks)"))
    if not W["insp"].empty and not W["insp_voos"].empty:
        a = 100 * window(W["insp_voos"], 13) / window(W["insp"], 13)
        b = 100 * window(W["insp_voos"], 13, 52) / window(W["insp"], 13, 52)
        m["voos_rate"] = (a, b)
        L.append(f"- Vehicle out-of-service orders per 100 inspections, last 13 weeks: {a:.1f} vs {b:.1f} a year ago")
    L.append(line("Truck and bus crashes reported", "crash"))

    # Weekly table (last 12 complete weeks of the authority data)
    keys = [("grants_carrier", "Carrier grants"), ("revoke_carrier", "Carrier exit notices"), ("ins_cancel", "Insurance cancelled"),
            ("grants_broker", "Broker grants"), ("revoke_broker", "Broker exits"),
            ("oos_all", "Shut-down orders"), ("new_dot", "New DOT numbers"), ("insp", "Inspections")]
    base = W["grants_carrier"] if not W["grants_carrier"].empty else W["insp"]
    if not base.empty:
        L.append("\n**Week by week** (week ending Sunday; same week a year ago in brackets)\n")
        L.append("| Week ending | " + " | ".join(k[1] for k in keys) + " |\n|---|" + "---:|" * len(keys))
        for wk in base.index[-12:][::-1]:
            cells = []
            for k, _ in keys:
                w = W.get(k, pd.Series(dtype=float))
                v = w.get(wk, float("nan"))
                ly = w.get(wk - pd.Timedelta(weeks=52), float("nan"))
                cells.append("" if v != v else f"{v:,.0f} ({'n/a' if ly != ly else f'{ly:,.0f}'})")
            L.append(f"| {wk:%b %d %Y} | " + " | ".join(cells) + " |")
    return L, m, W


def carriers_section(cfg, insp, fleet, W, lags):
    L = ["\n## Public carriers: roadside inspections as an activity read\n",
         "More inspections of a carrier's trucks = more of its trucks on the road (inspections are random-ish "
         "at scales and roadside). Share of all US inspections is a rough market-share read. Vehicle out-of-service "
         "orders per 100 inspections rising = trucks in worse repair (maintenance cut to save cash). Last 13 complete "
         "weeks vs the same weeks a year ago.\n"]
    out_rows = []
    if insp.empty:
        L.append("No carrier inspection data this run (see Run status).")
        return L, out_rows
    insp = insp.copy()
    insp["d"] = pd.to_datetime(insp["insp_date"], format="%Y%m%d", errors="coerce")
    for c in ("count", "voos"):
        insp[c] = pd.to_numeric(insp.get(c), errors="coerce").fillna(0)
    total = W.get("insp", pd.Series(dtype=float))
    fl = fleet.copy() if len(fleet) else pd.DataFrame(columns=["dot_number", "power_units", "total_drivers"])
    for c in ("power_units", "total_drivers"):
        if c in fl:
            fl[c] = pd.to_numeric(fl[c], errors="coerce")
    prev = pd.read_csv(f"{OUT}/carriers.csv", dtype={"dot_number": str}) if os.path.exists(f"{OUT}/carriers.csv") else pd.DataFrame()
    L.append("| Ticker | Company | Segment | Inspections (13 wk) | YoY | Share of US | Share a year ago | "
             "Vehicle OOS per 100 | A year ago | Registered trucks | Drivers |\n|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for t, c in cfg["carriers"].items():
        sub = insp[insp["dot_number"].astype(str).isin(c["dots"])]
        dl = sub.groupby("d")[["count", "voos"]].sum()
        w = weekly(dl["count"], lags.get("inspections", 14)) if len(dl) else pd.Series(dtype=float)
        v = weekly(dl["voos"], lags.get("inspections", 14)) if len(dl) else pd.Series(dtype=float)
        # align to the national weeks so empty weeks count as zero
        if len(total):
            w = w.reindex(total.index, fill_value=0)
            v = v.reindex(total.index, fill_value=0)
        a, b = window(w, 13), window(w, 13, 52)
        g = (a / b - 1) * 100 if b else float("nan")
        sh = 100 * a / window(total, 13) if len(total) else float("nan")
        sh0 = 100 * b / window(total, 13, 52) if len(total) else float("nan")
        oo = 100 * window(v, 13) / a if a else float("nan")
        oo0 = 100 * window(v, 13, 52) / b if b else float("nan")
        f = fl[fl["dot_number"].astype(str).isin(c["dots"])] if len(fl) else fl
        pu = f["power_units"].sum() if "power_units" in f and len(f) else float("nan")
        dr = f["total_drivers"].sum() if "total_drivers" in f and len(f) else float("nan")
        tk = t.lstrip("_")
        label = tk if t.startswith("_") else f"[{tk}](https://finance.yahoo.com/quote/{tk})"
        L.append(f"| {label} | {c['name']} | {c['segment']} | {fnum(a)} | {fp(g)} | {f2(sh)} | {f2(sh0)} | "
                 f"{f1(oo)} | {f1(oo0)} | {fnum(pu)} | {fnum(dr)} |")
        out_rows.append({"ticker": tk, "public": not t.startswith("_"), "segment": c["segment"], "insp13": a,
                         "yoy": g, "share": sh, "share0": sh0, "oos": oo, "oos0": oo0})
    # Plain-English callouts
    big = [r for r in out_rows if r["insp13"] == r["insp13"] and r["insp13"] >= 300]
    for r in sorted(big, key=lambda r: r["yoy"] if r["yoy"] == r["yoy"] else 0):
        if r["yoy"] == r["yoy"] and abs(r["yoy"]) >= 15:
            word = "fewer" if r["yoy"] < 0 else "more"
            L.append(f"- Carrier activity: {r['ticker']} trucks inspected {fp(r['yoy'])} vs a year ago "
                     f"({word} trucks on the road, or a fleet {'shrinking' if r['yoy'] < 0 else 'growing'})")
        if r["oos"] == r["oos"] and r["oos0"] == r["oos0"] and r["oos"] - r["oos0"] >= 3 and r["insp13"] >= 400:
            L.append(f"- Maintenance warning: {r['ticker']} vehicle out-of-service rate {r['oos']:.1f} per 100 "
                     f"inspections vs {r['oos0']:.1f} a year ago")
    # Fleet changes vs the last saved snapshot
    if len(fl) and len(prev):
        last = prev.sort_values("run_date").groupby("dot_number").tail(1).set_index("dot_number")
        for _, row in fl.iterrows():
            d = str(row["dot_number"])
            if d in last.index:
                old = pd.to_numeric(last.loc[d, "power_units"], errors="coerce")
                new = row.get("power_units")
                if old and new == new and old == old and abs(new / old - 1) >= 0.05:
                    L.append(f"- Fleet filing change: {row.get('legal_name', d)} now reports {new:,.0f} trucks vs {old:,.0f} "
                             f"({fp((new / old - 1) * 100)}) on its MCS-150 (filed {row.get('mcs150_date', '?')})")
    return L, out_rows


def fred_section(cfg, F):
    L = ["\n## Freight indexes (FRED)\n",
         "| Series | Latest | As of | vs a year ago | 3 months earlier |\n|---|---:|---|---:|---:|"]
    m = {}
    for item in cfg.get("fred", []):
        s = F.get(item["code"])
        if s is None or s.empty:
            L.append(f"| {item['label']} | n/a | | | |")
            continue
        last, d = s.iloc[-1], s.index[-1]
        ly = s[s.index <= d - pd.DateOffset(years=1)]
        q = s[s.index <= d - pd.DateOffset(months=3)]
        y = (last / ly.iloc[-1] - 1) * 100 if len(ly) else float("nan")
        m[item["code"]] = y
        prev = q.iloc[-1] if len(q) else float("nan")
        when = d.strftime("%b %d %Y") if len(s) > 1 and (s.index[-1] - s.index[-2]).days < 20 else d.strftime("%b %Y")
        L.append(f"| {item['label']} | {last:,.2f} | {when} | {fp(y, 1)} | {prev:,.2f} |")
    sh, ex = F.get("FRGSHPUSM649NCIS"), F.get("FRGEXPUSM649NCIS")
    if sh is not None and ex is not None and len(sh) and len(ex):
        rate = (ex / sh).dropna()
        ly = rate[rate.index <= rate.index[-1] - pd.DateOffset(years=1)]
        if len(ly):
            m["cass_rate"] = (rate.iloc[-1] / ly.iloc[-1] - 1) * 100
            L.append(f"\n- Cass implied freight rates (spend / shipments): {fp(m['cass_rate'], 1)} vs a year ago ({rate.index[-1]:%b %Y})")
    for code, label in [("PCU484121484121", "Truckload price index"), ("GASDESW", "Diesel"),
                        ("FRGSHPUSM649NCIS", "Cass shipments"), ("CES4348400001", "Trucking jobs")]:
        if m.get(code) == m.get(code) and code in m:
            L.append(f"- {label}: {fp(m[code], 1)} vs a year ago")
    return L, m


def stocks_section(cfg, px):
    L = ["\n## Trucking stocks vs the S&P 500\n"]
    m = {}
    if px is None or px.empty or "SPY" not in px:
        L.append("No price data this run.")
        return L, m

    def rel(t, n):
        s = px[t].dropna() if t in px else pd.Series(dtype=float)
        spy = px["SPY"].dropna()
        if len(s) <= n or len(spy) <= n:
            return float("nan")
        return ((s.iloc[-1] / s.iloc[-1 - n]) / (spy.iloc[-1] / spy.iloc[-1 - n]) - 1) * 100

    L.append("| Group | Ticker | 3 months vs S&P | 1 year vs S&P |\n|---|---|---:|---:|")
    for grp, ticks in cfg.get("stocks", {}).items():
        vals = []
        for t in ticks:
            a, b = rel(t, 63), rel(t, 252)
            vals.append(a)
            L.append(f"| {grp} | [{t}](https://finance.yahoo.com/quote/{t}) | {fp(a)} | {fp(b)} |")
        v = [x for x in vals if x == x]
        m[grp] = sum(v) / len(v) if v else float("nan")
    L.append("")
    for grp, v in m.items():
        L.append(f"- {grp} stocks, 3 months vs S&P (average): {fp(v)}")
    return L, m


def cycle(m, fm, sm):
    """Count how many signals point to capacity tightening (good for truckload carriers' pricing)."""
    tests = []

    def t(name, val, cond, ok):
        if val == val and val is not None:
            tests.append((name, ok if cond else not ok, val))

    t("carrier exit notices rising (recent weeks)", m.get("revoke_carrier", (0, float("nan")))[1], True,
      m.get("revoke_carrier", (0, 0))[1] > 5)
    t("new carrier authorities falling (recent weeks)", m.get("grants_carrier", (0, float("nan")))[1], True,
      m.get("grants_carrier", (0, 0))[1] < -5)
    t("net for-hire carriers shrinking (recent weeks)", m.get("net13", float("nan")), True, m.get("net13", 0) < 0)
    t("English-proficiency OOS rising (13 wk YoY)", m.get("elp_oos", (0, float("nan")))[1], True,
      m.get("elp_oos", (0, 0))[1] > 25)
    t("truckload price index up YoY", fm.get("PCU484121484121", float("nan")), True, fm.get("PCU484121484121", 0) > 0)
    t("Cass implied rates up YoY", fm.get("cass_rate", float("nan")), True, fm.get("cass_rate", 0) > 0)
    t("Cass shipments up YoY (demand)", fm.get("FRGSHPUSM649NCIS", float("nan")), True, fm.get("FRGSHPUSM649NCIS", 0) > 0)
    n, k = len(tests), sum(1 for x in tests if x[1])
    L = ["\n## Cycle read\n"]
    if not n:
        return ["\n## Cycle read\n", "Not enough data this run."]
    if k / n >= 0.7:
        read = "TIGHTENING: capacity leaving and rates rising; carrier pricing power is coming back"
    elif k / n >= 0.4:
        read = "TURNING: mixed; some capacity has left but rates and volumes are not convincingly up"
    else:
        read = "LOOSE: still a carrier's recession; plenty of trucks, weak rates"
    L.append(f"- Cycle score: {k} of {n} signals point to tightening. Read: {read}")
    for name, ok, val in tests:
        L.append(f"  - {'YES' if ok else 'no '} {name} ({val:+,.1f}{'' if 'net' in name else '%'})")
    tl = sm.get("Truckload", float("nan"))
    if tl == tl:
        if tl > 10 and k / n < 0.4:
            L.append(f"- Stocks vs data mismatch: truckload stocks beat the S&P by {tl:+.0f}% over 3 months but the data still reads loose; "
                     "the market is pricing a recovery the FMCSA numbers don't show yet")
        elif tl < -10 and k / n >= 0.7:
            L.append(f"- Stocks vs data mismatch: truckload stocks lag the S&P by {tl:+.0f}% over 3 months while the data reads tightening; "
                     "the recovery may not be priced in")
    return L


# ---------------------------------------------------------------- saving + main
def save_history(s, fleet):
    rows = []
    for k, v in s.items():
        if v is not None and len(v):
            w = v.resample("W-SUN").sum()
            rows += [{"series": k, "week_ending": d.date().isoformat(), "value": float(x)} for d, x in w.items()]
    if rows:
        pd.DataFrame(rows).to_csv(f"{OUT}/weekly.csv", index=False)
    if len(fleet):
        f = fleet.copy()
        f.insert(0, "run_date", common.today())
        path = f"{OUT}/carriers.csv"
        old = pd.read_csv(path, dtype=str) if os.path.exists(path) else pd.DataFrame()
        allf = pd.concat([old, f.astype(str)], ignore_index=True).drop_duplicates(["run_date", "dot_number"], keep="last")
        allf.to_csv(path, index=False)


def main():
    cfg = load()
    os.makedirs(OUT, exist_ok=True)
    lags = cfg.get("lag_days", {})
    global CLEAN_START, MW
    CLEAN_START = pd.Timestamp(cfg.get("motus", {}).get("clean_start", "2026-09-01"))
    MW = int(cfg.get("motus", {}).get("window_weeks", 6))
    s = pull_fmcsa(cfg)
    insp, fleet = pull_carriers(cfg)
    F = pull_fred(cfg)
    px = pull_stocks(cfg)

    cap, m, W = capacity_section(s, lags)
    car, _ = carriers_section(cfg, insp, fleet, W, lags)   # reads the old carriers.csv, so before saving
    fre, fm = fred_section(cfg, F)
    stk, sm = stocks_section(cfg, px)
    L = [f"# Freight and trucking: {common.today()}\n",
         "Weekly read on the US freight cycle from free federal trucking data (FMCSA: carriers entering and leaving, "
         "shut-downs, inspections, crashes), the classic freight indexes (Cass, ATA, truckload prices, diesel) and the "
         "trucking stocks. Useful for any trucking, logistics, freight-exposed retailer/consumer or industrial pitch, "
         "and for trucking restructuring cases."]
    L += cycle(m, fm, sm) + cap + car + fre + stk
    save_history(s, fleet)
    bad = [x for x in LOG if not x["ok"]]
    L.append("\n## Run status\n")
    L.append(f"{len(LOG) - len(bad)} steps worked, {len(bad)} failed."
             + "".join(f"\n- FAILED {b['step']}: {b['note']}" for b in bad)
             + "".join(f"\n- {x['step']}: {x['note'] or 'ok'}" for x in LOG if x["ok"]))
    L.append("\nSources: FMCSA open data on data.transportation.gov (AuthHist, Company Census, Out of Service Orders, "
             "Vehicle Inspection File, Crash File, SMS violations); FRED; Yahoo Finance. History: data/freight/weekly.csv, "
             "data/freight/carriers.csv.")
    md = "\n".join(L) + "\n"
    with open(f"{OUT}/LATEST.md", "w") as f:
        f.write(md)
    pd.DataFrame(LOG).assign(run_date=common.today()).to_csv(
        f"{OUT}/run_log.csv", mode="a", header=not os.path.exists(f"{OUT}/run_log.csv"), index=False)
    print(md)
    if len(bad) == len(LOG):
        sys.exit(1)


if __name__ == "__main__":
    main()
