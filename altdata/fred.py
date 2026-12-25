"""
fred.py: one economic number's history from FRED (the St. Louis Fed's free data site), with a backup plan.

WHY THIS EXISTS
    On Dec 21 2026 FRED refused every request from GitHub's computers for the morning ("403
    Forbidden"), then worked again days later with the exact same request. So the macro and freight
    trackers can't assume FRED always answers. This file:
      1. asks FRED politely (a short gap between requests);
      2. if FRED refuses, waits and tries again a couple of times, then stops asking for this run;
      3. gets the number from the agency that actually publishes it, when that agency has a free,
         no-key file: the Treasury (yields), New York Fed (fed funds), Cboe (VIX), Freddie Mac
         (mortgages), BLS (jobs, inflation, producer prices).
    A few numbers (ICE credit spreads, retail sales, bank surveys...) have no free backup. For those
    get() raises an error, and the tracker says so and tries again later the same day.

HOW TO USE
    from altdata import fred
    s, where = fred.get("DGS10", dt.date(2020, 1, 1))    # s: date -> number; where: "FRED" or the backup's name
"""
import datetime as dt
import io
import time

import pandas as pd
import requests

from . import common

URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"
GAP = 0.5                  # seconds between requests
WAITS = (20, 60)           # seconds to wait before each retry when FRED refuses
_blocked = False           # True once FRED has refused every retry in this run
_cache = {}                # backup files already downloaded in this run


def _clean(dates, values):
    s = pd.Series(pd.to_numeric(pd.Series(list(values)), errors="coerce").values,
                  index=pd.to_datetime(list(dates))).dropna().sort_index()
    return s[~s.index.duplicated(keep="last")]


def _from_fred(code, start):
    r = common.get(URL, params={"id": code, "cosd": start.isoformat()}, timeout=60)
    df = pd.read_csv(io.StringIO(r.text))
    if df.shape[1] < 2:
        raise ValueError("FRED sent something that isn't a data table")
    return _clean(df[df.columns[0]], df[df.columns[1]])


def _refused(e):
    """Was this FRED turning us away (or being down), rather than a wrong series code?"""
    if isinstance(e, requests.HTTPError):
        return e.response is not None and e.response.status_code in (403, 429, 500, 502, 503, 504)
    return isinstance(e, (requests.ConnectionError, requests.Timeout))


# ---------------------------------------------------------------------------
# Backups: the agencies FRED copies these numbers from
# ---------------------------------------------------------------------------
def _once(key, fn):
    """Download each backup file only once per run (one Treasury file holds many series)."""
    if key not in _cache:
        _cache[key] = fn()
    return _cache[key]


def _treasury(kind, column, start):
    def load():
        frames = []
        for year in range(start.year, common.today().year + 1):
            r = common.get("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
                           f"daily-treasury-rates.csv/{year}/all",
                           params={"type": kind, "field_tdr_date_value": year, "_format": "csv"}, timeout=60)
            if r.text.strip().startswith("Date"):       # early January: the new year's file is still empty
                frames.append(pd.read_csv(io.StringIO(r.text)))
            time.sleep(GAP)
        df = pd.concat(frames, ignore_index=True)
        df.columns = [c.strip().upper() for c in df.columns]
        return df
    df = _once((kind, start.year), load)
    return _clean(pd.to_datetime(df["DATE"], format="%m/%d/%Y"), df[column])


def _nominal(col):
    return lambda start: _treasury("daily_treasury_yield_curve", col, start)


def _real10(start):
    return _treasury("daily_treasury_real_yield_curve", "10 YR", start)


def _minus(a, b):
    return lambda start: (a(start) - b(start)).dropna()


def _effr(start):
    r = common.get_json("https://markets.newyorkfed.org/api/rates/unsecured/effr/search.json",
                        params={"startDate": start.isoformat(), "endDate": common.today().isoformat()}, timeout=60)
    return _clean([x["effectiveDate"] for x in r["refRates"]], [x.get("percentRate") for x in r["refRates"]])


def _vix(start):
    df = pd.read_csv(io.StringIO(common.get(
        "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv", timeout=60).text))
    return _clean(pd.to_datetime(df["DATE"], format="%m/%d/%Y"), df["CLOSE"])


def _mortgage(start):
    df = pd.read_csv(io.StringIO(common.get("https://www.freddiemac.com/pmms/docs/PMMS_history.csv", timeout=60).text))
    return _clean(pd.to_datetime(df["date"], format="%m/%d/%Y"), df["pmms30"])


# FRED code -> the Bureau of Labor Statistics' own code for the same number
BLS = {"CPIAUCSL": "CUSR0000SA0", "CPILFESL": "CUSR0000SA0L1E", "UNRATE": "LNS14000000",
       "PAYEMS": "CES0000000001", "PCU484121484121": "PCU484121484121", "CES4348400001": "CES4348400001"}


def _bls(code):
    def fetch(start):
        def load():
            # BLS allows 25 keyless requests a day, so ask for every series in one go
            r = common.post_json("https://api.bls.gov/publicAPI/v1/timeseries/data/",
                                 {"seriesid": list(BLS.values()), "startyear": str(start.year),
                                  "endyear": str(common.today().year)})
            if r.get("status") != "REQUEST_SUCCEEDED":
                raise ValueError(f"BLS said: {r.get('message')}")
            return {x["seriesID"]: x["data"] for x in r["Results"]["series"]}
        rows = [x for x in _once(("bls", start.year), load).get(BLS[code], []) if "M01" <= x["period"] <= "M12"]
        return _clean([f"{x['year']}-{x['period'][1:]}-01" for x in rows],
                      [str(x["value"]).replace(",", "") for x in rows])
    return fetch


BACKUPS = {
    "DFF": ("New York Fed", _effr),
    "DGS3MO": ("US Treasury", _nominal("3 MO")),
    "DGS2": ("US Treasury", _nominal("2 YR")),
    "DGS10": ("US Treasury", _nominal("10 YR")),
    "DGS30": ("US Treasury", _nominal("30 YR")),
    "DFII10": ("US Treasury", _real10),
    "T10YIE": ("US Treasury", _minus(_nominal("10 YR"), _real10)),
    "T10Y2Y": ("US Treasury", _minus(_nominal("10 YR"), _nominal("2 YR"))),
    "T10Y3M": ("US Treasury", _minus(_nominal("10 YR"), _nominal("3 MO"))),
    "VIXCLS": ("Cboe", _vix),
    "MORTGAGE30US": ("Freddie Mac", _mortgage),
    **{code: ("BLS", _bls(code)) for code in BLS},
}


# ---------------------------------------------------------------------------
def get(code, start):
    """
    One series from `start` (a date) to now -> (pandas Series, where it came from).
    Tries FRED, then the publishing agency. Raises an error if neither has it.
    """
    global _blocked
    why = "FRED is refusing requests this run"
    if not _blocked:
        for wait in (*WAITS, None):
            time.sleep(GAP)
            try:
                s = _from_fred(code, start)
                if s.empty:
                    raise ValueError("no data")
                return s, "FRED"
            except Exception as e:  # noqa: BLE001
                why = str(e)[:120]
                if not _refused(e):
                    break                    # e.g. a wrong code: waiting won't help
                if wait is None:
                    _blocked = True          # don't keep knocking for the other series
                else:
                    time.sleep(wait)
    if code not in BACKUPS:
        raise RuntimeError(f"{why}; no free backup source")
    name, fetch = BACKUPS[code]
    try:
        s = fetch(start)
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(f"{why}; backup {name} failed too: {str(e)[:80]}") from e
    s = s[s.index >= pd.Timestamp(start)]
    if s.empty:
        raise RuntimeError(f"{why}; backup {name} had no data")
    return s, name
