"""
gov_health.py: government healthcare spending tracker (Medicare, Medicaid, Open Payments).

What it does, in plain English:
  1. Medicare: downloads CMS's "spending by drug" tables (Part D = pharmacy drugs, Part B =
     drugs a doctor gives in the office). Annual tables have 5 years per drug; quarterly tables
     have the newest year-to-date numbers (about 6 months behind). For each company in
     gov_health.yaml it adds up its drugs, finds the fastest risers and fallers, and checks
     how much of its Medicare business sits in drugs picked for price negotiation (IRA).
  2. Medicaid: asks the State Drug Utilization Data for each company's labeler code (first 5
     digits of its drug codes): units, prescriptions and dollars per drug per quarter.
     About 2 quarters behind, so it is often the freshest government read on volume.
  3. Open Payments: what each company paid US doctors per year (speaker fees, consulting,
     meals...). A jump usually means a launch push; a drop can mean a pullback.
  4. Writes data/gov_health/LATEST.md (with a "Why it matters" box from why.yaml) + CSVs.

Everything is free and needs no key. All numbers are GROSS (before the rebates drug makers
pay back), so treat $ as a volume-and-list-price signal, not as the company's revenue.
"""
import json
import os
import re
import sys
import time

import pandas as pd
import requests
import yaml

from altdata import common

OUT = "data/gov_health"
CMS_CATALOG = "https://data.cms.gov/data.json"
CMS_API = "https://data.cms.gov/data-api/v1/dataset/{id}/data"
MCD = "https://data.medicaid.gov/api/1"
OP = "https://openpaymentsdata.cms.gov/api/1"


def load():
    with open("gov_health.yaml") as f:
        return yaml.safe_load(f)


def http(method, url, log=None, **kw):
    """One web request with a few polite retries. Returns the JSON answer."""
    kw.setdefault("timeout", 120)
    kw.setdefault("headers", {"User-Agent": common.user_agent(), "Accept": "application/json"})
    last = None
    for attempt in range(4):
        try:
            r = requests.request(method, url, **kw)
            if r.status_code in (429, 500, 502, 503, 504):
                last = f"HTTP {r.status_code}"
                time.sleep(5 * (attempt + 1))
                continue
            r.raise_for_status()
            return r.json()
        except (requests.ConnectionError, requests.Timeout) as e:
            last = str(e)[:120]
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"{url[:90]}: {last}")


def fnum(s):
    return pd.to_numeric(s, errors="coerce")


def pct(a, b):
    try:
        return (a / b - 1) * 100 if b and a == a and b == b else float("nan")
    except ZeroDivisionError:
        return float("nan")


def fp(x):
    return "n/a" if x != x else f"{x:+.0f}%"


def musd(x):
    if x != x:
        return "n/a"
    return f"${x / 1e9:,.2f}bn" if abs(x) >= 1e9 else f"${x / 1e6:,.1f}m"


# ============================================================== 1. Medicare (data.cms.gov)

def cms_versions(cfg, log):
    """Dataset ids for each Medicare table, newest first, looked up in CMS's catalog."""
    out = {k: list(v.get("fallback") or []) for k, v in cfg["cms_datasets"].items()}
    try:
        cat = http("GET", CMS_CATALOG, timeout=180)
    except Exception as e:
        log.append({"step": "CMS catalog", "ok": False, "note": f"{e}; using fallback ids"})
        return out
    titles = {v["title"].lower(): k for k, v in cfg["cms_datasets"].items()}
    for d in cat.get("dataset", []):
        key = titles.get((d.get("title") or "").strip().lower())
        if not key:
            continue
        ids = []
        for dist in d.get("distribution", []):
            m = re.search(r"/data-api/v1/dataset/([0-9a-f-]{36})/data", dist.get("accessURL") or "")
            if m:
                latest = (dist.get("description") or "").lower() == "latest"
                ids.append((0 if latest else 1, dist.get("temporal") or dist.get("title") or "", m.group(1)))
        ids.sort(key=lambda t: (t[0], t[1]), reverse=False)
        latest = [i for p, t, i in ids if p == 0]
        rest = sorted([(t, i) for p, t, i in ids if p == 1], reverse=True)
        found = latest + [i for t, i in rest if i not in latest]
        if found:
            out[key] = found
    print("CMS datasets found:", out)
    log.append({"step": "CMS catalog", "ok": True,
                "note": "; ".join(f"{k}: {len(v)} versions" for k, v in out.items())})
    return out


def cms_table(ds_id, log, step):
    rows, off = [], 0
    while True:
        got = http("GET", CMS_API.format(id=ds_id), params={"size": 5000, "offset": off})
        if not isinstance(got, list):
            raise RuntimeError(f"unexpected answer: {str(got)[:120]}")
        rows += got
        if len(got) < 5000 or off > 400000:
            break
        off += 5000
        time.sleep(0.5)
    df = pd.DataFrame(rows)
    log.append({"step": step, "ok": True, "note": f"{len(df)} rows (dataset {ds_id[:8]})"})
    return df


def company_of(cfg):
    """Returns a function: (manufacturer, brand) -> ticker or None."""
    rules = []
    for t, c in cfg["companies"].items():
        for w in c.get("cms_names") or []:
            rules.append(("mftr", w.lower(), t))
        for b in c.get("brands") or []:
            rules.append(("brand", b.lower(), t))

    def f(mftr, brand):
        m, b = str(mftr).lower(), str(brand).lower()
        for kind, w, t in rules:
            if kind == "brand" and b.startswith(w):
                return t
        for kind, w, t in rules:
            if kind == "mftr" and w in m:
                return t
        return None
    return f


def negotiated(cfg):
    pairs = [(b.lower(), y, b) for y, bs in (cfg.get("negotiation") or {}).items() for b in bs]

    def f(brand, name=False):
        b = str(brand).lower()
        for w, y, orig in pairs:
            if b.startswith(w):
                return orig if name else int(y)
        return None
    return f


def tidy_annual(df, part):
    """Wide annual table (Tot_Spndng_2019 ... _2024) -> one row per drug/manufacturer/year."""
    if df.empty:
        return df
    if "Mftr_Name" not in df.columns:   # Part B is listed by billing code, without the maker
        df = df.assign(Mftr_Name="")
    df = df[df["Mftr_Name"].astype(str).str.lower() != "overall"].copy()
    years = sorted({int(m.group(1)) for c in df.columns for m in [re.fullmatch(r"Tot_Spndng_(\d{4})", c)] if m})
    out = []
    for y in years:
        part_df = pd.DataFrame({
            "part": part, "brand": df["Brnd_Name"].astype(str).str.strip(),
            "generic": df["Gnrc_Name"].astype(str).str.strip(), "mftr": df["Mftr_Name"].astype(str).str.strip(),
            "year": y, "spend": fnum(df.get(f"Tot_Spndng_{y}")), "claims": fnum(df.get(f"Tot_Clms_{y}")),
            "benes": fnum(df.get(f"Tot_Benes_{y}")), "units": fnum(df.get(f"Tot_Dsg_Unts_{y}"))})
        out.append(part_df)
    return pd.concat(out, ignore_index=True).dropna(subset=["spend"])


PERIOD = re.compile(r"(\d{4})\s*\(Q(\d)(?:\s*-\s*Q(\d))?\)")


def tidy_quarterly(df, part):
    """Quarterly table: Year = '2025 (Q1-Q4)' or '2026 (Q1)' (year to date)."""
    if df.empty:
        return df
    if "Mftr_Name" not in df.columns:
        df = df.assign(Mftr_Name="")
    df = df[df["Mftr_Name"].astype(str).str.lower() != "overall"].copy()
    yc = "Year" if "Year" in df.columns else next(c for c in df.columns if c.lower() in ("year", "period"))
    per = df[yc].astype(str).str.extract(PERIOD)
    out = pd.DataFrame({
        "part": part, "brand": df["Brnd_Name"].astype(str).str.strip(),
        "generic": df["Gnrc_Name"].astype(str).str.strip(), "mftr": df["Mftr_Name"].astype(str).str.strip(),
        "period": per[0].fillna("") + " Q1-Q" + per[2].fillna(per[1]).fillna(""),
        "year": fnum(per[0]), "q_to": fnum(per[2].fillna(per[1])),
        "spend": fnum(df.get("Tot_Spndng")), "claims": fnum(df.get("Tot_Clms")), "benes": fnum(df.get("Tot_Benes"))})
    return out.dropna(subset=["spend", "year"])


def pull_medicare(cfg, log):
    ver = cms_versions(cfg, log)
    annual, quarterly = [], []
    for key, ids in ver.items():
        part = "D" if "partd" in key else "B"
        if not ids:
            log.append({"step": f"Medicare {key}", "ok": True, "note": "skipped: no dataset found"})
            continue
        # annual: newest version only (it already holds 5 years). quarterly: up to 3 versions,
        # because each release only has last full year + this year so far.
        for ds in ids[: (1 if "annual" in key else 3)]:
            try:
                raw = cms_table(ds, log, f"Medicare {key}")
            except Exception as e:
                log.append({"step": f"Medicare {key}", "ok": False, "note": str(e)[:200]})
                continue
            print(f"{key} {ds}: {len(raw)} rows, columns {list(raw.columns)[:14]}")
            try:
                if "annual" in key:
                    annual.append(tidy_annual(raw, part))
                else:
                    q = tidy_quarterly(raw, part)
                    q["release"] = ds
                    quarterly.append(q)
            except Exception as e:
                log.append({"step": f"Medicare {key}", "ok": False,
                            "note": f"unexpected columns ({e!r}); got {list(raw.columns)[:8]}"})
            time.sleep(1)
    A = pd.concat(annual, ignore_index=True) if annual else pd.DataFrame()
    Q = pd.concat(quarterly, ignore_index=True) if quarterly else pd.DataFrame()
    # Each quarterly release only holds last full year + this year so far. Keep every period we
    # have ever seen (drugs over $1m), so next year "2027 Q1-Q2" can be compared with "2026 Q1-Q2".
    hist = f"{OUT}/medicare_quarterly_history.csv"
    if len(Q):
        keep = Q[Q.spend >= 1e6].drop(columns="release")
        old = pd.read_csv(hist) if os.path.exists(hist) else pd.DataFrame()
        both = pd.concat([keep, old], ignore_index=True).drop_duplicates(
            ["part", "brand", "generic", "mftr", "period"], keep="first")
        both.sort_values(["period", "spend"], ascending=[False, False]).to_csv(hist, index=False)
        Q = pd.concat([Q, old.assign(release="history")], ignore_index=True) if len(old) else Q
    if len(Q):   # the same period can appear in two releases: keep the newest release's number
        order = {ds: i for i, ds in enumerate(dict.fromkeys(Q["release"]))}
        Q["rank"] = Q["release"].map(order)
        Q = Q.sort_values("rank").drop_duplicates(["part", "brand", "generic", "mftr", "period"]).drop(columns="rank")
    return A, Q


# ============================================================== 2. Medicaid (data.medicaid.gov)

def medicaid_ids(cfg, log):
    want = {}
    years = int(cfg.get("medicaid_years", 3))
    try:
        items = http("GET", f"{MCD}/metastore/schemas/dataset/items", timeout=180)
        for d in items:
            m = re.fullmatch(r"State Drug Utilization Data (\d{4})", (d.get("title") or "").strip())
            if m:
                want[int(m.group(1))] = d["identifier"]
    except Exception as e:
        log.append({"step": "Medicaid catalog", "ok": False, "note": f"{e}; using fallback ids"})
    for y, i in (cfg.get("medicaid_fallback") or {}).items():
        want.setdefault(int(y), i)
    return dict(sorted(want.items(), reverse=True)[:years])


def mcd_query(ds, conds, log, groupings=None, props=None):
    rows, off = [], 0
    while True:
        body = {"conditions": [{"property": p, "value": v, "operator": "="} for p, v in conds],
                "limit": 500, "offset": off, "count": False, "results": True, "keys": True}
        if groupings:
            body["groupings"] = groupings
            body["properties"] = props
        got = http("POST", f"{MCD}/datastore/query/{ds}/0", json=body)
        res = got.get("results") or []
        rows += res
        if len(res) < 500 or off > 20000:
            break
        off += 500
    return rows


def pull_medicaid(cfg, log):
    ids = medicaid_ids(cfg, log)
    frames = []
    for year, ds in ids.items():
        for t, c in cfg["companies"].items():
            for lab in c.get("labelers") or []:
                step = f"Medicaid {year} {t} {lab}"
                try:
                    # state "XX" = CMS's national total row; quick and small
                    rows = mcd_query(ds, [("labeler_code", lab), ("state", "XX")], log)
                    how = "national rows"
                    if not rows:   # no national rows: let the server add up the states for us
                        sums = [{"expression": {"operator": "sum", "operands": [f]}, "alias": f}
                                for f in ("units_reimbursed", "number_of_prescriptions", "total_amount_reimbursed")]
                        rows = mcd_query(ds, [("labeler_code", lab)], log,
                                         groupings=["year", "quarter", "product_name", "utilization_type"],
                                         props=["year", "quarter", "product_name", "utilization_type"] + sums)
                        how = "state sums"
                except Exception as e:
                    log.append({"step": step, "ok": False, "note": str(e)[:160]})
                    continue
                df = pd.DataFrame(rows)
                if df.empty:
                    log.append({"step": step, "ok": True, "note": "no rows"})
                    continue
                df["ticker"], df["labeler"] = t, lab
                frames.append(df)
                log.append({"step": step, "ok": True, "note": f"{len(df)} rows ({how})"})
                time.sleep(0.3)
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)
    for col in ("units_reimbursed", "number_of_prescriptions", "total_amount_reimbursed", "year", "quarter"):
        df[col] = fnum(df.get(col))
    # Medicaid cuts names to 10 letters ("Dupixent S", "Ozempic 2M"): group by the first word
    df["drug"] = df["product_name"].astype(str).str.strip().str.split().str[0].str.strip("(,").str.title()
    df = df[df["drug"].str.len() > 1]
    g = df.groupby(["ticker", "labeler", "drug", "year", "quarter"], as_index=False)[
        ["units_reimbursed", "number_of_prescriptions", "total_amount_reimbursed"]].sum(min_count=1)
    g["q"] = pd.PeriodIndex.from_fields(year=g["year"].astype(int), quarter=g["quarter"].astype(int), freq="Q")
    return g


# ============================================================== 3. Open Payments

def op_ids(cfg, log):
    want = {int(y): i for y, i in (cfg.get("open_payments_fallback") or {}).items()}
    try:
        items = http("GET", f"{OP}/metastore/schemas/dataset/items", timeout=180)
        for d in items:
            t = (d.get("title") or "").lower()
            m = re.search(r"(20\d\d)", t)
            if m and "reporting entity" in t and "nature of payment" in t and "recipient" not in t:
                want[int(m.group(1))] = d["identifier"]
    except Exception as e:
        log.append({"step": "Open Payments catalog", "ok": False, "note": f"{e}; using fallback ids"})
    return dict(sorted(want.items(), reverse=True)[:4])


def pull_payments(cfg, log):
    frames = []
    for year, ds in op_ids(cfg, log).items():
        rows, off = [], 0
        try:
            while True:
                got = http("GET", f"{OP}/datastore/query/{ds}/0", params={"limit": 500, "offset": off})
                res = got.get("results") or []
                rows += res
                if len(res) < 500 or off > 40000:
                    break
                off += 500
        except Exception as e:
            log.append({"step": f"Open Payments {year}", "ok": False, "note": str(e)[:160]})
            continue
        df = pd.DataFrame(rows)
        if df.empty:
            continue
        df["year"] = year
        frames.append(df)
        log.append({"step": f"Open Payments {year}", "ok": True, "note": f"{len(df)} rows"})
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)
    df["total_amount"] = fnum(df["total_amount"])
    df["number_of_transaction"] = fnum(df["number_of_transaction"])
    tick = {}
    for t, c in cfg["companies"].items():
        for w in c.get("payments") or []:
            tick[w.upper()] = t
    df["ticker"] = df["amgpo_name"].astype(str).str.upper().map(
        lambda n: next((t for w, t in tick.items() if w in n), None))
    return df


# ============================================================== report

def quarterly_moves(cfg, Q, who):
    """Latest year-to-date period vs the same period a year earlier, per drug."""
    if Q.empty:
        return pd.DataFrame(), ""
    Q = Q.copy()
    Q["ticker"] = [who(m, b) for m, b in zip(Q["mftr"], Q["brand"])]
    newest = Q.sort_values(["year", "q_to"]).iloc[-1]
    y, qt = int(newest.year), int(newest.q_to)
    now = Q[(Q.year == y) & (Q.q_to == qt)]
    ago = Q[(Q.year == y - 1) & (Q.q_to == qt)]
    label = f"{y} Q1" if qt == 1 else f"{y} Q1-Q{qt}"
    if ago.empty and qt < 4:   # no matching period from last year yet: compare run-rates
        ago = Q[(Q.year == y - 1) & (Q.q_to == 4)].copy()
        for c in ("spend", "claims", "benes"):
            ago[c] = ago[c] * qt / 4
        label += " (vs last year's full-year run-rate, so seasonality is NOT removed)"
    # Add up a company's versions of one molecule (pens, vials, new pack sizes, its own unbranded
    # copy), so a switch from "Stelara" to "Ustekinumab" isn't read as a launch.
    def mol(d):
        d = d[d.ticker.notna()].copy()
        d["molecule"] = d.generic.str.lower().str.split(r"[-\s(]").str[0]
        top = d.sort_values("spend").groupby(["ticker", "part", "molecule"]).brand.last()
        g = d.groupby(["ticker", "part", "molecule"])[["spend", "claims", "benes"]].sum(min_count=1)
        g["brand"] = top.str.replace(r"\s*\(.*$", "", regex=True)
        return g.reset_index()
    now, ago = mol(now), mol(ago)
    key = ["ticker", "part", "molecule"]
    m = now.merge(ago[key + ["spend", "claims", "benes"]], on=key, how="left", suffixes=("", "_ago"))
    m["chg"] = [pct(a, b) for a, b in zip(m.spend, m.spend_ago)]
    m["clm_chg"] = [pct(a, b) for a, b in zip(m.claims, m.claims_ago)]
    m["per_clm_chg"] = [pct(a / c if c else float("nan"), b / d if d else float("nan"))
                        for a, b, c, d in zip(m.spend, m.spend_ago, m.claims, m.claims_ago)]
    m.attrs["runrate"] = "run-rate" in label
    return m, label


def report(cfg, A, Q, M, P, log):
    th = cfg.get("thresholds") or {}
    who, neg = company_of(cfg), negotiated(cfg)
    names = {t: c.get("name", t) for t, c in cfg["companies"].items()}
    L = [f"# Government healthcare spending: {common.today()}\n",
         "What Medicare and Medicaid paid for each company's drugs and devices, and what each company paid "
         "doctors (Open Payments). Official, free, and months ahead of the detail in a 10-K. All $ are gross "
         "(before rebates), so read them as volume x list price, not revenue."]
    heads = []

    # ---------------- Medicare quarterly (freshest)
    mv, label = quarterly_moves(cfg, Q, who)
    tab = []
    if len(mv):
        mine = mv[mv.ticker.notna()]
        co = mine.groupby(["ticker", "part"])[["spend", "spend_ago"]].sum().reset_index()
        for _, r in co.sort_values("spend", ascending=False).iterrows():
            top = mine[(mine.ticker == r.ticker) & (mine.part == r.part)].sort_values("spend", ascending=False)
            tab.append(f"| {r.ticker} | Part {r.part} | {musd(r.spend)} | {musd(r.spend_ago)} | {fp(pct(r.spend, r.spend_ago))} | "
                       f"{top.iloc[0].brand} |")
        big = mine[mine.spend >= th.get("min_spend_usd", 2e7)]
        # Comparing part of a year with last year's average quarter is rough (Part D spend is
        # seasonal), so only flag big moves then. Spend PER CLAIM is not affected by that.
        rr = 2 if mv.attrs.get("runrate") else 1
        for _, r in big.sort_values("chg", ascending=False).iterrows():
            if r.chg == r.chg and r.chg >= rr * th.get("ramp_pct", 50) and r.spend_ago >= 0.02 * r.spend:
                heads.append(f"- Launch ramp: {r.brand} ({r.ticker}) Medicare Part {r.part} spend {r.chg:+.0f}% vs a year ago "
                             f"({musd(r.spend)}, claims {fp(r.clm_chg)}), {label.split(' (')[0]}")
        for _, r in big.sort_values("chg").iterrows():
            if r.chg == r.chg and r.chg <= rr * th.get("fall_pct", -25):
                heads.append(f"- Falling off: {r.brand} ({r.ticker}) Medicare Part {r.part} spend {r.chg:+.0f}% vs a year ago "
                             f"({musd(r.spend)}, claims {fp(r.clm_chg)})")
        for _, r in big.sort_values("per_clm_chg", ascending=False).iterrows():   # worst ends up first
            if r.per_clm_chg == r.per_clm_chg and r.per_clm_chg <= th.get("per_claim_pct", -15) and r.clm_chg == r.clm_chg:
                y_neg = neg(r.brand)
                tag = f" (Medicare negotiated price started {y_neg})" if y_neg and y_neg <= int(label[:4]) else ""
                heads.insert(0, f"- Price squeeze: {r.brand} ({r.ticker}) Medicare spend per claim {r.per_clm_chg:+.0f}% "
                             f"while claims moved {fp(r.clm_chg)}{tag}")
        # every drug over $1m (not only your companies), so you can screen other names too
        mv.sort_values("spend", ascending=False).to_csv(f"{OUT}/medicare_quarterly_moves.csv", index=False)

    # ---------------- Negotiation (IRA) exposure, using the last full year we have
    ira = []
    base = pd.DataFrame()
    if len(Q):
        fy = Q[Q.q_to == 4]
        if len(fy):
            base = fy[fy.year == fy.year.max()].assign(ticker=lambda d: [who(m, b) for m, b in zip(d.mftr, d.brand)])
    if base.empty and len(A):
        base = A[A.year == A.year.max()].assign(ticker=lambda d: [who(m, b) for m, b in zip(d.mftr, d.brand)])
    if len(base):
        base = base[base.ticker.notna()].copy()
        base["neg"] = base["brand"].map(neg)
        yr = int(base.year.max())
        for t, g in base.groupby("ticker"):
            tot = g.spend.sum()
            hit = g[g.neg.notna()]
            if tot <= 0 or hit.empty:
                continue
            share = 100 * hit.spend.sum() / tot
            hit = hit.assign(drug=hit.brand.map(lambda b: neg(b, name=True)))
            drugs = ", ".join(f"{b} ({int(n)})" for b, n in hit.groupby("drug").neg.first().sort_values().items())
            ira.append((share, f"| {t} | {share:.0f}% | {musd(hit.spend.sum())} of {musd(tot)} | {drugs} |"))
            if share >= 20:
                heads.append(f"- IRA exposure: {t} has {share:.0f}% of its {yr} Medicare drug spend in drugs picked "
                             f"for price negotiation ({drugs})")

    # ---------------- Medicaid
    mcd_tab = []
    if len(M):
        last = M.q.max()
        MM = M.groupby(["ticker", "drug", "q"], as_index=False)[
            ["units_reimbursed", "number_of_prescriptions", "total_amount_reimbursed"]].sum()
        cur = MM[MM.q == last].set_index(["ticker", "drug"])
        prev = MM[MM.q == last - 4].set_index(["ticker", "drug"])
        for (t, d), r in cur.sort_values("total_amount_reimbursed", ascending=False).iterrows():
            p = prev.loc[(t, d)] if (t, d) in prev.index else None
            u = pct(r.units_reimbursed, p.units_reimbursed) if p is not None else float("nan")
            ppu_now = r.total_amount_reimbursed / r.units_reimbursed if r.units_reimbursed else float("nan")
            ppu_then = (p.total_amount_reimbursed / p.units_reimbursed) if p is not None and p.units_reimbursed else float("nan")
            if r.total_amount_reimbursed >= th.get("min_medicaid_usd", 5e6) or t in ("PODD", "DXCM", "ABT", "TNDM"):
                mcd_tab.append(f"| {t} | {d} | {musd(r.total_amount_reimbursed)} | {r.number_of_prescriptions:,.0f} | {fp(u)} | "
                               f"{fp(pct(ppu_now, ppu_then))} |")
                if u == u and r.total_amount_reimbursed >= th.get("min_medicaid_usd", 5e6):
                    if u >= th.get("ramp_pct", 50):
                        heads.append(f"- Medicaid volume: {d} ({t}) units {u:+.0f}% vs a year ago in {last}")
                    elif u <= th.get("fall_pct", -25):
                        heads.append(f"- Medicaid volume: {d} ({t}) units {u:+.0f}% vs a year ago in {last}")
        M.assign(q=M.q.astype(str)).to_csv(f"{OUT}/medicaid_quarterly.csv", index=False)

    # ---------------- Open Payments
    op_tab = []
    if len(P):
        keep = P.groupby("amgpo_name").total_amount.sum().nlargest(300).index
        P[P.ticker.notna() | P.amgpo_name.isin(keep)].sort_values(["year", "total_amount"], ascending=False) \
            .to_csv(f"{OUT}/open_payments_by_company.csv", index=False)
        tot = P[P.ticker.notna()].groupby(["ticker", "year"])[["total_amount", "number_of_transaction"]].sum().reset_index()
        yrs = sorted(P.year.unique())
        full = [y for y in yrs if y < max(yrs)] or yrs   # newest year can be partial on first publication
        for t, g in tot.groupby("ticker"):
            g = g.set_index("year")
            y1 = max(yrs)
            y0 = y1 - 1
            if y1 not in g.index:
                continue
            ch = pct(g.loc[y1, "total_amount"], g.loc[y0, "total_amount"]) if y0 in g.index else float("nan")
            op_tab.append((g.loc[y1, "total_amount"],
                           f"| {t} | {musd(g.loc[y1, 'total_amount'])} | "
                           f"{musd(g.loc[y0, 'total_amount']) if y0 in g.index else 'n/a'} | {fp(ch)} | "
                           f"{g.loc[y1, 'number_of_transaction']:,.0f} |"))
            if ch == ch and abs(ch) >= th.get("payments_pct", 30) and g.loc[y1, "total_amount"] >= 1e6:
                heads.append(f"- Doctor payments: {t} paid doctors {ch:+.0f}% vs the year before ({y1}: "
                             f"{musd(g.loc[y1, 'total_amount'])})")
        op_year = max(yrs)

    # ---------------- Biosimilar share (brands you follow inside a molecule)
    bios = []
    src = A if len(A) else pd.DataFrame()
    if len(src):
        for t, c in cfg["companies"].items():
            if not c.get("molecule_share"):
                continue
            for b in c.get("brands") or []:
                rows = src[src.brand.str.lower().str.startswith(b.lower())]
                if rows.empty:
                    continue
                gen = re.split(r"[-\s]", rows.generic.iloc[0].lower())[0]   # adalimumab-bwwd -> adalimumab
                mol = src[src.generic.str.lower().str.startswith(gen)].groupby("year").spend.sum()
                mine = rows.groupby("year").spend.sum()
                y = int(mine.index.max())
                s_now = 100 * mine.get(y, 0) / mol.get(y, float("nan"))
                s_then = 100 * mine.get(y - 1, 0) / mol.get(y - 1, float("nan")) if (y - 1) in mol.index else float("nan")
                bios.append(f"| {t} | {rows.brand.iloc[0]} | {gen} | {musd(mine.get(y, 0))} | {s_now:.1f}% | "
                            f"{'n/a' if s_then != s_then else f'{s_then:.1f}%'} | {y} |")
                if s_now == s_now and s_then == s_then and s_now - s_then >= 3:
                    heads.append(f"- Biosimilar share: {rows.brand.iloc[0]} ({t}) is {s_now:.0f}% of Medicare {gen} spend "
                                 f"in {y}, up from {s_then:.0f}%")

    # ---------------- write
    L.append("\n## Headlines\n")
    if Q is not None and len(Q):
        L.append(f"- Freshest Medicare data: {label}")
    if len(M):
        L.append(f"- Freshest Medicaid data: {M.q.max()}")
    L += heads[:25] or ["- Nothing crossed the alert thresholds this week."]

    L.append(f"\n## Medicare, by company ({label or 'no quarterly data'})\n")
    if tab:
        L.append("Total Medicare spend on each company's products, this year so far vs the same stretch last year.\n")
        L.append("| Ticker | Part | Spend now | Year ago | Change | Biggest product |\n|---|---|---:|---:|---:|---|")
        L += tab
    else:
        L.append("No quarterly data this run (see Run status).")

    if len(mv):
        mine = mv[mv.ticker.notna() & (mv.spend >= th.get("min_spend_usd", 2e7) / 4)]
        L.append("\n## Biggest Medicare movers (your companies)\n")
        L.append("Sorted by $ change. Claims = prescriptions (Part D) or doctor claims (Part B). Spend per claim "
                 "falling while claims rise usually means a cheaper competitor, a price cut or a negotiated price.\n")
        L.append("| Ticker | Drug | Part | Spend now | Change | Claims change | Spend per claim change |\n|---|---|---|---:|---:|---:|---:|")
        mine = mine.assign(d=mine.spend - mine.spend_ago.fillna(0))
        for _, r in pd.concat([mine.nlargest(10, "d"), mine.nsmallest(6, "d")]).drop_duplicates().iterrows():
            L.append(f"| {r.ticker} | {r.brand} | {r.part} | {musd(r.spend)} | {fp(r.chg)} | {fp(r.clm_chg)} | {fp(r.per_clm_chg)} |")

    L.append("\n## Price negotiation (IRA) exposure\n")
    if ira:
        L.append("Share of each company's Medicare drug spend in drugs CMS picked for negotiation (year the lower "
                 "price starts in brackets). Negotiated prices cut Medicare net prices by roughly 20-60%.\n")
        L.append("| Ticker | Share of Medicare spend | Negotiated drugs | Drugs (price starts) |\n|---|---:|---:|---|")
        L += [x for _, x in sorted(ira, reverse=True)]
    else:
        L.append("No data yet.")

    L.append("\n## Medicaid (State Drug Utilization Data)\n")
    if mcd_tab:
        L.append(f"Latest quarter {M.q.max()} vs the same quarter a year earlier. $ per unit change is a rough "
                 "list-price read (before Medicaid's big rebates).\n")
        L.append("| Ticker | Drug | Medicaid $ | Prescriptions | Units change | $ per unit change |\n|---|---|---:|---:|---:|---:|")
        L += mcd_tab[:40]
        big = M[M.q == last].groupby(["ticker", "labeler", "drug"]).total_amount_reimbursed.sum().reset_index()
        labs = big.sort_values("total_amount_reimbursed", ascending=False).groupby(["ticker", "labeler"]) \
            .drug.apply(lambda s: ", ".join(s.head(4))).reset_index()
        L.append("\nLabeler check (biggest drugs found under each code; a wrong code shows up here): "
                 + "; ".join(f"{r.ticker} {r.labeler}: {r.drug}" for _, r in labs.iterrows()))
    else:
        L.append("No data this run (see Run status).")

    L.append("\n## Payments to doctors (Open Payments)\n")
    if op_tab:
        L.append(f"Program year {op_year} vs the year before. General payments only (speaker fees, consulting, meals, "
                 "travel), not research. CMS publishes each year at the end of the next June.\n")
        L.append("| Ticker | Paid doctors | Year before | Change | Payments (count) |\n|---|---:|---:|---:|---:|")
        L += [x for _, x in sorted(op_tab, reverse=True)]
    else:
        L.append("No data this run (see Run status).")

    if bios:
        L.append("\n## Biosimilars you follow: share of their molecule (Medicare, annual)\n")
        L.append("| Ticker | Brand | Molecule | Medicare spend | Share | Share year before | Year |\n|---|---|---|---:|---:|---:|---|")
        L += bios

    if len(A):
        mine = A.assign(ticker=[who(m, b) for m, b in zip(A.mftr, A.brand)])
        mine = mine[mine.ticker.notna()]
        mine.to_csv(f"{OUT}/medicare_annual.csv", index=False)
        L.append("\n## Watchlist detail (annual Medicare, full history)\n")
        for t in [x for x in ("PODD", "207940.KS") if x in set(mine.ticker)]:
            g = mine[mine.ticker == t].groupby(["year"])[["spend", "claims", "benes"]].sum()
            L.append(f"**{t} {names.get(t, '')}**: " + "; ".join(
                f"{y}: {musd(r.spend)}, {r.claims:,.0f} claims, {r.benes:,.0f} patients" for y, r in g.tail(5).iterrows()))
            L.append("")

    bad = [l for l in log if not l["ok"]]
    L.append("\n## Run status\n")
    L.append(f"{len(log) - len(bad)} steps worked, {len(bad)} failed." + "".join(f"\n- {b['step']}: {b['note']}" for b in bad))
    L.append("\nSources: CMS Medicare Part B/D Spending by Drug (annual + quarterly, data.cms.gov); Medicaid State Drug "
             "Utilization Data (data.medicaid.gov); CMS Open Payments (openpaymentsdata.cms.gov); CMS negotiation lists.")
    return "\n".join(L) + "\n"


def main():
    cfg = load()
    os.makedirs(OUT, exist_ok=True)
    log = []
    A, Q = pull_medicare(cfg, log)
    M = pull_medicaid(cfg, log)
    P = pull_payments(cfg, log)
    md = report(cfg, A, Q, M, P, log)
    with open(f"{OUT}/LATEST.md", "w") as f:
        f.write(md)
    with open(f"{OUT}/run_log.json", "w") as f:
        json.dump(log, f, indent=1)
    print(md)
    if A.empty and Q.empty and M.empty and P.empty:
        sys.exit(1)


if __name__ == "__main__":
    main()
