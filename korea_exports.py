"""
korea_exports.py: monthly Korean biologic-drug exports, as a read on Samsung Biologics.

WHAT IT DOES, in plain words
    Every shipment leaving Korea is declared to customs with a product code (an "HS code").
    The totals by code, by month and by destination country are public. Samsung Biologics
    makes antibody drugs for clients (it's a CDMO: contract manufacturer) and ships most of
    it abroad, so Korea's biologic exports are a near-real-time read on its shipments, weeks
    before the company reports a quarter.

    Each week it:
      1. Pulls monthly Korean exports for the HS codes in korea_exports.yaml (3 years), from the
         UN Comtrade database (free, no key; Korea reports there 1-3 months after month-end).
      2. Splits BULK drug substance (not in doses, the CDMO-type product) from FINISHED doses
         (mostly biosimilars from Celltrion / Samsung Bioepis). Both companies are in
         Incheon, so this split is how we separate them. A proxy, not a perfect match.
      3. Shows where it went (US, Switzerland, Germany ...). A shift toward one country often
         means one big client's product ramped (or stopped).
      4. Lines up the quarterly export totals with Samsung Biologics' reported revenue
         (from Yahoo Finance) so you can see whether the proxy tracks the company.
      5. If you ever add the optional KOREA_CUSTOMS_API_KEY secret (free from data.go.kr),
         it also pulls Korea Customs' own monthly numbers, which come out ~2 weeks after
         month-end, i.e. sooner than Comtrade. Without the key that step is skipped.

OUTPUT (data/korea_exports/)
    LATEST.md      weekly summary (goes in the Monday digest email)
    monthly.csv    exports in US$ by month, HS code and destination
    quarterly.csv  quarterly bulk / finished exports next to the company's revenue

Free: runs on GitHub Actions every Monday (.github/workflows/korea_exports.yml), no Claude credits.
On your own computer:  python korea_exports.py
"""
import datetime as dt
import os
import sys
import time
import traceback

import pandas as pd
import requests
import yaml

from altdata import common

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "korea_exports")
TODAY = dt.date.today()
COMTRADE = "https://comtradeapi.un.org/public/v1/preview/C/M/HS"


def load():
    with open(os.path.join(ROOT, "korea_exports.yaml")) as f:
        return yaml.safe_load(f) or {}


# ---------------------------------------------------------------------------
# Source 1: UN Comtrade (no key)
# ---------------------------------------------------------------------------
def comtrade(reporter, periods, codes, partners):
    """One request: monthly exports for some periods (YYYYMM), codes and partner countries."""
    params = {"reporterCode": reporter, "period": ",".join(periods), "cmdCode": ",".join(codes),
              "flowCode": "X", "partnerCode": ",".join(str(p) for p in partners),
              "partner2Code": 0, "customsCode": "C00", "motCode": 0, "includeDesc": "true"}
    for attempt in range(4):
        r = requests.get(COMTRADE, params=params, headers={"User-Agent": common.user_agent()}, timeout=60)
        if r.status_code == 429:          # the free preview is rate-limited: wait and retry
            time.sleep(15 * (attempt + 1))
            continue
        if r.status_code != 200:
            raise RuntimeError(f"Comtrade answered {r.status_code}: {r.text[:300]}")
        data = r.json().get("data") or []
        time.sleep(3)
        return pd.DataFrame(data)
    r.raise_for_status()


def pull_comtrade(cfg, log):
    reporter = cfg.get("reporter", 410)
    codes = [str(c) for c in cfg["codes"]]
    bulk = [str(c) for c in cfg.get("bulk_codes", [])]
    named = [int(k) for k in (cfg.get("partners") or {})]
    end = pd.Period(TODAY, "M") - 1
    months = pd.period_range(end - 12 * int(cfg.get("years", 3)) + 1, end, freq="M")
    # The free preview answers one month per question, so we ask month by month. Months we
    # already saved are skipped, except the latest 4 (countries revise recent months).
    path = os.path.join(OUT, "monthly.csv")
    have = set()
    if os.path.exists(path):
        old = pd.read_csv(path, dtype={"month": str})
        have = set(old.loc[old["source"] == "UN Comtrade", "month"].astype(str))
    frames = []
    for p in months:
        m = p.strftime("%Y%m")
        if m in have and p < end - 3:
            continue
        try:
            frames.append(comtrade(reporter, [m], codes, [0] + named))
            log.append({"step": f"Comtrade {m}", "ok": True, "note": ""})
        except Exception as e:
            log.append({"step": f"Comtrade {m}", "ok": False, "note": str(e)[:200]})
    frames = [f for f in frames if f is not None and len(f)]
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)
    df = df.rename(columns={"period": "month", "cmdCode": "hs", "partnerCode": "partner_code",
                            "partnerDesc": "partner", "primaryValue": "usd", "netWgt": "kg"})
    df["month"] = df["month"].astype(str)
    df["hs"] = df["hs"].astype(str)
    df["partner_code"] = df["partner_code"].astype(int)
    names = {int(k): v for k, v in (cfg.get("partners") or {}).items()}
    names[0] = "World"
    df["partner"] = df["partner_code"].map(names).fillna(df.get("partner"))
    df["source"] = "UN Comtrade"
    keep = ["month", "hs", "partner_code", "partner", "usd", "kg", "source"]
    df = df[[c for c in keep if c in df.columns]]
    return df.drop_duplicates(["month", "hs", "partner_code"], keep="last")


# ---------------------------------------------------------------------------
# Source 2 (optional): Korea Customs Service via data.go.kr, faster than Comtrade
# ---------------------------------------------------------------------------
def pull_kcs(cfg, log):
    key = os.environ.get("KOREA_CUSTOMS_API_KEY", "").strip()
    if not key:
        log.append({"step": "Korea Customs (optional)", "ok": True,
                    "note": "skipped: add the free KOREA_CUSTOMS_API_KEY secret for numbers ~6 weeks sooner"})
        return pd.DataFrame()
    rows = []
    end = pd.Period(TODAY, "M") - 1
    start = end - 11                      # the API allows at most 12 months per question
    for hs in [str(c) for c in cfg["codes"]]:
        for cc, name in (("US", "United States"),):
            try:
                r = requests.get("https://apis.data.go.kr/1220000/nitemtrade/getNitemtradeList",
                                 params={"serviceKey": key, "strtYymm": start.strftime("%Y%m"),
                                         "endYymm": end.strftime("%Y%m"), "hsSgn": hs, "cntyCd": cc},
                                 timeout=60)
                r.raise_for_status()
                x = pd.read_xml(r.content, xpath=".//item")
                if os.environ.get("KCS_DEBUG"):
                    print(r.text[:1500])
                for _, it in x.iterrows():
                    m = str(it.get("year", "")).replace(".", "")
                    if len(m) == 6:
                        rows.append({"month": m, "hs": hs, "partner_code": 842, "partner": name,
                                     "usd": it.get("expDlr"), "kg": it.get("expWgt"), "source": "Korea Customs"})
                time.sleep(1)
            except Exception as e:
                log.append({"step": f"Korea Customs {hs}", "ok": False, "note": str(e)[:200]})
    if rows:
        log.append({"step": "Korea Customs (optional)", "ok": True, "note": f"{len(rows)} rows"})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Source 3: US Census, US imports FROM Korea (no key, ~5 weeks after month-end)
# ---------------------------------------------------------------------------
def pull_census(cfg, log):
    """The US records what it buys from Korea much sooner than Comtrade publishes Korea's own
    numbers, so this is the freshest free read (for the US-bound share of shipments)."""
    start = (pd.Period(TODAY, "M") - 12 * int(cfg.get("years", 3))).strftime("%Y-%m")
    rows = []
    for hs in [str(c) for c in cfg["codes"]]:
        lvl = f"HS{len(hs)}"
        try:
            r = requests.get("https://api.census.gov/data/timeseries/intltrade/imports/hs",
                             params={"get": "GEN_VAL_MO,I_COMMODITY,CTY_CODE", "CTY_CODE": "5800",
                                     "COMM_LVL": lvl, "I_COMMODITY": hs, "time": f"from {start}",
                                     **({"key": os.environ["CENSUS_API_KEY"].strip()} if os.environ.get("CENSUS_API_KEY") else {})},
                             headers={"User-Agent": common.user_agent()}, timeout=60)
            if r.status_code == 204 or not r.text.strip():
                continue
            if r.status_code != 200:
                raise RuntimeError(f"Census answered {r.status_code}: {r.text[:200]}")
            if "Missing Key" in r.text[:400]:
                log.append({"step": "US Census (optional)", "ok": True,
                            "note": "skipped: the US Census now needs a free key; add the CENSUS_API_KEY secret to turn on the fresher US-import read"})
                return pd.DataFrame()
            try:
                data = r.json()
            except ValueError:
                raise RuntimeError(f"Census sent a non-table reply ({r.status_code}): {r.text[:160]!r} url={r.url[:160]}")
            head = data[0]
            for row in data[1:]:
                d = dict(zip(head, row))
                rows.append({"month": d["time"].replace("-", ""), "hs": hs, "usd": float(d["GEN_VAL_MO"])})
            time.sleep(1)
        except Exception as e:
            log.append({"step": f"US Census {hs}", "ok": False, "note": str(e)[:200]})
    if rows:
        log.append({"step": "US Census imports from Korea", "ok": True, "note": f"{len(rows)} rows"})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Company revenue (Yahoo Finance; KRW)
# ---------------------------------------------------------------------------
def company_revenue(ticker, log):
    try:
        import yfinance as yf
        inc = yf.Ticker(ticker).quarterly_income_stmt
        row = next((r for r in ("Total Revenue", "Operating Revenue") if r in inc.index), None)
        s = inc.loc[row].dropna()
        s.index = pd.to_datetime(s.index).to_period("Q")
        med = s.median()
        bad = s[s < 0.5 * med]
        if len(bad):   # Yahoo sometimes stores a partial number for a quarter; drop those
            s = s.drop(bad.index)
            log.append({"step": f"{ticker} revenue (Yahoo)", "ok": True,
                        "note": f"skipped: dropped {len(bad)} quarter(s) where Yahoo's figure looks wrong ({', '.join(map(str, bad.index))})"})
        log.append({"step": f"{ticker} revenue (Yahoo)", "ok": True, "note": f"{len(s)} quarters"})
        return s.sort_index()
    except Exception as e:
        log.append({"step": f"{ticker} revenue (Yahoo)", "ok": False, "note": str(e)[:200]})
        return None


# ---------------------------------------------------------------------------
# Analysis + report
# ---------------------------------------------------------------------------
def pct(a, b):
    try:
        return None if not b else (a / b - 1) * 100
    except TypeError:
        return None


def fpct(x):
    return "n/a" if x is None or pd.isna(x) else f"{x:+.0f}%"


def musd(x):
    return "n/a" if x is None or pd.isna(x) else f"${x / 1e6:,.0f}M"


def series(df, codes, partner=0):
    d = df[(df["hs"].isin(codes)) & (df["partner_code"] == partner)]
    if d.empty:
        return pd.Series(dtype=float)
    s = d.groupby("month")["usd"].sum()
    s.index = pd.PeriodIndex(s.index, freq="M")
    return s.sort_index()


def us_section(us, bulk):
    """Fresher read: what the US says it imported from Korea (lands ~5 weeks after month-end)."""
    def ser(codes):
        d = us[us["hs"].isin(codes)]
        x = d.groupby("month")["usd"].sum()
        x.index = pd.PeriodIndex(x.index, freq="M")
        return x.sort_index()
    tot, bk, fin = ser(["3002"]), ser(bulk), ser(["300215"])
    if tot.empty:
        return []
    last = tot.index.max()
    L = [f"\n**Fresher read: US imports from Korea** (US Census, through **{last.strftime('%b %Y')}**). "
         "Covers only US-bound shipments, but arrives about 5 weeks after month-end instead of ~a year:\n",
         "| Month | All biologics | YoY | Bulk / CDMO proxy | YoY | Finished doses | YoY |\n|---|---|---|---|---|---|---|"]
    for m in sorted(tot.index)[-6:][::-1]:
        L.append(f"| {m.strftime('%b %Y')} | {musd(tot.get(m))} | {fpct(pct(tot.get(m), tot.get(m - 12)))} | "
                 f"{musd(bk.get(m))} | {fpct(pct(bk.get(m), bk.get(m - 12)))} | "
                 f"{musd(fin.get(m))} | {fpct(pct(fin.get(m), fin.get(m - 12)))} |")
    def t3(x):
        return x[(x.index > last - 3) & (x.index <= last)].sum(), x[(x.index > last - 15) & (x.index <= last - 12)].sum()
    (a, b), (c, d) = t3(bk), t3(fin)
    L.append(f"\nLast 3 months vs a year ago (US-bound): bulk {fpct(pct(a, b))} ({musd(a)}), finished doses "
             f"{fpct(pct(c, d))} ({musd(c)}). Lumpy: one client's batch can swing a month, so read the 3-month line.")
    return L


def report(cfg, df, rev, log, us=None):
    bulk = [str(c) for c in cfg.get("bulk_codes", [])]
    L = [f"# Korea biologic exports (Samsung Biologics read): {TODAY.isoformat()}\n",
         "Monthly Korean exports of biologic drugs from customs data. Bulk (not-in-doses) shipments are "
         "the CDMO proxy for Samsung Biologics; finished doses are mostly biosimilars (Celltrion, Samsung Bioepis).\n"]
    if df.empty:
        L.append("No data this week (see run status).\n")
    else:
        tot = series(df, ["3002"])
        bk = series(df[df["partner_code"] == 0], bulk)
        fin = series(df, ["300215"])
        last = tot.index.max()
        L.append(f"Latest month with data: **{last.strftime('%b %Y')}** (customs data arrives with a lag).\n")
        L.append("| Month | All biologics (3002) | YoY | Bulk / CDMO proxy | YoY | Finished doses | YoY |\n|---|---|---|---|---|---|---|")
        for m in sorted(tot.index)[-6:][::-1]:
            L.append(f"| {m.strftime('%b %Y')} | {musd(tot.get(m))} | {fpct(pct(tot.get(m), tot.get(m - 12)))} | "
                     f"{musd(bk.get(m))} | {fpct(pct(bk.get(m), bk.get(m - 12)))} | "
                     f"{musd(fin.get(m))} | {fpct(pct(fin.get(m), fin.get(m - 12)))} |")
        # trailing 3 months vs a year ago
        def t3(s, end):
            return s[(s.index > end - 3) & (s.index <= end)].sum(), s[(s.index > end - 15) & (s.index <= end - 12)].sum()
        a, b = t3(bk, last)
        c, d = t3(fin, last)
        L.append(f"\nLast 3 months vs a year ago: bulk/CDMO proxy **{fpct(pct(a, b))}** ({musd(a)}), "
                 f"finished doses {fpct(pct(c, d))} ({musd(c)}).")
        if a and b and c and d:
            gap = pct(a, b) - pct(c, d)
            if abs(gap) > 20:
                lead = "bulk (CDMO) is outgrowing finished doses: points at Samsung Biologics' plants" if gap > 0 else \
                       "finished doses are outgrowing bulk: growth is coming from biosimilars, not CDMO"
                L.append(f"Gap: {gap:+.0f} points, {lead}.")
        # destinations
        if (df["partner_code"] != 0).any():
            dd = df[(df["partner_code"] != 0) & (df["hs"].isin(bulk))].copy()
            dd["m"] = pd.PeriodIndex(dd["month"], freq="M")
            now = dd[(dd["m"] > last - 3) & (dd["m"] <= last)].groupby("partner")["usd"].sum()
            ago = dd[(dd["m"] > last - 15) & (dd["m"] <= last - 12)].groupby("partner")["usd"].sum()
            tab = pd.DataFrame({"now": now, "ago": ago}).fillna(0).sort_values("now", ascending=False)
            tn, ta = (a or tab["now"].sum() or 1), (b or tab["ago"].sum() or 1)
            if len(tab):
                L.append("\n**Where the bulk shipments went** (last 3 months vs a year ago; a big share shift usually "
                         "means one client's product ramped or stopped):\n")
                L.append("| Destination | Last 3 months | Share | Year ago | Share then |\n|---|---|---|---|---|")
                for p, v in tab.head(8).iterrows():
                    L.append(f"| {p} | {musd(v.now)} | {v.now / tn * 100:.0f}% | {musd(v.ago)} | {v.ago / ta * 100:.0f}% |")
        # quarterly vs revenue
        q = pd.DataFrame({"bulk_usd": bk.groupby(bk.index.asfreq("Q")).sum(),
                          "finished_usd": fin.groupby(fin.index.asfreq("Q")).sum(),
                          "months": bk.groupby(bk.index.asfreq("Q")).size()})
        q = q[q["months"] == 3].drop(columns="months")
        if rev is not None:
            q["revenue_krw"] = rev
        q.to_csv(os.path.join(OUT, "quarterly.csv"))
        if rev is not None and q["revenue_krw"].notna().sum() >= 2:
            qq = q.dropna().tail(6)
            L.append(f"\n**Does the proxy track the company?** Quarterly bulk exports vs {cfg.get('ticker')} revenue:\n")
            L.append("| Quarter | Bulk exports | YoY | Revenue (KRW bn) | YoY |\n|---|---|---|---|---|")
            for p, v in qq.iterrows():
                L.append(f"| {p} | {musd(v.bulk_usd)} | {fpct(pct(v.bulk_usd, q['bulk_usd'].get(p - 4)))} | "
                         f"{v.revenue_krw / 1e9:,.0f} | {fpct(pct(v.revenue_krw, q['revenue_krw'].get(p - 4)))} |")
            if len(qq) >= 4:
                corr = qq["bulk_usd"].pct_change().corr(qq["revenue_krw"].pct_change())
                L.append(f"\nQuarter-on-quarter correlation of the two over these quarters: {corr:+.2f} "
                         "(few points, so treat as a rough check). Exports are in US$ and revenue in won.")
            nxt = bk.index.max().asfreq("Q")
            have = bk[bk.index.asfreq("Q") == nxt]
            if 0 < len(have) < 3 and nxt not in q.index:
                a2, b2 = have.sum(), bk[[m for m in bk.index if m.asfreq("Q") == nxt - 4 and
                                         (m.month - 1) % 3 < len(have)]].sum()
                L.append(f"\n**Early read on {nxt}** ({len(have)} of 3 months in): bulk exports {musd(a2)}, "
                         f"{fpct(pct(a2, b2))} vs the same months last year.")
    if us is not None and len(us):
        L += us_section(us, bulk)
    ok = sum(1 for l in log if l["ok"])
    bad = [l for l in log if not l["ok"]]
    L.append("\n## Run status\n")
    L.append(f"{ok} steps worked, {len(bad)} failed." + "".join(f"\n- {b['step']}: {b['note']}" for b in bad)
             + "".join(f"\n- {l['step']}: {l['note']}" for l in log if l["ok"] and l["note"].startswith("skipped")))
    L.append("\nSources: UN Comtrade (free preview API), Korea Customs Service (optional key), Yahoo Finance revenue.")
    return "\n".join(L) + "\n"


def main():
    cfg = load()
    os.makedirs(OUT, exist_ok=True)
    log = []
    df = pull_comtrade(cfg, log)
    kcs = pull_kcs(cfg, log)
    if len(kcs):   # Korea Customs is newer: use it for months Comtrade doesn't have yet
        kcs = kcs[~kcs.set_index(["month", "hs", "partner_code"]).index.isin(
            df.set_index(["month", "hs", "partner_code"]).index)] if len(df) else kcs
        df = pd.concat([df, kcs], ignore_index=True)
    path = os.path.join(OUT, "monthly.csv")
    old = pd.read_csv(path, dtype={"month": str, "hs": str}) if os.path.exists(path) else pd.DataFrame()
    df = pd.concat([old, df], ignore_index=True)   # history saved on earlier runs + anything new
    if len(df):
        df["usd"] = pd.to_numeric(df["usd"], errors="coerce")
        df = df.drop_duplicates(["month", "hs", "partner_code"], keep="last") \
            .sort_values(["month", "hs", "partner_code"])
        df.to_csv(path, index=False)
    rev = company_revenue(cfg.get("ticker", "207940.KS"), log)
    us = pull_census(cfg, log)
    if len(us):
        us.to_csv(os.path.join(OUT, "us_imports_from_korea.csv"), index=False)
    md = report(cfg, df, rev, log, us)
    with open(os.path.join(OUT, "LATEST.md"), "w") as f:
        f.write(md)
    print(md)
    if df.empty:
        sys.exit(1)


if __name__ == "__main__":
    main()
