"""
Offline check for altdata/fred.py: pretends FRED refuses us (like Dec 21 2026) and checks the backups
take over. No internet needed. Run from the repo folder:  python examples/test_fred.py
"""
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd
import requests
from altdata import common, fred

START = dt.date(2026, 1, 1)
common.today = lambda: dt.date(2026, 12, 21)
waits, calls = [], []
fred.time.sleep = lambda s: waits.append(s)
MODE = {"fred": 200}


class R:
    def __init__(self, text):
        self.text = text


def refuse(code):
    resp = requests.Response()
    resp.status_code = code
    raise requests.HTTPError(f"{code} Client Error", response=resp)


def fake_get(url, params=None, **kw):
    calls.append(url)
    if "stlouisfed" in url:
        if MODE["fred"] == "once":           # refuses the first time, then works
            MODE["fred"] = 200
            refuse(403)
        if MODE["fred"] != 200:
            refuse(MODE["fred"])
        return R(f"observation_date,{params['id']}\n2026-12-17,4.99\n2026-12-18,.\n2026-12-21,5.02\n")
    if "treasury" in url:
        if "real" in params["type"]:
            return R('Date,"5 YR","10 YR"\n12/21/2026,2.73,2.87\n12/18/2026,2.69,2.84\n')
        return R('Date,"3 Mo","2 Yr","10 Yr","30 Yr"\n12/21/2026,4.45,4.86,5.02,5.41\n12/18/2026,4.40,4.80,4.98,5.37\n')
    if "VIX" in url:
        return R("DATE,OPEN,HIGH,LOW,CLOSE\n12/21/2026,1,1,1,17.5\n")
    if "freddiemac" in url:
        return R("date,pmms30,pmms30p\r\n12/10/2026,7.23, \r\n12/17/2026,7.15, \r\n")
    raise AssertionError(url)


common.get = fake_get
common.get_json = lambda url, **kw: {"refRates": [{"effectiveDate": "2026-12-18", "percentRate": 4.14}]}
common.post_json = lambda url, body: {"status": "REQUEST_SUCCEEDED", "Results": {"series": [
    {"seriesID": s, "data": [{"year": "2026", "period": "M11", "value": "4.0"}, {"year": "2026", "period": "M13", "value": "9"},
                             {"year": "2026", "period": "M10", "value": "-"}]} for s in body["seriesid"]]}}

s, where = fred.get("DGS10", START)
assert where == "FRED" and s.iloc[-1] == 5.02 and len(s) == 2

MODE["fred"] = "once"                        # a brief hiccup: wait, retry, still FRED
s, where = fred.get("DGS10", START)
assert where == "FRED" and 20 in waits and not fred._blocked

MODE["fred"] = 404                           # wrong code: no waiting, and not treated as a block
waits.clear()
try:
    fred.get("NOPE", START)
    raise SystemExit("should have failed")
except RuntimeError as e:
    assert "no free backup" in str(e) and max(waits) < 1 and not fred._blocked

MODE["fred"] = 403                           # the Dec 21 case
want = {"DGS10": 5.02, "DGS2": 4.86, "DGS3MO": 4.45, "DGS30": 5.41, "DFII10": 2.87, "T10YIE": 2.15, "T10Y2Y": 0.16,
        "T10Y3M": 0.57, "DFF": 4.14, "VIXCLS": 17.5, "MORTGAGE30US": 7.15, "UNRATE": 4.0, "CPIAUCSL": 4.0}
calls.clear()
for code, v in want.items():
    s, where = fred.get(code, START)
    assert where != "FRED" and abs(s.iloc[-1] - v) < 1e-9, (code, where, s)
assert s.index[-1] == pd.Timestamp("2026-11-01") and len(s) == 1      # BLS: annual average and blanks dropped
assert sum("stlouisfed" in c for c in calls) == 3, "after 3 refusals it must stop asking FRED"
assert sum("treasury" in c for c in calls) == 2, "each Treasury file is downloaded once"
try:
    fred.get("BAMLH0A0HYM2", START)
    raise SystemExit("should have failed")
except RuntimeError as e:
    assert "no free backup" in str(e)
print("ALL FRED TESTS PASSED")
