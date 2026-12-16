"""
permits_watch.py: the PERMIT AND CONSTRUCTION RADAR.

What it does, in plain English:
  Before a company opens a store, builds a plant or guts a building, it files paperwork with
  the government, months before the opening shows up in revenue. Every week this script:
    1. Searches the Texas TABS registry (every Texas commercial project over $50,000 must be
       registered there, with cost, new-build vs remodel, and planned start date) for each
       company and theme in permits.yaml. Texas is the biggest state for new stores, so for a
       chain this is a statewide opening pipeline, 3-9 months ahead.
    2. Searches building permits in 10+ cities and counties (free Socrata open data) for permits
       that name the company, and sorts each one into opening / remodel / closure-or-demolition.
    3. Looks the company up in the EPA facility registry (ECHO): a new site with an air, water or
       waste permit under its name = a new plant or lab. (EPA throttles GitHub, so best-effort.)
  Then it compares the last 13 weeks with the same 13 weeks a year earlier and writes
  data/permits/LATEST.md (with a "Why it matters" box from why.yaml) + CSV history.

Free, no keys, no Claude credits. Settings: permits.yaml. Guide: PERMITS.md.
Run on your own computer:  python permits_watch.py      (only the Texas part: --only tabs)
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import datetime as dt
import json
import os
import re
import sys
import time

import pandas as pd
import requests
import yaml

from altdata import common

OUT = "data/permits"
TABS = "https://www.tdlr.texas.gov"
ECHO = "https://echodata.epa.gov/echo/echo_rest_services.get_facility_info"
WORK = {9001: "New construction", 9002: "Renovation/alteration", 9003: "Addition",
        9004: "Historic preservation", 9005: "Public right of way"}
COLS = ["key", "source", "where", "ticker", "theme", "matched", "number", "name", "facility", "date",
        "start", "end", "cost", "work", "kind", "city", "state", "address", "desc", "owner", "tenant",
        "sqft", "url", "first_seen"]

# How a permit's words sort it (checked in this order). Inference from words, not a fact.
CLOSURE = re.compile(r"\b(vacant|vacate[ds]?|closing|closure|decommission\w*|wreck(?:ing)?|raze|make safe|"
                     r"remov(?:e|al) (?:of )?(?:all |existing )?(?:sign|signs|signage)\b|total demo\w*|full demo\w*|"
                     r"demo(?:lish|lition)? (?:of )?(?:the |an |entire |existing )*(?:building|structure|store|restaurant|shop|bank))", re.I)
OPENING = re.compile(r"\b(new (?:store|restaurant|shop|building|construction|location|tenant)|ground[- ]?up|"
                     r"tenant (?:improvement|build[- ]?out|finish[- ]?out|fit[- ]?out)|t\.?i\.? of|finish[- ]?out|build[- ]?out|"
                     r"fit[- ]?out|first[- ]generation|shell|drive[- ]?th(?:ru|rough)|change of (?:use|occupancy)|"
                     r"occupy|certificate of occupancy)\b", re.I)
REMODEL = re.compile(r"\b(remodel|renovat|refresh|refurb|alteration|upgrade|repair|interior alter|re-?roof|reface|demo)\w*", re.I)
SIGN = re.compile(r"\bsign(?:s|age)?\b", re.I)


def load():
    with open("permits.yaml") as f:
        return yaml.safe_load(f)


def norm(s) -> str:
    return re.sub(r"[^A-Z0-9]+", " ", str(s or "").upper()).strip()


def name_rx(name: str) -> re.Pattern:
    """'Boot Barn' -> matches BOOT BARN, BOOT-BARN and BOOTBARN, but not BOOTBARNYARD."""
    toks = norm(name).split()
    return re.compile(r"\b" + r"\s*".join(map(re.escape, toks)) + r"\b")


def matches(names, *texts) -> str | None:
    blob = " ".join(norm(t) for t in texts if t)
    for n in names:
        if name_rx(n).search(blob):
            return n
    return None


def kind_of(text: str, work: str = "") -> str:
    if CLOSURE.search(text or "") and not OPENING.search(text or ""):
        return "closure/demolition"
    if OPENING.search(text or "") or work == "New construction":
        return "opening/new build"
    if REMODEL.search(text or "") or work in ("Renovation/alteration", "Addition"):
        return "remodel"
    if SIGN.search(text or ""):
        return "sign"
    return "other"


def num(x):
    try:
        v = float(str(x).replace("$", "").replace(",", ""))
        return v if v == v else None
    except (TypeError, ValueError):
        return None


def money(x) -> str:
    x = num(x)
    if x is None:
        return "n/a"
    if abs(x) >= 1e9:
        return f"${x / 1e9:.1f}B"
    if abs(x) >= 1e6:
        return f"${x / 1e6:.1f}M"
    if abs(x) >= 1e3:
        return f"${x / 1e3:.0f}K"
    return f"${x:.0f}"


def pct(a, b):
    return (a / b - 1) * 100 if b else float("nan")


def fp(x):
    return "n/a" if x != x else f"{x:+.0f}%"


# ------------------------------------------------------------------ 1. Texas TABS registry

class Tabs:
    """The search box on tdlr.texas.gov/ABDataSearch, asked politely from Python."""

    COLS = ["ProjectId", "ProjectNumber", "ProjectName", "ProjectCreatedOn", "ProjectStatus",
            "FacilityName", "City", "County", "TypeOfWork", "EstimatedCost", "DataVersionId"]

    def __init__(self):
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": common.user_agent()})
        page = self.s.get(f"{TABS}/ABDataSearch/", timeout=60).text
        self.cities = self._lookup(page, "CITIES")
        self.counties = self._lookup(page, "COUNTIES")

    @staticmethod
    def _lookup(page, name):
        m = re.search(rf"Lookup\.{name}\s*=\s*(\{{.*?\}});", page, re.S)
        try:
            return json.loads(m.group(1)) if m else {}
        except ValueError:
            return {}

    def search(self, field: str, value: str, since: dt.date, cap: int = 3000) -> list[dict]:
        rows, start = [], 0
        while True:
            d = {"draw": "1", "start": str(start), "length": "500",
                 "order[0][column]": "3", "order[0][dir]": "desc", field: value,
                 "RegistrationDateBegin": since.strftime("%m/%d/%Y")}
            for k, c in enumerate(self.COLS):
                d[f"columns[{k}][data]"] = c
            for attempt in range(3):
                r = self.s.post(f"{TABS}/TABS/Search/SearchProjects", data=d, timeout=90,
                                headers={"X-Requested-With": "XMLHttpRequest", "Referer": f"{TABS}/ABDataSearch/"})
                if r.status_code < 500:
                    break
                time.sleep(5 * (attempt + 1))
            r.raise_for_status()
            js = r.json()
            got = js.get("data") or []
            rows += got
            start += len(got)
            if not got or start >= int(js.get("recordsFiltered") or 0) or start >= cap:
                return rows
            time.sleep(0.5)

    def detail(self, number: str) -> dict:
        """Owner, tenant, address, scope of work and square feet from a project's public page."""
        r = self.s.get(f"{TABS}/TABS/Projects/{number}", timeout=60)
        r.raise_for_status()
        t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " | ", r.text))
        t = re.sub(r"(\|\s*)+", "| ", t)

        def grab(label, stop=None):
            m = re.search(rf"{label}:\s*\|\s*(.*?)\s*\|", t)
            return m.group(1).strip() if m else ""
        addr = re.search(r"Location Address:\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|", t)
        ten = re.search(r"TENANT\s*\|\s*(.*?)\s*\|", t)
        tenant = ten.group(1).strip() if ten else ""
        if tenant.lower().startswith("tenant name:"):
            tenant = tenant.split(":", 1)[1].strip()
        m = re.search(r"Tenant Name:\s*\|\s*(.*?)\s*\|", t)
        if m:
            tenant = m.group(1).strip()
        return {"owner": grab("Owner Name"), "tenant": "" if tenant.lower() == "not assigned" else tenant,
                "address": f"{addr.group(1)}, {addr.group(2)}" if addr else "",
                "desc": grab("Scope of Work"), "sqft": grab("Square Footage").replace(" ft", "")}

    def row(self, x: dict, **extra) -> dict:
        work = WORK.get(int(x.get("TypeOfWork") or 0), "")
        name, fac = x.get("ProjectName") or "", x.get("FacilityName") or ""
        return dict(source="tabs", where="Texas (TABS)", number=x["ProjectNumber"], name=name, facility=fac,
                    date=str(x.get("ProjectCreatedOn") or "")[:10], start=str(x.get("EstimatedStartDate") or "")[:10],
                    end=str(x.get("EstimatedEndDate") or "")[:10], cost=x.get("EstimatedCost"), work=work,
                    kind=kind_of(f"{name} {fac}", work), city=self.cities.get(str(x.get("City")), ""),
                    state="TX", url=f"{TABS}/TABS/Projects/{x['ProjectNumber']}", **extra)


def variants(name: str) -> list[str]:
    v = [name]
    if " " in name.strip():
        v.append(name.replace(" ", ""))
    return v


def pull_tabs(cfg, since, log) -> list[dict]:
    try:
        tb = Tabs()
    except Exception as e:
        log.append({"step": "Texas TABS registry", "ok": False, "note": f"search page unreachable: {str(e)[:150]}"})
        return [], None
    out = []
    jobs = [(c["ticker"], "", c.get("names") or [], c.get("owner_names") or []) for c in cfg.get("companies") or []]
    jobs += [("", k, t.get("names") or [], []) for k, t in (cfg.get("themes") or {}).items()]
    theme_since = max(since, common.today() - dt.timedelta(days=730))
    for ticker, theme, names, owners in jobs:
        found, err = {}, None
        for n in names:
            for q in variants(n):
                for field in ("ProjectName", "FacilityName"):
                    try:
                        for x in tb.search(field, q, theme_since if theme else since):
                            hit = matches(names, x.get("ProjectName"), x.get("FacilityName"))
                            if hit:
                                found[x["ProjectNumber"]] = tb.row(x, ticker=ticker, theme=theme, matched=hit)
                    except Exception as e:
                        err = str(e)[:150]
                    time.sleep(0.4)
        for o in owners:   # owner searches are fuzzy, so each hit is confirmed on its detail page below
            try:
                for x in tb.search("OwnerName", o, since):
                    if x["ProjectNumber"] not in found:
                        found[x["ProjectNumber"]] = tb.row(x, ticker=ticker, theme=theme, matched=f"owner? {o}")
            except Exception as e:
                err = str(e)[:150]
            time.sleep(0.4)
        out += list(found.values())
        who = ticker or theme
        log.append({"step": f"TABS {who}", "ok": err is None, "note": err or f"{len(found)} projects since {since}"})
    return out, tb


def add_details(df: pd.DataFrame, tb, cfg, log, cap=150) -> pd.DataFrame:
    """Fill owner/tenant/address/scope from detail pages (cached in projects.csv, newest first)."""
    if tb is None or df.empty:
        return df
    recent = (common.today() - dt.timedelta(days=int(cfg.get("detail_days", 400)))).isoformat()
    need = df[(df.source == "tabs") & (df.owner.fillna("") == "") & (df.date >= recent)].sort_values("date", ascending=False)
    owners = {c["ticker"]: c.get("owner_names") or [] for c in cfg.get("companies") or []}
    done = fails = 0
    for i, r in need.head(cap).iterrows():
        try:
            d = tb.detail(r["number"])
            for k, v in d.items():
                if v:
                    df.at[i, k] = v
            df.at[i, "kind"] = kind_of(f"{r['name']} {r['facility']} {d.get('desc', '')}", r["work"])
            done += 1
        except Exception:
            fails += 1
        time.sleep(0.4)
    # confirm owner-only hits; drop the ones whose owner turned out to be someone else
    o = df["matched"].fillna("").str.startswith("owner?")
    for i in df[o].index:
        own = df.at[i, "owner"]
        if own:
            hit = matches(owners.get(df.at[i, "ticker"], []), own)
            df.at[i, "matched"] = f"owner: {hit}" if hit else "DROP"
    df = df[df["matched"] != "DROP"]
    log.append({"step": "TABS detail pages", "ok": fails == 0,
                "note": f"{done} read, {fails} failed, {max(len(need) - cap, 0)} left for next week"})
    return df


# ------------------------------------------------------------------ 2. city + county permits (Socrata)

def city_rows(c: dict, terms: list[tuple], since: dt.date) -> tuple[list[dict], list[str]]:
    """terms = (ticker, theme, names, how) with how = 'name' or 'address'."""
    s = requests.Session()
    s.headers.update({"User-Agent": common.user_agent()})
    url = f"https://{c['domain']}/resource/{c['id']}.json"
    out, errs = [], []
    for ticker, theme, names, how in terms:
        for n in names:
            p = {"$q": n, "$limit": 2000}
            if not c.get("date_is_text"):
                p["$where"] = f"{c['date']} >= '{since.isoformat()}T00:00:00'"
            try:
                for attempt in range(2):
                    r = s.get(url, params=p, timeout=90)
                    if r.status_code not in (429, 500, 502, 503, 504):
                        break
                    time.sleep(8)
                r.raise_for_status()
                rows = r.json()
            except Exception as e:
                errs.append(f"{n}: {str(e)[:80]}")
                continue
            for x in rows:
                desc = str(x.get(c.get("desc")) or "")
                fields = [desc, x.get(c.get("type"))] + [x.get(f) for f in c.get("match_fields") or []]
                if how == "address":
                    fields = [str(v) for v in x.values()]
                if not matches(names, *fields):
                    continue
                date = str(x.get(c["date"]) or "")
                if c.get("date_is_text"):
                    d = pd.to_datetime(date, errors="coerce", format="mixed")
                    if pd.isna(d) or d.date() < since:
                        continue
                    date = d.date().isoformat()
                addr = " ".join(str(x.get(a) or "") for a in c.get("addr") or []).strip()
                out.append(dict(source="city", where=c["label"], ticker=ticker, theme=theme,
                                matched=f"{'address' if how == 'address' else 'name'}: {n}",
                                number=str(x.get(c.get("num")) or ""), name=desc[:140], facility="",
                                date=date[:10], start="", end="", cost=num(x.get(c.get("cost"))) if c.get("cost") else None,
                                work=str(x.get(c.get("type")) or ""), kind=kind_of(f"{desc} {x.get(c.get('type')) or ''}"),
                                city=c["label"], state="", address=addr, desc=desc[:400], owner="", tenant="", sqft="",
                                url=f"https://{c['domain']}/resource/{c['id']}.json?{c.get('num')}={x.get(c.get('num'))}"))
            time.sleep(0.3)
    return out, errs


def pull_cities(cfg, since, log) -> list[dict]:
    terms = []
    for co in cfg.get("companies") or []:
        terms.append((co["ticker"], "", co.get("names") or [], "name"))
        if co.get("addresses"):
            terms.append((co["ticker"], "", co["addresses"], "address"))
    theme_since = max(since, common.today() - dt.timedelta(days=730))
    tterms = [("", k, t.get("names") or [], "name") for k, t in (cfg.get("themes") or {}).items()]
    out = []
    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(lambda c: (city_rows(c, terms, since), city_rows(c, tterms, theme_since)), c): c
                for c in cfg.get("cities") or []}
        for f in cf.as_completed(futs):
            c = futs[f]
            try:
                (a, e1), (b, e2) = f.result()
            except Exception as e:
                log.append({"step": f"permits {c['label']}", "ok": False, "note": str(e)[:150]})
                continue
            out += a + b
            errs = e1 + e2
            log.append({"step": f"permits {c['label']}", "ok": len(errs) < 3,
                        "note": f"{len(a) + len(b)} matching permits" + (f"; {len(errs)} searches failed ({errs[0]})" if errs else "")})
    return out


# ------------------------------------------------------------------ 3. EPA facility registry

def pull_echo(cfg, log) -> list[dict]:
    out = []
    s = requests.Session()
    s.headers.update({"User-Agent": common.user_agent()})
    for co in cfg.get("companies") or []:
        for n in co.get("epa_names") or []:
            js, note = None, ""
            for wait in (0, 30, 60):
                time.sleep(wait)
                try:
                    r = s.get(ECHO, params={"output": "JSON", "p_fn": n}, timeout=90)
                except Exception as e:
                    note = str(e)[:100]
                    continue
                if r.status_code == 429:
                    note = "EPA is throttling GitHub's shared computers (429); retried, will try again next week"
                    continue
                try:
                    js = r.json()
                except ValueError:
                    note = f"EPA answered {r.status_code}"
                break
            if js is None:
                log.append({"step": f"EPA {n}", "ok": True, "note": f"skipped: {note}"})
                continue
            facs = (js.get("Results") or {}).get("Facilities") or []
            for f in facs:
                if not matches([n], f.get("FacName")):
                    continue
                out.append(dict(ticker=co["ticker"], registry_id=f.get("RegistryID"), name=f.get("FacName"),
                                street=f.get("FacStreet"), city=f.get("FacCity"), state=f.get("FacState"),
                                naics=f.get("FacNAICSCodes"), air=f.get("CAAComplianceStatus") or "",
                                water=f.get("CWAPermitTypes") or "", waste=f.get("RCRAPermitTypes") or "",
                                status=f.get("FacComplianceStatus"), penalties=f.get("FacTotalPenalties"),
                                inspections=f.get("FacInspectionCount")))
            log.append({"step": f"EPA {n}", "ok": True, "note": f"{len(facs)} facilities"})
            time.sleep(3)
    return out


# ------------------------------------------------------------------ report

def window(df, end: dt.date, days: int):
    a = (end - dt.timedelta(days=days)).isoformat()
    return df[(df.date > a) & (df.date <= end.isoformat())]


def report(cfg, df: pd.DataFrame, echo: pd.DataFrame, new_sites: pd.DataFrame, log, first_run: bool) -> str:
    T = common.today()
    df = df.fillna("").astype(str) if len(df) else df
    echo = echo.fillna("").astype(str) if len(echo) else echo
    ya = T - dt.timedelta(days=365)
    min_n = int(cfg.get("min_projects_for_signal", 6))
    chg = float(cfg.get("pipeline_change_pct", 30))
    big = float(cfg.get("big_project_usd", 1e7))
    names = {c["ticker"]: c for c in cfg.get("companies") or []}
    tabs = df[df.source == "tabs"] if len(df) else df
    city = df[df.source == "city"] if len(df) else df
    L = [f"# Permit and construction radar: {T}\n",
         "Construction paperwork filed before stores open, plants get built or buildings get gutted: the "
         "Texas statewide registry of every commercial project over $50K (cost, new build vs remodel, planned "
         "start), building permits in 11 US cities and counties, and the EPA facility registry. "
         "Compares the last 13 weeks with the same 13 weeks a year earlier."]
    heads, rows_pipe = [], []

    # ---- pipeline per company (Texas)
    for t, co in names.items():
        d = tabs[tabs.ticker == t] if len(tabs) else tabs
        now, then = window(d, T, 91), window(d, ya, 91)
        nb = int((now.work == "New construction").sum()) if len(now) else 0
        fut = d[(d.start > T.isoformat()) & (d.start <= (T + dt.timedelta(days=182)).isoformat())] if len(d) else d
        rows_pipe.append((t, len(now), len(then), pct(len(now), len(then)), nb, len(now) - nb,
                          now.cost.map(num).sum() if len(now) else 0, len(fut), len(d)))
        c = pct(len(now), len(then))
        if max(len(now), len(then)) >= min_n and c == c and abs(c) >= chg:
            heads.append(f"- Pipeline {'up' if c > 0 else 'down'}: {t} registered {len(now)} Texas projects in the "
                         f"last 13 weeks vs {len(then)} a year earlier ({c:+.0f}%); {nb} are new builds.")
    # ---- big projects (registered in the last 30 days)
    if len(df):
        rec = df[(df.date > (T - dt.timedelta(days=30)).isoformat()) & (df.cost.map(num).fillna(0) >= big)]
        rec = rec.sort_values("cost", key=lambda s: s.map(num), ascending=False)
        rec = pd.concat([rec[rec.ticker != ""].head(6), rec[rec.ticker == ""].head(3)])   # companies first, top 3 theme projects
        for _, r in rec.iterrows():
            who = r.ticker or (cfg.get("themes") or {}).get(r.theme, {}).get("label", r.theme)
            heads.append(f"- Big project: {who} {money(r.cost)} \"{(r['name'] or '')[:70]}\" in {r.city or r['where']} "
                         f"({r.work or r.kind}), filed {r.date}" + (f", planned start {r.start[:7]}" if r.start else "") + ".")
    # ---- closures / demolitions (cities + Texas)
    for t in names:
        d = df[df.ticker == t] if len(df) else df
        now = window(d, T, 91)
        then = window(d, ya, 91)
        cn = int((now.kind == "closure/demolition").sum()) if len(now) else 0
        ct = int((then.kind == "closure/demolition").sum()) if len(then) else 0
        if cn >= 3 and cn > ct:
            heads.append(f"- Closures or demolitions: {t} has {cn} permits in the last 90 days that read like closures "
                         f"or demolitions (vs {ct} a year earlier).")
    # ---- watched addresses
    for t, co in names.items():
        if not co.get("addresses") or not len(city):
            continue
        d = city[(city.ticker == t) & city.matched.str.startswith("address")]
        now = window(d, T, 91)
        if len(now):
            heads.append(f"- Watched site: {t} has {len(now)} permits at {', '.join(co['addresses'])} in the last "
                         f"90 days ({money(now.cost.map(num).sum())} declared).")
    # ---- themes
    trow = []
    for k, th in (cfg.get("themes") or {}).items():
        d = tabs[tabs.theme == k] if len(tabs) else tabs
        now, then = window(d, T, 91), window(d, ya, 91)
        a, b = now.cost.map(num).sum() if len(now) else 0, then.cost.map(num).sum() if len(then) else 0
        cd = city[city.theme == k] if len(city) else city
        trow.append((th.get("label", k), len(now), len(then), a, b, len(window(cd, T, 91)), len(window(cd, ya, 91)),
                     now.sort_values("cost", key=lambda s: s.map(num), ascending=False).head(1) if len(now) else now))
        c = pct(len(now), len(then))
        if max(len(now), len(then)) >= min_n and c == c and abs(c) >= chg:
            heads.append(f"- Theme: {th.get('label', k)}: {len(now)} Texas projects registered in the last 13 weeks "
                         f"vs {len(then)} a year earlier ({c:+.0f}%), {money(a)} vs {money(b)}.")
    # ---- EPA
    for _, r in new_sites.iterrows():
        heads.append(f"- New EPA-registered site: {r.ticker} \"{r['name']}\" in {r.city}, {r.state} (NAICS {r.naics or 'n/a'}).")

    L.append("\n## Headlines\n")
    L += heads or ["- Nothing crossed a signal threshold this week (see the tables for the raw numbers)."]
    if first_run or (len(df) and min(x for x in df.first_seen if x) == T.isoformat()):
        L.append("\n_First run: everything below was backfilled from the registries' history, so nothing is "
                 "marked new yet. From next week, new filings get a ★._")

    L.append("\n## Opening pipeline by company (Texas statewide registry)\n")
    L.append("Every commercial project in Texas over $50K, by the date it was registered (usually months before "
             "construction). \"Starts next 6 mo\" = projects whose planned start is in the next 6 months.\n")
    L.append("| Ticker | Last 13 wks | Year before | Change | New builds | Remodels/other | $ (13 wks) | Starts next 6 mo | On file |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for t, n, p, c, nb, rm, usd, fut, tot in sorted(rows_pipe, key=lambda r: -r[1]):
        L.append(f"| {t} | {n} | {p} | {fp(c)} | {nb} | {rm} | {money(usd)} | {fut} | {tot} |")

    notes = [(t, co["note"]) for t, co in names.items() if co.get("note")]
    if notes:
        L.append("\n**Why each name is here:** " + " ".join(f"**{t}**: {n}" for t, n in notes))

    # quarterly history
    if len(tabs):
        q = tabs[tabs.ticker != ""].copy()
        if len(q):
            q["q"] = pd.PeriodIndex(pd.to_datetime(q.date), freq="Q").astype(str)
            qs = sorted(q.q.unique())[-8:]
            piv = q[q.q.isin(qs)].pivot_table(index="ticker", columns="q", values="number", aggfunc="count", fill_value=0)
            L.append("\n**Texas registrations by quarter** (the current quarter is partial)\n")
            L.append("| Ticker | " + " | ".join(qs) + " |")
            L.append("|---|" + "---:|" * len(qs))
            for t, r in piv.iterrows():
                L.append(f"| {t} | " + " | ".join(str(int(r.get(x, 0))) for x in qs) + " |")

    # city permits per company
    L.append("\n## City and county permits naming the company (last 90 days)\n")
    L.append("| Ticker | Permits (90 days) | Year before | Openings | Remodels | Closures/demolitions | Cities |")
    L.append("|---|---:|---:|---:|---:|---:|---|")
    any_city = False
    for t in names:
        d = city[city.ticker == t] if len(city) else city
        now, then = window(d, T, 90), window(d, ya, 90)
        if not len(now) and not len(then):
            continue
        any_city = True
        k = now.kind.value_counts() if len(now) else {}
        L.append(f"| {t} | {len(now)} | {len(then)} | {k.get('opening/new build', 0)} | {k.get('remodel', 0)} | "
                 f"{k.get('closure/demolition', 0)} | {', '.join(sorted(now['where'].unique())) if len(now) else ''} |")
    if not any_city:
        L.append("| (none) | 0 | 0 | 0 | 0 | 0 | |")

    # watched sites: every permit at a known plant in the last 12 months
    for t, co in names.items():
        if not co.get("addresses") or not len(city):
            continue
        d = window(city[(city.ticker == t) & city.matched.str.startswith("address")], T, 365)
        L.append(f"\n**Watched site: {t} at {', '.join(co['addresses'])}** ({len(d)} permits in 12 months, "
                 f"{money(d.cost.map(num).sum()) if len(d) else '$0'} declared)\n")
        if len(d):
            L.append("| Filed | Where | Label | Declared $ | What the permit says |\n|---|---|---|---:|---|")
            for _, r in d.sort_values("date", ascending=False).head(15).iterrows():
                txt = re.sub(r"^Customer Wants To Use ePlans,\s*", "", r.desc, flags=re.I).replace("|", "/")[:180]
                L.append(f"| {r.date} | {r['where']} | {r.kind} | {money(r.cost)} | {txt} |")

    # themes
    L.append("\n## Capex themes\n")
    L.append("| Theme | TX projects (13 wks) | Year before | TX $ (13 wks) | Year before | City permits (90d) | Year before | Biggest recent |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---|")
    for lab, n, p, a, b, cn, cp, top in trow:
        bt = "" if not len(top) else f"{money(top.iloc[0].cost)} {str(top.iloc[0]['name'])[:50]} ({top.iloc[0].city})"
        L.append(f"| {lab} | {n} | {p} | {money(a)} | {money(b)} | {cn} | {cp} | {bt} |")

    # newest filings
    if len(df):
        recent = df[df.date > (T - dt.timedelta(days=30)).isoformat()].sort_values("date", ascending=False)
        base = min(x for x in df.first_seen if x) if (df.first_seen != "").any() else T.isoformat()
        L.append("\n## Newest filings (last 30 days)\n")
        L.append("| | Ticker / theme | Where | Project | Type | Cost | Planned start | Filed | Link |")
        L.append("|---|---|---|---|---|---:|---|---|---|")
        for _, r in recent.head(60).iterrows():
            star = "★" if r.first_seen == T.isoformat() and r.first_seen > base else ""
            who = r.ticker or r.theme
            nm = (r["name"] or r.facility or "").replace("|", "/")[:70]
            place = f"{r.city}" if r.source == "tabs" else r["where"]
            L.append(f"| {star} | {who} | {place} | {nm} | {r.kind} | {money(r.cost)} | {(r.start or '')[:7]} | {r.date} | [open]({r.url}) |")

    # EPA
    L.append("\n## EPA-registered sites (air, water, hazardous-waste permits)\n")
    if len(echo):
        cnt = echo.groupby("ticker").size()
        L.append("Sites on file: " + ", ".join(f"{t} {n}" for t, n in cnt.items()) +
                 ". Up to 8 per company below (newest first); the full list is `data/permits/epa_sites.csv`.\n")
        L.append("| Ticker | Site | City | State | NAICS | Permits | Compliance | Penalties |")
        L.append("|---|---|---|---|---|---|---|---|")
        fs = echo["first_seen"] if "first_seen" in echo else ""
        show = echo.assign(_fs=fs).sort_values(["ticker", "_fs", "state"], ascending=[True, False, True]).groupby("ticker").head(8)
        for _, r in show.iterrows():
            perms = ", ".join(x for x in [f"air: {r.air}" if r.air else "", f"water: {r.water}" if r.water else "",
                                          f"waste: {r.waste}" if r.waste else ""] if x)
            L.append(f"| {r.ticker} | {r['name']} | {r.city} | {r.state} | {r.naics or ''} | {perms} | {r.status or ''} | {r.penalties or ''} |")
    else:
        L.append("No EPA data this week (EPA often throttles GitHub's shared computers; it retries next week).")

    L.append("\n## How to read this\n")
    L.append("- **Registered is not built.** A Texas registration or a permit means a project is planned and paid for "
             "on paper; some get cancelled. Count trends, not single projects.\n"
             "- **Opening / remodel / closure** labels come from the words in the filing (\"tenant finish-out\", "
             "\"demolish\", \"vacant\"). They are a best guess: open the link before you quote one.\n"
             "- **Texas is one state.** It is the biggest for new stores, so it's a good sample for chains, but "
             "check whether the company's growth is concentrated elsewhere before you extrapolate.\n"
             "- Companies whose sites are owned by landlords appear only by tenant name in the project title; "
             "franchised stores often use the franchisee's name and can be missed.")
    bad = [l for l in log if not l["ok"]]
    L.append("\n## Run status\n")
    L.append(f"{len(log) - len(bad)} steps worked, {len(bad)} failed." + "".join(f"\n- {b['step']}: {b['note']}" for b in bad)
             + "".join(f"\n- {l['step']}: {l['note']}" for l in log if l["ok"]))
    L.append("\nSources: Texas Department of Licensing and Regulation TABS project registry (tdlr.texas.gov/ABDataSearch); "
             "city and county open-data portals (Socrata); US EPA ECHO facility search. All free and public.")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["tabs", "cities", "epa"], help="run one source (for testing)")
    a = ap.parse_args()
    cfg = load()
    os.makedirs(OUT, exist_ok=True)
    T = common.today()
    since = T - dt.timedelta(days=int(365 * float(cfg.get("lookback_years", 3))))
    log, rows, tb = [], [], None
    if a.only in (None, "tabs"):
        got, tb = pull_tabs(cfg, since, log)
        rows += got
    if a.only in (None, "cities"):
        rows += pull_cities(cfg, since, log)
    path = f"{OUT}/projects.csv"
    old = pd.read_csv(path, dtype=str, keep_default_na=False) if os.path.exists(path) else pd.DataFrame(columns=COLS)
    first_run = old.empty
    new = pd.DataFrame(rows)
    for c in COLS:
        if c not in new.columns:
            new[c] = ""
    new = new[COLS].fillna("").astype(str).replace({"None": "", "nan": ""})
    new["key"] = new["source"] + "|" + new["where"] + "|" + new["number"] + "|" + new["ticker"] + "|" + new["theme"]
    new = new[new.number != ""]
    if len(old):
        old_by_key = old.set_index("key")
        for c in ("first_seen", "owner", "tenant", "address", "desc", "sqft"):
            keep = new.key.map(old_by_key[c]) if c in old_by_key else None
            if keep is not None:
                new[c] = keep.where(keep.fillna("") != "", new[c]) if c != "first_seen" else keep.fillna("")
    new["first_seen"] = new["first_seen"].replace("", T.isoformat())
    df = pd.concat([old[~old.key.isin(new.key)], new], ignore_index=True) if len(old) else new
    df = df.drop_duplicates("key", keep="last")
    df = add_details(df.reset_index(drop=True), tb, cfg, log)
    df = df[COLS].fillna("").astype(str)
    df["kind"] = [kind_of(f"{a} {b} {c}", w if src == "tabs" else "") + ("" if src == "tabs" or not w else "")
                  for a, b, c, w, src in zip(df["name"], df["facility"], df["desc"], df["work"], df["source"])]
    df = df.sort_values(["ticker", "theme", "date"], ascending=[True, True, False])
    df.to_csv(path, index=False)

    echo, new_sites = pd.DataFrame(), pd.DataFrame()
    if a.only in (None, "epa"):
        epath = f"{OUT}/epa_sites.csv"
        eold = pd.read_csv(epath, dtype=str, keep_default_na=False) if os.path.exists(epath) else pd.DataFrame()
        echo = pd.DataFrame(pull_echo(cfg, log))
        if len(echo):
            echo = echo.drop_duplicates("registry_id").astype(str)
            if len(eold):
                known_t = set(eold.ticker)
                new_sites = echo[~echo.registry_id.isin(eold.registry_id) & echo.ticker.isin(known_t)]
                echo["first_seen"] = echo.registry_id.map(eold.set_index("registry_id")["first_seen"]).fillna(T.isoformat())
            else:
                echo["first_seen"] = T.isoformat()
            keep = eold[~eold.registry_id.isin(echo.registry_id)] if len(eold) else eold
            allsites = pd.concat([keep, echo], ignore_index=True)
            allsites.to_csv(epath, index=False)
            # companies EPA skipped this week: show what we had on file
            echo = pd.concat([echo, keep[~keep.ticker.isin(echo.ticker)]], ignore_index=True) if len(keep) else echo
        elif len(eold):
            echo = eold   # EPA throttled this week: show last week's list
    md = report(cfg, df, echo, new_sites, log, first_run)
    with open(f"{OUT}/LATEST.md", "w") as f:
        f.write(md)
    print(md)
    if not len(df) and all(not l["ok"] for l in log if l["step"].startswith(("TABS", "permits"))):
        sys.exit(1)


if __name__ == "__main__":
    main()
