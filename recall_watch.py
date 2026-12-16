"""
recall_watch.py: weekly tracker of product recalls and safety probes, matched to listed tickers.

What it does, in plain English:
  1. Downloads every US product recall from five free government feeds (no keys needed):
       CPSC   consumer products (toys, power banks, furniture, appliances)
       NHTSA  cars, trucks, tires and car seats, PLUS NHTSA's defect investigations ("probes"),
              which come BEFORE a recall: a probe that escalates to an Engineering Analysis
              usually ends in one
       USDA   meat, poultry and egg recalls (FSIS)
       FDA    food, drug and medical device recalls (the weekly enforcement report)
       FDA    company recall press releases (days or weeks before the enforcement report)
  2. Matches each recalling company to a listed ticker (SEC ticker list + the brand list in
     recalls.yaml: Coleman -> Newell, Jennie-O -> Hormel, Forest River -> Berkshire...).
  3. For each listed company, asks: how serious (Class I, deaths, do-not-drive, fire)? How big
     (units, pounds)? Is it a REPEAT (the first fix didn't work)? Is a safety probe open? What
     might it cost (rough guess, labelled) as a share of yearly EBITDA? And has the stock reacted
     yet (move vs the S&P 500 since the recall)?
  4. Also: which big retailers keep selling recalled products (Amazon, Temu, Walmart...), and
     what is going wrong across the economy (Listeria, lithium batteries, air bags) vs a year ago.
  5. Writes data/recalls/LATEST.md (+ the "Why it matters" box from why.yaml),
     data/recalls/recalls.csv (2 years, first_seen) and data/recalls/probes.csv.

Free, no keys (OPENFDA_API_KEY is used if set, for higher limits). Guide: RECALLS.md.
"""
import datetime as dt
import html
import io
import os
import re
import sys
import zipfile

import pandas as pd
import requests
import yaml

from altdata import common
from warn_watch import Matcher, sec_tickers, watchlist_tickers

OUT = "data/recalls"
TODAY = pd.Timestamp(common.today())
BROWSER_UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
COLS = ["agency", "id", "date", "firm", "other_firms", "product", "reason", "severity", "serious",
        "units", "units_text", "harm", "flags", "component", "price_hi", "retailers", "link"]


def load():
    with open("recalls.yaml") as f:
        cfg = yaml.safe_load(f)
    for k in ("aliases", "not_public", "keywords", "retailers", "cost"):
        cfg.setdefault(k, {})
    # The WARN tracker's brand list helps too (Whole Foods -> AMZN etc.); ours wins on conflicts.
    try:
        with open("warn.yaml") as f:
            w = yaml.safe_load(f) or {}
        cfg["aliases"] = {**(w.get("aliases") or {}), **cfg["aliases"]}
        cfg["not_public"] = list(cfg["not_public"]) + list(w.get("not_public") or [])
    except Exception:
        pass
    return cfg


# ---------------------------------------------------------------- small helpers

WORDNUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
           "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "a": 1, "an": 1}


def parse_units(text):
    """'About 101,270' -> 101270; 'about 1.2 million' -> 1200000; '1763 cups' -> 1763."""
    s = str(text or "").lower().replace(",", "")
    m = re.search(r"(\d+(?:\.\d+)?)\s*(million|thousand|billion)?", s)
    if not m:
        return float("nan")
    v = float(m.group(1)) * {"million": 1e6, "thousand": 1e3, "billion": 1e9}.get(m.group(2) or "", 1)
    return v


def harm_from(text):
    """Deaths / injuries / incidents mentioned in a recall's injury text."""
    s = str(text or "").lower()
    out = []
    if re.search(r"\bdeaths?\b|\bdied\b|(?<!non-)(?<!non)\bfatal", s) and not re.search(r"no (reports of )?(injuries or )?deaths", s):
        m = re.search(r"(\d+|" + "|".join(WORDNUM) + r")\s+(?:\w+\s+){0,3}deaths?", s)
        n = (int(m.group(1)) if m.group(1).isdigit() else WORDNUM.get(m.group(1), 1)) if m else 1
        out.append(f"{n} death{'s' if n != 1 else ''}")
    m = re.search(r"(\d[\d,]*|" + "|".join(WORDNUM) + r")\s+(?:[\w/-]+\s+){0,6}injur", s)
    if m:
        g = m.group(1).replace(",", "")
        n = int(g) if g.isdigit() else WORDNUM.get(g, 1)
        out.append(f"{n} injur{'ies' if n != 1 else 'y'}")
    m = re.search(r"(?:over |more than )?(\d[\d,]*|" + "|".join(WORDNUM) + r")\s+(?:\w+\s+){0,1}(?:reports|incidents|complaints)", s)
    if m:
        g = m.group(1).replace(",", "")
        n = int(g) if g.isdigit() else WORDNUM.get(g, 1)
        out.append(f"{n} incident reports")
    return "; ".join(out)


def _n_injuries(harm):
    m = re.search(r"(\d+) injur", harm or "")
    return int(m.group(1)) if m else 0


def clean_firm(name):
    s = re.sub(r"\s+", " ", str(name or "")).strip()
    s = re.sub(r",? of [A-Z][\w .'-]+,? [A-Z][\w .'-]+$", "", s)       # ", of Roanoke, Texas"
    s = re.sub(r"^(sold online at|sold exclusively at|sold at)[: ]*", "", s, flags=re.I)
    return s.strip(" ,.")


def firm_from_title(title):
    """'Alliance Sports Group Recalls HALO Power Banks...' -> 'Alliance Sports Group'."""
    m = re.match(r"^(.*?)\s+(?:Voluntarily |Expands |Issues |Announces |Initiates )?(?:Nationwide )?"
                 r"(?:Recalls?|Recalling|Recall of)\b", str(title or ""), flags=re.I)
    return clean_firm(m.group(1)) if m else ""


def http(url, params=None, browser=False, timeout=90, tries=3):
    h = {"User-Agent": BROWSER_UA if browser else common.user_agent(), "Accept": "*/*"}
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, params=params, headers=h, timeout=timeout)
            if r.status_code == 200:
                return r
            last = f"HTTP {r.status_code}: {r.text[:120]}"
            if r.status_code in (400, 401, 403, 404):
                break
        except Exception as e:
            last = str(e)[:150]
    raise RuntimeError(last)


# ---------------------------------------------------------------- 1. the five feeds

def cpsc(since, log):
    r = http("https://www.saferproducts.gov/RestWebServices/Recall",
             {"format": "json", "RecallDateStart": since.strftime("%Y-%m-%d")}, timeout=180)
    rows = []
    for j in r.json():
        prods = j.get("Products") or []
        units_txt = "; ".join(str(p.get("NumberOfUnits") or "") for p in prods if p.get("NumberOfUnits"))
        others = [clean_firm(x.get("Name")) for k in ("Manufacturers", "Importers", "Distributors")
                  for x in (j.get(k) or []) if x.get("Name")]
        # when there is no importer, CPSC often puts the seller itself in the Retailers list
        others += [clean_firm(x.get("Name")) for x in (j.get("Retailers") or [])
                   if x.get("Name") and not re.match(r"\s*sold", x["Name"], re.I)]
        sold = " ".join(str(x.get("Name") or "") for x in (j.get("Retailers") or []))
        prices = [float(p.replace(",", "")) for p in re.findall(r"\$\s?([\d,]+(?:\.\d+)?)", sold)]
        injuries = " ".join(str(x.get("Name") or "") for x in (j.get("Injuries") or []))
        hazards = " ".join(str(x.get("Name") or "") for x in (j.get("Hazards") or []))
        harm = harm_from(injuries)
        units = sum(parse_units(u) for u in units_txt.split(";") if u.strip()) if units_txt else float("nan")
        rows.append({
            "agency": "CPSC", "id": f"CPSC-{j.get('RecallNumber')}", "date": str(j.get("RecallDate"))[:10],
            "firm": firm_from_title(j.get("Title")) or (others[0] if others else ""),
            "other_firms": "; ".join(dict.fromkeys(o for o in others if o)),
            "product": "; ".join(p.get("Name") or "" for p in prods)[:200],
            "reason": hazards[:300], "severity": "Death reported" if "death" in harm else "",
            "serious": bool("death" in harm or _n_injuries(harm) >= 10 or units >= 1e6),
            "units": units,
            "units_text": units_txt[:80], "harm": harm,
            "flags": "", "component": "", "price_hi": max(prices) if prices else float("nan"),
            "retailers": sold[:300], "link": j.get("URL") or ""})
    log.append({"step": "CPSC consumer recalls", "ok": True, "note": f"{len(rows):,} recalls since {since.date()}"})
    return rows


NHTSA_COLS = ["report_received_date", "nhtsa_id", "manufacturer", "subject", "component", "recall_type",
              "potentially_affected", "defect_summary", "consequence_summary", "corrective_action",
              "fire_risk_when_parked", "do_not_drive", "completion_rate"]


def nhtsa(since, log):
    # The JSON endpoint is flaky (503s); the CSV one is the same data and has been reliable.
    r = http("https://data.transportation.gov/resource/6axg-epim.csv",
             {"$where": f"report_received_date >= '{since.strftime('%Y-%m-%d')}T00:00:00'",
              "$order": "report_received_date DESC", "$limit": 50000}, timeout=180)
    df = pd.read_csv(io.StringIO(r.text), dtype=str).fillna("")
    rows = []
    for x in df.to_dict("records"):
        txt = f"{x.get('defect_summary', '')} {x.get('corrective_action', '')}"
        flags = []
        if str(x.get("do_not_drive", "")).lower().startswith("y"):
            flags.append("Do not drive")
        if str(x.get("fire_risk_when_parked", "")).lower().startswith("y"):
            flags.append("Park outside (fire risk)")
        if re.search(r"remedy (?:for this recall )?is (?:currently )?(?:under development|not (?:yet )?available)|"
                     r"once the remedy is available", x.get("corrective_action", ""), re.I):
            flags.append("No fix yet")
        if re.search(r"over[- ]the[- ]air|\bOTA\b", x.get("corrective_action", ""), re.I):
            flags.append("Over-the-air fix")
        prior = {p.replace("-", "") for p in re.findall(r"\b(\d{2}V-?\d{3})(?:-?\d{3})?\b", txt)} - {x["nhtsa_id"][:6]}
        if prior or re.search(r"previously (?:been )?recalled|recall remedy|remedied under|prior recall|"
                              r"second recall|again recall", txt, re.I):
            flags.append("Repeat recall" + (f" (after {', '.join(sorted(prior)[:2])})" if prior else ""))
        rows.append({
            "agency": "NHTSA", "id": f"NHTSA-{x['nhtsa_id']}", "date": x["report_received_date"][:10],
            "firm": x.get("manufacturer", ""), "other_firms": "", "product": x.get("subject", "")[:200],
            "reason": x.get("consequence_summary", "")[:300], "severity": x.get("recall_type", ""),
            "serious": bool(flags and any(f.startswith(("Do not", "Park")) for f in flags)),
            "units": parse_units(x.get("potentially_affected")), "units_text": x.get("potentially_affected", ""),
            "harm": "", "flags": "; ".join(flags), "component": x.get("component", "")[:120],
            "price_hi": float("nan"), "retailers": "",
            "link": f"https://www.nhtsa.gov/recalls?nhtsaId={x['nhtsa_id']}"})
    log.append({"step": "NHTSA vehicle recalls", "ok": True, "note": f"{len(rows):,} recalls since {since.date()}"})
    return rows


INV_COLS = ["action", "make", "model", "year", "component", "mfr", "opened", "closed", "campaign", "subject", "summary"]
INV_KIND = {"PE": "Preliminary evaluation", "EA": "Engineering analysis (escalated)", "RQ": "Recall query (was the fix enough?)",
            "DP": "Defect petition", "AQ": "Audit query", "RP": "Recall petition"}


def nhtsa_probes(since, log):
    r = http("https://static.nhtsa.gov/odi/ffdd/inv/FLAT_INV.zip", timeout=240)
    z = zipfile.ZipFile(io.BytesIO(r.content))
    name = [n for n in z.namelist() if n.lower().endswith(".txt")][0]
    df = pd.read_csv(z.open(name), sep="\t", header=None, names=INV_COLS, dtype=str, quoting=3,
                     encoding="latin1", on_bad_lines="skip").fillna("")
    df["opened_d"] = pd.to_datetime(df["opened"], format="%Y%m%d", errors="coerce")
    df["closed_d"] = pd.to_datetime(df["closed"], format="%Y%m%d", errors="coerce")
    df = df[(df["opened_d"] >= since) | (df["closed_d"] >= since) | (df["closed"].str.strip() == "")]
    df = df[df["opened_d"] >= since - pd.Timedelta(days=1500)]
    g = df.groupby("action").agg(
        mfr=("mfr", lambda s: "; ".join(dict.fromkeys(v.strip() for v in s if v.strip()))),
        make=("make", lambda s: ", ".join(dict.fromkeys(v.strip() for v in s if v.strip()))[:80]),
        models=("model", lambda s: ", ".join(dict.fromkeys(v.strip() for v in s if v.strip()))[:100]),
        component=("component", "first"), opened=("opened_d", "min"), closed=("closed_d", "max"),
        campaign=("campaign", lambda s: ", ".join(dict.fromkeys(v.strip() for v in s if v.strip()))),
        subject=("subject", "first"), summary=("summary", "first"), units=("summary", "first")).reset_index()
    g["kind"] = g["action"].str[:2].map(INV_KIND).fillna(g["action"].str[:2])
    g["units"] = g["summary"].map(lambda s: parse_units(m.group(1)) if (m := re.search(
        r"(?:population|vehicles?)[^.]{0,40}?(?:of|approximately|estimated)\s+([\d,]+)", s, re.I)) else float("nan"))
    g["open"] = g["closed"].isna()
    log.append({"step": "NHTSA defect probes", "ok": True, "note": f"{len(g):,} probes opened/closed/open since {since.date()}"})
    return g


def fda(since, log):
    key = os.environ.get("OPENFDA_API_KEY", "").strip()
    rows, notes = [], []
    a, b = since.strftime("%Y%m%d"), (TODAY + pd.Timedelta(days=1)).strftime("%Y%m%d")
    for kind in ("food", "drug", "device"):
        got, skip, total = [], 0, None
        try:
            while total is None or skip < min(total, 25000):
                url = (f"https://api.fda.gov/{kind}/enforcement.json?search=report_date:[{a}+TO+{b}]"
                       f"&limit=1000&skip={skip}" + (f"&api_key={key}" if key else ""))
                j = http(url, timeout=120).json()
                total = j["meta"]["results"]["total"]
                got += j["results"]
                skip += 1000
            notes.append(f"{kind} {len(got):,}")
        except Exception as e:
            notes.append(f"{kind} FAILED ({str(e)[:90]}{'; add the free OPENFDA_API_KEY secret' if not key and '403' in str(e) else ''})")
        # One row per recall event (an event can cover dozens of product codes)
        ev = {}
        for x in got:
            k = (x.get("event_id") or x.get("recall_number"), kind)
            e = ev.setdefault(k, {"x": x, "n": 0, "cls": set(), "qty": []})
            e["n"] += 1
            e["cls"].add(x.get("classification", ""))
            if x.get("product_quantity"):
                e["qty"].append(x["product_quantity"])
        for (eid, _), e in ev.items():
            x = e["x"]
            worst = "Class I" if "Class I" in e["cls"] else ("Class II" if "Class II" in e["cls"] else "Class III")
            d = x.get("report_date", "")
            rows.append({
                "agency": f"FDA {kind}", "id": f"FDA-{kind}-{eid}", "date": f"{d[:4]}-{d[4:6]}-{d[6:8]}",
                "firm": x.get("recalling_firm", ""), "other_firms": "",
                "product": (x.get("product_description", "")[:170] + (f" (+{e['n'] - 1} more products)" if e["n"] > 1 else "")),
                "reason": x.get("reason_for_recall", "")[:300], "severity": worst, "serious": worst == "Class I",
                "units": sum(parse_units(q) for q in e["qty"]) if e["qty"] else float("nan"),
                "units_text": "; ".join(e["qty"])[:80], "harm": "",
                "flags": "Nationwide" if re.search(r"nationwide|worldwide", x.get("distribution_pattern", ""), re.I) else "",
                "component": "", "price_hi": float("nan"), "retailers": "",
                "link": f"https://www.accessdata.fda.gov/scripts/ires/index.cfm?Event={eid}"})
    ok = not all("FAILED" in n for n in notes)
    log.append({"step": "FDA enforcement report (food/drug/device)", "ok": ok, "note": ", ".join(notes)})
    return rows


def fda_press(log):
    r = http("https://www.fda.gov/about-fda/contact-fda/stay-informed/rss-feeds/recalls/rss.xml", browser=True)
    rows = []
    for item in re.findall(r"<item>(.*?)</item>", r.text, re.S):
        get = lambda t: html.unescape(re.sub(r"<[^>]+>", " ", (re.search(fr"<{t}>(.*?)</{t}>", item, re.S) or [None, ""])[1])).strip()
        title, link, desc, pub = get("title"), get("link"), get("description"), get("pubDate")
        try:
            date = pd.to_datetime(pub[:16], format="%a, %d %b %Y").strftime("%Y-%m-%d")
        except Exception:
            date = TODAY.strftime("%Y-%m-%d")
        firm = firm_from_title(title)
        m = re.search(r"\b(?:Inc|LLC|Corp|Corporation|Company|Co|Ltd)\b\.?", desc)
        lead = re.split(r"\bis (?:voluntarily )?recalling|\bannounced\b|\bannounces\b|\bhas initiated\b", desc)[0]
        lead = re.sub(r"^.*?(?:\d{4}|RELEASE)\s*[–—-]+\s*(?:[A-Z][\w .]+,\s*[A-Z][\w .]+\s*[–—-]+\s*)?", "", lead)
        other = clean_firm(lead) if m and len(lead) < 120 else ""
        rows.append({
            "agency": "FDA press", "id": f"FDAPR-{link.rstrip('/').split('/')[-1][:80]}", "date": date,
            "firm": firm, "other_firms": other if other.lower() != firm.lower() else "", "product": title[:200],
            "reason": re.sub(r"^.*?(?:RELEASE|\d{4})\s*[–—-]+\s*(?:[^,–—-]{0,40},\s*[A-Z]{2,}[^,–—-]{0,20}\s*[–—-]*\s*)?", "", desc, count=1)[:300],
            "severity": "Company announcement",
            "serious": bool(re.search(r"listeria|salmonella|e\. ?coli|botulism|death|serious injur|life-threatening", desc, re.I)),
            "units": float("nan"), "units_text": "", "harm": harm_from(desc), "flags": "", "component": "",
            "price_hi": float("nan"), "retailers": "", "link": link})
    log.append({"step": "FDA company recall announcements", "ok": True, "note": f"{len(rows)} in the feed"})
    return rows


def fsis(since, log):
    r = http("https://www.fsis.usda.gov/fsis/api/recall/v/1", browser=True, timeout=180)
    rows = []
    for j in r.json():
        d = str(j.get("field_recall_date") or "")[:10]
        if not d or d < since.strftime("%Y-%m-%d"):
            continue
        summ = html.unescape(re.sub(r"<[^>]+>", " ", str(j.get("field_summary") or "")))
        m = re.search(r"approximately ([\d,\.]+\s*(?:million)?) pounds", summ, re.I)
        risk = str(j.get("field_risk_level") or j.get("field_recall_classification") or "")
        outbreak = str(j.get("field_related_to_outbreak", "")).lower() == "true"
        est = j.get("field_establishment") or []
        rows.append({
            "agency": "USDA", "id": f"USDA-{j.get('field_recall_number') or j.get('field_title', '')[:60]}", "date": d,
            "firm": clean_firm(est[0] if est else ""), "other_firms": "; ".join(clean_firm(e) for e in est[1:]),
            "product": str(j.get("field_title") or "")[:200],
            "reason": ", ".join(j.get("field_recall_reason") or [])[:300], "severity": risk,
            "serious": bool(re.search(r"high|class i\b", risk, re.I)) or outbreak,
            "units": parse_units(m.group(1)) if m else float("nan"), "units_text": (m.group(1) + " lb") if m else "",
            "harm": harm_from(summ), "flags": "Linked to an outbreak" if outbreak else "", "component": "",
            "price_hi": float("nan"), "retailers": "", "link": str(j.get("field_recall_url") or "").replace("http://", "https://")})
    log.append({"step": "USDA meat/poultry recalls", "ok": True, "note": f"{len(rows):,} since {since.date()}"})
    return rows


# ---------------------------------------------------------------- 2. cost guess and stock reaction

EXPENSIVE = re.compile(r"ENGINE|POWER TRAIN|TRANSMISSION|BATTERY|FUEL SYSTEM|STRUCTURE|FRAME|HYBRID PROPULSION", re.I)
MID = re.compile(r"AIR BAG|STEERING|SUSPENSION|BRAKE|SEAT|WHEELS|SEAT BELT", re.I)


def cost_guess(r, c):
    """Rough dollar cost of one recall. Labelled as a guess in the report."""
    u = r["units"]
    if u != u or not u:
        return float("nan")
    if r["agency"] == "NHTSA":
        if "Over-the-air" in r["flags"]:
            per = c.get("vehicle_ota", 10)
        elif str(r["severity"]).lower() != "vehicle":
            per = c.get("equipment", 60)
        elif EXPENSIVE.search(r["component"]):
            per = c.get("vehicle_expensive", 1500)
        elif MID.search(r["component"]):
            per = c.get("vehicle_mid", 500)
        else:
            per = c.get("vehicle_default", 300)
        return u * per
    if r["agency"] == "CPSC":
        price = r["price_hi"] if r["price_hi"] == r["price_hi"] else c.get("consumer_default_price", 40)
        return u * price * c.get("consumer_response_rate", 0.3)
    if r["agency"] == "USDA":
        return u * c.get("food_per_pound", 6)
    return float("nan")


def company_facts(tickers):
    """EBITDA and market cap from Yahoo Finance (free). Missing -> NaN."""
    out = {}
    try:
        import yfinance as yf
    except Exception:
        return out
    for t in tickers:
        try:
            i = yf.Ticker(t.replace(".", "-") if not t.endswith(".KS") else t).info
            out[t] = {"ebitda": float(i.get("ebitda") or "nan"), "mcap": float(i.get("marketCap") or "nan")}
        except Exception:
            out[t] = {"ebitda": float("nan"), "mcap": float("nan")}
    return out


def stock_moves(starts):
    """Stock move since the day before the recall, minus the S&P 500 (SPY) over the same days."""
    out = {}
    if not starts:
        return out
    try:
        import yfinance as yf
        syms = sorted({t.replace(".", "-") if not t.endswith(".KS") else t for t in starts} | {"SPY"})
        px = yf.download(syms, period="1y", auto_adjust=True, progress=False, threads=True)["Close"]
        if isinstance(px, pd.Series):
            px = px.to_frame()
        for t, d in starts.items():
            s = t.replace(".", "-") if not t.endswith(".KS") else t
            if s not in px:
                continue
            p, spy = px[s].dropna(), px["SPY"].dropna()
            before = p[p.index < pd.Timestamp(d)]
            sb = spy[spy.index < pd.Timestamp(d)]
            if before.empty or sb.empty or p.empty:
                continue
            raw = p.iloc[-1] / before.iloc[-1] - 1
            out[t] = (raw, raw - (spy.iloc[-1] / sb.iloc[-1] - 1))
    except Exception as e:
        print("::warning::stock moves failed:", e)
    return out


# ---------------------------------------------------------------- 3. trends

HAZARDS = [
    ("Listeria", r"listeria"), ("Salmonella", r"salmonella"), ("E. coli", r"e\.? ?coli|stec"),
    ("Undeclared allergen", r"undeclared|allergen|milk|peanut|soy|wheat|egg\b|tree nut|sesame"),
    ("Foreign material (metal, plastic, glass)", r"foreign|metal|plastic|glass|rubber|extraneous"),
    ("Lithium battery fire", r"lithium|battery|batteries"), ("Fire / burn", r"fire|burn|overheat|ignit"),
    ("Drowning / suffocation / strangulation", r"drown|suffocat|strangl|entrap"),
    ("Sterility / contamination (drugs, devices)", r"steril|contaminat|microbial|particulate|cgmp|bacteria"),
    ("Software / electronics", r"software|firmware|electronic|camera|display|instrument panel"),
    ("Air bags / seat belts", r"air ?bag|seat ?belt|restraint"), ("Brakes / steering", r"brake|steering"),
    ("Mislabeled / wrong dose", r"label|mislabel|potency|dose|strength|subpotent|superpotent"),
]


def bucket(text):
    return [n for n, rx in HAZARDS if re.search(rx, str(text), re.I)] or ["Other"]


# ---------------------------------------------------------------- 4. the report

def fmt_n(x, unit=""):
    if x != x or x is None:
        return ""
    if abs(x) >= 1e9:
        return f"{unit}{x / 1e9:.1f}B"
    if abs(x) >= 1e6:
        return f"{unit}{x / 1e6:.1f}M"
    if abs(x) >= 1e4:
        return f"{unit}{x / 1e3:.0f}K"
    return f"{unit}{x:,.0f}"


def pct(x):
    return "" if x != x or x is None else f"{x * 100:+.1f}%"


def cell(s, n=90):
    s = re.sub(r"\s+", " ", str(s or "")).replace("|", "/").strip()
    return s if len(s) <= n else s[:n - 1].rstrip() + "…"


def main():
    cfg = load()
    os.makedirs(OUT, exist_ok=True)
    log = []
    keep = int(cfg.get("keep_days", 760))
    since = TODAY - pd.Timedelta(days=keep)
    today_s = TODAY.strftime("%Y-%m-%d")

    rows = []
    for name, fn in [("CPSC", lambda: cpsc(since, log)), ("NHTSA", lambda: nhtsa(since, log)),
                     ("FDA", lambda: fda(since, log)), ("FDA press", lambda: fda_press(log)),
                     ("USDA", lambda: fsis(since, log))]:
        try:
            got = fn()
            rows += got
            print(f"{name}: {len(got):,} rows", flush=True)
        except Exception as e:
            log.append({"step": name, "ok": False, "note": str(e)[:200]})
            print(f"::warning::{name} failed: {e}", flush=True)
    try:
        probes = nhtsa_probes(since, log)
    except Exception as e:
        probes = pd.DataFrame()
        log.append({"step": "NHTSA defect probes", "ok": False, "note": str(e)[:200]})

    # --- merge with saved history (first_seen = the run that first saw a recall)
    path = f"{OUT}/recalls.csv"
    old = pd.read_csv(path, dtype=str).fillna("") if os.path.exists(path) else pd.DataFrame(columns=COLS + ["first_seen"])
    new = pd.DataFrame(rows, columns=COLS)
    if new.empty and old.empty:
        open(f"{OUT}/LATEST.md", "w").write(f"# Product recalls and safety: {today_s}\n\nNo feed could be downloaded.\n\n## Run status\n\n" +
                                            "\n".join(f"- {l['step']}: {l['note']}" for l in log) + "\n")
        sys.exit(1)
    seen = dict(zip(old["id"], old["first_seen"])) if len(old) else {}
    new["first_seen"] = new["id"].map(seen).fillna(today_s)
    # keep old rows for feeds that failed this run (and FDA press items that fell out of the RSS)
    all_ = pd.concat([new.astype(str), old[~old["id"].isin(set(new["id"]))].astype(str)], ignore_index=True)
    all_ = all_.replace({"nan": ""}).drop_duplicates("id")
    all_ = all_[all_["date"] >= since.strftime("%Y-%m-%d")].sort_values(["date", "agency"], ascending=[False, True])
    all_.to_csv(path, index=False)

    df = all_.copy()
    for c in ("units", "price_hi"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["serious"] = df["serious"].astype(str).str.lower().eq("true")
    df["d"] = pd.to_datetime(df["date"], errors="coerce")

    # --- match firms to listed tickers
    sec = sec_tickers(log)
    match = Matcher(sec, cfg)
    wl = set(watchlist_tickers())
    focus = wl | {str(t).upper() for t in cfg.get("focus", [])}

    def tick(r):
        for nm in [r["firm"]] + [x for x in str(r["other_firms"]).split(";") if x.strip()]:
            nm = re.sub(r"^the\s+", "", nm.strip(), flags=re.I)
            m = match.match(nm) if nm else None
            if m and m[0] != "PRIVATE":
                return pd.Series([m[0], m[1], m[3]])
            if m and m[0] == "PRIVATE":
                return pd.Series(["", "", "private"])
        return pd.Series(["", "", ""])

    df[["ticker", "company", "how"]] = df.apply(tick, axis=1)
    df["cost"] = df.apply(lambda r: cost_guess(r, cfg["cost"]), axis=1)
    kw = []
    for r in df.itertuples():
        hay = f"{r.firm} {r.other_firms} {r.product} {r.reason}"
        kw.append(", ".join(t for t, words in (cfg.get("keywords") or {}).items()
                            if any(w.lower() in hay.lower() for w in words)))
    df["keyword"] = kw
    df["new"] = (df["first_seen"] == today_s) & (df["d"] >= TODAY - pd.Timedelta(days=int(cfg.get("new_days", 14))))
    df["buckets"] = df.apply(lambda r: bucket(f"{r['reason']} {r['product']} {r['component']}"), axis=1)
    pub = df[df["ticker"] != ""]
    log.append({"step": "matched to listed companies", "ok": True,
                "note": f"{pub['ticker'].nunique():,} companies, {len(pub):,} of {len(df):,} recalls"})

    # probes matched too
    if len(probes):
        def ptick(s):
            for nm in str(s).split(";"):
                m = match.match(nm.strip()) if nm.strip() else None
                if m and m[0] != "PRIVATE":
                    return m[0]
            return ""
        probes["ticker"] = probes["mfr"].map(ptick)
        pseen = {}
        if os.path.exists(f"{OUT}/probes.csv"):
            po = pd.read_csv(f"{OUT}/probes.csv", dtype=str).fillna("")
            pseen = dict(zip(po["action"], po["first_seen"]))
        probes["first_seen"] = probes["action"].map(pseen).fillna(today_s)
        out = probes.copy()
        out["opened"] = out["opened"].dt.strftime("%Y-%m-%d")
        out["closed"] = out["closed"].dt.strftime("%Y-%m-%d").fillna("")
        out.drop(columns=["summary"]).to_csv(f"{OUT}/probes.csv", index=False)

    # --- company table
    cd = int(cfg.get("company_days", 90))
    win = pub[pub["d"] >= TODAY - pd.Timedelta(days=cd)]
    ly = pub[(pub["d"] >= TODAY - pd.Timedelta(days=365 + cd)) & (pub["d"] < TODAY - pd.Timedelta(days=365))]
    ly_n = ly.groupby("ticker").size()
    open_probes = probes[probes["open"] & (probes["ticker"] != "")] if len(probes) else pd.DataFrame(columns=["ticker"])
    co = []
    for t, g in win.groupby("ticker"):
        co.append({"ticker": t, "company": g["company"].iloc[0], "n": len(g), "n_new": int(g["new"].sum()),
                   "ly": int(ly_n.get(t, 0)), "agencies": ", ".join(sorted(g["agency"].unique())),
                   "units": g["units"].sum(min_count=1), "cost": g["cost"].sum(min_count=1),
                   "serious": int(g["serious"].sum()), "repeat": int(g["flags"].str.contains("Repeat").sum()), "nofix": int(g["flags"].str.contains("No fix yet").sum()),
                   "ota_only": bool(len(g[g["agency"] == "NHTSA"]) and g[g["agency"] == "NHTSA"]["flags"].str.contains("Over-the-air").all()),
                   "deaths": int(g["harm"].str.contains("death").sum()),
                   "probes": int((open_probes["ticker"] == t).sum()),
                   "ea": int(((open_probes["ticker"] == t) & open_probes["action"].str.startswith(("EA", "RQ"))).sum()) if len(open_probes) else 0,
                   "first_new": g[g["new"]]["d"].min() if g["new"].any() else g["d"].max()})
    co = pd.DataFrame(co)
    if len(co):
        look = co[(co["n_new"] > 0) | co["ticker"].isin(focus) | (co["serious"] > 0)]["ticker"].tolist()
        facts = company_facts(look[:80])
        moves = stock_moves({r.ticker: r.first_new for r in co.itertuples() if r.ticker in set(look[:80])})
        co["ebitda"] = co["ticker"].map(lambda t: facts.get(t, {}).get("ebitda", float("nan")))
        co["cost_pct"] = co["cost"] / co["ebitda"].where(co["ebitda"] > 0)
        co["move"] = co["ticker"].map(lambda t: moves.get(t, (float("nan"),) * 2)[0])
        co["vs_spy"] = co["ticker"].map(lambda t: moves.get(t, (float("nan"),) * 2)[1])

        def signs(r):
            s = []
            if r["ticker"] in focus:
                s.append("Your name")
            if r["serious"]:
                s.append(f"Serious: {r["serious"]} (Class I / high risk / do-not-drive / death)")
            if r["deaths"]:
                s.append("Deaths reported")
            if r["repeat"]:
                s.append("Repeat recall (fix failed)")
            if r["nofix"]:
                s.append("No fix available yet")
            if r["ea"]:
                s.append("Escalated NHTSA probe open")
            elif r["probes"]:
                s.append("NHTSA probe open")
            if r["n"] >= 3 and r["n"] >= 2 * max(r["ly"], 1):
                s.append(f"Recall surge ({r["n"]} vs {r["ly"]} a year ago)")
            if r["cost_pct"] == r["cost_pct"] and r["cost_pct"] >= 0.01:
                s.append(f"Material cost: ~{r["cost_pct"] * 100:.0f}% of EBITDA (guess)")
                if r["vs_spy"] == r["vs_spy"] and r["vs_spy"] > -0.02:
                    s.append("Stock hasn't reacted")
            if r["ota_only"]:
                s.append("Over-the-air fix (cheap)")
            return "; ".join(s)
        co["signs"] = co.apply(signs, axis=1)
        co["rank"] = co["serious"] * 3 + co["n_new"] * 2 + co["repeat"] * 3 + co["ea"] * 3 + \
            co["cost_pct"].fillna(0).clip(upper=0.2) * 50 + co["ticker"].isin(focus) * 5
        co = co.sort_values(["rank", "n"], ascending=False)
        co.to_csv(f"{OUT}/companies_90d.csv", index=False)

    # ----------------------------------------------------------------- write the markdown
    new_n = int(df["new"].sum())
    L = [f"# Product recalls and safety: {today_s}", "",
         f"Every US product recall from CPSC (consumer products), NHTSA (vehicles, plus its defect probes), USDA (meat and poultry) "
         f"and FDA (food, drugs, devices, plus company announcements), matched to listed companies. {new_n} new recalls this week, "
         f"{len(df[df['d'] >= TODAY - pd.Timedelta(days=cd)]):,} in the last {cd} days. "
         f"The strongest signals: a serious or repeat recall whose cost is material and the stock hasn't moved, and an "
         f"escalated NHTSA probe (it comes before the recall).", ""]

    def co_table(rows_, title, note):
        L.append(f"\n## {title}\n\n{note}\n")
        if rows_.empty:
            L.append("None.")
            return
        L.append(f"| Ticker | Company | Recalls ({cd}d) | New this week | Year ago | Agencies | Units | Cost guess | % of EBITDA | Stock since vs S&P | Signs |")
        L.append("|---|---|---:|---:|---:|---|---:|---:|---:|---:|---|")
        for r in rows_.itertuples():
            L.append(f"| [{r.ticker}](https://finance.yahoo.com/quote/{r.ticker}) | {cell(r.company, 40)} | {r.n} | {r.n_new or ''} | {r.ly} | "
                     f"{r.agencies} | {fmt_n(r.units)} | {fmt_n(r.cost, '$')} | {'' if r.cost_pct != r.cost_pct else f'{r.cost_pct * 100:.1f}%'} | "
                     f"{pct(r.vs_spy)} | {r.signs} |")

    def rec_table(rows_, n=25):
        L.append("| Date | Agency | Firm | Ticker | What | Why | Size | Severity | Flags |")
        L.append("|---|---|---|---|---|---|---:|---|---|")
        for r in rows_.head(n).itertuples():
            size = fmt_n(r.units) if r.units == r.units else cell(r.units_text, 20)
            L.append(f"| {r.date} | {r.agency} | {cell(r.firm, 35)} | {r.ticker} | [{cell(r.product, 70)}]({r.link}) | {cell(r.reason, 80)} | "
                     f"{size} | {cell(r.severity, 20)}{' **serious**' if r.serious else ''} | {cell(' '.join(x for x in [r.flags, r.harm] if x), 50)} |")

    # 1. your names
    mine = co[co["ticker"].isin(focus)] if len(co) else pd.DataFrame()
    co_table(mine, "Your names and their peers", "Watchlist tickers + the focus list in recalls.yaml.")
    kwr = df[(df["keyword"] != "") & (df["d"] >= TODAY - pd.Timedelta(days=365))]
    L.append(f"\nKeyword hits in the last 12 months (recalls.yaml keywords, any company, public or private): {len(kwr)}\n")
    if len(kwr):
        L.append("| Date | Agency | Keyword for | Firm | What | Why | Severity |\n|---|---|---|---|---|---|---|")
        for r in kwr.head(20).itertuples():
            L.append(f"| {r.date} | {r.agency} | {r.keyword} | {cell(r.firm, 35)} | [{cell(r.product, 70)}]({r.link}) | {cell(r.reason, 80)} | {cell(r.severity, 20)} |")

    # 2. listed companies with new recalls
    co_table(co[co["n_new"] > 0].head(40) if len(co) else pd.DataFrame(), "Listed companies with new recalls this week",
             "Sorted by how much it matters. Cost guess = units x a rough cost per unit (recalls.yaml `cost`); treat it as an order of "
             "magnitude, not a number. 'Stock since vs S&P' = move since the day before the first new recall, minus SPY.")

    # 3. biggest new recalls, any company
    big = df[df["new"]].copy()
    big["score"] = big["serious"] * 1e9 + big["units"].fillna(0)
    L.append("\n## Biggest new recalls this week (all companies)\n\nSerious ones first, then by size. Private firms included: "
             "they can matter as a rival's problem, a supplier's problem or a category scare.\n")
    if len(big):
        rec_table(big.sort_values("score", ascending=False))
    else:
        L.append("None this week.")

    # 4. probes
    L.append("\n## Car safety probes (NHTSA defect investigations)\n\nA probe comes BEFORE a recall. Preliminary evaluation (PE) "
             "-> Engineering analysis (EA, escalated) -> recall request. A recall query (RQ) asks whether an earlier recall's fix "
             "worked, which can mean a second, bigger recall.\n")
    if len(probes):
        pv = probes[(probes["ticker"] != "") & (probes["open"] | (probes["opened"] >= TODAY - pd.Timedelta(days=365)))].copy()
        pv["new"] = pv["first_seen"] == today_s
        pv = pv.sort_values(["open", "opened"], ascending=[False, False])
        if len(pv):
            L.append("| Opened | Probe | Type | Maker | Ticker | Models | Component | Vehicles | Status | Ended in recall |")
            L.append("|---|---|---|---|---|---|---|---:|---|---|")
            for r in pv.head(40).itertuples():
                L.append(f"| {r.opened.date()} | {r.action} | {r.kind} | {cell(r.mfr, 30)} | {r.ticker} | {cell(r.models, 50)} | "
                         f"{cell(r.component, 40)} | {fmt_n(r.units)} | {'Open' if r.open else 'Closed ' + str(r.closed.date())} | {r.campaign} |")
            esc = int((pv["open"] & pv["action"].str.startswith("EA")).sum())
            L.append(f"\nOpen escalated probes (EA) at listed makers: {esc}. Open probes total: {int(pv['open'].sum())}.")
        else:
            L.append("No probes at listed makers.")
    else:
        L.append("Probe file could not be read this run.")

    # 5. repeat recalls
    rep = df[df["flags"].str.contains("Repeat") & (df["d"] >= TODAY - pd.Timedelta(days=180))]
    L.append("\n## Repeat recalls (the first fix didn't work)\n\nThe recall text points to an earlier recall of the same problem. "
             "These are the expensive ones: the company pays twice and owners stop trusting the fix. Last 6 months.\n")
    if len(rep):
        rec_table(rep.sort_values("units", ascending=False), 20)
    else:
        L.append("None.")

    # 6. retailers
    cp = df[df["agency"] == "CPSC"]
    L.append("\n## Retailers selling recalled products (CPSC)\n\nHow often each big retailer is named in a consumer recall's "
             "'Sold at' line. Marketplaces (Amazon, Temu, Walmart.com) carry growing legal risk: in 2024 CPSC ruled Amazon "
             "is a legally responsible distributor for third-party sellers' products.\n")
    rrows = []
    for rx, t in (cfg.get("retailers") or {}).items():
        hit = cp[cp["retailers"].str.contains(rx, case=False, regex=True, na=False)]
        a = hit[hit["d"] >= TODAY - pd.Timedelta(days=cd)]
        b = hit[(hit["d"] >= TODAY - pd.Timedelta(days=365 + cd)) & (hit["d"] < TODAY - pd.Timedelta(days=365))]
        if len(a) or len(b):
            rrows.append((rx.split("|")[0].replace("\\b", "").replace("'?", "'").replace(".?", "'"), t, len(a), len(b), a["units"].sum()))
    if rrows:
        L.append(f"| Retailer | Ticker | Recalls ({cd}d) | Same {cd}d last year | Units ({cd}d) |\n|---|---|---:|---:|---:|")
        for r in sorted(rrows, key=lambda x: -x[2]):
            L.append(f"| {r[0]} | {'' if r[1] == 'PRIVATE' else r[1]} | {r[2]} | {r[3]} | {fmt_n(r[4])} |")
    else:
        L.append("None.")

    # 7. trends
    L.append("\n## Recall trends (what is going wrong across the economy)\n\nLast 4 weeks vs the same 4 weeks a year ago.\n")
    a = df[df["d"] >= TODAY - pd.Timedelta(days=28)]
    b = df[(df["d"] >= TODAY - pd.Timedelta(days=365 + 28)) & (df["d"] < TODAY - pd.Timedelta(days=365))]
    L.append("| Agency | Recalls, last 4 weeks | Same 4 weeks last year | Serious, last 4 weeks |\n|---|---:|---:|---:|")
    for ag in sorted(df["agency"].unique()):
        L.append(f"| {ag} | {(a['agency'] == ag).sum()} | {(b['agency'] == ag).sum()} | {int(a[a['agency'] == ag]['serious'].sum())} |")
    ta = a.explode("buckets")["buckets"].value_counts()
    tb = b.explode("buckets")["buckets"].value_counts()
    L.append("\n| Hazard | Last 4 weeks | Year ago | Change |\n|---|---:|---:|---:|")
    for h, n in ta.items():
        lyv = int(tb.get(h, 0))
        L.append(f"| {h} | {n} | {lyv} | {'new' if not lyv else f'{(n / lyv - 1) * 100:+.0f}%'} |")
    tot_a, tot_b = len(a), len(b)
    if tot_b:
        L.append(f"\nAll recalls, last 4 weeks: {tot_a} vs {tot_b} a year ago ({(tot_a / tot_b - 1) * 100:+.0f}%)")

    bad = [l for l in log if not l["ok"]]
    L.append("\n## Run status\n")
    L.append(f"{len(log) - len(bad)} steps worked, {len(bad)} failed." + "".join(f"\n- {l['step']}: {l['note']}" for l in log))
    L.append("\nMatching: SEC ticker list + recalls.yaml/warn.yaml brand aliases. 'Firm' is the recalling company; for imports "
             "the CPSC importer/distributor is tried too. Fix wrong matches with aliases / not_public in recalls.yaml.")
    L.append("\nSources: CPSC SaferProducts API, NHTSA recalls (data.transportation.gov) and ODI investigations flat file, "
             "USDA FSIS recall API, openFDA enforcement reports, FDA recalls RSS; Yahoo Finance for EBITDA and prices.")
    md = "\n".join(L) + "\n"
    with open(f"{OUT}/LATEST.md", "w") as f:
        f.write(md)
    print(md)


if __name__ == "__main__":
    main()
