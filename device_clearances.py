"""
device_clearances.py: who just got FDA permission to sell a new device (510(k) clearances).

WHAT IT DOES, in plain words
    Before most medical devices can be sold in the US, the FDA has to "clear" them (a 510(k)).
    The FDA posts every clearance in a free database, with the day the maker applied and the
    day the FDA said yes. For each group in device_clearances.yaml this script:
      1. pulls every clearance for the listed makers, plus every clearance in the category's
         FDA product codes (so an unknown new rival shows up too);
      2. lists what is new since the last run;
      3. keeps a "waiting for" list that flips to CLEARED when the FDA posts a match;
      4. compares how long the FDA took with each maker (days from application to clearance).

    CAVEATS: a clearance is permission, not a launch. The database runs days to weeks behind, so
    a company's press release can come first. Pending applications are secret: "not posted yet"
    never means "rejected".

OUTPUT (data/device_clearances/): LATEST.md, clearances.csv (with the day we first saw each one)
Free: GitHub Actions, Mondays and Thursdays. Uses the OPENFDA_API_KEY secret.
On your own computer:  python device_clearances.py
"""
import os
import sys
import time

import pandas as pd
import requests
import yaml

from altdata import common

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "device_clearances")
API = "https://api.fda.gov/device/510k.json"
COLS = ["group", "k_number", "decision_date", "date_received", "days", "applicant", "maker", "ticker",
        "device_name", "product_code", "decision", "first_seen"]


def fetch(search):
    """Every 510(k) that matches, newest first. [] when nothing matches."""
    rows, skip = [], 0
    while True:
        p = {"search": search, "sort": "decision_date:desc", "limit": 100, "skip": skip}
        if os.environ.get("OPENFDA_API_KEY"):
            p["api_key"] = os.environ["OPENFDA_API_KEY"].strip()
        for attempt in range(4):
            r = requests.get(API, params=p, headers={"User-Agent": common.user_agent()}, timeout=60)
            if r.status_code in (429, 500, 502, 503) and attempt < 3:
                time.sleep(5 * (attempt + 1))
                continue
            break
        if r.status_code == 404:
            return rows
        if r.status_code != 200:
            # never print the request address: it contains the key
            raise RuntimeError(f"openFDA answered {r.status_code}")
        got = r.json().get("results", [])
        rows += got
        skip += 100
        if len(got) < 100 or skip >= 1000:
            return rows
        time.sleep(0.4)


def tidy(raw, group, makers):
    """One raw FDA record -> one row of our table."""
    who = str(raw.get("applicant") or "")
    m = next((x for x in makers if x["applicant"].lower() in who.lower()), {})
    dec, rec = pd.to_datetime(raw.get("decision_date"), errors="coerce"), pd.to_datetime(raw.get("date_received"), errors="coerce")
    ok = pd.notna(dec) and pd.notna(rec)
    return {"group": group, "k_number": raw.get("k_number", ""),
            "decision_date": f"{dec:%Y-%m-%d}" if pd.notna(dec) else "",
            "date_received": f"{rec:%Y-%m-%d}" if pd.notna(rec) else "",
            "days": str((dec - rec).days) if ok else "", "applicant": who, "maker": m.get("name", ""),
            "ticker": m.get("ticker", ""), "device_name": str(raw.get("device_name") or ""),
            "product_code": raw.get("product_code", ""), "decision": raw.get("decision_description", "")}


def collect(group, g, start, log):
    makers, found = g.get("makers") or [], {}
    asks = [(m["name"], f'applicant:"{m["applicant"]}"') for m in makers]
    asks += [(f"code {c}", f"product_code:{c}") for c in (g.get("product_codes") or {})]
    for label, q in asks:
        try:
            raws = fetch(f"{q} AND decision_date:[{start:%Y-%m-%d} TO {common.today():%Y-%m-%d}]")
            for raw in raws:
                row = tidy(raw, group, makers)
                found[row["k_number"]] = row
            log.append((label, True, f"{len(raws)} clearances"))
        except Exception as e:  # noqa: BLE001 - one failed search must not stop the rest
            log.append((label, False, f"{type(e).__name__}: {e}"[:160] if isinstance(e, RuntimeError) else type(e).__name__))
    return list(found.values())


def merge(old, rows, today, first=False):
    """Add this run's rows to the saved table, keeping the day each was first seen. Rows from the
    very first run, or cleared 90+ days ago (a maker we just added), are "history", not news."""
    cutoff = f"{pd.Timestamp(today) - pd.Timedelta(days=90):%Y-%m-%d}"
    seen = {} if old.empty else {(r.group, r.k_number): r.first_seen for r in old.itertuples()}
    new = pd.DataFrame([{**r, "first_seen": seen.get((r["group"], r["k_number"]), "history" if first or r["decision_date"] < cutoff else today)} for r in rows], columns=COLS)
    df = pd.concat([new, old], ignore_index=True).drop_duplicates(["group", "k_number"], keep="first")
    return df.sort_values(["decision_date", "k_number"], ascending=False)


def match(df, w):
    """Clearances that satisfy one 'waiting_for' line."""
    name = df["device_name"].str.lower()
    ok = df["applicant"].str.lower().str.contains(w["applicant"].lower(), regex=False)
    for x in w["words"]:
        ok &= name.str.contains(rf"\b{x.lower()}\b", regex=True)
    for x in w.get("not_words") or []:
        ok &= ~name.str.contains(x.lower(), regex=False)
    return df[ok]


def cell(x):
    return str(x).replace("|", "/").strip()


def link(k):
    return f"[{k}](https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpmn/pmn.cfm?ID={k})"


def table(df):
    out = ["| Cleared | Ticker | Maker | Device | Days in review | FDA file |", "|---|---|---|---|---|---|"]
    for r in df.itertuples():
        out.append(f"| {r.decision_date} | {r.ticker} | {cell(r.maker or r.applicant)} | {cell(r.device_name)} | {r.days} | {link(r.k_number)} |")
    return out


def report(cfg, df, log, today, first_run):
    md = [f"# FDA device clearances: {today}", "",
          "Which makers just got FDA permission (a 510(k) clearance) to sell a device in the US. "
          "A clearance starts the launch clock; it is not the launch itself.", ""]
    for key, g in cfg["groups"].items():
        d = df[df["group"] == key]
        md += [f"## {g['name']} ({key} and rivals)", ""]
        new = d[d["first_seen"] == today]
        if first_run:
            md += ["First run: everything below is history. New clearances get flagged from the next run on.", ""]
        elif len(new):
            for r in new.itertuples():
                md.append(f"- **NEW clearance:** {cell(r.maker or r.applicant)}{f' ({r.ticker})' if r.ticker else ''}: "
                          f"{cell(r.device_name)}, cleared {r.decision_date} {link(r.k_number)}")
            md.append("")
        else:
            md += ["No new clearances since the last run.", ""]
        if g.get("waiting_for"):
            md += ["### Waiting for", "", "| Product | Status | First cleared | Latest filing cleared | Latest FDA file |", "|---|---|---|---|---|"]
            for w in g["waiting_for"]:
                hit = match(d, w)
                if len(hit):
                    r = hit.iloc[0]
                    md.append(f"| {w['label']} | **CLEARED** | {hit.iloc[-1].decision_date} | {r.decision_date} | {link(r.k_number)}: {cell(r.device_name)} |")
                else:
                    md.append(f"| {w['label']} | not posted under this name | | | |")
            md += ["", "\"Not posted\" can mean pending, not filed, posted late, or filed under another name. The FDA keeps pending filings secret.", ""]
        t = d.assign(days=pd.to_numeric(d["days"], errors="coerce"))
        speed = t[t["maker"] != ""].groupby("maker")["days"].agg(["count", "median"])
        if len(speed):
            md += ["### How long the FDA took, by maker", "", "| Maker | Clearances | Median days |", "|---|---|---|"]
            md += [f"| {m} | {int(r['count'])} | {r['median']:.0f} |" for m, r in speed.iterrows()] + [""]
        md += ["### Latest clearances", ""] + table(d.head(20)) + [""]
    bad = [x for x in log if not x[1]]
    md += ["## Run status", "", f"{len(log) - len(bad)} searches worked, {len(bad)} failed.", ""]
    md += [f"- FAILED {a}: {n}" for a, _, n in bad]
    md += ["", "Source: openFDA 510(k) database (api.fda.gov), public domain. Full list: clearances.csv.", ""]
    return "\n".join(md)


def main():
    with open(os.path.join(ROOT, "device_clearances.yaml")) as f:
        cfg = yaml.safe_load(f)
    os.makedirs(OUT, exist_ok=True)
    path, today = os.path.join(OUT, "clearances.csv"), common.today().isoformat()
    first = not os.path.exists(path)
    old = pd.DataFrame(columns=COLS) if first else pd.read_csv(path, dtype=str, keep_default_na=False)
    start = pd.Timestamp(today) - pd.DateOffset(years=int(cfg.get("years", 3)))
    log, rows = [], []
    for key, g in cfg["groups"].items():
        rows += collect(key, g, start, log)
    df = merge(old, rows, today, first)
    if len(df):
        df.to_csv(path, index=False)
    text = report(cfg, df, log, today, first)
    with open(os.path.join(OUT, "LATEST.md"), "w") as f:
        f.write(text)
    print(text)
    if log and all(not x[1] for x in log):
        sys.exit(1)


if __name__ == "__main__":
    main()
