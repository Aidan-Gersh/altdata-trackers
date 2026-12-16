"""
Offline check for the corporate jet tracker (jets_watch.py): matching FAA owner names to companies,
cutting a made-up plane's day into flights, finding airports, and building the report with a
"deal trip". No internet needed. Run from the repo folder:  python examples/test_jets.py
"""
import gzip
import io
import json
import os
import sys
import tarfile
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import datetime as dt

import jets_watch as J

FAILS = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)


class FakeAirports(J.Airports):
    def __init__(self):
        from collections import defaultdict
        self.grid = defaultdict(list)
        for lat, lon, code, name, city, ctry, elev, rank in [
                (37.3626, -121.9291, "KSJC", "San Jose Intl", "San Jose", "United States", 62, 0),
                (41.3032, -95.8941, "KOMA", "Eppley Airfield", "Omaha", "United States", 984, 0),
                (40.8501, -74.0608, "KTEB", "Teterboro", "Teterboro", "United States", 9, 1),
                (51.8747, -0.3683, "EGGW", "London Luton", "London", "United Kingdom", 526, 0)]:
            self.grid[(round(lat, 1), round(lon, 1))].append((lat, lon, code, name, city, ctry, elev, rank))


COMPS = [
    {"ticker": "AAPL", "name": "Apple", "keys": {"APPLE"}, "hq": (37.3174, -122.0386), "hq_city": "Cupertino, California", "skip": False},
    {"ticker": "BRK.B", "name": "Berkshire Hathaway", "keys": {"BERKSHIRE HATHAWAY"}, "hq": (41.2565, -95.9345), "hq_city": "Omaha, Nebraska", "skip": False},
    {"ticker": "DAL", "name": "Delta Air Lines", "keys": {"DELTA AIR LINES"}, "hq": (33.64, -84.43), "hq_city": "Atlanta", "skip": True},
]


def trace(legs_spec, t0=1765000000):
    """A fake readsb trace: each leg = (from lat/lon, to lat/lon, start offset seconds, minutes)."""
    pts = []
    for (a, b, start, mins) in legs_spec:
        n = 30
        for i in range(n + 1):
            f = i / n
            alt = "ground" if i in (0, n) else (int(30000 * min(f, 1 - f) * 2) + 200)
            flags = 2 if i == 0 and pts else 0
            pts.append([start + f * mins * 60, a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, alt, 300, 90, flags, 0, None])
    return {"icao": "a1b2c3", "r": "N1APL", "t": "GLF6", "timestamp": t0, "trace": pts}


def main():
    m = J.Matcher(COMPS, ["TRUSTEE", "LEASING"])
    check("owner 'APPLE INC' -> AAPL", (m("APPLE INC") or {}).get("ticker") == "AAPL")
    check("owner 'BERKSHIRE HATHAWAY AVIATION LLC' -> BRK.B (flight department)", (m("BERKSHIRE HATHAWAY AVIATION LLC") or {}).get("ticker") == "BRK.B")
    check("one-word name + AVIATION not matched (flight schools: 'APPLE AVIATION')", m("APPLE AVIATION LLC") is None)
    check("owner 'APPLETON PAPERS' not matched", m("APPLETON PAPERS INC") is None)
    check("trustee skipped", m("BANK OF UTAH TRUSTEE") is None)
    check("co-owned plane (company + people) not matched", m("APPLE INC, JOHN DOE, XYZ LLC") is None)
    check("owner with ATTN line still matched", (m("APPLE INC, ATTN TREASURER") or {}).get("ticker") == "AAPL")
    check("person not matched", m("JOHN Q PUBLIC") is None)
    check("HQ address key: 'One Apple Park Way' == '1 Apple Park Way, Ste 2'",
          J.street_key("One Apple Park Way", "95014-2083") == J.street_key("1 APPLE PARK WAY STE 2", "95014"))
    check("norm drops suffixes", J.norm("The Coca-Cola Co.") == "COCA COLA")

    ap = FakeAirports()
    sjc, oma, teb = (37.3626, -121.9291), (41.3032, -95.8941), (40.8501, -74.0608)
    full = trace([(sjc, oma, 0, 180), (oma, sjc, 6 * 3600, 190)])
    lg = J.legs(full, ap)
    check("two flights found", len(lg) == 2)
    check("first flight SJC -> OMA", lg and lg[0][2][2] == "KSJC" and lg[0][3][2] == "KOMA")

    # the archive reader: a tiny tar with one company plane (gzip-compressed like adsb.lol) and one LADD plane
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for hx, owner, flags in [("a1b2c3", "APPLE INC", 0), ("a00001", "APPLE INC", 8), ("a00002", "JANE DOE", 0)]:
            body = dict(full, icao=hx)
            body = {"icao": hx, "r": "N1", "t": "GLF6", "dbFlags": flags, "desc": "G650", "ownOp": owner,
                    "year": "2020", "timestamp": full["timestamp"], "trace": full["trace"]}
            data = gzip.compress(json.dumps(body).encode())
            ti = tarfile.TarInfo(f"./traces/{hx[-2:]}/trace_full_{hx}.json")
            ti.size = len(data)
            tar.addfile(ti, io.BytesIO(data))
    raw = buf.getvalue()

    class OneChunk(J.Chain):
        def __init__(self, urls):
            super().__init__([])
            self.cur = io.BytesIO(raw)
    orig = J.Chain
    J.Chain = OneChunk
    log = []
    keep, owners = J.scan_day(["x"], m, log, "2026-12-14")
    J.Chain = orig
    check("archive: kept only the company plane", list(keep) == ["a1b2c3"])
    check("archive: LADD plane skipped and counted", "1 skipped for FAA privacy" in log[0]["note"])

    # report with history: Apple's jet visits Omaha (Berkshire HQ) on two days
    with tempfile.TemporaryDirectory() as d:
        cwd = os.getcwd()
        os.chdir(d)
        try:
            J.OUT = "data/jets"
            os.makedirs(J.OUT, exist_ok=True)
            for k, day in enumerate([dt.date(2026, 12, 3), dt.date(2026, 12, 10), dt.date(2026, 12, 12)]):
                rows = J.day_rows(day, {"a1b2c3": (COMPS[0], full)}, ap)
                J.save_day(day, rows, {("AAPL", "APPLE INC"): 1})
            # a few home-base hops so San Jose is the plane's home
            cfg = {"radius_miles": 15, "specific_max_hqs": 3, "report_days": 30, "max_fleet": 15, "extra_companies": []}
            J.watch_tickers = lambda: {"BRK.B"}
            L = J.report(cfg, COMPS, [], [])
            md = "\n".join(L)
            check("report: deal trip table lists Apple -> Berkshire", "| Apple (AAPL) | Berkshire Hathaway (BRK.B) | 3 |" in md)
            check("report: repeat-visit bullet", "- Repeat visits: Apple (AAPL) jet landed near Berkshire Hathaway (BRK.B) HQ on 3 different days" in md)
            check("report: your names section shows visitor", "visitors: Apple (AAPL)" in md)
            check("report: line 1 has the date", L[0].startswith("# Corporate jet tracker: 20"))
        finally:
            os.chdir(cwd)
    print("\nALL PASS" if not FAILS else f"\n{len(FAILS)} FAILED")
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
