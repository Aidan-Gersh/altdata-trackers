"""
jets_watch.py: corporate jet flights as an M&A / deal tell.

What it does, in plain English:
  1. Builds the list of companies to follow: every S&P 500 company (free list with each HQ city)
     plus extras in jets.yaml (your watchlist names, rivals). Looks up each HQ's map location.
  2. Downloads one day of adsb.lol's free open flight archive (a GitHub release, ~1.6 GB per day,
     read as a stream so nothing big is saved). Every plane's file names its registered owner.
     It keeps ONLY planes owned by a company on the list, and skips planes on the FAA privacy
     lists (LADD / PIA) and planes held through bank trustees or lessors.
  3. Cuts each plane's day into flights and finds the airport it took off from and landed at.
  4. Flags landings near ANOTHER company's headquarters ("deal trips"), repeat visits, first-ever
     visits, trips abroad, and companies flying far more than usual.
  5. Writes data/jets/LATEST.md (with a "why it matters" box from why.yaml) + CSV history.

Free: runs on GitHub's computers, no Claude credits, no keys. Data: adsb.lol (ODbL licence),
S&P 500 list (github.com/datasets), airports (OurAirports, public domain), US city locations.
"""
import argparse
import csv
import datetime as dt
import io
import json
import math
import os
import re
import sys
import tarfile
import time
import zlib
from collections import Counter, defaultdict

import pandas as pd
import requests
import yaml

from altdata import common

OUT = "data/jets"
SP500 = "https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv"
AIRPORTS = "https://raw.githubusercontent.com/davidmegginson/ourairports-data/main/airports.csv"
COUNTRIES = "https://raw.githubusercontent.com/davidmegginson/ourairports-data/main/countries.csv"
CITIES = "https://raw.githubusercontent.com/kelvins/US-Cities-Database/main/csv/us_cities.csv"
SEC_NAMES = "https://www.sec.gov/files/company_tickers.json"
SEC_SUBS = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
FAA_ZIP = "https://registry.faa.gov/database/ReleasableAircraft.zip"
# The FAA site refuses GitHub's computers (403), so the registry comes from a public daily copy of
# the same FAA file kept on GitHub by Simon Willison's "git scraping" project, split in 9 parts.
FAA_MIRROR = "https://raw.githubusercontent.com/simonw/scrape-faa-releasable-aircraft/main/MASTER-{i}.txt"
RELEASES = "https://api.github.com/repos/adsblol/globe_history_{year}/releases"
FLIGHT_COLS = ["day", "ticker", "company", "hex", "reg", "type", "dep_time", "dep_airport", "dep_name",
               "dep_city", "dep_country", "arr_time", "arr_airport", "arr_name", "arr_city", "arr_country",
               "minutes", "arr_lat", "arr_lon"]
SUFFIXES = {"INC", "INCORPORATED", "CORP", "CORPORATION", "CO", "COMPANY", "LLC", "L L C", "LTD", "LIMITED",
            "PLC", "LP", "HOLDINGS", "HOLDING", "GROUP", "THE", "NV", "SA", "AG", "DEL", "DE", "CLASS", "A", "B"}
FLIGHT_DEPT = {"AVIATION", "AIR", "AIRCRAFT", "FLIGHT", "FLIGHTS", "JET", "JETS", "TRANSPORTATION",
               "TRANSPORT", "AIRWAYS"}


# ------------------------------------------------------------------ small helpers

def load_cfg():
    with open("jets.yaml") as f:
        return yaml.safe_load(f)


def norm(name: str) -> str:
    """'The Coca-Cola Co.' -> 'COCA COLA'. Used to compare FAA owner names with company names."""
    s = re.sub(r"/[A-Z]{2,3}/", " ", (name or "").upper())
    s = s.replace("&", " AND ").replace(".COM", " COM")
    s = re.sub(r"[^A-Z0-9 ]", " ", s)
    words = s.split()
    while words and words[-1] in SUFFIXES:
        words.pop()
    while words and words[0] == "THE":
        words.pop(0)
    return " ".join(words)


def miles(lat1, lon1, lat2, lon2):
    r = 3958.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1, math.sqrt(a)))


def fetch_csv(url):
    r = requests.get(url, headers={"User-Agent": common.user_agent()}, timeout=120)
    r.raise_for_status()
    return pd.read_csv(io.StringIO(r.text), dtype=str, keep_default_na=False)


# ------------------------------------------------------------------ step 1: companies + HQs

# HQ places the US city list doesn't know (suburbs, townships, counties): approximate map spot.
KNOWN = {"TYSONS CORNER": (38.918, -77.231), "PARADISE": (36.097, -115.147), "UPPER MACUNGIE TOWNSHIP": (40.57, -75.58),
         "RICHFIELD": (44.883, -93.283), "LAKE SUCCESS": (40.770, -73.718), "WESTLAKE": (32.991, -97.195),
         "FERGUSON": (38.744, -90.305), "EVENDALE": (39.256, -84.418), "GOLDEN VALLEY": (44.990, -93.360),
         "FOSTER CITY": (37.559, -122.271), "JUNO BEACH": (26.879, -80.053), "WASHINGTON COUNTY": (45.487, -122.804),
         "WEST FALLS CHURCH": (38.890, -77.172), "MIAMI-DADE COUNTY": (25.774, -80.190), "AVENTURA": (25.956, -80.139),
         "MAYFIELD VILLAGE": (41.552, -81.439), "HIGHLANDS RANCH": (39.554, -104.969), "SANDY SPRINGS": (33.924, -84.379),
         "WASHINGTON": (38.895, -77.036)}
STATE_FIX = {"Saint": "St.", "St.": "Saint", "Fort": "Ft.", "Mount": "Mt."}


def city_finder():
    cities = fetch_csv(CITIES)
    cities["key"] = cities["CITY"].str.upper() + "|" + cities["STATE_CODE"]
    look = {k: (float(a), float(b)) for k, a, b in zip(cities["key"], cities["LATITUDE"], cities["LONGITUDE"])}
    names = dict(zip(cities["STATE_NAME"].str.upper(), cities["STATE_CODE"]))

    def find(city, state):
        city = re.sub(r"\[\d+\]", "", city).split(";")[0].strip()
        state = re.sub(r"\[\d+\]", "", state).split(";")[0].strip()
        if city.upper() in KNOWN:
            return KNOWN[city.upper()]
        if city == "New York City":
            city = "New York"
        st = names.get(state.upper().strip(), state.upper().strip())
        tries = [city]
        for a, b in STATE_FIX.items():
            if city.startswith(a + " "):
                tries.append(b + city[len(a):])
        tries.append(city.split(" (")[0])
        for c in tries:
            hit = look.get(c.upper().strip() + "|" + st)
            if hit:
                return hit
        return None
    return find


def companies(cfg, log):
    """Every company we follow: ticker, name, owner-name keys, HQ lat/lon, skip flag."""
    find = city_finder()
    rows = []
    try:
        sp = fetch_csv(SP500)
    except Exception as e:
        log.append({"step": "S&P 500 list", "ok": False, "note": str(e)[:150]})
        sp = pd.DataFrame(columns=["Symbol", "Security", "GICS Sub-Industry", "Headquarters Location", "CIK"])
    titles = {}
    try:
        j = common.get_json(SEC_NAMES, timeout=60)
        titles = {str(v["cik_str"]): v["title"] for v in j.values()}
    except Exception as e:
        log.append({"step": "SEC legal names", "ok": False, "note": f"{str(e)[:120]} (matching on short names only)"})
    skip_ind = set(cfg.get("skip_sub_industries") or [])
    aliases = {k: v for k, v in (cfg.get("aliases") or {}).items()}
    missing_hq = []
    for _, r in sp.iterrows():
        city, _, state = r["Headquarters Location"].partition(",")
        hq = find(city.strip(), state.strip()) if state else None
        if not hq:
            missing_hq.append(r["Symbol"])
        names = {r["Security"], titles.get(str(int(r["CIK"])) if r["CIK"].isdigit() else "", "")}
        names |= set(aliases.get(r["Symbol"], []))
        rows.append({"ticker": r["Symbol"], "name": r["Security"], "keys": {norm(n) for n in names if n},
                     "cik": int(r["CIK"]) if r["CIK"].isdigit() else None,
                     "hq": hq, "hq_city": r["Headquarters Location"],
                     "skip": r["GICS Sub-Industry"] in skip_ind})
    for x in cfg.get("extra_companies") or []:
        h = x.get("hq") or {}
        hq = (float(h["lat"]), float(h["lon"])) if "lat" in h else find(h.get("city", ""), h.get("state", ""))
        known = next((c for c in rows if c["ticker"] == x["ticker"]), None)
        keys = {norm(n) for n in (x.get("owner_names") or [])}
        if known:
            known["keys"] |= keys
            continue
        rows.append({"ticker": x["ticker"], "name": x["name"], "keys": keys, "hq": hq, "cik": x.get("cik"),
                     "hq_city": f"{h.get('city', '')}, {h.get('state', '')}".strip(", ") or "abroad",
                     "skip": False})
    for c in rows:
        c["keys"] = {k for k in c["keys"] if len(k) >= 3}
    log.append({"step": "companies", "ok": True,
                "note": f"{len(rows)} companies; HQ found for {sum(1 for c in rows if c['hq'])}"
                        + (f" (no US map spot, mostly based abroad: {', '.join(missing_hq[:12])})" if missing_hq else "")})
    return rows


class Matcher:
    """Decides whether an FAA owner name belongs to one of our companies."""

    def __init__(self, comps, skip_words):
        self.exact, self.multi = {}, []
        for c in comps:
            for k in c["keys"]:
                self.exact.setdefault(k, c)
                if len(k.split()) >= 2:
                    self.multi.append((k, c))
        self.multi.sort(key=lambda kc: -len(kc[0]))
        self.skip = [w.upper() for w in skip_words]

    def __call__(self, owner):
        if not owner:
            return None
        up = f" {owner.upper()} "
        if any(w in up for w in self.skip):
            return None
        # "ACME INC, JOHN DOE, XYZ LLC" = a plane shared by several owners (fractional/co-owned,
        # often including private people): never attribute those to one company.
        head, _, rest = owner.partition(",")
        if rest.strip() and not re.match(r"\s*(ATTN|DEPT|C/O|INC|LLC|CORP)\b", rest.upper()):
            return None
        n = norm(head)
        if n in self.exact:
            return self.exact[n]
        words = n.split()
        # "JACK HENRY AVIATION" belongs to Jack Henry. Only for 2+ word names: a one-word name
        # ("ORACLE AVIATION", "SOUTHERN AIR") is usually an unrelated flight school or charter
        # firm (first test run proved it), so one-word companies need an explicit alias instead.
        for i in range(2, len(words)):
            if words[i] in FLIGHT_DEPT and " ".join(words[:i]) in self.exact:
                return self.exact[" ".join(words[:i])]
        # "GENERAL MOTORS LLC DELAWARE" starts with a two-word company name
        for k, c in self.multi:
            if n.startswith(k + " "):
                return c
        return None


# ------------------------------------------------------------------ step 1b: jets registered at the HQ address

NUMS = {"ONE": "1", "TWO": "2", "THREE": "3", "FOUR": "4", "FIVE": "5", "SIX": "6", "SEVEN": "7",
        "EIGHT": "8", "NINE": "9", "TEN": "10"}


def street_key(street, zipc):
    """'One Apple Park Way, Suite 2' + '95014-1234' -> '95014|ONE APPLE'. Number + first word + ZIP5."""
    w = re.sub(r"[^A-Z0-9 ]", " ", (street or "").upper()).split()
    w = [NUMS.get(x, x) for x in w[:1]] + w[1:]
    z = re.sub(r"[^0-9]", "", str(zipc or ""))[:5]
    if len(w) < 2 or len(z) < 5:
        return ""
    return f"{z}|{w[0]} {w[1]}"


def hq_addresses(comps, log):
    """Each company's HQ street address from the SEC (cached in data/jets/hq_addresses.csv)."""
    path = f"{OUT}/hq_addresses.csv"
    have = pd.read_csv(path, dtype=str, keep_default_na=False) if os.path.exists(path) else pd.DataFrame(columns=["ticker", "cik", "street", "zip"])
    known = set(have["ticker"])
    new, fails = [], 0
    for c in comps:
        if not c.get("cik") or c["ticker"] in known:
            continue
        try:
            j = common.get_json(SEC_SUBS.format(cik=int(c["cik"])), timeout=30)
            b = (j.get("addresses") or {}).get("business") or {}
            new.append({"ticker": c["ticker"], "cik": str(c["cik"]), "street": b.get("street1") or "", "zip": b.get("zipCode") or ""})
        except Exception:
            fails += 1
            if fails > 20:
                break
        time.sleep(0.15)                                # SEC asks for under 10 requests a second
    if new:
        have = pd.concat([have, pd.DataFrame(new)], ignore_index=True)
        have.to_csv(path, index=False)
    if fails:
        log.append({"step": "SEC HQ addresses", "ok": False, "note": f"{fails} lookups failed (retried next run)"})
    return {r.ticker: street_key(r.street, r.zip) for r in have.itertuples(index=False)}


def read_faa_master():
    """The FAA aircraft registry's MASTER table (one row per US-registered aircraft)."""
    parts = []
    for i in range(1, 10):
        r = requests.get(FAA_MIRROR.format(i=i), headers={"User-Agent": "altdata-watchers"}, timeout=300)
        if r.status_code == 404:
            break
        r.raise_for_status()
        parts.append(pd.read_csv(io.StringIO(r.content.decode("utf-8-sig", "replace")), dtype=str, keep_default_na=False))
    if not parts:                                       # mirror gone: try the FAA itself
        import zipfile
        r = requests.get(FAA_ZIP, headers={"User-Agent": common.user_agent()}, timeout=300)
        r.raise_for_status()
        z = zipfile.ZipFile(io.BytesIO(r.content))
        name = next(n for n in z.namelist() if n.upper().startswith("MASTER"))
        parts = [pd.read_csv(z.open(name), dtype=str, keep_default_na=False, encoding="utf-8-sig")]
    m = pd.concat(parts, ignore_index=True)
    m.columns = [c.strip().upper().replace("\ufeff", "") for c in m.columns]
    return m


def faa_fleet(comps, cfg, log):
    """Planes registered (FAA registry) to a company entity AT one of our companies' HQ addresses.

    Catches flight-department LLCs with odd names (e.g. 'OPUS 3 LLC' at the company's HQ),
    which name matching misses. Only corporations/LLCs, only turbine aircraft (jets, turboprops,
    turbine helicopters), never fractional shares or individuals. Refreshed weekly.
    Returns {hex: (company, registrant name)}.
    """
    path = f"{OUT}/faa_fleet.csv"
    stamp = f"{OUT}/faa_fleet_date.txt"            # (file dates reset on every checkout, so keep our own)
    last = open(stamp).read().strip() if os.path.exists(stamp) else ""
    fresh = os.path.exists(path) and last and (common.today() - dt.date.fromisoformat(last)).days < 7
    by_t = {c["ticker"]: c for c in comps}
    if not fresh:
        try:
            addr = hq_addresses(comps, log)
            want = defaultdict(list)
            for t, k in addr.items():
                if k and t in by_t and not by_t[t]["skip"]:
                    want[k].append(t)
            m = read_faa_master()
            m = m.apply(lambda col: col.str.strip())
            m = m[m["TYPE REGISTRANT"].isin(["3", "7", "8"]) & m["TYPE ENGINE"].isin(["2", "3", "4", "5"])
                  & (m["FRACT OWNER"] != "Y")]
            out = []
            skip = [w.upper() for w in cfg.get("skip_owner_words") or []]
            for r2 in m.itertuples(index=False):
                rec = dict(zip(m.columns, r2))
                k = street_key(rec.get("STREET", ""), rec.get("ZIP CODE", ""))
                if k not in want or len(want[k]) != 1:   # an address shared by 2 of our companies is ambiguous
                    continue
                name = rec.get("NAME", "")
                if any(w in f" {name.upper()} " for w in skip):
                    continue
                c = by_t[want[k][0]]
                tokens = {w for key in c["keys"] for w in key.split() if len(w) >= 3}
                shares = bool(tokens & set(norm(name).split()))
                # Only owners that carry the company's name: an oddly named LLC at a company's
                # address could be an executive's own plane (privacy), and office towers hold many
                # firms (a first test matched State Street's jet to another tenant of its building).
                if not shares:
                    continue
                out.append({"hex": rec.get("MODE S CODE HEX", "").lower(), "n_number": "N" + rec.get("N-NUMBER", ""),
                            "ticker": c["ticker"], "registrant": name, "key": k,
                            "how": "registered at HQ address"})
            o = pd.DataFrame(out, columns=["hex", "n_number", "ticker", "registrant", "key", "how"])
            # an address with many unrelated owners is a registered agent's office (e.g. Wilmington, DE), not an HQ
            crowded = o.groupby("key")["registrant"].nunique()
            o = o[~o["key"].isin(crowded[crowded >= 5].index)].drop(columns="key")
            out = o.to_dict("records")
            pd.DataFrame(out, columns=["hex", "n_number", "ticker", "registrant", "how"]).to_csv(path, index=False)
            with open(stamp, "w") as fh:
                fh.write(common.today().isoformat())
            log.append({"step": "FAA registry", "ok": True,
                        "note": f"{len(out)} turbine aircraft registered to a company at an HQ address ({len(m):,} company turbine aircraft checked)"})
        except Exception as e:
            log.append({"step": "FAA registry", "ok": False, "note": f"{str(e)[:150]} (name matching still works)"})
            if not os.path.exists(path):
                return {}
    f = pd.read_csv(path, dtype=str, keep_default_na=False)
    return {r.hex: (by_t[r.ticker], r.registrant) for r in f.itertuples(index=False) if r.hex and r.ticker in by_t}


# ------------------------------------------------------------------ step 2: airports

class Airports:
    def __init__(self):
        a = fetch_csv(AIRPORTS)
        a = a[a["type"].isin(["large_airport", "medium_airport", "small_airport", "heliport"])]
        ctry = {}
        try:
            c = fetch_csv(COUNTRIES)
            ctry = dict(zip(c["code"], c["name"]))
        except Exception:
            pass
        self.grid = defaultdict(list)
        rank = {"large_airport": 0, "medium_airport": 1, "small_airport": 2, "heliport": 3}
        for r in a.itertuples(index=False):
            try:
                lat, lon = float(r.latitude_deg), float(r.longitude_deg)
            except ValueError:
                continue
            code = r.icao_code or r.gps_code or r.ident
            elev = float(r.elevation_ft) if r.elevation_ft not in ("", None) else 0.0
            self.grid[(round(lat, 1), round(lon, 1))].append(
                (lat, lon, code, r.name, r.municipality, ctry.get(r.iso_country, r.iso_country), elev, rank[r.type]))

    def nearest(self, lat, lon, max_mi=5.0):
        best = None
        for dy in (-0.1, 0, 0.1):
            for dx in (-0.1, 0, 0.1):
                for ap in self.grid.get((round(lat + dy, 1), round(lon + dx, 1)), []):
                    d = miles(lat, lon, ap[0], ap[1])
                    if d > max_mi:
                        continue
                    score = d + (1.5 if ap[7] == 3 else 0)       # prefer a real airport over a heliport
                    if best is None or score < best[0]:
                        best = (score, ap)
        return best[1] if best else None


# ------------------------------------------------------------------ step 3: one day of flights

def find_release(day: dt.date, log):
    """URLs of the split .tar parts for one day of adsb.lol's archive (prod first, then staging)."""
    tok = os.environ.get("GITHUB_TOKEN", "")
    h = {"Accept": "application/vnd.github+json", "User-Agent": "altdata-watchers"}
    if tok:
        h["Authorization"] = f"Bearer {tok}"
    stamp = day.strftime("v%Y.%m.%d")
    for page in (1, 2, 3):
        r = requests.get(RELEASES.format(year=day.year), params={"per_page": 50, "page": page}, headers=h, timeout=60)
        if r.status_code != 200:
            raise RuntimeError(f"GitHub releases list answered {r.status_code}: {r.text[:150]}")
        rel = r.json()
        hits = [x for x in rel if x["tag_name"].startswith(stamp)]
        if hits:
            hits.sort(key=lambda x: ("prod" not in x["tag_name"], "tmp" in x["tag_name"], x["tag_name"]))
            assets = sorted(hits[0]["assets"], key=lambda a: a["name"])
            assets = [a for a in assets if ".tar" in a["name"]]
            if assets:
                return hits[0]["tag_name"], [a["browser_download_url"] for a in assets], sum(a["size"] for a in assets)
        if not rel or (rel and rel[-1]["tag_name"] < stamp):
            break
    return None, [], 0


class Chain(io.RawIOBase):
    """Reads several web downloads one after another as if they were one file (the split tar)."""

    def __init__(self, urls):
        self.urls, self.cur = list(urls), None
        self.bytes = 0

    def readable(self):
        return True

    def readinto(self, b):
        while True:
            if self.cur is None:
                if not self.urls:
                    return 0
                r = requests.get(self.urls.pop(0), stream=True, timeout=120,
                                 headers={"User-Agent": "altdata-watchers"})
                r.raise_for_status()
                self.cur = r.raw
            n = self.cur.readinto(b)
            if n:
                self.bytes += n
                return n
            self.cur = None


HEAD = re.compile(rb'"(ownOp|dbFlags|r|t|desc)"\s*:\s*("(?:[^"\\]|\\.)*"|\d+)')


def scan_day(urls, match, log, day, skip_types=(), fleet=None, skip_regs=()):
    """Stream the day's archive; return {hex: (company, header, trace)} for our companies' planes."""
    keep, owners = {}, Counter()
    stream = io.BufferedReader(Chain(urls), buffer_size=1 << 22)
    n_files = n_owner = n_priv = 0
    with tarfile.open(fileobj=stream, mode="r|") as tar:
        for m in tar:
            if not m.isfile() or "trace_full_" not in m.name or "~" in m.name:
                continue
            hx = m.name.split("trace_full_")[-1][:6].lower()
            raw = tar.extractfile(m).read()
            n_files += 1
            try:
                d = zlib.decompressobj(47)            # 47 = accept gzip or zlib
                head = d.decompress(raw, 4000)
            except zlib.error:
                head = raw[:4000]
            vals = {k.decode(): v.decode().strip('"') for k, v in HEAD.findall(head.split(b'"trace"')[0])}
            owner = vals.get("ownOp", "")
            via = (fleet or {}).get(hx)
            if not owner and not via:
                continue
            n_owner += 1 if owner else 0
            flags = int(vals.get("dbFlags", "0") or 0)
            c = match(owner)
            if not c and via:
                c, owner = via[0], f"{via[1]} (registered at {via[0]['ticker']} HQ address)"
            if not c or c["skip"]:
                continue
            if any(vals.get("r", "").upper().endswith(sfx) for sfx in skip_regs):
                continue                               # NetJets (..QS) / Flexjet (..FX) shared jets
            typ = vals.get("t", "").upper()
            if typ and any(typ.startswith(p) for p in skip_types):
                continue
            if flags & 12:                             # 4 = PIA, 8 = LADD: owner asked not to be tracked
                n_priv += 1
                continue
            if flags & 1:                              # military
                continue
            owners[(c["ticker"], owner)] += 1
            try:
                full = json.loads(zlib.decompress(raw, 47) if raw[:1] in (b"\x1f", b"\x78") else raw)
            except Exception:
                continue
            keep[full.get("icao", hx)] = (c, full)
    log.append({"step": f"archive {day}", "ok": True,
                "note": f"{n_files:,} planes read ({stream.raw.bytes / 1e9:.1f} GB), {n_owner:,} with an owner name, "
                        f"{len(keep)} company planes kept, {n_priv} skipped for FAA privacy (LADD/PIA)"})
    if n_files and not n_owner:
        log.append({"step": f"archive {day}", "ok": False, "note": "no owner names found: archive format changed?"})
    return keep, owners


def legs(full, airports):
    """Cut one plane's day into flights: [(dep_point, arr_point, dep_ap, arr_ap), ...]."""
    base = float(full.get("timestamp", 0))
    pts = []
    for p in full.get("trace") or []:
        try:
            pts.append((base + float(p[0]), float(p[1]), float(p[2]), p[3], p[6] or 0))
        except (TypeError, ValueError, IndexError):
            continue
    if len(pts) < 5:
        return []
    out, cur = [], [pts[0]]
    for prev, p in zip(pts, pts[1:]):
        low = prev[3] == "ground" or (isinstance(prev[3], (int, float)) and prev[3] < 6000)
        if (p[4] & 2) or (p[0] - prev[0] > 1800 and low):
            out.append(cur)
            cur = []
        cur.append(p)
    out.append(cur)
    res = []
    for seg in out:
        air = [p for p in seg if isinstance(p[3], (int, float)) and p[3] > 1500]
        if len(seg) < 5 or not air or seg[-1][0] - seg[0][0] < 360:
            continue
        a, b = seg[0], seg[-1]
        ap_a = end_airport(a, airports)
        ap_b = end_airport(b, airports)
        if ap_a and ap_b and ap_a[2] == ap_b[2] and b[0] - a[0] < 3600:
            continue                                    # local / training circuit, not a trip
        res.append((a, b, ap_a, ap_b))
    return res


def end_airport(p, airports):
    """The airport at a flight's first/last point, if the plane was actually low enough to be there."""
    ap = airports.nearest(p[1], p[2])
    if not ap:
        return None
    if p[3] == "ground" or (isinstance(p[3], (int, float)) and p[3] < ap[6] + 5000):
        return ap
    return None


def day_rows(day, keep, airports):
    rows = []
    for hx, (c, full) in keep.items():
        for a, b, ap_a, ap_b in legs(full, airports):
            t = lambda p: dt.datetime.fromtimestamp(p[0], dt.timezone.utc).strftime("%Y-%m-%d %H:%M")
            rows.append({"day": day.isoformat(), "ticker": c["ticker"], "company": c["name"], "hex": hx,
                         "reg": full.get("r", ""), "type": full.get("t", ""),
                         "dep_time": t(a), "dep_airport": ap_a[2] if ap_a else "?",
                         "dep_name": ap_a[3] if ap_a else "signal lost", "dep_city": ap_a[4] if ap_a else "",
                         "dep_country": ap_a[5] if ap_a else "",
                         "arr_time": t(b), "arr_airport": ap_b[2] if ap_b else "?",
                         "arr_name": ap_b[3] if ap_b else "signal lost", "arr_city": ap_b[4] if ap_b else "",
                         "arr_country": ap_b[5] if ap_b else "",
                         "minutes": round((b[0] - a[0]) / 60),
                         "arr_lat": round(ap_b[0], 4) if ap_b else "", "arr_lon": round(ap_b[1], 4) if ap_b else ""})
    return rows


# ------------------------------------------------------------------ step 4: history + report

def done_days():
    p = f"{OUT}/days_done.txt"
    return set(open(p).read().split()) if os.path.exists(p) else set()


def save_day(day, rows, owners):
    os.makedirs(f"{OUT}/flights", exist_ok=True)
    path = f"{OUT}/flights/{day.strftime('%Y-%m')}.csv"
    old = pd.read_csv(path, dtype=str, keep_default_na=False) if os.path.exists(path) else pd.DataFrame(columns=FLIGHT_COLS)
    old = old[old["day"] != day.isoformat()]
    new = pd.DataFrame(rows, columns=FLIGHT_COLS).astype(str)
    pd.concat([old, new], ignore_index=True).sort_values(["day", "dep_time", "ticker"]).to_csv(path, index=False)
    # who owns what, so you can check matches and add aliases
    op = f"{OUT}/owners_seen.csv"
    seen = pd.read_csv(op, dtype=str, keep_default_na=False) if os.path.exists(op) else pd.DataFrame(columns=["ticker", "owner", "first_seen", "last_seen"])
    for (tk, owner), _ in owners.items():
        hit = (seen["ticker"] == tk) & (seen["owner"] == owner)
        if hit.any():
            seen.loc[hit, "first_seen"] = min(seen.loc[hit, "first_seen"].iloc[0], day.isoformat())
            seen.loc[hit, "last_seen"] = max(seen.loc[hit, "last_seen"].iloc[0], day.isoformat())
        else:
            seen.loc[len(seen)] = [tk, owner, day.isoformat(), day.isoformat()]
    seen.sort_values(["ticker", "owner"]).to_csv(op, index=False)
    with open(f"{OUT}/days_done.txt", "a") as f:
        f.write(day.isoformat() + "\n")


def history():
    files = sorted(f for f in os.listdir(f"{OUT}/flights") if f.endswith(".csv")) if os.path.isdir(f"{OUT}/flights") else []
    if not files:
        return pd.DataFrame(columns=FLIGHT_COLS)
    return pd.concat([pd.read_csv(f"{OUT}/flights/{f}", dtype=str, keep_default_na=False) for f in files], ignore_index=True)


def hqs_near(lat, lon, comps, radius):
    return [c for c in comps if c["hq"] and miles(lat, lon, c["hq"][0], c["hq"][1]) <= radius]


def watch_tickers():
    try:
        with open("watchlist.yaml") as f:
            w = yaml.safe_load(f) or {}
        items = w.get("companies") or w.get("watchlist") or w.get("tickers") or []
        return {str(x.get("ticker")) for x in items if isinstance(x, dict)}
    except Exception:
        return set()


def report(cfg, comps, log, days_new):
    H = history()
    today = common.today()
    L = [f"# Corporate jet tracker: {today}\n",
         "Where company-owned jets flew, from free open flight data (adsb.lol). A company jet landing again "
         "and again near ANOTHER company's headquarters is a classic early sign of deal talks "
         "(M&A, partnerships, activist or financing meetings). Only company-registered planes; "
         "planes on the FAA privacy lists are skipped."]
    if H.empty:
        L += ["\n## Deal trips\n", "No flights yet: history starts with the first daily run."]
        return L
    last = max(H["day"])
    lo = (dt.date.fromisoformat(last) - dt.timedelta(days=int(cfg.get("report_days", 30)) - 1)).isoformat()
    wk = (dt.date.fromisoformat(last) - dt.timedelta(days=6)).isoformat()
    W = H[H["day"] >= lo]
    before = H[H["day"] < lo]
    by_t = {c["ticker"]: c for c in comps}
    radius, spec = float(cfg.get("radius_miles", 15)), int(cfg.get("specific_max_hqs", 3))
    fleet = H.groupby("ticker")["hex"].nunique()
    big = set(fleet[fleet > int(cfg.get("max_fleet", 15))].index) | {c["ticker"] for c in comps if c["skip"]}

    # home bases: where each plane usually starts its day (where it sleeps) + anything near its own HQ
    homes = defaultdict(set)
    for hx, g in H.sort_values("dep_time").groupby("hex"):
        starts = Counter(g.groupby("day")["dep_airport"].first())
        starts.pop("?", None)
        tot = sum(starts.values())
        homes[hx] = {p for p, n in starts.items() if n >= 2 and n / tot >= 0.3}

    visits, hubs, abroad = [], Counter(), []
    for r in W.itertuples(index=False):
        if r.arr_airport == "?" or not r.arr_lat or r.ticker in big:
            continue
        own = by_t.get(r.ticker)
        lat, lon = float(r.arr_lat), float(r.arr_lon)
        if own and own["hq"] and miles(lat, lon, *own["hq"]) <= radius:
            continue
        if r.arr_airport in homes[r.hex]:
            continue
        if r.arr_country not in ("United States", "US", ""):
            abroad.append(r)
        near = [c for c in hqs_near(lat, lon, comps, radius) if c["ticker"] != r.ticker]
        if not near:
            continue
        if len(near) > spec:
            hubs[(r.ticker, r.arr_city or r.arr_name, len(near))] += 1
            continue
        for tgt in near:
            visits.append({"day": r.day, "ticker": r.ticker, "company": r.company, "reg": r.reg,
                           "airport": f"{r.arr_name} ({r.arr_airport})", "city": r.arr_city,
                           "target": tgt["ticker"], "target_name": tgt["name"], "n_near": len(near)})
    V = pd.DataFrame(visits)
    L.append(f"\nData through {last} ({W['day'].nunique()} days in this report, {len(H['day'].unique())} days of history). "
             f"{W['hex'].nunique()} company planes from {W['ticker'].nunique()} companies made {len(W)} flights.")

    L.append("\n## Deal trips (a company's jet landed near another company's HQ)\n")
    if V.empty:
        L.append("None this period (no landings near a specific other company's headquarters, away from home bases).")
    else:
        prev = set(zip(before["ticker"], before["arr_airport"])) if len(before) else set()
        V["airport_code"] = V["airport"].str.extract(r"\(([^)]+)\)$")[0]
        g = V.groupby(["ticker", "target"]).agg(company=("company", "first"), target_name=("target_name", "first"),
                                               trips=("day", "nunique"), last=("day", "max"),
                                               airport=("airport", "last"), code=("airport_code", "last"),
                                               n_near=("n_near", "min"), regs=("reg", lambda s: ", ".join(sorted(set(s))))).reset_index()
        enough = before["day"].nunique() >= 14 if len(before) else False   # "first time" needs some history
        g["first_time"] = [enough and (t, c) not in prev for t, c in zip(g["ticker"], g["code"])]
        g["week"] = g["last"] >= wk
        g = g.sort_values(["trips", "week", "first_time", "n_near", "last"], ascending=[False, False, False, True, False])
        rep = g[g["trips"] >= 2]
        for r in rep.head(8).itertuples(index=False):
            L.append(f"- Repeat visits: {r.company} ({r.ticker}) jet landed near {r.target_name} ({r.target}) HQ "
                     f"on {r.trips} different days in {int(cfg.get('report_days', 30))} days")
        for r in g[(g["trips"] == 1) & g["week"] & g["first_time"]].head(8).itertuples(index=False):
            L.append(f"- First visit: {r.company} ({r.ticker}) jet landed near {r.target_name} ({r.target}) HQ on {r.last}")
        L.append("")
        L.append("| Jet owner | Landed near HQ of | Days visited | Last landing | Airport | First time there? | Other HQs nearby | Planes |")
        L.append("|---|---|---|---|---|---|---|---|")
        for r in g.head(30).itertuples(index=False):
            L.append(f"| {r.company} ({r.ticker}) | {r.target_name} ({r.target}) | {r.trips} | {r.last} | {r.airport} | "
                     f"{('yes' if r.first_time else 'no') if enough else 'too early to tell'} | {r.n_near - 1} | {r.regs} |")

    # your watchlist
    wl = watch_tickers() | {x["ticker"] for x in cfg.get("extra_companies") or []}
    L.append("\n## Your names\n")
    lines = []
    for t in sorted(wl):
        name = by_t.get(t, {}).get("name", t)
        own = W[W["ticker"] == t]
        inb = V[V["target"] == t] if not V.empty else pd.DataFrame()
        bits = []
        if len(own):
            dests = Counter(x for x in own["arr_city"] if x)
            bits.append(f"its own jets made {len(own)} flights (top stops: {', '.join(f'{k} {v}' for k, v in dests.most_common(4))})")
        if len(inb):
            bits.append("visitors: " + ", ".join(sorted(set(f"{a} ({b})" for a, b in zip(inb["company"], inb["ticker"])))))
        if bits:
            lines.append(f"- {name} ({t}): " + "; ".join(bits))
    L += lines or ["No company jets owned by or visiting your watchlist names this period (many smaller companies "
                   "own no jet or fly charter, which this can't see)."]

    # activity jumps
    L.append("\n## Flying much more than usual\n")
    span = (dt.date.fromisoformat(last) - dt.date.fromisoformat(min(H["day"]))).days + 1
    if span < 35:
        L.append(f"Needs 5+ weeks of history to compare (have {span} days).")
    else:
        recent = H[H["day"] >= wk].groupby("ticker").size()
        base = H[(H["day"] < wk) & (H["day"] >= (dt.date.fromisoformat(wk) - dt.timedelta(days=56)).isoformat())]
        base_wk = base.groupby("ticker").size() / (min(56, span - 7) / 7)
        jumps = []
        for t, n in recent.items():
            b = base_wk.get(t, 0)
            if n >= 6 and n >= 2.5 * max(b, 1):
                jumps.append((n / max(b, 1), t, n, b))
        for ratio, t, n, b in sorted(jumps, reverse=True)[:10]:
            L.append(f"- Activity jump: {by_t.get(t, {}).get('name', t)} ({t}) flew {n} flights last 7 days vs about {b:.1f} a week before")
        if not jumps:
            L.append("No company is flying 2.5x+ its normal pace this week.")

    L.append("\n## Trips abroad (last 7 days)\n")
    ab = [r for r in abroad if r.day >= wk]
    if ab:
        L.append("| Day | Jet owner | Landed at | Country |")
        L.append("|---|---|---|---|")
        for r in sorted(ab, key=lambda r: r.day, reverse=True)[:20]:
            L.append(f"| {r.day} | {r.company} ({r.ticker}) | {r.arr_name}, {r.arr_city} | {r.arr_country} |")
    else:
        L.append("None seen (coverage over oceans is thin, so long trips can show as 'signal lost').")

    L.append("\n## Busy business hubs (could be any of many companies)\n")
    if hubs:
        L.append("Landings near 4+ headquarters (New York, Chicago, Bay Area...): bankers, lawyers, investors, "
                 "or the target. Only meaningful when a company that rarely goes there suddenly does.")
        top = Counter()
        for (t, city, n), k in hubs.items():
            top[(t, city, n)] += k
        for (t, city, n), k in top.most_common(10):
            L.append(f"- {by_t.get(t, {}).get('name', t)} ({t}): {k} landings near {city} ({n} HQs nearby)")
    else:
        L.append("None.")

    L.append("\n## Fleet followed\n")
    fl = H[H["day"] >= lo].groupby(["ticker", "company"]).agg(planes=("hex", "nunique"), flights=("day", "size")).reset_index()
    fl = fl.sort_values("flights", ascending=False)
    L.append(f"{len(fl)} companies with a jet seen flying this period. Busiest: " +
             ", ".join(f"{r.company} ({r.planes} planes, {r.flights} flights)" for r in fl.head(12).itertuples(index=False)))
    L.append("\nFull flight log: `data/jets/flights/`. Owner names matched to each ticker: `data/jets/owners_seen.csv` "
             "(spot a wrong match? add the word to skip_owner_words in jets.yaml).")
    return L


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=0, help="fetch up to this many missing days (default: jets.yaml max_days_per_run)")
    ap.add_argument("--report-only", action="store_true")
    a = ap.parse_args()
    cfg = load_cfg()
    os.makedirs(OUT, exist_ok=True)
    log = []
    comps = companies(cfg, log)
    pd.DataFrame([{"ticker": c["ticker"], "company": c["name"], "hq": c["hq_city"],
                   "lat": c["hq"][0] if c["hq"] else "", "lon": c["hq"][1] if c["hq"] else "",
                   "skipped_industry": c["skip"], "owner_name_keys": "; ".join(sorted(c["keys"]))} for c in comps]
                 ).to_csv(f"{OUT}/companies.csv", index=False)
    new_days = []
    if not a.report_only:
        match = Matcher(comps, cfg.get("skip_owner_words") or [])
        airports = Airports()
        fleet = faa_fleet(comps, cfg, log)
        have = done_days()
        n = a.days or int(cfg.get("max_days_per_run", 4))
        # the archive for a day appears about a day later; look back far enough to catch up
        cands = [common.today() - dt.timedelta(days=k) for k in range(1, max(n, 4) + 8)]
        todo = [d for d in cands if d.isoformat() not in have][:n]
        for day in sorted(todo):
            try:
                tag, urls, size = find_release(day, log)
                if not urls:
                    log.append({"step": f"archive {day}", "ok": True, "note": "not published yet; will try next run"})
                    continue
                print(f"{day}: {tag}, {len(urls)} parts, {size / 1e9:.1f} GB", flush=True)
                keep, owners = scan_day(urls, match, log, day, [t.upper() for t in cfg.get('skip_types') or []], fleet,
                                        [x.upper() for x in cfg.get('skip_reg_suffixes') or []])
                rows = day_rows(day, keep, airports)
                save_day(day, rows, owners)
                new_days.append(day)
                print(f"{day}: {len(keep)} company planes, {len(rows)} flights", flush=True)
            except Exception as e:
                log.append({"step": f"archive {day}", "ok": False, "note": str(e)[:200]})
    L = report(cfg, comps, log, new_days)
    bad = [x for x in log if not x["ok"]]
    L.append("\n## Run status\n")
    L.append(f"{len(log) - len(bad)} steps worked, {len(bad)} failed." + "".join(f"\n- {b['step']}: {b['note']}" for b in bad)
             + "".join(f"\n- {x['step']}: {x['note']}" for x in log if x["ok"]))
    L.append("\nSources: adsb.lol open flight archive (github.com/adsblol, ODbL 1.0); owner names from the FAA "
             "registry as carried in that archive; S&P 500 list + HQ cities (github.com/datasets); airports "
             "(OurAirports); SEC company names. Caveats: executives also fly charter and fractional jets "
             "(invisible here), many companies own jets through trusts, and a trip can be a customer, a "
             "board seat, a banker, or a vacation.")
    md = "\n".join(L) + "\n"
    with open(f"{OUT}/LATEST.md", "w") as f:
        f.write(md)
    print(md)
    if bad and not new_days and not a.report_only and not any("not published" in x["note"] for x in log):
        sys.exit(1)


if __name__ == "__main__":
    main()
