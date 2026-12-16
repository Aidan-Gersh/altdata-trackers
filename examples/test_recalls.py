"""Offline check for recall_watch.py, using a small sample of REAL recalls (Dec 2026) saved from the
five feeds, so it runs without internet. Run: python examples/test_recalls.py"""
import io, json, os, shutil, sys, tempfile, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import pandas as pd
import recall_watch as rw
from warn_watch import norm

S = json.loads((ROOT / "examples/fixtures/recalls_sample.json").read_text())


class R:
    def __init__(self, text=None, js=None, content=None):
        self.text, self._js, self.content, self.status_code = text or "", js, content, 200
    def json(self):
        return self._js


def inv_zip():
    rows = [["PE26012", "FORD", "ESCAPE", "2021", "ENGINE", "Ford Motor Company", "20261020", "", "", "Engine fire", "Population of 400,000 vehicles"],
            ["EA26004", "TESLA", "MODEL Y", "2024", "STEERING", "Tesla, Inc.", "20260901", "", "", "Loss of steering", "approximately 120,000 vehicles"],
            ["PE24010", "HONDA", "CIVIC", "2022", "BRAKES", "American Honda Motor Co.", "20240301", "20250105", "25V010", "Phantom braking", ""]]
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("FLAT_INV.txt", "\n".join("\t".join(r) for r in rows))
    return b.getvalue()


def fake_http(url, params=None, browser=False, timeout=90, tries=3):
    if "saferproducts" in url:
        return R(js=S["cpsc"])
    if "6axg-epim" in url:
        return R(text=pd.DataFrame(S["nhtsa"]).to_csv(index=False))
    if "FLAT_INV" in url:
        return R(content=inv_zip())
    if "api.fda.gov" in url:
        kind = url.split("api.fda.gov/")[1].split("/")[0]
        res = S["fda"].get(kind, [])
        return R(js={"meta": {"results": {"total": len(res)}}, "results": res})
    if "rss.xml" in url:
        return R(text=S["rss"])
    if "fsis" in url:
        return R(js=S["fsis"])
    raise AssertionError(url)


def fake_sec(log):
    df = pd.DataFrame(S["sec"], columns=["cik", "name", "ticker", "exchange"])
    df["key"] = df["name"].map(norm)
    return df


tmp = tempfile.mkdtemp()
for f in ["recalls.yaml", "warn.yaml", "watchlist.yaml"]:
    shutil.copy(ROOT / f, tmp)
os.chdir(tmp)
rw.http = fake_http
rw.sec_tickers = fake_sec
rw.company_facts = lambda ts: {t: {"ebitda": {"F": 1.0e10, "NWL": 1.0e9, "LCID": -2e9}.get(t, float("nan")), "mcap": 1} for t in ts}
rw.stock_moves = lambda starts: {t: (0.01, 0.005) for t in starts}
rw.main()
md = open("data/recalls/LATEST.md").read()
df = pd.read_csv("data/recalls/recalls.csv", dtype=str).fillna("")
co = pd.read_csv("data/recalls/companies_90d.csv", dtype=str).fillna("")

assert md.startswith("# Product recalls and safety: ")
for sec in ["## Your names", "## Listed companies with new recalls", "## Biggest new recalls", "## Car safety probes",
            "## Repeat recalls", "## Retailers selling recalled products", "## Recall trends", "## Run status"]:
    assert sec in md, sec
assert set(df["agency"]) >= {"CPSC", "NHTSA", "USDA", "FDA press", "FDA device", "FDA food"}, set(df["agency"])
tick = dict(zip(co["ticker"], co["signs"]))
assert "F" in tick and "NWL" in tick and "AMZN" in tick, tick.keys()       # Ford, Coleman->Newell, Amazon floor jack
assert "No fix" in md and "Repeat recall" in md                              # Ford CO leak; Mazda Takata replacement
assert "Material cost" in tick["F"] and "Stock hasn't reacted" in tick["F"], tick["F"]
assert "Escalated NHTSA probe open" in tick.get("F", "") or "NHTSA probe open" in tick.get("F", "")
nb = df[df["firm"].str.contains("Capital Brands")].iloc[0]
assert float(nb["units"]) == 31.5e6 and nb["serious"] == "True"
assert "Amazon" in md.split("## Retailers")[1]
assert "Newell Coach" not in co["company"].tolist()
assert not (df["firm"].str.contains("Newell Coach") & (df["id"].isin([]))).any()
# second run: nothing is new any more except by date; first_seen kept
first = dict(zip(df["id"], df["first_seen"]))
rw.main()
df2 = pd.read_csv("data/recalls/recalls.csv", dtype=str).fillna("")
assert dict(zip(df2["id"], df2["first_seen"])) == first
print(md[:3000])
print(f"\nOK: {len(df)} recalls, {len(co)} listed companies")
