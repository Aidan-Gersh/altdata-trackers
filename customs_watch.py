"""
customs_watch.py: monthly US import data for a product (first: coconut water, for Vita Coco).

What it does, in plain English:
  1. Asks the US Census trade API for every 10-digit product code under a heading (2009.89 =
     "other juices") and keeps the ones whose official description says COCONUT.
  2. For each month and country it saves: liters imported, the value paid to the foreign
     seller, the freight + insurance paid to get it here ("import charges"), and the duty
     (tariff) paid. Dividing each by liters gives the cost per liter of the product, of the
     ocean freight, and of tariffs: the three things fighting over Vita Coco's gross margin.
  3. Counts shipments in any ImportYeti export you dropped by hand into data/customs/manual/.
  4. Writes data/customs/LATEST.md (with a "why it matters" box from why.yaml) + CSV history.

Needs the free CENSUS_API_KEY secret; without it the report says so and nothing breaks.
Census publishes about 5-6 weeks after a month ends, so "latest month" lags.
"""
import glob
import os
import sys
import time

import pandas as pd
import requests
import yaml

from altdata import common

OUT = "data/customs"
API = "https://api.census.gov/data/timeseries/intltrade/imports/hs"
FIELDS = ["CTY_CODE", "CTY_NAME", "I_COMMODITY", "I_COMMODITY_SDESC",
          "GEN_VAL_MO", "GEN_CHA_MO", "GEN_QY1_MO", "UNIT_QY1", "CAL_DUT_MO"]


def load():
    with open("customs.yaml") as f:
        return yaml.safe_load(f)


def census(params, log, step):
    key = os.environ.get("CENSUS_API_KEY", "").strip()
    if key:
        params = {**params, "key": key}
    r = requests.get(API, params=params, headers={"User-Agent": common.user_agent()}, timeout=90)
    if r.status_code == 204 or not r.text.strip():
        return []
    if key and "Invalid Key" in r.text[:400]:
        raise RuntimeError("the Census turned down the saved CENSUS_API_KEY as invalid. Click the activation "
                           "link in the Census email, then paste the key again if it still fails")
    if "Missing Key" in r.text[:400] or "Invalid Key" in r.text[:400]:
        raise PermissionError("the US Census needs a free key: add the CENSUS_API_KEY secret "
                              "(signup: https://api.census.gov/data/key_signup.html)")
    if r.status_code != 200:
        raise RuntimeError(f"Census answered {r.status_code}: {r.text[:200]}")
    data = r.json()
    return [dict(zip(data[0], row)) for row in data[1:]]


def pull(name, p, log):
    start = (pd.Period(common.today(), "M") - 12 * int(p.get("years", 4))).strftime("%Y-%m")
    want = [str(c) for c in p.get("extra_codes", []) + p.get("legacy_codes", []) + p.get("legacy_successors", [])]
    rows = []
    try:
        # One call with a wildcard: every 10-digit code under the heading, all countries.
        got = census({"get": ",".join(FIELDS), "COMM_LVL": "HS10",
                      "I_COMMODITY": f"{p['hts_prefix']}*", "time": f"from {start}"}, log, name)
    except PermissionError as e:
        log.append({"step": f"US Census ({name})", "ok": True, "note": f"skipped: {e}"})
        return pd.DataFrame()
    except Exception as e:
        log.append({"step": f"US Census ({name})", "ok": False, "note": str(e)[:200]})
        return pd.DataFrame()
    for d in got:
        desc = (d.get("I_COMMODITY_SDESC") or "").upper()
        if p["hts_search"].upper() in desc or d["I_COMMODITY"] in want:
            rows.append(d)
    df = pd.DataFrame(rows)
    if df.empty:
        log.append({"step": f"US Census ({name})", "ok": False,
                    "note": f"no codes under {p['hts_prefix']} mention {p['hts_search']}; set extra_codes"})
        return df
    df = df.rename(columns={"time": "month", "I_COMMODITY": "hts", "I_COMMODITY_SDESC": "desc",
                            "CTY_CODE": "cty_code", "CTY_NAME": "country", "GEN_VAL_MO": "value_usd",
                            "GEN_CHA_MO": "freight_ins_usd", "GEN_QY1_MO": "qty",
                            "UNIT_QY1": "unit", "CAL_DUT_MO": "duty_usd"})
    for c in ["value_usd", "freight_ins_usd", "qty", "duty_usd"]:
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0)
    # Keep single countries only (Census also sends totals and groups like "EUROPEAN UNION")
    df = df[df["cty_code"].str.fullmatch(r"\d{4}") & (df["cty_code"].astype(str) >= "1000")]
    df["product"] = name
    log.append({"step": f"US Census ({name})", "ok": True,
                "note": f"{len(df)} rows, codes {', '.join(sorted(df['hts'].unique()))}"})
    return df[["product", "month", "hts", "desc", "cty_code", "country", "qty", "unit",
               "value_usd", "freight_ins_usd", "duty_usd"]]


def per_l(a, b):
    return a / b if b else float("nan")


def pct(a, b):
    return (a / b - 1) * 100 if b and b == b and a == a else float("nan")


def fp(x):
    return "n/a" if x != x else f"{x:+.0f}%"


def like_for_like(p, df):
    """Old catch-all code (to legacy_until) + its successor codes (after), coconut countries only."""
    if not p.get("legacy_codes"):
        return pd.DataFrame()
    cut = pd.Period(p["legacy_until"], freq="M")
    cty = set(c.upper() for c in p.get("legacy_countries", []))
    d = df[df["country"].str.upper().isin(cty)].copy()
    mon = pd.PeriodIndex(d["month"], freq="M")
    keep = (d["hts"].isin([str(c) for c in p["legacy_codes"]]) & (mon <= cut)) | \
           (d["hts"].isin([str(c) for c in p.get("legacy_successors", [])]) & (mon > cut))
    return d[keep]


def section(name, p, df):
    L = [f"\n## {p.get('label', name)} ({p.get('ticker', '')})\n"]
    if df.empty:
        L.append("No data yet (see Run status).")
        return L
    lfl = like_for_like(p, df)
    df = df[df["desc"].str.upper().str.contains(p["hts_search"].upper(), na=False)
            | df["hts"].isin([str(c) for c in p.get("extra_codes", [])])]
    m = df.groupby("month")[["qty", "value_usd", "freight_ins_usd", "duty_usd"]].sum().sort_index()
    m.index = pd.PeriodIndex(m.index, freq="M")
    last = m.index.max()
    unit = df["unit"].mode().iat[0] if df["unit"].notna().any() else "units"
    L.append(f"Latest month with data: {last.strftime('%b %Y')} (Census lags ~5-6 weeks). "
             f"Codes: {', '.join(sorted(df['hts'].unique()))}. Quantity unit: {unit}.\n")
    r3 = m.loc[last - 2:last].sum()
    p3 = m.loc[last - 14:last - 12].sum()
    basis = "coconut-water codes"
    if not p3.qty and len(lfl):
        # No year-ago data on the new codes: compare on the like-for-like series instead
        f = lfl.groupby("month")[["qty", "value_usd", "freight_ins_usd", "duty_usd"]].sum().sort_index()
        f.index = pd.PeriodIndex(f.index, freq="M")
        r3, p3 = f.loc[last - 2:last].sum(), f.loc[last - 14:last - 12].sum()
        basis = (f"like-for-like series ({', '.join(p.get('legacy_countries', []))}): old code "
                 f"{', '.join(p['legacy_codes'])} until {p['legacy_until']}, its successor codes after")
    L.append(f"Year-on-year lines below use the {basis}.\n")
    vol = pct(r3.qty, p3.qty)
    cost = pct(per_l(r3.value_usd, r3.qty), per_l(p3.value_usd, p3.qty))
    frt = pct(per_l(r3.freight_ins_usd, r3.qty), per_l(p3.freight_ins_usd, p3.qty))
    L.append(f"- Volume, last 3 months vs same 3 a year ago: {fp(vol)}")
    L.append(f"- Product cost per {unit} (value paid to sellers): {fp(cost)} "
             f"(${per_l(r3.value_usd, r3.qty):.3f} vs ${per_l(p3.value_usd, p3.qty):.3f})")
    L.append(f"- Freight + insurance per {unit}: {fp(frt)} "
             f"(${per_l(r3.freight_ins_usd, r3.qty):.3f} vs ${per_l(p3.freight_ins_usd, p3.qty):.3f})")
    L.append(f"- Duty (tariff) per {unit}: ${per_l(r3.duty_usd, r3.qty):.3f} vs ${per_l(p3.duty_usd, p3.qty):.3f}")
    L.append(f"- Freight as % of product value: {100 * per_l(r3.freight_ins_usd, r3.value_usd):.0f}% "
             f"vs {100 * per_l(p3.freight_ins_usd, p3.value_usd):.0f}% a year ago")
    L.append(f"\n| Month | {unit} (m) | YoY | $ per {unit} | Freight per {unit} | Duty per {unit} |\n|---|---:|---:|---:|---:|---:|")
    for mon in m.index[-12:][::-1]:
        v, ly = m.loc[mon], m.loc[mon - 12] if (mon - 12) in m.index else None
        L.append(f"| {mon.strftime('%b %Y')} | {v.qty / 1e6:,.1f} | {fp(pct(v.qty, ly.qty)) if ly is not None else 'n/a'} | "
                 f"{per_l(v.value_usd, v.qty):.3f} | {per_l(v.freight_ins_usd, v.qty):.3f} | {per_l(v.duty_usd, v.qty):.3f} |")
    if len(lfl):
        f = lfl.groupby("month")[["qty", "value_usd", "freight_ins_usd"]].sum().sort_index()
        f.index = pd.PeriodIndex(f.index, freq="M")
        L.append(f"\n**Like-for-like series, coconut countries** (old catch-all code through "
                 f"{p['legacy_until']}, its successors after; mostly coconut water)\n")
        L.append(f"| Month | {unit} (m) | YoY | $ per {unit} | YoY | Freight per {unit} | YoY |\n|---|---:|---:|---:|---:|---:|---:|")
        for mon in f.index[-12:][::-1]:
            v = f.loc[mon]
            ly = f.loc[mon - 12] if (mon - 12) in f.index else None
            c, fr = per_l(v.value_usd, v.qty), per_l(v.freight_ins_usd, v.qty)
            if ly is not None:
                yq, yc, yf = fp(pct(v.qty, ly.qty)), fp(pct(c, per_l(ly.value_usd, ly.qty))), fp(pct(fr, per_l(ly.freight_ins_usd, ly.qty)))
            else:
                yq = yc = yf = "n/a"
            L.append(f"| {mon.strftime('%b %Y')} | {v.qty / 1e6:,.1f} | {yq} | {c:.3f} | {yc} | {fr:.3f} | {yf} |")
        new = df[pd.PeriodIndex(df["month"], freq="M") == last]
        fam = lfl[pd.PeriodIndex(lfl["month"], freq="M") == last]
        cc = new[new["country"].str.upper().isin(set(x.upper() for x in p.get("legacy_countries", [])))]["qty"].sum()
        if fam["qty"].sum():
            L.append(f"\nCheck on the stand-in: in {last.strftime('%b %Y')}, coconut-water codes were "
                     f"{100 * cc / fam['qty'].sum():.0f}% of the like-for-like series from these countries.")
    # Countries over the last 3 months
    d = df.copy()
    d["mon"] = pd.PeriodIndex(d["month"], freq="M")
    focus = set(c.upper() for c in p.get("focus_countries", []))
    d["c"] = d["country"].str.upper().where(d["country"].str.upper().isin(focus), "OTHER")
    a = d[d.mon.between(last - 2, last)].groupby("c")[["qty", "value_usd", "freight_ins_usd"]].sum()
    b = d[d.mon.between(last - 14, last - 12)].groupby("c")[["qty", "value_usd"]].sum()
    if b.empty and len(lfl):   # no year-ago rows on the new codes: use the like-for-like series
        e = lfl.copy()
        e["mon"] = pd.PeriodIndex(e["month"], freq="M")
        e["c"] = e["country"].str.upper().where(e["country"].str.upper().isin(focus), "OTHER")
        b = e[e.mon.between(last - 14, last - 12)].groupby("c")[["qty", "value_usd"]].sum()
        L.append("_Year-ago columns use the like-for-like series (coconut countries only)._\n")
    a["share"] = 100 * a.qty / a.qty.sum()
    b["share"] = 100 * b.qty / b.qty.sum() if b.qty.sum() else 0
    L.append(f"\n**By country, last 3 months** (share of liters; a supplier country losing share often means a crop or capacity problem there)\n")
    L.append(f"| Country | share | share then | volume YoY | $ per {unit} | freight per {unit} |\n|---|---:|---:|---:|---:|---:|")
    for c, v in a.sort_values("qty", ascending=False).iterrows():
        if c in b.index:
            then, yoy = f"{b.loc[c, 'share']:.0f}%", fp(pct(v.qty, b.loc[c, "qty"]))
        else:
            then, yoy = "0%", "new"
        L.append(f"| {c.title()} | {v.share:.0f}% | {then} | {yoy} | "
                 f"{per_l(v.value_usd, v.qty):.3f} | {per_l(v.freight_ins_usd, v.qty):.3f} |")
    return L


def manual(cfg, log):
    folder = cfg.get("manual_folder", f"{OUT}/manual")
    files = sorted(glob.glob(f"{folder}/*.csv") + glob.glob(f"{folder}/*.xlsx"))
    L = ["\n## Your hand-downloaded ImportYeti files\n"]
    if not files:
        L.append(f"None yet. Download exports by hand (bots are against ImportYeti's rules) and "
                 f"upload them to `{folder}/` (steps in its README).")
        return L
    for fn in files:
        try:
            x = pd.read_csv(fn) if fn.endswith(".csv") else pd.read_excel(fn)
            date = next((c for c in x.columns if "date" in c.lower()), None)
            who = next((c for c in x.columns if any(k in c.lower() for k in ("consignee", "customer", "buyer"))), None)
            L.append(f"**{os.path.basename(fn)}**: {len(x)} shipment rows.")
            if date:
                mm = pd.to_datetime(x[date], errors="coerce").dt.to_period("M").value_counts().sort_index()
                L.append("Shipments per month (last 12): " + ", ".join(f"{k.strftime('%b %y')} {v}" for k, v in mm.tail(12).items()))
            if who:
                top = x[who].value_counts().head(8)
                L.append("Top buyers: " + "; ".join(f"{k} ({v})" for k, v in top.items()))
            L.append("")
        except Exception as e:
            log.append({"step": f"manual file {os.path.basename(fn)}", "ok": False, "note": str(e)[:150]})
    return L


def main():
    cfg = load()
    os.makedirs(OUT, exist_ok=True)
    log, frames = [], []
    for name, p in cfg["products"].items():
        frames.append(pull(name, p, log))
        time.sleep(1)
    new = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    path = f"{OUT}/monthly.csv"
    old = pd.read_csv(path, dtype=str) if os.path.exists(path) else pd.DataFrame()
    df = pd.concat([old, new.astype(str)], ignore_index=True) if len(new) or len(old) else pd.DataFrame()
    if len(df):
        df = df.drop_duplicates(["product", "month", "hts", "cty_code"], keep="last").sort_values(["product", "month", "hts", "cty_code"])
        df.to_csv(path, index=False)
        for c in ["qty", "value_usd", "freight_ins_usd", "duty_usd"]:
            df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0)
    L = [f"# US customs imports: {common.today()}\n",
         "Official monthly US import data (US Census): liters, price paid, freight + insurance, and duty. "
         "Per-liter cost of product, freight and tariff is the category's gross-margin weather report."]
    for name, p in cfg["products"].items():
        L += section(name, p, df[df["product"] == name] if len(df) else pd.DataFrame())
    L += manual(cfg, log)
    bad = [l for l in log if not l["ok"]]
    L.append("\n## Run status\n")
    L.append(f"{len(log) - len(bad)} steps worked, {len(bad)} failed." + "".join(f"\n- {b['step']}: {b['note']}" for b in bad)
             + "".join(f"\n- {l['step']}: {l['note']}" for l in log if l["ok"]))
    L.append("\nSources: US Census international trade API (imports/hs); your own ImportYeti downloads.")
    md = "\n".join(L) + "\n"
    with open(f"{OUT}/LATEST.md", "w") as f:
        f.write(md)
    print(md)
    if bad and not len(df):
        sys.exit(1)


if __name__ == "__main__":
    main()
